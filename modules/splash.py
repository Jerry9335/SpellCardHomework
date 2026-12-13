"""动态启动画面：阶段进度 + 实时状态文字。

设计原则：
- 只做“阶段进度”，不伪造字节级进度；
- 主线程构建 App 时进度停在本阶段，文字保持可见；
- 授权/首启用 handoff 淡出，不假装跑到 100%；
- 经典图保留烘焙的版本/版权，进度层压在其上方。
"""
from __future__ import annotations

import math
import time
import tkinter as tk
from dataclasses import dataclass


@dataclass(frozen=True)
class SplashStage:
    key: str
    label: str
    target: float


# 目标值是“阶段起点”，不是按时间线性增长。
STAGES = (
    SplashStage("intro", "正在唤醒符卡簿", 0.10),
    SplashStage("config", "正在读取结界配置", 0.20),
    SplashStage("auth", "正在校验授权结界", 0.32),
    SplashStage("theme", "正在铺开晨午宵绘卷", 0.48),
    SplashStage("ui", "正在搭建神社主界面", 0.68),
    SplashStage("tray", "正在点亮托盘与雪见", 0.86),
    SplashStage("ready", "准备完毕，正在进入", 1.00),
)
_BY_KEY = {s.key: s for s in STAGES}


class SplashModel:
    """纯逻辑，不碰 Tk；方便单测。"""

    def __init__(self, min_ms: int = 1500) -> None:
        self.min_ms = max(0, int(min_ms))
        self._start = time.monotonic()
        self.current = 0.0
        self.target = STAGES[0].target
        self.key = STAGES[0].key
        self.label = STAGES[0].label
        self.mode = "loading"  # loading / finishing / handoff / failed

    # ------------------------------------------------------------------ 阶段
    def stage(self, key: str) -> bool:
        if self.mode != "loading":
            return False
        s = _BY_KEY.get(key)
        if s is None:
            return False
        # 只前进不后退；重复/过期 key 不换文字。
        if s.target <= self.target + 1e-9:
            return False
        self.key = s.key
        self.label = s.label
        self.target = s.target
        return True

    def finish(self) -> bool:
        if self.mode != "loading":
            return False
        self.mode = "finishing"
        self.key = "ready"
        self.label = "准备完毕，正在进入"
        self.target = 1.0
        return True

    def handoff(self, label: str = "结界需要确认") -> bool:
        if self.mode != "loading":
            return False
        self.mode = "handoff"
        self.label = label
        return True

    def fail(self, label: str = "启动遇到问题") -> bool:
        if self.mode in ("handoff", "failed"):
            return False
        self.mode = "failed"
        self.label = label
        return True

    # ------------------------------------------------------------------ 时间
    def advance(self, dt: float) -> None:
        if self.mode in ("handoff", "failed"):
            return
        dt = max(0.0, min(0.2, float(dt)))
        if dt <= 0:
            return
        # 按时间收敛，避免掉帧后突然跳满。
        step = 1.0 - math.exp(-dt * 7.0)
        self.current += (self.target - self.current) * step
        if self.current > self.target:
            self.current = self.target
        # 缓动是渐近的；接近目标时收口，避免 86% 永远显示成 85%。
        if abs(self.current - self.target) < 0.0015:
            self.current = self.target
        if self.mode == "finishing" and self.current > 0.998:
            self.current = 1.0

    @property
    def percent(self) -> int:
        return int(max(0.0, min(1.0, self.current)) * 100 + 1e-9)

    def min_remaining(self) -> float:
        return max(0.0, self.min_ms / 1000.0 - (time.monotonic() - self._start))


class SplashView:
    """在已有 Canvas 上画进度层；不负责窗口/图片。"""

    def __init__(self, canvas: tk.Canvas, *, mode: str) -> None:
        self.canvas = canvas
        self.mode = mode
        if mode == "classic":
            self.x0, self.x1 = 425, 855
            self.y_status, self.y_bar = 596, 620
            self.gold = "#f0c75b"
            self.gold_hi = "#ffe6a0"
            self.text = "#f8e8c6"
            self.pct = "#e2c484"
            self.shadow = "#160d12"
            self.track_border = "#5a4226"
            self.track = "#1a1218"
        else:
            self.x0, self.x1 = 430, 850
            self.y_status, self.y_bar = 618, 642
            self.gold = "#f1c75b"
            self.gold_hi = "#ffe9b8"
            self.text = "#f2e6f8"
            self.pct = "#d8c8e8"
            self.shadow = "#120d18"
            self.track_border = "#4f3d26"
            self.track = "#151019"

        self._font_status = ("KaiTi", 15)
        self._font_pct = ("Microsoft YaHei UI", 10, "bold")

        self._label = ""
        self._dots_phase = 0
        self._last_dots = time.monotonic()
        self._status_color = self.text

        self._status_shadow = canvas.create_text(
            641, self.y_status + 1, text="", anchor="center",
            font=self._font_status, fill=self.shadow)
        self._status = canvas.create_text(
            640, self.y_status, text="", anchor="center",
            font=self._font_status, fill=self.text)
        self._percent = canvas.create_text(
            self.x1 + 14, self.y_bar, text="0%", anchor="w",
            font=self._font_pct, fill=self.pct)

        canvas.create_line(self.x0, self.y_bar, self.x1, self.y_bar,
                           width=9, fill=self.track_border, capstyle="round")
        canvas.create_line(self.x0, self.y_bar, self.x1, self.y_bar,
                           width=6, fill=self.track, capstyle="round")
        self._fill = canvas.create_line(
            self.x0, self.y_bar, self.x0 + 1, self.y_bar,
            width=6, fill=self.gold, capstyle="round")
        self._fill_hi = canvas.create_line(
            self.x0, self.y_bar - 1, self.x0 + 1, self.y_bar - 1,
            width=2, fill=self.gold_hi, capstyle="round")
        self._shine = canvas.create_line(
            self.x0, self.y_bar, self.x0 + 1, self.y_bar,
            width=2, fill=self.gold_hi, capstyle="round", state="hidden")
        self._diamond = canvas.create_polygon(
            self.x0, self.y_bar - 6, self.x0 + 6, self.y_bar,
            self.x0, self.y_bar + 6, self.x0 - 6, self.y_bar,
            fill="#fff0c8", outline="#a87830")

    # ------------------------------------------------------------------ 文字
    def _suffix(self) -> str:
        return ("…", "..", ".")[self._dots_phase % 3]

    def _apply_status(self) -> None:
        text = self._label + self._suffix()
        self.canvas.itemconfigure(self._status, text=text, fill=self._status_color)
        self.canvas.itemconfigure(self._status_shadow, text=text)

    def set_stage(self, label: str) -> None:
        if label == self._label:
            return
        self._label = label
        self._dots_phase = 0
        self._last_dots = time.monotonic()
        self._status_color = self.text
        self._apply_status()

    def set_failed(self, label: str) -> None:
        self._label = label
        self._dots_phase = 0
        self._last_dots = time.monotonic()
        self._status_color = "#ff9a8a"
        self._apply_status()

    # ------------------------------------------------------------------ 动画
    def animate(self, current: float, percent: int, now: float) -> None:
        x = self.x0 + (self.x1 - self.x0) * max(0.0, min(1.0, current))
        x = max(self.x0 + 1, x)
        self.canvas.coords(self._fill, self.x0, self.y_bar, x, self.y_bar)
        self.canvas.coords(self._fill_hi, self.x0, self.y_bar - 1, x, self.y_bar - 1)
        self.canvas.itemconfigure(self._percent, text=f"{percent}%")
        self.canvas.coords(self._diamond,
                           x, self.y_bar - 6, x + 6, self.y_bar,
                           x, self.y_bar + 6, x - 6, self.y_bar)

        # 低透明度微光：只在有进度时显示。
        if current > 0.03:
            span = max(1.0, x - self.x0)
            pos = self.x0 + ((now * 90.0) % span)
            self.canvas.coords(self._shine, pos - 6, self.y_bar, pos + 6, self.y_bar)
            self.canvas.itemconfigure(self._shine, state="normal")
        else:
            self.canvas.itemconfigure(self._shine, state="hidden")

        if now - self._last_dots > 0.42:
            self._dots_phase += 1
            self._last_dots = now
            self._apply_status()


class SplashController:
    """窗口/图片由 app.make_splash 建好，这里只管阶段、动画、淡出。"""

    def __init__(self, root: tk.Tk, top: tk.Toplevel, canvas: tk.Canvas,
                 photo, *, mode: str, min_ms: int = 1500) -> None:
        self.root = root
        self.top = top
        self.canvas = canvas
        self.photo = photo
        self.mode = mode
        self.model = SplashModel(min_ms)
        self.view = SplashView(canvas, mode=mode)
        self.view.set_stage(self.model.label)
        self._tick_job = None
        self._fade_job = None
        self._finish_job = None
        self._destroyed = False
        self._last = time.monotonic()
        self._fade_start = 0.0
        self._fade_len = 0.22
        try:
            self.top.attributes("-alpha", 1.0)
        except tk.TclError:
            pass
        self._tick()

    # ------------------------------------------------------------------ API
    def stage(self, key: str) -> None:
        if self._destroyed:
            return
        if self.model.stage(key):
            self.view.set_stage(self.model.label)

    def flush(self) -> None:
        try:
            self.top.update_idletasks()
        except tk.TclError:
            pass

    def hold(self, seconds: float = 0.12) -> None:
        """让阶段文字/进度在重活前真正画出来；不是假等待。"""
        end = time.monotonic() + max(0.0, float(seconds))
        while time.monotonic() < end and not self._destroyed:
            now = time.monotonic()
            dt = now - self._last
            self._last = now
            self.model.advance(dt)
            self.view.animate(self.model.current, self.model.percent, now)
            try:
                self.top.update()
            except tk.TclError:
                self._destroyed = True
                return
            time.sleep(0.012)

    def finish(self) -> None:
        if self._destroyed or not self.model.finish():
            return
        self.view.set_stage(self.model.label)
        remaining = self.model.min_remaining()
        if remaining > 0:
            if self._finish_job is None:
                self._finish_job = self.top.after(
                    int(remaining * 1000), self._begin_fade)
        else:
            self._begin_fade()

    def handoff(self, label: str = "结界需要确认") -> None:
        if self._destroyed or not self.model.handoff(label):
            return
        self.view.set_stage(self.model.label)
        self._begin_fade(0.16)

    def fail(self, label: str = "启动遇到问题") -> None:
        if self._destroyed or not self.model.fail(label):
            return
        self.view.set_failed(self.model.label)
        self._begin_fade(0.20)

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        for job in (self._tick_job, self._fade_job, self._finish_job):
            if job is not None:
                try:
                    self.top.after_cancel(job)
                except tk.TclError:
                    pass
        self._tick_job = self._fade_job = self._finish_job = None
        try:
            if self.top.winfo_exists():
                self.top.destroy()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ 内部
    def _tick(self) -> None:
        if self._destroyed:
            return
        now = time.monotonic()
        dt = now - self._last
        self._last = now
        self.model.advance(dt)
        self.view.animate(self.model.current, self.model.percent, now)
        try:
            self._tick_job = self.top.after(33, self._tick)
        except tk.TclError:
            self._destroyed = True

    def _begin_fade(self, seconds: float = 0.22) -> None:
        if self._destroyed or self._fade_job is not None:
            return
        # 完成态直接收在 100%，避免最短时间内淡出时还停在 96%。
        if self.model.mode == "finishing":
            self.model.current = 1.0
            self.view.animate(self.model.current, self.model.percent, time.monotonic())
        self._fade_len = max(0.05, float(seconds))
        self._fade_start = time.monotonic()
        self._fade_step()

    def _fade_step(self) -> None:
        if self._destroyed:
            return
        t = (time.monotonic() - self._fade_start) / self._fade_len
        alpha = max(0.0, 1.0 - t)
        try:
            self.top.attributes("-alpha", alpha)
        except tk.TclError:
            pass
        if t >= 1.0:
            self.destroy()
            return
        try:
            self._fade_job = self.top.after(16, self._fade_step)
        except tk.TclError:
            self._destroyed = True
