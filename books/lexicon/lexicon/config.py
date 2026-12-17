"""配置读写。

配置与学习进度放在用户目录：
  %APPDATA%\\SpellCardLexicon\\config.json
  %APPDATA%\\SpellCardLexicon\\progress.db
可用 SPELLCARD_LEXICON_HOME 覆盖（便于测试）。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

APP_DIRNAME = "SpellCardLexicon"
APP_TITLE = "符卡单词簿"
APP_SUBTITLE = "SpellCard Lexicon"
APP_VERSION = "0.2.0"

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
else:
    PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
LEXICON_DB = DATA_DIR / "lexicon.db"

DEFAULTS = {
    "selected_book_id": 0,
    "group_size": 15,
    "detail_mode": "detailed",      # simple | detailed
    "spell_after_learn": True,
    "spell_after_review": False,
    "review_limit": 100,
    "window_geometry": "1280x720",
    "reminders_enabled": True,
    "reminder_time": "20:00",
    "reminder_quiet_start": "23:00",
    "reminder_quiet_end": "07:00",
    "reminder_max_per_day": 2,
    "reminder_interval_minutes": 240,
    "reminder_last_ts": 0.0,
    "reminder_sent_date": "",
    "reminder_sent_count": 0,
    "toast_sound": True,
    "toast_sound_cue": "rotate",
    "toast_sound_index": 0,
    "danmaku_dodging": True,
    "card_frame": "default",
    "owned_card_frames": [],
}

APP_USER_MODEL_ID = "Shinichi.SpellCardLexicon"


def home_dir() -> Path:
    override = os.environ.get("SPELLCARD_LEXICON_HOME")
    if override:
        p = Path(override)
    else:
        base = os.environ.get("APPDATA") or str(Path.home())
        p = Path(base) / APP_DIRNAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def config_path() -> Path:
    return home_dir() / "config.json"


def progress_path() -> Path:
    return home_dir() / "progress.db"


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    path = config_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            cfg.update(data)
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
