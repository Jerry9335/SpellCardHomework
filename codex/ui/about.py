"""Codex 关于窗口：关于程序 / 关于作者 / 感谢同行。"""
from __future__ import annotations

import json
import random
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk

from ..homework_license import read_homework_license
from ..paths import ASSETS_DIR, ICON_PNG
from ..version import APP_NAME, APP_NAME_EN, APP_VERSION_DISPLAY


C_BG = "#0b0a12"
C_PANEL = "#17121d"
C_PANEL_2 = "#21182b"
C_GOLD = "#e8c37c"
C_TEXT = "#f2e6d8"
C_MUTED = "#b7a9a5"
C_BORDER = "#3f3044"

CONTRIBUTORS_DIR = ASSETS_DIR / "about" / "contributors"
AUTHORS_DIR = ASSETS_DIR / "about" / "authors"

AUTHORS = (
    {
        "key": "shinichi",
        "name": "Shinichi",
        "role": "主开发者",
        "desc": "符卡 Codex / 符卡作业簿 / 自动退治",
        "gh_url": "https://github.com/Jerry9335",
        "gh_label": "GitHub · Jerry9335",
    },
    {
        "key": "fastrof",
        "name": "Fastrof",
        "role": "副开发者",
        "desc": "界面美术 / 测试 / 素材整理",
        "gh_url": "https://github.com/Fastrof",
        "gh_label": "GitHub · Fastrof",
    },
    {
        "key": "xiang",
        "name": "会哈气の祥",
        "role": "开发组成员",
        "desc": "公式调色板 / 矩阵输入 / Bug 修复",
        "gh_url": "https://github.com/lic402514-gif",
        "gh_label": "GitHub · lic402514-gif",
    },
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


def _homework_license_status() -> tuple[str, str]:
    """只读查看符卡作业簿的授权状态与机器码，供统一关于页展示。"""
    view = read_homework_license()
    return view.message, view.machine


class AboutWindow(tk.Toplevel):
    WIDTH = 1000
    HEIGHT = 760

    def __init__(self, parent: tk.Misc, initial_tab: str = "program") -> None:
        super().__init__(parent)
        self.title(f"关于 {APP_NAME}")
        self.configure(bg=C_BG)
        self.transient(parent.winfo_toplevel())
        self.resizable(True, True)
        self.minsize(720, 520)
        self._photos: list[ImageTk.PhotoImage] = []
        self._tab_buttons: dict[str, tk.Button] = {}
        self._pages: dict[str, tk.Frame] = {}
        self._current = ""

        self._title_font = _pick_font(
            self, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._latin_font = _pick_font(self, ("Georgia", "Times New Roman", "Segoe UI", "Microsoft YaHei"), "Georgia")
        self._ui_font = _pick_font(self, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei")

        self._build_header()
        self._build_tabs()
        # 内容区放进 Canvas，作者卡片与感谢墙较长时可以滚动，不会再被窗口底边裁掉。
        self._scroll_shell = tk.Frame(self, bg=C_BG)
        self._scroll_shell.pack(fill="both", expand=True, padx=(30, 20), pady=(0, 14))
        self._canvas = tk.Canvas(
            self._scroll_shell, bg=C_BG, highlightthickness=0, bd=0,
        )
        self._scrollbar = tk.Scrollbar(
            self._scroll_shell, orient="vertical", command=self._canvas.yview,
            bg=C_PANEL_2, troughcolor=C_BG, activebackground=C_GOLD,
            bd=0, highlightthickness=0, width=12,
        )
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self._scrollbar.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._content = tk.Frame(self._canvas, bg=C_BG)
        self._content_window = self._canvas.create_window(
            (0, 0), window=self._content, anchor="nw",
        )
        self._content.bind("<Configure>", self._on_content_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)
        self.bind("<MouseWheel>", self._on_mousewheel)
        self._pages["program"] = self._build_program_page()
        self._pages["authors"] = self._build_authors_page()
        self._pages["thanks"] = self._build_thanks_page()
        self._select(initial_tab if initial_tab in self._pages else "program")
        self._center()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        try:
            self.lift()
            self.focus_set()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ chrome
    def _on_content_configure(self, _event=None) -> None:
        try:
            self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        except tk.TclError:
            pass

    def _on_canvas_configure(self, event) -> None:
        try:
            self._canvas.itemconfigure(self._content_window, width=event.width)
        except tk.TclError:
            pass

    def _on_mousewheel(self, event):
        try:
            if getattr(event, "delta", 0):
                steps = int(-event.delta / 120)
                if steps == 0:
                    steps = -1 if event.delta > 0 else 1
            else:
                steps = 1 if getattr(event, "num", 0) == 5 else -1
            self._canvas.yview_scroll(steps, "units")
            return "break"
        except tk.TclError:
            return None

    def _center(self) -> None:
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, (sw - self.WIDTH) // 2)
        y = max(0, (sh - self.HEIGHT) // 2)
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    def _build_header(self) -> None:
        header = tk.Frame(self, bg=C_BG)
        header.pack(fill="x", padx=30, pady=(20, 8))
        try:
            icon = Image.open(ICON_PNG).convert("RGBA").resize((58, 58), Image.LANCZOS)
            self._icon = ImageTk.PhotoImage(icon)
            tk.Label(header, image=self._icon, bg=C_BG, bd=0).pack(side="left", padx=(0, 14))
        except Exception:
            self._icon = None

        text_box = tk.Frame(header, bg=C_BG)
        text_box.pack(side="left", fill="x", expand=True)
        tk.Label(
            text_box, text=APP_NAME, bg=C_BG, fg=C_GOLD,
            font=(self._title_font, 26, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            text_box, text=APP_NAME_EN, bg=C_BG, fg=C_MUTED,
            font=(self._latin_font, 12, "italic"), anchor="w",
        ).pack(anchor="w", pady=(0, 2))

        tk.Label(
            header, text=APP_VERSION_DISPLAY, bg=C_BG, fg=C_GOLD,
            font=(self._latin_font, 15), anchor="e",
        ).pack(side="right", padx=(12, 4))

    def _build_tabs(self) -> None:
        bar = tk.Frame(self, bg=C_BG)
        bar.pack(fill="x", padx=30, pady=(0, 4))
        for key, label in (("program", "关于程序"), ("authors", "关于作者"), ("thanks", "感谢同行")):
            btn = tk.Button(
                bar, text=label, command=lambda k=key: self._select(k),
                relief="flat", bd=0, padx=16, pady=7, cursor="hand2",
                font=(self._ui_font, 11, "bold"),
                bg=C_BG, fg=C_MUTED, activebackground=C_BG, activeforeground=C_GOLD,
            )
            btn.pack(side="left", padx=(0, 6))
            self._tab_buttons[key] = btn
        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=30)

    def _select(self, key: str) -> None:
        if key == self._current:
            return
        for k, page in self._pages.items():
            if k == key:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        for k, btn in self._tab_buttons.items():
            if k == key:
                btn.configure(bg=C_PANEL_2, fg=C_GOLD)
            else:
                btn.configure(bg=C_BG, fg=C_MUTED)
        self._current = key
        try:
            self._canvas.yview_moveto(0.0)
            self.after_idle(self._on_content_configure)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ helpers
    def _label(self, parent: tk.Misc, text: str, **kwargs) -> tk.Label:
        kwargs.setdefault("bg", C_BG)
        kwargs.setdefault("fg", C_TEXT)
        kwargs.setdefault("font", (self._ui_font, 10))
        kwargs.setdefault("anchor", "w")
        kwargs.setdefault("justify", "left")
        return tk.Label(parent, text=text, **kwargs)

    def _link(self, parent: tk.Misc, text: str, url: str, **kwargs) -> tk.Label:
        kwargs.setdefault("fg", C_GOLD)
        kwargs.setdefault("cursor", "hand2")
        kwargs.setdefault("font", (self._ui_font, 9, "underline"))
        label = self._label(parent, text, **kwargs)
        label.bind("<Button-1>", lambda _e, u=url: self._open_url(u))
        return label

    def _open_url(self, url: str) -> None:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    def _avatar(self, path: Path, size: int) -> ImageTk.PhotoImage | None:
        try:
            im = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
            mask = Image.new("L", (size * 4, size * 4), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
            im.putalpha(mask.resize((size, size), Image.LANCZOS))
            photo = ImageTk.PhotoImage(im)
            self._photos.append(photo)
            return photo
        except Exception:
            return None

    # -------------------------------------------------------------- program page
    def _build_program_page(self) -> tk.Frame:
        page = tk.Frame(self._content, bg=C_BG)
        self._label(
            page, "～ 两册秘典，一页一页翻开 ～",
            fg=C_GOLD, font=(self._title_font, 15, "bold"), anchor="center",
        ).pack(fill="x", pady=(18, 4))
        self._label(
            page, f"v{APP_VERSION_DISPLAY.lstrip('v')} · MIT License",
            fg=C_MUTED, font=(self._latin_font, 10), anchor="center",
        ).pack(fill="x")
        self._label(
            page, "本程序代码以 MIT 协议开源，详见项目根目录的 LICENSE 文件。",
            fg=C_MUTED, font=(self._ui_font, 9), anchor="center",
        ).pack(fill="x", pady=(2, 14))

        body = tk.Frame(page, bg=C_BG)
        body.pack(fill="x", padx=18)
        rows = (
            ("功能", "两册秘典的统一书库 · 大厅 / 设置 / 更新 / 托盘"),
            ("收录", "第一卷 符卡作业簿 · 第二卷 符卡单词簿"),
            ("技术", "Python 3 + tkinter + Pillow + Windows ctypes"),
            ("更新", "由符卡 Codex 统一检查与更新"),
        )
        for key, val in rows:
            row = tk.Frame(body, bg=C_BG)
            row.pack(fill="x", pady=3)
            tk.Label(
                row, text=key, bg=C_BG, fg=C_GOLD, width=5, anchor="e",
                font=(self._ui_font, 10, "bold"),
            ).pack(side="left")
            self._label(row, val, font=(self._ui_font, 10)).pack(
                side="left", padx=(12, 0), fill="x", expand=True
            )

        tk.Frame(page, bg=C_BORDER, height=1).pack(fill="x", padx=18, pady=14)
        license_msg, machine = _homework_license_status()
        self._label(
            page, "符卡作业簿授权", fg=C_GOLD, font=(self._ui_font, 10, "bold"),
        ).pack(fill="x", padx=18)
        row = tk.Frame(page, bg=C_BG)
        row.pack(fill="x", padx=18, pady=(3, 0))
        self._label(row, f"授权：{license_msg}", fg=C_GOLD, font=(self._ui_font, 9)).pack(side="left")
        self._label(row, f"本机机器码：{machine}", fg=C_MUTED, font=(self._ui_font, 9)).pack(
            side="left", padx=(24, 0)
        )

        self._label(
            page, "© 2025-2026 Shinichi · Fastrof · 会哈气の祥。保留所有权利。",
            fg=C_TEXT, font=(self._ui_font, 10), anchor="center",
        ).pack(fill="x", pady=(16, 2))

        gh_row = tk.Frame(page, bg=C_BG)
        gh_row.pack(fill="x", padx=18, pady=(2, 0))
        self._label(gh_row, "GitHub：", fg=C_MUTED, font=(self._ui_font, 9)).pack(side="left")
        for idx, author in enumerate(AUTHORS):
            if idx:
                self._label(gh_row, "  |  ", fg=C_MUTED, font=(self._ui_font, 9)).pack(side="left")
            self._link(gh_row, author["name"], author["gh_url"], font=(self._ui_font, 9, "underline")).pack(side="left")

        self._label(
            page,
            "东方 Project 角色立绘 / 同人素材版权归 ZUN、上海爱丽丝幻乐团及原作者所有，仅供个人学习使用。",
            fg=C_MUTED, font=(self._ui_font, 9), wraplength=880, justify="center", anchor="center",
        ).pack(fill="x", padx=30, pady=(8, 0))
        return page

    # -------------------------------------------------------------- authors page
    def _build_authors_page(self) -> tk.Frame:
        page = tk.Frame(self._content, bg=C_BG)
        self._label(
            page, "愿幻想乡的每一页，都有人轻轻翻开。",
            fg=C_GOLD, font=(self._title_font, 15, "bold"), anchor="center",
        ).pack(fill="x", pady=(18, 8))
        cards = tk.Frame(page, bg=C_BG)
        cards.pack(fill="x", padx=60)
        for author in AUTHORS:
            card = tk.Frame(cards, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1, padx=14, pady=8)
            card.pack(fill="x", pady=5)
            photo = self._avatar(AUTHORS_DIR / f"{author['key']}.png", 108)
            if photo is not None:
                tk.Label(card, image=photo, bg=C_PANEL, bd=0).pack(side="left", padx=(2, 16))
            info = tk.Frame(card, bg=C_PANEL)
            info.pack(side="left", fill="both", expand=True, pady=2)
            self._label(info, author["name"], fg=C_TEXT, bg=C_PANEL,
                        font=(self._title_font, 18)).pack(fill="x")
            self._label(info, author["role"], fg=C_GOLD, bg=C_PANEL,
                        font=(self._ui_font, 10, "bold")).pack(fill="x", pady=(1, 3))
            self._label(info, author["desc"], fg=C_MUTED, bg=C_PANEL,
                        font=(self._ui_font, 9)).pack(fill="x")
            link = self._label(info, author["gh_label"], fg=C_GOLD, bg=C_PANEL,
                               cursor="hand2", font=(self._ui_font, 9, "underline"))
            link.pack(fill="x", pady=(5, 0))
            link.bind("<Button-1>", lambda _e, u=author["gh_url"]: self._open_url(u))
        self._label(
            page,
            "感谢三位开发者与每一位同行，让两册书从神社的灯下走到这里。",
            fg=C_MUTED, font=(self._ui_font, 10), anchor="center",
        ).pack(fill="x", pady=(14, 0))
        return page

    # --------------------------------------------------------------- thanks page
    def _contributors(self) -> dict:
        try:
            with (CONTRIBUTORS_DIR / "contributors.json").open(encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                data.setdefault("developers", [])
                data.setdefault("code", [])
                data.setdefault("supporters", [])
                return data
        except Exception:
            pass
        return {"developers": [], "code": [], "supporters": []}

    def _build_thanks_page(self) -> tk.Frame:
        page = tk.Frame(self._content, bg=C_BG)
        data = self._contributors()
        self._label(
            page, "缘结之证", fg=C_GOLD, font=(self._title_font, 24, "bold"),
        ).pack(fill="x", padx=18, pady=(16, 0))
        self._label(
            page, "感谢每一位把香火留在这里的人", fg=C_MUTED, font=(self._ui_font, 11),
        ).pack(fill="x", padx=18, pady=(1, 6))
        self._label(
            page,
            "这座书库不是一个人建起来的。感谢 Shinichi、Fastrof、会哈气の祥 三位开发者，"
            "感谢代码贡献者，也感谢每一位真正使用、反馈、催促、陪伴的同行者。"
            "你们每一次启动、每一次翻开书页、每一条建议，都是让神社继续亮着的香火。",
            fg=C_TEXT, font=(self._ui_font, 10), wraplength=860,
        ).pack(fill="x", padx=18, pady=(5, 3))
        self._label(
            page, "谢谢你们真的把它翻开。", fg=C_GOLD, font=(self._ui_font, 13, "bold"),
        ).pack(fill="x", padx=18, pady=(0, 8))

        self._thanks_section(page, "境界构筑", "开发")
        devs = list(data.get("developers") or [])
        row = tk.Frame(page, bg=C_BG)
        row.pack(fill="x", padx=22, pady=(0, 2))
        if not devs:
            self._label(row, "开发者资料未找到。", fg=C_MUTED).pack(anchor="w")
        for i, dev in enumerate(devs):
            cell = tk.Frame(row, bg=C_BG)
            cell.grid(row=0, column=i, sticky="n", padx=(0, 28))
            row.grid_columnconfigure(i, weight=1)
            photo = self._avatar(CONTRIBUTORS_DIR / str(dev.get("avatar") or ""), 72)
            if photo is not None:
                tk.Label(cell, image=photo, bg=C_BG, bd=0).pack()
            self._label(cell, str(dev.get("name") or ""), fg=C_TEXT,
                        font=(self._ui_font, 12, "bold"), anchor="center").pack(pady=(4, 0))
            self._label(cell, str(dev.get("role") or ""), fg=C_MUTED,
                        font=(self._ui_font, 10), anchor="center").pack()

        tk.Frame(page, bg=C_BORDER, height=1).pack(fill="x", padx=18, pady=(8, 6))
        self._thanks_section(page, "书页修补", "代码贡献")
        code_row = tk.Frame(page, bg=C_BG)
        code_row.pack(fill="x", padx=22)
        code = list(data.get("code") or [])
        if code:
            photo = self._avatar(CONTRIBUTORS_DIR / str(code[0].get("avatar") or ""), 72)
            if photo is not None:
                tk.Label(code_row, image=photo, bg=C_BG, bd=0).pack(side="left")
        else:
            self._label(code_row, "代码贡献者资料未找到。", fg=C_MUTED).pack(anchor="w")

        tk.Frame(page, bg=C_BORDER, height=1).pack(fill="x", padx=18, pady=(8, 6))
        self._thanks_section(page, "神社访客", "使用支持 · 随机排列")
        people = list(data.get("supporters") or [])
        random.shuffle(people)
        grid = tk.Frame(page, bg=C_BG)
        grid.pack(fill="x", padx=22)
        for i, person in enumerate(people):
            row_index, col_index = divmod(i, 6)
            photo = self._avatar(CONTRIBUTORS_DIR / str(person.get("avatar") or ""), 62)
            if photo is not None:
                tk.Label(grid, image=photo, bg=C_BG, bd=0).grid(
                    row=row_index, column=col_index, padx=(0, 22), pady=4,
                )
        for col_index in range(6):
            grid.grid_columnconfigure(col_index, weight=1, uniform="visitors")
        return page

    def _thanks_section(self, parent: tk.Misc, title: str, note: str) -> None:
        row = tk.Frame(parent, bg=C_BG)
        row.pack(fill="x", padx=18, pady=(0, 4))
        self._label(row, title, fg=C_GOLD, font=(self._title_font, 17, "bold")).pack(side="left")
        self._label(row, f"  （{note}）", fg=C_MUTED, font=(self._ui_font, 10)).pack(
            side="left", pady=(4, 0)
        )
