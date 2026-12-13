"""雪见精灵回归：六出形状、三层尺寸、旋相差异、α 分层。"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from modules import snow_sprites as sp  # noqa: E402

checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))


def alpha_at(im, x: int, y: int) -> int:
    if 0 <= x < im.width and 0 <= y < im.height:
        return im.getpixel((x, y))[3]
    return 0


def arm_hits(im) -> int:
    """从中心沿 6 个方向各取 3 个采样点，统计「有东西」的方向数。"""
    cx, cy = im.width // 2, im.height // 2
    radius = max(2.0, min(cx, cy) * 0.62)
    hits = 0
    for k in range(6):
        ang = math.radians(k * 60.0)
        found = False
        for f in (0.55, 0.75, 0.95):
            x = int(round(cx + radius * f * math.cos(ang)))
            y = int(round(cy + radius * f * math.sin(ang)))
            if alpha_at(im, x, y) > 8:
                found = True
                break
        hits += 1 if found else 0
    return hits


def main() -> None:
    bank = sp.build_bank(1.0, "night")
    check("精灵总数 3×12", len(bank) == 3 * sp.ROTATIONS, str(len(bank)))
    check("三层齐全", {k[0] for k in bank} == {"far", "mid", "near"})
    check("旋相齐全", {k[1] for k in bank} == set(range(sp.ROTATIONS)))

    for layer, base in sp.BASE_SIZE.items():
        im = bank[(layer, 0)]
        check(f"{layer} 尺寸 {base}", im.width == base and im.height == base,
              f"{im.width}x{im.height}")
        check(f"{layer} 为 RGBA", im.mode == "RGBA", im.mode)

    # α 分层：近 > 中 > 远
    top = {layer: bank[(layer, 0)].getchannel("A").getextrema()[1]
           for layer in sp.BASE_SIZE}
    check("近层最实", top["near"] > top["mid"] > top["far"], str(top))
    check("远层约 45%", 90 <= top["far"] <= 170, str(top["far"]))

    # 六出形状：近层至少 5 个方向能打出点
    near = bank[("near", 0)]
    check("近层是六出", arm_hits(near) >= 5, f"{arm_hits(near)}/6")
    mid = bank[("mid", 0)]
    check("中层是六出", arm_hits(mid) >= 5, f"{arm_hits(mid)}/6")

    # 旋相确实不同
    a = bank[("near", 0)].tobytes()
    b = bank[("near", 1)].tobytes()
    check("5° 旋相不同", a != b)

    # 缩放与兜底
    big = sp.build_bank(1.5, "day")
    check("DPI 缩放", big[("near", 0)].width == int(round(sp.BASE_SIZE["near"] * 1.5)), str(big[("near", 0)].width))
    odd = sp.build_bank(1.0, "不存在的时段")
    check("未知时段回退夜色", odd[("near", 0)].getpixel((8, 8))[3] > 0)

    bad = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("OK  " if ok else "BAD ") + f"{name:26s} {detail}")
    print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    main()
