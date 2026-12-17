"""Windows Toast 通知与“记忆回廊”提醒逻辑。

当前只在主程序运行期间使用；不开机自启、不注册计划任务。
以后可由符卡秘典在开机自启时启动一个无窗口的提醒服务复用本模块。
"""
from __future__ import annotations

import datetime as dt
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import APP_USER_MODEL_ID, PROJECT_ROOT

try:  # 允许没有 winotify 的机器仍然能运行主程序
    from winotify import Notification as _WinNotification
except Exception:  # pragma: no cover - 取决于运行环境
    _WinNotification = None

_TOAST_IDENTITY_READY: bool | None = None


def _parse_hm(value: str, default: tuple[int, int]) -> tuple[int, int]:
    try:
        hour_text, minute_text = str(value).split(":", 1)
        hour = int(hour_text)
        minute = int(minute_text)
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour, minute
    except Exception:
        pass
    return default


def _minutes_now(now: dt.datetime) -> int:
    return now.hour * 60 + now.minute


def _in_quiet(now: dt.datetime, quiet_start: str, quiet_end: str) -> bool:
    start = _parse_hm(quiet_start, (23, 0))
    end = _parse_hm(quiet_end, (7, 0))
    current = _minutes_now(now)
    start_min = start[0] * 60 + start[1]
    end_min = end[0] * 60 + end[1]
    if start_min == end_min:
        return False
    if start_min < end_min:
        return start_min <= current < end_min
    return current >= start_min or current < end_min


@dataclass(frozen=True)
class ReminderStatus:
    allowed: bool
    reason: str = ""


def reminder_status(now: dt.datetime, due_count: int, cfg: dict) -> ReminderStatus:
    """判断此刻是否应该发送复习通知。只做决定，不写状态。"""
    if not cfg.get("reminders_enabled", True):
        return ReminderStatus(False, "disabled")
    if due_count <= 0:
        return ReminderStatus(False, "no_due")
    current_min = _minutes_now(now)
    daily_time = _parse_hm(cfg.get("reminder_time", "20:00"), (20, 0))
    if current_min < daily_time[0] * 60 + daily_time[1]:
        return ReminderStatus(False, "before_daily_time")
    if _in_quiet(now, cfg.get("reminder_quiet_start", "23:00"),
                 cfg.get("reminder_quiet_end", "07:00")):
        return ReminderStatus(False, "quiet_hours")
    date_key = now.date().isoformat()
    sent_date = str(cfg.get("reminder_sent_date") or "")
    sent_count = int(cfg.get("reminder_sent_count") or 0)
    if sent_date != date_key:
        sent_count = 0
    max_count = max(1, int(cfg.get("reminder_max_per_day") or 2))
    if sent_count >= max_count:
        return ReminderStatus(False, "daily_limit")
    last_ts = float(cfg.get("reminder_last_ts") or 0.0)
    interval = max(0, int(cfg.get("reminder_interval_minutes") or 240)) * 60
    if last_ts and (now.timestamp() - last_ts) < interval:
        return ReminderStatus(False, "interval")
    return ReminderStatus(True, "due")


def mark_reminder_sent(cfg: dict, now: dt.datetime) -> None:
    date_key = now.date().isoformat()
    if str(cfg.get("reminder_sent_date") or "") != date_key:
        cfg["reminder_sent_count"] = 0
    cfg["reminder_sent_date"] = date_key
    cfg["reminder_sent_count"] = int(cfg.get("reminder_sent_count") or 0) + 1
    cfg["reminder_last_ts"] = now.timestamp()


def toast_message(book: dict, plan, due_count: int) -> tuple[str, str]:
    title = f"记忆回廊 · {book.get('spell_name', '符卡单词簿')}"
    body = (
        f"已背 {plan.learned_words:,} / {plan.total_words:,} · "
        f"今天到期 {due_count:,} 词\n"
        "薄雾正在变浓，回来回收符卡吧。"
    )
    return title, body


def _start_menu_shortcut() -> Path | None:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return (Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            / "符卡单词簿.lnk")


def ensure_toast_identity() -> bool:
    """注册开始菜单身份，让 Toast 顶部显示“符卡单词簿”而不是 AUMID。

    这不是开机自启。桌面应用若没有带 AppUserModelID 的开始菜单快捷方式，
    Windows 会直接显示 AUMID 字符串。脚本本身幂等，目标未变化时很快退出。
    """
    global _TOAST_IDENTITY_READY
    if _TOAST_IDENTITY_READY is not None:
        return _TOAST_IDENTITY_READY
    if os.name != "nt":
        _TOAST_IDENTITY_READY = False
        return False
    shortcut = _start_menu_shortcut()
    script = PROJECT_ROOT / "tools" / "ensure_toast_identity.ps1"
    if not script.exists():
        _TOAST_IDENTITY_READY = bool(shortcut and shortcut.exists())
        return _TOAST_IDENTITY_READY
    try:
        subprocess.run(
            [
                "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(script),
            ],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=40, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass
    _TOAST_IDENTITY_READY = bool(shortcut and shortcut.exists())
    return _TOAST_IDENTITY_READY


def show_toast(title: str, message: str, launch: str = "",
               icon: str | Path | None = None, sound: str = "") -> bool:
    """发送一条 Windows Toast；没有 winotify 时返回 False。"""
    if _WinNotification is None:
        return False
    ensure_toast_identity()
    icon_path = str(icon or (PROJECT_ROOT / "assets" / "icon.png"))
    try:
        notification = _WinNotification(
            app_id=APP_USER_MODEL_ID,
            title=title,
            msg=message,
            icon=icon_path,
            duration="short",
            launch=launch,
        )
        notification.show()
        if sound:
            from . import sound as _sound
            _sound.play(sound)
        return True
    except Exception:
        return False


def show_test_toast(sound: str = "") -> bool:
    return show_toast(
        "符卡单词簿 · 记忆回廊",
        "这是一条测试通知；到期时会提醒你回来复习。",
        sound=sound,
    )
