"""自动答题的结构化诊断（JSONL）。

只记录"哪一步、耗时、错误码、结果"，不记录题目原文、答案、API Key、
Cookie 或账号信息。写入失败一律吞掉：诊断永远不能影响答题主流程。

文件位置：``%APPDATA%\\SpellCardHomework\\diagnostics\\automation.jsonl``
（可用 ``SHINICHI_CONFIG_DIR`` 重定向，测试用临时目录）。

设计目的：
- 让每一轮自动答题都能回答"卡在哪一步、哪类题、什么错误码"；
- 给 90% 完成率提供可统计的 E2E 数据（正确/错误/跳过/异常）；
- 不引入状态机、不重写现有流程，只在关键节点打点。
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import Counter

from . import settings

_LOCK = threading.Lock()
_RUNS: dict[str, dict] = {}
_CURRENT = threading.local()
_MAX_BYTES = 5 * 1024 * 1024


def diagnostics_dir() -> str:
    path = os.path.join(settings.config_dir(), "diagnostics")
    try:
        os.makedirs(path, exist_ok=True)
    except OSError:
        pass
    return path


def log_path() -> str:
    return os.path.join(diagnostics_dir(), "automation.jsonl")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


def _rotate_if_needed(path: str) -> None:
    try:
        if os.path.exists(path) and os.path.getsize(path) > _MAX_BYTES:
            os.replace(path, path + ".1")
    except OSError:
        pass


def _write(record: dict) -> None:
    """追加一行；任何失败都不抛出。"""
    path = log_path()
    try:
        with _LOCK:
            _rotate_if_needed(path)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def start_run(meta: dict | None = None) -> str:
    """开始一轮；返回 run_id。meta 只放非敏感字段（端口、模型名等）。"""
    run_id = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    started = time.time()
    with _LOCK:
        _RUNS[run_id] = {
            "started": started,
            "events": Counter(),
            "errors": Counter(),
            "outcomes": Counter(),
            "meta": dict(meta or {}),
        }
    _write({
        "ts": _now(), "event": "run_start", "run_id": run_id,
        "meta": dict(meta or {}),
    })
    return run_id


def set_thread_run(run_id: str) -> None:
    """把当前线程绑定到某轮；事件不显式传 run_id 时使用它。"""
    _CURRENT.run_id = run_id


def current_run() -> str:
    return str(getattr(_CURRENT, "run_id", "") or "")


def _safe_part(part) -> list[int]:
    try:
        if isinstance(part, (list, tuple)) and len(part) >= 2:
            return [int(part[0]), int(part[1])]
    except Exception:
        pass
    return []


def event(run_id: str | None, name: str, *, qno: int = 0, part=None,
          stage: str = "", error_code: str = "", duration_ms: int = 0,
          detail: str = "", **extra) -> None:
    """记录一个事件。

    ``name`` 是事件名（step / check / skip / stale / verify / fill / ...）；
    ``error_code`` 是稳定的失败分类，用于统计；其余关键字（如 ``kind``）
    作为附加字段写进 JSON。
    """
    rid = str(run_id or current_run() or "")
    text = " ".join(str(detail or "").split())[:300]
    record = {
        "ts": _now(), "event": str(name or "event"), "run_id": rid,
        "qno": int(qno or 0), "part": _safe_part(part),
        "stage": str(stage or ""), "error_code": str(error_code or ""),
        "duration_ms": max(0, int(duration_ms or 0)), "detail": text,
    }
    for key, value in extra.items():
        if isinstance(value, (str, int, float, bool)) or value is None:
            record[key] = value
    _write(record)
    if not rid:
        return
    with _LOCK:
        run = _RUNS.get(rid)
        if not run:
            return
        run["events"][record["event"]] += 1
        if record["error_code"]:
            run["errors"][record["error_code"]] += 1
        outcome = str(record.get("outcome") or "")
        if outcome:
            run["outcomes"][outcome] += 1


def summary(run_id: str) -> dict:
    """当前轮的事件/错误计数（未结束也可读）。"""
    with _LOCK:
        run = _RUNS.get(run_id)
        if not run:
            return {"events": {}, "errors": {}, "outcomes": {}, "duration_ms": 0}
        return {
            "events": dict(run["events"]),
            "errors": dict(run["errors"]),
            "outcomes": dict(run["outcomes"]),
            "duration_ms": int((time.time() - run["started"]) * 1000),
        }


def end_run(run_id: str, *, ok: int = 0, fail: int = 0,
            blocked: list | None = None, all_done: bool = False,
            user_stop: bool = False) -> dict:
    """结束一轮并落一条汇总；返回汇总字典。"""
    data = summary(run_id)
    result = {
        "ts": _now(), "event": "run_end", "run_id": run_id,
        "duration_ms": data["duration_ms"],
        "ok": int(ok or 0), "fail": int(fail or 0),
        "blocked": [int(x) for x in (blocked or [])][:60],
        "all_done": bool(all_done), "user_stop": bool(user_stop),
        "events": data["events"], "errors": data["errors"],
        "outcomes": data.get("outcomes", {}),
    }
    _write(result)
    with _LOCK:
        _RUNS.pop(run_id, None)
    if current_run() == run_id:
        set_thread_run("")
    return result
