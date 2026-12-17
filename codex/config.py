"""Codex 用户配置（%APPDATA%\\SpellCardCodex\\codex.json）。"""
from __future__ import annotations

import copy
import json
import os
from typing import Any

from .paths import config_path
from .version import APP_VERSION


DEFAULTS: dict[str, Any] = {
    "schema": 1,
    "version": APP_VERSION,
    "last_book": "",
    "window": {
        "geometry": "",
        "maximized": False,
        "fullscreen": False,
    },
    "theme_mode": "follow_homework",
    "splash_enabled": True,
    "startup": {
        "enabled": True,
        "registered": False,
        "migration_done": False,
        "applied": False,
    },
    "mini": {
        "enabled": True,
        "pos": None,
        "hint_seen": False,
    },
    "background_reminders": {
        "enabled": False,
        "explicit": False,
        "default_off_version": 0,
    },
    "book_background": {
        "homework": False,
        "lexicon": False,
    },
    "update": {
        "enabled": True,
        "channel": "auto",
        "interval_hours": 1,
        "last_check": 0,
        "snooze_until": 0,
        "max_threads": 8,
        "notify_new_version": True,
        "last_version": "",
        "last_source": "",
        "last_notified_version": "",
        "last_error": "",
        "skipped_version": "",
        "repo": "Jerry9335/SpellCardHomework",
        "gitee_repo": "jerry6663/SpellCardHomework",
        "manifest_url": "",
        "pending_notes_version": "",
        "pending_notes": "",
        "notes_seen_version": "",
        "notes_seen_dir": "",
        "legacy_homework_migrated": False,
    },
    "migration": {
        "homework_run_migrated": False,
        "homework_run_found": False,
        "legacy_homework_command": "",
        "lexicon_identity_checked": False,
    },
}

# 2.0.0 早期测试版曾把默认仓库写成尚未存在的 SpellCardCodex。实际发布沿用
# 原有仓库名 SpellCardHomework（不改名）；读取旧配置时自动纠正这两个旧默认
# 值，并清掉由此产生的旧 404，用户自定义的其他仓库不动。
_LEGACY_UPDATE_REPOS = {
    "repo": ("Jerry9335/SpellCardCodex", DEFAULTS["update"]["repo"]),
    "gitee_repo": ("jerry6663/SpellCardCodex", DEFAULTS["update"]["gitee_repo"]),
}


def _merge(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(base)
    for key, value in incoming.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config() -> dict[str, Any]:
    target = config_path()
    incoming: dict[str, Any] = {}
    try:
        if target.is_file():
            parsed = json.loads(target.read_text(encoding="utf-8-sig"))
            if isinstance(parsed, dict):
                incoming = parsed
    except Exception:
        incoming = {}
    config = _merge(DEFAULTS, incoming)
    try:
        update = config.setdefault("update", {})
        repaired = False
        for key, (old, new) in _LEGACY_UPDATE_REPOS.items():
            if str(update.get(key) or "").strip() == old:
                update[key] = new
                repaired = True
        if repaired:
            # 旧默认的 404 属于配置错误，不是当前渠道故障。
            update["last_error"] = ""
    except Exception:
        pass
    # 外部文件损坏时至少保证结构可用；未知旧字段保留。
    return config


def save_config(config: dict[str, Any]) -> bool:
    try:
        target = config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, target)
        return True
    except Exception:
        return False
