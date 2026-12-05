#!/usr/bin/env python3
"""生成符卡作业簿的 Toast 铃声（和风电子/神社铃，原创合成）。

只依赖标准库；输出 44.1kHz / 16-bit / 单声道 WAV，
同时生成 tools/ringtones_preview.html 和 tools/ringtones_demo.wav。

这一步只是试听素材，还没有接入 Toast。
"""
from __future__ import annotations

import array
import html
import math
import os
import random
import re
import wave

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS = os.path.join(ROOT, "assets", "sounds")
TOOLS = os.path.join(ROOT, "tools")

NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note_freq(name: str) -> float:
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", name.strip())
    if not m:
        raise ValueError(f"bad note: {name}")
    letter, accidental, octave = m.group(1).upper(), m.group(2), int(m.group(3))
    semitone = NOTE_BASE[letter]
    if accidental == "#":
        semitone += 1
    elif accidental == "b":
        semitone -= 1
    midi = (octave + 1) * 12 + semitone
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def n_of(seconds: float) -> int:
    return max(1, int(round(seconds * SR)))


def add(buf: list[float], at: float, sig: list[float], gain: float = 1.0) -> None:
    start = int(round(at * SR))
    for i, v in enumerate(sig):
        j = start + i
        if 0 <= j < len(buf):
            buf[j] += v * gain


def fade(sig: list[float], seconds: float = 0.005) -> list[float]:
    n = n_of(seconds)
    n = min(n, len(sig) // 2)
    if n <= 1:
        return sig
    out = list(sig)
    for i in range(n):
        g = i / (n - 1)
        out[i] *= g
        out[-1 - i] *= g
    return out


def lowpass(sig: list[float], cutoff: float) -> list[float]:
    a = math.exp(-2.0 * math.pi * cutoff / SR)
    y = 0.0
    out = []
    for x in sig:
        y = (1.0 - a) * x + a * y
        out.append(y)
    return out


def reverb(sig: list[float], wet: float = 0.12) -> list[float]:
    out = list(sig)
    n = len(out)
    for delay_ms, g in ((29.7, 0.30), (37.1, 0.22), (43.1, 0.15)):
        d = int(SR * delay_ms / 1000.0)
        if d <= 0 or d >= n:
            continue
        amp = g * wet / 0.12
        for i in range(d, n):
            out[i] += out[i - d] * amp
    return out


def normalize(sig: list[float], peak: float = 0.84) -> list[float]:
    m = max(1e-9, max(abs(x) for x in sig))
    return [x * peak / m for x in sig]


def bell(f: float, dur: float, amp: float = 1.0) -> list[float]:
    n = n_of(dur)
    out = [0.0] * n
    partials = ((1.0, 1.0, 3.0), (2.76, 0.52, 4.6),
                (5.40, 0.26, 6.4), (8.93, 0.11, 9.0))
    for ratio, g, decay in partials:
        ff = f * ratio
        w = 2.0 * math.pi * ff / SR
        for i in range(n):
            t = i / SR
            out[i] += g * math.exp(-decay * t) * math.sin(w * i)
    atk = n_of(0.006)
    for i in range(min(atk, n)):
        out[i] *= i / atk
    return [x * amp for x in out]


def pluck(f: float, dur: float, amp: float = 1.0,
          decay: float = 0.997, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    n = n_of(dur)
    delay = max(2, int(SR / f))
    buf = [rng.uniform(-1.0, 1.0) for _ in range(delay)]
    out = [0.0] * n
    for i in range(n):
        j = i % delay
        v = 0.5 * (buf[j] + buf[(j + 1) % delay]) * decay
        buf[j] = v
        out[i] = v
    # 指甲/拨片的一点起音
    for i in range(min(n, n_of(0.004))):
        out[i] += rng.uniform(-0.15, 0.15) * (1.0 - i / max(1, n_of(0.004)))
    return [x * amp for x in out]


def marimba(f: float, dur: float, amp: float = 1.0) -> list[float]:
    n = n_of(dur)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-6.5 * t)
        out.append(env * (math.sin(2 * math.pi * f * t)
                          + 0.25 * math.sin(2 * math.pi * 4.0 * f * t)))
    atk = n_of(0.003)
    for i in range(min(atk, n)):
        out[i] *= i / atk
    return [x * amp for x in out]


def flute(f: float, dur: float, amp: float = 1.0, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    n = n_of(dur)
    out = []
    for i in range(n):
        t = i / SR
        atk = min(1.0, t / 0.035)
        rel = min(1.0, (dur - t) / 0.08)
        env = max(0.0, min(atk, rel))
        breath = rng.uniform(-1.0, 1.0) * 0.025
        vib = 1.0 + 0.004 * math.sin(2 * math.pi * 5.2 * t)
        out.append(env * (math.sin(2 * math.pi * f * vib * t)
                          + 0.08 * math.sin(2 * math.pi * 2.0 * f * t)
                          + breath))
    return [x * amp for x in out]


def taiko(f0: float = 110.0, dur: float = 0.5, amp: float = 1.0,
          seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    n = n_of(dur)
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        f = f0 * math.exp(-7.0 * t) + 44.0
        phase += 2.0 * math.pi * f / SR
        env = math.exp(-5.0 * t)
        thump = rng.uniform(-1.0, 1.0) * 0.28 * math.exp(-22.0 * t)
        out.append((math.sin(phase) + thump) * env)
    return [x * amp for x in out]


def whoosh(dur: float, rising: bool = True, amp: float = 1.0,
           seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    n = n_of(dur)
    out = []
    y = 0.0
    for i in range(n):
        u = i / max(1, n - 1)
        env = math.sin(math.pi * u) ** 2
        cutoff = 300.0 + (3800.0 if rising else -280.0) * u
        a = math.exp(-2.0 * math.pi * max(120.0, cutoff) / SR)
        x = rng.uniform(-1.0, 1.0)
        y = (1.0 - a) * x + a * y
        out.append(y * env)
    return [x * amp for x in out]


def paper(dur: float = 0.35, amp: float = 1.0, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    n = n_of(dur)
    out = []
    y = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        env = math.exp(-5.0 * u) * (0.6 + 0.4 * math.sin(2 * math.pi * 14 * t) ** 2)
        a = math.exp(-2.0 * math.pi * 2600.0 / SR)
        y = (1.0 - a) * rng.uniform(-1.0, 1.0) + a * y
        out.append(y * env)
    return [x * amp for x in out]


def coin(f: float, amp: float = 1.0) -> list[float]:
    n = n_of(0.32)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-14.0 * t)
        out.append(env * (math.sin(2 * math.pi * f * t)
                          + 0.45 * math.sin(2 * math.pi * f * 2.01 * t)
                          + 0.2 * math.sin(2 * math.pi * f * 3.02 * t)))
    atk = n_of(0.002)
    for i in range(min(atk, n)):
        out[i] *= i / atk
    return [x * amp for x in out]


def low_tone(f: float, dur: float, amp: float = 1.0) -> list[float]:
    n = n_of(dur)
    out = []
    for i in range(n):
        t = i / SR
        env = math.exp(-3.2 * t) * min(1.0, t / 0.006)
        out.append(env * math.sin(2 * math.pi * f * t))
    return [x * amp for x in out]


def buffer(seconds: float) -> list[float]:
    return [0.0] * n_of(seconds)


def finish(sig: list[float], cutoff: float = 11500.0,
           wet: float = 0.12, peak: float = 0.84) -> list[float]:
    sig = lowpass(sig, cutoff)
    sig = reverb(sig, wet)
    sig = normalize(sig, peak)
    return fade(sig, 0.006)


# ---------------------------------------------------------------- 具体铃声

def hakurei_bell() -> list[float]:
    buf = buffer(0.9)
    add(buf, 0.00, bell(note_freq("D3"), 0.8, 0.55))
    add(buf, 0.03, bell(note_freq("D5"), 0.45, 0.22))
    add(buf, 0.13, bell(note_freq("A5"), 0.40, 0.18))
    add(buf, 0.23, bell(note_freq("D6"), 0.35, 0.13))
    return finish(buf, 12000.0, 0.16)


def spell_declare() -> list[float]:
    buf = buffer(1.4)
    seq = ["D4", "E4", "G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5", "D6"]
    for i, name in enumerate(seq):
        f = note_freq(name)
        add(buf, i * 0.085, pluck(f, 0.5, 0.30, seed=11 + i), 0.9)
        add(buf, i * 0.085, bell(f * 2, 0.22, 0.045), 0.6)
    add(buf, 0.06, whoosh(0.95, rising=True, amp=0.10, seed=3), 0.8)
    add(buf, 1.00, bell(note_freq("D5"), 0.38, 0.22))
    add(buf, 1.00, bell(note_freq("A5"), 0.34, 0.16))
    add(buf, 1.04, low_tone(note_freq("D3"), 0.35, 0.25))
    return finish(buf, 11500.0, 0.14)


def seal_complete() -> list[float]:
    buf = buffer(1.7)
    seq = ["D4", "G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5", "D6"]
    for i, name in enumerate(seq):
        f = note_freq(name)
        add(buf, i * 0.10, pluck(f, 0.55, 0.28, seed=31 + i), 0.9)
    for i, name in enumerate(["D5", "A5", "D6"]):
        add(buf, 1.02 + i * 0.05, bell(note_freq(name), 0.5, 0.18))
    add(buf, 1.02, low_tone(note_freq("D3"), 0.45, 0.26))
    for i, name in enumerate(["D6", "E6", "A6"]):
        add(buf, 1.15 + i * 0.07, marimba(note_freq(name), 0.22, 0.08))
    return finish(buf, 12000.0, 0.18)


def youkai_warning() -> list[float]:
    buf = buffer(1.1)
    add(buf, 0.00, taiko(120.0, 0.45, 0.45, seed=7))
    add(buf, 0.42, taiko(95.0, 0.5, 0.38, seed=8))
    add(buf, 0.12, bell(note_freq("E5"), 0.45, 0.15))
    add(buf, 0.16, bell(note_freq("F5"), 0.40, 0.12))
    add(buf, 0.55, pluck(note_freq("B4"), 0.45, 0.22, seed=17))
    add(buf, 0.65, pluck(note_freq("F4"), 0.45, 0.20, seed=18))
    return finish(buf, 7000.0, 0.10, peak=0.80)


def border_open() -> list[float]:
    buf = buffer(1.2)
    add(buf, 0.00, whoosh(0.95, rising=True, amp=0.30, seed=21))
    add(buf, 0.45, bell(note_freq("D5"), 0.45, 0.20))
    add(buf, 0.60, bell(note_freq("A5"), 0.40, 0.16))
    add(buf, 0.73, bell(note_freq("D6"), 0.32, 0.10))
    add(buf, 0.50, low_tone(note_freq("D3"), 0.35, 0.20))
    return finish(buf, 12000.0, 0.16)


def border_close() -> list[float]:
    buf = buffer(1.0)
    add(buf, 0.00, whoosh(0.70, rising=False, amp=0.28, seed=22))
    add(buf, 0.42, bell(note_freq("D4"), 0.42, 0.22))
    add(buf, 0.55, bell(note_freq("A4"), 0.38, 0.14))
    add(buf, 0.62, low_tone(note_freq("D3"), 0.30, 0.20))
    return finish(buf, 9000.0, 0.14)


def aya_extra() -> list[float]:
    buf = buffer(1.0)
    add(buf, 0.00, paper(0.38, 0.26, seed=41))
    add(buf, 0.16, pluck(note_freq("G5"), 0.38, 0.28, seed=42))
    add(buf, 0.34, pluck(note_freq("D6"), 0.45, 0.30, seed=43))
    add(buf, 0.36, bell(note_freq("D6"), 0.30, 0.12))
    add(buf, 0.52, paper(0.25, 0.14, seed=44))
    return finish(buf, 12000.0, 0.12)


def kourindou_coin() -> list[float]:
    buf = buffer(0.8)
    for i, f in enumerate((2093.0, 2637.0, 3136.0, 2349.0)):
        add(buf, i * 0.065, coin(f, 0.30 if i < 3 else 0.18))
    add(buf, 0.02, bell(note_freq("D6"), 0.25, 0.08))
    return finish(buf, 14000.0, 0.10)


def shrine_whisper() -> list[float]:
    buf = buffer(0.8)
    add(buf, 0.00, flute(note_freq("D5"), 0.40, 0.30, seed=51))
    add(buf, 0.28, flute(note_freq("A5"), 0.45, 0.26, seed=52))
    add(buf, 0.42, bell(note_freq("D6"), 0.30, 0.06))
    return finish(buf, 9000.0, 0.12, peak=0.62)


def sparrow_note() -> list[float]:
    buf = buffer(1.1)
    for i, name in enumerate(["B5", "G5", "D5"]):
        add(buf, i * 0.18, marimba(note_freq(name), 0.45, 0.30))
    add(buf, 0.10, flute(note_freq("D6"), 0.30, 0.10, seed=61))
    return finish(buf, 10000.0, 0.12, peak=0.72)


def marisa_spark() -> list[float]:
    buf = buffer(1.0)
    for i, name in enumerate(["D6", "A6", "E7", "B6", "A6", "D6"]):
        add(buf, i * 0.065, pluck(note_freq(name), 0.35, 0.22, seed=71 + i), 0.9)
        add(buf, i * 0.065, bell(note_freq(name), 0.20, 0.04))
    add(buf, 0.10, whoosh(0.55, rising=False, amp=0.10, seed=72))
    add(buf, 0.52, bell(note_freq("D6"), 0.35, 0.10))
    return finish(buf, 13000.0, 0.12)


def last_word() -> list[float]:
    buf = buffer(2.1)
    add(buf, 0.00, taiko(110.0, 0.5, 0.35, seed=81))
    seq = ["D4", "G4", "A4", "B4", "D5", "E5", "G5", "A5", "B5", "D6"]
    for i, name in enumerate(seq):
        f = note_freq(name)
        add(buf, 0.10 + i * 0.085, pluck(f, 0.55, 0.26, seed=82 + i), 0.9)
    for i, name in enumerate(["D5", "A5", "D6"]):
        add(buf, 1.05 + i * 0.06, bell(note_freq(name), 0.55, 0.20))
    add(buf, 1.05, low_tone(note_freq("D3"), 0.6, 0.28))
    add(buf, 1.25, taiko(90.0, 0.5, 0.25, seed=83))
    return finish(buf, 11500.0, 0.20, peak=0.82)


# cue, 中文, 英文, 角色/意象, 建议用途, 时长, 可选, 描述
RINGTONES = [
    {"cue": "hakurei_bell", "zh": "博麗の鈴", "en": "Hakurei Bell",
     "role": "灵梦 / 神社", "use": "试用/结界提醒、需要庄重感的提示", "dur": 0.9,
     "optional": False, "desc": "低频神社铃打底，高音三连铃收尾；安静但压得住场。"},
    {"cue": "spell_declare", "zh": "符卡宣言", "en": "Spell Declare",
     "role": "灵梦 / 退治开始", "use": "全自动退治开始", "dur": 1.4,
     "optional": False, "desc": "D 阳音阶上行十六分琶音 + 铃音层，像在宣言一张符卡。"},
    {"cue": "seal_complete", "zh": "封印完了", "en": "Seal Complete",
     "role": "灵梦 / 成功", "use": "一轮退治完成（无失败）", "dur": 1.7,
     "optional": False, "desc": "更长的上行琶音、终和弦与星光马林巴，收得干净。"},
    {"cue": "youkai_warning", "zh": "妖怪警報", "en": "Youkai Warning",
     "role": "魔理沙 / 失败", "use": "退治失败、结界超时/失败", "dur": 1.1,
     "optional": False, "desc": "低太鼓 + 小二度铃 + 下行拨弦；警觉但不刺耳。"},
    {"cue": "border_open", "zh": "结界・開", "en": "Border Open",
     "role": "紫 / 结界", "use": "结界张开、浏览器连通", "dur": 1.2,
     "optional": False, "desc": "噪声 whoosh 上扬 + 高音铃，有空间被拉开的感觉。"},
    {"cue": "border_close", "zh": "结界・閉", "en": "Border Close",
     "role": "紫 / 结界", "use": "结界关闭、端口断开", "dur": 1.0,
     "optional": False, "desc": "反向 whoosh 下沉 + 低铃，干净收束。"},
    {"cue": "aya_extra", "zh": "号外", "en": "Aya Extra",
     "role": "文文 / 更新", "use": "发现新号外", "dur": 1.0,
     "optional": False, "desc": "纸张翻动 + 两音新闻号角；轻快、有文文味。"},
    {"cue": "kourindou_coin", "zh": "香火钱", "en": "Kourindou Coin",
     "role": "香霖堂 / 余额", "use": "香火钱、余额提示", "dur": 0.8,
     "optional": False, "desc": "高频铜钱碰撞 + 轻铃，短促不吵。"},
    {"cue": "shrine_whisper", "zh": "神社囁き", "en": "Shrine Whisper",
     "role": "灵梦 / 轻声", "use": "悬浮窗首次提示、开机自启提示", "dur": 0.8,
     "optional": False, "desc": "极轻的两音笛声；夜里响也不吓人。"},
    {"cue": "sparrow_note", "zh": "夜雀の音", "en": "Sparrow Note",
     "role": "通用 / 信息", "use": "没有新号外、检查失败、停止/一般提示", "dur": 1.1,
     "optional": False, "desc": "马林巴下行三音 + 一点笛声；柔和的信息音。"},
    {"cue": "marisa_spark", "zh": "星屑", "en": "Marisa Spark",
     "role": "魔理沙 / 停止", "use": "全自动退治停止", "dur": 1.0,
     "optional": True, "desc": "高频星屑拨弦 + 短 whoosh；像魔理沙收手。",
     "option_note": "和「夜雀の音」二选一；喜欢更亮的停止音就用它。"},
    {"cue": "last_word", "zh": "最後の一言", "en": "Last Word",
     "role": "魔理沙 / 大收工", "use": "全部退治完成、大收工", "dur": 2.1,
     "optional": True, "desc": "太鼓 + 长琶音 + 终和弦的 2 秒小终曲；只给真正收工时用。",
     "option_note": "如果你觉得一轮结果已经够用，可以不要这个更长版本。"},
]

COMPOSERS = {
    "hakurei_bell": hakurei_bell,
    "spell_declare": spell_declare,
    "seal_complete": seal_complete,
    "youkai_warning": youkai_warning,
    "border_open": border_open,
    "border_close": border_close,
    "aya_extra": aya_extra,
    "kourindou_coin": kourindou_coin,
    "shrine_whisper": shrine_whisper,
    "sparrow_note": sparrow_note,
    "marisa_spark": marisa_spark,
    "last_word": last_word,
}


def wav_bytes(sig: list[float]) -> bytes:
    pcm = array.array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in sig))
    return pcm.tobytes()


def write_wav(path: str, sig: list[float]) -> None:
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(wav_bytes(sig))


def stats(sig: list[float]) -> tuple[float, float]:
    peak = max(abs(x) for x in sig) if sig else 0.0
    rms = math.sqrt(sum(x * x for x in sig) / max(1, len(sig)))
    return peak, rms


def build_preview_html(rendered: dict[str, tuple[list[float], int]]) -> str:
    cards = []
    for idx, item in enumerate(RINGTONES, 1):
        sig, size = rendered[item["cue"]]
        peak, rms = stats(sig)
        badge = ("<span class='opt'>可选</span>" if item["optional"] else
                 "<span class='core'>核心</span>")
        note = (f"<p class='note'>{html.escape(item.get('option_note', ''))}</p>"
                if item.get("option_note") else "")
        cards.append(f"""
        <section class="card">
          <div class="num">{idx:02d}</div>
          <div class="main">
            <div class="head">
              <h3>{html.escape(item['zh'])} <small>{html.escape(item['en'])}</small></h3>
              {badge}
            </div>
            <p class="meta">{html.escape(item['role'])} · {item['dur']:.1f}s ·
                {size/1024:.0f} KB · {html.escape(item['use'])}</p>
            <p class="desc">{html.escape(item['desc'])}</p>
            <audio controls preload="none"
              src="../assets/sounds/toast_{item['cue']}.wav"></audio>
            {note}
          </div>
        </section>""")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>符卡作业簿 · Toast 铃声试听</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin:0; background:#12101c; color:#f2eef8;
       font-family:"Microsoft YaHei",system-ui,sans-serif; }}
.wrap {{ max-width:980px; margin:0 auto; padding:32px 20px 60px; }}
h1 {{ color:#e8c46a; margin:0 0 6px; font-size:26px; letter-spacing:1px; }}
.sub {{ color:#a89fc7; margin:0 0 8px; }}
.warn {{ color:#ffb3a7; background:#2a1c22; border:1px solid #5a3038;
         padding:10px 14px; border-radius:10px; margin:16px 0 24px; }}
.bar {{ display:flex; gap:10px; flex-wrap:wrap; margin:0 0 22px; }}
button {{ background:#231d3a; color:#f2eef8; border:1px solid #4b3f70;
          border-radius:8px; padding:8px 14px; cursor:pointer; font-size:14px; }}
button:hover {{ border-color:#e8c46a; color:#e8c46a; }}
button.gold {{ background:#e8c46a; color:#1c1830; border-color:#e8c46a;
               font-weight:700; }}
.card {{ display:flex; gap:16px; background:#1c1830; border:1px solid #352d52;
         border-radius:14px; padding:16px 18px; margin:0 0 14px; }}
.num {{ color:#e8c46a; font-size:22px; font-weight:700; opacity:.8;
        min-width:34px; }}
.main {{ flex:1; min-width:0; }}
.head {{ display:flex; align-items:center; gap:10px; flex-wrap:wrap; }}
h3 {{ margin:0; font-size:18px; color:#f2eef8; }}
h3 small {{ color:#a89fc7; font-size:12px; font-weight:400; margin-left:6px; }}
.core {{ color:#8fe3b0; border:1px solid #35634a; border-radius:999px;
         padding:1px 9px; font-size:11px; }}
.opt {{ color:#ffcf8f; border:1px solid #6b4f2a; border-radius:999px;
        padding:1px 9px; font-size:11px; }}
.meta {{ color:#a89fc7; font-size:12px; margin:6px 0; }}
.desc {{ margin:6px 0 10px; }}
.note {{ color:#c9a86a; font-size:12px; margin:6px 0 0; }}
audio {{ width:100%; max-width:520px; height:36px; }}
.demo {{ background:#1c1830; border:1px solid #4b3f70; border-radius:12px;
         padding:14px 16px; margin:0 0 24px; }}
.demo h2 {{ margin:0 0 8px; font-size:16px; color:#e8c46a; }}
.foot {{ color:#6f668c; font-size:12px; margin-top:28px; line-height:1.7; }}
</style></head><body><div class="wrap">
<h1>博麗神社 · Toast 铃声试听</h1>
<p class="sub">和风电子 / 神社铃 · 原创合成 · 44.1kHz 16-bit mono</p>
<div class="warn">这是试听页，<b>还没有接入 Toast</b>，系统铃声暂未改动。
先听，决定哪些保留、哪些要改；确认后我再接进程序。</div>
<div class="demo">
  <h2>一次听完全部</h2>
  <audio controls preload="none" src="ringtones_demo.wav"></audio>
</div>
<div class="bar">
  <button class="gold" onclick="playAll()">全部试听</button>
  <button onclick="stopAll()">全部停止</button>
</div>
{''.join(cards)}
<div class="foot">
  <p>顺序：{ ' · '.join(item['zh'] for item in RINGTONES) }</p>
  <p>文件：assets/sounds/toast_*.wav · 生成器：tools/make_ringtones.py</p>
  <p>所有铃声为原创合成，未使用东方 Project 原曲采样。</p>
</div>
<script>
const players = Array.from(document.querySelectorAll('audio'))
  .filter(a => !a.src.endsWith('ringtones_demo.wav'));
let timer = null;
function stopAll() {{
  if (timer) {{ clearTimeout(timer); timer = null; }}
  players.forEach(a => {{ a.pause(); a.currentTime = 0; }});
}}
function playAll() {{
  stopAll();
  let i = 0;
  const play = () => {{
    if (i >= players.length) return;
    const a = players[i++];
    a.currentTime = 0;
    a.play().catch(() => {{}});
    a.onended = () => {{ timer = setTimeout(play, 420); }};
  }};
  play();
}}
</script>
</div></body></html>"""


def main() -> int:
    os.makedirs(SOUNDS, exist_ok=True)
    os.makedirs(TOOLS, exist_ok=True)
    rendered = {}
    demo = []
    for item in RINGTONES:
        cue = item["cue"]
        sig = COMPOSERS[cue]()
        path = os.path.join(SOUNDS, f"toast_{cue}.wav")
        write_wav(path, sig)
        size = os.path.getsize(path)
        rendered[cue] = (sig, size)
        demo.extend(sig)
        demo.extend([0.0] * n_of(0.55))
        peak, rms = stats(sig)
        print(f"{cue:16s} {len(sig)/SR:4.1f}s  {size/1024:5.0f} KB  "
              f"peak={peak:.2f} rms={rms:.3f}")

    demo_path = os.path.join(TOOLS, "ringtones_demo.wav")
    write_wav(demo_path, demo)
    html_path = os.path.join(TOOLS, "ringtones_preview.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(build_preview_html(rendered))
    print(f"\npreview: {html_path}")
    print(f"demo:    {demo_path}  ({os.path.getsize(demo_path)/1024:.0f} KB)")
    print("no app/toast code touched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
