"""One-time migration of the old Homework updater preferences into Codex."""
from __future__ import annotations

import json
from typing import Any

from .theme import homework_config_path

_CHANNELS = {"auto", "github", "gitee"}
_MISSING = object()


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "no", "off")
    return default


def _as_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return default


def migrate_update_settings(config: dict) -> bool:
    """Copy Homework update settings once; return True when config changed.

    Repo identities are deliberately not copied: Codex uses its own release repo.
    The user's custom interval, channel, thread count, snooze and update-notification
    choice are preserved, including e.g. ``update_max_threads = 32``.
    """
    section = config.setdefault("update", {})
    if section.get("legacy_homework_migrated"):
        return False
    section["legacy_homework_migrated"] = True
    try:
        data = json.loads(homework_config_path().read_text(encoding="utf-8-sig"))
    except Exception:
        return True
    if not isinstance(data, dict):
        return True
    if "update_enabled" in data:
        section["enabled"] = _as_bool(data["update_enabled"], True)
    if "update_channel" in data and str(data["update_channel"]).lower() in _CHANNELS:
        section["channel"] = str(data["update_channel"]).lower()
    if "update_interval_hours" in data:
        section["interval_hours"] = _as_int(data["update_interval_hours"], 1, 1, 720)
    if "update_max_threads" in data:
        section["max_threads"] = _as_int(data["update_max_threads"], 8, 1, 32)
    if "toast_update" in data:
        section["notify_new_version"] = _as_bool(data["toast_update"], True)
    if "update_snooze_until" in data:
        section["snooze_until"] = _as_int(data["update_snooze_until"], 0, 0, 10**12)
    if "update_last_check" in data:
        section["last_check"] = _as_int(data["update_last_check"], 0, 0, 10**12)
    if "update_last_version" in data:
        section["last_version"] = str(data.get("update_last_version") or "")
    return True
