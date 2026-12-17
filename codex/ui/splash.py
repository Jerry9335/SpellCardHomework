"""Codex 启动画面：单张 16:9 图 + 东方风阶段文案 + 进度条。"""
from __future__ import annotations

import time
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from PIL import Image, ImageDraw, ImageEnhance, ImageOps, ImageTk

from .. import theme as theme_mod
from ..paths import SPLASH_PATH
from ..version import APP_NAME, APP_NAME_EN, APP_VERSION_DISPLAY

TITLE_COLOR = "#f6dfa2"
SUB_COLOR = "#f0e7d8"
MUTED = "#d6c6b3"
BAR_TRACK = "#3b302b"
BAR_FILL = "#f0ca77"

# 阶段文案按“书库被翻开”的顺序推进；文案位于进度条上方。
STAGES: tuple[tuple[str, float], ...] = (
    ("正在翻开符卡 Codex 的书页…", 0.00),
    ("正在清点两册秘典的目录…", 0.12),
    ("正在加载符卡作业簿相关文件…", 0.26),
    ("正在加载符卡单词簿相关文件…", 0.44),
    ("正在稳住幻想乡的结界…", 0.62),
    ("正在铺开博丽书库的夜色…", 0.76),
    ("正在点亮小窗与托盘的灵火…", 0.90),
    ("书页已翻到门口，请进…", 1.00),
)


def _pick_font(master: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    try:
        families = set(tkfont.families(master))
    except tk.TclError:
        families = set()
    for name in candidates:
        if name in families:
            return name
    return fallback


class SplashWindow:
    """盖在主窗口上的无边框启动画面；完成后调用 on_done。"""

    def __init__(
        self, master: tk.Misc, on_done: Callable[[], None], *,
        duration_ms: int = 2200, hold_ms: int = 220,
        theme_mode: str = theme_mod.MODE_FOLLOW,
    ) -> None:
        self.master = master
        self.on_done = on_done
        self._done = False
        self._after_id: str | None = None
        self._finish_job: str | None = None
        self._finish_scheduled = False
        self._duration = max(0.6, duration_ms / 1000.0)
        self._theme_mode = str(theme_mode or theme_mod.MODE_FOLLOW)
        self._hold = max(0, hold_ms) / 1000.0
        self._started_at = time.monotonic()
        self._full_at: float | None = None
        self._stage_index = 0

        sw = max(900, master.winfo_screenwidth())
        sh = max(600, master.winfo_screenheight())
        # 启动画面保持 16:9，但不再铺满屏幕：默认 960×540 逻辑像素，
        # 小屏幕上再按可用区域收紧。高 DPI 下 Tk 会按系统缩放换算实际像素。
        width = min(960, max(720, int(sw * 0.68)))
        height = int(round(width * 9 / 16))
        max_height = max(420, int(sh * 0.66))
        if height > max_height:
            height = max_height
            width = int(round(height * 16 / 9))
        width = max(700, min(width, sw - 40))
        height = max(400, min(height, sh - 40))
        self._width, self._height = width, height
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)

        self.top = tk.Toplevel(master)
        self.top.overrideredirect(True)
        try:
            self.top.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.top.geometry(f"{width}x{height}+{x}+{y}")
        self.top.configure(bg="#06060c")

        self._title_font = _pick_font(
            self.top, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._latin_font = _pick_font(self.top, ("Georgia", "Times New Roman", "Segoe UI", "Microsoft YaHei"), "Georgia")
        self._ui_font = _pick_font(self.top, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei")

        self.canvas = tk.Canvas(
            self.top, width=width, height=height, bd=0, highlightthickness=0, bg="#06060c"
        )
        self.canvas.pack(fill="both", expand=True)
        self._build()

        # 进度条跑满且停留片刻前，不响应点击/按键跳过，也不提前进入主界面。
        self.top.protocol("WM_DELETE_WINDOW", lambda: None)
        self.top.after(60, self._focus)

        # 等窗口真正画出第一帧后再开始计时，避免图片装载时间吃掉前面的阶段文案。
        self.top.after(90, self._begin_animation)

    # ------------------------------------------------------------------ build
    def _build(self) -> None:
        width, height = self._width, self._height
        try:
            source = Image.open(SPLASH_PATH).convert("RGB")
            image = ImageOps.fit(
                source, (width, height), method=Image.LANCZOS, centering=(0.5, 0.42)
            )
        except Exception:
            image = Image.new("RGB", (width, height), (7, 8, 16))

        active, phase = theme_mod.resolve_theme_mode(self._theme_mode)
        if active == theme_mod.MODE_MOOD:
            tint, amount, brightness = {
                "day": ((132, 96, 62), 0.07, 1.04),
                "afternoon": ((118, 54, 28), 0.09, 1.00),
                "night": ((10, 14, 42), 0.09, 0.95),
            }.get(phase, ((64, 42, 28), 0.08, 1.0))
            image = Image.blend(image, Image.new("RGB", (width, height), tint), amount)
            image = ImageEnhance.Brightness(image).enhance(brightness)

        # 为叠加文字压暗顶部/底部，同时保留原图的夜色。
        image = Image.blend(image, Image.new("RGB", (width, height), (4, 5, 12)), 0.10)
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        top_h = max(120, int(height * 0.30))
        for yy in range(top_h):
            alpha = int(150 * ((1 - yy / max(1, top_h)) ** 1.45))
            if alpha:
                draw.line([(0, yy), (width, yy)], fill=(2, 2, 8, alpha))
        bottom_h = max(80, int(height * 0.26))
        for yy in range(bottom_h):
            alpha = int(185 * ((yy / max(1, bottom_h)) ** 1.25))
            if alpha:
                draw.line([(0, height - bottom_h + yy), (width, height - bottom_h + yy)], fill=(2, 2, 8, alpha))
        image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")

        self._image = ImageTk.PhotoImage(image)
        self.canvas.create_image(0, 0, anchor="nw", image=self._image)

        cx = width / 2
        title_size = max(26, int(height * 0.058))
        sub_size = max(12, int(height * 0.022))
        version_size = max(10, int(height * 0.017))
        stage_size = max(10, int(height * 0.017))

        title_y = max(60, int(height * 0.125))
        self.canvas.create_text(
            cx + 2, title_y + 3, text=APP_NAME, font=(self._title_font, title_size, "bold"),
            fill="#08060c", justify="center",
        )
        self.canvas.create_text(
            cx, title_y, text=APP_NAME, font=(self._title_font, title_size, "bold"),
            fill=TITLE_COLOR, justify="center",
        )
        self.canvas.create_text(
            cx, title_y + title_size + 12, text=APP_NAME_EN,
            font=(self._latin_font, sub_size, "italic"), fill=SUB_COLOR, justify="center",
        )
        self.canvas.create_text(
            width - 34, 30, anchor="ne", text=APP_VERSION_DISPLAY,
            font=(self._latin_font, version_size), fill="#08060c", justify="right",
        )
        self.canvas.create_text(
            width - 36, 28, anchor="ne", text=APP_VERSION_DISPLAY,
            font=(self._latin_font, version_size), fill=TITLE_COLOR, justify="right",
        )

        self._bar_width = min(int(width * 0.60), 760)
        self._bar_x = int((width - self._bar_width) / 2)
        self._bar_y = int(height - max(42, height * 0.09))
        self.canvas.create_rectangle(
            self._bar_x, self._bar_y, self._bar_x + self._bar_width, self._bar_y + 3,
            fill=BAR_TRACK, outline="",
        )
        self._bar_fill = self.canvas.create_rectangle(
            self._bar_x, self._bar_y, self._bar_x + 1, self._bar_y + 3,
            fill=BAR_FILL, outline="",
        )
        self._stage_item = self.canvas.create_text(
            cx, self._bar_y - 28, text=STAGES[0][0],
            font=(self._ui_font, stage_size), fill=MUTED, justify="center",
        )

    def _focus(self) -> None:
        try:
            self.top.focus_force()
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- animation
    def _begin_animation(self) -> None:
        if self._done:
            return
        self._started_at = time.monotonic()
        self._tick()

    def _tick(self) -> None:
        if self._done:
            return
        elapsed = time.monotonic() - self._started_at
        pct = min(1.0, elapsed / self._duration)
        while self._stage_index + 1 < len(STAGES) and pct >= STAGES[self._stage_index + 1][1]:
            self._stage_index += 1
            try:
                self.canvas.itemconfigure(self._stage_item, text=STAGES[self._stage_index][0])
            except tk.TclError:
                return
        fill_width = max(1, int(self._bar_width * pct))
        try:
            self.canvas.coords(self._bar_fill, self._bar_x, self._bar_y, self._bar_x + fill_width, self._bar_y + 3)
        except tk.TclError:
            return
        if pct >= 1.0:
            if not self._finish_scheduled:
                self._finish_scheduled = True
                self._full_at = time.monotonic()
                try:
                    self._finish_job = self.top.after(int(self._hold * 1000), self._finish)
                except tk.TclError:
                    self._finish_job = None
            return
        try:
            self._after_id = self.top.after(30, self._tick)
        except tk.TclError:
            self._after_id = None

    def _finish(self) -> None:
        if self._done:
            return
        # 兜底：只有进度条已经填满且停留时间已到才允许真正完成。
        if self._full_at is None:
            return
        remaining = self._hold - (time.monotonic() - self._full_at)
        if remaining > 0:
            try:
                self._finish_job = self.top.after(int(remaining * 1000) + 15, self._finish)
            except tk.TclError:
                self._finish_job = None
            return
        self._done = True
        if self._after_id is not None:
            try:
                self.top.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        if self._finish_job is not None:
            try:
                self.top.after_cancel(self._finish_job)
            except tk.TclError:
                pass
            self._finish_job = None
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        self.on_done()
