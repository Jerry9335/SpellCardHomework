"""词书馆书架：素材映射、书架格子坐标、把封面做成有厚度的词书。"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .config import PROJECT_ROOT

BOOK_ASSET_DIR = PROJECT_ROOT / "assets" / "books"
SHELF_IMAGE = BOOK_ASSET_DIR / "shelf.png"

MAIN_COVER_FILES = {
    "ZHK": "main_ZHK.png",
    "GZK": "main_GZK.png",
    "CET4": "main_CET4.png",
    "CET6": "main_CET6.png",
    "TEM4": "main_TEM4.png",
    "TEM8": "main_TEM8.png",
    "KYS": "main_KYS.png",
    "KBS": "main_KBS.png",
    "TOEFL": "main_TOEFL.png",
    "IELTS": "main_IELTS.png",
}

# 下面是原始书架图 2848×1600 像素里的格子范围。
# 只使用中间两排空书格；最上排有灯笼，最下排留作空书架。
SHELF_COLUMNS_SRC = (
    (53, 547),
    (597, 1112),
    (1161, 1680),
    (1744, 2236),
    (2306, 2725),
)
SHELF_ROWS_SRC = (
    (526, 832),
    (875, 1143),
)
# 两排词书正下方、书架层板正面的中线。
SHELF_LABEL_Y_SRC = (853, 1177)
SHELF_SOURCE_SIZE = (2848, 1600)
SHELF_DISPLAY_SIZE = (1280, 720)

GOLD = (214, 180, 106)
GOLD_BRIGHT = (255, 226, 150)
CREAM = (232, 221, 197)
PAGE_LINE = (156, 134, 101)


def cover_path(exam_code: str) -> Path:
    return BOOK_ASSET_DIR / MAIN_COVER_FILES[exam_code]


@dataclass(frozen=True)
class BookArt:
    normal: Image.Image
    hover: Image.Image
    pad: int
    front_height: int


def _spine_color(cover: Image.Image) -> tuple[int, int, int]:
    try:
        average = cover.convert("RGB").resize((1, 1), Image.LANCZOS).getpixel((0, 0))
        return tuple(max(0, int(c * 0.48)) for c in average)
    except Exception:
        return (58, 42, 30)


def _make_spine(spine_w: int, front_h: int, base: tuple[int, int, int]) -> Image.Image:
    spine = Image.new("RGBA", (spine_w, front_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(spine)
    for x in range(spine_w):
        t = x / max(1, spine_w - 1)
        # 中间略亮，两侧暗，模拟书脊的圆弧。
        shade = 0.62 + 0.24 * math.sin(math.pi * t)
        color = tuple(min(255, int(c * shade) + 12) for c in base) + (255,)
        draw.line([(x, 0), (x, front_h)], fill=color)
    band = max(2, int(front_h * 0.015))
    for y in (int(front_h * 0.075), int(front_h * 0.925)):
        draw.rectangle((0, y - band // 2, spine_w - 1, y + band // 2), fill=GOLD)
    draw.line([(max(0, spine_w - 3), 0), (max(0, spine_w - 3), front_h - 1)],
              fill=(255, 231, 160, 230), width=max(1, spine_w // 22))
    return spine


def _make_page_block(front_w: int, front_h: int, page_w: int) -> Image.Image:
    pages = Image.new("RGBA", (front_w + page_w, front_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(pages)
    # 只露出右侧书页；正面封面会盖住左侧。
    top = max(1, int(front_h * 0.012))
    bottom = front_h - top - 1
    draw.rounded_rectangle((0, top, front_w + page_w - 1, bottom), radius=max(2, front_h // 80),
                           fill=CREAM)
    for i in range(1, max(2, page_w // 2)):
        x = front_w + i * 2
        if x >= front_w + page_w - 1:
            break
        draw.line([(x, top + 2), (x, bottom - 2)], fill=PAGE_LINE, width=1)
    draw.line([(front_w + page_w - 1, top), (front_w + page_w - 1, bottom)],
              fill=(117, 93, 66, 255), width=max(1, front_h // 180))
    return pages


def _shade_front(cover: Image.Image, front_w: int, front_h: int) -> Image.Image:
    front = cover.convert("RGBA").resize((front_w, front_h), Image.LANCZOS)
    # 靠近书脊的一侧压暗一点，让封面看起来有弧度。
    width = max(3, int(front_w * 0.07))
    shade = Image.new("RGBA", (front_w, front_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(width):
        alpha = int(105 * (1 - i / width) ** 2)
        sd.line([(i, 0), (i, front_h)], fill=(0, 0, 0, alpha))
    # 顶部一丝高光。
    sd.line([(0, 0), (front_w - 1, 0)], fill=(255, 239, 193, 70), width=1)
    return Image.alpha_composite(front, shade)


def make_book_art(cover: Image.Image, front_height: int) -> BookArt:
    """把一张 3:4 封面变成一本带书脊、书页和投影的词书。"""
    supersample = 2
    final_h = max(40, int(front_height))
    front_h = final_h * supersample
    front_w = int(round(front_h * 3 / 4))
    spine_w = max(7, int(round(front_w * 0.062)))
    page_w = max(5, int(round(front_w * 0.038)))
    pad = max(18, int(round(front_h * 0.15)))
    total_w = spine_w + front_w + page_w + pad * 2
    total_h = front_h + pad * 2

    x0 = pad
    y0 = pad
    front_x = x0 + spine_w
    book_w = spine_w + front_w + page_w

    # 书体轮廓，用于投影和光晕。
    silhouette = Image.new("L", (total_w, total_h), 0)
    sd = ImageDraw.Draw(silhouette)
    sd.rounded_rectangle(
        (x0, y0, x0 + book_w - 1, y0 + front_h - 1),
        radius=max(2, front_h // 65), fill=255,
    )

    shadow = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
    shadow.putalpha(silhouette.filter(ImageFilter.GaussianBlur(front_h * 0.035))
                    .point(lambda a: int(a * 0.62)))
    offset = max(2, int(front_h * 0.025))
    shadow = ImageChopsOffset(shadow, offset, offset)

    def compose(with_hover: bool) -> Image.Image:
        canvas = Image.new("RGBA", (total_w, total_h), (0, 0, 0, 0))
        if with_hover:
            # 外层大光晕 + 内层较紧的金边光。
            for radius, alpha in ((front_h * 0.075, 0.52), (front_h * 0.032, 0.70)):
                glow_mask = silhouette.filter(ImageFilter.GaussianBlur(radius))
                glow_mask = glow_mask.point(lambda a, factor=alpha: min(255, int(a * factor)))
                glow = Image.new("RGBA", (total_w, total_h), GOLD + (0,))
                glow.putalpha(glow_mask)
                canvas = Image.alpha_composite(canvas, glow)
        canvas = Image.alpha_composite(canvas, shadow)
        # 书页书口在封面后面。
        pages = _make_page_block(front_w, front_h, page_w)
        canvas.alpha_composite(pages, (front_x, y0))
        # 书脊。
        spine = _make_spine(spine_w, front_h, _spine_color(cover))
        canvas.alpha_composite(spine, (x0, y0))
        # 正面封面。
        front = _shade_front(cover, front_w, front_h)
        canvas.alpha_composite(front, (front_x, y0))
        if with_hover:
            # 清晰的细金边，让鼠标悬停时“边框有金光”。
            edge = ImageDraw.Draw(canvas)
            width = max(2, int(front_h * 0.007))
            edge.rounded_rectangle(
                (x0, y0, x0 + book_w - 1, y0 + front_h - 1),
                radius=max(2, front_h // 65),
                outline=GOLD_BRIGHT + (235,), width=width,
            )
        return canvas

    normal = compose(False).resize((total_w // supersample, total_h // supersample),
                                    Image.LANCZOS)
    hover = compose(True).resize((total_w // supersample, total_h // supersample),
                                 Image.LANCZOS)
    return BookArt(normal=normal, hover=hover, pad=pad // supersample,
                   front_height=final_h)


def ImageChopsOffset(image: Image.Image, dx: int, dy: int) -> Image.Image:
    """小工具：把带透明通道的图平移。"""
    out = Image.new("RGBA", image.size, (0, 0, 0, 0))
    out.alpha_composite(image, (dx, dy))
    return out
