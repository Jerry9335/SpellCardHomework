"""88×88 深色符卡悬浮窗 + 悬停实时胶囊。

- 状态环：待命/抽符/读符/译符/作答/退治/出错
- 悬停展开胶囊：实时数字、简洁答案、六项动作
- 拖动/恢复/退出沿用原有逻辑
"""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
from ctypes import wintypes

from PIL import Image, ImageColor, ImageDraw, ImageOps, ImageTk

SIZE = 88
CAPSULE_W = 348
_KEY = "#010203"

STAGE_COLORS = {
    "idle": (232, 196, 106),
    "capture": (110, 170, 255),
    "ocr": (110, 220, 230),
    "translate": (126, 214, 165),
    "answer": (255, 150, 110),
    "web": (180, 138, 214),
    "auto": (126, 214, 165),
    "error": (255, 107, 107),
}

STAGE_TEXT = {
    "idle": "待命",
    "capture": "抽符中…",
    "ocr": "读符中…",
    "translate": "译符中…",
    "answer": "作答中…",
    "web": "全自动退治中",
    "auto": "自动监视中",
    "error": "出错了",
}


class _RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", _RECT),
                ("rcWork", _RECT), ("dwFlags", wintypes.DWORD)]


def _primary_work_area() -> tuple[int, int, int, int]:
    try:
        rect = _RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
            return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    try:
        return 0, 0, ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
    except Exception:
        return 0, 0, 1920, 1080


def _monitor_work_area(x: int, y: int) -> tuple[int, int, int, int]:
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.MonitorFromPoint.argtypes = [_POINT, wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MONITORINFO)]
        hmon = user32.MonitorFromPoint(_POINT(int(x), int(y)), 2)
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcWork
                return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    return _primary_work_area()


def _clamp(x: int, y: int) -> tuple[int, int]:
    left, top, right, bottom = _monitor_work_area(x, y)
    x = max(left, min(int(x), right - SIZE))
    y = max(top, min(int(y), bottom - SIZE))
    return x, y


class FloatWindow:
    def __init__(self, master, *, icon_path: str, colors: dict,
                 font_ui: str, on_restore, on_exit,
                 on_dashboard=None, on_move=None, pos=None,
                 on_action=None) -> None:
        self.master = master
        self.colors = colors
        self._font_ui = font_ui
        self._icon_path = icon_path
        self._on_restore = on_restore
        self._on_exit = on_exit
        self._on_dashboard = on_dashboard
        self._on_move = on_move
        self._on_action = on_action
        self._dragged = False
        self._press = None
        self._pos = self._normalize(pos)
        self._menu = None
        self._live: dict = {"stage": "idle", "pending": 0}
        self._spin = 0
        self._anim_job = None
        self._capsule = None
        self._capsule_visible = False
        self._capsule_show_job = None
        self._capsule_hide_job = None
        self._cap_vars: dict[str, tk.StringVar] = {}
        self._cap_buttons: dict[str, tk.Button] = {}

        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-alpha", 0.98)
        except Exception:
            pass
        try:
            self.win.wm_attributes("-transparentcolor", _KEY)
        except Exception:
            pass
        self.canvas = tk.Canvas(self.win, width=SIZE, height=SIZE, bd=0,
                                highlightthickness=0, bg=_KEY)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", lambda _ev: self._action("restore"))
        self.canvas.bind("<Button-3>", self._on_menu)
        self.canvas.bind("<Enter>", lambda _ev: self._schedule_capsule(True))
        self.canvas.bind("<Leave>", lambda _ev: self._schedule_capsule(False))
        self._photo = None
        self._render()

    # ------------------------------------------------------------------ 位置
    def _normalize(self, pos):
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            try:
                return _clamp(int(pos[0]), int(pos[1]))
            except Exception:
                pass
        left, top, right, bottom = _primary_work_area()
        return _clamp(right - SIZE - 18, bottom - SIZE - 18)

    def position(self) -> tuple[int, int]:
        return self._pos

    # ------------------------------------------------------------------ 实时状态
    def apply_state(self, state: dict) -> None:
        self._live = dict(state or {})
        if self.is_visible():
            self._render()
            self._start_anim()
        if self._capsule_visible:
            self._update_capsule()

    def _stage(self) -> str:
        s = str(self._live.get("stage") or "idle")
        return s if s in STAGE_COLORS else "idle"

    def _color(self):
        return STAGE_COLORS[self._stage()]

    # ------------------------------------------------------------------ 绘制
    def _render(self) -> None:
        try:
            panel = ImageColor.getrgb(self.colors.get("panel", "#1c1830"))
            gold = ImageColor.getrgb(self.colors.get("gold", "#e8c46a"))
            img = Image.new("RGB", (SIZE, SIZE), _KEY)
            d = ImageDraw.Draw(img)
            d.rounded_rectangle((1, 1, SIZE - 2, SIZE - 2), radius=18,
                                fill=panel, outline=gold, width=2)

            # 状态环
            stage = self._stage()
            color = STAGE_COLORS[stage]
            bbox = (10, 10, SIZE - 11, SIZE - 11)
            d.ellipse(bbox, outline=(255, 255, 255, 22), width=3)
            progress = self._live.get("progress")
            if stage == "idle":
                d.ellipse(bbox, outline=color, width=3)
            elif progress is not None:
                try:
                    p = max(0.0, min(1.0, float(progress)))
                except Exception:
                    p = 0.0
                d.arc(bbox, -90, -90 + int(360 * p), fill=color, width=3)
            else:
                start = (self._spin * 30) % 360
                d.arc(bbox, start, start + 100, fill=color, width=3)

            icon = self._icon()
            if icon is not None:
                side = 58
                icon = ImageOps.contain(icon, (side, side), Image.LANCZOS)
                img.paste(icon, ((SIZE - icon.width) // 2,
                                 (SIZE - icon.height) // 2), icon)

            # 右下角状态点
            d.ellipse((SIZE - 22, SIZE - 22, SIZE - 8, SIZE - 8),
                      fill=color, outline=(20, 18, 33), width=2)

            # 左上角残党数
            try:
                pending = int(self._live.get("pending") or 0)
            except Exception:
                pending = 0
            if pending > 0:
                d.ellipse((6, 6, 30, 30), fill=(190, 45, 55), outline=gold, width=1)
                f = self._badge_font()
                d.text((18, 18), "99+" if pending > 99 else str(pending),
                       font=f, fill=(255, 245, 235), anchor="mm")

            self._photo = ImageTk.PhotoImage(img)
            if self.canvas.find_withtag("bg"):
                self.canvas.itemconfigure("bg", image=self._photo)
            else:
                self.canvas.create_image(0, 0, anchor="nw", image=self._photo, tags=("bg",))
        except Exception:
            pass

    def _badge_font(self):
        try:
            from PIL import ImageFont
            path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"),
                                "Fonts", "msyhbd.ttc")
            return ImageFont.truetype(path, 11)
        except Exception:
            return None

    def _icon(self):
        path = self._icon_path
        if not path or not os.path.exists(path):
            alt = os.path.join(os.path.dirname(path or ""), "icon.png")
            path = alt if os.path.exists(alt) else ""
        if not path:
            return None
        try:
            return Image.open(path).convert("RGBA")
        except Exception:
            return None

    def _start_anim(self) -> None:
        if not self.is_visible():
            return
        if self._stage() not in ("capture", "ocr", "translate", "answer", "web"):
            return
        if self._live.get("progress") is not None:
            return
        if self._anim_job is not None:
            return
        try:
            self._anim_job = self.win.after(130, self._tick)
        except Exception:
            self._anim_job = None

    def _tick(self) -> None:
        self._anim_job = None
        if not self.is_visible():
            return
        if self._stage() not in ("capture", "ocr", "translate", "answer", "web"):
            return
        self._spin = (self._spin + 1) % 12
        self._render()
        self._start_anim()

    def _stop_anim(self) -> None:
        if self._anim_job is not None:
            try:
                self.win.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

    # ------------------------------------------------------------------ 显示
    def show(self, pos=None) -> None:
        if pos is not None:
            self._pos = self._normalize(pos)
        x, y = self._pos
        try:
            self.win.geometry(f"{SIZE}x{SIZE}+{x}+{y}")
            self.win.deiconify()
            self.win.attributes("-topmost", True)
            self.win.lift()
        except Exception:
            pass
        self._render()
        self._start_anim()

    def hide(self) -> None:
        self._hide_capsule()
        self._stop_anim()
        try:
            self.win.withdraw()
        except Exception:
            pass

    def is_visible(self) -> bool:
        try:
            return bool(self.win.winfo_exists() and self.win.winfo_ismapped())
        except Exception:
            return False

    def destroy(self) -> None:
        self._hide_capsule()
        self._stop_anim()
        try:
            if self._capsule is not None:
                self._capsule.destroy()
        except Exception:
            pass
        self._capsule = None
        try:
            self.win.destroy()
        except Exception:
            pass

    # ------------------------------------------------------------------ 动作
    def _action(self, action: str) -> None:
        self._hide_capsule()
        if self._on_action is not None:
            try:
                self._on_action(action)
                return
            except Exception:
                pass
        if action == "restore" and self._on_restore is not None:
            try:
                self._on_restore()
            except Exception:
                pass
        elif action == "dashboard" and self._on_dashboard is not None:
            try:
                self._on_dashboard()
            except Exception:
                pass
        elif action == "exit" and self._on_exit is not None:
            try:
                self._on_exit()
            except Exception:
                pass

    # ------------------------------------------------------------------ 悬停胶囊
    def _schedule_capsule(self, show: bool) -> None:
        try:
            if show:
                if self._capsule_hide_job is not None:
                    self.win.after_cancel(self._capsule_hide_job)
                    self._capsule_hide_job = None
                if self._capsule_visible or self._capsule_show_job is not None:
                    return
                self._capsule_show_job = self.win.after(220, self._show_capsule)
            else:
                if self._capsule_show_job is not None:
                    self.win.after_cancel(self._capsule_show_job)
                    self._capsule_show_job = None
                if self._capsule_hide_job is not None:
                    return
                self._capsule_hide_job = self.win.after(220, self._hide_if_outside)
        except Exception:
            pass

    def _pointer_inside(self) -> bool:
        try:
            x = self.win.winfo_pointerx()
            y = self.win.winfo_pointery()
            w = self.win.winfo_containing(x, y)
            if w is None:
                return False
            top = w.winfo_toplevel()
            return top is self.win or (self._capsule is not None and top is self._capsule)
        except Exception:
            return False

    def _hide_if_outside(self) -> None:
        self._capsule_hide_job = None
        if not self._pointer_inside():
            self._hide_capsule()

    def _build_capsule(self) -> None:
        if self._capsule is not None:
            return
        colors = self.colors
        panel = colors.get("panel", "#1c1830")
        win = tk.Toplevel(self.win)
        win.withdraw()
        win.overrideredirect(True)
        try:
            win.attributes("-topmost", True)
            win.attributes("-alpha", 0.98)
        except Exception:
            pass
        frame = tk.Frame(win, bg=panel, highlightbackground=colors.get("gold", "#e8c46a"),
                         highlightthickness=1, padx=10, pady=8)
        frame.pack(fill="both", expand=True)
        head = tk.Frame(frame, bg=panel)
        head.pack(fill="x")
        self._cap_vars["stage"] = tk.StringVar(value="待命")
        self._cap_vars["hint"] = tk.StringVar(value="")
        tk.Label(head, textvariable=self._cap_vars["stage"], bg=panel,
                 fg=colors.get("gold", "#e8c46a"),
                 font=(self._font_ui, 12, "bold")).pack(side="left")
        tk.Label(head, textvariable=self._cap_vars["hint"], bg=panel,
                 fg=colors.get("muted", "#a89fc7"),
                 font=(self._font_ui, 9)).pack(side="right")
        self._cap_vars["metrics"] = tk.StringVar(value="")
        tk.Label(frame, textvariable=self._cap_vars["metrics"], bg=panel,
                 fg=colors.get("muted", "#a89fc7"),
                 font=(self._font_ui, 9), anchor="w").pack(fill="x", pady=(3, 2))
        self._cap_vars["answer"] = tk.StringVar(value="")
        tk.Label(frame, textvariable=self._cap_vars["answer"], bg=panel,
                 fg=colors.get("text", "#f2eef8"), font=(self._font_ui, 10),
                 anchor="w", justify="left", wraplength=CAPSULE_W - 28,
                 height=2).pack(fill="x", pady=(0, 6))

        row = tk.Frame(frame, bg=panel)
        row.pack(fill="x")
        specs = [
            ("barrier", "☂ 张开结界"), ("web", "⛩ 开始退治"), ("stop", "■ 收工"),
            ("settings", "⚙ 设置"), ("dashboard", "▦ 看板"), ("restore", "↩ 主界面"),
        ]
        for i, (action, label) in enumerate(specs):
            btn = tk.Button(row, text=label, command=lambda a=action: self._action(a),
                            bg=colors.get("panel2", "#231d3a"),
                            fg=colors.get("text", "#f2eef8"),
                            activebackground=colors.get("accent_dark", "#a8303a"),
                            activeforeground="#ffffff", relief="flat", bd=0,
                            padx=6, pady=3, cursor="hand2",
                            font=(self._font_ui, 9))
            btn.grid(row=i // 3, column=i % 3, sticky="ew", padx=2, pady=2)
            self._cap_buttons[action] = btn
        for c in range(3):
            row.columnconfigure(c, weight=1)
        win.bind("<Enter>", lambda _e: self._schedule_capsule(True))
        win.bind("<Leave>", lambda _e: self._schedule_capsule(False))
        self._capsule = win

    def _update_capsule(self) -> None:
        if self._capsule is None:
            return
        try:
            self._cap_vars["stage"].set(self._live.get("stage_text")
                                        or STAGE_TEXT.get(self._stage(), "待命"))
            self._cap_vars["hint"].set(str(self._live.get("hint") or ""))
            self._cap_vars["metrics"].set(str(self._live.get("metrics") or ""))
            self._cap_vars["answer"].set(str(self._live.get("answer") or "（暂无答案）"))
            barrier = bool(self._live.get("barrier"))
            web = bool(self._live.get("web"))
            self._cap_buttons["barrier"].configure(
                text="☂ 关闭结界" if barrier else "☂ 张开结界")
            self._cap_buttons["web"].configure(
                text="■ 停止退治" if web else "⛩ 开始退治")
        except Exception:
            pass

    def _position_capsule(self) -> None:
        if self._capsule is None:
            return
        try:
            self._capsule.update_idletasks()
            w = max(300, self._capsule.winfo_reqwidth())
            h = max(120, self._capsule.winfo_reqheight())
            left, top, right, bottom = _monitor_work_area(self._pos[0], self._pos[1])
            x = self._pos[0] - w - 10
            if x < left:
                x = self._pos[0] + SIZE + 10
            if x + w > right:
                x = max(left, right - w)
            y = self._pos[1] + (SIZE - h) // 2
            y = max(top, min(y, bottom - h))
            self._capsule.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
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
            self._update_capsule()
            self._position_capsule()
            self._capsule.attributes("-topmost", True)
            self._capsule.lift()
            self._capsule_visible = True
        except Exception:
            self._capsule_visible = False

    def _hide_capsule(self) -> None:
        self._capsule_visible = False
        for attr in ("_capsule_show_job", "_capsule_hide_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        if self._capsule is not None:
            try:
                self._capsule.withdraw()
            except Exception:
                pass

    # ------------------------------------------------------------------ 交互
    def _on_press(self, ev) -> None:
        self._hide_capsule()
        self._dragged = False
        self._press = {"sx": ev.x_root, "sy": ev.y_root,
                       "wx": self._pos[0], "wy": self._pos[1]}

    def _on_motion(self, ev) -> None:
        p = self._press
        if p is None:
            return
        dx = ev.x_root - p["sx"]
        dy = ev.y_root - p["sy"]
        if not self._dragged and abs(dx) + abs(dy) < 4:
            return
        self._dragged = True
        self._hide_capsule()
        x, y = _clamp(p["wx"] + dx, p["wy"] + dy)
        self._pos = (x, y)
        try:
            self.win.geometry(f"{SIZE}x{SIZE}+{x}+{y}")
        except Exception:
            pass

    def _on_release(self, _ev) -> None:
        self._press = None
        if self._dragged:
            self._dragged = False
            if self._on_move is not None:
                try:
                    self._on_move(*self._pos)
                except Exception:
                    pass
            return
        self._action("restore")

    def _on_menu(self, ev) -> None:
        colors = self.colors
        menu = tk.Menu(self.win, tearoff=0,
                       bg=colors.get("panel2", "#231d3a"),
                       fg=colors.get("text", "#f2eef8"),
                       activebackground=colors.get("accent_dark", "#a8303a"),
                       activeforeground="#ffffff", font=(self._font_ui, 10))
        menu.add_command(label="恢复主界面", command=lambda: self._action("restore"))
        if self._on_dashboard is not None:
            menu.add_command(label="境界看板", command=lambda: self._action("dashboard"))
        menu.add_separator()
        menu.add_command(label="退出程序", command=lambda: self._action("exit"))
        self._menu = menu
        try:
            menu.tk_popup(ev.x_root, ev.y_root)
        finally:
            try:
                menu.grab_release()
            except Exception:
                pass
