"""灵符背面徽章渲染验证：授权 / 试用 / 未激活。"""
from __future__ import annotations

import os
import sys

from PIL import Image

ROOT = r"D:\zack\Desktop\Develop\Shinichi-Exercise-Tools"
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from modules import dashboard_art  # noqa: E402

ASSETS = os.path.join(ROOT, "assets")
OUT = os.path.join(ROOT, "tools", "shots", "license_tile_back.png")
OUT_NO = os.path.join(ROOT, "tools", "shots", "license_tile_back_no.png")


def make(access: str, value: str):
    return {
        "id": "license", "kind": "stat", "tone": "yukari", "char": "yukari",
        "title": "灵符", "value": value, "unit": "", "sub": "", "span": [2, 1],
        "access": access, "back_title": "灵符",
        "back_lines": ["本机灵符 …414F", "版本 1.2.0", "一机一码 · 换机需重新登记。"],
    }


def main() -> None:
    for access, value, out in (("licensed", "已激活", OUT), ("trial", "试用 3 天", OUT_NO)):
        im = dashboard_art.render_tile(make(access, value), 440, 215, "back", ASSETS)
        im.convert("RGB").save(out)
        print("saved", out, im.size)
    # 拼一张三联图方便看
    imgs = [dashboard_art.render_tile(make(a, v), 440, 215, "back", ASSETS).convert("RGB")
            for a, v in (("licensed", "已激活"), ("trial", "试用 3 天"), ("no", "未激活"))]
    combo = Image.new("RGB", (440, 215 * 3 + 20), (20, 18, 33))
    for i, im in enumerate(imgs):
        combo.paste(im, (0, i * (215 + 10)))
    combo.save(os.path.join(ROOT, "tools", "shots", "license_tile_back_all.png"))


if __name__ == "__main__":
    main()
