"""符卡作业簿的通知铃声：定位 WAV、用 winsound 播放，失败时退回系统通知音。

这些 WAV 是从符卡作业簿的 assets/sounds/toast_*.wav 复制来的原创合成铃声，
属于 12 个通知 cue。Toast XML 本身保持静音，由这里播放自定义铃声，
避免系统默认通知音和自定义音同时响。
"""
from __future__ import annotations

import os
import sys
import threading

try:
    import winsound
except Exception:  # 非 Windows 或极简环境
    winsound = None

from .config import PROJECT_ROOT

# 与符卡作业簿 modules/sound.py 的 CUE_LABELS 顺序、id、显示名保持一致。
CUE_LABELS = [
    ("hakurei_bell", "01 博麗の鈴"),
    ("spell_declare", "02 符卡宣言"),
    ("seal_complete", "03 封印完了"),
    ("youkai_warning", "04 妖怪警報"),
    ("border_open", "05 结界・開"),
    ("border_close", "06 结界・閉"),
    ("aya_extra", "07 号外"),
    ("kourindou_coin", "08 香火钱"),
    ("shrine_whisper", "09 神社囁き"),
    ("sparrow_note", "10 夜雀の音"),
    ("marisa_spark", "11 星屑"),
    ("last_word", "12 最後の一言"),
]
CUE_BY_LABEL = {label: cue for cue, label in CUE_LABELS}
LABEL_BY_CUE = {cue: label for cue, label in CUE_LABELS}
ROTATE = "rotate"
ROTATE_LABEL = "轮换全部（12种）"
SILENT_LABEL = "关闭铃声"

_lock = threading.Lock()


def _asset_dirs() -> list:
    out = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        out.append(os.path.join(meipass, "assets"))
    out.append(os.path.join(str(PROJECT_ROOT), "assets"))
    return out


def cue_path(cue: str) -> str:
    cue = (cue or "").strip()
    if not cue:
        return ""
    for base in _asset_dirs():
        path = os.path.join(base, "sounds", f"toast_{cue}.wav")
        if os.path.exists(path):
            return path
    return ""


def available(cue: str) -> bool:
    return bool(cue_path(cue))


def available_cues() -> list[str]:
    return [cue for cue, _label in CUE_LABELS if available(cue)]


def label(cue: str) -> str:
    return LABEL_BY_CUE.get(cue, cue or "")


def cue_for_label(text: str) -> str:
    return CUE_BY_LABEL.get((text or "").strip(), "")


def play_system() -> bool:
    if winsound is None:
        return False
    try:
        winsound.PlaySound(
            "SystemNotification",
            winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except Exception:
        pass
    try:
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
        return True
    except Exception:
        return False


def play(cue: str, *, fallback: bool = True) -> str:
    """播放 cue；返回 'custom' / 'system' / 'none'。"""
    cue = (cue or "").strip()
    if not cue:
        return "none"
    path = cue_path(cue)
    if not path or winsound is None:
        return "system" if (fallback and play_system()) else "none"
    try:
        with _lock:
            try:
                winsound.PlaySound(None, 0)  # 同一时间只留一条
            except Exception:
                pass
            winsound.PlaySound(
                path,
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return "custom"
    except Exception:
        return "system" if (fallback and play_system()) else "none"


def pick_cue(cfg: dict) -> str:
    """根据设置选出本次通知的 cue；rotate 时按顺序轮换全部可用铃声。"""
    if not bool(cfg.get("toast_sound", True)):
        return ""
    cues = available_cues()
    if not cues:
        return ""
    selected = str(cfg.get("toast_sound_cue") or ROTATE)
    if selected != ROTATE:
        return selected if selected in cues else ""
    try:
        index = int(cfg.get("toast_sound_index", 0) or 0)
    except Exception:
        index = 0
    return cues[index % len(cues)]


def advance_cue(cfg: dict) -> None:
    if not bool(cfg.get("toast_sound", True)):
        return
    if str(cfg.get("toast_sound_cue") or ROTATE) != ROTATE:
        return
    cues = available_cues()
    if not cues:
        return
    try:
        index = int(cfg.get("toast_sound_index", 0) or 0)
    except Exception:
        index = 0
    cfg["toast_sound_index"] = (index + 1) % len(cues)
