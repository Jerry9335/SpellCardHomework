"""Codex 大厅骨架：两册书卡与藏书阁主视觉。

这一版先提供可运行的壳；后续接入会替换为真实书卡、状态与交互。
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageTk

from .. import theme as theme_mod
from ..paths import ICON_PNG, SPLASH_PATH
from ..version import APP_NAME, APP_NAME_EN, APP_VERSION_DISPLAY
from .about import AboutWindow


C_BG = "#080811"
C_PANEL = "#17121d"
C_PANEL_2 = "#21182b"
C_GOLD = "#e8c37c"
C_TEXT = "#f2e6d8"
C_MUTED = "#b7a9a5"
C_VERMILION = "#b33e43"
C_TEAL = "#3c9896"


def _pick_font(master: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    try:
        families = set(tkfont.families(master))
    except tk.TclError:
        families = set()
    for name in candidates:
        if name in families:
            return name
    return fallback


class Hall:
    """1280×800 的大厅初始壳。"""

    WIDTH = 1280
    HEIGHT = 800

    def __init__(
        self,
        root: tk.Tk,
        on_book: Callable[[str], None] | None = None,
        on_settings: Callable[[], None] | None = None,
        theme_mode: str = theme_mod.MODE_FOLLOW,
    ) -> None:
        self.root = root
        self._on_book = on_book
        self._on_settings = on_settings
        self._theme_mode = str(theme_mode or theme_mod.MODE_FOLLOW)
        self._about_window: AboutWindow | None = None
        self._book_status_items: dict[str, int] = {}
        self._book_button_text_items: dict[str, int] = {}
        self.root.title(APP_NAME)
        self.root.configure(bg=C_BG)
        self.root.resizable(False, False)
        self._center()
        self._title_font = _pick_font(
            self.root, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._latin_font = _pick_font(
            self.root, ("Georgia", "Times New Roman", "Segoe UI", "Microsoft YaHei"), "Georgia"
        )
        self._ui_font = _pick_font(
            self.root, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self.canvas = tk.Canvas(
            self.root, width=self.WIDTH, height=self.HEIGHT, bd=0, highlightthickness=0, bg=C_BG
        )
        self.canvas.pack(fill="both", expand=True)
        self._build()

    def _center(self) -> None:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - self.WIDTH) // 2)
        y = max(0, (sh - self.HEIGHT) // 2)
        self.root.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

    # ------------------------------------------------------------------ build
    def _compose_background(self) -> "Image.Image":
        width, height = self.WIDTH, self.HEIGHT
        try:
            source = Image.open(SPLASH_PATH).convert("RGB")
            image = ImageOps.fit(
                source, (width, height), method=Image.LANCZOS, centering=(0.5, 0.48)
            )
        except Exception:
            image = Image.new("RGB", (width, height), C_BG)

        # 大厅背景以选定的启动图为绘卷基础，压暗、轻微柔化，让书卡清晰。
        image = image.filter(ImageFilter.GaussianBlur(1.4))
        active, phase = theme_mod.resolve_theme_mode(self._theme_mode)
        if active == theme_mod.MODE_CLASSIC:
            return Image.blend(
                image, Image.new("RGB", (width, height), (5, 6, 14)), 0.78
            )
        # 没有额外的大厅绘卷素材时，用同一张用户提供的图做三时段的色调变体，
        # 避免伪造/引入不属于本项目的背景图。
        palette = {
            "day": ((36, 27, 22), 0.66, (178, 120, 64), 0.08, 1.06),
            "afternoon": ((24, 15, 19), 0.72, (168, 78, 40), 0.10, 1.02),
            "night": ((6, 8, 25), 0.80, (34, 46, 112), 0.10, 0.94),
        }.get(phase, ((5, 6, 14), 0.78, (0, 0, 0), 0.0, 1.0))
        tint, dark, glow, glow_amount, brightness = palette
        image = Image.blend(image, Image.new("RGB", (width, height), tint), dark)
        if glow_amount > 0:
            image = Image.blend(
                image, Image.new("RGB", (width, height), glow), glow_amount
            )
        try:
            image = ImageEnhance.Brightness(image).enhance(brightness)
        except Exception:
            pass
        return image

    def set_theme_mode(self, theme_mode: str) -> None:
        """菜单设置变化后刷新大厅背景；失败时保留旧背景。"""
        self._theme_mode = str(theme_mode or theme_mod.MODE_FOLLOW)
        try:
            image = self._compose_background()
            photo = ImageTk.PhotoImage(image)
            item = self.canvas.find_withtag("hall_bg")
            if item:
                self.canvas.itemconfigure(item[0], image=photo)
            else:
                self.canvas.create_image(0, 0, anchor="nw", image=photo, tags=("hall_bg",))
            self._background = photo
        except Exception:
            pass

    def _build(self) -> None:
        width, height = self.WIDTH, self.HEIGHT
        image = self._compose_background()
        self._background = ImageTk.PhotoImage(image)
        self.canvas.create_image(0, 0, anchor="nw", image=self._background, tags=("hall_bg",))

        # 顶栏
        try:
            icon = Image.open(ICON_PNG).convert("RGBA").resize((46, 46), Image.LANCZOS)
            self._icon = ImageTk.PhotoImage(icon)
            self.canvas.create_image(44, 24, anchor="nw", image=self._icon)
        except Exception:
            self._icon = None

        self.canvas.create_text(
            104, 34, anchor="nw", text=APP_NAME, fill=C_GOLD,
            font=(self._title_font, 22, "bold"),
        )
        self.canvas.create_text(
            106, 65, anchor="nw", text=APP_NAME_EN, fill=C_MUTED,
            font=(self._latin_font, 11, "italic"),
        )
        # 顶栏链接按真实字体宽度从右往左排，绝不靠拍脑袋的固定偏移量；
        # 否则在不同 DPI/中文字体下「关于作者」「感谢同行」「关于软件」会叠在一起。
        top_font = tkfont.Font(root=self.root, family=self._ui_font, size=11)
        version_font = tkfont.Font(root=self.root, family=self._latin_font, size=13)
        cursor = width - 44
        self.canvas.create_text(
            cursor, 34, anchor="ne", text=APP_VERSION_DISPLAY, fill=C_GOLD,
            font=(self._latin_font, 13), tags=("version_label",),
        )
        cursor -= version_font.measure(APP_VERSION_DISPLAY)
        gap = 22
        top_links = (
            ("about_link", "关于软件", self._open_about),
            ("settings_link", "设置", self._open_settings),
            ("thanks_link", "感谢同行", self._open_thanks),
            ("authors_link", "关于作者", self._open_authors),
        )
        for tag, label, handler in top_links:
            cursor -= gap
            self.canvas.create_text(
                cursor, 34, anchor="ne", text=label, fill=C_MUTED,
                font=(self._ui_font, 11), tags=(tag,),
            )
            self.canvas.tag_bind(tag, "<Button-1>", handler)
            self.canvas.tag_bind(
                tag, "<Enter>", lambda _e: self.canvas.configure(cursor="hand2")
            )
            self.canvas.tag_bind(
                tag, "<Leave>", lambda _e: self.canvas.configure(cursor="")
            )
            cursor -= top_font.measure(label)

        # 大厅标题
        self.canvas.create_text(
            width / 2 + 2, 141, text="两册秘典，一页一页翻开。",
            fill="#000000", font=(self._title_font, 24, "bold"), justify="center",
        )
        self.canvas.create_text(
            width / 2, 139, text="两册秘典，一页一页翻开。",
            fill=C_GOLD, font=(self._title_font, 24, "bold"), justify="center",
        )
        self.canvas.create_text(
            width / 2, 176, text="博丽神社的藏书阁 · 今夜也为你亮着灯",
            fill=C_MUTED, font=(self._ui_font, 10), justify="center",
        )

        # 两册书卡
        card_defs = (
            {
                "id": "homework", "x": 120, "y": 228, "w": 430, "h": 468, "accent": C_VERMILION,
                "volume": "第一卷", "title": "符卡作业簿", "sub": "SpellCard Homework",
                "desc": "截屏识别 · 全自动退治\n错题整理 · 记忆复习", "mark": "作",
            },
            {
                "id": "lexicon", "x": 730, "y": 228, "w": 430, "h": 468, "accent": C_TEAL,
                "volume": "第二卷", "title": "符卡单词簿", "sub": "SpellCard Lexicon",
                "desc": "单词背诵 · 记忆曲线\n符卡试炼 · 复习计划", "mark": "词",
            },
        )
        for card in card_defs:
            self._draw_card(card)

        # 底部
        self.canvas.create_line(120, 746, width - 120, 746, fill="#4d3a2c", width=1)
        self.canvas.create_text(
            120, 770, anchor="w", text="符卡 Codex · 藏书阁",
            fill=C_MUTED, font=(self._ui_font, 9),
        )
        self.canvas.create_text(
            width - 120, 770, anchor="e", text="两册书 · 一扇门",
            fill=C_MUTED, font=(self._ui_font, 9),
        )

    def _draw_card(self, card: dict) -> None:
        x, y, w, h = card["x"], card["y"], card["w"], card["h"]
        accent = card["accent"]
        book_id = card["id"]
        c = self.canvas

        # 阴影与书封
        c.create_rectangle(x + 8, y + 10, x + w + 8, y + h + 10, fill="#05050a", outline="")
        c.create_rectangle(x, y, x + w, y + h, fill=C_PANEL, outline=accent, width=2)
        c.create_rectangle(x + 12, y + 12, x + w - 12, y + h - 12, fill=C_PANEL_2, outline="#3f3044", width=1)

        c.create_text(
            x + 34, y + 38, anchor="nw", text=card["volume"],
            fill=accent, font=(self._ui_font, 11, "bold"),
        )
        c.create_text(
            x + 34, y + 70, anchor="nw", text=card["title"],
            fill=C_TEXT, font=(self._title_font, 27, "bold"),
        )
        c.create_text(
            x + 36, y + 124, anchor="nw", text=card["sub"],
            fill=C_MUTED, font=(self._latin_font, 12, "italic"),
        )

        # 书签角标
        c.create_rectangle(x + w - 82, y + 22, x + w - 30, y + 74, fill=accent, outline="")
        c.create_text(
            x + w - 56, y + 48, text=card["mark"], fill="#f7ead4",
            font=(self._title_font, 21, "bold"),
        )

        c.create_text(
            x + 34, y + 158, anchor="nw", text=card["desc"],
            fill=C_TEXT, font=(self._ui_font, 12), justify="left",
        )
        c.create_line(x + 34, y + h - 136, x + w - 34, y + h - 136, fill="#493a50", width=1)
        self._book_status_items[book_id] = c.create_text(
            x + w / 2, y + h - 108, text="可翻开",
            fill=C_GOLD, font=(self._ui_font, 10),
        )

        tag = f"open_{book_id}"
        c.create_rectangle(
            x + 34, y + h - 80, x + w - 34, y + h - 30,
            fill=accent, outline="", tags=(tag,),
        )
        self._book_button_text_items[book_id] = c.create_text(
            x + w / 2, y + h - 55, text="翻开书页",
            fill="#fff7ea", font=(self._title_font, 13, "bold"), tags=(tag,),
        )
        c.tag_bind(tag, "<Button-1>", lambda _e, bid=book_id: self._activate_book(bid))
        c.tag_bind(tag, "<Enter>", lambda _e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda _e: c.configure(cursor=""))

    def set_book_state(
        self, book_id: str, running: bool, access: str = "open", days: int = 0
    ) -> None:
        locked = access in ("fresh", "expired", "tampered")
        trial = access == "trial"
        if access == "licensed":
            license_text = "已授权"
        elif trial:
            license_text = f"试炼中（剩余 {days} 天）" if days > 0 else "试炼中"
        elif access == "fresh":
            license_text = "锁定 · 需要激活授权"
        elif access == "expired":
            license_text = "锁定 · 试用到期"
        elif access == "tampered":
            license_text = "锁定 · 授权异常"
        elif access == "unknown":
            license_text = "读取不到授权状态"
        else:
            license_text = "可翻开"
        if running:
            status_text = "正在运行 · 点击切换"
            if access != "open":
                status_text += f" · {license_text}"
            button_text = "切换到书页"
        else:
            status_text = license_text
            button_text = "点击解锁" if locked else "翻开书页"
        status = self._book_status_items.get(book_id)
        button = self._book_button_text_items.get(book_id)
        status_fill = "#e7a18e" if locked else C_GOLD
        try:
            if status is not None:
                self.canvas.itemconfigure(status, text=status_text, fill=status_fill)
            if button is not None:
                self.canvas.itemconfigure(button, text=button_text)
        except tk.TclError:
            pass

    # ------------------------------------------------------------- interactions
    def _activate_book(self, book_id: str) -> None:
        if self._on_book is not None:
            self._on_book(book_id)

    def _open_about(self, _event=None, initial_tab: str = "program") -> None:
        if self._about_window is not None:
            try:
                if self._about_window.winfo_exists():
                    try:
                        self._about_window._select(initial_tab)
                    except Exception:
                        pass
                    self._about_window.deiconify()
                    self._about_window.lift()
                    self._about_window.focus_set()
                    return
            except tk.TclError:
                pass
            self._about_window = None
        self._about_window = AboutWindow(self.root, initial_tab=initial_tab)

    def _open_authors(self, _event=None) -> None:
        self._open_about(initial_tab="authors")

    def _open_thanks(self, _event=None) -> None:
        self._open_about(initial_tab="thanks")

    def _open_settings(self, _event=None) -> None:
        if self._on_settings is not None:
            self._on_settings()
