"""雪见精灵：把六出冰晶画成位图，供 Canvas 贴图。

不用字体里的 ❄：那东西依赖系统字体（Segoe UI Symbol 缺失就是豆腐块），
在 Win11 上还常被 Segoe UI Emoji 抢去渲染成彩色 emoji，颜色、透明度、
旋转都不受控。自己画位图，形状/α/旋相全在自己手里。
"""
from __future__ import annotations

import math
from functools import lru_cache

from PIL import Image, ImageDraw

# 三层基础直径（96 DPI 下的像素）
BASE_SIZE = {"far": 8, "mid": 12, "near": 17}
# 烘进精灵里的不透明度：远层 45% 左右，像雾里的雪
LAYER_ALPHA = {"far": 122, "mid": 205, "near": 250}
# 六个旋相，10° 一档（六出冰晶 60° 一个对称周期）
ROTATIONS = 12
ANGLE_STEP = 5.0
# 按时段微调的色温
PHASE_TINT = {
    "day": (255, 246, 234),
    "afternoon": (255, 255, 255),
    "night": (207, 224, 255),
}


@lru_cache(maxsize=256)
def make_flake(px: int, deg: float, color: tuple, alpha: int,
               detail: bool) -> Image.Image:
    """画一枚六出冰晶：4 倍超采样 + LANCZOS 缩回，边缘自带抗锯齿。"""
    ss = 4
    size = max(4, int(px))
    big = size * ss
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    c = big / 2.0
    r = c - 0.8 * ss
    # 线宽按「最终像素」算再放大，否则小雪花会被缩成一片几乎透明的灰雾
    w_main = max(1, int(round(max(0.85, size * 0.095) * ss)))
    w_br = max(1, int(round(max(0.65, size * 0.062) * ss)))

    if detail and size >= 16:
        levels = ((0.46, 0.30), (0.68, 0.24), (0.86, 0.16))
    elif detail and size >= 11:
        levels = ((0.50, 0.30), (0.76, 0.22))
    elif detail and size >= 8:
        levels = ((0.60, 0.26),)
    else:
        levels = ()

    segments: list[tuple] = []
    for k in range(6):
        ang = math.radians(deg) + k * math.pi / 3.0
        segments.append(((c, c),
                         (c + r * math.cos(ang), c + r * math.sin(ang)), w_main))
        for frac, blen in levels:
            bx = c + r * frac * math.cos(ang)
            by = c + r * frac * math.sin(ang)
            for sign in (-1, 1):
                sub = ang + sign * math.radians(58)
                segments.append(((bx, by),
                                 (bx + r * blen * math.cos(sub),
                                  by + r * blen * math.sin(sub)), w_br))

    # 先描一层极淡的暗边：亮背景（樱色绘卷）上白雪才不会糊成一片。
    halo = (10, 14, 26, max(18, int(alpha * 0.30)))
    halo_w = max(2, int(round(0.55 * ss)))
    for p1, p2, width in segments:
        draw.line([p1, p2], fill=halo, width=width + halo_w)
    for p1, p2, width in segments:
        draw.line([p1, p2], fill=color + (alpha,), width=width)

    hub = max(1, int(round(max(0.5, size * 0.05) * ss)))
    draw.ellipse([c - hub - halo_w / 2, c - hub - halo_w / 2,
                  c + hub + halo_w / 2, c + hub + halo_w / 2], fill=halo)
    draw.ellipse([c - hub, c - hub, c + hub, c + hub], fill=color + (alpha,))
    return im.resize((size, size), Image.LANCZOS)


def build_bank(scale: float = 1.0, phase: str = "night") -> dict:
    """生成精灵库：{(layer, rot): PIL.Image}。"""
    tint = PHASE_TINT.get(phase, PHASE_TINT["night"])
    bank = {}
    for layer, base in BASE_SIZE.items():
        px = max(4, int(round(base * max(0.5, float(scale)))))
        alpha = LAYER_ALPHA[layer]
        detail = layer != "far"
        for rot in range(ROTATIONS):
            bank[(layer, rot)] = make_flake(px, rot * ANGLE_STEP, tint, alpha, detail)
    return bank
