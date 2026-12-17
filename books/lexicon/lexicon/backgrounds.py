"""晨 / 午 / 宵 背景和时段判断。

时段采用和作业簿相同的划分：
  06:00–11:59 晨
  12:00–17:59 午
  18:00–05:59 宵
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from .config import PROJECT_ROOT

DAY_START = 6
AFTERNOON_START = 12
NIGHT_START = 18

PHASES = ("morning", "afternoon", "night")
PHASE_LABELS = {"morning": "晨", "afternoon": "午", "night": "宵"}
PHASE_FILES = {"morning": "晨.jpg", "afternoon": "午.jpg", "night": "宵.jpg"}


def phase_for_hour(hour: int) -> str:
    if DAY_START <= hour < AFTERNOON_START:
        return "morning"
    if AFTERNOON_START <= hour < NIGHT_START:
        return "afternoon"
    return "night"


def phase_for_now(now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now()
    return phase_for_hour(now.hour)


def background_dir() -> Path:
    return PROJECT_ROOT / "Photos"


def background_path(phase: str) -> Path:
    return background_dir() / PHASE_FILES[phase]
