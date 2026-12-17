"""节令日期与窗口：农历/节气逐年表 + 节日窗口/阶段。

窗口按「节令」而不是官方调休；日期表覆盖 2026–2035，缺失年份的农历节日
直接不参与（宁可不显示，也不瞎猜）。
"""
from __future__ import annotations

import datetime as dt
from datetime import date, timedelta

TZ = dt.timezone(timedelta(hours=8))

# 每年农历节日对应的公历日期（月, 日）。
# 腊八/小年按「该公历年的日期」存放（来自上一农历年的腊月）。
LUNAR = {
    2026: {"chuxi": (2, 16), "chunjie": (2, 17), "yuanxiao": (3, 3), "longtai": (3, 20),
           "qingming": (4, 5), "duanwu": (6, 19), "qixi": (8, 19), "zhongyuan": (8, 27),
           "zhongqiu": (9, 25), "chongyang": (10, 18), "dongzhi": (12, 22),
           "laba": (1, 26), "xiaonian": (2, 10)},
    2027: {"chuxi": (2, 5), "chunjie": (2, 6), "yuanxiao": (2, 20), "longtai": (3, 9),
           "qingming": (4, 5), "duanwu": (6, 9), "qixi": (8, 8), "zhongyuan": (8, 16),
           "zhongqiu": (9, 15), "chongyang": (10, 8), "dongzhi": (12, 22),
           "laba": (1, 15), "xiaonian": (1, 30)},
    2028: {"chuxi": (1, 25), "chunjie": (1, 26), "yuanxiao": (2, 9), "longtai": (2, 26),
           "qingming": (4, 4), "duanwu": (5, 28), "qixi": (8, 26), "zhongyuan": (9, 3),
           "zhongqiu": (10, 3), "chongyang": (10, 26), "dongzhi": (12, 21),
           "laba": (1, 4), "xiaonian": (1, 19)},
    2029: {"chuxi": (2, 12), "chunjie": (2, 13), "yuanxiao": (2, 27), "longtai": (3, 16),
           "qingming": (4, 4), "duanwu": (6, 16), "qixi": (8, 16), "zhongyuan": (8, 24),
           "zhongqiu": (9, 22), "chongyang": (10, 16), "dongzhi": (12, 21),
           "laba": (1, 22), "xiaonian": (2, 6)},
    2030: {"chuxi": (2, 2), "chunjie": (2, 3), "yuanxiao": (2, 17), "longtai": (3, 5),
           "qingming": (4, 5), "duanwu": (6, 5), "qixi": (8, 5), "zhongyuan": (8, 13),
           "zhongqiu": (9, 12), "chongyang": (10, 5), "dongzhi": (12, 22),
           "laba": (1, 11), "xiaonian": (1, 26)},
    2031: {"chuxi": (1, 22), "chunjie": (1, 23), "yuanxiao": (2, 6), "longtai": (2, 22),
           "qingming": (4, 5), "duanwu": (6, 24), "qixi": (8, 24), "zhongyuan": (9, 1),
           "zhongqiu": (10, 1), "chongyang": (10, 24), "dongzhi": (12, 22),
           "laba": (1, 1), "xiaonian": (1, 16)},
    2032: {"chuxi": (2, 10), "chunjie": (2, 11), "yuanxiao": (2, 25), "longtai": (3, 13),
           "qingming": (4, 4), "duanwu": (6, 12), "qixi": (8, 12), "zhongyuan": (8, 20),
           "zhongqiu": (9, 19), "chongyang": (10, 12), "dongzhi": (12, 21),
           "laba": (1, 20), "xiaonian": (2, 4)},
    2033: {"chuxi": (1, 30), "chunjie": (1, 31), "yuanxiao": (2, 14), "longtai": (3, 2),
           "qingming": (4, 4), "duanwu": (6, 1), "qixi": (8, 1), "zhongyuan": (8, 9),
           "zhongqiu": (9, 8), "chongyang": (10, 1), "dongzhi": (12, 21),
           "laba": (1, 8), "xiaonian": (1, 23)},
    2034: {"chuxi": (2, 18), "chunjie": (2, 19), "yuanxiao": (3, 5), "longtai": (3, 21),
           "qingming": (4, 5), "duanwu": (6, 20), "qixi": (8, 20), "zhongyuan": (8, 28),
           "zhongqiu": (9, 27), "chongyang": (10, 20), "dongzhi": (12, 22),
           "laba": (1, 27), "xiaonian": (2, 11)},
    2035: {"chuxi": (2, 7), "chunjie": (2, 8), "yuanxiao": (2, 22), "longtai": (3, 11),
           "qingming": (4, 5), "duanwu": (6, 10), "qixi": (8, 10), "zhongyuan": (8, 18),
           "zhongqiu": (9, 16), "chongyang": (10, 9), "dongzhi": (12, 22),
           "laba": (1, 16), "xiaonian": (1, 31)},
}

# 优先级从高到低：传统节日 > 法定长假 > 国际节日。
FESTIVALS = [
    {"key": "spring", "name": "春节", "anchor": "chunjie", "window": (-1, 7),
     "phases": [("eve", "除夕", -1, -1), ("day1", "正月初一", 0, 0),
                ("day2", "正月初二", 1, 1), ("day3", "正月初三", 2, 2),
                ("day4", "正月初四", 3, 3), ("day5", "正月初五", 4, 4),
                ("day6", "正月初六", 5, 5), ("day7", "正月初七", 6, 6),
                ("day8", "正月初八", 7, 7)]},
    {"key": "yuanxiao", "name": "元宵", "anchor": "yuanxiao", "window": (-1, 1),
     "phases": [("eve", "正月十四", -1, -1), ("day", "正月十五", 0, 0),
                ("after", "正月十六", 1, 1)]},
    {"key": "hanshi", "name": "寒食", "anchor": "@hanshi", "window": (0, 0),
     "phases": [("day", "寒食", 0, 0)]},
    {"key": "qingming", "name": "清明", "anchor": "qingming", "window": (0, 2),
     "phases": [("day", "清明当天", 0, 0), ("next", "清明次日", 1, 1),
                ("last", "清明第三天", 2, 2)]},
    {"key": "duanwu", "name": "端午", "anchor": "duanwu", "window": (-1, 1),
     "phases": [("eve", "五月初四", -1, -1), ("day", "五月初五", 0, 0),
                ("after", "五月初六", 1, 1)]},
    {"key": "qixi", "name": "七夕", "anchor": "qixi", "window": (0, 0),
     "phases": [("day", "七夕", 0, 0)]},
    {"key": "zhongyuan", "name": "中元", "anchor": "zhongyuan", "window": (0, 0),
     "phases": [("day", "中元", 0, 0)]},
    {"key": "zhongqiu", "name": "中秋", "anchor": "zhongqiu", "window": (-1, 1),
     "phases": [("eve", "八月十四", -1, -1), ("day", "八月十五", 0, 0),
                ("after", "八月十六", 1, 1)]},
    {"key": "chongyang", "name": "重阳", "anchor": "chongyang", "window": (0, 0),
     "phases": [("day", "重阳", 0, 0)]},
    {"key": "dongzhi", "name": "冬至", "anchor": "dongzhi", "window": (0, 0),
     "phases": [("day", "冬至", 0, 0)]},
    {"key": "laba", "name": "腊八", "anchor": "laba", "window": (0, 0),
     "phases": [("day", "腊八", 0, 0)]},
    {"key": "xiaonian", "name": "小年", "anchor": "xiaonian", "window": (0, 0),
     "phases": [("day", "小年", 0, 0)]},
    {"key": "longtai", "name": "龙抬头", "anchor": "longtai", "window": (0, 0),
     "phases": [("day", "龙抬头", 0, 0)]},
    {"key": "guoqing", "name": "国庆", "anchor": "@solar:10-1", "window": (0, 6),
     "phases": [("day1", "国庆首日", 0, 0), ("day2", "国庆第 2 天", 1, 1),
                ("day3", "国庆第 3 天", 2, 2), ("day4", "国庆第 4 天", 3, 3),
                ("day5", "国庆第 5 天", 4, 4), ("day6", "国庆第 6 天", 5, 5),
                ("day7", "国庆第 7 天", 6, 6)]},
    {"key": "yuandan", "name": "元旦", "anchor": "@solar:12-31", "window": (0, 2),
     "phases": [("eve", "元旦前夕", 0, 0), ("day", "元旦", 1, 1),
                ("after", "元旦次日", 2, 2)]},
    {"key": "laodong", "name": "劳动节", "anchor": "@solar:5-1", "window": (0, 0),
     "phases": [("day", "劳动节", 0, 0)]},
    {"key": "christmas", "name": "圣诞", "anchor": "@solar:12-24", "window": (0, 1),
     "phases": [("eve", "平安夜", 0, 0), ("day", "圣诞", 1, 1)]},
    {"key": "valentine", "name": "情人节", "anchor": "@solar:2-14", "window": (0, 0),
     "phases": [("day", "情人节", 0, 0)]},
    {"key": "halloween", "name": "万圣节", "anchor": "@solar:10-31", "window": (0, 0),
     "phases": [("day", "万圣节", 0, 0)]},
    {"key": "thanksgiving", "name": "感恩节", "anchor": "@thanksgiving", "window": (0, 0),
     "phases": [("day", "感恩节", 0, 0)]},
    {"key": "easter", "name": "复活节", "anchor": "@easter", "window": (0, 0),
     "phases": [("day", "复活节", 0, 0)]},
]


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """某月第 n 个星期几（weekday: 周一=0）。"""
    first = date(year, month, 1)
    shift = (weekday - first.weekday()) % 7
    return first + timedelta(days=shift + 7 * (n - 1))


def _easter(year: int) -> date:
    """匿名格里高利算法求复活节。"""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _anchor(fest: dict, year: int) -> date | None:
    anchor = fest["anchor"]
    if anchor.startswith("@solar:"):
        mm, dd = anchor.split(":", 1)[1].split("-")
        return date(year, int(mm), int(dd))
    if anchor == "@thanksgiving":
        return _nth_weekday(year, 11, 3, 4)      # 11 月第 4 个周四
    if anchor == "@easter":
        return _easter(year)
    data = LUNAR.get(year)
    if not data:
        return None
    if anchor == "@hanshi":
        qm = data.get("qingming")
        return date(year, *qm) - timedelta(days=1) if qm else None
    if anchor not in data:
        return None
    return date(year, *data[anchor])


def active_on(day: date) -> dict | None:
    """返回当天的节日与阶段；没有节日返回 None。"""
    for fest in FESTIVALS:
        for year in (day.year, day.year - 1, day.year + 1):
            anchor = _anchor(fest, year)
            if anchor is None:
                continue
            lo, hi = fest["window"]
            start = anchor + timedelta(days=lo)
            end = anchor + timedelta(days=hi)
            if not (start <= day <= end):
                continue
            offset = (day - anchor).days
            for key, label, p_lo, p_hi in fest["phases"]:
                if p_lo <= offset <= p_hi:
                    return {"key": fest["key"], "name": fest["name"],
                            "phase": key, "label": label, "offset": offset}
            return None
    return None


def window_of(key: str, year: int) -> tuple[date, date] | None:
    """测试/调试用：某年某节日的窗口起止。"""
    for fest in FESTIVALS:
        if fest["key"] != key:
            continue
        anchor = _anchor(fest, year)
        if anchor is None:
            return None
        lo, hi = fest["window"]
        return anchor + timedelta(days=lo), anchor + timedelta(days=hi)
    return None
