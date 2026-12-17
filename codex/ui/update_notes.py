"""First-launch-after-upgrade release-notes popup with Markdown rendering."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from ..markdown_view import render_markdown
from ..paths import ICON_ICO
from ..version import APP_NAME, APP_VERSION_DISPLAY
from ..win32 import pin_window_topmost

C_BG = "#0b0a12"
C_PANEL = "#17121d"
C_PANEL_2 = "#21182b"
C_GOLD = "#e8c37c"
C_TEXT = "#f2e6d8"
C_MUTED = "#b7a9a5"
C_BORDER = "#3f3044"


def _pick_font(master: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    try:
        families = set(tkfont.families(master))
    except tk.TclError:
        families = set()
    for name in candidates:
        if name in families:
            return name
    return fallback


class UpdateNotesWindow(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Misc,
        source: str,
        version: str = APP_VERSION_DISPLAY,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_close = on_close
        self._closed = False
        self._topmost_job = None
        self._title_font = _pick_font(
            self, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "SimSun"), "Microsoft YaHei"
        )
        self._ui_font = _pick_font(
            self, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self.withdraw()
        self.title(f"文文的号外 · {APP_NAME}")
        self.configure(bg=C_BG)
        try:
            self.iconbitmap(default=str(ICON_ICO))
        except Exception:
            pass
        self.resizable(True, True)
        self.minsize(640, 460)
        self._build(source, version)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())
        self._center(860, 680)
        self.deiconify()
        try:
            self.attributes("-topmost", True)
            self.lift()
            self.focus_set()
        except tk.TclError:
            pass
        self.bind("<Map>", lambda _e: self._enforce_topmost(), add="+")
        self.bind("<FocusIn>", lambda _e: self._enforce_topmost(), add="+")
        self.after_idle(self._enforce_topmost)
        self._keep_topmost()

    def _topmost_hwnd(self) -> int:
        """取 Tk 顶层包装窗口的真实 HWND；失败时退回 winfo_id。"""
        try:
            frame = self.wm_frame()
            if frame:
                return int(str(frame), 16)
        except Exception:
            pass
        try:
            return int(self.winfo_id())
        except Exception:
            return 0

    def _enforce_topmost(self) -> None:
        """把更新说明固定在所有窗口之上，不抢焦点、不阻止用户关闭。"""
        if self._closed:
            return
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        try:
            self.update_idletasks()
        except tk.TclError:
            pass
        hwnd = self._topmost_hwnd()
        if hwnd:
            pin_window_topmost(hwnd)
        try:
            self.lift()
        except tk.TclError:
            pass

    def _keep_topmost(self) -> None:
        """周期性重申置顶，防止被后续出现的置顶窗口压住；关闭即取消。"""
        self._topmost_job = None
        if self._closed:
            return
        self._enforce_topmost()
        try:
            self._topmost_job = self.after(400, self._keep_topmost)
        except tk.TclError:
            self._topmost_job = None

    def _center(self, width: int, height: int) -> None:
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        except tk.TclError:
            sw, sh = 1280, 800
        width = min(width, max(640, sw - 80))
        height = min(height, max(460, sh - 80))
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build(self, source: str, version: str) -> None:
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=26, pady=(20, 8))
        tk.Label(
            head, text="文文的号外 · 新刊卷首", bg=C_BG, fg=C_GOLD,
            font=(self._title_font, 24, "bold"), anchor="w",
        ).pack(side="left")
        tk.Label(
            head, text=f"更新说明 · {APP_NAME} · {version}", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 10), anchor="w",
        ).pack(side="left", padx=(14, 0), pady=(9, 0))
        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=26)
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=26, pady=(14, 10))
        box = tk.Frame(body, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True)
        text = tk.Text(
            box, wrap="word", bg=C_PANEL, fg=C_TEXT, bd=0,
            highlightthickness=0, padx=12, pady=10,
            font=("SimSun", 11), state="disabled", cursor="arrow",
        )
        scroll = tk.Scrollbar(
            box, orient="vertical", command=text.yview,
            bg=C_PANEL_2, troughcolor=C_PANEL, bd=0,
            activebackground=C_BORDER, highlightthickness=0,
        )
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        text.bind(
            "<MouseWheel>",
            lambda event: (text.yview_scroll(int(-event.delta / 120), "units"), "break")[1],
        )
        render_markdown(
            text, source,
            colors={
                "bg": C_PANEL, "text": C_TEXT, "gold": C_GOLD, "muted": C_MUTED,
                "border": C_BORDER, "panel2": C_PANEL_2, "link": "#7fd8e8",
            },
            fonts={"zh": "SimSun", "latin": "Times New Roman"},
            base_size=11,
        )
        text.yview_moveto(0.0)
        foot = tk.Frame(self, bg=C_BG)
        foot.pack(fill="x", padx=26, pady=(0, 18))
        self._close_btn = tk.Button(
            foot, text="知道了，继续翻开书页", command=self.close,
            bg=C_GOLD, fg="#2a1d13", activebackground="#ffe3a1",
            activeforeground="#1a120d", relief="flat", bd=0,
            padx=18, pady=7, cursor="hand2", font=(self._ui_font, 10, "bold"),
        )
        self._close_btn.pack(side="right")
        tk.Label(
            foot, text="新刊卷首语 · 首次启动新版本时阅读（更新说明）", bg=C_BG, fg="#8d8185",
            font=(self._ui_font, 9), anchor="w",
        ).pack(side="left")
        try:
            self._close_btn.focus_set()
        except tk.TclError:
            pass

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._cancel_topmost()
        try:
            self.destroy()
        except tk.TclError:
            pass
        callback = self._on_close
        self._on_close = None
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    def _cancel_topmost(self) -> None:
        job = getattr(self, "_topmost_job", None)
        self._topmost_job = None
        if job is not None:
            try:
                self.after_cancel(job)
            except tk.TclError:
                pass

    def destroy(self) -> None:
        self._closed = True
        self._cancel_topmost()
        try:
            super().destroy()
        except tk.TclError:
            pass
