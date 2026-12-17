"""Codex 的资源与用户目录定位。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[1]


ROOT = resource_root()
ASSETS_DIR = ROOT / "assets" / "codex"
BOOKS_DIR = ROOT / "books"
SPLASH_PATH = ASSETS_DIR / "splash.png"
ICON_ICO = ASSETS_DIR / "icon.ico"
ICON_PNG = ASSETS_DIR / "icon.png"


def home_dir() -> Path:
    override = os.environ.get("SPELLCARD_CODEX_HOME")
    if override:
        base = Path(override)
    else:
        base = Path(os.environ.get("APPDATA") or str(Path.home())) / "SpellCardCodex"
    base.mkdir(parents=True, exist_ok=True)
    return base


def config_path() -> Path:
    return home_dir() / "codex.json"


def local_root() -> Path:
    """Codex 的 LocalAppData 根目录（运行时、日志、安装标记）。"""
    override = os.environ.get("SPELLCARD_CODEX_LOCAL_HOME")
    if override:
        base = Path(override)
    else:
        base = Path(os.environ.get("LOCALAPPDATA") or str(Path.home())) / "SpellCardCodex"
    base.mkdir(parents=True, exist_ok=True)
    return base


def install_marker_path() -> Path:
    return local_root() / "install.marker"


def runtime_dir() -> Path:
    override = os.environ.get("SPELLCARD_CODEX_RUNTIME")
    if override:
        base = Path(override)
    else:
        base = local_root() / "runtime"
    base.mkdir(parents=True, exist_ok=True)
    return base


def restore_request_path() -> Path:
    return runtime_dir() / "codex_restore.request"
