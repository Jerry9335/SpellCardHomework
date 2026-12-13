"""雪见渲染层回归：粒子数、坐标推进、暂停、开关与销毁。"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402

from modules import snow_view  # noqa: E402

checks = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))


def main() -> None:
    root = tk.Tk()
    root.geometry("540x420+120+120")
    canvas = tk.Canvas(root, width=520, height=380, bg="#101018", highlightthickness=0)
    canvas.pack()
    root.update()

    view = snow_view.SnowField(root, canvas, amount=50, phase="night", scale=1.0)
    root.update()
    expected = snow_view.flake_count(50)
    items = canvas.find_withtag("snow")
    check("粒子数 = 雪量×1.7", len(items) == expected, f"{len(items)} vs {expected}")
    check("精灵模式（未降级）", view.fallback is False)

    # 位置确实在推进
    before = canvas.coords(items[0])[:2]
    for _ in range(6):
        view.tick()
        root.update()
    after = canvas.coords(items[0])[:2]
    check("粒子在动", before != after, f"{before} -> {after}")

    # 雪量变化重建
    view.set_amount(20)
    root.update()
    check("改雪量重建", len(canvas.find_withtag("snow")) == snow_view.flake_count(20),
          str(len(canvas.find_withtag("snow"))))

    # 暂停后不动
    view.suspend("test")
    items = canvas.find_withtag("snow")
    pos = canvas.coords(items[0])[:2]
    for _ in range(4):
        view.tick()
    check("暂停时不动", canvas.coords(items[0])[:2] == pos)
    view.resume("test")

    # 关闭再开
    view.set_enabled(False)
    root.update()
    check("关闭后清空", len(canvas.find_withtag("snow")) == 0)
    view.set_enabled(True)
    root.update()
    check("开启后恢复", len(canvas.find_withtag("snow")) > 0)

    # 时段切换换色（不报错且仍有粒子）
    view.set_phase("day")
    root.update()
    check("换时段不炸", len(canvas.find_withtag("snow")) > 0)

    # 省电档：封顶 30fps，前台后台都不提速
    view._focused = lambda: True
    check("前台 60fps", view.frame_target() == snow_view.FRAME_MS)
    view.set_saver(True)
    check("省电封顶 30fps", view.frame_target() == snow_view.SAVER_FRAME_MS)
    view._focused = lambda: False
    check("省电后台不提速", view.frame_target() == snow_view.SAVER_FRAME_MS)
    view.set_saver(False)
    check("后台 25fps", view.frame_target() == snow_view.IDLE_FRAME_MS)

    # 销毁
    view.destroy()
    root.update()
    check("销毁后清空", len(canvas.find_withtag("snow")) == 0)
    root.destroy()

    bad = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("OK  " if ok else "BAD ") + f"{name:22s} {detail}")
    print("RESULT:", "PASS" if not bad else f"FAIL ({len(bad)})")
    raise SystemExit(0 if not bad else 1)


if __name__ == "__main__":
    main()
