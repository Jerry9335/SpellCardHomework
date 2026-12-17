# -*- coding: utf-8 -*-
"""新春祝福窗 + Toast：760×600 正常窗口，角色立绘随祝福切换。"""
from __future__ import annotations

import math
import os
import sys
import tkinter as tk

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

from modules import newyear, newyear_lines

CARD_W, CARD_H = 760, 600
TOAST_W, TOAST_H = 400, 84

GOLD = (231, 200, 115, 255)
GOLD_BRIGHT = (246, 223, 158, 255)
CREAM = (243, 230, 205, 255)
MUTED = (184, 164, 135, 255)

_BASE_CACHE: dict[int, Image.Image] = {}


def _font_path(name: str) -> str:
    return os.path.join(r"C:\Windows\Fonts", name)


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in (name, "msyh.ttc", "simhei.ttf"):
        try:
            return ImageFont.truetype(_font_path(candidate), size)
        except Exception:
            continue
    return ImageFont.load_default()


def _asset_root() -> str:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = os.path.join(meipass, "assets")
        if os.path.isdir(p):
            return p
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets")


def _avatar(key: str, size: int, toast: bool = False) -> tuple[Image.Image, Image.Image]:
    sub = "toast" if toast else "fan"
    path = os.path.join(_asset_root(), "char", sub, f"avatar_{key}.png")
    if not os.path.exists(path):
        path = os.path.join(_asset_root(), "char", sub, "avatar_yukari.png")
    im = Image.open(path).convert("RGBA")
    im = im.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    return im, mask


def _wrap(draw, text: str, f, max_w: int) -> list[str]:
    lines = []
    for para in str(text or "").split("\n"):
        cur = ""
        for ch in para:
            if draw.textlength(cur + ch, font=f) <= max_w:
                cur += ch
            else:
                if cur:
                    lines.append(cur)
                cur = ch
        lines.append(cur)
    bad = "。，、；：！？）」』”’…"
    for i in range(1, len(lines)):
        while lines[i] and lines[i][0] in bad:
            lines[i - 1] += lines[i][0]
            lines[i] = lines[i][1:]
    return [ln for ln in lines if ln]


def _developer_avatar(size: int = 46):
    path = os.path.join(_asset_root(), "authors", "shinichi.png")
    im = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    return im, mask


def _base_card(year: int) -> Image.Image:
    if int(year) in _BASE_CACHE:
        return _BASE_CACHE[int(year)].copy()
    info = newyear_lines.year_info(year)
    card = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(CARD_H):
        t = y / (CARD_H - 1)
        gd.line((0, y, CARD_W, y),
                fill=(int(35 - 15 * t), int(22 - 9 * t), int(29 - 13 * t), 255))
    mask = Image.new("L", (CARD_W, CARD_H), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, CARD_W - 1, CARD_H - 1), radius=24, fill=255)
    card.paste(grad, (0, 0), mask)
    d.rounded_rectangle((1, 1, CARD_W - 2, CARD_H - 2), radius=24,
                        outline=(111, 76, 44, 255), width=2)
    d.rounded_rectangle((9, 9, CARD_W - 10, CARD_H - 10), radius=20,
                        outline=(164, 122, 64, 110), width=1)
    for cx, cy, sx, sy in ((24, 24, 1, 1), (CARD_W - 25, 24, -1, 1),
                           (24, CARD_H - 25, 1, -1), (CARD_W - 25, CARD_H - 25, -1, -1)):
        d.line((cx, cy, cx + sx * 20, cy), fill=(196, 150, 78, 140), width=1)
        d.line((cx, cy, cx, cy + sy * 20), fill=(196, 150, 78, 140), width=1)

    d.text((CARD_W // 2, 40), "新春祝福", font=_font("STZHONGS.TTF", 44),
           fill=(30, 16, 18, 180), anchor="mm")
    d.text((CARD_W // 2 - 2, 37), "新春祝福", font=_font("STZHONGS.TTF", 44),
           fill=GOLD_BRIGHT, anchor="mm")
    d.text((CARD_W // 2, 88), f"{info.get('prev', '')}辞岁 · {info.get('stem', '')}迎春",
           font=_font("simkai.ttf", 15), fill=CREAM, anchor="mm")
    d.text((CARD_W // 2, 110), f"{newyear.cny_label(year)} · 00:00",
           font=_font("msyh.ttc", 9), fill=(176, 156, 128, 255), anchor="mm")

    d.rounded_rectangle((26, 24, 88, 86), radius=6,
                        fill=(128, 33, 28, 255), outline=(208, 158, 82, 255), width=1)
    seal = str(info.get("seal") or "未羊")
    d.text((57, 50), seal, font=_font("STZHONGS.TTF", 19),
           fill=GOLD_BRIGHT, anchor="mm")
    d.text((57, 73), str(info.get("stem", ""))[:2], font=_font("msyh.ttc", 8),
           fill=(236, 206, 150, 255), anchor="mm")

    d.ellipse((656, 24, 722, 90), outline=(196, 150, 78, 210), width=1)
    d.text((689, 50), str(year), font=_font("STZHONGS.TTF", 17),
           fill=GOLD_BRIGHT, anchor="mm")
    d.text((689, 73), f"{info.get('animal', '')}年", font=_font("msyh.ttc", 8),
           fill=(220, 190, 135, 255), anchor="mm")

    d.line((36, 130, CARD_W - 36, 130), fill=(168, 126, 66, 120), width=1)
    d.ellipse((CARD_W // 2 - 5, 125, CARD_W // 2 + 5, 135),
              fill=(205, 158, 82, 210))

    # 立绘底座（动态贴图覆盖）
    d.ellipse((64, 174, 216, 326), fill=(53, 25, 27, 255))
    d.ellipse((68, 178, 212, 322), outline=(212, 166, 90, 255), width=2)
    d.ellipse((61, 171, 219, 329), outline=(146, 104, 55, 110), width=1)

    # 竖排吉语
    vx, vy = 52, 176
    for i, ch in enumerate(str(info.get("auspicious") or "三阳开泰")):
        d.text((vx, vy + i * 34), ch, font=_font("STZHONGS.TTF", 18),
               fill=(214, 172, 96, 235), anchor="mm")
    d.line((vx + 22, 172, vx + 22, 310), fill=(168, 126, 66, 90), width=1)

    # 主开发者落款
    dev, dm = _developer_avatar(46)
    dx, dy = 248, 398
    d.ellipse((dx - 1, dy - 1, dx + 47, dy + 47), fill=(60, 32, 30, 255))
    card.paste(dev, (dx, dy), dm)
    d.ellipse((dx - 1, dy - 1, dx + 47, dy + 47),
              outline=(206, 160, 86, 220), width=1)
    d.text((dx + 54, dy + 4), "Shinichi", font=_font("msyhbd.ttc", 14),
           fill=GOLD_BRIGHT)
    d.text((dx + 54, dy + 25), "符卡作业簿 · 主开发者",
           font=_font("msyh.ttc", 10), fill=MUTED)
    d.text((CARD_W - 36, dy + 18), f"{int(year)} 年正月初一",
           font=_font("msyh.ttc", 9), fill=MUTED, anchor="ra")

    # 按钮
    btn_y0, btn_y1 = 472, 508
    d.rounded_rectangle((248, btn_y0, 402, btn_y1), radius=8,
                        fill=(151, 44, 36, 255), outline=(214, 166, 88, 255), width=1)
    d.text((325, (btn_y0 + btn_y1) // 2), "收下这条祝福",
           font=_font("msyhbd.ttc", 12), fill=(249, 228, 180, 255), anchor="mm")
    d.rounded_rectangle((414, btn_y0, 542, btn_y1), radius=8,
                        fill=(38, 26, 30, 255), outline=(168, 128, 70, 210), width=1)
    d.text((478, (btn_y0 + btn_y1) // 2), "换一条祝福",
           font=_font("msyh.ttc", 11), fill=(222, 196, 152, 255), anchor="mm")
    d.text((554, (btn_y0 + btn_y1) // 2), "先放着",
           font=_font("msyh.ttc", 10), fill=(154, 134, 108, 255), anchor="lm")
    d.text((248, 526),
           "可以一直换，直到你收下为止 · 收下后，明年正月初一再会",
           font=_font("msyh.ttc", 9), fill=(146, 128, 105, 255))
    _BASE_CACHE[int(year)] = card.copy()
    return card


def render_card(year: int, blessing: dict) -> Image.Image:
    card = _base_card(year)
    d = ImageDraw.Draw(card)
    info = newyear_lines.year_info(year)
    key = str(blessing.get("character") or "yukari")
    name = newyear_lines.character_name(key)
    short = str(blessing.get("short") or "")
    av, am = _avatar(key, 136)
    card.paste(av, (140 - 68, 250 - 68), am)
    d.text((140, 342), name, font=_font("STZHONGS.TTF", 17),
           fill=GOLD_BRIGHT, anchor="mm")
    qf = _font("simkai.ttf", 10)
    qlines = _wrap(d, short, qf, 190)[:2]
    qy = 362
    for ln in qlines:
        d.text((140, qy), ln, font=qf, fill=MUTED, anchor="mm")
        qy += 16

    x, w = 248, 470
    y = 154
    heading = str(blessing.get("heading") or "")
    if heading:
        d.text((x, y), heading, font=_font("STZHONGS.TTF", 16),
               fill=GOLD_BRIGHT)
        y += 26
    body = str(blessing.get("body") or "")
    chosen = None
    for size, line_h in ((15, 23), (14, 21), (13, 20), (12, 19)):
        bf = _font("simkai.ttf", size)
        blocks = []
        total = 0
        for para in body.split("\n\n"):
            lines = _wrap(d, para, bf, w)
            blocks.append(lines)
            total += len(lines) * line_h
        total += max(0, len(blocks) - 1) * 5
        if y + total <= 392 or size == 12:
            chosen = (bf, line_h, blocks)
            break
    bf, line_h, blocks = chosen
    total = sum(len(ls) for ls in blocks) * line_h + max(0, len(blocks) - 1) * 5
    if not heading and total < 170:
        # 短祝福在正文区里垂直居中，避免下方一大片空白
        y = 154 + max(0, (392 - 154 - total) // 2 - 8)
    for bi, lines in enumerate(blocks):
        for ln in lines:
            d.text((x, y), ln, font=bf, fill=CREAM)
            y += line_h
        if bi < len(blocks) - 1:
            y += 5
    return card.convert("RGB")


def render_toast(year: int, blessing: dict) -> Image.Image:
    info = newyear_lines.year_info(year)
    key = str(blessing.get("character") or "yukari")
    short = str(blessing.get("short") or "")
    toast = Image.new("RGBA", (TOAST_W, TOAST_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(toast)
    d.rounded_rectangle((0, 0, TOAST_W - 1, TOAST_H - 1), radius=12,
                        fill=(27, 18, 23, 245), outline=(150, 112, 60, 220), width=1)
    av, am = _avatar(key, 48, toast=True)
    d.ellipse((12, 14, 64, 66), fill=(60, 28, 30, 255))
    toast.paste(av, (14, 16), am)
    d.ellipse((14, 16, 62, 64), outline=(206, 160, 86, 220), width=1)
    d.text((74, 13), f"新春快乐 · {info.get('animal', '')}年大吉",
           font=_font("msyhbd.ttc", 13), fill=GOLD_BRIGHT)
    line = short
    if len(line) > 22:
        line = line[:21] + "…"
    d.text((74, 36), f"{newyear_lines.character_name(key)}：{line}",
           font=_font("msyh.ttc", 9), fill=CREAM)
    d.ellipse((366, 22, 376, 32), fill=GOLD)
    d.line((375, 23, 375, 9), fill=GOLD, width=1)
    d.line((375, 9, 383, 12), fill=GOLD, width=1)
    d.text((372, 44), "6s", font=_font("msyh.ttc", 8), fill=MUTED, anchor="ma")
    d.line((12, 78, 388, 78), fill=(70, 54, 36, 220), width=1)
    d.line((12, 78, 230, 78), fill=(196, 150, 78, 220), width=1)
    return toast.convert("RGB")


class NewYearWindow:
    """无边框、置顶、不抢焦点的祝福窗。"""

    REG_ACCEPT = (248, 472, 402, 508)
    REG_REROLL = (414, 472, 542, 508)
    REG_HOLD = (548, 472, 640, 508)

    def __init__(self, master, year: int, blessings: list[dict], start: int,
                 on_accept=None, on_hold=None, on_reroll=None):
        self.year = int(year)
        self.blessings = list(blessings)
        self.index = int(start) % max(1, len(self.blessings))
        self.on_accept = on_accept
        self.on_hold = on_hold
        self.on_reroll = on_reroll
        self._photo = None
        self.win = tk.Toplevel(master)
        try:
            self.win.title("新春祝福")
        except Exception:
            pass
        self.win.overrideredirect(True)
        self.win.configure(bg="#0c0912")
        try:
            self.win.attributes("-topmost", True)
        except Exception:
            pass
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = max(0, (sw - CARD_W) // 2)
        y = max(0, (sh - CARD_H) // 2 - 24)
        self.win.geometry(f"{CARD_W}x{CARD_H}+{x}+{y}")
        self.canvas = tk.Canvas(self.win, width=CARD_W, height=CARD_H,
                                bg="#0c0912", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._click)
        self.canvas.bind("<Motion>", self._motion)
        self.canvas.bind("<Leave>", lambda _e: self.canvas.configure(cursor=""))
        self._show()
        try:
            self.win.lift()
        except Exception:
            pass

    @property
    def blessing(self) -> dict:
        return self.blessings[self.index]

    def _show(self) -> None:
        img = render_card(self.year, self.blessing)
        self._photo = ImageTk.PhotoImage(img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)

    def set_blessing(self, blessing: dict) -> None:
        try:
            self.index = self.blessings.index(blessing)
        except ValueError:
            return
        self._show()

    def reroll(self) -> dict:
        self.index = (self.index + 1) % max(1, len(self.blessings))
        self._show()
        return self.blessing

    def _hit(self, x: int, y: int, reg) -> bool:
        x0, y0, x1, y1 = reg
        return x0 <= x <= x1 and y0 <= y <= y1

    def _click(self, ev) -> None:
        if self._hit(ev.x, ev.y, self.REG_ACCEPT):
            if self.on_accept:
                self.on_accept(self.blessing)
            return
        if self._hit(ev.x, ev.y, self.REG_REROLL):
            b = self.reroll()
            if self.on_reroll:
                self.on_reroll(b)
            return
        if self._hit(ev.x, ev.y, self.REG_HOLD):
            if self.on_hold:
                self.on_hold(self.blessing)

    def _motion(self, ev) -> None:
        hit = (self._hit(ev.x, ev.y, self.REG_ACCEPT)
               or self._hit(ev.x, ev.y, self.REG_REROLL)
               or self._hit(ev.x, ev.y, self.REG_HOLD))
        self.canvas.configure(cursor="hand2" if hit else "")

    def lift(self) -> None:
        try:
            self.win.lift()
            self.win.attributes("-topmost", True)
        except Exception:
            pass

    def close(self) -> None:
        try:
            self.win.destroy()
        except Exception:
            pass


class NewYearToast:
    def __init__(self, master, year: int, blessing: dict, on_click=None):
        self._job = None
        self.on_click = on_click
        self.win = tk.Toplevel(master)
        try:
            self.win.title("新春祝福")
        except Exception:
            pass
        self.win.overrideredirect(True)
        self.win.configure(bg="#0c0912")
        try:
            self.win.attributes("-topmost", True)
        except Exception:
            pass
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        x = max(0, sw - TOAST_W - 24)
        y = max(0, sh - TOAST_H - 48)
        self.win.geometry(f"{TOAST_W}x{TOAST_H}+{x}+{y}")
        self.canvas = tk.Canvas(self.win, width=TOAST_W, height=TOAST_H,
                                bg="#0c0912", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self._photo = ImageTk.PhotoImage(render_toast(year, blessing))
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)
        self.canvas.configure(cursor="hand2")
        self.canvas.bind("<Button-1>", self._click)
        self._job = self.win.after(6000, self.close)

    def _click(self, _ev) -> None:
        if self.on_click:
            try:
                self.on_click()
            except Exception:
                pass
        self.close()

    def close(self) -> None:
        if self._job is not None:
            try:
                self.win.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        try:
            self.win.destroy()
        except Exception:
            pass
