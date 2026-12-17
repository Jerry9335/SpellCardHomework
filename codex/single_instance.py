"""Codex 单实例：同一时间只开一扇藏书阁大门。"""
from __future__ import annotations

import atexit
import ctypes
import os
import time
from ctypes import wintypes

from .paths import restore_request_path

ERROR_ALREADY_EXISTS = 183
MUTEX_NAME = "Local\\SpellCardCodex.SingleInstance"

_mutex = None

if os.name == "nt":
    _kernel32 = ctypes.windll.kernel32
    _kernel32.CreateMutexW.restype = wintypes.HANDLE
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
else:
    _kernel32 = None


def _multi_allowed() -> bool:
    return os.environ.get("SPELLCARD_CODEX_ALLOW_MULTI") == "1"


def begin() -> bool:
    """True = 当前进程拥有单实例；False = 已有 Codex 在运行。"""
    global _mutex
    if os.name != "nt" or _multi_allowed() or _kernel32 is None:
        return True
    try:
        handle = _kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            return True
        if _kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
            _kernel32.CloseHandle(handle)
            return False
        _mutex = handle
        atexit.register(release)
        return True
    except Exception:
        # 单实例不是启动硬依赖；API 异常时宁可放行。
        return True


def release() -> None:
    global _mutex
    if _mutex is None:
        return
    try:
        if os.name == "nt":
            ctypes.windll.kernel32.CloseHandle(_mutex)
    except Exception:
        pass
    _mutex = None


def request_restore() -> None:
    """第二个实例发现已有实例时，留下“请回到大厅”的请求。"""
    try:
        path = restore_request_path()
        temp = path.with_suffix(".tmp")
        temp.write_text(str(time.time()), encoding="ascii")
        os.replace(temp, path)
    except Exception:
        pass


def take_restore() -> float | None:
    try:
        path = restore_request_path()
        if not path.is_file():
            return None
        raw = path.read_text(encoding="ascii").strip()
        try:
            path.unlink()
        except OSError:
            pass
        return float(raw) if raw else None
    except Exception:
        return None
