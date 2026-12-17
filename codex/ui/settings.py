"""Codex 统一设置中心：设置目标可选 Codex / 作业簿 / 单词簿。"""
from __future__ import annotations

import sys
import time
import datetime as dt
import copy
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox
from typing import TYPE_CHECKING, Callable

from .. import theme as theme_mod
from .. import updater
from ..config import save_config
from ..paths import BOOKS_DIR, ICON_ICO, config_path
from ..version import APP_NAME, APP_VERSION_DISPLAY

if TYPE_CHECKING:
    from ..app import CodexApp


C_BG = "#0b0a12"
C_PANEL = "#17121d"
C_PANEL_2 = "#21182b"
C_GOLD = "#e8c37c"
C_TEXT = "#f2e6d8"
C_MUTED = "#b7a9a5"
C_BORDER = "#3f3044"

UPDATE_CHANNEL_ORDER = ("auto", "github", "gitee")
UPDATE_CHANNEL_LABELS = {
    "auto": "自动（GitHub 优先，Gitee 备用）",
    "github": "仅 GitHub",
    "gitee": "仅 Gitee",
}

CODEX_BOOK_PALETTE = {
    "bg": "#0b0a12",
    "panel": "#17121d",
    "panel2": "#21182b",
    "input": "#2a2338",
    "text": "#f2e6d8",
    "muted": "#b7a9a5",
    "accent": "#b33e43",
    "accent_dark": "#8f3038",
    "gold": "#e8c37c",
    "ok": "#7ed6a5",
    "warn": "#f2a65a",
    "err": "#ff6b6b",
    "border": "#3f3044",
}

CODEX_LEXICON_THEME = {
    "navy": "#0b0a12",
    "topbar": "#17121d",
    "topbar_active": "#21182b",
    "panel": "#17121d",
    "panel2": "#21182b",
    "panel3": "#2a2338",
    "border": "#3f3044",
    "ink": "#f2e6d8",
    "muted": "#b7a9a5",
    "gold": "#e8c37c",
    "gold_bright": "#ffe39a",
    "gold_dim": "#9f824b",
    "teal": "#3c9896",
    "green": "#62b990",
    "red": "#c96060",
    "white": "#ffffff",
    "button": "#21182b",
    "button_active": "#4a3548",
}

TARGETS = (
    ("codex", "符卡 Codex"),
    ("homework", "符卡作业簿"),
    ("lexicon", "符卡单词簿"),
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


def _prepare_book_paths() -> None:
    """让 Codex 进程能按两册书自己的顶层包名导入设置面板。"""
    for name in ("homework", "lexicon"):
        path = BOOKS_DIR / name
        if path.is_dir() and str(path) not in sys.path:
            sys.path.insert(0, str(path))


class CodexSettingsPage(tk.Frame):
    """Codex 自己的设置页。"""

    def __init__(self, parent: tk.Misc, app: "CodexApp") -> None:
        super().__init__(parent, bg=C_BG)
        self._app = app
        self._ui_font = _pick_font(
            self, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._title_font = _pick_font(
            self, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei"), "Microsoft YaHei"
        )
        self._startup_button: tk.Button | None = None
        self._mini_button: tk.Button | None = None
        self._loading_draft = False
        self._draft = self._read_live_draft()
        self._baseline = copy.deepcopy(self._draft)
        self._build_scroll()
        self._build()
        self._bind_wheel_tree(self._inner)

    def _read_live_draft(self) -> dict:
        app = self._app
        def safe(fn, default):
            try:
                return fn()
            except Exception:
                return default
        channel = str(safe(lambda: app.update_setting("channel", "auto"), "auto") or "auto").lower()
        if channel not in UPDATE_CHANNEL_ORDER:
            channel = "auto"
        theme = str(safe(lambda: app.theme_mode(), theme_mod.MODE_FOLLOW) or theme_mod.MODE_FOLLOW)
        if theme not in theme_mod.THEME_MODES:
            theme = theme_mod.MODE_FOLLOW
        try:
            interval = max(1, min(720, int(safe(lambda: app.update_setting("interval_hours", 1), 1))))
        except Exception:
            interval = 1
        try:
            threads = max(1, min(32, int(safe(lambda: app.update_setting("max_threads", 8), 8))))
        except Exception:
            threads = 8
        try:
            until = max(0, int(safe(lambda: app.update_setting("snooze_until", 0), 0) or 0))
        except Exception:
            until = 0
        return {
            "startup": bool(safe(lambda: app.startup_enabled(), False)),
            "mini": bool(safe(lambda: app.mini_enabled(), True)),
            "worker": bool(safe(lambda: app.background_reminders_enabled(), False)),
            "theme": theme,
            "keep_homework": bool(safe(lambda: app.book_background_enabled("homework"), False)),
            "keep_lexicon": bool(safe(lambda: app.book_background_enabled("lexicon"), False)),
            "update_enabled": bool(safe(lambda: app.update_setting("enabled", True), True)),
            "update_notify": bool(safe(lambda: app.update_setting("notify_new_version", True), True)),
            "update_channel": channel,
            "update_interval": interval,
            "update_threads": threads,
            "update_snooze_until": until,
        }

    def is_dirty(self) -> bool:
        return self._draft != self._baseline

    def discard(self) -> None:
        self._draft = copy.deepcopy(self._baseline)
        self._refresh_draft_widgets()

    def _refresh_draft_widgets(self) -> None:
        self._loading_draft = True
        try:
            if self._startup_button is not None:
                self._style_toggle(self._startup_button, self._draft["startup"])
            if self._mini_button is not None:
                self._style_toggle(self._mini_button, self._draft["mini"])
            if getattr(self, "_worker_button", None) is not None:
                self._style_toggle(self._worker_button, self._draft["worker"])
            if getattr(self, "_theme_button", None) is not None:
                self._theme_button.configure(text=self._theme_label())
            if getattr(self, "_keep_homework_var", None) is not None:
                self._keep_homework_var.set(bool(self._draft.get("keep_homework", False)))
            if getattr(self, "_keep_lexicon_var", None) is not None:
                self._keep_lexicon_var.set(bool(self._draft.get("keep_lexicon", False)))
            if getattr(self, "_auto_update_button", None) is not None:
                self._style_toggle(self._auto_update_button, self._draft["update_enabled"])
            if getattr(self, "_update_notify_button", None) is not None:
                self._style_toggle(self._update_notify_button, self._draft["update_notify"])
            if getattr(self, "_update_channel_button", None) is not None:
                self._update_channel_button.configure(text=self._update_channel_label())
            if getattr(self, "_update_interval_var", None) is not None:
                self._update_interval_var.set(str(self._draft["update_interval"]))
            if getattr(self, "_update_threads_var", None) is not None:
                self._update_threads_var.set(str(self._draft["update_threads"]))
            if getattr(self, "_update_snooze_var", None) is not None:
                self._refresh_update_status()
            if getattr(self, "_draft_status_var", None) is not None:
                self._draft_status_var.set(
                    "卷宗上还有未记下的新规矩。" if self.is_dirty() else "卷宗与现行规矩一致。"
                )
        finally:
            self._loading_draft = False

    def save(self) -> bool:
        """Commit the drafted Codex settings to the live app (and HKCU Run)."""
        target = self._draft
        app = self._app
        try:
            if target["startup"] != self._baseline["startup"]:
                setter = getattr(app, "set_startup_enabled", None)
                if setter is not None:
                    ok, message = setter(bool(target["startup"]))
                    if not ok:
                        messagebox.showwarning(
                            "晨钟没有挂好",
                            f"无法更新开机自启登记：{message}\n\n卷宗尚未保存，请处理后再试。",
                            parent=self,
                        )
                        return False
            if target["mini"] != self._baseline["mini"]:
                app.set_mini_enabled(bool(target["mini"]))
            if target["worker"] != self._baseline["worker"]:
                app.set_background_reminders(bool(target["worker"]))
            if target["theme"] != self._baseline["theme"]:
                app.set_theme_mode(str(target["theme"]))
            if target["keep_homework"] != self._baseline["keep_homework"]:
                app.set_book_background("homework", bool(target["keep_homework"]))
            if target["keep_lexicon"] != self._baseline["keep_lexicon"]:
                app.set_book_background("lexicon", bool(target["keep_lexicon"]))
            section = app.config.setdefault("update", {})
            section["enabled"] = bool(target["update_enabled"])
            section["notify_new_version"] = bool(target["update_notify"])
            section["channel"] = str(target["update_channel"])
            section["interval_hours"] = int(target["update_interval"])
            section["max_threads"] = int(target["update_threads"])
            section["snooze_until"] = int(target["update_snooze_until"])
            save_config(app.config)
        except Exception as exc:
            messagebox.showerror(
                "卷宗没有合上", f"保存设置时遇到问题：{exc}", parent=self
            )
            return False
        self._baseline = copy.deepcopy(target)
        self._refresh_draft_widgets()
        messagebox.showinfo(
            "符卡 Codex · 卷宗已合上",
            "灵梦：新规矩已经记进卷宗，立刻生效。\n\n魔理沙：要退回旧规矩，得在记入前点「收回符纸」。",
            parent=self,
        )
        return True

    def _build_scroll(self) -> None:
        self._canvas = tk.Canvas(self, bg=C_BG, highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(
            self, orient="vertical", command=self._canvas.yview,
            bg=C_PANEL, troughcolor=C_BG, activebackground=C_PANEL_2,
            highlightthickness=0, bd=0, width=10,
        )
        self._canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._inner = tk.Frame(self._canvas, bg=C_BG)
        self._canvas_window = self._canvas.create_window(
            (0, 0), window=self._inner, anchor="nw"
        )
        self._inner.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")),
        )
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfigure(self._canvas_window, width=e.width),
        )
        self._canvas.bind("<MouseWheel>", self._on_wheel)

    def _bind_wheel_tree(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._on_wheel, add="+")
        for child in widget.winfo_children():
            self._bind_wheel_tree(child)

    def _on_wheel(self, event: tk.Event) -> None:
        try:
            self._canvas.yview_scroll(int(-event.delta / 120), "units")
        except tk.TclError:
            pass

    def _build(self) -> None:
        head = tk.Frame(self._inner, bg=C_BG)
        head.pack(fill="x", padx=28, pady=(22, 8))
        tk.Label(
            head, text="符卡 Codex", bg=C_BG, fg=C_GOLD,
            font=(self._title_font, 22, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            head, text="博丽神社的藏书阁 · 晨钟、小窗与文文的号外，都在这卷总账里定规矩。", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 10), anchor="w",
        ).pack(fill="x", pady=(3, 0))
        tk.Frame(self._inner, bg=C_BORDER, height=1).pack(fill="x", padx=28, pady=(10, 8))

        body = tk.Frame(self._inner, bg=C_BG)
        body.pack(fill="both", expand=True, padx=28, pady=(0, 16))

        tk.Label(
            body, text="晨钟与结界 · 启动与运行", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(4, 4))
        self._startup_button = self._toggle_card(
            body,
            "晨钟一响，书库自启",
            "登录 Windows 的晨钟响过，就让符卡 Codex 在托盘与小窗里候着，不惊动大厅，也不掀开启动画卷。",
            self._startup_enabled,
            self._toggle_startup,
            plain_hint="开机自启：登录后静默启动符卡 Codex，不弹大厅与启动画面。",
        )
        self._mini_button = self._toggle_card(
            body,
            "桌角的守书小窗",
            "大厅与两册书都藏起来时，桌角便亮起一枚 88×88 的小窗；可拖着走，把鼠标停上去，会展开通往书库的胶囊。",
            self._mini_enabled,
            self._toggle_mini,
            plain_hint="桌面小窗：书库无人露面时显示，可拖动并悬停展开胶囊。",
        )
        self._worker_button = self._toggle_card(
            body,
            "书页间的温书铃",
            "只在亲手开启后，才让单词簿的式神在后台替你记着复习的时辰；默认关闭，不会在还没翻开单词簿时就多出一个后台进程。若单词簿已经露面，温书铃便交回给它，不催两遍。",
            self._worker_enabled,
            self._toggle_worker,
            plain_hint="后台单词簿提醒：默认关闭。开启后 Codex 常驻时会启动 SpellCardLexicon.exe --reminder-worker 后台提醒进程（任务管理器里可能显示为「符卡单词簿」）；那是提醒 worker，不是打开了单词簿界面。需点「记入卷宗」才会启动，可随时关闭。",
        )
        self._theme_button = self._theme_card(body)

        tk.Label(
            body, text="书页归架 · 返回书库后的去留", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(18, 4))
        self._book_background_card(body)

        tk.Label(
            body, text="文文的号外 · 统一更新", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(18, 4))
        update_card = tk.Frame(
            body, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        update_card.pack(fill="x", pady=6)
        update_text = tk.Frame(update_card, bg=C_PANEL)
        update_text.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        tk.Label(
            update_text, text="文文的外界号外", bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 12, "bold"), anchor="w",
        ).pack(fill="x")
        current = f"当前刊号：符卡 Codex {APP_VERSION_DISPLAY}"
        tk.Label(
            update_text, text=current, bg=C_PANEL, fg=C_TEXT,
            font=(self._ui_font, 9), anchor="w",
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            update_text,
            text="两册书不再各自出门打听；文文一次把整套新刊搬回书库，省得新旧装订打架。",
            bg=C_PANEL, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
            wraplength=700, justify="left",
        ).pack(fill="x", pady=(2, 0))
        tk.Label(
            update_text, text="小笺 · 统一更新：由 Codex 一次检查、下载并安装整套版本。",
            bg=C_PANEL, fg="#8d8185", font=(self._ui_font, 8), anchor="w",
            wraplength=700, justify="left",
        ).pack(fill="x", pady=(2, 0))
        tk.Button(
            update_card, text="请文文打听（检查更新）", command=self._app.open_update_window,
            bg=C_PANEL_2, fg=C_GOLD, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=14, pady=6, cursor="hand2", font=(self._ui_font, 10),
        ).pack(side="right", padx=16)

        self._auto_update_button = self._toggle_card(
            body,
            "定时差文文打听新号外",
            "香油钱规矩：默认每 1 小时请文文去打听一次；先问外界的 GitHub，若路远或闭门，再问人间之里的 Gitee。封笔时只听手动使唤。",
            self._auto_update_enabled,
            self._toggle_auto_update,
            plain_hint="自动检查更新：默认开启、默认每 1 小时；自动渠道先 GitHub，失败或超时后切 Gitee。",
        )
        self._update_notify_button = self._toggle_card(
            body,
            "新刊叩窗",
            "文文打听到更新的刊号，便让托盘里的守书灵轻轻叩窗报信，并展开号外房；同一刊只来敲一次门，不扰人清梦。",
            self._update_notify_enabled,
            self._toggle_update_notify,
            plain_hint="新版本通知：发现新版本时发送系统托盘通知并打开统一更新窗口，同一版本只主动提醒一次。",
        )
        self._update_options_card(body)

        tk.Label(
            body, text="神社的题签 · 关于与资料", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(18, 4))
        about_card = tk.Frame(
            body, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        about_card.pack(fill="x", pady=6)
        about_text = tk.Frame(about_card, bg=C_PANEL)
        about_text.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        tk.Label(
            about_text, text="缘起与题签", bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            about_text, text="翻看符卡 Codex 的来历、同行者的名字、一路上收到的香火，以及授权与素材的旧约。",
            bg=C_PANEL, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
            wraplength=700, justify="left",
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            about_text, text="小笺 · 关于符卡 Codex：版本 2.0、关于程序 / 关于作者 / 感谢同行、授权与素材说明。",
            bg=C_PANEL, fg="#8d8185", font=(self._ui_font, 8), anchor="w",
            wraplength=700, justify="left",
        ).pack(fill="x", pady=(2, 0))
        tk.Button(
            about_card, text="翻开题签（关于）", command=self._open_about,
            bg=C_PANEL_2, fg=C_TEXT, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=14, pady=6, cursor="hand2", font=(self._ui_font, 10),
        ).pack(side="right", padx=16)

        tk.Label(
            body,
            text=("要改两册书自己的规矩（API、模型、提醒、外观等），请把上方的"
                  "「设置目标程序」拨到那册书。若它正在运行，最好先合上那本书，"
                  "免得上一个卷宗盖住新墨迹。"),
            bg=C_BG, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
            justify="left", wraplength=980,
        ).pack(fill="x", pady=(18, 6))
        tk.Label(
            body, text=f"Codex 配置：{config_path()}", bg=C_BG, fg="#8d8185",
            font=(self._ui_font, 8), anchor="w", justify="left", wraplength=980,
        ).pack(fill="x")

        tk.Frame(self._inner, bg=C_BORDER, height=1).pack(fill="x", padx=28, pady=(10, 8))
        foot = tk.Frame(self._inner, bg=C_BG)
        foot.pack(fill="x", padx=28, pady=(0, 18))
        self._draft_status_var = tk.StringVar(value="卷宗与现行规矩一致。")
        tk.Label(
            foot, textvariable=self._draft_status_var, bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9), anchor="w",
        ).pack(side="left")
        tk.Button(
            foot, text="记入卷宗", command=self.save,
            bg=C_GOLD, fg="#2a1d13", activebackground="#ffe3a1",
            activeforeground="#1a120d", relief="flat", bd=0,
            padx=16, pady=7, cursor="hand2", font=(self._ui_font, 10, "bold"),
        ).pack(side="right")
        tk.Button(
            foot, text="收回符纸", command=self.discard,
            bg=C_PANEL_2, fg=C_GOLD, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=16, pady=7, cursor="hand2", font=(self._ui_font, 10),
        ).pack(side="right", padx=(0, 8))

    def _toggle_card(
        self,
        parent: tk.Misc,
        title: str,
        description: str,
        getter: Callable[[], bool],
        command: Callable[[], None],
        plain_hint: str = "",
    ) -> tk.Button:
        card = tk.Frame(
            parent, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        card.pack(fill="x", pady=6)
        text = tk.Frame(card, bg=C_PANEL)
        text.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        tk.Label(
            text, text=title, bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            text, text=description, bg=C_PANEL, fg=C_MUTED,
            font=(self._ui_font, 9), anchor="w", justify="left", wraplength=730,
        ).pack(fill="x", pady=(4, 0))
        if plain_hint:
            tk.Label(
                text, text=f"小笺 · {plain_hint}", bg=C_PANEL, fg="#8d8185",
                font=(self._ui_font, 8), anchor="w", justify="left", wraplength=730,
            ).pack(fill="x", pady=(2, 0))
        button = tk.Button(
            card, text="", command=command, relief="flat", bd=0,
            highlightthickness=1, highlightbackground=C_BORDER,
            padx=14, pady=6, cursor="hand2", font=(self._ui_font, 10),
        )
        button.pack(side="right", padx=16)
        self._style_toggle(button, bool(getter()))
        return button

    def _book_background_card(self, parent: tk.Misc) -> None:
        card = tk.Frame(
            parent, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        card.pack(fill="x", pady=6)
        text = tk.Frame(card, bg=C_PANEL)
        text.pack(fill="x", padx=18, pady=14)
        tk.Label(
            text, text="返回大厅后，哪册书可以留在后台？", bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            text,
            text=("默认两册都不勾选：从书里点「返回符卡 Codex」，或从托盘 / 小窗回到书库时，"
                  "正在看的书会保存并正常退出，不再悄悄留在后台，下次翻开时重新启动。"
                  "勾选某一册后，它才会在返回大厅后继续留在后台待命；两册可以分别选择。"),
            bg=C_PANEL, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
            justify="left", wraplength=730,
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            text,
            text=("小笺 · 返回后台：仅控制点「返回符卡 Codex」或回到大厅时是否保留该书进程；"
                  "不影响「退出当前书」和退出 Codex。两册独立勾选，默认都不勾选。"),
            bg=C_PANEL, fg="#8d8185", font=(self._ui_font, 8), anchor="w",
            justify="left", wraplength=730,
        ).pack(fill="x", pady=(2, 0))
        checks = tk.Frame(text, bg=C_PANEL)
        checks.pack(fill="x", pady=(8, 0))
        self._keep_homework_var = tk.BooleanVar(
            master=self, value=bool(self._draft.get("keep_homework", False))
        )
        self._keep_lexicon_var = tk.BooleanVar(
            master=self, value=bool(self._draft.get("keep_lexicon", False))
        )
        for label, var, book_id in (
            ("符卡作业簿：允许留在后台（返回大厅后进程继续运行）", self._keep_homework_var, "homework"),
            ("符卡单词簿：允许留在后台（返回大厅后进程继续运行）", self._keep_lexicon_var, "lexicon"),
        ):
            tk.Checkbutton(
                checks, text=label, variable=var, command=lambda bid=book_id: self._toggle_keep_background(bid),
                bg=C_PANEL, fg=C_TEXT, activebackground=C_PANEL, activeforeground=C_GOLD,
                selectcolor="#3a2a3f", highlightthickness=0, bd=0, padx=0, pady=4,
                anchor="w", justify="left", font=(self._ui_font, 10), cursor="hand2",
                takefocus=True,
            ).pack(fill="x")

    def _theme_card(self, parent: tk.Misc) -> tk.Button:
        card = tk.Frame(
            parent, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        card.pack(fill="x", pady=6)
        text = tk.Frame(card, bg=C_PANEL)
        text.pack(side="left", fill="x", expand=True, padx=18, pady=14)
        tk.Label(
            text, text="博丽绘卷 · 大厅主题", bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 12, "bold"), anchor="w",
        ).pack(fill="x")
        tk.Label(
            text,
            text="让书库随符卡作业簿换天色，还是偏爱墨黑金线的经典、跟着时辰昼夜流转的晨午宵？",
            bg=C_PANEL, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
            justify="left", wraplength=730,
        ).pack(fill="x", pady=(4, 0))
        tk.Label(
            text, text="小笺 · 大厅主题：跟随作业簿 / 经典 / 晨午宵；晨午宵按时段自动换色。",
            bg=C_PANEL, fg="#8d8185", font=(self._ui_font, 8), anchor="w",
            justify="left", wraplength=730,
        ).pack(fill="x", pady=(2, 0))
        button = tk.Button(
            card, text=self._theme_label(), command=self._cycle_theme,
            bg=C_PANEL_2, fg=C_GOLD, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            highlightthickness=1, highlightbackground=C_BORDER,
            padx=14, pady=6, cursor="hand2", font=(self._ui_font, 10),
        )
        button.pack(side="right", padx=16)
        return button

    def _update_safe_int(self, key: str, default: int, low: int, high: int) -> int:
        try:
            return max(low, min(high, int(self._app.update_setting(key, default))))
        except Exception:
            return default

    def _update_small_button(self, parent: tk.Misc, text: str, command) -> tk.Button:
        return tk.Button(
            parent, text=text, command=command, bg=C_PANEL_2, fg=C_TEXT,
            activebackground="#3a2a1f", activeforeground=C_GOLD, relief="flat",
            bd=0, highlightthickness=1, highlightbackground=C_BORDER,
            padx=10, pady=4, cursor="hand2", font=(self._ui_font, 9),
        )

    def _update_options_card(self, parent: tk.Misc) -> None:
        card = tk.Frame(
            parent, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1,
        )
        card.pack(fill="x", pady=6)
        inner = tk.Frame(card, bg=C_PANEL)
        inner.pack(fill="x", padx=18, pady=10)

        def row(title: str, hint: str = "") -> tk.Frame:
            frame = tk.Frame(inner, bg=C_PANEL)
            frame.pack(fill="x", pady=4)
            tk.Label(
                frame, text=title, width=13, anchor="w", bg=C_PANEL, fg=C_GOLD,
                font=(self._ui_font, 10, "bold"),
            ).pack(side="left")
            if hint:
                tk.Label(
                    frame, text=hint, bg=C_PANEL, fg=C_MUTED,
                    font=(self._ui_font, 9), anchor="e",
                ).pack(side="right", padx=(8, 0))
            return frame

        channel_row = row("报信路线", "检查渠道 · 自动先 GitHub，失败再 Gitee")
        self._update_channel_button = tk.Button(
            channel_row, text=self._update_channel_label(),
            command=self._cycle_update_channel, bg=C_PANEL_2, fg=C_GOLD,
            activebackground="#3a2a1f", activeforeground=C_GOLD, relief="flat",
            bd=0, highlightthickness=1, highlightbackground=C_BORDER,
            padx=12, pady=4, cursor="hand2", font=(self._ui_font, 10),
        )
        self._update_channel_button.pack(side="left")

        interval_row = row("打听时辰")
        self._update_interval_var = tk.StringVar(
            value=str(self._draft.get("update_interval", 1))
        )
        self._update_interval_spin = tk.Spinbox(
            interval_row, from_=1, to=720, increment=1, width=6,
            textvariable=self._update_interval_var, command=self._save_update_interval,
            bg=C_PANEL_2, fg=C_TEXT, buttonbackground=C_PANEL_2, relief="flat",
            bd=0, highlightthickness=1, highlightbackground=C_BORDER,
            insertbackground=C_GOLD, justify="center", font=(self._ui_font, 10),
        )
        self._update_interval_spin.pack(side="left")
        self._update_interval_spin.bind("<FocusOut>", self._save_update_interval)
        self._update_interval_spin.bind("<Return>", self._save_update_interval)
        tk.Label(
            interval_row, text="小时（检查间隔，默认 1；1–720）", bg=C_PANEL, fg=C_MUTED,
            font=(self._ui_font, 9),
        ).pack(side="left", padx=(8, 0))

        thread_row = row("搬运式神", "下载线程数 · 真实并发 Range 分片，1–32")
        self._update_threads_var = tk.StringVar(
            value=str(self._draft.get("update_threads", 8))
        )
        self._update_threads_spin = tk.Spinbox(
            thread_row, from_=1, to=32, increment=1, width=6,
            textvariable=self._update_threads_var, command=self._save_update_threads,
            bg=C_PANEL_2, fg=C_TEXT, buttonbackground=C_PANEL_2, relief="flat",
            bd=0, highlightthickness=1, highlightbackground=C_BORDER,
            insertbackground=C_GOLD, justify="center", font=(self._ui_font, 10),
        )
        self._update_threads_spin.pack(side="left")
        self._update_threads_spin.bind("<FocusOut>", self._save_update_threads)
        self._update_threads_spin.bind("<Return>", self._save_update_threads)
        tk.Label(
            thread_row, text="个线程（服务器不支持 Range 时自动降为 1）",
            bg=C_PANEL, fg=C_MUTED, font=(self._ui_font, 9),
        ).pack(side="left", padx=(8, 0))

        snooze_row = row("封笔静默", "暂停自动检查 · 只停自动，手动仍可检查")
        self._update_snooze_var = tk.StringVar(value="")
        tk.Label(
            snooze_row, textvariable=self._update_snooze_var, bg=C_PANEL,
            fg=C_TEXT, font=(self._ui_font, 9),
        ).pack(side="left")
        self._update_small_button(
            snooze_row, "封笔 3 日", lambda: self._snooze_update_days(3)
        ).pack(side="left", padx=(8, 0))
        self._update_small_button(
            snooze_row, "封笔 7 日", lambda: self._snooze_update_days(7)
        ).pack(side="left", padx=(5, 0))
        self._update_small_button(
            snooze_row, "解封开笔", lambda: self._snooze_update_days(0)
        ).pack(side="left", padx=(5, 0))

        last_row = row("上次打听", "上次检查状态")
        self._update_last_var = tk.StringVar(value="")
        tk.Label(
            last_row, textvariable=self._update_last_var, bg=C_PANEL, fg=C_MUTED,
            font=(self._ui_font, 9),
        ).pack(side="left")
        self._refresh_update_status()

    def _refresh_update_status(self) -> None:
        try:
            until = int(self._draft.get("update_snooze_until", 0) or 0)
            if until > time.time():
                when = dt.datetime.fromtimestamp(until)
                days = max(1, int((until - time.time() + 86399) // 86400))
                self._update_snooze_var.set(
                    f"封笔到 {when.month} 月 {when.day} 日（还剩约 {days} 天）"
                )
            else:
                self._update_snooze_var.set("未封笔（自动打听照常）")
            last = int(self._app.update_setting("last_check", 0) or 0)
            if last > 0:
                text = "上次打听：" + dt.datetime.fromtimestamp(last).strftime("%Y-%m-%d %H:%M")
                latest = str(self._app.update_setting("last_version", "") or "").strip()
                if latest:
                    text += f" · 最新版本 v{latest}"
                self._update_last_var.set(text)
            else:
                self._update_last_var.set("上次打听：尚未打听")
        except Exception:
            pass

    def _auto_update_enabled(self) -> bool:
        try:
            return bool(self._draft["update_enabled"])
        except Exception:
            return True

    def _update_notify_enabled(self) -> bool:
        try:
            return bool(self._draft["update_notify"])
        except Exception:
            return True

    def _update_channel_label(self) -> str:
        try:
            value = str(self._draft["update_channel"] or "auto").lower()
        except Exception:
            value = "auto"
        return UPDATE_CHANNEL_LABELS.get(value, UPDATE_CHANNEL_LABELS["auto"])

    def _toggle_auto_update(self) -> None:
        self._draft["update_enabled"] = not self._auto_update_enabled()
        self._refresh_draft_widgets()

    def _toggle_update_notify(self) -> None:
        self._draft["update_notify"] = not self._update_notify_enabled()
        self._refresh_draft_widgets()

    def _cycle_update_channel(self) -> None:
        try:
            current = str(self._draft["update_channel"] or "auto").lower()
        except Exception:
            current = "auto"
        if current not in UPDATE_CHANNEL_ORDER:
            current = "auto"
        nxt = UPDATE_CHANNEL_ORDER[
            (UPDATE_CHANNEL_ORDER.index(current) + 1) % len(UPDATE_CHANNEL_ORDER)
        ]
        self._draft["update_channel"] = nxt
        self._refresh_draft_widgets()

    def _save_update_interval(self, _event=None) -> None:
        try:
            value = max(1, min(720, int(str(self._update_interval_var.get()).strip())))
        except Exception:
            value = int(self._draft.get("update_interval", 1))
        self._update_interval_var.set(str(value))
        self._draft["update_interval"] = value
        self._refresh_draft_widgets()

    def _save_update_threads(self, _event=None) -> None:
        try:
            value = max(1, min(32, int(str(self._update_threads_var.get()).strip())))
        except Exception:
            value = int(self._draft.get("update_threads", 8))
        self._update_threads_var.set(str(value))
        self._draft["update_threads"] = value
        self._refresh_draft_widgets()

    def _snooze_update_days(self, days: int) -> None:
        self._draft["update_snooze_until"] = (
            0 if int(days) <= 0 else updater.snooze_until(int(days))
        )
        self._refresh_draft_widgets()

    def _style_toggle(self, button: tk.Button, enabled: bool) -> None:
        button.configure(
            text="已开启" if enabled else "未开启",
            bg=C_PANEL_2 if enabled else C_BG,
            fg=C_GOLD if enabled else C_MUTED,
            activebackground="#3a2a1f" if enabled else C_PANEL_2,
            activeforeground=C_GOLD if enabled else C_TEXT,
        )

    # -------------------------------------------------------------- Codex state
    def _startup_enabled(self) -> bool:
        try:
            return bool(self._draft["startup"])
        except Exception:
            return False

    def _mini_enabled(self) -> bool:
        try:
            return bool(self._draft["mini"])
        except Exception:
            return True

    def _worker_enabled(self) -> bool:
        try:
            return bool(self._draft["worker"])
        except Exception:
            return False

    def _theme_label(self) -> str:
        try:
            return theme_mod.THEME_LABELS.get(
                self._draft["theme"], theme_mod.THEME_LABELS[theme_mod.MODE_FOLLOW]
            )
        except Exception:
            return theme_mod.THEME_LABELS[theme_mod.MODE_FOLLOW]

    def _toggle_startup(self) -> None:
        self._draft["startup"] = not self._startup_enabled()
        self._refresh_draft_widgets()

    def _toggle_mini(self) -> None:
        self._draft["mini"] = not self._mini_enabled()
        self._refresh_draft_widgets()

    def _toggle_worker(self) -> None:
        self._draft["worker"] = not self._worker_enabled()
        self._refresh_draft_widgets()

    def _toggle_keep_background(self, book_id: str) -> None:
        if book_id == "homework" and getattr(self, "_keep_homework_var", None) is not None:
            self._draft["keep_homework"] = bool(self._keep_homework_var.get())
        elif book_id == "lexicon" and getattr(self, "_keep_lexicon_var", None) is not None:
            self._draft["keep_lexicon"] = bool(self._keep_lexicon_var.get())
        self._refresh_draft_widgets()

    def _cycle_theme(self) -> None:
        order = theme_mod.THEME_MODES
        try:
            current = self._draft["theme"]
        except Exception:
            current = theme_mod.MODE_FOLLOW
        try:
            index = order.index(current)
        except ValueError:
            index = 0
        self._draft["theme"] = order[(index + 1) % len(order)]
        self._refresh_draft_widgets()

    def _open_about(self) -> None:
        self._app.open_about_from_settings()


class SettingsWindow(tk.Toplevel):
    """统一设置窗口；两册书的设置面板按需创建并缓存。"""

    def __init__(
        self,
        parent: tk.Misc,
        app: "CodexApp",
        on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._on_close = on_close
        self._panels: dict[str, tk.Frame] = {}
        self._target_buttons: dict[str, tk.Button] = {}
        self._target = ""
        self._destroyed = False
        self._closing = False
        self._ui_font = _pick_font(
            self, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._title_font = _pick_font(
            self, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei"), "Microsoft YaHei"
        )
        self.withdraw()
        self.title(f"设置 · {APP_NAME}")
        self.configure(bg=C_BG)
        try:
            self.iconbitmap(default=str(ICON_ICO))
        except tk.TclError:
            pass
        self.resizable(True, True)
        self.minsize(980, 640)
        if bool(parent.winfo_viewable()):
            try:
                self.transient(parent.winfo_toplevel())
            except tk.TclError:
                pass
        self._build_chrome()
        self._notice = tk.Label(
            self, text="", bg=C_BG, fg=C_MUTED, font=(self._ui_font, 9),
            anchor="w", justify="left",
        )
        self._notice.pack(fill="x", padx=28, pady=(0, 4))
        self._content = tk.Frame(self, bg=C_BG)
        self._content.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self._request_close)
        self.bind("<Escape>", lambda _e: self._request_close())
        self._center()
        self._select("codex")
        self.deiconify()
        try:
            self.lift()
            self.focus_set()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ chrome
    def _center(self) -> None:
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(1220, max(980, sw - 100))
        h = min(840, max(640, sh - 120))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _build_chrome(self) -> None:
        header = tk.Frame(self, bg=C_BG)
        header.pack(fill="x", padx=28, pady=(18, 4))
        tk.Label(
            header, text="设置", bg=C_BG, fg=C_GOLD,
            font=(self._title_font, 24, "bold"), anchor="w",
        ).pack(side="left")
        tk.Label(
            header, text="博丽书库 · 统一卷宗（符卡 Codex 设置中心）", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 10), anchor="w",
        ).pack(side="left", padx=(14, 0), pady=(8, 0))
        bar = tk.Frame(self, bg=C_PANEL)
        bar.pack(fill="x", padx=28, pady=(10, 8))
        tk.Label(
            bar, text="设置目标程序", bg=C_PANEL, fg=C_MUTED,
            font=(self._ui_font, 10), padx=14, pady=10,
        ).pack(side="left")
        for key, label in TARGETS:
            button = tk.Button(
                bar, text=label, command=lambda target=key: self._select(target),
                relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
                font=(self._ui_font, 10),
            )
            button.pack(side="left", padx=3, pady=6)
            self._target_buttons[key] = button
        self._refresh_target_buttons()

    def _refresh_target_buttons(self) -> None:
        for key, button in self._target_buttons.items():
            active = key == self._target
            button.configure(
                bg=C_PANEL_2 if active else C_PANEL,
                fg=C_GOLD if active else C_MUTED,
                activebackground="#3a2a1f" if active else C_PANEL_2,
                activeforeground=C_GOLD if active else C_TEXT,
            )

    # ------------------------------------------------------------------ panels
    def _select(self, target: str) -> None:
        if target == self._target:
            return
        current = self._panels.get(self._target)
        if current is not None:
            current.pack_forget()
        panel = self._panels.get(target)
        if panel is None:
            try:
                panel = self._build_panel(target)
            except Exception as exc:
                panel = self._error_panel(target, exc)
            self._panels[target] = panel
        self._target = target
        panel.pack(fill="both", expand=True)
        self._refresh_target_buttons()
        self._update_notice()

    def _build_panel(self, target: str) -> tk.Frame:
        if target == "codex":
            return CodexSettingsPage(self._content, self._app)
        if target == "homework":
            return self._build_homework_panel()
        if target == "lexicon":
            return self._build_lexicon_panel()
        raise ValueError(f"未知设置目标：{target}")

    def _build_homework_panel(self) -> tk.Frame:
        _prepare_book_paths()
        from modules.settings_panel import ModuleSettingsContext, SettingsPanel

        context = ModuleSettingsContext(
            self,
            palette=CODEX_BOOK_PALETTE,
            on_save=lambda _values: None,
        )
        return SettingsPanel(
            self._content,
            context,
            palette=CODEX_BOOK_PALETTE,
            fonts={
                "ui": self._ui_font,
                "title": self._title_font,
                "jp": "Yu Gothic UI",
                "mono": ("Consolas", 11),
            },
            on_cancel=self._request_close,
        )

    def _build_lexicon_panel(self) -> tk.Frame:
        _prepare_book_paths()
        from lexicon import config as lex_config
        from lexicon.ui.settings_panel import LexiconSettingsPanel

        config = lex_config.load_config()
        return LexiconSettingsPanel(
            self._content,
            config,
            save_config=lex_config.save_config,
            theme=CODEX_LEXICON_THEME,
            show_header=True,
            dialog_parent=self,
            on_saved=lambda _cfg: None,
            combobox_style="Codex.TCombobox",
        )

    def _error_panel(self, target: str, exc: Exception) -> tk.Frame:
        frame = tk.Frame(self._content, bg=C_BG)
        title = dict(TARGETS).get(target, target)
        tk.Label(
            frame, text=f"{title} 设置面板加载失败", bg=C_BG, fg=C_GOLD,
            font=(self._ui_font, 14, "bold"),
        ).pack(pady=(60, 8))
        tk.Label(
            frame, text=str(exc), bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 10), wraplength=900, justify="left",
        ).pack(padx=30)
        return frame

    def _update_notice(self) -> None:
        if not hasattr(self, "_notice"):
            return
        text = ""
        if self._target in ("homework", "lexicon"):
            title = dict(TARGETS).get(self._target, self._target)
            try:
                running = self._app.books.is_running(self._target)
            except Exception:
                running = False
            if running:
                text = (
                    f"{title}正在运行：在 Codex 中保存的改动可能被运行中的书覆盖；"
                    "建议先退出那册书，再修改这里的设置。"
                )
        self._notice.configure(text=text)

    # ------------------------------------------------------------------ closing
    def _dirty_panels(self) -> list[tuple[str, tk.Misc]]:
        dirty: list[tuple[str, tk.Misc]] = []
        for target, panel in self._panels.items():
            checker = getattr(panel, "is_dirty", None)
            if checker is None:
                continue
            try:
                if checker():
                    dirty.append((target, panel))
            except Exception:
                continue
        return dirty

    def _request_close(self) -> None:
        if self._closing or self._destroyed:
            return
        dirty = self._dirty_panels()
        if dirty:
            answer = messagebox.askyesnocancel(
                "尚未保存",
                "卷宗上还有尚未记下的新规矩。是否先保存再合上？\n\n"
                "「是」记入卷宗并生效；「否」收回符纸，恢复修改前的设置；「取消」继续查看。",
                parent=self,
            )
            if answer is None:
                return
            if answer:
                for target, panel in dirty:
                    saver = getattr(panel, "save", None) or getattr(panel, "save_settings", None)
                    if saver is None:
                        continue
                    try:
                        if not saver():
                            return
                    except Exception:
                        return
        self._closing = True
        self.destroy()

    def _shutdown_panels(self) -> None:
        for panel in list(self._panels.values()):
            shutdown = getattr(panel, "shutdown", None)
            if shutdown is not None:
                try:
                    shutdown()
                except Exception:
                    pass
            try:
                panel.destroy()
            except tk.TclError:
                pass
        self._panels.clear()

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self._shutdown_panels()
        try:
            super().destroy()
        except tk.TclError:
            pass
        if self._on_close is not None:
            callback = self._on_close
            self._on_close = None
            try:
                callback()
            except Exception:
                pass
