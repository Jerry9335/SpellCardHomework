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
        "key": "yukari",
        "name": "八云紫",
        "role": "境界的妖怪",
        "title": "1.2.3 · 真薄幕与余额并排",
        "sub": "通透度 / 账本",
        "quote": "紫：境界的薄幕，这次是真能透过去了。",
        "bullets": [
            ("正文真透明", "晨午宵三块面板的正文改为分层透明：0% 实色，60% 能透出绘卷背景，文字保持不透明。"),
            ("拖动即预览", "设置里的「境界薄幕」滑块拖动时立刻改变主界面，不必先保存。"),
            ("剩余余额并排", "香火钱账本把「剩余余额」放进今日香火/所选区间/累计香火/累计抽符同一排，第五张统计卡。"),
            ("清点入口", "「清点赛钱箱」按钮移到筛选行右侧，清点后余额直接更新在统计卡里。"),
        ],
    },
    {
        "key": "aya",
        "name": "射命丸文",
        "role": "清廉正直的新闻记者",
        "title": "1.2.2 · 号外与赛钱箱",
        "sub": "规则 / 账本 / 渲染",
        "quote": "文文：这期号外有真东西，别只盯着标题看。",
        "bullets": [
            ("剪贴板默认收起", "新安装与老用户升级后默认不勾选剪贴板监听；需要时再点开，选择会正常保存。"),
            ("退治定则", "「残题必返 / 既行不返」改为互斥单选，默认既行不返；残题仍入账，但不再强行拉回。"),
            ("赛钱箱存银", "香火钱账本与境界看板都能清点 API 账户余额；首批支持 DeepSeek / OpenRouter / SiliconFlow。"),
            ("号外支持 Markdown", "更新弹窗能渲染标题、列表、粗体、代码块和链接，不再是一整块纯文本。"),
            ("境界薄幕", "晨午宵面板改为稳定的近似半透明，鼠标不再需要晃一下才显示；设置里可调 0%～60% 通透度。"),
        ],
    },
    {
        "key": "yukari",
        "name": "八云紫",
        "role": "境界的妖怪",
        "title": "重启不丢授权",
        "sub": "1.2.1 · 机器指纹修复",
        "quote": "紫：境界的缝隙会变，但本机灵符不该跟着变。",
        "bullets": [
            ("指纹稳定化", "新授权只绑定 MachineGuid + C 盘卷序列号，不再把会随网卡顺序/虚拟网卡变化的单块 MAC 算进机器码。"),
            ("旧码自动兼容", "旧激活码验签时会尝试本机所有网卡候选；之前被误判“不是本机”的授权会自动恢复。"),
            ("DPAPI 加密迁移", "旧码首次命中后写入 Windows DPAPI 加密记录；以后旧网卡消失、MAC 再变也不会丢授权。"),
            ("覆盖升级保留", "安装器不再继承“清除本机授权”任务，静默更新不选 resetlicense；覆盖升级保留已激活授权和旧设置。"),
            ("你不需要做什么", "1.2.1 覆盖安装后第一次启动会自动识别旧授权；不用重新申请激活码，也不用重新试用。"),
        ],
    },
    {
        "key": "marisa",
        "name": "雾雨魔理沙",
        "role": "普通的魔法使",
        "title": "系统托盘与悬浮窗",
        "sub": "最小化 / 实时胶囊",
        "quote": "魔理沙：这回连小窗都给你备好了，别再说找不到我。",
        "bullets": [
            ("系统托盘", "通知区域多了符卡图标：左键/双击回主界面；右键可恢复、看板或退出；Explorer 重启后会自动挂回来。"),
            ("最小化小窗", "点 × 或最小化，主界面缩成 88×88 的符卡小窗；左键/双击恢复，拖动会记住位置。"),
            ("实时胶囊", "鼠标悬停小窗，展开胶囊：今日抽符/香火钱/残党、退治第几题、答案简洁版，都实时刷新。"),
            ("小窗报信", "每次 X/最小化都会弹一条带自定义铃声的 Toast；开机自启只在首次报信，不刷屏。"),
            ("只在需要时出现", "小窗只在主界面隐藏/开机自启时出现；截图时会自动让位，不挡题目。"),
        ],
    },
    {
        "key": "patchouli",
        "name": "帕秋莉·诺蕾姬",
        "role": "不动的大图书馆",
        "title": "开机自启与通知铃声",
        "sub": "登录 / 声音",
        "quote": "帕秋莉：登录项和铃声都记在书上了，别再问我第二遍。",
        "bullets": [
            ("开机自启", "设置 → 绘卷外观可开关开机自启；走 HKCU 登录项，不需要管理员权限。登录后直接缩到悬浮窗。"),
            ("12 条原创铃声", "和风电子/神社铃：博麗の鈴、符卡宣言、封印完了、妖怪警報、结界开合、号外、香火钱、神社囁き、夜雀、星屑、最後の一言。"),
            ("铃声映射", "号外、结界、退治开始/停止、一轮结果、香火钱、悬浮窗、开机自启分别对应不同铃声；全自动停止用「星屑」，大收工用「最後の一言」。"),
            ("不再用系统音", "Toast 本身静音，改播自定义 WAV；文件缺失或播放失败时才退回系统通知音。"),
            ("开关与试听", "设置 → 绘卷外观 → 式神传讯可关闭铃声，或选一条直接试听；夜间强制提示用「神社囁き」轻声。"),
        ],
    },
    {
        "key": "remilia",
        "name": "蕾米莉亚·斯卡蕾特",
        "role": "永远鲜红的幼月",
        "title": "浮窗遥控",
        "sub": "六个动作",
        "quote": "蕾米莉亚：主界面收起来也不耽误你使唤我。",
        "bullets": [
            ("六项动作", "胶囊里有：张开/关闭结界、开始/停止退治、收工、设置、看板、回主界面。"),
            ("不用先开主界面", "前五项可以在主界面隐藏时直接执行；设置/看板/主界面会先恢复主界面，再打开对应窗口。"),
            ("实时状态环", "待命金、抽符蓝、读符青、译符绿、作答橙、退治紫、出错红；左上角红徽章是残党数。"),
            ("拖动与退出", "小窗可拖到任意位置；右键菜单可恢复/看板/退出，托盘菜单也有同样入口。"),
            ("截图让位", "F8 抓图时小窗和胶囊会先隐藏，抓完自己回来，不会把悬浮窗截进题里。"),
        ],
    },
    {
        "key": "sakuya",
        "name": "十六夜咲夜",
        "role": "红魔馆的女仆长",
        "title": "桌面与看板",
        "sub": "面板 / 境界看板",
        "quote": "咲夜：桌面上的东西，也该按主人的习惯摆好。",
        "bullets": [
            ("面板显隐", "设置 → 绘卷外观可独立开关「魔理沙的摘录」「慧音的翻译」；面板按可见顺序重新编号 ①②③。"),
            ("关闭不误事", "隐藏摘录只影响显示，OCR 仍然识别；隐藏翻译会跳过翻译调用、按原题作答。"),
            ("境界看板", "方形符卡格自动排 4~8 列；右键改大小/跨格，拖动换位置，布局会保存。"),
            ("看板细节", "手动/自动翻面、授权徽章、图表与许可详情都在；鼠标停一停就能看背面。"),
            ("设置位置", "这些开关都在「设置 → 绘卷外观」，保存后立即生效。"),
        ],
    },
    {
        "key": "flandre",
        "name": "芙兰朵露·斯卡蕾特",
        "role": "恶魔之妹",
        "title": "更新与兼容",
        "sub": "渠道 / 升级",
        "quote": "芙兰：新版本要好好接住，旧东西也别弄丢啦。",
        "bullets": [
            ("更新渠道", "默认「自动（Gitee 优先）」；旧的 GitHub 单渠道配置会一次性迁到自动，之后你手动改回 GitHub 也不会再被覆盖。"),
            ("版本 1.2.0", "程序、安装包、经典启动图、文件版本和说明统一为 1.2.0；新主题启动图自动显示版本。"),
            ("升级不重走引导", "覆盖升级保留已完成状态；只有新安装/卸载重装才会进契约与新手引导。"),
            ("更新说明一次", "每个新版本首次打开时展示一次更新说明；设置 → 神社登记可随时重看。"),
            ("旧设置不丢", "界面、通知、开机自启和答题配置都保留；自动答题逻辑没有改动。"),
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
