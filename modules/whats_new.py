"""新版本更新说明（全屏更新绘卷）。

- 按版本号记录一次已读，升级后自动播放一次；
- 设置中心可随时手动重看；
- 只做展示与状态标记，不碰自动答题。
"""
from __future__ import annotations

import os
import tkinter as tk

from PIL import Image, ImageTk

from modules import settings

SEEN_KEY = "whats_new_seen_version"
_ASSETS_FALLBACK = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")

STEPS = [
    {
        "key": "marisa",
        "name": "雾雨魔理沙",
        "role": "普通的魔法使",
        "title": "1.2.3 · 金线启程",
        "sub": "启动 / 进度",
        "quote": "魔理沙：出发前先看清路，别撞进树里。",
        "bullets": [
            ("动态启动画面", "经典与晨午宵启动图底部加入金线进度条；正在唤醒符卡簿、读取配置、校验授权、铺开绘卷、搭建神社主界面，都写在画面上。"),
            ("真实阶段，不假装跑满", "进度按真实启动阶段推进；主界面构建时停在本阶段、文字先落屏，不伪造 100%。"),
            ("授权与首启交接", "遇到授权或首次契约，启动画面淡出交给授权窗，不把流程算成完成；最短 1.5 秒，完成后 220ms 淡出。"),
            ("版本与版权", "经典启动图同步 v1.2.3，版权年份更新为 2025-2026；点击/按键只提前开始真实阶段。"),
        ],
    },
    {
        "key": "yukari",
        "name": "八云紫",
        "role": "境界的妖怪",
        "title": "1.2.3 · 雪见",
        "sub": "冬之结界 / 雪",
        "quote": "紫：冬天到了，就让雪替我把境界铺开吧。",
        "bullets": [
            ("冬之结界", "12 月 1 日到次年 2 月末自动落雪；非冬季封印，雪量 1–100 可调。经典与晨午宵各有自己的落雪画布。"),
            ("雪见不抢笔", "雪落在绘卷上，不挡面板和按钮；前台 60fps、后台 25fps，12 个旋转相位让雪花不呆板。"),
            ("省电与授时", "可开雪见省电；Windows 省电模式会自动跟上。授时对不上时雪见暂歇，不拿错误日期硬下雪。"),
        ],
    },
]

def should_show(cfg: dict, config_existed: bool) -> bool:
    """自动展示条件：已有配置、非首次安装、当前版本还没看过。"""
    if not config_existed:
        return False
    state = str(cfg.get("onboarding_state") or "").strip().lower()
    if state in ("pending", "in_progress"):
        return False
    return str(cfg.get(SEEN_KEY) or "") != str(settings.APP_VERSION)


def mark_seen(cfg: dict) -> None:
    cfg[SEEN_KEY] = str(settings.APP_VERSION)


def _avatar(assets: str, key: str, size: int):
    for folder in ("fan", ""):
        path = (os.path.join(assets, "char", folder, f"avatar_{key}.png")
                if folder else os.path.join(assets, "char", f"avatar_{key}.png"))
        if os.path.exists(path):
            try:
                return ImageTk.PhotoImage(
                    Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS))
            except Exception:
                continue
    return None


class WhatsNewWizard(tk.Toplevel):
    def __init__(self, app, on_finish=None, start_step: int = 1,
                 manual: bool = False):
        super().__init__(app.root)
        self.app = app
        self.on_finish = on_finish or (lambda _skipped=False, _manual=False: None)
        self.manual = bool(manual)
        self.assets = getattr(app, "ASSETS", _ASSETS_FALLBACK)
        self.bg = "#0f0b1b"
        self.panel = "#171224"
        self.panel2 = "#231d3a"
        self.text = "#f2eef8"
        self.muted = "#a89fc7"
        self.gold = "#e8c46a"
        self.border = "#3a3157"
        self.accent = "#d7444f"
        self.F_TITLE = getattr(app, "F_TITLE", "楷体")
        self.F_UI = getattr(app, "F_UI", "Microsoft YaHei UI")
        self.F_MONO = getattr(app, "F_MONO", ("Consolas", 10))
        self.step = max(1, min(len(STEPS), int(start_step or 1)))
        self._avatar_ref = None
        self._finished = False
        self._dots = None

        self.title("更新说明 · 符卡作业簿")
        self.configure(bg=self.bg)
        self.overrideredirect(True)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self._screen = (sw, sh)
        self.geometry(f"{sw}x{sh}+0+0")
        try:
            self.attributes("-topmost", True)
            self.grab_set()
            self.focus_force()
        except Exception:
            pass
        self.bind("<Escape>", lambda _e: self._finish(True))
        self.bind("<Right>", lambda _e: self._next())
        self.bind("<Left>", lambda _e: self._prev())
        self._build()
        self._show_step(self.step)

    # ------------------------------------------------------------------ ui
    def _build(self) -> None:
        sw, sh = self._screen
        head = tk.Frame(self, bg=self.bg)
        head.pack(fill="x", padx=48, pady=(26, 12))
        tk.Label(head, text="更新说明", bg=self.bg, fg=self.gold,
                 font=(self.F_TITLE, 30), anchor="w").pack(side="left")
        tk.Label(head, text=f"v{settings.APP_VERSION} · 新版绘卷", bg=self.bg,
                 fg=self.muted, font=(self.F_UI, 10), anchor="w").pack(
            side="left", padx=(18, 0), pady=(10, 0))
        right = tk.Frame(head, bg=self.bg)
        right.pack(side="right")
        tk.Button(right, text="关掉", command=lambda: self._finish(True),
                  bg=self.panel2, fg=self.text, activebackground="#322a52",
                  activeforeground=self.gold, relief="flat", bd=0,
                  padx=14, pady=5, cursor="hand2",
                  font=(self.F_UI, 9)).pack(side="right", padx=(14, 0))
        self.step_var = tk.StringVar()
        tk.Label(right, textvariable=self.step_var, bg=self.bg, fg=self.gold,
                 font=(self.F_UI, 11, "bold")).pack(side="left", padx=(0, 12))
        self.dots = tk.Canvas(right, width=90, height=18, bg=self.bg,
                              highlightthickness=0)
        self.dots.pack(side="left")

        body = tk.Frame(self, bg=self.bg)
        body.pack(fill="both", expand=True, padx=48, pady=(4, 10))

        # 左：角色卡
        left = tk.Frame(body, bg=self.panel, width=360)
        left.pack(side="left", fill="y", padx=(0, 26))
        left.pack_propagate(False)
        self.avatar_lbl = tk.Label(left, bg=self.panel, bd=0)
        self.avatar_lbl.pack(pady=(28, 12))
        self.name_lbl = tk.Label(left, text="", bg=self.panel, fg=self.gold,
                                 font=(self.F_UI, 19, "bold"))
        self.name_lbl.pack()
        self.role_lbl = tk.Label(left, text="", bg=self.panel, fg=self.muted,
                                 font=(self.F_UI, 9))
        self.role_lbl.pack(pady=(3, 18))
        tk.Frame(left, bg=self.border, height=1).pack(fill="x", padx=24)
        self.quote_lbl = tk.Label(left, text="", bg=self.panel, fg=self.text,
                                  font=(self.F_UI, 11), justify="left",
                                  anchor="nw", wraplength=292)
        self.quote_lbl.pack(fill="both", expand=True, padx=26, pady=20)

        # 左侧也当成目录：四页标题常驻，点击可直接跳页，顺便填满留白。
        self.left_nav = tk.Frame(left, bg=self.panel)
        self.left_nav.pack(side="bottom", fill="x", padx=24, pady=(0, 20))
        self.left_items = []
        for i, s in enumerate(STEPS):
            lbl = tk.Label(self.left_nav, text=f"{i + 1:02d}  {s['title']}",
                           bg=self.panel, fg=self.muted, anchor="w",
                           font=(self.F_UI, 9), cursor="hand2")
            lbl.pack(fill="x", pady=2)
            lbl.bind("<Button-1>", lambda _e, n=i + 1: self._show_step(n))
            self.left_items.append(lbl)

        # 右：本页内容
        right = tk.Frame(body, bg=self.bg)
        right.pack(side="left", fill="both", expand=True)
        self.title_lbl = tk.Label(right, text="", bg=self.bg, fg=self.gold,
                                  anchor="w", font=(self.F_TITLE, 30))
        self.title_lbl.pack(fill="x", pady=(8, 0))
        self.sub_lbl = tk.Label(right, text="", bg=self.bg, fg=self.text,
                                anchor="w", font=(self.F_UI, 11))
        self.sub_lbl.pack(fill="x", pady=(2, 18))
        self.cards = tk.Frame(right, bg=self.bg)
        self.cards.pack(fill="both", expand=True)

        foot = tk.Frame(self, bg=self.bg)
        foot.pack(side="bottom", fill="x", padx=48, pady=(0, 24))
        self.hint_lbl = tk.Label(foot, text="", bg=self.bg, fg=self.muted,
                                 font=(self.F_UI, 9), anchor="w")
        self.hint_lbl.pack(side="left", fill="x", expand=True)
        self.next_btn = tk.Button(
            foot, text="下一页 →", command=self._next, bg=self.gold,
            fg="#241b12", activebackground="#f0d486", activeforeground="#241b12",
            relief="flat", bd=0, padx=22, pady=8, cursor="hand2",
            font=(self.F_UI, 10, "bold"))
        self.next_btn.pack(side="right")
        self.prev_btn = tk.Button(
            foot, text="← 上一页", command=self._prev, bg=self.panel2,
            fg=self.text, activebackground="#322a52", activeforeground=self.gold,
            relief="flat", bd=0, padx=16, pady=7, cursor="hand2",
            font=(self.F_UI, 9))
        self.prev_btn.pack(side="right", padx=(0, 10))
        self.skip_btn = tk.Button(
            foot, text="跳过", command=lambda: self._finish(True),
            bg=self.bg, fg=self.muted, activebackground=self.bg,
            activeforeground=self.text, relief="flat", bd=0,
            cursor="hand2", font=(self.F_UI, 9))
        self.skip_btn.pack(side="right", padx=(0, 16))

    def _show_step(self, step: int) -> None:
        self.step = max(1, min(len(STEPS), int(step)))
        d = STEPS[self.step - 1]
        self.step_var.set(f"更新 · 第 {self.step} / {len(STEPS)} 页")
        self._draw_dots()
        av = _avatar(self.assets, d["key"], 244)
        if av is not None:
            self._avatar_ref = av
            self.avatar_lbl.configure(image=av)
        self.name_lbl.configure(text=d["name"])
        self.role_lbl.configure(text=d["role"])
        self.quote_lbl.configure(text=d["quote"])
        self.title_lbl.configure(text=d["title"])
        self.sub_lbl.configure(text=d["sub"])
        for w in self.cards.winfo_children():
            w.destroy()
        self.cards.columnconfigure(0, weight=1)
        wrap = max(520, min(1280, self.winfo_screenwidth() - 620))
        for i, (title, desc) in enumerate(d.get("bullets") or []):
            self.cards.rowconfigure(i, weight=1)
            card = tk.Frame(self.cards, bg=self.panel, highlightbackground=self.border,
                            highlightthickness=1)
            card.grid(row=i, column=0, sticky="nsew", pady=5)
            head = tk.Frame(card, bg=self.panel)
            head.pack(fill="x", padx=20, pady=(16, 4))
            tk.Label(head, text=f"{i + 1:02d}", bg=self.panel, fg=self.accent,
                     font=(self.F_MONO[0], 11, "bold")).pack(side="left")
            tk.Label(head, text=f"✦  {title}", bg=self.panel, fg=self.gold,
                     anchor="w", justify="left",
                     font=(self.F_UI, 13, "bold")).pack(side="left", padx=(12, 0))
            tk.Label(card, text=desc, bg=self.panel, fg=self.text, anchor="nw",
                     justify="left", wraplength=wrap,
                     font=(self.F_UI, 10)).pack(
                fill="both", expand=True, padx=20, pady=(0, 16))
        for i, lbl in enumerate(getattr(self, "left_items", [])):
            lbl.configure(fg=self.gold if i + 1 == self.step else self.muted)
        self.prev_btn.configure(state="normal" if self.step > 1 else "disabled",
                                fg=self.text if self.step > 1 else "#5b5470")
        self.next_btn.configure(text="开始使用" if self.step == len(STEPS) else "下一页 →")
        self.hint_lbl.configure(
            text="帕秋莉：旧版本留下的设置不会丢；这里只是把新改动指给你看。"
            if self.manual else
            "帕秋莉：新版已经展开。看完就去忙吧；设置里还能再看。")

    def _draw_dots(self) -> None:
        self.dots.delete("all")
        for i in range(len(STEPS)):
            x = 10 + i * 20
            color = self.gold if i + 1 <= self.step else self.border
            r = 5 if i + 1 == self.step else 4
            self.dots.create_oval(x - r, 9 - r, x + r, 9 + r, fill=color, outline="")

    def _next(self) -> None:
        if self.step >= len(STEPS):
            self._finish(False)
        else:
            self._show_step(self.step + 1)

    def _prev(self) -> None:
        if self.step > 1:
            self._show_step(self.step - 1)

    def _finish(self, skipped: bool = False) -> None:
        if self._finished:
            return
        self._finished = True
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        try:
            self.on_finish(bool(skipped), self.manual)
        except Exception:
            pass
