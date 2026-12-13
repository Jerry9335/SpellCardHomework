# -*- coding: utf-8 -*-
"""新春祝福的纯逻辑：农历/生肖/资格/首次散列/换条，不依赖 Tk。"""
from __future__ import annotations

import hashlib
import os
from datetime import date, datetime, time as dtime

from modules import festivals

START_YEAR = 2027
MIN_MIDNIGHT = 2027


def cny_date(year: int) -> date | None:
    row = festivals.LUNAR.get(int(year))
    if not row:
        return None
    try:
        month, day = row["chunjie"]
        return date(int(year), int(month), int(day))
    except Exception:
        return None


def cny_years() -> list[int]:
    return sorted(y for y in festivals.LUNAR if int(y) >= MIN_MIDNIGHT)


def target_year(now: datetime, seen_year: int,
                start_year: int = START_YEAR) -> int | None:
    """返回本次应弹的年份；None 表示不弹。

    - 2026 及以前：不弹（2026 马年按产品决定跳过）。
    - 取“最近一个已经过去的正月初一”；如果该年已收下，则不弹。
    - 拖到下一年的正月初一之后，自动换成下一年的生肖，不补旧年。
    """
    force = str(os.environ.get("SCH_NEWYEAR_FORCE_YEAR", "") or "").strip()
    if force.isdigit():
        fy = int(force)
        if fy >= int(start_year) and int(seen_year or 0) < fy:
            return fy
        return None
    latest = None
    today = now.date()
    for y in cny_years():
        if y < int(start_year):
            continue
        d = cny_date(y)
        if d and d <= today:
            latest = y
    if latest is None:
        return None
    if int(seen_year or 0) >= latest:
        return None
    return latest


def next_cny_midnight(now: datetime) -> datetime | None:
    """严格晚于 now 的下一个正月初一 00:00；用于精确计时。"""
    for y in cny_years():
        d = cny_date(y)
        if not d:
            continue
        dt = datetime.combine(d, dtime.min)
        if dt > now:
            return dt
    return None


def seconds_to_next(now: datetime) -> float | None:
    nxt = next_cny_midnight(now)
    if nxt is None:
        return None
    return max(0.0, (nxt - now).total_seconds())


def first_variant_for(machine_code: str, year: int, count: int) -> int:
    """同一机器码 + 年份稳定；不同机器码尽量不同。"""
    count = max(1, int(count))
    raw = f"SCH-NEWYEAR|{int(year)}|{machine_code or ''}".encode("utf-8")
    h = hashlib.sha256(raw).hexdigest()
    return int(h[:8], 16) % count


def next_variant(last_variant: int, count: int) -> int:
    count = max(1, int(count))
    return (int(last_variant) + 1) % count


def resolve_show(year: int, count: int, machine_code: str,
                 first_year: int, first_variant: int,
                 last_year: int, last_variant: int) -> tuple[int, int]:
    """返回 (first, start)。

    - first：该用户该年固定的首次祝福。
    - start：本次弹窗起始条；首次用 first，之后用 last+1，保证跟上次不同。
    """
    count = max(1, int(count))
    if int(first_year or 0) != int(year) or not (0 <= int(first_variant) < count):
        first = first_variant_for(machine_code, year, count)
    else:
        first = int(first_variant)
    if int(last_year or 0) == int(year) and 0 <= int(last_variant) < count:
        start = next_variant(last_variant, count)
    else:
        start = first
    return first, start


def cny_label(year: int) -> str:
    d = cny_date(year)
    if not d:
        return f"{int(year)} · 正月初一"
    return f"{d.year} · 正月初一"
