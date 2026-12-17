"""单实例与跨进程命令交接（供 Toast 点击等入口使用）。"""
from __future__ import annotations

import ctypes
import hashlib
import os
from ctypes import wintypes
from pathlib import Path

from .config import progress_path

ERROR_ALREADY_EXISTS = 183


def _mutex_name() -> str:
    home = str(progress_path().parent).lower()
    digest = hashlib.sha1(home.encode("utf-8")).hexdigest()[:12]
    return f"Local\\SpellCardLexicon-{digest}"


def ui_mutex_name() -> str:
    return _mutex_name()


def worker_mutex_name() -> str:
    home = str(progress_path().parent).lower()
    digest = hashlib.sha1(home.encode("utf-8")).hexdigest()[:12]
    return f"Local\\SpellCardLexicon-ReminderWorker-{digest}"


def is_ui_running() -> bool:
    """只查询 UI 互斥量，不创建、不占用它。"""
    if os.name != "nt":
        return False
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        kernel32.OpenMutexW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel32.OpenMutexW(0x00100000, False, ui_mutex_name())  # SYNCHRONIZE
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True
    except Exception:
        return False


class SingleInstance:
    def __init__(self, name: str | None = None):
        self._kernel32 = None
        self.handle = None
        self.already_running = False
        if os.name != "nt":
            return
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.CreateMutexW.argtypes = [
            ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        self._kernel32.CreateMutexW.restype = ctypes.c_void_p
        self._kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        self.handle = self._kernel32.CreateMutexW(None, False, name or _mutex_name())
        self.already_running = ctypes.get_last_error() == ERROR_ALREADY_EXISTS

    def close(self):
        if self.handle and self._kernel32 is not None:
            try:
                self._kernel32.CloseHandle(self.handle)
            except Exception:
                pass
        self.handle = None


def pending_action_path() -> Path:
    return progress_path().parent / "pending_action.txt"


def write_pending_action(command: str) -> bool:
    command = (command or "").strip()
    if not command:
        return False
    try:
        path = pending_action_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        temp.write_text(command, encoding="utf-8")
        os.replace(temp, path)
        return True
    except OSError:
        return False


def take_pending_action() -> str | None:
    path = pending_action_path()
    try:
        command = path.read_text(encoding="utf-8").strip()
        path.unlink()
        return command or None
    except OSError:
        return None
