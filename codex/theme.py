"""Codex 大厅主题：跟随作业簿 / 经典 / 晨午宵。"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

MODE_FOLLOW = "follow_homework"
MODE_CLASSIC = "classic"
MODE_MOOD = "chenwuxiao"
THEME_MODES = (MODE_FOLLOW, MODE_CLASSIC, MODE_MOOD)
THEME_LABELS = {
    MODE_FOLLOW: "跟随作业簿",
    MODE_CLASSIC: "经典",
    MODE_MOOD: "晨午宵",
}


def homework_config_path() -> Path:
    override = os.environ.get("SHINICHI_CONFIG_DIR")
    if override:
        return Path(override) / "config.json"
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "SpellCardHomework" / "config.json"


def homework_theme() -> str:
    try:
        data = json.loads(homework_config_path().read_text(encoding="utf-8"))
    except Exception:
        return MODE_CLASSIC
    if not isinstance(data, dict):
        return MODE_CLASSIC
    if str(data.get("theme") or "") == MODE_MOOD and bool(data.get("theme_unlocked")):
        return MODE_MOOD
    return MODE_CLASSIC


def phase_for_hour(hour: int) -> str:
    if 6 <= int(hour) < 12:
        return "day"
    if 12 <= int(hour) < 18:
        return "afternoon"
    return "night"


def resolve_theme_mode(
    setting: str | None = None,
    now: dt.datetime | None = None,
) -> tuple[str, str]:
    """返回 (实际主题, 时段)；实际主题只有 classic / chenwuxiao。"""
    value = str(setting or MODE_FOLLOW).strip().lower()
    if value not in THEME_MODES:
        value = MODE_FOLLOW
    if value == MODE_CLASSIC:
        return MODE_CLASSIC, "classic"
    if value == MODE_FOLLOW:
        active = homework_theme()
        if active != MODE_MOOD:
            return MODE_CLASSIC, "classic"
    current = now or dt.datetime.now()
    return MODE_MOOD, phase_for_hour(current.hour)
