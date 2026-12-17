"""Build a taskbar-friendly multi-resolution icon.

The detailed artwork is lovely at 256px but turns into a smudge on the 16–48px
Windows taskbar. Small frames use a bold book + yin-yang silhouette drawn from
the same purple/gold palette; 128/256 keep the original detailed artwork.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ICON_PNG = ROOT / "assets" / "codex" / "icon.png"
ICON_ICO = ROOT / "assets" / "codex" / "icon.ico"
PREVIEW = ROOT / "docs" / "codex_taskbar_icon_preview.png"

SIZE = 1024
GOLD = (244, 202, 118, 255)
LIGHT = (255, 242, 200, 255)
DARK = (31, 19, 62, 255)
PURPLE = (79, 43, 132, 255)
RED = (196, 54, 78, 255)
TEAL = (68, 160, 186, 255)


def _simplified_icon() -> Image.Image:
    image = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    # thick gold rim + deep shrine-purple disc
    draw.ellipse((16, 16, SIZE - 16, SIZE - 16), fill=GOLD)
    draw.ellipse((68, 68, SIZE - 68, SIZE - 68), fill=DARK)
    draw.ellipse((116, 116, SIZE - 116, SIZE - 116), outline=(84, 49, 130, 180), width=18)

    # two bright ribbons peeking out from behind the book
    draw.ellipse((110, 650, 330, 970), fill=RED)
    draw.ellipse((694, 650, 914, 970), fill=TEAL)
    draw.ellipse((250, 690, 774, 970), fill=DARK)

    # open book: gold-edged purple covers with warm cream pages
    left_cover = [(502, 566), (202, 478), (122, 818), (492, 940)]
    right_cover = [(522, 566), (822, 478), (902, 818), (532, 940)]
    draw.polygon(left_cover, fill=GOLD)
    draw.polygon(right_cover, fill=GOLD)
    draw.polygon([(498, 590), (222, 510), (152, 808), (488, 910)], fill=PURPLE)
    draw.polygon([(526, 590), (802, 510), (872, 808), (536, 910)], fill=PURPLE)
    draw.polygon([(500, 620), (260, 548), (192, 782), (486, 874)], fill=LIGHT)
    draw.polygon([(524, 620), (764, 548), (832, 782), (538, 874)], fill=LIGHT)
    # spine + a single bright page line on each side (readable even at 32px)
    draw.line([(512, 574), (512, 922)], fill=GOLD, width=22)
    draw.line([(468, 634), (258, 586)], fill=(219, 166, 82, 255), width=14)
    draw.line([(556, 634), (766, 586)], fill=(219, 166, 82, 255), width=14)

    # gold-ringed yin-yang floating above the open book
    cx, cy, r = 512, 342, 154
    draw.ellipse((cx - r - 22, cy - r - 22, cx + r + 22, cy + r + 22), fill=GOLD)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=LIGHT)
    draw.pieslice((cx - r, cy - r, cx + r, cy + r), start=-90, end=90, fill=DARK)
    draw.ellipse((cx - r // 2, cy - r, cx + r // 2, cy), fill=DARK)
    draw.ellipse((cx - r // 2, cy, cx + r // 2, cy + r), fill=LIGHT)
    dot = r // 6
    draw.ellipse((cx - dot, cy - r // 2 - dot, cx + dot, cy - r // 2 + dot), fill=LIGHT)
    draw.ellipse((cx - dot, cy + r // 2 - dot, cx + dot, cy + r // 2 + dot), fill=DARK)

    return image


def main() -> None:
    detailed = Image.open(ICON_PNG).convert("RGBA")
    simplified = _simplified_icon()
    small_sizes = (16, 20, 24, 32, 40, 48, 64)
    frames: list[Image.Image] = []
    for size in small_sizes:
        frames.append(simplified.resize((size, size), Image.Resampling.LANCZOS))
    # Base image must cover every requested size.
    base = detailed.resize((256, 256), Image.Resampling.LANCZOS)
    frames.append(base)
    frames.append(detailed.resize((128, 128), Image.Resampling.LANCZOS))
    sizes = [(s, s) for s in (*small_sizes, 128, 256)]
    base.save(
        ICON_ICO, format="ICO", sizes=sizes, append_images=frames,
        bitmap_format="png",
    )
    # A preview strip for docs / manual review.
    preview = Image.new("RGBA", (760, 300), (22, 20, 30, 255))
    x = 24
    for size in (16, 24, 32, 48, 64):
        frame = simplified.resize((size, size), Image.Resampling.LANCZOS)
        preview.alpha_composite(frame, (x, (300 - size) // 2))
        x += size + 26
    original_small = detailed.resize((128, 128), Image.Resampling.LANCZOS)
    preview.alpha_composite(original_small, (x + 20, 86))
    PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW)
    print(ICON_ICO)


if __name__ == "__main__":
    main()
