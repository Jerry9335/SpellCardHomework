"""Codex 安装标记与安装态识别。

安装标记放在 ``%LOCALAPPDATA%\\SpellCardCodex\\install.marker``，用于让
两册书知道自己已被 Codex 安装器接管，避免它们继续登记自己的登录项。
用户数据始终留在 AppData 中，卸载程序是否会删除它们由安装器明确询问。
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Any

from .paths import ROOT, install_marker_path
from .version import APP_VERSION


def read_marker() -> dict[str, Any] | None:
    try:
        data = json.loads(install_marker_path().read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def write_marker(
    version: str = APP_VERSION,
    install_dir: str = "",
    source: str = "app",
) -> bool:
    try:
        target = install_marker_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": 1,
            "version": str(version),
            "install_dir": str(install_dir or ""),
            "installed_at": int(time.time()),
            "source": str(source or "app"),
        }
        temp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, target)
        return True
    except Exception:
        return False


def ensure_install_marker() -> dict[str, Any] | None:
    """打包版启动时补写安装标记；源码开发模式不写真实安装态。"""
    if not getattr(sys, "frozen", False):
        return None
    directory = str(os.path.dirname(os.path.abspath(sys.executable)))
    current = read_marker()
    if not current or str(current.get("version") or "") != APP_VERSION:
        write_marker(APP_VERSION, directory, "app")
        current = read_marker()
    return current


def is_setup_installed() -> bool:
    """True only when the installer (not a portable/dev run) wrote the marker."""
    marker = read_marker()
    return bool(marker and str(marker.get("source") or "") == "installer")


def current_app_dir() -> str:
    """Directory identity of the running build; used to scope first-launch notes."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return str(ROOT)
