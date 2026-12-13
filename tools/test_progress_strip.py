"""进度条控件冒烟测试：构建、更新、动画收敛、终止态。"""
from __future__ import annotations

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402

from modules import auto_progress, progress_strip, theme  # noqa: E402


def pump(root, seconds: float = 0.7) -> None:
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.016)


def main() -> None:
    root = tk.Tk()
    root.geometry("1200x320+80+80")
    strip = progress_strip.ProgressStrip(
        root, colors=theme.NEW_COLORS, font_ui="Microsoft YaHei UI")
    strip.pack(fill="x", padx=0, pady=0)
    root.update()

    prog = auto_progress.AutoProgress()
    prog.start()
    prog.set_stage("thinking")
    prog.observe(qno=7, total=20,
                 marks={1: "correct", 2: "correct", 3: "correct",
                        4: "incorrect", 5: "partial"},
                 part=[1, 5], part_judged=False)
    strip.update_snapshot(prog.snapshot())
    pump(root)

    assert "25%" in strip.total_pct.cget("text"), strip.total_pct.cget("text")
    assert "Part" in strip.sub_lbl.cget("text")
    assert strip._chips["correct"][1].cget("text") == "对 3"
    print("  OK  总进度/子进度/图例文字")

    prog.finish("stopped", "停在 Q7 · Part 2/5")
    strip.update_snapshot(prog.snapshot())
    pump(root)
    assert "已停止" in strip.state_lbl.cget("text"), strip.state_lbl.cget("text")
    assert "未完成" in strip._chips["remaining"][1].cget("text")
    print("  OK  终止态与未完成斜纹")

    # 窄窗口：图例折到下方
    root.geometry("1000x320+80+80")
    pump(root, 0.5)
    assert strip._narrow is True, strip._narrow
    assert int(strip._right.grid_info().get("row") or 0) == 2
    root.geometry("1400x320+80+80")
    pump(root, 0.5)
    assert strip._narrow is False, strip._narrow
    print("  OK  窄窗口图例折行")

    strip.destroy()
    root.destroy()
    print("RESULT: PASS")


if __name__ == "__main__":
    main()
