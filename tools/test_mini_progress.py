"""悬浮小条冒烟测试：构建、更新、显隐。"""
from __future__ import annotations

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402

from modules import auto_progress, mini_progress, theme  # noqa: E402


def pump(root, seconds: float = 0.4) -> None:
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        time.sleep(0.02)


def main() -> None:
    root = tk.Tk()
    root.geometry("500x320+60+60")
    prog = auto_progress.AutoProgress()
    prog.start()
    prog.observe(qno=7, total=20,
                 marks={1: "correct", 2: "correct", 3: "correct",
                        4: "incorrect", 5: "partial"},
                 part=[1, 5], part_judged=False)
    prog.set_stage("thinking")

    mini = mini_progress.MiniProgress(
        root, theme.NEW_COLORS, "Microsoft YaHei UI")
    mini.show()
    mini.update_snapshot(prog.snapshot())
    pump(root)
    assert "Q7/20" in mini.title_lbl.cget("text"), mini.title_lbl.cget("text")
    assert "运行中" in mini.state_lbl.cget("text")
    print("  OK  悬浮条数值/状态")

    prog.finish("stopped", "停在 Q7")
    mini.update_snapshot(prog.snapshot())
    pump(root)
    assert "已停止" in mini.state_lbl.cget("text")
    print("  OK  悬浮条终止态")

    mini.hide()
    assert mini.state() == "withdrawn"
    mini.destroy()
    root.destroy()
    print("RESULT: PASS")


if __name__ == "__main__":
    main()
