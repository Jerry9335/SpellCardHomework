"""Codex 与托管的书进程之间的轻量文件桥。

协议刻意保持简单：运行目录里的少量 JSON 文件是唯一接口。
书侧实现见 books/homework/modules/codex_bridge.py 与
books/lexicon/lexicon/codex_bridge.py。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .paths import runtime_dir


def _path(suffix: str, book_id: str) -> Path:
    return runtime_dir() / f"book_{book_id}.{suffix}"


def status_path(book_id: str) -> Path:
    return _path("status.json", book_id)


def return_path(book_id: str) -> Path:
    return _path("return.json", book_id)


def show_path(book_id: str) -> Path:
    return _path("show.json", book_id)


def quit_path(book_id: str) -> Path:
    return _path("quit.json", book_id)


def heartbeat_path() -> Path:
    """Codex 主进程心跳；书侧据此判断 Codex 是否已失联。"""
    return runtime_dir() / "codex_alive.ts"


def write_heartbeat(now: float | None = None) -> bool:
    """原子写入 Codex 心跳。书只读这一枚时间戳，不把运行时目录当指令输入。"""
    try:
        target = heartbeat_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        value = time.time() if now is None else float(now)
        temp.write_text(f"{value:.6f}", encoding="utf-8")
        os.replace(temp, target)
        return True
    except Exception:
        return False


def read_heartbeat() -> float:
    try:
        return float(heartbeat_path().read_text(encoding="utf-8").strip())
    except Exception:
        return 0.0


def codex_alive(max_age: float = 8.0, now: float | None = None) -> bool:
    stamp = read_heartbeat()
    if stamp <= 0:
        return False
    current = time.time() if now is None else float(now)
    return (current - stamp) <= max(0.2, float(max_age))


def clear_heartbeat() -> None:
    try:
        heartbeat_path().unlink()
    except OSError:
        pass


def _write_json(path: Path, data: dict[str, Any]) -> bool:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, path)
        return True
    except Exception:
        return False


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def read_status(book_id: str) -> dict[str, Any] | None:
    return _read_json(status_path(book_id))


def bridge_alive(book_id: str, pid: int | None = None, max_age: float = 8.0) -> bool:
    status = read_status(book_id)
    if not status:
        return False
    if pid is not None:
        try:
            if int(status.get("pid", -1)) != int(pid):
                return False
        except (TypeError, ValueError):
            return False
    try:
        heartbeat = float(status.get("heartbeat_at") or 0.0)
    except (TypeError, ValueError):
        return False
    return heartbeat > 0 and (time.time() - heartbeat) <= max_age


def request_show(book_id: str, pid: int | None = None) -> bool:
    return _write_json(
        show_path(book_id),
        {"schema": 1, "id": book_id, "pid": pid, "time": time.time()},
    )


def request_quit(book_id: str, pid: int | None = None) -> bool:
    return _write_json(
        quit_path(book_id),
        {"schema": 1, "id": book_id, "pid": pid, "time": time.time()},
    )


def consume_return_request(book_id: str) -> bool:
    path = return_path(book_id)
    try:
        if not path.is_file():
            return False
        path.unlink()
        return True
    except OSError:
        return False


def prepare_launch(book_id: str) -> None:
    """清掉上一轮残留的命令/状态，避免新进程刚起来就收到旧命令。"""
    for path in (
        show_path(book_id), return_path(book_id), quit_path(book_id), status_path(book_id)
    ):
        try:
            path.unlink()
        except OSError:
            pass
