"""词书级学习计划：关卡进度、每日建议与聚合记忆保持率。

单词级间隔仍由 scheduler 管理；这里不篡改单个词的 due_at。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

DAY = 86400.0
TARGET_RETENTION = 0.90


@dataclass(frozen=True)
class BookPlan:
    total_words: int
    learned_words: int
    due_words: int
    new_words: int
    group_size: int
    daily_new: int
    total_stages: int
    current_stage: int
    remaining_words: int
    coverage: float
    estimated_days: int
    aggregate_retention: float | None
    tiers: dict[str, int]
    retention_curve: tuple[float, ...] = ()

    @property
    def stage_text(self) -> str:
        if self.total_stages <= 0:
            return "暂无关卡"
        return f"第 {self.current_stage} / {self.total_stages} 关"

    @property
    def retention_percent(self) -> str:
        if self.aggregate_retention is None:
            return "—"
        return f"{self.aggregate_retention * 100:.0f}%"


def build_book_plan(
    *,
    total_words: int,
    learned_words: int,
    due_words: int,
    new_words: int,
    group_size: int,
    daily_new: int,
    retention_values: list[float],
    tiers: dict[str, int],
    retention_curve: tuple[float, ...] = (),
) -> BookPlan:
    group = max(1, int(group_size))
    daily = max(1, int(daily_new))
    total = max(0, int(total_words))
    learned = max(0, min(int(learned_words), total))
    remaining = max(0, total - learned)
    total_stages = max(1, math.ceil(total / group)) if total else 0
    current_stage = min(total_stages, learned // group + 1) if total_stages else 0
    coverage = (learned / total) if total else 0.0
    estimated_days = math.ceil(remaining / daily) if remaining else 0
    aggregate = (sum(retention_values) / len(retention_values)) if retention_values else None
    return BookPlan(
        total_words=total,
        learned_words=learned,
        due_words=max(0, int(due_words)),
        new_words=max(0, int(new_words)),
        group_size=group,
        daily_new=daily,
        total_stages=total_stages,
        current_stage=current_stage,
        remaining_words=remaining,
        coverage=coverage,
        estimated_days=estimated_days,
        aggregate_retention=aggregate,
        tiers=dict(tiers),
        retention_curve=tuple(retention_curve),
    )


def forecast_retention(states: Iterable[dict], now: float, days: int = 8) -> tuple[float, ...]:
    """未来若干天的平均保持率投影（假设期间不复习），仅用于显示曲线。"""
    series = [0.0] * max(1, days)
    count = 0
    for state in states:
        if state.get("state") not in ("review", "mastered"):
            continue
        interval = float(state.get("interval") or 0.0)
        if interval <= 0:
            continue
        last = state.get("last_review_at") or state.get("created_at")
        if last is None:
            continue
        stability = interval / math.log(1.0 / TARGET_RETENTION)
        elapsed = max(0.0, (float(now) - float(last)) / DAY)
        for day in range(len(series)):
            series[day] += max(0.0, min(1.0, math.exp(-(elapsed + day) / stability)))
        count += 1
    if not count:
        return ()
    return tuple(value / count for value in series)
