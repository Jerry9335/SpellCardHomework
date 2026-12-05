"""开机自启：HKCU 登录项（Run），用户级，不需要管理员。

只负责注册表读写与命令生成；不碰界面、不碰答题。
"""
from __future__ import annotations

import os
import subprocess
import sys

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "SpellCardHomework"


def _pythonw() -> str:
    exe = sys.executable or ""
    base = os.path.basename(exe).lower()
    if base == "python.exe":
        candidate = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(candidate):
            return candidate
    return exe


def command(app_py: str) -> str:
    """生成登录项命令：打包用 exe，源码用 pythonw + app.pyw。"""
    if getattr(sys, "frozen", False):
        parts = [sys.executable, "--autostart"]
    else:
        parts = [_pythonw(), os.path.abspath(app_py), "--autostart"]
    return subprocess.list2cmdline(parts)


def _winreg():
    import winreg  # noqa: PLC0415
    return winreg


def current(value_name: str = VALUE_NAME) -> str:
    """读当前登记的登录项命令；没有/读不到返回空串。"""
    try:
        wr = _winreg()
        with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_READ) as key:
            val, _typ = wr.QueryValueEx(key, value_name)
            return str(val or "")
    except Exception:
        return ""


def is_enabled(value_name: str = VALUE_NAME) -> bool:
    return bool(current(value_name))


def sync(enabled: bool, app_py: str, *, value_name: str = VALUE_NAME) -> tuple[bool, str]:
    """按开关写/删 Run 项；返回 (成功, 说明)。"""
    if os.environ.get("SHINICHI_NO_AUTOSTART") == "1" and value_name == VALUE_NAME:
        return True, "已跳过（测试环境）"
    try:
        wr = _winreg()
        if enabled:
            cmd = command(app_py)
            with wr.CreateKeyEx(wr.HKEY_CURRENT_USER, RUN_KEY, 0,
                                wr.KEY_SET_VALUE | wr.KEY_QUERY_VALUE) as key:
                wr.SetValueEx(key, value_name, 0, wr.REG_SZ, cmd)
            got = current(value_name)
            if got != cmd:
                return False, "写入后校验不一致"
            return True, cmd
        try:
            with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_SET_VALUE) as key:
                wr.DeleteValue(key, value_name)
        except FileNotFoundError:
            pass
        return True, "已移除"
    except Exception as exc:
        return False, str(exc)[:200]


def status(app_py: str, *, value_name: str = VALUE_NAME) -> str:
    """给设置页看的一行状态。"""
    cur = current(value_name)
    if not cur:
        return "未登记"
    return "已登记" if cur == command(app_py) else "已登记（路径与当前不同）"
