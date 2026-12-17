# -*- coding: utf-8 -*-
"""可复用的符卡单词簿「设置」面板。

这个模块把 LexiconApp 的设置页抽成一个独立的 Tk Frame，使符卡秘典（Codex）
设置中心可以嵌入同一套设置界面，而不需要创建整个 LexiconApp。

导入本模块不会创建 Tk 窗口、读写配置或发送通知；所有界面和配置访问都发生在
实例化或调用方法时。

公开 API
--------
``LexiconSettingsPanel(parent, cfg, *, save_config=None, theme=None, fonts=None,
show_header=True, dialog_parent=None, title=None, config_dir=None, on_saved=None,
combobox_style="Lex.TCombobox", **kwargs)``
    创建一个设置面板（``tk.Frame`` 子类）。构造后由调用方决定 pack/grid。

    parent
        父 Tk 控件。
    cfg
        设置字典（通常是 ``lexicon.config.load_config()`` 的结果）。保存时原地更新。
    save_config
        保存回调，签名为 ``callable(cfg) -> None``；默认
        ``lexicon.config.save_config``。
    theme
        可选的颜色覆盖字典；未提供的键使用 ``DEFAULT_THEME``。
    fonts
        可选的字体字典覆盖；键为 ``body``、``body_bold``、``small``、
        ``small_bold``、``h1``。未提供的键由当前系统字体自动解析。
    show_header
        是否在面板内部绘制「设置 / 设置会被记住」标题行。默认 True；
        LexiconApp 自己绘制标题，因此传入 False。
    dialog_parent
        messagebox 的父窗口；默认使用面板所在的顶层窗口。
    title
        messagebox 标题；默认 ``符卡单词簿``。
    config_dir
        说明文字里显示的配置目录；默认 ``progress_path().parent``。
    on_saved
        保存成功后的可选回调，签名为 ``callable(cfg) -> None``。
    combobox_style
        ttk.Combobox 使用的样式名，默认 ``Lex.TCombobox``；面板会按主题配置它。
    **kwargs
        其余参数传给 ``tk.Frame``（例如 ``width`` / ``height``）。``bg`` 会作为
        ``theme["panel"]`` 的颜色覆盖。

公开属性与方法
--------------
- ``cfg``：设置字典的引用。
- ``var_group`` / ``var_detail`` / ``var_review_limit`` / ``var_spell_learn`` /
  ``var_spell_review`` / ``var_reminders`` / ``var_reminder_time`` /
  ``var_toast_sound`` / ``var_danmaku``：各控件的 Tk 变量。
- ``save_settings() -> bool``：把界面值写入 ``cfg`` 并调用 ``save_config``。
- ``test_notification() -> bool``：发送测试通知（沿用 lexicon.sound /
  lexicon.notifications）。
- ``fonts``、``theme``：本面板实际使用的字体与颜色。

嵌入示例（Codex 需先把 ``books/lexicon`` 加入 ``sys.path``）::

    from lexicon.ui.settings_panel import LexiconSettingsPanel

    panel = LexiconSettingsPanel(
        parent_frame,
        cfg=cfg,
        save_config=my_save_config,
        show_header=True,
    )
    panel.pack(fill="both", expand=True)
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk
from typing import Callable

from .. import notifications, sound
from .. import config as lexicon_config

__all__ = ["LexiconSettingsPanel", "DEFAULT_THEME", "resolve_fonts"]


# 与 lexicon.ui.app.THEME 保持一致的默认配色；调用方可通过 theme 覆盖。
DEFAULT_THEME = {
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


def resolve_fonts(widget, overrides: dict | None = None) -> dict:
    """解析面板所需字体；``overrides`` 中的键会覆盖自动解析结果。"""
    try:
        families = set(tkfont.families(widget))
    except tk.TclError:
        families = set()

    def pick(candidates, fallback):
        for candidate in candidates:
            if candidate in families:
                return candidate
        return fallback

    body = pick(
        ["Microsoft YaHei UI", "Microsoft YaHei", "SimHei", "Arial"],
        "Arial",
    )
    title = pick(
        ["KaiTi", "STKaiti", "FangSong", "Microsoft YaHei UI"],
        body,
    )
    fonts = {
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
    if overrides:
        fonts.update(overrides)
    return fonts


class LexiconSettingsPanel(tk.Frame):
    """符卡单词簿设置页的可复用 Tk Frame。"""

    def __init__(
        self,
        parent,
        cfg: dict,
        *,
        save_config: Callable[[dict], None] | None = None,
        theme: dict | None = None,
        fonts: dict | None = None,
        show_header: bool = True,
        dialog_parent=None,
        title: str | None = None,
        config_dir=None,
        on_saved: Callable[[dict], None] | None = None,
        combobox_style: str = "Lex.TCombobox",
        **kwargs,
    ):
        self._theme = dict(DEFAULT_THEME)
        if theme:
            self._theme.update(theme)
        # 允许用 tk.Frame 常见的 bg= 覆盖面板底色，保持内部控件同色。
        requested_bg = kwargs.pop("bg", None)
        if requested_bg:
            self._theme["panel"] = requested_bg

        super().__init__(parent, bg=self._theme["panel"], **kwargs)

        self.cfg = cfg if cfg is not None else {}
        self._save_config = save_config or lexicon_config.save_config
        self._on_saved = on_saved
        self._title = title or lexicon_config.APP_TITLE
        self._dialog_parent = (
            dialog_parent if dialog_parent is not None else self.winfo_toplevel()
        )
        self._config_dir = (
            config_dir if config_dir is not None
            else lexicon_config.progress_path().parent
        )
        self._combobox_style = combobox_style
        self.theme = self._theme
        self.fonts = resolve_fonts(self, fonts)

        self._init_vars()
        self._initial_vars = self._snapshot_vars()
        self._configure_styles()
        self._build(show_header)

    def _snapshot_vars(self) -> tuple:
        return (
            str(self.var_group.get()),
            str(self.var_detail.get()),
            str(self.var_review_limit.get()),
            bool(self.var_spell_learn.get()),
            bool(self.var_spell_review.get()),
            bool(self.var_reminders.get()),
            str(self.var_reminder_time.get()),
            str(self.var_toast_sound.get()),
            bool(self.var_danmaku.get()),
        )

    def is_dirty(self) -> bool:
        """界面值是否与上次加载/保存时不同。"""
        return self._snapshot_vars() != self._initial_vars

    # ------------------------------------------------------------------ setup
    def _init_vars(self):
        cfg = self.cfg
        self.var_group = tk.StringVar(
            self, value=str(cfg.get("group_size", 15)))
        self.var_detail = tk.StringVar(
            self,
            value="详细" if cfg.get("detail_mode", "detailed") == "detailed" else "简洁",
        )
        self.var_review_limit = tk.StringVar(
            self, value=str(cfg.get("review_limit", 100)))
        self.var_spell_learn = tk.BooleanVar(
            self, value=bool(cfg.get("spell_after_learn", True)))
        self.var_spell_review = tk.BooleanVar(
            self, value=bool(cfg.get("spell_after_review", False)))
        self.var_reminders = tk.BooleanVar(
            self, value=bool(cfg.get("reminders_enabled", True)))
        self.var_reminder_time = tk.StringVar(
            self, value=str(cfg.get("reminder_time", "20:00")))
        selected_cue = str(cfg.get("toast_sound_cue") or sound.ROTATE)
        if not bool(cfg.get("toast_sound", True)):
            sound_mode = sound.SILENT_LABEL
        elif selected_cue == sound.ROTATE:
            sound_mode = sound.ROTATE_LABEL
        else:
            sound_mode = sound.label(selected_cue) or sound.ROTATE_LABEL
        self.var_toast_sound = tk.StringVar(self, value=sound_mode)
        self.var_danmaku = tk.BooleanVar(
            self, value=bool(cfg.get("danmaku_dodging", True)))

    def _configure_styles(self):
        style = ttk.Style(self)
        t = self._theme
        try:
            # The native Windows Vista theme ignores most Combobox colour
            # options, leaving pale text on white fields. Clam honours the
            # dark Codex palette for both the field and its dropdown list.
            if style.theme_use() not in ("clam", "alt", "default"):
                style.theme_use("clam")
        except tk.TclError:
            pass
        try:
            self.option_add("*TCombobox*Listbox.background", t["panel2"])
            self.option_add("*TCombobox*Listbox.foreground", t["ink"])
            self.option_add("*TCombobox*Listbox.selectBackground", t["gold"])
            self.option_add("*TCombobox*Listbox.selectForeground", t["navy"])
        except tk.TclError:
            pass
        style.configure(
            self._combobox_style,
            fieldbackground=t["panel2"],
            background=t["panel2"],
            foreground=t["ink"],
            arrowcolor=t["gold"],
            selectbackground=t["gold"],
            selectforeground=t["navy"],
            bordercolor=t["border"],
            lightcolor=t["panel2"],
            darkcolor=t["panel2"],
            borderwidth=0,
            padding=4,
            font=self.fonts["body"],
        )
        style.map(
            self._combobox_style,
            background=[("readonly", t["panel2"]), ("active", t["panel3"])],
            fieldbackground=[("readonly", t["panel2"])],
            foreground=[("readonly", t["ink"])],
            selectbackground=[("readonly", t["gold"])],
            selectforeground=[("readonly", t["navy"])],
        )

    # ---------------------------------------------------------------- widgets
    def _label(self, parent, text, font_key="body", fg=None, bg=None, **kwargs):
        return tk.Label(
            parent, text=text, bg=bg or self._theme["panel"],
            fg=fg or self._theme["ink"], font=self.fonts[font_key], **kwargs,
        )

    def _button(self, parent, text, command, primary=False, width=None, **kwargs):
        t = self._theme
        bg = t["gold"] if primary else t["button"]
        fg = t["navy"] if primary else t["ink"]
        active_bg = "#E2C27A" if primary else t["button_active"]
        return tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground=active_bg, activeforeground=fg,
            relief="flat", bd=0, highlightthickness=0,
            font=self.fonts["body_bold"], padx=15, pady=8, cursor="hand2",
            width=width, **kwargs,
        )

    def _build(self, show_header: bool):
        t = self._theme
        if show_header:
            header = tk.Frame(self, bg=t["panel"])
            header.pack(fill="x", pady=(0, 8))
            tk.Label(
                header, text="设置", bg=t["panel"], fg=t["gold"],
                font=self.fonts["h1"],
            ).pack(side="left")
            tk.Label(
                header, text="设置会被记住", bg=t["panel"], fg=t["muted"],
                font=self.fonts["small"],
            ).pack(side="left", padx=(12, 0), pady=(7, 0))

        form = tk.Frame(self, bg=t["panel"])
        form.pack(fill="x", pady=(4, 0))
        self.form = form

        def row(label, widget):
            r = tk.Frame(form, bg=t["panel"])
            r.pack(fill="x", pady=7)
            self._label(r, label, "body", t["ink"]).pack(side="left", anchor="w")
            widget(r).pack(side="right")
            return r

        def combo(var, width, values):
            return lambda p: ttk.Combobox(
                p, textvariable=var, state="readonly", width=width,
                values=values, style=self._combobox_style,
            )

        def check(label, var):
            r = tk.Frame(form, bg=t["panel"])
            r.pack(fill="x", pady=5)
            self._label(r, label, "body", t["ink"]).pack(side="left")
            cb = tk.Checkbutton(
                r, variable=var, bg=t["panel"], activebackground=t["panel"],
                selectcolor=t["panel2"], fg=t["gold"],
                highlightthickness=0, bd=0, font=self.fonts["body_bold"],
                onvalue=True, offvalue=False, cursor="hand2",
            )
            cb.pack(side="right")
            return r

        row("每组新词", combo(self.var_group, 8, ("10", "15", "20")))
        row("学习卡显示", combo(self.var_detail, 8, ("简洁", "详细")))
        row("每次复习上限", combo(
            self.var_review_limit, 8, ("20", "50", "100", "200")))

        check("学习后进入拼写", self.var_spell_learn)
        check("复习后进入拼写", self.var_spell_review)
        check("Windows 复习通知（程序运行时）", self.var_reminders)
        row("每日提醒时间", combo(
            self.var_reminder_time, 8,
            ("18:00", "19:00", "20:00", "21:00", "22:00"),
        ))
        row("通知铃声（符卡作业簿）", combo(
            self.var_toast_sound, 20,
            (sound.SILENT_LABEL, sound.ROTATE_LABEL)
            + tuple(label for _cue, label in sound.CUE_LABELS),
        ))
        check("道中弹幕走位", self.var_danmaku)

        self._label(
            self,
            "说明：只显示音标，不提供发音。背景按晨 / 午 / 宵自动切换。\n"
            "复习通知只在符卡单词簿运行时发送；关闭程序后暂时不会提醒，"
            "以后由符卡秘典后台服务接管。\n"
            "首次发送通知会写一个开始菜单身份快捷方式和通知点击协议；不会开机自启。\n"
            f"配置目录：{self._config_dir}",
            "small", t["muted"], justify="left",
        ).pack(anchor="w", pady=(16, 0))

        bottom = tk.Frame(self, bg=t["panel"])
        bottom.pack(fill="x", pady=(18, 0))
        self.test_button = self._button(
            bottom, "发送测试通知", self.test_notification)
        self.test_button.pack(side="left")
        self.save_button = self._button(
            bottom, "保存设置", self.save_settings, primary=True)
        self.save_button.pack(side="right")

    # ---------------------------------------------------------------- actions
    def test_notification(self) -> bool:
        """发送一条测试通知，保持与独立程序相同的通知与铃声逻辑。"""
        cue = sound.pick_cue(self.cfg)
        if notifications.show_test_toast(sound=cue):
            sound.advance_cue(self.cfg)
            self._save_config(self.cfg)
            self._initial_vars = self._snapshot_vars()
            messagebox.showinfo(
                self._title, "测试通知已发送。", parent=self._dialog_parent)
            return True
        messagebox.showwarning(
            self._title, "无法发送通知：请先安装 winotify。",
            parent=self._dialog_parent)
        return False

    def save_settings(self) -> bool:
        """把界面值写入 ``cfg`` 并保存；成功时返回 True。"""
        try:
            self.cfg["group_size"] = int(self.var_group.get())
            self.cfg["detail_mode"] = (
                "detailed" if self.var_detail.get() == "详细" else "simple")
            self.cfg["review_limit"] = int(self.var_review_limit.get())
            self.cfg["spell_after_learn"] = bool(self.var_spell_learn.get())
            self.cfg["spell_after_review"] = bool(self.var_spell_review.get())
            self.cfg["reminders_enabled"] = bool(self.var_reminders.get())
            self.cfg["reminder_time"] = self.var_reminder_time.get()
            sound_mode = self.var_toast_sound.get()
            if sound_mode == sound.SILENT_LABEL:
                self.cfg["toast_sound"] = False
            elif sound_mode == sound.ROTATE_LABEL:
                self.cfg["toast_sound"] = True
                self.cfg["toast_sound_cue"] = sound.ROTATE
            else:
                cue = sound.cue_for_label(sound_mode)
                if cue:
                    self.cfg["toast_sound"] = True
                    self.cfg["toast_sound_cue"] = cue
            self.cfg["danmaku_dodging"] = bool(self.var_danmaku.get())
            self._save_config(self.cfg)
            self._initial_vars = self._snapshot_vars()
        except Exception as exc:
            messagebox.showerror(
                self._title, f"保存失败：{exc}", parent=self._dialog_parent)
            return False
        messagebox.showinfo(
            self._title, "设置已保存。", parent=self._dialog_parent)
        if self._on_saved is not None:
            try:
                self._on_saved(self.cfg)
            except Exception:
                pass
        return True
