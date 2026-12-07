"""境界看板数据聚合的纯逻辑测试（不启动 GUI）。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix="sch_dash_")
os.environ["SHINICHI_CONFIG_DIR"] = _TMP

from modules import dashboard_art  # noqa: E402
from modules import dashboard_tiles as dt  # noqa: E402

fails: list[str] = []


def check(ok: bool, label: str, detail: str = "") -> None:
    if not ok:
        fails.append(label)
    print(f"  {'OK ' if ok else 'BAD'} {label}{('  ' + detail) if detail else ''}")


class _Var:
    def get(self):
        return "9222"


class _App:
    web_port_var = _Var()
    _barrier_last = True
    _banner_phase = "night"


def main() -> int:
    print("=== 诊断尾部 run_end ===")
    diag = os.path.join(_TMP, "diagnostics")
    os.makedirs(diag, exist_ok=True)
    with open(os.path.join(diag, "automation.jsonl"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"event": "run_start", "run_id": "r1"}) + "\n")
        fh.write(json.dumps({"event": "run_end", "run_id": "r1", "ok": 9, "fail": 1,
                             "blocked": [12], "duration_ms": 12000, "all_done": True}) + "\n")
        fh.write(json.dumps({"event": "step", "run_id": "r1"}) + "\n")
    run = dt.last_run()
    check(run is not None and run.get("ok") == 9 and run.get("fail") == 1,
          "读到最近的 run_end", repr(run))

    print()
    print("=== 9 块磁贴映射 ===")
    base_day = date(2026, 11, 22)
    dt.usage.summary = lambda: {
        "today": {"calls": 42, "tokens": 1_050_000, "cost": 3.21},
        "by_day": [[(base_day + timedelta(days=i)).isoformat(), float(i + 1), 100 * (i + 1)]
                   for i in range(14)],
    }
    dt.skip_ledger.load = lambda: [
        {"qno": 1, "reason": "a"}, {"qno": 2, "reason": "b"},
        {"qno": 3, "reason": "c"}, {"qno": 4, "reason": "d"},
        {"qno": 5, "reason": "e"},
    ]
    dt._license.check_access = lambda update=False: ("licensed", "", 0)
    dt._license.machine_code = lambda: "ABCD1234"
    tiles = dt.collect(_App())
    by_id = {t["id"]: t for t in tiles}
    check(len(tiles) == 9, "正好 9 块", str(len(tiles)))
    check(by_id["balance"]["value"] == "未清点", "赛钱箱未清点时显示未清点",
          by_id["balance"]["value"])
    check(by_id["balance"]["char"] == "sakuya", "赛钱箱头像为咲夜",
          by_id["balance"]["char"])
    check(by_id["draws"]["value"] == "42", "今日抽符取 calls", by_id["draws"]["value"])
    check(by_id["cost"]["value"] == "¥3.21", "香火钱取 cost", by_id["cost"]["value"])
    check(by_id["barrier"]["value"] == "张开", "结界在线", by_id["barrier"]["value"])
    check(by_id["battle"]["value"] == "82%", "战绩 9/(9+1+1) = 82%", by_id["battle"]["value"])
    check(by_id["pending"]["value"] == "5", "残党总数 5（不是最近 3 条）",
          by_id["pending"]["value"])
    check(len(by_id["pending"]["items"]) == 3, "残党正面只列最近 3 条",
          str(by_id["pending"]["items"]))
    check(by_id["gallery"]["chars"][0][1] == "reimu", "绘卷有灵梦/魔理沙")
    check(by_id["draws"]["span"] == [1, 1] and by_id["gallery"]["span"] == [2, 2],
          "默认跨度（绘卷 2×2）", f"{by_id['draws']['span']} / {by_id['gallery']['span']}")
    check(sum(int(t["span"][0]) * int(t["span"][1]) for t in tiles) == 16,
          "默认磁贴总面积 16（4×4 无空位）",
          str(sum(int(t["span"][0]) * int(t["span"][1]) for t in tiles)))
    chart = by_id["chart"]
    check(chart["value"] == "¥105.00", "十四日合计 105", chart["value"])
    check(len(chart["series"]) == 14, "十四日序列 14 天", str(len(chart["series"])))
    check(chart["series"][0]["label"] == "11/22" and chart["series"][-1]["label"] == "12/05",
          "日期标签", f"{chart['series'][0]['label']}..{chart['series'][-1]['label']}")
    check(by_id["license"]["value"] == "已激活", "灵符已激活", by_id["license"]["value"])
    check(by_id["license"]["access"] == "licensed", "灵符 access 字段",
          str(by_id["license"].get("access")))
    check("1234" in " ".join(by_id["license"]["back_lines"]), "机器码只露尾号",
          by_id["license"]["back_lines"][0])

    print()
    print("=== 符卡渲染冒烟（正反两面 × 9 块）===")
    assets = os.path.join(ROOT, "assets")
    for tile in tiles:
        for face in ("front", "back"):
            im = dashboard_art.render_tile(tile, 320, 200, face, assets)
            check(im.size == (320, 200), f"{tile['id']}/{face}", str(im.size))
    check(dt.signature(tiles) == dt.signature(list(tiles)), "签名稳定")
    check(dt.signature(tiles) != dt.signature(tiles[:-1]), "少一块签名变化")

    print()
    if fails:
        print(f"RESULT: FAIL（{len(fails)} 项）")
        for item in fails:
            print("  -", item)
        return 1
    print("RESULT: PASS（境界看板数据都对。）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
