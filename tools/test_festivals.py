"""节令日期 / 窗口 / 阶段 / 优先级测试。"""
from __future__ import annotations

import datetime as dt
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from modules import festivals as f  # noqa: E402


def slot(day: str):
    got = f.active_on(dt.date.fromisoformat(day))
    return (got["key"], got["phase"]) if got else None


def main() -> None:
    # 日期表覆盖 2026–2035
    for year in range(2026, 2036):
        assert year in f.LUNAR, year
    assert f.LUNAR[2026]["chunjie"] == (2, 17)
    assert f.LUNAR[2027]["chunjie"] == (2, 6)
    assert f.LUNAR[2028]["zhongqiu"] == (10, 3)
    print("  OK  2026–2035 日期表齐全")

    # 2027 春节：除夕 + 正月初一到初八，每天一个阶段
    assert slot("2027-02-04") is None
    assert slot("2027-02-05") == ("spring", "eve")
    for i in range(8):
        day = (dt.date(2027, 2, 6) + dt.timedelta(days=i)).isoformat()
        assert slot(day) == ("spring", f"day{i + 1}"), (day, slot(day))
    assert slot("2027-02-13") == ("spring", "day8")
    assert slot("2027-02-14") == ("valentine", "day")      # 春节窗口已结束
    print("  OK  2027 春节 9 天：除夕 + 初一…初八")

    # 元宵 / 清明 / 端午 / 中秋
    assert slot("2027-02-19") == ("yuanxiao", "eve")
    assert slot("2027-02-20") == ("yuanxiao", "day")
    assert slot("2027-02-21") == ("yuanxiao", "after")
    assert slot("2027-04-04") == ("hanshi", "day")         # 清明前一天
    assert slot("2027-04-05") == ("qingming", "day")
    assert slot("2027-04-06") == ("qingming", "next")
    assert slot("2027-04-07") == ("qingming", "last")
    assert slot("2027-06-08") == ("duanwu", "eve")
    assert slot("2027-06-09") == ("duanwu", "day")
    assert slot("2027-06-10") == ("duanwu", "after")
    assert slot("2027-09-14") == ("zhongqiu", "eve")
    assert slot("2027-09-15") == ("zhongqiu", "day")
    assert slot("2027-09-16") == ("zhongqiu", "after")
    print("  OK  元宵 / 清明 / 端午 / 中秋 窗口与阶段")

    # 国庆 7 天、元旦跨年、圣诞 2 天
    assert slot("2027-10-01") == ("guoqing", "day1")
    assert slot("2027-10-07") == ("guoqing", "day7")
    assert slot("2027-10-08") == ("chongyang", "day")   # 2027 重阳在 10/8
    assert slot("2027-10-09") is None
    assert slot("2026-12-31") == ("yuandan", "eve")
    assert slot("2027-01-01") == ("yuandan", "day")
    assert slot("2027-01-02") == ("yuandan", "after")
    assert slot("2027-01-03") is None
    assert slot("2027-12-24") == ("christmas", "eve")
    assert slot("2027-12-25") == ("christmas", "day")
    print("  OK  国庆 / 元旦跨年 / 圣诞")

    # 计算类节日
    assert f._nth_weekday(2026, 11, 3, 4) == dt.date(2026, 11, 26)
    assert f._easter(2026) == dt.date(2026, 4, 5)
    assert f._easter(2027) == dt.date(2027, 3, 28)
    assert f._easter(2028) == dt.date(2028, 4, 16)
    assert slot("2026-11-26") == ("thanksgiving", "day")
    assert slot("2027-03-28") == ("easter", "day")
    print("  OK  感恩节 / 复活节")

    # 优先级：传统 > 法定长假 > 国际
    assert slot("2028-10-03") == ("zhongqiu", "day")        # 中秋压国庆
    assert slot("2031-10-01") == ("zhongqiu", "day")
    assert slot("2031-01-01") == ("laba", "day")            # 腊八压元旦
    assert slot("2026-04-05") == ("qingming", "day")        # 清明压复活节
    assert slot("2029-02-14") == ("spring", "day2")         # 春节压情人节
    print("  OK  重叠优先级")

    # 窗口函数
    assert f.window_of("spring", 2027) == (dt.date(2027, 2, 5), dt.date(2027, 2, 13))
    assert f.window_of("guoqing", 2027) == (dt.date(2027, 10, 1), dt.date(2027, 10, 7))
    print("  OK  窗口起止")

    # 缺年份：农历节日不猜，固定/计算节日仍可用
    assert f.active_on(dt.date(2036, 6, 19)) is None
    assert f.active_on(dt.date(2036, 10, 1)) == {
        "key": "guoqing", "name": "国庆", "phase": "day1",
        "label": "国庆首日", "offset": 0,
    }
    print("  OK  缺年份不猜农历")

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
