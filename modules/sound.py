"""Toast 自定义铃声：定位 WAV、用 winsound 播放；失败时按用户要求退回系统通知音。

正常路径：Toast XML 静音 + 这里播放自定义 WAV。
找不到文件/播放失败：播放 Windows 的 SystemNotification 系统音。
"""
from __future__ import annotations

import os
import sys
import threading

try:
    import winsound
except Exception:  # 非 Windows 或极简环境
    winsound = None

# (cue, 设置里显示的名字)；顺序与试听页一致。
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

# 各通知 kind 的兜底铃声；调用点可以显式覆盖。
DEFAULT_CUES = {
    "update": "sparrow_note",
    "trial": "hakurei_bell",
    "auto": "sparrow_note",
    "balance": "kourindou_coin",
    "float": "shrine_whisper",
    "startup": "shrine_whisper",
}

_lock = threading.Lock()


def _asset_dirs() -> list[str]:
    out = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        out.append(os.path.join(meipass, "assets"))
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out.append(os.path.join(here, "assets"))
    return out


def cue_path(cue: str) -> str:
    cue = (cue or "").strip()
    if not cue:
        return ""
    for base in _asset_dirs():
        p = os.path.join(base, "sounds", f"toast_{cue}.wav")
        if os.path.exists(p):
            return p
    return ""


def available(cue: str) -> bool:
    return bool(cue_path(cue))


def label(cue: str) -> str:
    return LABEL_BY_CUE.get(cue, cue or "")


def cue_for_label(text: str) -> str:
    return CUE_BY_LABEL.get((text or "").strip(), "")


def play_system() -> bool:
    """退回系统通知音（只在自定义 WAV 缺失/失败时使用）。"""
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
