"""Codex 开机自启：HKCU 登录项（Run），用户级，不需要管理员。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "SpellCardCodex"
LEGACY_HOMEWORK_VALUE = "SpellCardHomework"


def _pythonw() -> str:
    exe = sys.executable or ""
    if os.path.basename(exe).lower() == "python.exe":
        candidate = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(candidate):
            return candidate
    return exe


def command(app_py: str) -> str:
    if getattr(sys, "frozen", False):
        parts = [sys.executable, "--autostart"]
    else:
        parts = [_pythonw(), os.path.abspath(app_py), "--autostart"]
    return subprocess.list2cmdline(parts)


def _winreg():
    import winreg  # noqa: PLC0415
    return winreg


def current(value_name: str = VALUE_NAME) -> str:
    try:
        wr = _winreg()
        with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_READ) as key:
            value, _type = wr.QueryValueEx(key, str(value_name))
            return str(value or "")
    except Exception:
        return ""


def is_enabled() -> bool:
    return bool(current())


def sync(enabled: bool, app_py: str) -> tuple[bool, str]:
    if os.environ.get("SPELLCARD_CODEX_NO_AUTOSTART") == "1":
        return True, "已跳过（测试环境）"
    try:
        wr = _winreg()
        if enabled:
            cmd = command(app_py)
            with wr.CreateKeyEx(
                wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_SET_VALUE | wr.KEY_QUERY_VALUE
            ) as key:
                wr.SetValueEx(key, VALUE_NAME, 0, wr.REG_SZ, cmd)
            if current() != cmd:
                return False, "写入后校验不一致"
            return True, cmd
        try:
            with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_SET_VALUE) as key:
                wr.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            pass
        return True, "已移除"
    except Exception as exc:
        return False, str(exc)[:200]


def delete_value(value_name: str) -> tuple[bool, str]:
    """删除指定 HKCU Run 值；值不存在视为成功。"""
    if os.environ.get("SPELLCARD_CODEX_NO_AUTOSTART") == "1":
        return True, "已跳过（测试环境）"
    try:
        wr = _winreg()
        try:
            with wr.OpenKey(wr.HKEY_CURRENT_USER, RUN_KEY, 0, wr.KEY_SET_VALUE) as key:
                wr.DeleteValue(key, str(value_name))
        except FileNotFoundError:
            pass
        return True, "已移除"
    except Exception as exc:
        return False, str(exc)[:200]


def migrate_legacy_homework(app_py: str) -> dict[str, object]:
    """把旧的 ``SpellCardHomework`` 登录项一次性迁到 Codex。

    迁移只在旧值存在时写入 Codex 项；没有旧值时绝不凭空新增自启。
    先写好 Codex 项，再删除旧项；删除失败则撤回新值，避免双自启。
    """
    legacy_command = current(LEGACY_HOMEWORK_VALUE)
    result: dict[str, object] = {
        "found": bool(legacy_command),
        "legacy_command": legacy_command,
        "migrated": False,
        "ok": True,
        "message": "",
    }
    if not legacy_command:
        result["message"] = "未发现旧作业簿登录项"
        return result
    if os.environ.get("SPELLCARD_CODEX_NO_AUTOSTART") == "1":
        result["message"] = "已跳过（测试环境）"
        return result
    ok, message = sync(True, app_py)
    if not ok:
        result["ok"] = False
        result["message"] = f"写入符卡 Codex 登录项失败：{message}"
        return result
    removed, removed_message = delete_value(LEGACY_HOMEWORK_VALUE)
    if not removed:
        # 旧项还在会形成两个自启入口，把刚写入的 Codex 项撤回。
        sync(False, app_py)
        result["ok"] = False
        result["message"] = f"删除旧作业簿登录项失败：{removed_message}"
        return result
    result["migrated"] = True
    result["message"] = "已迁移到符卡 Codex 登录项"
    return result
