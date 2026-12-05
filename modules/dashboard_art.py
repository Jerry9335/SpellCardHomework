"""境界看板的符卡绘制：把磁贴数据画成东方风格的卡面。

只用 Pillow，不依赖 Web / Node。所有尺寸按磁贴实际像素计算，
主程序按 DPI 感知运行，画出来就是清晰的。
"""
from __future__ import annotations

import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE = (20, 18, 33)
PANEL = (28, 24, 48)
TEXT = (242, 238, 248)
MUTED = (168, 159, 199)
GOLD = (232, 196, 106)
SEAL = (168, 48, 58)

TONES = {
    "reimu": (215, 68, 79),
    "marisa": (232, 196, 106),
    "sakuya": (159, 199, 232),
    "patchouli": (180, 138, 214),
    "yukari": (138, 95, 176),
    "remilia": (142, 31, 47),
    "aya": (200, 50, 60),
}

_FONT_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_TITLE_FONT = os.path.join(_FONT_DIR, "simkai.ttf")
_UI_FONT = os.path.join(_FONT_DIR, "msyh.ttc")
_UI_BOLD = os.path.join(_FONT_DIR, "msyhbd.ttc")


def _font_path(title: bool, bold: bool) -> str:
    if title and os.path.exists(_TITLE_FONT):
        return _TITLE_FONT
    if bold and os.path.exists(_UI_BOLD):
        return _UI_BOLD
    return _UI_FONT


@lru_cache(maxsize=128)
def _font(size: int, *, title: bool = False, bold: bool = False):
    path = _font_path(title, bold)
    try:
        return ImageFont.truetype(path, max(8, int(size)))
    except Exception:
        return ImageFont.load_default()


def _mix(a, b, k: float):
    k = max(0.0, min(1.0, k))
    return tuple(int(a[i] * (1 - k) + b[i] * k) for i in range(3))


def _text_w(draw, text: str, font) -> float:
    try:
        return float(draw.textlength(text, font=font))
    except Exception:
        return float(len(text) * getattr(font, "size", 10))


def _fit(draw, text: str, max_w: float, size: int, *, title=False, bold=False, floor=10):
    """缩小字号直到文字放进 max_w。"""
    size = max(floor, int(size))
    while size > floor:
        if _text_w(draw, text, _font(size, title=title, bold=bold)) <= max_w:
            break
        size -= 1
    return _font(size, title=title, bold=bold)


def _truncate(draw, text: str, font, max_w: float) -> str:
    text = str(text or "")
    if _text_w(draw, text, font) <= max_w:
        return text
    while text and _text_w(draw, text + "…", font) > max_w:
        text = text[:-1]
    return (text + "…") if text else ""


def _round_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, max(0, w - 1), max(0, h - 1)), radius=radius, fill=255)
    return mask


def _base_card(w: int, h: int, tone: str) -> Image.Image:
    """底色：深紫到角色色的竖向渐变，圆角。"""
    rgb = TONES.get(tone, TONES["reimu"])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        color = _mix(BASE, rgb, 0.30 * (1.0 - t) + 0.055)
        draw.line([(0, y), (w, y)], fill=color + (255,))
    # 轻微的符阵圆环，代替容易看成坏点的横线
    cx, cy = w * 0.80, h * 0.42
    radius = min(w, h) * 0.30
    for k in (1.0, 0.72):
        draw.ellipse((cx - radius * k, cy - radius * k, cx + radius * k, cy + radius * k),
                     outline=(GOLD[0], GOLD[1], GOLD[2], 16), width=1)
    # 底部压暗，保证小字可读
    band = 70
    for y in range(max(0, h - band), h):
        a = int(70 * (y - (h - band)) / band)
        draw.line([(0, y), (w, y)], fill=(5, 4, 10, a))
    img.putalpha(_round_mask(w, h, 18))
    return img


def _decorate(img: Image.Image, *, seal: str = "符", bright: bool = True) -> Image.Image:
    """金边 + 角印 + 内侧细线。"""
    w, h = img.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.rounded_rectangle((1, 1, w - 2, h - 2), radius=17,
                        outline=(GOLD[0], GOLD[1], GOLD[2], 110 if bright else 70), width=2)
    d.rounded_rectangle((6, 6, w - 7, h - 7), radius=13,
                        outline=(GOLD[0], GOLD[1], GOLD[2], 26), width=1)
    # 右上角朱印
    size = max(16, min(26, int(min(w, h) * 0.085)))
    x0, y0 = w - size - 12, 12
    d.rounded_rectangle((x0, y0, x0 + size, y0 + size), radius=4,
                        fill=(148, 34, 44, 230), outline=(GOLD[0], GOLD[1], GOLD[2], 150), width=1)
    f = _font(max(10, int(size * 0.62)), title=True, bold=True)
    try:
        d.text((x0 + size / 2, y0 + size / 2), seal, font=f, fill=(255, 245, 235, 235), anchor="mm")
    except Exception:
        pass
    return Image.alpha_composite(img, overlay)


@lru_cache(maxsize=32)
def _avatar(char: str, size: int, assets_dir: str) -> Image.Image:
    """圆形角色头像；找不到就画一个符纹占位。"""
    path = os.path.join(assets_dir, "char", "fan", f"avatar_{char}.png")
    try:
        src = Image.open(path).convert("RGBA")
    except Exception:
        src = Image.new("RGBA", (size, size), (40, 34, 62, 255))
    src = ImageOps.fit(src, (size, size), method=Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    src.putalpha(mask)
    ring = Image.new("RGBA", (size + 8, size + 8), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse(
        (1, 1, size + 6, size + 6), outline=(GOLD[0], GOLD[1], GOLD[2], 200), width=2)
    ring.alpha_composite(src, (4, 4))
    return ring


def _paste_avatar(card: Image.Image, char: str, assets_dir: str, *, size: int, xy):
    if not char or size < 24:
        return card
    av = _avatar(char, int(size), assets_dir)
    card.alpha_composite(av, (int(xy[0]), int(xy[1])))
    return card


def _vertical(draw, text: str, x: float, y: float, font, fill, gap: int = 2):
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="ma")
        y += font.size + gap


def _series_points(series, rect):
    left, top, right, bottom = rect
    vals = [float(p.get("value") or 0) for p in series]
    n = len(vals)
    vmax = max(vals) if vals else 0.0
    if vmax <= 0:
        vmax = 1.0
    pts = []
    for i, value in enumerate(vals):
        x = left + (right - left) * (i / max(1, n - 1))
        y = bottom - (bottom - top) * (value / vmax)
        pts.append((x, y))
    return pts, vmax


def _draw_chart(img: Image.Image, series: list[dict], rect, *, font_label,
                show_axes: bool = True) -> Image.Image:
    """在透明层上画网格、面积、折线和标签，再合到卡面。"""
    left, top, right, bottom = rect
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for k in range(3):
        y = top + (bottom - top) * k / 2
        od.line([(left, y), (right, y)], fill=(255, 255, 255, 18), width=1)
    pts, vmax = _series_points(series, rect)
    if pts:
        poly = [(left, bottom)] + pts + [(right, bottom)]
        od.polygon(poly, fill=(GOLD[0], GOLD[1], GOLD[2], 38))
        od.line(pts, fill=(GOLD[0], GOLD[1], GOLD[2], 220), width=2, joint="curve")
        for x, y in pts:
            od.ellipse((x - 2, y - 2, x + 2, y + 2),
                       fill=(GOLD[0], GOLD[1], GOLD[2], 235))
        for i, point in enumerate(series):
            n = len(series)
            picks = {0, n // 4, n // 2, (3 * n) // 4, n - 1}
            if i not in picks:
                continue
            anchor = "la" if i == 0 else ("ra" if i == n - 1 else "ma")
            od.text((pts[i][0], bottom + 4), str(point.get("label") or ""),
                    font=font_label, fill=(168, 159, 199, 220), anchor=anchor)
        if show_axes:
            od.text((left - 6, top - 2), f"¥{vmax:.1f}", font=font_label,
                    fill=(168, 159, 199, 200), anchor="ra")
    else:
        od.text(((left + right) / 2, (top + bottom) / 2), "暂无数据",
                font=font_label, fill=(168, 159, 199, 220), anchor="mm")
    img.alpha_composite(overlay)
    return img


def _front_chart(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "marisa"))
    d = ImageDraw.Draw(img)
    pad = max(12, int(min(w, h) * 0.06))
    title_f = _fit(d, spec.get("title", ""), w - pad * 2 - 50,
                   max(13, int(h * 0.058)), title=True)
    d.text((pad, pad), spec.get("title", ""), font=title_f, fill=GOLD)
    value = str(spec.get("value", ""))
    vf = _fit(d, value, w * 0.5, max(24, int(h * 0.18)), bold=True, floor=16)
    d.text((pad, int(h * 0.13)), value, font=vf, fill=TEXT)
    if spec.get("sub"):
        sf = _font(max(9, int(h * 0.038)))
        d.text((pad + _text_w(d, value, vf) + 8, int(h * 0.13) + vf.size * 0.55),
               str(spec["sub"]), font=sf, fill=MUTED)
    rect = (pad + 30, int(h * 0.43), w - pad, h - pad - 24)
    _draw_chart(img, list(spec.get("series") or []), rect,
                font_label=_font(max(8, int(h * 0.033))))
    return _decorate(img, seal="符")


def render_chart(series: list[dict], w: int, h: int) -> Image.Image:
    """详情页用的大图：深底 + 网格 + 折线 + 坐标标签。"""
    w, h = max(220, int(w)), max(120, int(h))
    img = Image.new("RGBA", (w, h), (20, 18, 33, 255))
    d = ImageDraw.Draw(img)
    pad = 16
    rect = (pad + 40, pad, w - pad, h - pad - 16)
    _draw_chart(img, list(series or []), rect, font_label=_font(10))
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=10,
                        outline=(GOLD[0], GOLD[1], GOLD[2], 60), width=1)
    return img


@lru_cache(maxsize=12)
def license_badge(access: str, size: int, assets_dir: str):
    """授权/未授权徽章（512 透明 PNG），按尺寸等比缩放。"""
    name = "license_ok.png" if access == "licensed" else "license_no.png"
    path = os.path.join(assets_dir, "license", name)
    try:
        src = Image.open(path).convert("RGBA")
    except Exception:
        return None
    size = max(32, int(size))
    return ImageOps.contain(src, (size, size), Image.LANCZOS)


def _back_license(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    """灵符背面：左边咏唱，右边授权徽章。"""
    access = str(spec.get("access") or "")
    if not access:
        value = str(spec.get("value") or "")
        access = ("licensed" if value.startswith("已激活")
                  else ("trial" if value.startswith("试用") else "no"))
    img = _base_card(w, h, spec.get("tone", "yukari"))
    img = Image.alpha_composite(img, Image.new("RGBA", (w, h), (5, 4, 10, 96)))
    pad = max(12, int(min(w, h) * 0.06))
    badge_size = int(min(h * 0.58, w * 0.34))
    badge = license_badge(access, badge_size, assets_dir)
    if badge is not None:
        bx = w - pad - badge.width
        max_w = max(60, bx - pad - 12)
    else:
        bx = w - pad - badge_size
        max_w = max(60, bx - pad - 12)

    d = ImageDraw.Draw(img)
    d.text((pad, pad), "咏唱", font=_font(max(10, int(h * 0.045))), fill=MUTED)
    lines = [str(x) for x in (spec.get("back_lines") or [])][:4]
    lf = _font(max(10, int(h * 0.05)))
    y = pad + int(h * 0.12)
    for line in lines:
        d.text((pad, y), _truncate(d, line, lf, max_w), font=lf, fill=TEXT)
        y += lf.size + 8

    if badge is not None:
        by = int((h - badge.height) / 2 - h * 0.03)
        img.alpha_composite(badge, (bx, by))
        cap = {"licensed": "已激活", "trial": "试用中"}.get(access, "未激活")
        color = (GOLD if access == "licensed"
                 else ((242, 166, 90) if access == "trial" else (255, 107, 107)))
        cf = _font(max(10, int(h * 0.05)), title=True)
        cy = min(h - pad - cf.size, by + badge.height + 4)
        d.text((bx + badge.width / 2, cy), cap, font=cf, fill=color, anchor="ma")
    else:
        f = _font(max(16, int(h * 0.11)), title=True)
        _vertical(d, "灵符", w - pad - f.size / 2, max(10, h * 0.14), f,
                  (GOLD[0], GOLD[1], GOLD[2], 210), 3)

    seal_f = _font(max(10, int(h * 0.05)), title=True)
    d.text((pad, h - pad - seal_f.size), "博麗神社", font=seal_f,
           fill=(GOLD[0], GOLD[1], GOLD[2], 150))
    return _decorate(img, seal="符", bright=False)


def _front_stat(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "reimu"))
    d = ImageDraw.Draw(img)
    pad = max(12, int(min(w, h) * 0.06))
    title_f = _fit(d, spec.get("title", ""), w - pad * 2 - 46,
                   max(13, int(h * 0.058)), title=True)
    d.text((pad, pad), spec.get("title", ""), font=title_f, fill=GOLD)

    value = str(spec.get("value", ""))
    unit = str(spec.get("unit", ""))
    value_size = max(30, int(h * 0.27))
    if len(value) > 5:
        value_size = int(h * 0.17)
    value_f = _fit(d, value, w - pad * 2 - (60 if w > 260 else 0), value_size, bold=True, floor=18)
    vy = int(h * 0.34)
    d.text((pad, vy), value, font=value_f, fill=TEXT)
    if unit:
        unit_f = _font(max(11, int(h * 0.05)))
        vw = _text_w(d, value, value_f)
        d.text((pad + vw + 6, vy + value_f.size * 0.55), unit, font=unit_f, fill=MUTED)

    sub = _truncate(d, spec.get("sub", ""), _font(max(10, int(h * 0.045))), w - pad * 2)
    d.text((pad, h - pad - max(10, int(h * 0.045))), sub,
           font=_font(max(10, int(h * 0.045))), fill=MUTED)

    av_size = int(min(h * 0.38, w * 0.30))
    if w > 238 and av_size >= 44:
        _paste_avatar(img, spec.get("char", ""), assets_dir, size=av_size,
                      xy=(w - av_size - pad, h - av_size - pad))
    return _decorate(img)


def _back_stat(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "reimu"))
    shade = Image.new("RGBA", (w, h), (5, 4, 10, 96))
    img = Image.alpha_composite(img, shade)
    d = ImageDraw.Draw(img)
    pad = max(12, int(min(w, h) * 0.06))
    # 右侧竖排符名
    strip_w = max(34, int(w * 0.13))
    strip = Image.new("RGBA", (strip_w + 8, h), (0, 0, 0, 0))
    ImageDraw.Draw(strip).rounded_rectangle(
        (0, 0, strip_w, h - 1), radius=8, fill=(5, 4, 10, 90))
    img.alpha_composite(strip, (w - strip_w - 4, 0))
    d = ImageDraw.Draw(img)
    spell = str(spec.get("back_title", ""))[:6] or "符"
    spell_f = _fit(d, max(spell, key=len), strip_w - 6, max(14, int(h * 0.08)), title=True, floor=12)
    total = len(spell) * (spell_f.size + 2)
    _vertical(d, spell, w - strip_w / 2 - 4, max(10, (h - total) / 2), spell_f, GOLD, 2)

    d.text((pad, pad), "咏唱", font=_font(max(10, int(h * 0.045))), fill=MUTED)
    lines = [str(x) for x in (spec.get("back_lines") or [])][:4]
    line_size = max(10, int(h * 0.052))
    lf = _font(line_size)
    y = pad + int(h * 0.12)
    max_w = w - pad * 2 - strip_w - 8
    for line in lines:
        d.text((pad, y), _truncate(d, line, lf, max_w), font=lf, fill=TEXT)
        y += line_size + 8
    seal_f = _font(max(10, int(h * 0.05)), title=True)
    d.text((pad, h - pad - seal_f.size), "博麗神社", font=seal_f, fill=(GOLD[0], GOLD[1], GOLD[2], 150))
    return _decorate(img, bright=False)


def _front_gallery(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "reimu"))
    d = ImageDraw.Draw(img)
    pad = max(14, int(min(w, h) * 0.06))
    title_f = _fit(d, "绘卷", w * 0.4, max(16, int(h * 0.08)), title=True)
    d.text((pad, pad), "绘卷", font=title_f, fill=GOLD)
    d.text((pad, pad + int(h * 0.10)), "今日的守社人", font=_font(max(10, int(h * 0.045))), fill=MUTED)
    chars = list(spec.get("chars") or [])
    count = max(1, min(2, len(chars)))
    av = int(min(h * 0.56, w * 0.26))
    total_w = count * av + (count - 1) * int(av * 0.12)
    x = w - pad - total_w
    y = int((h - av) * 0.5) - int(h * 0.02)
    for i, (name, key) in enumerate(chars[:count]):
        _paste_avatar(img, key, assets_dir, size=av, xy=(x, y))
        nf = _fit(d, name, av, max(10, int(h * 0.045)))
        d.text((x + av / 2, y + av + 8), name, font=nf, fill=TEXT, anchor="ma")
        x += av + int(av * 0.12)
    quote = "灵梦：境界安稳，香火钱也安稳。"
    qf = _font(max(10, int(h * 0.042)))
    d.text((pad, h - pad - qf.size), _truncate(d, quote, qf, w - pad * 2 - total_w - 20),
           font=qf, fill=MUTED)
    return _decorate(img, seal="绘")


def _back_gallery(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "reimu"))
    img = Image.alpha_composite(img, Image.new("RGBA", (w, h), (5, 4, 10, 80)))
    d = ImageDraw.Draw(img)
    pad = max(14, int(min(w, h) * 0.06))
    d.text((pad, pad), "咏唱", font=_font(max(10, int(h * 0.045))), fill=MUTED)
    lines = [str(x) for x in (spec.get("back_lines") or [])][:4] or ["灵梦：退治辛苦了。"]
    lf = _font(max(10, int(h * 0.05)))
    y = pad + int(h * 0.12)
    for line in lines:
        d.text((pad, y), _truncate(d, line, lf, w - pad * 2 - 40), font=lf, fill=TEXT)
        y += lf.size + 8
    spell_f = _font(max(16, int(h * 0.11)), title=True)
    _vertical(d, "境界绘卷", w - pad - spell_f.size / 2, max(10, h * 0.14), spell_f,
              (GOLD[0], GOLD[1], GOLD[2], 210), 3)
    return _decorate(img, seal="绘", bright=False)


def _front_list(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "remilia"))
    d = ImageDraw.Draw(img)
    pad = max(12, int(min(w, h) * 0.06))
    title_f = _fit(d, spec.get("title", "残党"), w - pad * 2 - 40,
                   max(13, int(h * 0.058)), title=True)
    d.text((pad, pad), spec.get("title", "残党"), font=title_f, fill=GOLD)
    count = str(spec.get("value", "0"))
    cf = _fit(d, count, w * 0.45, max(28, int(h * 0.24)), bold=True, floor=18)
    d.text((pad, int(h * 0.26)), count, font=cf, fill=TEXT)
    d.text((pad + _text_w(d, count, cf) + 6, int(h * 0.26) + cf.size * 0.55), "题",
           font=_font(max(11, int(h * 0.045))), fill=MUTED)
    items = [str(x) for x in (spec.get("items") or [])][:3]
    lf = _font(max(10, int(h * 0.045)))
    y = int(h * 0.52)
    max_w = w - pad * 2 - 40
    for it in items:
        d.text((pad, y), _truncate(d, it, lf, max_w), font=lf, fill=TEXT)
        y += lf.size + 6
    if not items:
        d.text((pad, y), "暂无残党", font=lf, fill=MUTED)
    av = int(min(h * 0.34, w * 0.26))
    if w > 238 and av >= 44:
        _paste_avatar(img, spec.get("char", ""), assets_dir, size=av, xy=(w - av - pad, h - av - pad))
    return _decorate(img, seal="退")


def _back_list(spec: dict, w: int, h: int, assets_dir: str) -> Image.Image:
    img = _base_card(w, h, spec.get("tone", "remilia"))
    img = Image.alpha_composite(img, Image.new("RGBA", (w, h), (5, 4, 10, 96)))
    d = ImageDraw.Draw(img)
    pad = max(12, int(min(w, h) * 0.06))
    d.text((pad, pad), "退治残党", font=_font(max(12, int(h * 0.05)), title=True), fill=GOLD)
    lines = [str(x) for x in (spec.get("back_lines") or [])][:5] or ["暂无残党，境界安稳。"]
    lf = _font(max(10, int(h * 0.045)))
    y = pad + int(h * 0.13)
    for line in lines:
        d.text((pad, y), _truncate(d, line, lf, w - pad * 2), font=lf, fill=TEXT)
        y += lf.size + 6
    return _decorate(img, seal="退", bright=False)


def render_tile(spec: dict, w: int, h: int, face: str, assets_dir: str) -> Image.Image:
    """画一块磁贴。face 是 front / back。"""
    w, h = max(80, int(w)), max(80, int(h))
    kind = spec.get("kind", "stat")
    if face == "back":
        if spec.get("id") == "license":
            return _back_license(spec, w, h, assets_dir)
        if kind == "gallery":
            return _back_gallery(spec, w, h, assets_dir)
        if kind == "list":
            return _back_list(spec, w, h, assets_dir)
        return _back_stat(spec, w, h, assets_dir)
    if kind == "chart":
        return _front_chart(spec, w, h, assets_dir)
    if kind == "gallery":
        return _front_gallery(spec, w, h, assets_dir)
    if kind == "list":
        return _front_list(spec, w, h, assets_dir)
    return _front_stat(spec, w, h, assets_dir)
