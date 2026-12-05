"""自动答题诊断模块的离线测试。

只验证 JSONL 结构、计数、线程内 run 绑定和失败吞掉；
不需要浏览器，也不会调用任何模型。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# 必须在导入 modules.settings 之前设置，避免写进真实 %APPDATA%
_TMP = tempfile.mkdtemp(prefix="sch_diag_test_")
os.environ["SHINICHI_CONFIG_DIR"] = _TMP

from modules import auto_diag  # noqa: E402


def main() -> int:
    fails: list[str] = []

    def check(ok: bool, label: str, detail: str = "") -> None:
        if not ok:
            fails.append(label)
        print(f"  {'OK ' if ok else 'BAD'} {label}{('  ' + detail) if detail else ''}")

    run_id = auto_diag.start_run({"port": 9222, "model": "mock"})
    check(bool(run_id), "start_run 返回 run_id", run_id)
    auto_diag.set_thread_run(run_id)
    auto_diag.event(None, "step", qno=3, part=[1, 2], duration_ms=120,
                    ok_delta=1, fail_delta=0, stop=False)
    auto_diag.event(run_id, "fill", qno=3, part=[1, 2],
                    error_code="FILL_READBACK_MISMATCH", detail="第 1 空读回不同")
    auto_diag.event(run_id, "check", qno=3, part=[1, 2],
                    kind="fill", outcome="correct")
    data = auto_diag.summary(run_id)
    check(data["events"].get("step") == 1, "step 计数", repr(data["events"]))
    check(data["events"].get("fill") == 1, "fill 计数", repr(data["events"]))
    check(data["errors"].get("FILL_READBACK_MISMATCH") == 1,
          "错误码计数", repr(data["errors"]))
    check(data["outcomes"].get("correct") == 1,
          "结果计数", repr(data["outcomes"]))

    ended = auto_diag.end_run(run_id, ok=1, fail=0, blocked=[], all_done=True)
    check(ended["ok"] == 1 and ended["all_done"] is True,
          "end_run 汇总", repr(ended))
    check(auto_diag.summary(run_id)["events"] == {}, "结束后不再保留内存计数")

    path = auto_diag.log_path()
    check(os.path.exists(path), "JSONL 已写入", path)
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            lines = [json.loads(line) for line in fh if line.strip()]
    check(len(lines) >= 4, "至少有 run_start/step/fill/check/run_end", str(len(lines)))
    check(any(r.get("event") == "run_end" for r in lines), "有 run_end")
    check(all(r.get("run_id") == run_id for r in lines if r.get("event") != "run_end"),
          "事件都带同一 run_id")
    # 诊断不能记录题目原文/答案/密钥字段
    forbidden = {"api_key", "key", "password", "cookie", "answer", "text"}
    leaked = [k for r in lines for k in r if k in forbidden]
    check(not leaked, "没有敏感字段", repr(leaked))

    # 写入失败也不能抛：把目录换成一个不可写路径再记录一次（视权限可能仍成功）
    old = os.environ.get("SHINICHI_CONFIG_DIR")
    try:
        os.environ["SHINICHI_CONFIG_DIR"] = os.path.join(_TMP, "missing", "file")
        os.makedirs(os.path.dirname(os.environ["SHINICHI_CONFIG_DIR"]), exist_ok=True)
        open(os.environ["SHINICHI_CONFIG_DIR"], "w", encoding="utf-8").write("x")
        auto_diag.event("", "safe", detail="should not raise")
        ok = True
    except Exception as exc:
        ok = False
        print("  写入失败测试异常：", exc)
    finally:
        if old is None:
            os.environ.pop("SHINICHI_CONFIG_DIR", None)
        else:
            os.environ["SHINICHI_CONFIG_DIR"] = old
    check(ok, "日志写入失败不抛出")

    shutil.rmtree(_TMP, ignore_errors=True)
    if fails:
        print(f"RESULT: FAIL（{len(fails)} 项）")
        for item in fails:
            print("  -", item)
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
