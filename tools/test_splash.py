"""动态启动画面：纯模型 + Tk 冒烟。"""
from __future__ import annotations

import os
import sys
import time
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from modules.splash import SplashController, SplashModel, STAGES

ok = 0
fail = 0


def check(cond, name, detail=""):
    global ok, fail
    if cond:
        ok += 1
        print(f"  OK  {name}")
    else:
        fail += 1
        print(f"  FAIL {name}  {detail}")


def settle(m: SplashModel, seconds: float = 3.0) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        m.advance(0.05)
        if abs(m.current - m.target) < 0.001:
            return


def main() -> None:
    print("=== model ===")
    m = SplashModel(min_ms=0)
    check(m.key == "intro" and m.label == "正在唤醒符卡簿", "初始 intro")
    check(m.percent == 0, "初始 0%", m.percent)
    settle(m)
    check(m.percent == 10, "intro 到 10%", m.percent)

    order = ["config", "auth", "theme", "ui", "tray"]
    for key in order:
        before = m.target
        check(m.stage(key), f"stage {key}", key)
        check(m.target > before, f"{key} 目标前进", (before, m.target))
        settle(m)
    check(m.percent == 86, "tray 到 86%", m.percent)
    check(not m.stage("auth"), "阶段不后退", m.key)
    check(m.key == "tray", "后退时不换 key", m.key)

    check(m.finish(), "finish 接受")
    check(m.mode == "finishing", "finish 模式")
    settle(m)
    check(m.percent == 100, "finish 到 100%", m.percent)
    check(not m.finish(), "finish 只一次")

    print("=== handoff ===")
    h = SplashModel(min_ms=0)
    h.stage("config")
    h.stage("auth")
    h.advance(0.2)
    pct = h.percent
    check(h.handoff("结界需要确认"), "handoff 接受")
    h.advance(2.0)
    check(h.percent == pct, "handoff 不跳到 100%", (pct, h.percent))
    check(h.mode == "handoff", "handoff 模式")
    check(not h.stage("ui"), "handoff 后不接阶段")
    check(not h.finish(), "handoff 后不 finish")

    print("=== fail ===")
    f = SplashModel(min_ms=0)
    f.stage("ui")
    check(f.fail("启动遇到问题"), "fail 接受")
    check(f.mode == "failed", "fail 模式")
    check(not f.finish(), "fail 后不 finish")
    check(not f.handoff("x"), "fail 后不 handoff")

    print("=== min duration ===")
    mm = SplashModel(min_ms=1500)
    check(mm.min_remaining() > 1.3, "最短时间初始 >1.3s", mm.min_remaining())
    check(mm.min_remaining() <= 1.5, "最短时间初始 <=1.5s", mm.min_remaining())

    print("=== Tk smoke ===")
    try:
        root = tk.Tk()
        root.withdraw()
        top = tk.Toplevel(root)
        top.withdraw()
        canvas = tk.Canvas(top, width=1280, height=720)
        c = SplashController(root, top, canvas, None, mode="classic", min_ms=0)
        c.stage("config")
        c.stage("auth")
        c.stage("ui")
        c.flush()
        c.fail("测试失败")
        root.update()
        c.destroy()
        root.destroy()
        check(True, "controller 创建/阶段/失败/销毁")
    except tk.TclError as exc:
        check(False, "Tk 冒烟", str(exc))
    except Exception as exc:
        check(False, "Tk 冒烟", repr(exc))

    print(f"\nRESULT: {'PASS' if fail == 0 else 'FAIL'}  ({ok} ok, {fail} fail)")
    raise SystemExit(0 if fail == 0 else 1)


if __name__ == "__main__":
    main()
