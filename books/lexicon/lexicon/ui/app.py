# -*- coding: utf-8 -*-
"""符卡单词簿 Tkinter 界面。

设计约束：没有启动画面、没有动画；背景按晨/午/宵自动切换，切换为即时替换。
"""
from __future__ import annotations

import ctypes
import datetime as dt
import os
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from .. import bookshelf, greetings, notifications, sound
from ..backgrounds import (
    PHASE_FILES, PHASE_LABELS, background_dir, phase_for_now,
)
from ..catalog import EXAMS, EXAM_BY_CODE, display_book_label
from ..codex_bridge import CodexBridge, parse_codex_bridge_argv
from ..config import (
    APP_SUBTITLE, APP_TITLE, APP_VERSION, PROJECT_ROOT, LEXICON_DB,
    load_config, progress_path, save_config,
)
from ..database import Repository
from ..game import CARD_FRAMES, CARD_FRAME_BY_ID, CARD_FRAME_COLORS
from ..instance import (
    SingleInstance, take_pending_action, write_pending_action,
)
from ..scheduler import TIER_LABELS
from ..study import LearnSession, SpellingSession
from .arena import BattleArena
from .scaled_canvas import ScaledCanvas, ScaledImage
from .settings_panel import LexiconSettingsPanel


APP_USER_MODEL_ID = "Shinichi.SpellCardLexicon"


def _set_windows_app_user_model_id():
    """让任务栏把本程序当成独立应用，而不是 pythonw.exe。"""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p(APP_USER_MODEL_ID)
        )
    except Exception:
        pass


THEME = {
    "navy": "#080F1E",
    "topbar": "#090F1C",
    "topbar_active": "#17243A",
    "panel": "#0F1A2B",
    "panel2": "#15243A",
    "panel3": "#1B2D45",
    "border": "#31415A",
    "ink": "#F1E9D6",
    "muted": "#A9B7C9",
    "gold": "#D6B46A",
    "gold_bright": "#FFE39A",
    "gold_dim": "#9F824B",
    "teal": "#5FB7AE",
    "green": "#62B990",
    "red": "#C96060",
    "white": "#FFFFFF",
    "button": "#21364F",
    "button_active": "#2C4867",
}


class LexiconApp(tk.Tk):
    def __init__(self):
        _set_windows_app_user_model_id()
        super().__init__()
        self.title(f"{APP_TITLE} · {APP_SUBTITLE}")
        self._center_window(1280, 720)
        self.resizable(True, True)
        try:
            screen_w = self.winfo_screenwidth()
            screen_h = self.winfo_screenheight()
            self.minsize(
                min(1280, max(960, screen_w - 40)),
                min(720, max(600, screen_h - 80)),
            )
        except tk.TclError:
            self.minsize(1280, 720)
        self.configure(bg=THEME["navy"])
        self.protocol("WM_DELETE_WINDOW", self._on_close_request)

        self.cfg = load_config()
        self.repo = Repository(LEXICON_DB, progress_path())
        self.books = self.repo.books()
        self.books_by_id = {int(b["id"]): b for b in self.books}
        self.current_book_id = int(self.cfg.get("selected_book_id") or 0)
        if self.current_book_id not in self.books_by_id:
            self.current_book_id = 0
            self.cfg["selected_book_id"] = 0

        self._resolve_fonts()
        self._load_images()
        self.learn_session: LearnSession | None = None
        self.learn_book_id = 0
        self.review_cards: list = []
        self.review_index = 0
        self.review_revealed = False
        self.review_book_id = 0
        self.review_done_cards: list = []
        self.spell_session: SpellingSession | None = None
        self.spell_book_id = 0
        self.spell_context = ""
        self.spell_submitted = False
        self.battle_arena = None
        self._battle_active = False
        self._is_fullscreen = False
        self._pre_fullscreen_geometry = ""
        self._pre_fullscreen_state = ""
        self._layout_job = None
        self._card_geometry = (200, 84, 880, 600)
        self._phase = phase_for_now()
        self._active_nav = "home"
        self._greet_slot: str | None = None
        self._greet_recent: list[int] = []
        self._greet_last_avatar = ""
        self._greet_entry: dict | None = None
        self._cover_cache: dict[tuple[str, int], ImageTk.PhotoImage] = {}
        self._home_greet_avatar: tk.Label | None = None
        self._home_greet_label: tk.Label | None = None
        self._codex_bridge_enabled, self._codex_runtime_dir = (
            parse_codex_bridge_argv(sys.argv[1:])
        )
        self.codex_bridge: CodexBridge | None = None
        self._codex_lost = False
        self._build_shell()
        if self._codex_bridge_enabled:
            self.codex_bridge = CodexBridge(
                self,
                on_show=self._on_codex_show,
                on_quit=self._on_close,
                on_codex_lost=self._on_codex_lost,
                argv=sys.argv[1:],
            )
        self.bind("<Configure>", self._on_root_configure, add="+")
        self.bind("<Unmap>", self._on_main_unmap, add="+")
        self.bind_all("<F11>", self._toggle_fullscreen)
        self._update_phase_label()
        self._refresh_greeting()
        self._apply_background()
        self.update_idletasks()
        self._update_shell_layout()
        self.show_home()
        self.after(100, self._apply_window_icon)
        self.after(30000, self._phase_tick)
        self.after(int(greetings.ROTATE_SECONDS * 1000), self._greet_tick)
        self.after(8000, self._reminder_tick)

    # ------------------------------------------------------------------ basics
    def _center_window(self, width: int, height: int):
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _on_root_configure(self, event):
        if event.widget is not self:
            return
        self._schedule_shell_layout()

    def _schedule_shell_layout(self):
        if self._layout_job is not None:
            try:
                self.after_cancel(self._layout_job)
            except Exception:
                pass
        self._layout_job = self.after(60, self._update_shell_layout)

    def _update_shell_layout(self):
        self._layout_job = None
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        width, height = self.winfo_width(), self.winfo_height()
        if width < 100 or height < 100:
            return
        scale = max(1.0, min(1.6, min(width / 1280.0, height / 720.0)))
        card_width = min(1280, int(round(880 * scale)))
        card_height = min(680, int(round(600 * scale)))
        x = max(0, (width - card_width) // 2)
        y = 64 + max(20, (height - 64 - card_height) // 2)
        self._card_geometry = (x, y, card_width, card_height)
        try:
            if self.card.winfo_ismapped():
                self.card.place(x=x, y=y, width=card_width, height=card_height)
        except tk.TclError:
            pass
        self._apply_background()

    def _toggle_fullscreen(self, event=None):
        want_fullscreen = not self._is_fullscreen
        try:
            if want_fullscreen:
                self._pre_fullscreen_state = self.state()
                self._pre_fullscreen_geometry = self.geometry()
                self.attributes("-fullscreen", True)
            else:
                self.attributes("-fullscreen", False)
                if self._pre_fullscreen_state == "zoomed":
                    try:
                        self.state("zoomed")
                    except tk.TclError:
                        pass
                elif self._pre_fullscreen_geometry:
                    try:
                        self.geometry(self._pre_fullscreen_geometry)
                    except tk.TclError:
                        pass
        except tk.TclError:
            pass
        self._is_fullscreen = want_fullscreen
        if hasattr(self, "fullscreen_button"):
            self.fullscreen_button.configure(
                text="退出全屏" if want_fullscreen else "全屏")
        self._schedule_shell_layout()
        return "break"

    def _pick_font(self, candidates, fallback):
        families = set(tkfont.families(self))
        for c in candidates:
            if c in families:
                return c
        return fallback

    def _resolve_fonts(self):
        body = self._pick_font(
            ["Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "Arial"],
            "Arial",
        )
        title = self._pick_font(
            ["KaiTi", "STKaiti", "FangSong", "Microsoft YaHei UI"],
            body,
        )
        self.fonts = {
            "huge": (title, 28, "bold"),
            "title": (title, 22, "bold"),
            "h1": (title, 19, "bold"),
            "h2": (body, 15, "bold"),
            "body": (body, 11),
            "body_bold": (body, 11, "bold"),
            "small": (body, 9),
            "small_bold": (body, 9, "bold"),
            "shelf_label": (body, 10, "bold"),
        }

    def _load_images(self):
        self.bg_photos = {}
        self.bg_pil = {}
        for phase, filename in PHASE_FILES.items():
            path = background_dir() / filename
            try:
                with Image.open(path) as im:
                    im = im.convert("RGB").resize((1280, 720), Image.LANCZOS)
                    self.bg_pil[phase] = im
                    self.bg_photos[phase] = ImageTk.PhotoImage(im)
            except Exception:
                pass

        self.top_logo = None
        self.avatar_images = {}
        self.avatar_pil = {}
        try:
            with Image.open(PROJECT_ROOT / "assets" / "icon.png") as im:
                self.top_logo = ImageTk.PhotoImage(
                    im.convert("RGBA").resize((38, 38), Image.LANCZOS))
        except Exception:
            pass
        for name in sorted(greetings.all_avatars()):
            try:
                with Image.open(PROJECT_ROOT / "assets" / "avatars" / f"avatar_{name}.png") as im:
                    avatar = im.convert("RGBA").resize((74, 74), Image.LANCZOS)
                    self.avatar_pil[name] = avatar
                    self.avatar_images[name] = ImageTk.PhotoImage(avatar)
            except Exception:
                pass

        self._window_icon_photo = None
        try:
            with Image.open(PROJECT_ROOT / "assets" / "icon.png") as im:
                self._window_icon_photo = ImageTk.PhotoImage(
                    im.convert("RGBA").resize((64, 64), Image.LANCZOS))
        except Exception:
            pass

        ico = PROJECT_ROOT / "assets" / "icon.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception:
                pass
        if self._window_icon_photo is not None:
            try:
                self.iconphoto(True, self._window_icon_photo)
            except Exception:
                pass

    def _apply_window_icon(self):
        """显式给标题栏和任务栏大/小图标，避免 Tk 默认图标或 pythonw 图标。"""
        if os.name != "nt":
            return
        ico = PROJECT_ROOT / "assets" / "icon.ico"
        if not ico.exists():
            return
        try:
            hwnd = int(self.wm_frame(), 16)
            user32 = ctypes.windll.user32
            user32.LoadImageW.argtypes = [
                ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint,
                ctypes.c_int, ctypes.c_int, ctypes.c_uint,
            ]
            user32.LoadImageW.restype = ctypes.c_void_p
            user32.SendMessageW.argtypes = [
                ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p,
            ]
            user32.SendMessageW.restype = ctypes.c_void_p
            image_icon = 1
            lr_loadfromfile = 0x10
            wm_seticon = 0x0080
            # 高 DPI 下 Windows 会缩放小图标；给小图标也提供更清晰的 32px 版本。
            for (width, height), which in (((48, 48), 1), ((32, 32), 0)):
                hicon = user32.LoadImageW(
                    None, str(ico), image_icon, width, height, lr_loadfromfile
                )
                if hicon:
                    user32.SendMessageW(hwnd, wm_seticon, which, hicon)
        except Exception:
            pass

    def _build_shell(self):
        self.bg_canvas = tk.Canvas(
            self, width=1280, height=720, highlightthickness=0, bd=0,
            bg=THEME["navy"],
        )
        self.bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self._bg_item = None

        self.shelf_canvas = ScaledCanvas(
            self, base_size=(1280, 720), width=1280, height=720,
            highlightthickness=0, bd=0, bg=THEME["navy"])
        self.shelf_canvas.bind("<Motion>", self._on_shelf_motion)
        self.shelf_canvas.bind("<Button-1>", self._on_shelf_click)
        self.shelf_canvas.bind("<Leave>", self._on_shelf_leave)
        self._shelf_bg_photo = None
        self._shelf_art_cache: dict[str, dict] = {}
        self._shelf_books: list[dict] = []
        self._shelf_hover_code: str | None = None
        self._shelf_current_code: str | None = None
        self.shelf_info_var = tk.StringVar(value="")

        self.topbar = tk.Frame(self, bg=THEME["topbar"], height=64)
        self.topbar.place(x=0, y=0, relwidth=1, height=64)
        tk.Frame(self, bg=THEME["gold_dim"], height=1).place(x=0, y=63, relwidth=1, height=1)

        brand = tk.Frame(self.topbar, bg=THEME["topbar"])
        brand.pack(side="left", padx=(22, 18))
        if self.top_logo is not None:
            tk.Label(brand, image=self.top_logo, bg=THEME["topbar"]).pack(side="left", padx=(0, 10))
        tk.Label(
            brand, text=APP_TITLE, bg=THEME["topbar"], fg=THEME["gold"],
            font=self.fonts["h1"],
        ).pack(side="left")
        tk.Label(
            brand, text=f"  {APP_SUBTITLE}", bg=THEME["topbar"], fg=THEME["muted"],
            font=self.fonts["small"],
        ).pack(side="left", padx=(2, 0))

        self.nav_buttons = {}
        nav = tk.Frame(self.topbar, bg=THEME["topbar"])
        nav.pack(side="left", padx=(10, 0))
        for key, label in (
            ("home", "今日"), ("library", "词书馆"), ("favorites", "生词本"),
            ("shop", "香霖堂"), ("stats", "统计"), ("settings", "设置"),
        ):
            b = tk.Button(
                nav, text=label, command=getattr(self, f"show_{key}"),
                bg=THEME["topbar"], fg=THEME["muted"],
                activebackground=THEME["topbar_active"], activeforeground=THEME["gold"],
                relief="flat", bd=0, highlightthickness=0, padx=13, pady=7,
                font=self.fonts["body_bold"], cursor="hand2",
            )
            b.pack(side="left", padx=2)
            self.nav_buttons[key] = b

        self.phase_label = tk.Label(
            self.topbar, text="", bg=THEME["topbar"], fg=THEME["teal"],
            font=self.fonts["small_bold"], anchor="e",
        )
        self.phase_label.pack(side="right", padx=(0, 18))
        self.fullscreen_button = tk.Button(
            self.topbar, text="全屏", command=self._toggle_fullscreen,
            bg=THEME["topbar"], fg=THEME["muted"],
            activebackground=THEME["topbar_active"], activeforeground=THEME["gold"],
            relief="flat", bd=0, highlightthickness=0, padx=10, pady=6,
            font=self.fonts["small_bold"], cursor="hand2",
        )
        self.fullscreen_button.pack(side="right", padx=(0, 10))

        self.codex_return_button = None
        if self._codex_bridge_enabled:
            self.codex_return_button = tk.Button(
                self.topbar, text="返回符卡 Codex", command=self._return_to_codex,
                bg=THEME["panel3"], fg=THEME["gold"],
                activebackground=THEME["button_active"],
                activeforeground=THEME["gold_bright"],
                relief="flat", bd=0, highlightthickness=1,
                highlightbackground=THEME["gold_dim"], padx=12, pady=6,
                font=self.fonts["small_bold"], cursor="hand2",
            )
            self.codex_return_button.pack(side="right", padx=(0, 8))

        self.card = tk.Frame(
            self, bg=THEME["panel"],
            highlightbackground=THEME["gold_dim"], highlightthickness=1,
        )
        self.card.place(x=200, y=84, width=880, height=600)
        self.page = tk.Frame(self.card, bg=THEME["panel"])
        self.page.pack(fill="both", expand=True, padx=24, pady=18)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Lex.Treeview", background=THEME["panel2"], fieldbackground=THEME["panel2"],
            foreground=THEME["ink"], rowheight=29, borderwidth=0,
            font=self.fonts["body"],
        )
        style.configure(
            "Lex.Treeview.Heading", background=THEME["panel3"], foreground=THEME["gold"],
            relief="flat", font=self.fonts["small_bold"],
        )
        style.map(
            "Lex.Treeview", background=[("selected", "#28505C")],
            foreground=[("selected", THEME["white"])],
        )
        style.configure(
            "Lex.TCombobox", fieldbackground=THEME["panel2"], background=THEME["panel2"],
            foreground=THEME["ink"], arrowcolor=THEME["gold"], borderwidth=0,
            font=self.fonts["body"],
        )
        style.map("Lex.TCombobox", fieldbackground=[("readonly", THEME["panel2"])],
                  foreground=[("readonly", THEME["ink"])])

        self.shelf_info_label = tk.Label(
            self, textvariable=self.shelf_info_var, bg=THEME["topbar"],
            fg=THEME["muted"], font=self.fonts["small"], padx=12, pady=5,
            anchor="w", justify="left",
        )
        self.shelf_catalog_button = tk.Button(
            self, text="分册目录", command=self.show_library_list,
            bg=THEME["topbar"], fg=THEME["gold"],
            activebackground=THEME["button_active"], activeforeground=THEME["gold"],
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=THEME["gold_dim"], font=self.fonts["small_bold"],
            padx=14, pady=5, cursor="hand2",
        )

    def _set_active_nav(self, key: str | None):
        self._active_nav = key
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(bg=THEME["topbar_active"], fg=THEME["gold"])
            else:
                btn.configure(bg=THEME["topbar"], fg=THEME["muted"])

    def _apply_background(self):
        base = self.bg_pil.get(self._phase)
        photo = None
        width, height = self.winfo_width(), self.winfo_height()
        if width < 100 or height < 100:
            width, height = 1280, 720
        if base is not None:
            if (width, height) == (1280, 720) and self._phase in self.bg_photos:
                photo = self.bg_photos.get(self._phase)
            else:
                try:
                    fitted = ImageOps.fit(
                        base, (width, height), method=Image.LANCZOS)
                    self._bg_widget_photo = ImageTk.PhotoImage(fitted)
                    photo = self._bg_widget_photo
                except Exception:
                    photo = self.bg_photos.get(self._phase)
        if photo is None:
            if self._bg_item is None:
                self.bg_canvas.create_rectangle(
                    0, 0, 1280, 720, fill=THEME["navy"], outline="")
            return
        if self._bg_item is None:
            self._bg_item = self.bg_canvas.create_image(0, 0, anchor="nw", image=photo)
        else:
            self.bg_canvas.itemconfig(self._bg_item, image=photo)

    def _update_phase_label(self):
        now = dt.datetime.now()
        self.phase_label.configure(
            text=f"{PHASE_LABELS[self._phase]} · {now:%H:%M}")

    def _phase_tick(self):
        try:
            phase = phase_for_now()
            if phase != self._phase:
                self._phase = phase
                self._apply_background()
            self._update_phase_label()
            self.after(30000, self._phase_tick)
        except tk.TclError:
            pass

    def _refresh_greeting(self, slot: str | None = None):
        slot = slot or greetings.slot_for_now()
        entry = greetings.pick_entry(slot, self._greet_recent, self._greet_last_avatar)
        self._greet_slot = slot
        self._greet_entry = entry
        self._greet_last_avatar = entry["avatar"]
        self._greet_recent = (self._greet_recent + [entry["id"]])[-10:]
        self._apply_greeting_widgets()

    def _apply_greeting_widgets(self):
        entry = self._greet_entry
        if not entry:
            return
        if self._home_greet_label is not None:
            try:
                self._home_greet_label.configure(
                    text=f"{entry['speaker']}：{entry['text']}")
            except tk.TclError:
                self._home_greet_label = None
        if self._home_greet_avatar is not None:
            photo = self.avatar_images.get(entry["avatar"])
            try:
                if photo is not None:
                    self._home_greet_avatar.configure(image=photo)
                    self._home_greet_avatar.image = photo
                else:
                    self._home_greet_avatar.configure(image="")
            except tk.TclError:
                self._home_greet_avatar = None

    def _greet_tick(self):
        try:
            self._refresh_greeting()
            self.after(int(greetings.ROTATE_SECONDS * 1000), self._greet_tick)
        except tk.TclError:
            pass

    def _reminder_tick(self):
        try:
            self._check_reminder()
            self.after(60000, self._reminder_tick)
        except tk.TclError:
            pass

    def _check_reminder(self):
        if not self.current_book_id:
            return
        if (getattr(self, "_battle_active", False)
                or self.learn_session is not None
                or bool(self.review_cards)
                or self.spell_session is not None):
            return
        book = self.books_by_id.get(self.current_book_id)
        if not book:
            return
        now = dt.datetime.now()
        summary = self.repo.book_summary(book["id"])
        status = notifications.reminder_status(now, summary["due"], self.cfg)
        if not status.allowed:
            return
        plan = self.repo.book_plan(
            book["id"],
            group_size=int(self.cfg.get("group_size", 15)),
            daily_new=int(self.cfg.get("daily_new", self.cfg.get("group_size", 15))),
        )
        title, message = notifications.toast_message(book, plan, summary["due"])
        cue = sound.pick_cue(self.cfg)
        if notifications.show_toast(
                title, message, launch="spellcard-lexicon:review", sound=cue):
            sound.advance_cue(self.cfg)
            notifications.mark_reminder_sent(self.cfg, now)
            save_config(self.cfg)

    def _on_close(self):
        try:
            self._close_battle()
        except Exception:
            pass
        try:
            self.cfg["selected_book_id"] = int(self.current_book_id)
            save_config(self.cfg)
        except Exception:
            pass
        try:
            self.repo.close()
        finally:
            bridge = getattr(self, "codex_bridge", None)
            if bridge is not None:
                try:
                    bridge.shutdown()
                except Exception:
                    pass
            self.destroy()

    def _codex_managed(self) -> bool:
        bridge = getattr(self, "codex_bridge", None)
        return bool(
            getattr(self, "_codex_bridge_enabled", False)
            and bridge is not None
            and getattr(bridge, "enabled", False)
            and not getattr(self, "_codex_lost", False)
        )

    def _hide_to_codex_background(self) -> bool:
        """Codex 托管模式下隐藏窗口；仓库、学习会话和提醒都保持不动。"""
        if not self._codex_managed():
            return False
        try:
            self.withdraw()
        except tk.TclError:
            return False
        bridge = getattr(self, "codex_bridge", None)
        if bridge is not None:
            try:
                bridge.refresh_status()
            except Exception:
                pass
        return True

    def _on_close_request(self):
        if self._codex_managed():
            self._hide_to_codex_background()
            return
        self._on_close()

    def _on_main_unmap(self, event=None):
        if event is not None and getattr(event, "widget", None) is not self:
            return
        if not self._codex_managed():
            return
        try:
            if self.state() != "iconic":
                return
        except tk.TclError:
            return
        try:
            self.after(0, self._hide_to_codex_background)
        except tk.TclError:
            pass

    def _on_codex_lost(self):
        """Codex 心跳失联：退出后台态，恢复独立窗口与关闭行为。"""
        if getattr(self, "_codex_lost", False):
            return
        self._codex_lost = True
        self._focus_window()

    # ----------------------------------------------------------------- helpers
    def _clear_page(self):
        self._close_battle()
        self._hide_shelf_layer()
        if not self.topbar.winfo_ismapped():
            self.topbar.place(x=0, y=0, relwidth=1, height=64)
        if not self.card.winfo_ismapped():
            x, y, width, height = self._card_geometry
            self.card.place(x=x, y=y, width=width, height=height)
        self._home_greet_avatar = None
        self._home_greet_label = None
        for child in self.page.winfo_children():
            child.destroy()

    def _close_battle(self):
        arena = getattr(self, "battle_arena", None)
        if arena is None:
            self._battle_active = False
            return
        self.battle_arena = None
        self._battle_active = False
        try:
            arena.close()
        except Exception:
            pass

    def _focus_window(self):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except tk.TclError:
            pass
        bridge = getattr(self, "codex_bridge", None)
        if bridge is not None:
            try:
                bridge.refresh_status()
            except Exception:
                pass

    def _on_codex_show(self):
        self._focus_window()
        bridge = getattr(self, "codex_bridge", None)
        if bridge is not None:
            bridge.refresh_status()

    def _return_to_codex(self):
        """隐藏主窗口并请求 Codex 接管；不退出进程。"""
        try:
            self.withdraw()
        except tk.TclError:
            pass
        bridge = getattr(self, "codex_bridge", None)
        if bridge is not None:
            bridge.request_return()
            bridge.refresh_status()

    def _poll_pending_commands(self):
        try:
            command = take_pending_action()
            if command:
                self._focus_window()
                if command == "review" and not self._battle_active:
                    self.start_review()
        except Exception:
            pass
        try:
            self.after(1000, self._poll_pending_commands)
        except tk.TclError:
            pass

    def _open_battle(self, mode: str, book_id: int, cards: list, pool: list | None = None):
        self._close_battle()
        self._hide_shelf_layer()
        self.card.place_forget()
        self.topbar.place_forget()
        self.battle_arena = BattleArena(self, mode, book_id, list(cards), pool=pool)
        self._battle_active = True

    def _label(self, parent, text, font="body", fg=None, bg=None, **kwargs):
        return tk.Label(
            parent, text=text, bg=bg or THEME["panel"], fg=fg or THEME["ink"],
            font=self.fonts[font], **kwargs,
        )

    def _button(self, parent, text, command, primary=False, width=None, **kwargs):
        bg = THEME["gold"] if primary else THEME["button"]
        fg = THEME["navy"] if primary else THEME["ink"]
        active_bg = "#E2C27A" if primary else THEME["button_active"]
        return tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground=active_bg, activeforeground=fg,
            relief="flat", bd=0, highlightthickness=0,
            font=self.fonts["body_bold"], padx=15, pady=8, cursor="hand2",
            width=width, **kwargs,
        )

    def _header(self, title: str, subtitle: str = ""):
        row = tk.Frame(self.page, bg=THEME["panel"])
        row.pack(fill="x", pady=(0, 8))
        self._label(row, title, "h1", THEME["gold"]).pack(side="left")
        if subtitle:
            self._label(row, subtitle, "small", THEME["muted"]).pack(side="left", padx=(12, 0), pady=(7, 0))
        return row

    def _stat_box(self, parent, title: str, value: str, color=None):
        box = tk.Frame(parent, bg=THEME["panel3"], highlightbackground=THEME["border"],
                       highlightthickness=1)
        tk.Label(box, text=value, bg=THEME["panel3"], fg=color or THEME["ink"],
                 font=self.fonts["h1"]).pack(pady=(10, 1))
        tk.Label(box, text=title, bg=THEME["panel3"], fg=THEME["muted"],
                 font=self.fonts["small"]).pack(pady=(0, 10))
        return box

    def _exam_text(self, book: dict) -> str:
        exam = EXAM_BY_CODE.get(book.get("exam_code", ""))
        return exam.label_with_code if exam else book.get("exam_label", "")

    def _book_subtitle(self, book: dict) -> str:
        kind = book.get("kind")
        if kind == "main":
            return f"主词书 · {int(book.get('word_count') or 0):,} 词"
        if kind == "story":
            return f"故事词汇 · {int(book.get('word_count') or 0):,} 词"
        src = book.get("source_title") or ""
        return f"原始词表 · {int(book.get('word_count') or 0):,} 词" + (f" · {src}" if src else "")

    def _cover_photo(self, book: dict, width: int = 84):
        code = book.get("exam_code") or ""
        if code not in bookshelf.MAIN_COVER_FILES:
            return None
        key = (code, int(width))
        if key in self._cover_cache:
            return self._cover_cache[key]
        try:
            with Image.open(bookshelf.cover_path(code)) as cover:
                cover = cover.convert("RGB")
                height = max(1, int(round(cover.height * width / cover.width)))
                cover = cover.resize((width, height), Image.LANCZOS)
                photo = ImageTk.PhotoImage(cover)
        except Exception:
            return None
        self._cover_cache[key] = photo
        return photo

    def _memory_curve_panel(self, parent, plan, width: int = 386, height: int = 78):
        box = tk.Frame(parent, bg=THEME["panel2"],
                       highlightbackground=THEME["border"], highlightthickness=1)
        self._label(
            box, f"记忆保持率 · 7 日投影　今日 {plan.retention_percent}",
            "small_bold", THEME["gold"], bg=THEME["panel2"],
        ).pack(anchor="w", padx=12, pady=(8, 0))
        canvas = tk.Canvas(
            box, width=width, height=height, bg=THEME["panel2"],
            highlightthickness=0, bd=0,
        )
        canvas.pack(fill="x", expand=True, padx=10, pady=(2, 8))
        itself = self

        def draw():
            canvas.delete("all")
            w = canvas.winfo_width()
            if w < 80:
                w = int(canvas.cget("width"))
            h = int(canvas.cget("height"))
            curve = plan.retention_curve
            if not curve:
                canvas.create_text(
                    w // 2, h // 2, text="进入回廊后显示保持率投影",
                    fill=THEME["muted"], font=itself.fonts["small"])
                return
            left, right = 42, w - 12
            top, bottom = 8, h - 16
            for value in (0.0, 0.5, 0.9, 1.0):
                y = bottom - (bottom - top) * value
                canvas.create_line(
                    left, y, right, y,
                    fill=THEME["gold_dim"] if value == 0.9 else "#263951",
                    dash=(3, 3) if value == 0.9 else (),
                )
                canvas.create_text(
                    left - 6, y, text=f"{int(value * 100)}%", anchor="e",
                    fill=THEME["gold_dim"] if value == 0.9 else THEME["muted"],
                    font=itself.fonts["small"])
            count = len(curve)
            points = []
            for i, value in enumerate(curve):
                x = left + (right - left) * (i / max(1, count - 1))
                y = bottom - (bottom - top) * max(0.0, min(1.0, value))
                points.extend((x, y))
            canvas.create_line(*points, fill=THEME["gold_bright"], width=2)
            for i in range(0, len(points), 2):
                x, y = points[i], points[i + 1]
                canvas.create_oval(x - 2, y - 2, x + 2, y + 2,
                                   fill=THEME["gold_bright"], outline="")
            canvas.create_text(left, h - 2, text="今天", anchor="sw",
                               fill=THEME["muted"], font=itself.fonts["small"])
            canvas.create_text(right, h - 2, text=f"第 {count - 1} 日", anchor="se",
                               fill=THEME["muted"], font=itself.fonts["small"])

        canvas.bind("<Configure>", lambda _e: draw(), add="+")
        draw()
        return box

    def _tier_bar_panel(self, parent, plan, width: int = 386, title: str = "掌握阶位"):
        box = tk.Frame(parent, bg=THEME["panel2"],
                       highlightbackground=THEME["border"], highlightthickness=1)
        self._label(box, title, "small_bold", THEME["gold"], bg=THEME["panel2"]).pack(
            anchor="w", padx=12, pady=(8, 0))
        canvas = tk.Canvas(
            box, width=width, height=74, bg=THEME["panel2"],
            highlightthickness=0, bd=0,
        )
        canvas.pack(fill="x", expand=True, padx=10, pady=(2, 8))
        colors = {
            "new": "#4F6178",
            "seeded": THEME["teal"],
            "resonance": THEME["gold"],
            "skilled": THEME["green"],
            "true_name": "#B58CFF",
        }
        order = ("new", "seeded", "resonance", "skilled", "true_name")

        def draw():
            canvas.delete("all")
            w = canvas.winfo_width()
            if w < 80:
                w = int(canvas.cget("width"))
            tiers = plan.tiers or {}
            total = sum(max(0, int(tiers.get(k, 0))) for k in order) or 1
            left, right, top, bottom = 10, w - 10, 8, 22
            canvas.create_rectangle(left, top, right, bottom, fill=THEME["panel3"], outline="")
            x = left
            for key in order:
                value = max(0, int(tiers.get(key, 0)))
                seg = (right - left) * value / total
                if seg > 0:
                    canvas.create_rectangle(x, top, x + seg, bottom,
                                            fill=colors[key], outline="")
                x += seg
            legend = "　".join(
                f"{TIER_LABELS.get(key, key)} {int(tiers.get(key, 0)):,}" for key in order)
            canvas.create_text(
                left, 34, text=legend, anchor="nw", width=w - 20,
                fill=THEME["muted"], font=self.fonts["small"], justify="left")

        canvas.bind("<Configure>", lambda _e: draw(), add="+")
        draw()
        return box

    def _show_completion(self, title: str, lines: list[str], back_text="返回今日", back_command=None):
        self._clear_page()
        self._set_active_nav(None)
        box = tk.Frame(self.page, bg=THEME["panel"])
        box.pack(expand=True)
        self._label(box, title, "huge", THEME["gold"]).pack(pady=(0, 18))
        for line in lines:
            self._label(box, line, "body", THEME["ink"], justify="center").pack(pady=2)
        self._button(box, back_text, back_command or self.show_home, primary=True).pack(pady=(26, 0))

    def _require_book(self) -> int | None:
        if not self.current_book_id:
            messagebox.showinfo("符卡单词簿", "还没有选择词书，请先去「词书馆」选一本。", parent=self)
            return None
        return self.current_book_id

    def _set_current_book(self, book_id: int):
        if book_id not in self.books_by_id:
            return
        self.current_book_id = book_id
        self.cfg["selected_book_id"] = book_id
        save_config(self.cfg)

    # ------------------------------------------------------------------ pages
    def show_home(self):
        self._set_active_nav("home")
        self._clear_page()
        book = self.books_by_id.get(self.current_book_id)
        profile = self.repo.profile()
        plan = None
        if book:
            plan = self.repo.book_plan(
                book["id"],
                group_size=int(self.cfg.get("group_size", 15)),
                daily_new=int(self.cfg.get("group_size", 15)),
            )
        subtitle = (
            f"第 {plan.current_stage} / {plan.total_stages} 关 · 星霜书库"
            if plan is not None else "星霜书库 · 符卡记忆试炼"
        )
        self._header("今日试炼", subtitle)
        if book:
            card = tk.Frame(self.page, bg=THEME["panel2"],
                            highlightbackground=THEME["border"], highlightthickness=1)
            card.pack(fill="x", pady=(2, 8))
            top = tk.Frame(card, bg=THEME["panel2"])
            top.pack(fill="x", padx=18, pady=(12, 4))
            photo = self._cover_photo(book, 72)
            if photo is not None:
                tk.Label(top, image=photo, bg=THEME["panel2"], bd=0).pack(
                    side="left", padx=(0, 14))
            info = tk.Frame(top, bg=THEME["panel2"])
            info.pack(side="left", fill="x", expand=True)
            title_row = tk.Frame(info, bg=THEME["panel2"])
            title_row.pack(fill="x")
            self._label(title_row, book["spell_name"], "huge", THEME["gold"],
                        bg=THEME["panel2"]).pack(side="left")
            badge = tk.Label(
                title_row, text=self._exam_text(book), bg=THEME["gold"], fg=THEME["navy"],
                font=self.fonts["small_bold"], padx=10, pady=4,
            )
            badge.pack(side="right", pady=(8, 0))
            self._label(
                info,
                f"第 {plan.current_stage} / {plan.total_stages} 关"
                f"　保持率 {plan.retention_percent}　预计还需 {plan.estimated_days} 天",
                "small", THEME["gold"], bg=THEME["panel2"],
            ).pack(anchor="w", pady=(2, 0))
            self._label(
                info,
                f"{self._book_subtitle(book)}　·　古钱 {profile['coins']:,}",
                "small", THEME["muted"], bg=THEME["panel2"],
            ).pack(anchor="w", pady=(2, 0))

            stats_row = tk.Frame(card, bg=THEME["panel2"])
            stats_row.pack(fill="x", padx=14, pady=(8, 8))
            for i, (title, val, color) in enumerate((
                ("总符卡", f"{plan.total_words:,}", THEME["ink"]),
                ("新符", f"{plan.new_words:,}", THEME["teal"]),
                ("待回廊", f"{plan.due_words:,}", THEME["gold"]),
                ("真名", f"{plan.tiers.get('true_name', 0):,}", "#B58CFF"),
            )):
                stats_row.grid_columnconfigure(i, weight=1)
                box = self._stat_box(stats_row, title, val, color)
                box.grid(row=0, column=i, padx=4, sticky="ew")

            actions = tk.Frame(card, bg=THEME["panel2"])
            actions.pack(fill="x", padx=18, pady=(0, 14))
            self._button(
                actions, f"启封 · 新符 {plan.new_words}",
                self.start_learn, primary=True,
            ).pack(side="left", padx=(0, 10))
            self._button(
                actions, f"记忆回廊 · 到期 {plan.due_words}",
                self.start_review,
            ).pack(side="left")
            self._button(
                actions, f"香霖堂 · 古钱 {profile['coins']}",
                self.show_shop,
            ).pack(side="right")

            panels = tk.Frame(self.page, bg=THEME["panel"])
            panels.pack(fill="x", pady=(0, 2))
            self._memory_curve_panel(panels, plan, width=386, height=74).pack(
                side="left", fill="x", expand=True, padx=(0, 8))
            self._tier_bar_panel(panels, plan, width=386).pack(
                side="left", fill="x", expand=True)
        else:
            empty = tk.Frame(self.page, bg=THEME["panel2"],
                             highlightbackground=THEME["border"], highlightthickness=1)
            empty.pack(fill="x", pady=(6, 12), ipady=26)
            self._label(empty, "还没有选择词书", "h2", THEME["ink"], bg=THEME["panel2"]).pack(pady=(22, 6))
            self._label(empty, "词书馆里放着 10 本主词书、398 本原始分册和 100 份故事词汇。",
                        "body", THEME["muted"], bg=THEME["panel2"]).pack(pady=(0, 16))
            self._button(empty, "去词书馆选一本", self.show_library, primary=True).pack()
            self._label(empty, "", bg=THEME["panel2"]).pack()

        stats = self.repo.stats()
        today = tk.Frame(self.page, bg=THEME["panel"])
        today.pack(fill="x", pady=(2, 0))
        self._label(
            today,
            f"今日新学 {stats['today_learn']}   今日复习 {stats['today_review']}   "
            f"连续 {stats['streak']} 天   累计复习 {stats['total_review']}   "
            f"古钱 {profile['coins']:,}   已通关 {profile['stages_cleared']} 关",
            "body", THEME["muted"],
        ).pack(anchor="w", pady=(6, 0))

        lower = tk.Frame(self.page, bg=THEME["panel"])
        lower.pack(fill="x", side="bottom")
        self._home_greet_avatar = tk.Label(
            lower, bg=THEME["panel"], bd=0, padx=0, pady=0,
        )
        self._home_greet_avatar.pack(side="left", padx=(0, 10))
        self._home_greet_label = tk.Label(
            lower, text="", bg=THEME["panel"], fg=THEME["muted"],
            font=self.fonts["body"], anchor="w", justify="left", wraplength=740,
        )
        self._home_greet_label.pack(side="left", anchor="w")
        self._apply_greeting_widgets()

    # ------------------------------------------------------------------ shelf
    def _hide_shelf_layer(self):
        try:
            if self.shelf_canvas.winfo_manager():
                self.shelf_canvas.place_forget()
            if self.shelf_info_label.winfo_manager():
                self.shelf_info_label.place_forget()
            if self.shelf_catalog_button.winfo_manager():
                self.shelf_catalog_button.place_forget()
            self.shelf_canvas.configure(cursor="")
        except Exception:
            pass
        self._shelf_hover_code = None

    def _show_shelf_layer(self):
        self.card.place_forget()
        self.shelf_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.topbar.lift()
        self.shelf_info_label.place(x=26, rely=1.0, y=-34)
        self.shelf_catalog_button.place(relx=1.0, x=-26, rely=1.0, y=-38, anchor="ne")
        self.shelf_info_label.lift()
        self.shelf_catalog_button.lift()

    def _ensure_shelf_art(self):
        if self._shelf_art_cache:
            return
        scale_x = bookshelf.SHELF_DISPLAY_SIZE[0] / bookshelf.SHELF_SOURCE_SIZE[0]
        scale_y = bookshelf.SHELF_DISPLAY_SIZE[1] / bookshelf.SHELF_SOURCE_SIZE[1]
        for index, book in enumerate(self.repo.main_books()):
            code = book.get("exam_code") or ""
            if code not in bookshelf.MAIN_COVER_FILES:
                continue
            row = index // 5
            col = index % 5
            if (row >= len(bookshelf.SHELF_ROWS_SRC)
                    or col >= len(bookshelf.SHELF_COLUMNS_SRC)):
                continue
            try:
                with Image.open(bookshelf.cover_path(code)) as cover_file:
                    cover = cover_file.convert("RGB")
            except Exception:
                continue
            row_top, row_bottom = bookshelf.SHELF_ROWS_SRC[row]
            col_left, col_right = bookshelf.SHELF_COLUMNS_SRC[col]
            front_height = max(
                40, int(round((row_bottom - row_top) * scale_y * 0.93)))
            art = bookshelf.make_book_art(cover, front_height)
            center_x = ((col_left + col_right) / 2) * scale_x
            image_x = int(round(center_x - art.normal.width / 2))
            image_y = int(round(row_bottom * scale_y - (art.front_height + art.pad)))
            label_y = int(round(bookshelf.SHELF_LABEL_Y_SRC[row] * scale_y))
            self._shelf_art_cache[code] = {
                "book": book,
                "art": art,
                "normal": ScaledImage(art.normal),
                "hover": ScaledImage(art.hover),
                "center_x": center_x,
                "image_x": image_x,
                "image_y": image_y,
                "label_y": label_y,
            }

    def _render_shelf(self):
        self._shelf_hover_code = None
        self.shelf_canvas.configure(cursor="")
        self.shelf_canvas.delete("all")
        self._shelf_books = []
        if self._shelf_bg_photo is None:
            try:
                with Image.open(bookshelf.SHELF_IMAGE) as shelf_file:
                    shelf = shelf_file.convert("RGB").resize(
                        bookshelf.SHELF_DISPLAY_SIZE, Image.LANCZOS)
                    self._shelf_bg_photo = ScaledImage(shelf)
            except Exception:
                self._shelf_bg_photo = None
        if self._shelf_bg_photo is None:
            self.shelf_canvas.create_text(
                640, 340, text="找不到书架图片", fill=THEME["ink"],
                font=self.fonts["h2"])
            self.shelf_info_var.set("书架素材缺失")
            return
        self.shelf_canvas.create_image(0, 0, anchor="nw", image=self._shelf_bg_photo)
        self._ensure_shelf_art()

        current_book = self.books_by_id.get(self.current_book_id)
        current_code = None
        if current_book and current_book.get("kind") == "main":
            current_code = current_book.get("exam_code")
        self._shelf_current_code = current_code

        for code, item in self._shelf_art_cache.items():
            art = item["art"]
            image_id = self.shelf_canvas.create_image(
                item["image_x"], item["image_y"], anchor="nw", image=item["normal"])
            label = item["book"]["spell_name"]
            if code == current_code:
                label = "★ " + label
            label_color = THEME["gold"] if code == current_code else THEME["ink"]
            self.shelf_canvas.create_text(
                item["center_x"] + 1, item["label_y"] + 1, text=label,
                font=self.fonts["shelf_label"], fill="#05090F", anchor="center")
            label_id = self.shelf_canvas.create_text(
                item["center_x"], item["label_y"], text=label,
                font=self.fonts["shelf_label"], fill=label_color, anchor="center")
            try:
                label_width = tkfont.Font(
                    font=self.fonts["shelf_label"]).measure(label)
            except Exception:
                label_width = len(label) * 12
            image_hit = (
                item["image_x"] + art.pad,
                item["image_y"] + art.pad,
                item["image_x"] + art.normal.width - art.pad,
                item["image_y"] + art.normal.height - art.pad,
            )
            label_hit = (
                item["center_x"] - label_width / 2 - 4,
                item["label_y"] - 11,
                item["center_x"] + label_width / 2 + 4,
                item["label_y"] + 13,
            )
            self._shelf_books.append({
                **item,
                "code": code,
                "canvas_image": image_id,
                "label_id": label_id,
                "label_color": label_color,
                "image_hit": image_hit,
                "label_hit": label_hit,
            })
        self._update_shelf_info()

    def _shelf_book_at(self, x: float, y: float) -> str | None:
        for item in self._shelf_books:
            for key in ("image_hit", "label_hit"):
                left, top, right, bottom = item[key]
                if left <= x <= right and top <= y <= bottom:
                    return item["code"]
        return None

    def _set_shelf_hover(self, code: str | None):
        if code == self._shelf_hover_code:
            return
        previous = self._shelf_hover_code
        self._shelf_hover_code = code
        for item in self._shelf_books:
            if item["code"] == previous:
                self.shelf_canvas.itemconfig(
                    item["canvas_image"], image=item["normal"])
                self.shelf_canvas.itemconfig(
                    item["label_id"], fill=item["label_color"])
            if code is not None and item["code"] == code:
                self.shelf_canvas.itemconfig(
                    item["canvas_image"], image=item["hover"])
                self.shelf_canvas.itemconfig(
                    item["label_id"], fill=THEME["gold_bright"])
        try:
            self.shelf_canvas.configure(cursor="hand2" if code else "")
        except Exception:
            pass
        self._update_shelf_info(code)

    def _update_shelf_info(self, hover_code: str | None = None):
        if hover_code:
            item = self._shelf_art_cache.get(hover_code)
            if item:
                book = item["book"]
                self.shelf_info_var.set(
                    f"{book['spell_name']} · {self._exam_text(book)} · "
                    f"{int(book.get('word_count') or 0):,} 词")
                return
        current = self.books_by_id.get(self.current_book_id)
        if current and current.get("kind") == "main":
            self.shelf_info_var.set(f"当前：{current['spell_name']} · 点击其他词书切换")
        else:
            self.shelf_info_var.set("点击词书，开始今日学习")

    def _on_shelf_motion(self, event):
        x, y = self.shelf_canvas.to_logical(event.x, event.y)
        self._set_shelf_hover(self._shelf_book_at(x, y))

    def _on_shelf_leave(self, _event=None):
        self._set_shelf_hover(None)

    def _on_shelf_click(self, event):
        x, y = self.shelf_canvas.to_logical(event.x, event.y)
        code = self._shelf_book_at(x, y)
        if not code:
            return
        item = self._shelf_art_cache.get(code)
        if not item:
            return
        self._set_current_book(int(item["book"]["id"]))
        self.show_home()

    def show_library(self):
        self._set_active_nav("library")
        self._clear_page()
        self._show_shelf_layer()
        self._render_shelf()

    def show_library_list(self):
        self._set_active_nav("library")
        self._clear_page()
        header = self._header("分册目录", "10 本主词书 · 398 份原始词表 · 100 份故事词汇")
        self._button(header, "返回书架", self.show_library).pack(side="right")

        filters = tk.Frame(self.page, bg=THEME["panel"])
        filters.pack(fill="x", pady=(0, 8))
        self._label(filters, "范围", "small", THEME["muted"]).pack(side="left")
        self.lib_scope = tk.StringVar(value="全部词书")
        scope_box = ttk.Combobox(
            filters, textvariable=self.lib_scope, state="readonly",
            values=("全部词书", "主词书", "原始词表", "故事词汇"),
            width=10, style="Lex.TCombobox",
        )
        scope_box.pack(side="left", padx=(6, 12))
        self._label(filters, "考试", "small", THEME["muted"]).pack(side="left")
        self.lib_exam = tk.StringVar(value="全部")
        exam_box = ttk.Combobox(
            filters, textvariable=self.lib_exam, state="readonly",
            values=("全部",) + tuple(e.label for e in EXAMS),
            width=7, style="Lex.TCombobox",
        )
        exam_box.pack(side="left", padx=(6, 12))
        self._label(filters, "搜索", "small", THEME["muted"]).pack(side="left")
        self.lib_search = tk.StringVar(value="")
        search_entry = tk.Entry(
            filters, textvariable=self.lib_search, bg=THEME["panel2"],
            fg=THEME["ink"], insertbackground=THEME["ink"], relief="flat",
            font=self.fonts["body"], width=18,
        )
        search_entry.pack(side="left", padx=(6, 0), ipady=4)
        search_entry.bind("<KeyRelease>", lambda _e: self._refresh_library())
        scope_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_library())
        exam_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_library())

        tree_frame = tk.Frame(self.page, bg=THEME["panel"])
        tree_frame.pack(fill="both", expand=True)
        cols = ("kind", "spell", "exam", "source", "count")
        self.lib_tree = ttk.Treeview(
            tree_frame, columns=cols, show="headings", style="Lex.Treeview",
            selectmode="browse",
        )
        for col, text, width, anchor in (
            ("kind", "类型", 80, "center"),
            ("spell", "符卡名", 285, "w"),
            ("exam", "考试", 115, "center"),
            ("source", "原始词表 / 来源", 280, "w"),
            ("count", "词数", 65, "e"),
        ):
            self.lib_tree.heading(col, text=text)
            self.lib_tree.column(col, width=width, anchor=anchor, stretch=(col in ("spell", "source")))
        ybar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.lib_tree.yview)
        self.lib_tree.configure(yscrollcommand=ybar.set)
        self.lib_tree.pack(side="left", fill="both", expand=True)
        ybar.pack(side="right", fill="y")
        self.lib_tree.bind("<<TreeviewSelect>>", self._on_lib_select)
        self.lib_tree.bind("<Double-1>", self._on_lib_double)

        bottom = tk.Frame(self.page, bg=THEME["panel"])
        bottom.pack(fill="x", pady=(8, 0))
        self.lib_current = self._label(
            bottom,
            f"当前词书：{self.books_by_id.get(self.current_book_id, {}).get('spell_name', '未选择')}",
            "small", THEME["muted"],
        )
        self.lib_current.pack(side="left")
        self._button(bottom, "设为当前词书", self._on_lib_set_current, primary=True).pack(side="right")

        self._lib_rows = {}
        self._refresh_library()

    def _refresh_library(self):
        if not hasattr(self, "lib_tree"):
            return
        scope = getattr(self, "lib_scope", None)
        exam = getattr(self, "lib_exam", None)
        search = getattr(self, "lib_search", None)
        scope_val = scope.get() if scope is not None else "全部词书"
        exam_val = exam.get() if exam is not None else "全部"
        needle = (search.get() if search is not None else "").strip().lower()
        kind_map = {"全部词书": None, "主词书": "main", "原始词表": "source", "故事词汇": "story"}
        kind_want = kind_map.get(scope_val)
        for iid in self.lib_tree.get_children():
            self.lib_tree.delete(iid)
        self._lib_rows = {}
        count = 0
        for book in self.books:
            if kind_want and book["kind"] != kind_want:
                continue
            if exam_val != "全部" and book["exam_label"] != exam_val:
                continue
            hay = " ".join([
                book.get("spell_name", ""), book.get("source_title", ""),
                book.get("exam_label", ""),
            ]).lower()
            if needle and needle not in hay:
                continue
            iid = str(book["id"])
            self._lib_rows[iid] = book["id"]
            self.lib_tree.insert("", "end", iid=iid, values=(
                display_book_label(book),
                book["spell_name"],
                self._exam_text(book),
                book.get("source_title") or "合并词表",
                f"{int(book.get('word_count') or 0):,}",
            ))
            count += 1
        if not count:
            self.lib_tree.insert("", "end", values=("", "没有匹配的词书", "", "", ""))

    def _on_lib_select(self, _event=None):
        sel = self.lib_tree.selection()
        if not sel:
            return
        book_id = self._lib_rows.get(sel[0])
        book = self.books_by_id.get(book_id)
        if book:
            self.lib_current.configure(
                text=f"已选：{book['spell_name']} · {self._exam_text(book)} · "
                     f"{display_book_label(book)} · {int(book.get('word_count') or 0):,} 词")

    def _on_lib_double(self, _event=None):
        self._on_lib_set_current()

    def _on_lib_set_current(self):
        sel = self.lib_tree.selection()
        if not sel:
            return
        book_id = self._lib_rows.get(sel[0])
        if not book_id:
            return
        self._set_current_book(book_id)
        self.show_home()

    def show_favorites(self):
        self._set_active_nav("favorites")
        self._clear_page()
        self._header("生词本", "手动收藏与答错自动收录")
        cards = self.repo.favorite_cards()
        self._label(self.page, f"共 {len(cards)} 条", "small", THEME["muted"]).pack(anchor="w")
        if not cards:
            self._label(self.page, "还没有收藏的词。\n学习或复习时点「收藏」，答错的词也会自动进来。",
                        "body", THEME["muted"], justify="left").pack(anchor="w", pady=(20, 0))
            return

        tree_frame = tk.Frame(self.page, bg=THEME["panel"])
        tree_frame.pack(fill="both", expand=True, pady=(8, 8))
        self.fav_tree = ttk.Treeview(
            tree_frame, columns=("word", "meaning"), show="headings",
            style="Lex.Treeview", selectmode="browse",
        )
        self.fav_tree.heading("word", text="单词 / 短语")
        self.fav_tree.heading("meaning", text="释义")
        self.fav_tree.column("word", width=220, anchor="w")
        self.fav_tree.column("meaning", width=540, anchor="w")
        ybar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.fav_tree.yview)
        self.fav_tree.configure(yscrollcommand=ybar.set)
        self.fav_tree.pack(side="left", fill="both", expand=True)
        ybar.pack(side="right", fill="y")
        self._fav_rows = {}
        for c in cards:
            iid = str(c.word_id)
            self._fav_rows[iid] = c.word_id
            meaning = " ".join(c.definition.split())
            if len(meaning) > 85:
                meaning = meaning[:82] + "…"
            self.fav_tree.insert("", "end", iid=iid, values=(c.display, meaning))
        bottom = tk.Frame(self.page, bg=THEME["panel"])
        bottom.pack(fill="x")
        self._button(bottom, "取消收藏所选词", self._remove_favorite).pack(side="right")

    def _remove_favorite(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        wid = self._fav_rows.get(sel[0])
        if wid:
            self.repo.toggle_favorite(wid)
            self.show_favorites()

    def show_shop(self):
        self._set_active_nav("shop")
        self._clear_page()
        header = self._header("香霖堂", "古钱只换外观，不出售记忆")
        profile = self.repo.profile()
        self._label(
            header, f"持有古钱 {int(profile.get('coins', 0)):,}",
            "h2", THEME["gold"],
        ).pack(side="right", pady=(4, 0))
        self._label(
            self.page,
            "符卡边框会出现在启封、记忆回廊、铭刻与结算的符卡上。",
            "small", THEME["muted"],
        ).pack(anchor="w", pady=(0, 12))

        grid = tk.Frame(self.page, bg=THEME["panel"])
        grid.pack(fill="x")
        owned = set(self.repo.purchased_cosmetics())
        equipped = str(profile.get("equipped_frame") or "gold")
        for index, item in enumerate(CARD_FRAMES):
            item_id = item["id"]
            is_owned = item_id == "gold" or item_id in owned
            is_equipped = item_id == equipped
            grid.grid_columnconfigure(index, weight=1)
            frame = tk.Frame(
                grid, bg=THEME["panel2"],
                highlightbackground=item["color"], highlightthickness=1,
            )
            frame.grid(row=0, column=index, padx=5, sticky="nsew")
            preview = tk.Canvas(
                frame, width=154, height=92, bg=THEME["panel3"],
                highlightthickness=0, bd=0,
            )
            preview.pack(padx=10, pady=(10, 4))
            preview.create_rectangle(
                12, 8, 142, 84, fill=THEME["panel2"], outline=item["color"], width=2)
            preview.create_text(
                77, 30, text="符卡", fill=item["color"], font=self.fonts["small_bold"])
            preview.create_text(
                77, 54, text="Spell Card", fill=THEME["muted"], font=self.fonts["small"])
            preview.create_text(
                77, 70, text="✦", fill=item["color"], font=self.fonts["small_bold"])
            self._label(frame, item["name"], "body_bold", item["color"],
                        bg=THEME["panel2"]).pack(anchor="w", padx=12, pady=(2, 0))
            self._label(
                frame, item["desc"], "small", THEME["muted"], bg=THEME["panel2"],
                justify="left", wraplength=170,
            ).pack(anchor="w", padx=12, pady=(2, 4))
            price_text = "已拥有" if is_owned else f"古钱 {item['price']}"
            self._label(frame, price_text, "small_bold", THEME["gold"],
                        bg=THEME["panel2"]).pack(anchor="w", padx=12, pady=(0, 6))
            if is_equipped:
                self._button(
                    frame, "已装备", lambda: None, width=12, state="disabled",
                ).pack(padx=12, pady=(0, 12), fill="x")
            elif is_owned:
                self._button(
                    frame, "装备", lambda i=item_id: self._shop_action(i),
                    width=12,
                ).pack(padx=12, pady=(0, 12), fill="x")
            else:
                self._button(
                    frame, f"购买 · {item['price']}",
                    lambda i=item_id: self._shop_action(i),
                    primary=True, width=12,
                ).pack(padx=12, pady=(0, 12), fill="x")

        self._label(
            self.page,
            "古钱来自封印符卡、完成回廊与试炼评价。以后还会上架称号与书架灯火；"
            "这里不会出售跳过记忆的捷径。",
            "small", THEME["muted"], justify="left",
        ).pack(anchor="w", pady=(18, 0))

    def _shop_action(self, item_id: str):
        item = CARD_FRAME_BY_ID.get(item_id)
        if item is None:
            return
        owned = self.repo.purchased_cosmetics()
        if item_id != "gold" and item_id not in owned:
            if not self.repo.purchase_cosmetic(item_id, int(item["price"])):
                coins = int(self.repo.profile().get("coins", 0))
                need = max(0, int(item["price"]) - coins)
                messagebox.showinfo(
                    "香霖堂",
                    f"古钱不足，还差 {need} 枚。\n去完成符卡试炼或记忆回廊吧。",
                    parent=self,
                )
                return
        self.repo.set_equipped_frame(item_id)
        self.cfg["card_frame"] = item_id
        save_config(self.cfg)
        self.show_shop()

    def show_stats(self):
        self._set_active_nav("stats")
        self._clear_page()
        self._header("统计", "今日、当前词卷与书库战绩")
        stats = self.repo.stats()
        profile = self.repo.profile()
        row = tk.Frame(self.page, bg=THEME["panel"])
        row.pack(fill="x", pady=(0, 6))
        for i, (title, val) in enumerate((
            ("今日新学", stats["today_learn"]),
            ("今日复习", stats["today_review"]),
            ("连续天数", stats["streak"]),
            ("真名掌握", stats["mastered"]),
            ("持有古钱", profile.get("coins", 0)),
        )):
            row.grid_columnconfigure(i, weight=1)
            self._stat_box(row, title, f"{val}", THEME["ink"]).grid(row=0, column=i, padx=3, sticky="ew")

        self._label(
            self.page,
            f"累计复习 {stats['total_review']}　·　已通关 {profile.get('stages_cleared', 0)} 关"
            f"　·　最高连击 {profile.get('best_combo', 0)}"
            f"　·　累计古钱 {profile.get('total_coins', 0):,}",
            "small", THEME["muted"],
        ).pack(anchor="w", pady=(0, 8))

        book = self.books_by_id.get(self.current_book_id)
        if book:
            plan = self.repo.book_plan(
                book["id"],
                group_size=int(self.cfg.get("group_size", 15)),
                daily_new=int(self.cfg.get("group_size", 15)),
            )
            panels = tk.Frame(self.page, bg=THEME["panel"])
            panels.pack(fill="x", pady=(0, 8))
            self._memory_curve_panel(
                panels, plan, width=386, height=70,
            ).pack(side="left", fill="x", expand=True, padx=(0, 8))
            self._tier_bar_panel(
                panels, plan, width=386,
                title=f"掌握阶位 · {book['spell_name']}",
            ).pack(side="left", fill="x", expand=True)

        self._label(self.page, "10 本主词书进度", "h2", THEME["gold"]).pack(anchor="w", pady=(4, 4))
        tree_frame = tk.Frame(self.page, bg=THEME["panel"])
        tree_frame.pack(fill="both", expand=True)
        cols = ("spell", "exam", "total", "new", "due", "mastered")
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                            style="Lex.Treeview", selectmode="none")
        for col, text, width, anchor in (
            ("spell", "主词书", 290, "w"),
            ("exam", "考试", 110, "center"),
            ("total", "总词数", 85, "e"),
            ("new", "新词", 85, "e"),
            ("due", "待复习", 85, "e"),
            ("mastered", "已掌握", 85, "e"),
        ):
            tree.heading(col, text=text)
            tree.column(col, width=width, anchor=anchor)
        ybar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=ybar.set)
        tree.pack(side="left", fill="both", expand=True)
        ybar.pack(side="right", fill="y")
        states = self.repo.all_states()
        for b in self.repo.main_books():
            sm = self.repo.book_summary(b["id"], states)
            tree.insert("", "end", values=(
                b["spell_name"], self._exam_text(b), f"{sm['total']:,}",
                f"{sm['new']:,}", f"{sm['due']:,}", f"{sm['mastered']:,}",
            ))

    def show_settings(self):
        self._set_active_nav("settings")
        self._clear_page()
        self._header("设置", "设置会被记住")
        self.settings_panel = LexiconSettingsPanel(
            self.page,
            self.cfg,
            save_config=save_config,
            theme=THEME,
            fonts=self.fonts,
            show_header=False,
            dialog_parent=self,
            config_dir=progress_path().parent,
        )
        self.settings_panel.pack(fill="x")

    # ------------------------------------------------------------- learn/review
    def _detail_mode(self) -> bool:
        return self.cfg.get("detail_mode", "detailed") == "detailed"

    def _ipa_text(self, card) -> str:
        parts = []
        if card.ipa_uk:
            parts.append(f"英 {card.ipa_uk}")
        if card.ipa_us:
            parts.append(f"美 {card.ipa_us}")
        return "    ".join(parts)

    def start_learn(self):
        book_id = self._require_book()
        if book_id is None:
            return
        cards = self.repo.select_new_cards(book_id, int(self.cfg.get("group_size", 15)))
        if not cards:
            messagebox.showinfo("符卡单词簿", "这本词书暂时没有可学的新词。", parent=self)
            return
        pool = self.repo.random_definition_pool(book_id, 400)
        self.learn_book_id = book_id
        self._set_active_nav(None)
        self._open_battle("learn", book_id, cards, pool)

    def _render_learn(self):
        self._clear_page()
        s = self.learn_session
        if s is None:
            return
        if s.done:
            self._finish_learn()
            return
        card = s.current
        if card is None:
            self._finish_learn()
            return
        book = self.books_by_id.get(self.learn_book_id, {})
        top = self._header("学习", f"{book.get('spell_name', '')} · 本组 {s.completed}/{s.total}")
        self._label(top, f"连续 {s.streak.get(card.word_id, 0)}/{LearnSession.NEEDED}",
                    "small", THEME["muted"]).pack(side="right", pady=(6, 0))

        word = self._label(self.page, card.display, "huge", THEME["ink"])
        word.pack(pady=(10, 4))
        if self._detail_mode():
            ipa = self._ipa_text(card)
            if ipa:
                self._label(self.page, ipa, "body", THEME["teal"]).pack(pady=(0, 4))
        self._label(self.page, "选择正确释义", "small", THEME["muted"]).pack(pady=(0, 8))

        opts = tk.Frame(self.page, bg=THEME["panel"])
        opts.pack(fill="x", pady=(2, 10))
        letters = "ABCD"
        for i, option in enumerate(s.options):
            b = tk.Button(
                opts, text=f"{letters[i]}. {option}",
                command=lambda i=i: self._answer_learn(i),
                bg=THEME["panel2"], fg=THEME["ink"],
                activebackground=THEME["button_active"], activeforeground=THEME["ink"],
                relief="flat", bd=0, highlightthickness=0, anchor="w",
                justify="left", wraplength=350, padx=12, pady=9,
                font=self.fonts["body"], cursor="hand2",
            )
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=5, pady=4)
            opts.grid_columnconfigure(i % 2, weight=1)

        actions = tk.Frame(self.page, bg=THEME["panel"])
        actions.pack(fill="x", side="bottom")
        fav = self.repo.is_favorite(card.word_id)
        self._button(actions, "★ 已收藏" if fav else "☆ 收藏",
                     self._learn_toggle_favorite).pack(side="left", padx=(0, 8))
        self._button(actions, "退出学习", self.show_home).pack(side="right")

    def _answer_learn(self, index: int):
        s = self.learn_session
        if s is None or s.current is None:
            return
        if index < 0 or index >= len(s.options):
            return
        card = s.current
        chosen = s.options[index]
        correct = s.answer(chosen)
        if correct and s.last_graduated:
            self.repo.learn_word(card.word_id, self.learn_book_id)
        elif not correct:
            self.repo.add_favorite(card.word_id)
        self._render_learn_feedback(index, correct)

    def _render_learn_feedback(self, chosen_index: int, correct: bool):
        self._clear_page()
        s = self.learn_session
        if s is None or s.current is None:
            self._finish_learn()
            return
        card = s.current
        book = self.books_by_id.get(self.learn_book_id, {})
        self._header(
            "答对了" if correct else "再记一次",
            f"{book.get('spell_name', '')} · 本组 {s.completed}/{s.total}",
        )
        self._label(self.page, card.display, "huge", THEME["gold"]).pack(pady=(8, 2))
        ipa = self._ipa_text(card)
        if ipa:
            self._label(self.page, ipa, "body", THEME["teal"]).pack()
        letters = "ABCD"
        correct_index = s.options.index(card.definition) if card.definition in s.options else -1
        opts = tk.Frame(self.page, bg=THEME["panel"])
        opts.pack(fill="x", pady=(12, 6))
        for i, option in enumerate(s.options):
            if i == correct_index:
                bg, fg = "#285A47", THEME["white"]
            elif i == chosen_index and not correct:
                bg, fg = "#64353A", THEME["white"]
            else:
                bg, fg = THEME["panel2"], THEME["muted"]
            tk.Button(
                opts, text=f"{letters[i]}. {option}", bg=bg, fg=fg,
                activebackground=bg, activeforeground=fg, relief="flat", bd=0,
                highlightthickness=0, anchor="w", justify="left", wraplength=350,
                padx=12, pady=9, font=self.fonts["body"], state="disabled",
                cursor="arrow",
            ).grid(row=i // 2, column=i % 2, sticky="ew", padx=5, pady=4)
            opts.grid_columnconfigure(i % 2, weight=1)
        self._label(
            self.page,
            f"释义：{card.definition}" if card.definition else "释义：（暂无）",
            "body", THEME["ink"], justify="left", wraplength=780,
        ).pack(anchor="w", pady=(6, 4))
        if correct and not s.last_graduated:
            left = LearnSession.NEEDED - s.streak.get(card.word_id, 0)
            self._label(self.page, f"这个词还需连续答对 {max(0, left)} 次。",
                        "small", THEME["muted"]).pack(anchor="w")
        self._button(self.page, "继续", self._continue_learn, primary=True).pack(pady=(10, 0))

    def _continue_learn(self):
        s = self.learn_session
        if s is None:
            return
        s.next()
        if s.done:
            self._finish_learn()
        else:
            self._render_learn()

    def _learn_toggle_favorite(self):
        s = self.learn_session
        if s is None or s.current is None:
            return
        self.repo.toggle_favorite(s.current.word_id)
        self._render_learn()

    def _finish_learn(self):
        s = self.learn_session
        if s is None:
            return
        cards = list(s.graduated)
        if self.cfg.get("spell_after_learn") and cards:
            self._start_spelling(cards, "learn", self.learn_book_id)
            return
        self.learn_session = None
        self._show_completion(
            "本组学习完成",
            [f"本组共 {s.total} 个词，学会 {len(cards)} 个。",
             "学过的词已进入复习计划。"],
        )

    def start_review(self):
        book_id = self._require_book()
        if book_id is None:
            return
        cards = self.repo.select_due_cards(book_id, int(self.cfg.get("review_limit", 100)))
        if not cards:
            messagebox.showinfo("符卡单词簿", "目前没有到期的复习词。", parent=self)
            return
        self.review_cards = list(cards)
        self.review_index = 0
        self.review_revealed = False
        self.review_book_id = book_id
        self.review_done_cards = []
        self._set_active_nav(None)
        self._open_battle("review", book_id, list(cards))

    def _render_review(self):
        self._clear_page()
        if self.review_index >= len(self.review_cards):
            self._finish_review()
            return
        card = self.review_cards[self.review_index]
        book = self.books_by_id.get(self.review_book_id, {})
        top = self._header(
            "复习", f"{book.get('spell_name', '')} · {self.review_index + 1}/{len(self.review_cards)}")
        self._label(top, "按记忆程度评分", "small", THEME["muted"]).pack(side="right", pady=(6, 0))
        self._label(self.page, card.display, "huge", THEME["ink"]).pack(pady=(16, 4))
        if self._detail_mode():
            ipa = self._ipa_text(card)
            if ipa:
                self._label(self.page, ipa, "body", THEME["teal"]).pack()
        if not self.review_revealed:
            self._label(self.page, "先回忆它的意思，再显示答案。", "body", THEME["muted"]).pack(pady=(12, 16))
            self._button(self.page, "显示答案", self._reveal_review, primary=True).pack(pady=(8, 0))
        else:
            self._label(self.page, card.definition or "（暂无释义）", "body", THEME["ink"],
                        justify="left", wraplength=780).pack(pady=(14, 16), anchor="w")
            row = tk.Frame(self.page, bg=THEME["panel"])
            row.pack(pady=(6, 0))
            self._button(row, "忘记 / 不认识", lambda: self._rate_review("again")).pack(side="left", padx=6)
            self._button(row, "模糊", lambda: self._rate_review("hard")).pack(side="left", padx=6)
            self._button(row, "认识", lambda: self._rate_review("good"), primary=True).pack(side="left", padx=6)

        actions = tk.Frame(self.page, bg=THEME["panel"])
        actions.pack(fill="x", side="bottom")
        fav = self.repo.is_favorite(card.word_id)
        self._button(actions, "★ 已收藏" if fav else "☆ 收藏",
                     self._review_toggle_favorite).pack(side="left", padx=(0, 8))
        self._button(actions, "退出复习", self.show_home).pack(side="right")

    def _reveal_review(self):
        self.review_revealed = True
        self._render_review()

    def _rate_review(self, rating: str):
        if self.review_index >= len(self.review_cards):
            return
        card = self.review_cards[self.review_index]
        self.repo.review_word(card.word_id, self.review_book_id, rating)
        if rating == "again":
            self.repo.add_favorite(card.word_id)
        self.review_done_cards.append(card)
        self.review_index += 1
        self.review_revealed = False
        self._render_review()

    def _review_toggle_favorite(self):
        if self.review_index >= len(self.review_cards):
            return
        card = self.review_cards[self.review_index]
        self.repo.toggle_favorite(card.word_id)
        self._render_review()

    def _finish_review(self):
        cards = list(self.review_done_cards)
        if self.cfg.get("spell_after_review") and cards:
            self._start_spelling(cards, "review", self.review_book_id)
            return
        self.review_cards = []
        self.review_done_cards = []
        self._show_completion(
            "复习完成",
            [f"本轮复习了 {len(cards)} 个词。", "记住的词会隔更久再见。"],
        )

    # ------------------------------------------------------------------ spelling
    def _start_spelling(self, cards: list, context: str, book_id: int):
        self.spell_session = SpellingSession(cards)
        self.spell_context = context
        self.spell_book_id = book_id
        self.spell_submitted = False
        self._render_spelling()

    def _render_spelling(self):
        self._clear_page()
        s = self.spell_session
        if s is None or s.done:
            self._finish_spelling()
            return
        card = s.current
        title = "学习后拼写" if self.spell_context == "learn" else "复习后拼写"
        self._header(title, f"{s.index + 1}/{len(s.cards)}")
        self._label(self.page, card.definition or "（暂无释义）", "h2", THEME["ink"],
                    justify="left", wraplength=780).pack(pady=(16, 6), anchor="w")
        ipa = self._ipa_text(card)
        if ipa:
            self._label(self.page, ipa, "body", THEME["teal"]).pack(anchor="w")
        if not self.spell_submitted:
            self._label(self.page, "根据释义拼写单词：", "body", THEME["muted"]).pack(anchor="w", pady=(18, 6))
            self.spell_entry = tk.Entry(
                self.page, bg=THEME["panel2"], fg=THEME["ink"],
                insertbackground=THEME["ink"], relief="flat",
                font=self.fonts["h2"], width=30,
            )
            self.spell_entry.pack(anchor="w", ipady=8)
            self.spell_entry.bind("<Return>", lambda _e: self._submit_spelling())
            self.spell_entry.focus_set()
            self._button(self.page, "提交拼写", self._submit_spelling, primary=True).pack(pady=(14, 0))
        else:
            ok = s.last_result
            color = THEME["green"] if ok else THEME["red"]
            self._label(self.page, "拼写正确" if ok else "拼写错误",
                        "h2", color).pack(anchor="w", pady=(22, 6))
            self._label(self.page, f"正确答案：{card.display}", "h2", THEME["gold"]).pack(anchor="w")
            self._button(self.page, "继续", self._continue_spelling, primary=True).pack(pady=(18, 0))
        self._button(self.page, "退出拼写", self.show_home).pack(side="bottom", anchor="e")

    def _submit_spelling(self):
        if self.spell_submitted:
            return
        s = self.spell_session
        if s is None or s.done:
            return
        card = s.current
        ok = s.submit(self.spell_entry.get())
        self.repo.spelling_result(card.word_id, self.spell_book_id, ok)
        if not ok:
            self.repo.add_favorite(card.word_id)
        self.spell_submitted = True
        self._render_spelling()

    def _continue_spelling(self):
        s = self.spell_session
        if s is None:
            return
        s.next()
        self.spell_submitted = False
        if s.done:
            self._finish_spelling()
        else:
            self._render_spelling()

    def _finish_spelling(self):
        s = self.spell_session
        if s is None:
            return
        self._show_completion(
            "拼写测试完成",
            [f"正确 {s.correct} 个，错误 {s.wrong} 个。",
             "拼错的词会提前回到复习队列。"],
        )
        self.spell_session = None


def main():
    args = list(sys.argv[1:])
    action = "review" if "--review" in args else "show"
    instance = SingleInstance()
    if instance.already_running:
        write_pending_action(action)
        instance.close()
        return
    take_pending_action()  # 清掉上次异常退出留下的命令
    try:
        app = LexiconApp()
        if action == "review":
            app.after(250, app.start_review)
        app.after(1200, app._poll_pending_commands)
        app.mainloop()
    finally:
        instance.close()
