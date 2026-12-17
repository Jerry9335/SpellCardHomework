"""Codex 桌面小窗：88×88 图标 + 左右键操作。"""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

from ..win32 import monitor_work_area


SIZE = 88
CAPSULE_W = 348
_KEY = "#010203"
_GOLD = "#e8c37c"


class MiniWindow:
    """隐藏到托盘/后台时的小窗；左键还原最后界面，右键直选三个界面。"""

    def __init__(
        self,
        master: tk.Misc,
        icon_path: str,
        *,
        on_restore: Callable[[], None],
        on_action: Callable[[str], None],
        on_move: Callable[[tuple[int, int]], None] | None = None,
        pos: tuple[int, int] | None = None,
        badge: int = 0,
    ) -> None:
        self.master = master
        self._icon_path = icon_path
        self._badge = max(0, int(badge))
        self._scale = self._dpi_scale()
        self._px = max(SIZE, int(round(SIZE * self._scale)))
        self._capsule_w = max(CAPSULE_W, int(round(CAPSULE_W * self._scale)))
        self._on_restore = on_restore
        self._on_action = on_action
        self._on_move = on_move
        self._dragged = False
        self._press: tuple[int, int, int, int] | None = None
        self._pos = self._normalize(pos)
        self._capsule: tk.Toplevel | None = None
        self._capsule_visible = False
        self._capsule_show_job: str | None = None
        self._capsule_hide_job: str | None = None

        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass
        try:
            self.win.wm_attributes("-transparentcolor", _KEY)
        except tk.TclError:
            pass
        self.canvas = tk.Canvas(
            self.win, width=self._px, height=self._px, bd=0, highlightthickness=0, bg=_KEY
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_menu)
        self.canvas.bind("<Enter>", lambda _e: self._schedule_capsule(True))
        self.canvas.bind("<Leave>", lambda _e: self._schedule_capsule(False))
        self._render(icon_path)

    def _dpi_scale(self) -> float:
        try:
            return max(1.0, float(self.master.winfo_fpixels("1i")) / 96.0)
        except tk.TclError:
            return 1.0

    # ------------------------------------------------------------------ image
    def _render(self, icon_path: str) -> None:
        px = self._px
        ss = 3
        hi = px * ss
        # 外壳、徽标和文字在 3 倍分辨率上绘制后降采样，保持圆角与数字清晰。
        frame_hi = Image.new("RGB", (hi, hi), _KEY)
        draw = ImageDraw.Draw(frame_hi)
        inset = max(1, round(hi * 0.014))
        radius = max(6, round(hi * 0.22))
        border = max(2, round(hi * 0.022))
        outer = max(1, round(hi * 0.018))
        draw.rounded_rectangle(
            (outer, outer, hi - outer - 1, hi - outer - 1),
            radius=radius, fill="#14101e", outline="#05050a", width=max(2, border // 2),
        )
        draw.rounded_rectangle(
            (inset + border // 2, inset + border // 2,
             hi - inset - border // 2 - 1, hi - inset - border // 2 - 1),
            radius=max(4, radius - border), fill=None, outline=_GOLD, width=border,
        )
        image = frame_hi.resize((px, px), Image.LANCZOS)

        # 中央图标只做一次高质量缩放，避免“缩小→放大再缩小”的二次发糊。
        icon_side = max(8, int(round(px * 0.68)))
        try:
            icon = Image.open(icon_path).convert("RGBA")
            icon = ImageOps.contain(icon, (icon_side, icon_side), Image.LANCZOS)
            icon = icon.filter(ImageFilter.UnsharpMask(radius=0.7, percent=65, threshold=2))
            image.paste(icon, ((px - icon.width) // 2, (px - icon.height) // 2), icon)
        except Exception:
            pass

        # 徽标与状态点在独立透明层上绘制，最后叠到成图上。
        overlay_hi = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay_hi)
        dot_r = hi * 0.052
        dot_x, dot_y = hi * 0.80, hi * 0.80
        odraw.ellipse(
            (dot_x - dot_r, dot_y - dot_r, dot_x + dot_r, dot_y + dot_r),
            fill=_GOLD, outline="#2b2118", width=max(1, round(hi * 0.006)),
        )

        # 左上角红色书册数徽标；没有书册数据时不画。
        if self._badge > 0:
            badge_r = hi * 0.13
            badge_x, badge_y = hi * 0.19, hi * 0.19
            odraw.ellipse(
                (badge_x - badge_r, badge_y - badge_r, badge_x + badge_r, badge_y + badge_r),
                fill="#b33e43", outline="#3c1d22", width=max(2, round(hi * 0.012)),
            )
            text = "99+" if self._badge > 99 else str(self._badge)
            font_size = max(8, round(badge_r * 1.0))
            try:
                font = ImageFont.truetype(
                    r"C:\Windows\Fonts\msyhbd.ttc", font_size
                )
            except Exception:
                font = ImageFont.load_default()
            odraw.text(
                (badge_x, badge_y), text, font=font,
                fill="#fff7ea", anchor="mm",
            )

        overlay = overlay_hi.resize((px, px), Image.LANCZOS)
        image.paste(overlay, (0, 0), overlay)
        self._photo = ImageTk.PhotoImage(image)
        if self.canvas.find_withtag("bg"):
            self.canvas.itemconfigure("bg", image=self._photo)
        else:
            self.canvas.create_image(0, 0, anchor="nw", image=self._photo, tags=("bg",))

    def set_badge(self, badge: int) -> None:
        self._badge = max(0, int(badge))
        self._render(self._icon_path)

    # --------------------------------------------------------------- position
    def _screen_bounds(
        self, x: int | None = None, y: int | None = None
    ) -> tuple[int, int, int, int]:
        if x is not None and y is not None:
            area = monitor_work_area(int(x), int(y))
            if area is not None:
                return area
        try:
            sw = self.master.winfo_screenwidth()
            sh = self.master.winfo_screenheight()
        except tk.TclError:
            sw, sh = 1920, 1080
        return 0, 0, sw, sh

    def _normalize(self, pos) -> tuple[int, int]:
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            try:
                x, y = int(pos[0]), int(pos[1])
                return self._clamp(x, y, self._screen_bounds(x, y))
            except (TypeError, ValueError):
                pass
        left, top, right, bottom = self._screen_bounds()
        return self._clamp(right - self._px - 24, bottom - self._px - 84)

    def _clamp(
        self, x: int, y: int, bounds: tuple[int, int, int, int] | None = None
    ) -> tuple[int, int]:
        left, top, right, bottom = bounds or self._screen_bounds()
        return (
            max(left, min(x, right - self._px)),
            max(top, min(y, bottom - self._px)),
        )

    def _move(self, x: int, y: int) -> None:
        self._pos = self._clamp(x, y, self._screen_bounds(x, y))
        try:
            self.win.geometry(f"{self._px}x{self._px}+{self._pos[0]}+{self._pos[1]}")
        except tk.TclError:
            pass

    def position(self) -> tuple[int, int]:
        return self._pos

    # ------------------------------------------------------------------- show
    def show(self) -> None:
        self._move(*self._pos)
        try:
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.win.lift()
        except tk.TclError:
            pass

    def hide(self) -> None:
        self._hide_capsule()
        try:
            self.win.withdraw()
        except tk.TclError:
            pass

    def is_visible(self) -> bool:
        try:
            return bool(self.win.winfo_exists() and self.win.winfo_ismapped())
        except tk.TclError:
            return False

    def destroy(self) -> None:
        self._hide_capsule()
        try:
            if self._capsule is not None:
                self._capsule.destroy()
        except tk.TclError:
            pass
        self._capsule = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass

    # -------------------------------------------------------------- dragging
    def _on_press(self, event: tk.Event) -> None:
        self._hide_capsule()
        self._press = (event.x_root, event.y_root, self._pos[0], self._pos[1])
        self._dragged = False

    def _on_motion(self, event: tk.Event) -> None:
        if self._press is None:
            return
        dx = event.x_root - self._press[0]
        dy = event.y_root - self._press[1]
        if abs(dx) + abs(dy) > 4:
            self._dragged = True
        if self._dragged:
            self._move(self._press[2] + dx, self._press[3] + dy)

    def _on_release(self, _event: tk.Event) -> None:
        if self._press is not None and not self._dragged:
            self._on_restore()
        elif self._press is not None and self._dragged and self._on_move is not None:
            self._on_move(self._pos)
        self._press = None

    # ----------------------------------------------------------------- menu
    def _action(self, action: str) -> None:
        self._hide_capsule()
        self._on_action(action)

    def _on_menu(self, event: tk.Event) -> None:
        self._hide_capsule()
        menu = tk.Menu(
            self.win, tearoff=0,
            bg="#17121d", fg="#f2e6d8",
            activebackground="#3a2a1f", activeforeground="#e8c37c",
            bd=0,
        )
        menu.add_command(label="符卡 Codex 大厅", command=lambda: self._action("hall"))
        menu.add_command(label="符卡作业簿", command=lambda: self._action("homework"))
        menu.add_command(label="符卡单词簿", command=lambda: self._action("lexicon"))
        menu.add_separator()
        menu.add_command(label="设置", command=lambda: self._action("settings"))
        menu.add_command(label="关于符卡 Codex", command=lambda: self._action("about"))
        menu.add_separator()
        menu.add_command(label="退出当前书", command=lambda: self._action("exit_book"))
        menu.add_command(label="退出符卡 Codex", command=lambda: self._action("exit"))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # --------------------------------------------------------------- capsule
    def _schedule_capsule(self, show: bool) -> None:
        for attr in ("_capsule_show_job", "_capsule_hide_job"):
            job = getattr(self, attr)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        try:
            if show:
                self._capsule_show_job = self.win.after(220, self._show_capsule)
            else:
                self._capsule_hide_job = self.win.after(180, self._hide_if_outside)
        except tk.TclError:
            pass

    def _pointer_inside(self) -> bool:
        try:
            x, y = self.win.winfo_pointerx(), self.win.winfo_pointery()
            widget = self.win.winfo_containing(x, y)
            if widget is None:
                return False
            top = widget.winfo_toplevel()
            return top is self.win or (self._capsule is not None and top is self._capsule)
        except tk.TclError:
            return False

    def _hide_if_outside(self) -> None:
        self._capsule_hide_job = None
        if not self._pointer_inside():
            self._hide_capsule()

    def _build_capsule(self) -> None:
        if self._capsule is not None:
            return
        win = tk.Toplevel(self.win)
        win.withdraw()
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
            win.attributes("-alpha", 1.0)
        except tk.TclError:
            pass
        frame = tk.Frame(
            win, bg="#17121d", highlightbackground="#e8c37c", highlightthickness=1,
            padx=10, pady=8,
        )
        frame.pack(fill="both", expand=True)
        head = tk.Frame(frame, bg="#17121d")
        head.pack(fill="x")
        tk.Label(
            head, text="符卡 Codex", bg="#17121d", fg="#e8c37c",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).pack(side="left")
        tk.Label(
            head, text=(f"藏书阁 · {self._badge} 册" if self._badge else "藏书阁"),
            bg="#17121d", fg="#b7a9a5",
            font=("Microsoft YaHei UI", 9),
        ).pack(side="right")
        grid = tk.Frame(frame, bg="#17121d")
        grid.pack(fill="x", pady=(7, 0))
        specs = (
            ("hall", "符卡 Codex 大厅"),
            ("homework", "符卡作业簿"),
            ("lexicon", "符卡单词簿"),
            ("settings", "设置"),
            ("about", "关于符卡 Codex"),
            ("exit_book", "退出当前书"),
            ("exit", "退出符卡 Codex"),
        )
        for i, (action, label) in enumerate(specs):
            button = tk.Button(
                grid, text=label, command=lambda a=action: self._action(a),
                bg="#21182b", fg="#f2e6d8",
                activebackground="#3a2a1f", activeforeground="#e8c37c",
                relief="flat", bd=0, padx=6, pady=4, cursor="hand2",
                font=("Microsoft YaHei UI", 9),
            )
            button.grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
        for col in range(3):
            grid.columnconfigure(col, weight=1)
        win.bind("<Enter>", lambda _e: self._schedule_capsule(True))
        win.bind("<Leave>", lambda _e: self._schedule_capsule(False))
        self._capsule = win

    def _position_capsule(self) -> None:
        if self._capsule is None:
            return
        try:
            self._capsule.update_idletasks()
            w = self._capsule_w
            h = max(96, self._capsule.winfo_reqheight())
            left, top, right, bottom = self._screen_bounds()
            x = self._pos[0] - w - 10
            if x < left:
                x = self._pos[0] + self._px + 10
            x = max(left, min(x, right - w))
            y = max(top, min(self._pos[1] + (self._px - h) // 2, bottom - h))
            self._capsule.geometry(f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            pass

    def _show_capsule(self) -> None:
        self._capsule_show_job = None
        if not self.is_visible():
            return
        self._build_capsule()
        if self._capsule is None:
            return
        try:
            self._capsule.deiconify()
            self._position_capsule()
            self._capsule.attributes("-topmost", True)
            self._capsule.lift()
            self._capsule_visible = True
        except tk.TclError:
            self._capsule_visible = False

    def _hide_capsule(self) -> None:
        self._capsule_visible = False
        for attr in ("_capsule_show_job", "_capsule_hide_job"):
            job = getattr(self, attr)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attr, None)
        if self._capsule is not None:
            try:
                self._capsule.withdraw()
            except tk.TclError:
                pass
