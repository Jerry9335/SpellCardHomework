# -*- coding: utf-8 -*-
"""新春祝福纯逻辑测试：边界日期、生肖、首次散列、换条、下次不同。"""
from __future__ import annotations

import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from modules import newyear, newyear_lines  # noqa: E402


def main() -> None:
    # 2026 马年跳过；2027-02-06 00:00 首次
    assert newyear.target_year(datetime(2026, 12, 31, 23, 59), 0) is None
    assert newyear.target_year(datetime(2026, 2, 17, 12, 0), 0) is None
    assert newyear.target_year(datetime(2027, 2, 5, 23, 59), 0) is None
    assert newyear.target_year(datetime(2027, 2, 6, 0, 0), 0) == 2027
    assert newyear.target_year(datetime(2027, 2, 6, 0, 1), 0) == 2027
    assert newyear.target_year(datetime(2027, 6, 1, 12, 0), 0) == 2027
    assert newyear.target_year(datetime(2027, 6, 1, 12, 0), 2027) is None
    print("  OK  2026 跳过 / 2027-02-06 00:00 首次")

    # 跨年：正月初一之前仍是上一年
    assert newyear.target_year(datetime(2028, 1, 25, 23, 59), 0) == 2027
    assert newyear.target_year(datetime(2028, 1, 25, 23, 59), 2027) is None
    assert newyear.target_year(datetime(2028, 1, 26, 0, 0), 2027) == 2028
    assert newyear.target_year(datetime(2028, 1, 26, 0, 0), 2028) is None
    print("  OK  跨年不补旧年")

    nxt = newyear.next_cny_midnight(datetime(2026, 12, 13, 12, 0))
    assert nxt == datetime(2027, 2, 6, 0, 0), nxt
    nxt2 = newyear.next_cny_midnight(datetime(2027, 2, 6, 0, 0))
    assert nxt2 == datetime(2028, 1, 26, 0, 0), nxt2
    print("  OK  下一次正月初一计时")

    f1 = newyear.first_variant_for("MACHINE-A", 2027, 30)
    f2 = newyear.first_variant_for("MACHINE-A", 2027, 30)
    assert f1 == f2 and 0 <= f1 < 30
    first, start = newyear.resolve_show(2027, 30, "MACHINE-A", 0, -1, 0, -1)
    assert first == f1 and start == f1
    first, start = newyear.resolve_show(2027, 30, "MACHINE-A", 2027, f1, 2027, 5)
    assert first == f1 and start == 6
    first, start = newyear.resolve_show(2027, 30, "MACHINE-A", 2027, f1, 2027, 29)
    assert start == 0
    print("  OK  首次散列固定 / 下次 last+1")

    pool = newyear_lines.pool_for(2027)
    assert len(pool) == 30
    assert len({b["character"] for b in pool}) == 14
    assert len({b["key"] for b in pool}) == 30
    assert all(b.get("body") and b.get("short") for b in pool)
    keys = {b["character"] for b in pool}
    assert keys == set(newyear_lines.CHARACTERS)
    assert newyear_lines.ZODIAC[2027]["animal"] == "羊"
    assert newyear_lines.ZODIAC[2027]["stem"] == "丁未"
    assert newyear_lines.ZODIAC[2028]["animal"] == "猴"
    for name in ("marisa", "keine"):
        assert any(b["character"] == name for b in pool)
    print("  OK  30 条 / 14 角色全覆盖")

    p28 = newyear_lines.pool_for(2028)
    assert len(p28) == 15
    assert all("申" in b["body"] or "猴" in b["body"] for b in p28)
    print("  OK  2028 猴年兜底池")

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
