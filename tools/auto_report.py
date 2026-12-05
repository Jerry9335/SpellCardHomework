"""从自动答题诊断 JSONL 汇总每轮 E2E 指标。

用法：
    python tools/auto_report.py            # 最近 10 轮
    python tools/auto_report.py --last 3
    python tools/auto_report.py --path D:\\某个\\automation.jsonl

只读，不发网络请求。E2E 口径：
    正确 / (正确 + 错误 + 待人工 + 跳过)
分母包含失败、跳过和待人工，避免只看"答过的题"造成虚高。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict


def default_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "SpellCardHomework", "diagnostics", "automation.jsonl")


def load(path: str) -> list[dict]:
    rows: list[dict] = []
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except OSError:
        return []
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    runs: dict[str, dict] = defaultdict(lambda: {
        "events": Counter(), "errors": Counter(), "outcomes": Counter(),
        "kinds": Counter(), "steps": [], "start": "", "end": {},
    })
    for row in rows:
        rid = str(row.get("run_id") or "")
        if not rid:
            continue
        run = runs[rid]
        event = str(row.get("event") or "")
        if event == "run_start":
            run["start"] = str(row.get("ts") or "")
            continue
        run["events"][event] += 1
        code = str(row.get("error_code") or "")
        if code:
            run["errors"][code] += 1
        outcome = str(row.get("outcome") or "")
        if outcome:
            run["outcomes"][outcome] += 1
        kind = str(row.get("kind") or "")
        if event == "check" and kind:
            run["kinds"][kind] += 1
        if event == "step":
            try:
                run["steps"].append(int(row.get("duration_ms") or 0))
            except Exception:
                pass
        if event == "run_end":
            run["end"] = row

    out = []
    for rid, run in runs.items():
        end = run["end"]
        ok = int(end.get("ok") or 0)
        fail = int(end.get("fail") or 0)
        blocked = len(end.get("blocked") or [])
        skipped = int(run["outcomes"].get("skipped") or 0)
        denom = ok + fail + blocked + skipped
        e2e = (ok / denom) if denom else 0.0
        steps = run["steps"]
        out.append({
            "run_id": rid,
            "start": run["start"] or str(end.get("ts") or ""),
            "duration_s": round(int(end.get("duration_ms") or 0) / 1000, 1),
            "ok": ok, "fail": fail, "blocked": blocked, "skipped": skipped,
            "e2e": e2e,
            "exceptions": int(run["errors"].get("EXCEPTION") or 0),
            "outcomes": dict(run["outcomes"]),
            "kinds": dict(run["kinds"]),
            "errors": dict(run["errors"].most_common(6)),
            "events": dict(run["events"]),
            "avg_step_ms": int(sum(steps) / len(steps)) if steps else 0,
            "all_done": bool(end.get("all_done")),
            "user_stop": bool(end.get("user_stop")),
        })
    out.sort(key=lambda item: item["start"], reverse=True)
    return out


def fmt(item: dict) -> str:
    parts = [
        f"{item['start']}  {item['run_id']}",
        f"  用时 {item['duration_s']}s  正确 {item['ok']}  错误 {item['fail']}"
        f"  待人工 {item['blocked']}  跳过 {item['skipped']}  E2E {item['e2e']:.0%}"
        + (f"  ⚠ 异常 {item['exceptions']}（本轮指标不可信）" if item["exceptions"] else ""),
        f"  结果 {item['outcomes'] or '-'}  题型 {item['kinds'] or '-'}  步骤均值 {item['avg_step_ms']}ms",
        f"  错误码 {item['errors'] or '-'}",
        f"  收工 {'正常' if item['all_done'] else ('用户停止' if item['user_stop'] else '未完成')}",
    ]
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description="自动答题诊断汇总")
    parser.add_argument("--path", default=default_path())
    parser.add_argument("--last", type=int, default=10)
    args = parser.parse_args()

    rows = load(args.path)
    if not rows:
        print(f"没有可读的诊断记录：{args.path}")
        return 1
    runs = summarize(rows)
    if not runs:
        print("诊断文件里还没有完整的 run。")
        return 1
    shown = runs[:max(1, args.last)]
    print(f"诊断文件：{args.path}")
    print(f"共 {len(runs)} 轮，显示最近 {len(shown)} 轮\n")
    for item in shown:
        print(fmt(item))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
