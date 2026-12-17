"""间隔重复调度（简化 SM-2 / Anki 风格）。

故意保持纯函数，方便测试，也方便以后替换成别的算法。
"""
from __future__ import annotations

import math

DAY = 86400.0
MIN_EASE = 1.3
TARGET_RETENTION = 0.90

TIER_NEW = "new"
TIER_SEEDED = "seeded"
TIER_RESONANCE = "resonance"
TIER_SKILLED = "skilled"
TIER_TRUE_NAME = "true_name"

TIER_LABELS = {
    TIER_NEW: "新符",
    TIER_SEEDED: "启封",
    TIER_RESONANCE: "共鸣",
    TIER_SKILLED: "熟练",
    TIER_TRUE_NAME: "真名",
}


def new_review_state(now: float) -> dict:
    """新词学完一组后的初始状态：1 天后第一次复习。"""
    return {
        "state": "review",
        "ease": 2.5,
        "interval": 1.0,
        "due_at": now + DAY,
        "reps": 0,
        "lapses": 0,
        "good_count": 0,
        "success_streak": 0,
    }


def apply_rating(state: dict, rating: str, now: float) -> dict:
    """按 认识/模糊/忘记 更新状态。

    rating: "good" | "hard" | "again"
    """
    s = dict(state)
    ease = float(s.get("ease", 2.5))
    interval = float(s.get("interval", 0.0) or 0.0)
    state_name = s.get("state", "review")
    good_count = int(s.get("good_count", 0) or 0)
    success_streak = int(s.get("success_streak", 0) or 0)
    s["last_rating"] = rating
    s["last_review_at"] = now
    if rating == "good":
        good_count += 1
        success_streak += 1
    elif rating == "again":
        success_streak = 0
    s["good_count"] = good_count
    s["success_streak"] = success_streak

    if rating == "again":
        s["ease"] = max(MIN_EASE, ease - 0.2)
        s["lapses"] = int(s.get("lapses", 0)) + 1
        s["interval"] = 0.0
        s["state"] = "learning"
        s["due_at"] = now + 10 * 60.0
        s["reps"] = int(s.get("reps", 0)) + 1
        return s

    if state_name == "learning":
        # 刚从“忘记”/拼写错误里回来：先短间隔再见。
        if rating == "hard":
            s["interval"] = 0.0
            s["state"] = "learning"
            s["ease"] = max(MIN_EASE, ease - 0.1)
            s["due_at"] = now + 30 * 60.0
        else:
            s["interval"] = 1.0
            s["state"] = "review"
            s["due_at"] = now + DAY
        s["reps"] = int(s.get("reps", 0)) + 1
        return s

    base = interval if interval > 0 else 1.0
    if rating == "hard":
        s["ease"] = max(MIN_EASE, ease - 0.15)
        s["interval"] = max(1.0, base * 1.2)
        s["state"] = "review"
        s["due_at"] = now + s["interval"] * DAY
    else:  # good
        s["interval"] = max(1.0, base * ease)
        s["state"] = "review"
        s["due_at"] = now + s["interval"] * DAY
    s["reps"] = int(s.get("reps", 0)) + 1
    return s


def tier_for_state(state: dict | None) -> str:
    """由间隔和连续成功次数推导掌握阶位；不让玩家一键跳级。"""
    if not state:
        return TIER_NEW
    state_name = state.get("state")
    if state_name == "mastered":  # 旧版本数据兼容
        return TIER_TRUE_NAME
    if state_name == "learning":
        return TIER_SEEDED
    if state_name != "review":
        return TIER_NEW
    interval = float(state.get("interval") or 0.0)
    streak = int(state.get("success_streak", 0) or 0)
    if interval >= 30.0 and streak >= 3:
        return TIER_TRUE_NAME
    if interval >= 7.0 and streak >= 2:
        return TIER_SKILLED
    if streak >= 1:
        return TIER_RESONANCE
    return TIER_SEEDED


def tier_label(state_or_tier: dict | str | None) -> str:
    if isinstance(state_or_tier, str):
        tier = state_or_tier
    else:
        tier = tier_for_state(state_or_tier)
    return TIER_LABELS.get(tier, TIER_LABELS[TIER_NEW])


def retention_for_state(state: dict | None, now: float) -> float | None:
    """估算当前保持率 R(t)=exp(-t/S)，S 由当前复习间隔换算到 90% 目标。

    只用于显示和书卷聚合曲线，不改变 due_at。learning/新词不参与估算。
    """
    if not state:
        return None
    if state.get("state") not in ("review", "mastered"):
        return None
    interval = float(state.get("interval") or 0.0)
    if interval <= 0:
        return None
    last = state.get("last_review_at") or state.get("created_at")
    if last is None:
        return None
    elapsed = max(0.0, (float(now) - float(last)) / DAY)
    stability = interval / math.log(1.0 / TARGET_RETENTION)
    return max(0.0, min(1.0, math.exp(-elapsed / stability)))
