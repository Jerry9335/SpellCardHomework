"""可嵌入的作业簿设置面板。

本模块把「博麗神社 · 境界設定」从 SettingsCenter(Toplevel) 中抽出来：
- ``SettingsPanel(tk.Frame)`` 可以放进任何 Tk 容器（独立窗口或符卡 Codex）；
- 设置需要的服务全部经 ``SettingsContext`` 适配器取得，不要求完整 App；
- ``ModuleSettingsContext`` 是不启动 App 的默认适配器，直接复用现有 modules；
- 独立的 ``SettingsCenter`` 仍然保留，只是内嵌同一个 Panel。

导入本模块不会创建 Tk 窗口、读写配置或发起网络请求。
调用方需要把 ``books/homework`` 加入 ``sys.path``，然后 ``from modules import ...``。
"""
from __future__ import annotations

import json
import os
import queue
import threading
import time
from typing import Callable, Protocol, runtime_checkable

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from modules import first_run, llm, settings, snow, theme, toggle, usage

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSETS = os.path.join(_HERE, "assets")

NAV = [
    ("contract", "结界契约", "模型与 API", "✦"),
    ("capture", "读符术式", "OCR 与截图", "☯"),
    ("auto", "退治术式", "自动答题", "⛩"),
    ("look", "绘卷外观", "主题 / 面板 / 启动", "❀"),
    ("usage", "香火钱", "用量与费用", "¥"),
    ("about", "神社登记", "授权与版本", "✧"),
]

QUOTES = {
    "contract": "慧音：契约上的字，要一笔一画写清楚。",
    "capture": "魔理沙：截图交给我，别把桌面乱七八糟的也塞进来。",
    "auto": "咲夜：时间要卡准；这一页只改入口和偏好。",
    "look": "紫：境界的景色，也要合你心意。",
    "usage": "灵梦：香火钱要算清楚，别到时候又装傻。",
    "about": "灵梦：神社的登记簿，可不是随便涂改的。",
}

PAGE_KEYS = tuple(item[0] for item in NAV)

DEFAULT_PALETTE = {
    "bg": "#141221",
    "panel": "#1c1830",
    "panel2": "#231d3a",
    "input": "#2a2342",
    "text": "#f2eef8",
    "muted": "#a89fc7",
    "accent": "#d7444f",
    "accent_dark": "#a8303a",
    "gold": "#e8c46a",
    "ok": "#7ed6a5",
    "warn": "#f2a65a",
    "err": "#ff6b6b",
    "border": "#3a3157",
}

DEFAULT_FONTS = {
    "ui": "Microsoft YaHei UI",
    "title": "楷体",
    "jp": "Yu Gothic UI",
    "mono": ("Consolas", 11),
}

UPDATE_CHANNEL_LABELS = {
    "auto": "自动（GitHub 优先）",
    "gitee": "仅 Gitee（人间之里）",
    "github": "仅 GitHub（外界神社）",
}

UPDATE_INTERVAL_LABELS = {
    1: "1 小时",
    5: "5 小时",
    24: "每天",
    72: "每三天",
    168: "每周",
}

FAILED_SAVE_TEXT = "魔理沙：呜哇，卷宗没写进去——检查配置目录权限。"
SAVED_TEXT = "灵梦：记下了。"


def module_license_info() -> tuple[str, str, str]:
    """用现有 license 模块读取 (文案, 状态, 机器码)；失败时给可展示的文案。"""
    try:
        from modules import license as lic

        state, msg, days = lic.check_access(update=False)
        text = {
            "licensed": "已登记（永久许可）",
            "trial": (f"试用中（还剩 {days} 天）" if days > 0 else "试用中（最后几小时）"),
            "fresh": "未登记（可试用 3 天）",
            "expired": "试用已结束，需要许可",
            "tampered": "授权记录异常，需要重新登记",
        }.get(state, msg)
        return text, state, lic.machine_code()
    except Exception as exc:
        return f"授权检查失败：{exc}", "tampered", "-"


@runtime_checkable
class SettingsContext(Protocol):
    """设置面板需要的全部宿主机服务。

    配置值使用 ``settings.DEFAULTS`` 里的键名；密钥字段为明文
    （由适配器负责 DPAPI 加解密）。``pyproject`` 之外的部分都是可选能力，
    用 ``supports_*`` 声明，面板会隐藏不支持的动作按钮。
    """

    # 配置快照 / 读写
    def config_snapshot(self) -> dict: ...
    def load_values(self) -> dict: ...
    def save_values(self, values: dict) -> bool: ...

    # 网络 / 授权
    def fetch_models(self, base: str, key: str) -> list[str]: ...
    def check_balance(self, key: str, base: str, done: Callable[[str, bool], None]) -> None: ...
    def license_info(self) -> tuple[str, str, str]: ...
    def test_toast(self) -> None: ...
    def open_activation(self) -> None: ...
    def open_usage(self) -> None: ...
    def open_onboarding(self) -> None: ...

    # 更新
    def channel_labels(self) -> dict[str, str]: ...
    def interval_labels(self) -> dict[int, str]: ...
    def refresh_update_labels(self, snooze_var, last_var) -> None: ...
    def pick_snooze(self) -> None: ...
    def snooze_days(self, days: int) -> None: ...
    def check_updates(self, manual: bool = True) -> None: ...

    # 雪见 / 即时预览
    def snow_snapshot(self, refresh: bool = False) -> dict: ...
    def snow_resync(self) -> None: ...
    def snow_power_on(self) -> bool: ...
    def preview_panel_transparency(self, value: int) -> None: ...
    def preview_snow_amount(self, value: int) -> None: ...
    def preview_snow_saver(self, enabled: bool) -> None: ...
    def clear_previews(self) -> None: ...

    # 生命周期 / 可选联动
    def after_save(self, values: dict) -> None: ...
    # 可选：bind_model_widgets(...) / models_loaded(models)

    supports_activation: bool
    supports_usage: bool
    supports_onboarding: bool
    supports_update_check: bool


class ModuleSettingsContext:
    """不启动完整 App 的适配器：直接使用现有 modules 读写配置和提供服务。

    Codex 可以直接实例化它；需要账本 / 激活 / 新手引导 / 手动检查更新时，
    可以把对应回调传进来（面板上的动作按钮会随之显示）。
    """

    def __init__(
        self,
        root: tk.Misc,
        palette: dict | None = None,
        *,
        on_open_usage: Callable[[], None] | None = None,
        on_open_activation: Callable[[], None] | None = None,
        on_open_onboarding: Callable[[], None] | None = None,
        on_check_updates: Callable[[], None] | None = None,
        on_save: Callable[[dict], None] | None = None,
    ) -> None:
        self.root = root
        self._palette = dict(palette or DEFAULT_PALETTE)
        self._cfg = settings.load()
        self._cfg_lock = threading.Lock()
        self._snooze_var = None
        self._last_var = None
        self._snow_clock = None
        self._on_open_usage = on_open_usage
        self._on_open_activation = on_open_activation
        self._on_open_onboarding = on_open_onboarding
        self._on_check_updates = on_check_updates
        self._on_save = on_save
        self.supports_usage = on_open_usage is not None
        self.supports_activation = on_open_activation is not None
        self.supports_onboarding = on_open_onboarding is not None
        self.supports_update_check = on_check_updates is not None

    # ----------------------------------------------------------- 配置
    def config_snapshot(self) -> dict:
        with self._cfg_lock:
            return dict(self._cfg)

    def load_values(self) -> dict:
        with self._cfg_lock:
            return dict(self._cfg)

    def save_values(self, values: dict) -> bool:
        with self._cfg_lock:
            fresh = settings.load()
            answer_mode = str(values.get("answer_mode", fresh.get("answer_mode", "pearson"))).strip().lower()
            if answer_mode not in ("pearson", "chaoxing"):
                answer_mode = "pearson"
            try:
                cx_port = max(1024, min(65535, int(values.get("chaoxing_port", fresh.get("chaoxing_port", 9223)))))
            except Exception:
                cx_port = 9223
            try:
                cx_retries = max(0, min(5, int(values.get("chaoxing_max_retries", fresh.get("chaoxing_max_retries", 2)))))
            except Exception:
                cx_retries = 2
            fresh.update(
                base_url=str(values.get("base_url", "")).strip(),
                api_key=str(values.get("api_key", "")).strip(),
                model=str(values.get("model", "")).strip(),
                vision_model=(
                    "" if str(values.get("vision_model", "")).strip()
                    .startswith("（使用") else str(values.get("vision_model", "")).strip()
                ),
                vision_base_url=str(values.get("vision_base_url", "")).strip(),
                vision_api_key=str(values.get("vision_api_key", "")).strip(),
                effort=str(values.get("effort", "自动（默认）")),
                ocr_mode=str(values.get("ocr_mode", "自动")),
                translate=bool(values.get("translate", True)),
                show_source=bool(values.get("show_source", True)),
                startup_enabled=bool(values.get("startup_enabled", True)),
                minimize_to_float=bool(values.get("minimize_to_float", True)),
                temperature=float(values.get("temperature", 0.2)),
                extra_json=str(values.get("extra_json", "")).strip(),
                capture_method=str(values.get("capture_method", "screen")),
                minimize_on_capture=bool(values.get("minimize_on_capture", False)),
                auto_interval=float(values.get("auto_interval", 1.5)),
                auto_settle=float(values.get("auto_settle", 0.8)),
                auto_threshold=float(values.get("auto_threshold", 1.5)),
                clipboard_on=bool(values.get("clipboard_on", False)),
                auto_browser_only=bool(values.get("auto_browser_only", True)),
                web_port=int(values.get("web_port", 9222)),
                web_continue_on_wrong=bool(values.get("web_continue_on_wrong", True)),
                web_start_url=(
                    str(values.get("web_start_url", "")).strip() or "https://kysu.edu"
                ),
                answer_mode=answer_mode,
                chaoxing_start_url=(
                    str(values.get("chaoxing_start_url", "")).strip()
                    or "https://i.chaoxing.com/base"
                ),
                chaoxing_port=cx_port,
                chaoxing_max_retries=cx_retries,
                chaoxing_auto_next=bool(values.get(
                    "chaoxing_auto_next", fresh.get("chaoxing_auto_next", True)
                )),
                web_return_policy=str(
                    values.get("web_return_policy", "respect_manual_nav")
                ),
                panel_transparency=max(
                    0, min(60, int(values.get("panel_transparency", 20)))
                ),
                snow_amount=max(1, min(100, int(values.get("snow_amount", 40)))),
                snow_saver=bool(values.get("snow_saver", False)),
                theme=str(values.get("theme", theme.THEME_CLASSIC)),
                update_enabled=bool(values.get("update_enabled", True)),
                update_channel=str(values.get("update_channel", "auto")),
                update_interval_hours=max(
                    1, min(720, int(values.get("update_interval_hours", 1) or 1))
                ),
                update_max_threads=max(
                    1, min(32, int(values.get("update_max_threads", 8) or 8))
                ),
                toast_enabled=bool(values.get("toast_enabled", True)),
                toast_sound=bool(values.get("toast_sound", True)),
                toast_update=bool(values.get("toast_update", True)),
                toast_trial=bool(values.get("toast_trial", True)),
                toast_balance=bool(values.get("toast_balance", True)),
                toast_auto=bool(values.get("toast_auto", True)),
                toast_quiet_start=int(values.get("toast_quiet_start", 23)),
                toast_quiet_end=int(values.get("toast_quiet_end", 8)),
            )
            try:
                ok = bool(settings.save(fresh))
            except Exception:
                ok = False
            if ok:
                self._cfg = fresh
            return ok

    # ----------------------------------------------------------- 服务
    def fetch_models(self, base: str, key: str) -> list[str]:
        return llm.list_models(base, key)

    def check_balance(self, key: str, base: str, done: Callable[[str, bool], None]) -> None:
        if not (key or "").strip():
            done("灵梦：连通行密钥都没填，你是来参拜的还是来许愿的？", False)
            return
        from modules import balance

        def work() -> None:
            try:
                res = balance.check(base, key)
                done(str(res.get("text") or ""), bool(res.get("ok")))
            except Exception as exc:
                done(f"灵梦：翻赛钱箱失败——{exc}", False)

        threading.Thread(target=work, daemon=True).start()

    def license_info(self) -> tuple[str, str, str]:
        return module_license_info()

    def test_toast(self) -> None:
        from modules import toast as _toast

        threading.Thread(
            target=_toast.show,
            args=("博麗神社 · 式神", "灵梦：试音试音——能听见就说明式神没偷懒。"),
            kwargs={"avatar": "reimu", "sound": "hakurei_bell"},
            daemon=True,
        ).start()

    def open_activation(self) -> None:
        if self._on_open_activation is not None:
            self._on_open_activation()

    def open_usage(self) -> None:
        if self._on_open_usage is not None:
            self._on_open_usage()

    def open_onboarding(self) -> None:
        if self._on_open_onboarding is not None:
            self._on_open_onboarding()

    def channel_labels(self) -> dict[str, str]:
        return dict(UPDATE_CHANNEL_LABELS)

    def interval_labels(self) -> dict[int, str]:
        return dict(UPDATE_INTERVAL_LABELS)

    def refresh_update_labels(self, snooze_var, last_var) -> None:
        self._snooze_var = snooze_var
        self._last_var = last_var
        try:
            with self._cfg_lock:
                self._cfg = settings.load()
        except Exception:
            pass
        cfg = self.config_snapshot()
        try:
            until = int(cfg.get("update_snooze_until") or 0)
            if until and until > time.time():
                d = time.localtime(until)
                left = max(0, int((until - time.time()) // 86400))
                snooze_var.set(f"封笔到 {d.tm_mon} 月 {d.tm_mday} 日（还剩 {left} 天）")
            else:
                snooze_var.set("未封笔")
        except Exception:
            pass
        try:
            ts = int(cfg.get("update_last_check") or 0)
            if not ts:
                last_var.set("还没打听")
            else:
                last_var.set("上次打听：" + time.strftime("%m-%d %H:%M", time.localtime(ts)))
        except Exception:
            pass

    def pick_snooze(self) -> None:
        import datetime as _dt

        from modules import calendar_dialog
        from modules import update as _up

        initial = None
        with self._cfg_lock:
            try:
                self._cfg = settings.load()
            except Exception:
                pass
            until = int(self._cfg.get("update_snooze_until") or 0)
        if until > time.time():
            initial = _dt.date.fromtimestamp(until)
        parent = self.root
        try:
            parent = self.root.winfo_toplevel()
        except Exception:
            pass
        d = calendar_dialog.pick_date(
            parent, initial=initial, colors=self._palette, title="封笔日历"
        )
        if not d:
            return
        with self._cfg_lock:
            try:
                self._cfg = settings.load()
            except Exception:
                pass
            self._cfg["update_snooze_until"] = _up.snooze_until(d)
            saved = self._cfg
        try:
            settings.save(saved)
        except Exception:
            pass
        self.refresh_update_labels(self._snooze_var, self._last_var)

    def snooze_days(self, days: int) -> None:
        import datetime as _dt

        from modules import update as _up

        d = _dt.date.today() + _dt.timedelta(days=int(days))
        with self._cfg_lock:
            try:
                self._cfg = settings.load()
            except Exception:
                pass
            self._cfg["update_snooze_until"] = _up.snooze_until(d)
            saved = self._cfg
        try:
            settings.save(saved)
        except Exception:
            pass
        self.refresh_update_labels(self._snooze_var, self._last_var)

    def check_updates(self, manual: bool = True) -> None:
        if self._on_check_updates is not None:
            self._on_check_updates()

    # ----------------------------------------------------------- 雪见 / 预览
    def _clock(self):
        if self._snow_clock is None:
            self._snow_clock = snow.SnowClock(
                get_cfg=self._snow_cfg,
                save_cfg=self._save_snow_cfg,
            )
        return self._snow_clock

    def _snow_cfg(self) -> dict:
        # SnowClock.persist_anchor 会直接修改这个 dict 再由 save_cfg 存盘，
        # 所以这里必须返回实时字典而不是副本。
        return self._cfg

    def _save_snow_cfg(self) -> None:
        with self._cfg_lock:
            settings.save(self._cfg)

    def snow_snapshot(self, refresh: bool = False) -> dict:
        try:
            return self._clock().snapshot(refresh=refresh)
        except Exception:
            return {
                "state": "unverified", "winter": False, "label": "雪见未起",
                "sub": "", "source_label": "待对时", "time_text": "—",
            }

    def snow_resync(self) -> None:
        try:
            clock = self._clock()
        except Exception:
            return
        state: dict = {"done": False, "snap": None}

        def work() -> None:
            try:
                state["snap"] = clock.resync()
            except Exception:
                state["snap"] = None
            finally:
                state["done"] = True

        threading.Thread(target=work, daemon=True).start()
        self._poll_snow(clock, state)

    def _poll_snow(self, clock, state: dict) -> None:
        if not state.get("done"):
            try:
                self.root.after(150, lambda: self._poll_snow(clock, state))
            except Exception:
                pass
            return
        if state.get("snap") is not None:
            try:
                clock.persist_anchor()
            except Exception:
                pass

    def snow_power_on(self) -> bool:
        try:
            from modules import power

            return bool(power.windows_saver_on())
        except Exception:
            return False

    def preview_panel_transparency(self, value: int) -> None:
        # 无 App 进程时没有主界面可预览；取消时也不需要恢复。
        pass

    def preview_snow_amount(self, value: int) -> None:
        pass

    def preview_snow_saver(self, enabled: bool) -> None:
        pass

    def clear_previews(self) -> None:
        pass

    def after_save(self, values: dict) -> None:
        if self._on_save is not None:
            try:
                self._on_save(dict(values))
            except Exception:
                pass

    def bind_model_widgets(self, model_box, model_var, vision_box, key_var, base_var) -> None:
        pass

    def models_loaded(self, models: list[str]) -> None:
        pass


class _SnowSlider(tk.Canvas):
    """雪量滑杆：金色手柄 + 四档刻度；封印时画一把小锁，不接受拖动。"""

    LABELS = ((0.125, "细雪"), (0.375, "小雪"), (0.625, "中雪"), (0.875, "大雪"))

    def __init__(self, parent, palette, variable, *, width=392, height=54,
                 lo=1, hi=100, command=None, font_family="Microsoft YaHei UI"):
        super().__init__(parent, width=width, height=height, bg=palette["panel"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.C = palette
        self.var = variable
        self.lo, self.hi = lo, hi
        self.command = command
        self.font_family = font_family
        self.enabled = True
        self._pad = 14
        self._y = 13
        self.bind("<Button-1>", self._on_click)
        self.bind("<B1-Motion>", self._on_click)
        try:
            self.var.trace_add("write", lambda *_: self._redraw())
        except Exception:
            pass
        self._redraw()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        try:
            self.configure(cursor="hand2" if self.enabled else "arrow")
        except Exception:
            pass
        self._redraw()

    def _kx(self, value) -> float:
        span = max(1, self.winfo_reqwidth() - 2 * self._pad)
        frac = (float(value) - self.lo) / max(1, self.hi - self.lo)
        return self._pad + max(0.0, min(1.0, frac)) * span

    def _redraw(self) -> None:
        try:
            if not self.winfo_exists():
                return
            self.delete("all")
            try:
                value = int(self.var.get())
            except Exception:
                value = self.lo
            w = self.winfo_reqwidth()
            x0, x1 = self._pad, w - self._pad
            y = self._y
            active = self.C["gold"] if self.enabled else "#6d5f38"
            self.create_line(x0, y, x1, y, width=8, capstyle="round",
                             fill=self.C["panel2"])
            kx = self._kx(value)
            if kx > x0 + 1:
                self.create_line(x0, y, kx, y, width=8, capstyle="round", fill=active)
            for frac, label in self.LABELS:
                tx = x0 + (x1 - x0) * frac
                self.create_line(tx, y + 12, tx, y + 17, fill=self.C["border"])
                self.create_text(tx, y + 27, text=label, anchor="center",
                                 fill=self.C["gold"]
                                 if (self.enabled and frac == 0.875) else self.C["muted"],
                                 font=(self.font_family, 8))
            if self.enabled:
                self.create_oval(kx - 9, y - 9, kx + 9, y + 9,
                                 fill=self.C["gold"], outline="#8a6a1f")
            else:
                self.create_oval(kx - 9, y - 9, kx + 9, y + 9,
                                 fill="#3a3346", outline=self.C["border"])
                self.create_arc(kx - 6, y - 6, kx + 6, y + 4, start=0, extent=180,
                                style="arc", outline=self.C["muted"], width=2)
                self.create_rectangle(kx - 6, y - 1, kx + 6, y + 8,
                                      fill=self.C["muted"], outline="")
        except Exception:
            pass

    def _on_click(self, event) -> None:
        if not self.enabled:
            return
        span = max(1, self.winfo_reqwidth() - 2 * self._pad)
        frac = (event.x - self._pad) / span
        frac = max(0.0, min(1.0, frac))
        value = int(round(self.lo + frac * (self.hi - self.lo)))
        try:
            self.var.set(value)
        except Exception:
            return
        if self.command:
            try:
                self.command(value)
            except Exception:
                pass


class SettingsPanel(tk.Frame):
    """可嵌入的作业簿设置 UI（导航 / 页头 / 内容 / 保存栏均可裁掉）。"""

    def __init__(self, parent, context: SettingsContext, *, palette: dict | None = None,
                 fonts: dict | None = None, show_nav: bool = True,
                 show_header: bool = True, show_footer: bool = True,
                 on_cancel: Callable[[], None] | None = None,
                 auto_fetch_models: bool = True,
                 initial_page: str = "contract",
                 initial_models: list[str] | None = None):
        C = {**DEFAULT_PALETTE, **(palette or {})}
        super().__init__(parent, bg=C["bg"])
        self.ctx = context
        self.C = C
        _fonts = {**DEFAULT_FONTS, **(fonts or {})}
        self.F_UI = _fonts["ui"]
        self.F_TITLE = _fonts["title"]
        self.F_JP = _fonts["jp"]
        self.F_MONO = _fonts["mono"]
        self._show_nav = bool(show_nav)
        self._show_header = bool(show_header)
        self._show_footer = bool(show_footer)
        self._on_cancel = on_cancel
        self._auto_fetch = bool(auto_fetch_models)
        self._closed = False
        self._dirty = False
        self._loading = True
        self._pages: dict[str, tk.Frame] = {}
        self._canvases: dict[str, tk.Canvas] = {}
        self._nav_items: dict[str, tuple] = {}
        self._models_busy = False
        self._balance_busy = False
        self._q: queue.Queue = queue.Queue()
        self._poll_job = None
        self._auto_fetch_job = None
        self._snow_refresh_job = None
        self._license_logo_ref = None
        self._snow_open = False
        self._models = list(initial_models or [])
        self.current_page = "contract"
        self.last_error = ""
        self._status_text = "卷宗已合上。"
        self._nav = None
        self._main = None
        self._content = None
        self.foot_status = None
        self.save_btn = None
        self.cancel_btn = None
        try:
            self._initial_values = dict(context.load_values() or {})
        except Exception:
            self._initial_values = {}
        try:
            self._config = dict(context.config_snapshot() or {})
        except Exception:
            self._config = {}
        self._channel_labels = self._read_labels("channel_labels", UPDATE_CHANNEL_LABELS)
        self._interval_labels = self._read_labels("interval_labels", UPDATE_INTERVAL_LABELS)
        self._build_vars()
        self._build_layout()
        self._build_pages()
        self._wire_dirty()
        self.refresh_update_labels()
        self._snapshot = self._values()
        self._loading = False
        self._set_status("卷宗已合上。", self.C["muted"])
        if initial_page in self._pages:
            self.show_page(initial_page)
        else:
            self.show_page("contract")
        if self._auto_fetch:
            try:
                self._auto_fetch_job = self.after(300, self._auto_fetch_models)
            except Exception:
                self._auto_fetch_job = None

    # ------------------------------------------------------------------ 基础
    def _read_labels(self, method_name: str, fallback: dict) -> dict:
        try:
            value = getattr(self.ctx, method_name)()
        except Exception:
            value = None
        if isinstance(value, dict) and value:
            return dict(value)
        return dict(fallback)

    def _supports(self, name: str, default: bool = True) -> bool:
        try:
            return bool(getattr(self.ctx, name, default))
        except Exception:
            return default

    def _startup_state_text(self) -> str:
        try:
            from modules import startup as _startup

            return "登录项：" + _startup.status(os.path.join(_HERE, "app.pyw"))
        except Exception:
            return "登录项：未知"

    def _channel_label_of(self, value) -> str:
        labels = self._channel_labels
        if value in labels:
            return labels[value]
        if value in labels.values():
            return str(value)
        return labels.get("auto") or next(iter(labels.values()), "")

    # ------------------------------------------------------------------ vars
    def _build_vars(self) -> None:
        v = self._initial_values

        def get(key, default=None):
            value = v.get(key, default)
            return default if value is None else value

        def as_float(key, default):
            try:
                return float(get(key, default) or default)
            except Exception:
                return float(default)

        def as_int(key, default):
            try:
                return int(get(key, default) or default)
            except Exception:
                return int(default)

        self.v_provider = tk.StringVar(master=self)
        self.v_base = tk.StringVar(
            master=self, value=str(get("base_url", "https://api.deepseek.com/v1") or ""))
        self.v_key = tk.StringVar(master=self, value=str(get("api_key", "") or ""))
        self.v_model = tk.StringVar(master=self, value=str(get("model", "") or ""))
        vision = str(get("vision_model", "") or "")
        if not vision.strip():
            vision = "（使用答题模型）"
        self.v_vision = tk.StringVar(master=self, value=vision)
        self.v_vision_base = tk.StringVar(
            master=self, value=str(get("vision_base_url", "") or ""))
        self.v_vision_key = tk.StringVar(
            master=self, value=str(get("vision_api_key", "") or ""))
        effort = str(get("effort", "自动（默认）") or "自动（默认）")
        if effort not in [label for label, _ in llm.EFFORT_OPTIONS]:
            effort = "自动（默认）"
        self.v_effort = tk.StringVar(master=self, value=effort)
        ocr = str(get("ocr_mode", "自动") or "自动")
        if ocr not in ("自动", "视觉模型", "本地 OCR"):
            ocr = "自动"
        self.v_ocr = tk.StringVar(master=self, value=ocr)
        self.v_translate = tk.BooleanVar(master=self, value=bool(get("translate", True)))
        self.v_show_source = tk.BooleanVar(master=self, value=bool(get("show_source", True)))
        self.v_startup = tk.BooleanVar(master=self, value=bool(get("startup_enabled", True)))
        self.v_float = tk.BooleanVar(
            master=self, value=bool(get("minimize_to_float", True)))
        self.v_startup_state = tk.StringVar(master=self, value=self._startup_state_text())
        self.v_temp = tk.DoubleVar(master=self, value=as_float("temperature", 0.2))
        self.v_extra = tk.StringVar(master=self, value=str(get("extra_json", "") or ""))
        method = str(get("capture_method", "screen") or "")
        if method.startswith("后台") or method == "window":
            method = "后台抓取（可抓被遮挡窗口）"
        else:
            method = "屏幕抓取（所见即所得）"
        self.v_method = tk.StringVar(master=self, value=method)
        self.v_minimize = tk.BooleanVar(
            master=self, value=bool(get("minimize_on_capture", False)))
        self.v_interval = tk.DoubleVar(master=self, value=as_float("auto_interval", 1.5))
        self.v_settle = tk.DoubleVar(master=self, value=as_float("auto_settle", 0.8))
        self.v_threshold = tk.DoubleVar(master=self, value=as_float("auto_threshold", 1.5))
        self.v_clip = tk.BooleanVar(master=self, value=bool(get("clipboard_on", False)))
        policy = str(get("web_return_policy", "respect_manual_nav") or "respect_manual_nav")
        if policy not in ("return_unanswered", "respect_manual_nav"):
            policy = "respect_manual_nav"
        self.v_return_policy = tk.StringVar(master=self, value=policy)
        self.v_panel_transparency = tk.IntVar(
            master=self, value=max(0, min(60, as_int("panel_transparency", 20))))
        self.v_panel_text = tk.StringVar(
            master=self, value=f"{self.v_panel_transparency.get()}%")
        self.v_snow_amount = tk.IntVar(
            master=self, value=max(1, min(100, as_int("snow_amount", 40))))
        self.v_snow_text = tk.StringVar(
            master=self,
            value=f"{snow.tier_of(self.v_snow_amount.get())} · {self.v_snow_amount.get()}")
        self.v_snow_saver = tk.BooleanVar(
            master=self, value=bool(get("snow_saver", False)))
        self.v_snow_power = tk.StringVar(master=self, value="")
        self.v_snow_label = tk.StringVar(master=self, value="")
        self.v_snow_sub = tk.StringVar(master=self, value="")
        self.v_snow_trust = tk.StringVar(master=self, value="")
        self.v_browser = tk.BooleanVar(
            master=self, value=bool(get("auto_browser_only", True)))
        self.v_port = tk.IntVar(master=self, value=as_int("web_port", 9222))
        self.v_continue = tk.BooleanVar(
            master=self, value=bool(get("web_continue_on_wrong", True)))
        self.v_start_url = tk.StringVar(
            master=self, value=str(get("web_start_url", "https://kysu.edu") or ""))
        answer_mode = str(get("answer_mode", "pearson") or "pearson").strip().lower()
        if answer_mode not in ("pearson", "chaoxing"):
            answer_mode = "pearson"
        self.v_answer_mode = tk.StringVar(master=self, value=answer_mode)
        self.v_cx_start_url = tk.StringVar(
            master=self,
            value=str(get("chaoxing_start_url", "https://i.chaoxing.com/base") or "https://i.chaoxing.com/base"),
        )
        self.v_cx_port = tk.IntVar(master=self, value=max(1024, min(65535, as_int("chaoxing_port", 9223))))
        self.v_cx_retries = tk.IntVar(master=self, value=max(0, min(5, as_int("chaoxing_max_retries", 2))))
        self.v_cx_auto_next = tk.BooleanVar(master=self, value=bool(get("chaoxing_auto_next", True)))
        self.v_theme = tk.StringVar(
            master=self,
            value=str(self._config.get("theme", theme.THEME_CLASSIC)))
        self.v_toast = tk.BooleanVar(master=self, value=bool(get("toast_enabled", True)))
        self.v_toast_sound = tk.BooleanVar(master=self, value=bool(get("toast_sound", True)))
        self.v_toast_update = tk.BooleanVar(
            master=self, value=bool(get("toast_update", True)))
        self.v_toast_trial = tk.BooleanVar(
            master=self, value=bool(get("toast_trial", True)))
        self.v_toast_balance = tk.BooleanVar(
            master=self, value=bool(get("toast_balance", True)))
        self.v_toast_auto = tk.BooleanVar(master=self, value=bool(get("toast_auto", True)))
        self.v_quiet_start = tk.IntVar(master=self, value=as_int("toast_quiet_start", 23))
        self.v_quiet_end = tk.IntVar(master=self, value=as_int("toast_quiet_end", 8))
        self.v_channel = tk.StringVar(
            master=self, value=self._channel_label_of(get("update_channel", "auto")))
        self.v_update_enabled = tk.BooleanVar(
            master=self, value=bool(get("update_enabled", True)))
        hours = as_int("update_interval_hours", 1)
        if hours <= 0:
            hours = 1
        self.v_update_interval = tk.StringVar(
            master=self, value=self._interval_labels.get(hours, "自定义"))
        self.v_update_custom = tk.IntVar(
            master=self, value=as_int("update_custom", hours))
        self.v_update_threads = tk.IntVar(
            master=self, value=as_int("update_max_threads", 8))
        self.v_update_snooze = tk.StringVar(master=self, value="未封笔")
        self.update_last_var = tk.StringVar(master=self)
        self.v_balance = tk.StringVar(master=self, value="灵梦：赛钱箱还没清点。")
        self.v_conn = tk.StringVar(
            master=self, value="慧音：契约填好后，可以试探一下式神。")
        from modules import sound as _sound

        self.v_sound_preview = tk.StringVar(
            master=self, value=_sound.CUE_LABELS[0][1] if _sound.CUE_LABELS else "")

        self._all_vars = [
            self.v_provider, self.v_base, self.v_key, self.v_model, self.v_vision,
            self.v_vision_base, self.v_vision_key, self.v_effort, self.v_ocr,
            self.v_translate, self.v_show_source, self.v_startup, self.v_float,
            self.v_temp, self.v_extra, self.v_method,
            self.v_minimize, self.v_interval, self.v_settle, self.v_threshold,
                self.v_clip, self.v_browser, self.v_port, self.v_continue,
                self.v_start_url, self.v_answer_mode, self.v_cx_start_url,
                self.v_cx_port, self.v_cx_retries, self.v_cx_auto_next, self.v_theme, self.v_toast, self.v_toast_sound,
            self.v_toast_update,
            self.v_toast_trial, self.v_toast_balance, self.v_toast_auto,
            self.v_quiet_start, self.v_quiet_end, self.v_channel,
            self.v_update_enabled, self.v_update_interval,
            self.v_update_custom, self.v_update_threads,
            self.v_return_policy, self.v_panel_transparency, self.v_snow_amount,
            self.v_snow_saver,
        ]
        if not self._models and self.v_model.get().strip():
            self._models = [self.v_model.get().strip()]

    # ------------------------------------------------------------------ 布局
    def _build_layout(self) -> None:
        C = self.C
        if self._show_nav:
            self._nav = tk.Frame(self, bg=C["panel"], width=190)
            self._nav.pack(side="left", fill="y")
            self._nav.pack_propagate(False)
            tk.Label(self._nav, text="博麗神社", bg=C["panel"], fg=C["gold"],
                     font=(self.F_TITLE, 20)).pack(pady=(18, 0))
            tk.Label(self._nav, text="境 界 設 定", bg=C["panel"], fg=C["muted"],
                     font=(self.F_JP, 9)).pack(pady=(0, 2))
            tk.Label(self._nav, text="～ 一处一处，慢慢理～", bg=C["panel"], fg=C["muted"],
                     font=(self.F_UI, 8)).pack(pady=(0, 12))
            for key, title, sub, glyph in NAV:
                item = tk.Frame(self._nav, bg=C["panel"], cursor="hand2")
                item.pack(fill="x", padx=10, pady=2)
                bar = tk.Frame(item, bg=C["panel"], width=3)
                bar.pack(side="left", fill="y")
                txt = tk.Frame(item, bg=C["panel"])
                txt.pack(side="left", fill="x", expand=True, padx=(8, 0), pady=5)
                t1 = tk.Label(txt, text=f"{glyph}  {title}", bg=C["panel"], fg=C["text"],
                              anchor="w", font=(self.F_UI, 11, "bold"))
                t1.pack(fill="x")
                t2 = tk.Label(txt, text=f"    {sub}", bg=C["panel"], fg=C["muted"],
                              anchor="w", font=(self.F_UI, 8))
                t2.pack(fill="x")
                self._nav_items[key] = (item, bar, txt, t1, t2)
                for wdg in (item, bar, txt, t1, t2):
                    wdg.bind("<Button-1>", lambda _e, k=key: self.show_page(k))
            tk.Label(self._nav, text="东方 Project 二次创作", bg=C["panel"], fg=C["muted"],
                     font=(self.F_UI, 8)).pack(side="bottom", pady=12)

        self._main = tk.Frame(self, bg=C["bg"])
        self._main.pack(side="left", fill="both", expand=True)
        self.page_title_var = tk.StringVar(master=self)
        self.page_sub_var = tk.StringVar(master=self)
        self.page_quote_var = tk.StringVar(master=self)
        if self._show_header:
            head = tk.Frame(self._main, bg=C["bg"])
            head.pack(fill="x", padx=24, pady=(16, 4))
            tk.Label(head, textvariable=self.page_title_var, bg=C["bg"], fg=C["gold"],
                     anchor="w", font=(self.F_TITLE, 22)).pack(fill="x")
            tk.Label(head, textvariable=self.page_sub_var, bg=C["bg"], fg=C["text"],
                     anchor="w", font=(self.F_UI, 10)).pack(fill="x", pady=(1, 0))
            tk.Label(head, textvariable=self.page_quote_var, bg=C["bg"], fg=C["muted"],
                     anchor="w", font=(self.F_UI, 9)).pack(fill="x", pady=(2, 0))
            tk.Frame(self._main, bg=C["border"], height=1).pack(
                fill="x", padx=24, pady=(8, 0))

        if self._show_footer:
            foot = tk.Frame(self._main, bg=C["bg"])
            foot.pack(side="bottom", fill="x", padx=24, pady=12)
            self.foot_status = tk.Label(
                foot, text="卷宗已合上。", bg=C["bg"], fg=C["muted"],
                anchor="w", font=(self.F_UI, 9))
            self.foot_status.pack(side="left", fill="x", expand=True)
            self.save_btn = self._button(foot, "记入卷宗", self.save, primary=True)
            self.save_btn.pack(side="right", padx=(10, 0))
            self.cancel_btn = self._button(foot, "收回符纸", self._cancel)
            self.cancel_btn.pack(side="right")

        self._content = tk.Frame(self._main, bg=C["bg"])
        self._content.pack(fill="both", expand=True, padx=14, pady=(8, 0))

    # --------------------------------------------------------------- widgets
    def _button(self, parent, text, command, primary=False, small=False):
        C = self.C
        return tk.Button(
            parent, text=text, command=command,
            bg=C["accent"] if primary else C["panel2"],
            fg="#ffffff" if primary else C["text"],
            activebackground=C["accent_dark"] if primary else C["border"],
            activeforeground="#ffffff" if primary else C["gold"],
            relief="flat", bd=0, cursor="hand2",
            padx=12 if small else 18, pady=4 if small else 6,
            font=(self.F_UI, 9 if small else 10, "bold" if primary else "normal"))

    def _entry(self, parent, var, show=None):
        return ttk.Entry(parent, textvariable=var, show=show or "")

    def _combo(self, parent, var, values, readonly=True, width=26):
        return ttk.Combobox(parent, textvariable=var, values=values,
                            state="readonly" if readonly else "normal", width=width)

    def _spin(self, parent, var, lo, hi, inc=1, width=6):
        return ttk.Spinbox(parent, from_=lo, to=hi, increment=inc,
                           textvariable=var, width=width)

    def _toggle(self, parent, text: str, var, bg=None, command=None):
        C = self.C
        return toggle.CheckToggle(
            parent, text, var, bg=bg or C["panel"], fg=C["text"],
            muted=C["muted"], gold=C["gold"], accent=C["accent"],
            font_ui=self.F_UI, command=command)

    def _rule_card(self, parent, value: str, title: str, sub: str) -> tk.Frame:
        C = self.C
        card = tk.Frame(parent, bg=C["panel"], highlightbackground=C["border"],
                        highlightthickness=1, cursor="hand2", padx=12, pady=8)
        mark = tk.Label(card, text="○", bg=C["panel"], fg=C["muted"],
                        font=(self.F_UI, 13, "bold"))
        mark.pack(side="left", padx=(0, 8))
        text = tk.Frame(card, bg=C["panel"])
        text.pack(side="left", fill="x", expand=True)
        t1 = tk.Label(text, text=title, bg=C["panel"], fg=C["text"],
                      anchor="w", font=(self.F_UI, 10, "bold"))
        t1.pack(fill="x")
        t2 = tk.Label(text, text=sub, bg=C["panel"], fg=C["muted"],
                      anchor="w", font=(self.F_UI, 8))
        t2.pack(fill="x")
        for w in (card, mark, text, t1, t2):
            w.bind("<Button-1>", lambda _e, v=value: self.v_return_policy.set(v))
        return card

    def _render_rules(self) -> None:
        C = self.C
        current = str(self.v_return_policy.get() or "respect_manual_nav")
        for value, card, mark, title, sub in getattr(self, "_rule_widgets", []):
            on = current == value
            bg = C["panel2"] if on else C["panel"]
            card.configure(bg=bg, highlightbackground=C["gold"] if on else C["border"],
                           highlightthickness=2 if on else 1)
            mark.configure(text="√" if on else "○",
                           bg=bg, fg=C["gold"] if on else C["muted"])
            title.configure(bg=bg, fg=C["gold"] if on else C["text"])
            sub.configure(bg=bg)

    def _on_panel_transparency(self, value) -> None:
        try:
            val = max(0, min(60, int(float(value))))
        except Exception:
            val = 20
        try:
            self.v_panel_text.set(f"{val}%")
        except Exception:
            pass
        # 只做临时预览：主体立即变化，但不写配置。
        # 只有「记入卷宗」才落盘；收回符纸/关窗会恢复原值。
        try:
            self.ctx.preview_panel_transparency(val)
        except Exception:
            pass

    def _on_snow_amount(self, value) -> None:
        try:
            val = max(1, min(100, int(float(value))))
        except Exception:
            val = 40
        try:
            self.v_snow_text.set(f"{snow.tier_of(val)} · {val}")
        except Exception:
            pass
        try:
            self.ctx.preview_snow_amount(val)
        except Exception:
            pass

    def _on_snow_saver(self) -> None:
        try:
            self.ctx.preview_snow_saver(bool(self.v_snow_saver.get()))
        except Exception:
            pass

    def _set_snow_power_text(self) -> None:
        try:
            on = bool(self.ctx.snow_power_on())
        except Exception:
            on = False
        try:
            self.v_snow_power.set(
                "紫：Windows 省电已开——雪见自动降到 30fps。" if on
                else "Windows 省电未开；关掉本开关才是 60fps。")
            self._snow_power_lbl.configure(
                fg=self.C["warn"] if on else self.C["muted"])
        except Exception:
            pass

    def _resync_snow(self) -> None:
        try:
            self.ctx.snow_resync()
            self._set_status("紫：正在向外界对时……", self.C["muted"])
        except Exception:
            return
        try:
            self._snow_refresh_job = self.after(3000, self._refresh_snow)
        except Exception:
            pass

    def _refresh_snow(self) -> None:
        self._snow_refresh_job = None
        if self._closed:
            return
        try:
            snap = self.ctx.snow_snapshot(refresh=True)
        except Exception:
            return
        state = str((snap or {}).get("state") or "unverified")
        try:
            self.v_snow_label.set(str(snap.get("label") or ""))
            self.v_snow_sub.set(str(snap.get("sub") or ""))
            self.v_snow_trust.set(
                f"授时 · {snap.get('source_label', '待对时')}　{snap.get('time_text', '—')}")
            self._snow_open = state == "open"
            self._snow_scale.set_enabled(self._snow_open)
            self._snow_note.configure(
                text="灵梦：雪大点，作弊的心也凉快点。" if self._snow_open
                else "灵梦：冬天不给雪，紫会把境界冻上哦。")
            self._set_snow_power_text()
            self._set_status(
                "紫：对上了。" if snap.get("trusted") else "紫：还是对不上，雪见先歇着。",
                self.C["ok"] if snap.get("trusted") else self.C["warn"])
        except Exception:
            pass

    def _card(self, parent, title: str, desc: str = "") -> tk.Frame:
        C = self.C
        card = tk.Frame(parent, bg=C["panel"], highlightbackground=C["border"],
                        highlightthickness=1)
        card.pack(fill="x", pady=(0, 12))
        inner = tk.Frame(card, bg=C["panel"], padx=16, pady=12)
        inner.pack(fill="x")
        tk.Label(inner, text=f"✦  {title}", bg=C["panel"], fg=C["gold"],
                 anchor="w", font=(self.F_TITLE, 13)).pack(fill="x")
        if desc:
            tk.Label(inner, text=desc, bg=C["panel"], fg=C["muted"],
                     anchor="w", font=(self.F_UI, 9)).pack(fill="x", pady=(1, 6))
        grid = tk.Frame(inner, bg=C["panel"])
        grid.pack(fill="x", pady=(3, 0))
        grid.columnconfigure(1, weight=1)
        return grid

    def _add_row(self, grid, row: int, primary: str, secondary: str,
                 widget, hint: str = "", sticky: str = "ew"):
        C = self.C
        lab = tk.Frame(grid, bg=C["panel"])
        lab.grid(row=row, column=0, sticky="ne", padx=(0, 12), pady=5)
        tk.Label(lab, text=primary, bg=C["panel"], fg=C["text"], anchor="e",
                 font=(self.F_UI, 10, "bold")).pack(fill="x")
        if secondary:
            tk.Label(lab, text=secondary, bg=C["panel"], fg=C["muted"], anchor="e",
                     font=(self.F_UI, 8)).pack(fill="x")
        widget.grid(row=row, column=1, sticky=sticky, pady=4)
        if hint:
            tk.Label(grid, text=hint, bg=C["panel"], fg=C["muted"], anchor="w",
                     justify="left", wraplength=190,
                     font=(self.F_UI, 8)).grid(row=row, column=2, sticky="w",
                                               padx=(10, 0), pady=4)

    def _note(self, parent, text: str, color: str | None = None):
        C = self.C
        return tk.Label(parent, text=text, bg=C["bg"], fg=color or C["muted"],
                        anchor="w", justify="left", wraplength=720,
                        font=(self.F_UI, 9))

    def _bind_wheel(self, canvas: tk.Canvas) -> None:
        def _wheel(e):
            canvas.yview_scroll(int(-e.delta / 120), "units")

        def _walk(w):
            w.bind("<MouseWheel>", _wheel)
            for ch in w.winfo_children():
                _walk(ch)

        _walk(canvas)

    # ----------------------------------------------------------------- pages
    def _make_page(self, key: str, builder) -> None:
        C = self.C
        outer = tk.Frame(self._content, bg=C["bg"])
        canvas = tk.Canvas(outer, bg=C["bg"], highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        body = tk.Frame(canvas, bg=C["bg"], padx=18, pady=4)
        win = canvas.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        self._pages[key] = outer
        self._canvases[key] = canvas
        builder(body)
        self._bind_wheel(canvas)

    def _build_pages(self) -> None:
        self._make_page("contract", self._page_contract)
        self._make_page("capture", self._page_capture)
        self._make_page("auto", self._page_auto)
        self._make_page("look", self._page_look)
        self._make_page("usage", self._page_usage)
        self._make_page("about", self._page_about)

    @property
    def page_keys(self) -> tuple[str, ...]:
        return tuple(self._pages)

    def show_page(self, key: str) -> None:
        if key not in self._pages:
            return
        for k, w in self._pages.items():
            if k == key:
                w.pack(fill="both", expand=True)
            else:
                w.pack_forget()
        title = next((n[1] for n in NAV if n[0] == key), key)
        sub = next((n[2] for n in NAV if n[0] == key), "")
        self.page_title_var.set(title)
        self.page_sub_var.set(sub)
        self.page_quote_var.set(QUOTES.get(key, ""))
        self.current_page = key
        for k, (item, bar, txt, t1, t2) in self._nav_items.items():
            active = k == key
            bg = self.C["panel2"] if active else self.C["panel"]
            item.configure(bg=bg)
            bar.configure(bg=self.C["accent"] if active else self.C["panel"])
            for wdg in (item, txt, t1, t2):
                wdg.configure(bg=bg)
            t1.configure(fg=self.C["gold"] if active else self.C["text"])

    # ------------------------------------------------------------------ page 1
    def _page_contract(self, body: tk.Frame) -> None:
        C = self.C
        g = self._card(body, "契约与坐标", "模型平台、接口地址与通行密钥")
        prov = self._combo(g, self.v_provider, [n for n, _ in llm.PROVIDER_PRESETS])
        prov.bind("<<ComboboxSelected>>", self._on_provider)
        self._add_row(g, 0, "结界来源", "模型平台", prov, "DeepSeek / OpenAI / 智谱 / 通义")
        self._add_row(g, 1, "术式坐标", "Base URL", self._entry(g, self.v_base),
                      "接口地址，末尾一般不带 /")
        key_row = tk.Frame(g, bg=C["panel"])
        key_entry = self._entry(key_row, self.v_key, show="•")
        key_entry.pack(side="left", fill="x", expand=True)
        show_var = tk.BooleanVar(master=self, value=False)
        self._toggle(key_row, "显示", show_var,
                     command=lambda: key_entry.configure(
                         show="" if show_var.get() else "•")
                     ).pack(side="left", padx=(8, 0))
        self._add_row(g, 2, "通行密钥", "API Key", key_row, "DPAPI 加密保存在本机")

        g2 = self._card(body, "式神选择", "主模型、视觉模型与推理强度")
        model_row = tk.Frame(g2, bg=C["panel"])
        model_row.columnconfigure(0, weight=1)
        self.model_box = self._combo(model_row, self.v_model, list(self._models),
                                     readonly=False, width=30)
        self.model_box.grid(row=0, column=0, sticky="ew")
        self._button(model_row, "去名录翻一翻", self.refresh_models,
                     small=True).grid(row=0, column=1, padx=(8, 0))
        self._add_row(g2, 0, "退治式神", "答题模型", model_row, "主要写答案的模型")
        self.vision_box = self._combo(
            g2, self.v_vision, ["（使用答题模型）"] + list(self._models), width=30)
        self._add_row(g2, 1, "读图式神", "视觉模型", self.vision_box,
                      "识图用；也可沿用主模型")
        self._add_row(g2, 2, "读图坐标", "视觉 Base URL",
                      self._entry(g2, self.v_vision_base), "留空 = 用主接口")
        vk_row = tk.Frame(g2, bg=C["panel"])
        vk_entry = self._entry(vk_row, self.v_vision_key, show="•")
        vk_entry.pack(side="left", fill="x", expand=True)
        vk_show = tk.BooleanVar(master=self, value=False)
        self._toggle(vk_row, "显示", vk_show,
                     command=lambda: vk_entry.configure(
                         show="" if vk_show.get() else "•")
                     ).pack(side="left", padx=(8, 0))
        self._add_row(g2, 3, "读图密钥", "视觉 Key", vk_row, "留空 = 用主 Key")
        self._add_row(g2, 4, "灵力强度", "推理强度",
                      self._combo(g2, self.v_effort,
                                  [label for label, _ in llm.EFFORT_OPTIONS], width=24),
                      "越高越慢，通常越稳")

        g3 = self._card(body, "附加咒文", "透传给接口的额外 JSON")
        self._add_row(g3, 0, "附加咒文", "extra JSON", self._entry(g3, self.v_extra),
                      "可留空；必须是 JSON 对象")

        g4 = self._card(body, "连接检查", "确认坐标与式神都能应答")
        row = tk.Frame(g4, bg=C["panel"])
        self.test_btn = self._button(row, "试探式神", self.test_connection, primary=True)
        self.test_btn.pack(side="left")
        self._button(row, "去名录翻一翻", self.refresh_models, small=True).pack(
            side="left", padx=(8, 0))
        self._add_row(g4, 0, "试探", "测试连接", row, "只拉模型列表，不写题")
        tk.Label(g4, textvariable=self.v_conn, bg=C["panel"], fg=C["muted"],
                 anchor="w", justify="left", wraplength=650,
                 font=(self.F_UI, 9)).grid(row=1, column=0, columnspan=3,
                                           sticky="w", pady=(4, 0))

        self._sync_provider_from_base()
        try:
            self.ctx.bind_model_widgets(
                self.model_box, self.v_model, self.vision_box, self.v_key, self.v_base)
        except Exception:
            pass

    # ------------------------------------------------------------------ page 2
    def _page_capture(self, body: tk.Frame) -> None:
        C = self.C
        g = self._card(body, "读符方式", "题目怎么被看懂")
        self._add_row(g, 0, "读符方式", "OCR / 视觉",
                      self._combo(g, self.v_ocr, ["自动", "视觉模型", "本地 OCR"]),
                      "自动 = 视觉优先，失败转本地")
        row = tk.Frame(g, bg=C["panel"])
        tk.Label(row, text="温度", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left", padx=(0, 4))
        self._spin(row, self.v_temp, 0.0, 2.0, 0.1, 5).pack(side="left")
        self._add_row(g, 1, "译符", "翻译温度", row, "翻译开关在『外观 → 退治台面板』")

        g2 = self._card(body, "抽符与结界", "截屏方式、自动监视与剪贴板")
        self._add_row(g2, 0, "抽符方式", "截图方式",
                      self._combo(g2, self.v_method,
                                  ["屏幕抓取（所见即所得）",
                                   "后台抓取（可抓被遮挡窗口）"], width=30),
                      "后台抓取可抓被遮挡窗口")
        rowm = tk.Frame(g2, bg=C["panel"])
        self._toggle(rowm, "截图时本窗口自动让位", self.v_minimize).pack(side="left")
        self._add_row(g2, 1, "结界遮蔽", "截图时让位", rowm, "避免把自己的窗口截进去")

        rowauto = tk.Frame(g2, bg=C["panel"])
        for text, var, lo, hi, inc, w in (
            ("间隔", self.v_interval, 0.5, 600.0, 0.5, 6),
            ("静置", self.v_settle, 0.0, 600.0, 0.2, 6),
            ("阈值", self.v_threshold, 0.0, 100.0, 0.2, 6),
        ):
            tk.Label(rowauto, text=text, bg=C["panel"], fg=C["muted"],
                     font=(self.F_UI, 9)).pack(side="left", padx=(0, 4))
            self._spin(rowauto, var, lo, hi, inc, w).pack(side="left", padx=(0, 12))
        self._add_row(g2, 2, "自动监视", "间隔 / 静置 / 阈值", rowauto,
                      "间隔、静置单位秒；阈值是画面变化分数")

        rowclip = tk.Frame(g2, bg=C["panel"])
        self._toggle(rowclip, "剪贴板自动识别（Win+Shift+S）",
                     self.v_clip).pack(side="left")
        self._add_row(g2, 3, "剪贴符纸", "剪贴板识别", rowclip, "截图后自动读剪贴板")
        rowb = tk.Frame(g2, bg=C["panel"])
        self._toggle(rowb, "自动监听只扫浏览器前台",
                     self.v_browser).pack(side="left")
        self._add_row(g2, 4, "结界范围", "只扫浏览器", rowb, "避免误识别其他窗口")

        self._note(body, "这一页只改识别与截屏偏好，不改动自动答题的求解代码。",
                   C["muted"]).pack(anchor="w", pady=(0, 8))

    # ------------------------------------------------------------------ page 3
    def _page_auto(self, body: tk.Frame) -> None:
        C = self.C
        # 答题模式：两边配置分别保存，默认保持 Pearson。
        mode_card = tk.Frame(body, bg=C["panel"], highlightbackground=C["border"],
                             highlightthickness=1)
        mode_card.pack(fill="x", pady=(0, 12))
        mode_inner = tk.Frame(mode_card, bg=C["panel"], padx=16, pady=12)
        mode_inner.pack(fill="x")
        tk.Label(mode_inner, text="✦  试炼场 · 答题模式", bg=C["panel"], fg=C["gold"],
                 anchor="w", font=(self.F_TITLE, 13)).pack(fill="x")
        tk.Label(mode_inner,
                 text="选择本次要退治的平台；两边设置互不覆盖，默认仍是 Pearson。",
                 bg=C["panel"], fg=C["muted"], anchor="w",
                 font=(self.F_UI, 9)).pack(fill="x", pady=(1, 6))
        modes = tk.Frame(mode_inner, bg=C["panel"])
        modes.pack(fill="x", pady=(2, 0))
        self._mode_widgets = []
        mode_specs = (
            ("pearson", "Pearson / 培生", "现有培生作业、测验、考试答题。", ""),
            ("chaoxing", "超星学习通", "章节联合自动答题：播放视频、填写并提交普通知识测试；考试/未知页面停下。", "实验室项目"),
        )
        for idx, (value, title, sub, badge_text) in enumerate(mode_specs):
            card = tk.Frame(modes, bg=C["panel"], highlightbackground=C["border"],
                            highlightthickness=1, cursor="hand2", padx=12, pady=8)
            card.pack(side="left", fill="x", expand=True,
                      padx=(0, 10) if idx == 0 else (0, 0))
            mark = tk.Label(card, text="○", bg=C["panel"], fg=C["muted"],
                            font=(self.F_UI, 13, "bold"))
            mark.pack(side="left", padx=(0, 8))
            text = tk.Frame(card, bg=C["panel"])
            text.pack(side="left", fill="x", expand=True)
            head = tk.Frame(text, bg=C["panel"])
            head.pack(fill="x")
            title_lbl = tk.Label(head, text=title, bg=C["panel"], fg=C["text"],
                                 anchor="w", font=(self.F_UI, 10, "bold"))
            title_lbl.pack(side="left")
            badge_lbl = None
            if badge_text:
                badge_lbl = tk.Label(head, text=badge_text, bg="#4a2d1f", fg=C["gold"],
                                     anchor="w", padx=6, pady=1,
                                     font=(self.F_UI, 8, "bold"))
                badge_lbl.pack(side="left", padx=(8, 0))
            sub_lbl = tk.Label(text, text=sub, bg=C["panel"], fg=C["muted"],
                               anchor="w", justify="left", font=(self.F_UI, 8),
                               wraplength=290)
            sub_lbl.pack(fill="x", pady=(2, 0))
            widgets_to_bind = [card, mark, text, head, title_lbl, sub_lbl]
            if badge_lbl is not None:
                widgets_to_bind.append(badge_lbl)
            for w in widgets_to_bind:
                w.bind("<Button-1>", lambda _e, v=value: self.v_answer_mode.set(v))
            self._mode_widgets.append((value, card, mark, title_lbl, sub_lbl,
                                       badge_lbl, text, head))

        self._pearson_frame = tk.Frame(body, bg=C["bg"])
        self._chaoxing_frame = tk.Frame(body, bg=C["bg"])

        g = self._card(self._pearson_frame, "结界入口", "Pearson 答题浏览器与起始页面")
        roww = tk.Frame(g, bg=C["panel"])
        tk.Label(roww, text="调试端口", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left")
        self._spin(roww, self.v_port, 1024, 65535, 1, 8).pack(side="left", padx=(6, 0))
        self._add_row(g, 0, "结界入口", "调试端口", roww, "对应『启动答题浏览器.bat』")
        self._add_row(g, 1, "入口坐标", "起始网址",
                      self._entry(g, self.v_start_url), "点『张开结界』时打开这个页面")

        g2 = self._card(self._pearson_frame, "退治偏好", "只影响入口与做题偏好")
        row = tk.Frame(g2, bg=C["panel"])
        self._toggle(row, "答错也继续下一题", self.v_continue).pack(side="left")
        self._add_row(g2, 0, "退治", "答错继续", row, "全自动仍需手动点『开始退治』")

        g3 = self._card(self._pearson_frame, "退治定则", "残题必返 / 既行不返，二择其一")
        rules = tk.Frame(g3, bg=C["panel"])
        rules.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 2))
        self._rule_widgets = []
        for value, title, sub in (
            ("return_unanswered", "残题必返", "未答之题，自动追回；保留原来的追题行为。"),
            ("respect_manual_nav", "既行不返", "已翻之页，不再回拉；手动切题后不自动跳回。"),
        ):
            card = self._rule_card(rules, value, title, sub)
            card.pack(side="left", fill="x", expand=True, padx=(0, 10))
            self._rule_widgets.append((value, card, card.winfo_children()[0],
                                       card.winfo_children()[1].winfo_children()[0],
                                       card.winfo_children()[1].winfo_children()[1]))
        self.v_return_policy.trace_add(
            "write", lambda *_a: self._render_rules())
        self._render_rules()
        self._note(g3, "紫：既行不返是默认；残题只入账，不再替你翻回去。",
                   C["muted"]).grid(row=1, column=0, columnspan=3,
                                    sticky="w", pady=(2, 0))

        self._note(self._pearson_frame,
                   "咲夜：这里的改动只影响 Pearson 入口和偏好，不会替你多点一次 Check。",
                   C["muted"]).pack(anchor="w", pady=(0, 8))

        # ---------------------------------------------------- 超星学习通（实验室项目）
        cx = self._card(
            self._chaoxing_frame,
            "超星学习通 · 实验结界",
            "独立浏览器、手动登录；『开始退治』进入章节联合：自动填写并提交本页普通知识测试",
        )
        self._add_row(
            cx, 0, "起始页面", "超星入口",
            self._entry(cx, self.v_cx_start_url),
            "默认 https://i.chaoxing.com/base；请在里面手动扫码登录",
        )
        self._add_row(
            cx, 1, "调试端口", "独立端口",
            self._spin(cx, self.v_cx_port, 1024, 65535, 1, 8),
            "默认 9223，与 Pearson 的 9222 分开",
        )
        self._add_row(
            cx, 2, "最大重试", "模型格式错误",
            self._spin(cx, self.v_cx_retries, 0, 5, 1, 8),
            "单题模型返回无法解析时最多重试几次",
        )
        auto_row = tk.Frame(cx, bg=C["panel"])
        self._toggle(auto_row, "全部任务点完成后自动下一节", self.v_cx_auto_next).pack(side="left")
        self._add_row(
            cx, 3, "自动续跑", "章节联合模式",
            auto_row,
            "当前章节视频任务点与普通知识测试任务点都完成后，自动点击『下一节』继续处理；正式考试不自动提交",
        )
        self._note(
            self._chaoxing_frame,
            "使用独立的『启动超星答题浏览器.bat』；第一次请在打开的浏览器里手动登录学习通，"
            "程序不保存学习通密码、不读取或导出 Cookie。",
            C["muted"],
        ).pack(anchor="w", pady=(0, 4))
        self._note(
            self._chaoxing_frame,
            "实验室项目声明：答题模式只处理当前答题页，默认只填写、不保存、不提交；"
            "章节联合模式（『刷视频』）按 1.0x 正常播放当前章节视频，并自动完成/提交本页普通知识测试；"
            "支持混淆字体本地还原；开启『全部任务点完成后自动下一节』后才会继续下一节，"
            "只处理能明确识别为普通章节知识测试的任务；考试、限时或未知页面会停下并提示人工，不支持签到/直播、验证码或人脸绕过。"
            "在 Codex 设置中修改后，请重新打开符卡作业簿使设置生效。",
            C["warn"],
        ).pack(anchor="w", pady=(0, 4))
        self.v_answer_mode.trace_add("write", lambda *_a: self._render_answer_mode())
        self._render_answer_mode()

    def _render_answer_mode(self) -> None:
        C = self.C
        try:
            current = str(self.v_answer_mode.get() or "pearson")
        except Exception:
            current = "pearson"
        if current not in ("pearson", "chaoxing"):
            current = "pearson"
        for value, card, mark, title_lbl, sub_lbl, badge_lbl, text, head in getattr(self, "_mode_widgets", []):
            on = current == value
            bg = C["panel2"] if on else C["panel"]
            card.configure(bg=bg, highlightbackground=C["gold"] if on else C["border"],
                           highlightthickness=2 if on else 1)
            for w in (card, mark, text, head, title_lbl, sub_lbl):
                w.configure(bg=bg)
            mark.configure(text="√" if on else "○", fg=C["gold"] if on else C["muted"])
            title_lbl.configure(fg=C["gold"] if on else C["text"])
            if badge_lbl is not None:
                badge_lbl.configure(bg="#4a2d1f" if on else "#34251f",
                                    fg=C["gold"] if on else C["muted"])
        for frame, active in (
            (getattr(self, "_pearson_frame", None), current == "pearson"),
            (getattr(self, "_chaoxing_frame", None), current == "chaoxing"),
        ):
            if frame is None:
                continue
            if active:
                frame.pack(fill="x")
            else:
                frame.pack_forget()

    # ------------------------------------------------------------------ page 4
    def _page_look(self, body: tk.Frame) -> None:
        C = self.C
        g0 = self._card(body, "退治台面板", "主界面显示哪几块；保存后立即调整")
        rowsrc = tk.Frame(g0, bg=C["panel"])
        self._toggle(rowsrc, "是否显示① 魔理沙的摘录（题目誊抄）",
                     self.v_show_source).pack(side="left")
        self._add_row(g0, 0, "摘录面板", "题目誊抄", rowsrc,
                      "关闭只隐藏面板；OCR 仍会识别，答案不受影响")
        rowtrans = tk.Frame(g0, bg=C["panel"])
        self._toggle(rowtrans, "是否启用并显示② 慧音的翻译",
                     self.v_translate).pack(side="left")
        self._add_row(g0, 1, "翻译面板", "慧音的翻译", rowtrans,
                      "关闭后跳过翻译调用，直接按原题作答")
        self._note(g0, "面板会按可见顺序重新编号：①②③。", C["muted"]).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))

        g1 = self._card(body, "启动与悬浮窗", "登录自启与小窗")
        rows = tk.Frame(g1, bg=C["panel"])
        self._toggle(rows, "开机自启（登录 Windows 后自动打开）",
                     self.v_startup).pack(side="left")
        self._add_row(g1, 0, "开机自启", "登录启动", rows,
                      "走 HKCU 登录项，不需要管理员权限")
        rowf = tk.Frame(g1, bg=C["panel"])
        self._toggle(rowf, "最小化到悬浮窗（关闭/最小化时缩成小窗）",
                     self.v_float).pack(side="left")
        self._add_row(g1, 1, "悬浮窗", "关闭/最小化缩窗", rowf,
                      "小窗右键可恢复或退出；截图时自动让位")
        tk.Label(g1, textvariable=self.v_startup_state, bg=C["panel"],
                 fg=C["muted"], font=(self.F_UI, 9)).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(2, 0))
        self._note(g1, "两个都开时，登录后直接缩到悬浮窗。", C["muted"]).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))

        g = self._card(body, "绘卷主题", "主界面与启动画面的外观")
        unlocked = bool(self._config.get("theme_unlocked"))
        row = tk.Frame(g, bg=C["panel"])
        rb1 = tk.Radiobutton(
            row, text="经典", variable=self.v_theme, value=theme.THEME_CLASSIC,
            bg=C["panel"], fg=C["text"], selectcolor=C["panel2"],
            activebackground=C["panel"], activeforeground=C["gold"],
            font=(self.F_UI, 10), cursor="hand2")
        rb1.pack(side="left", padx=(0, 18))
        rb2 = tk.Radiobutton(
            row, text="晨午宵绘卷" + ("" if unlocked else "  🔒"),
            variable=self.v_theme, value=theme.THEME_NEW,
            bg=C["panel"], fg=C["text"], selectcolor=C["panel2"],
            activebackground=C["panel"], activeforeground=C["gold"],
            font=(self.F_UI, 10), cursor="hand2")
        rb2.pack(side="left")
        if not unlocked:
            rb2.configure(state="disabled")
            self.v_theme.set(theme.THEME_CLASSIC)
        self._add_row(g, 0, "绘卷", "主题", row, "新主题随时段切换主界面与启动画面")
        self._note(g, "晨午宵绘卷需要解锁；切换后需要重启主界面才能完全换装。",
                   C["muted"]).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 0))

        gt = self._card(body, "境界薄幕", "面板通透度：0% 实色，60% 最透；正文透出绘卷，文字保持清晰")
        trow = tk.Frame(gt, bg=C["panel"])
        scale = tk.Scale(
            trow, from_=0, to=60, orient="horizontal", variable=self.v_panel_transparency,
            showvalue=False, length=360, bg=C["panel"], fg=C["text"],
            troughcolor=C["panel2"], activebackground=C["gold"],
            highlightthickness=0, bd=0, sliderlength=22,
            command=self._on_panel_transparency)
        scale.pack(side="left")
        tk.Label(trow, textvariable=self.v_panel_text, bg=C["panel"], fg=C["gold"],
                 font=(self.F_MONO[0], 11, "bold")).pack(side="left", padx=(12, 0))
        self._add_row(gt, 0, "薄幕", "面板通透", trow,
                      "拖动即预览；只作用晨午宵三块面板正文")
        self._note(gt, "灵梦：通透一点好看，但别透到看不清字——文字我替你留实了。", C["muted"]).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 0))

        # 雪见：冬之结界（12/1 – 次年 2 月末自动落雪；非冬季封印）
        try:
            _snap = self.ctx.snow_snapshot()
        except Exception:
            _snap = {}
        _snow_state = str((_snap or {}).get("state") or "unverified")
        self._snow_open = _snow_state == "open"
        self.v_snow_label.set(str(_snap.get("label") or "雪见待启"))
        self.v_snow_sub.set(str(_snap.get("sub") or ""))
        self.v_snow_trust.set(
            f"授时 · {_snap.get('source_label', '待对时')}　{_snap.get('time_text', '—')}")
        gs = self._card(body, "雪见", "冬之结界：12 月 1 日 – 次年 2 月末自动落雪；非冬季封印")
        head = tk.Frame(gs, bg=C["panel"])
        tk.Label(head, textvariable=self.v_snow_label, bg=C["panel"],
                 fg=C["ok"] if self._snow_open else C["muted"],
                 font=(self.F_UI, 10, "bold")).pack(side="left")
        self._add_row(gs, 0, "节气", "冬之结界", head, "", sticky="w")
        tk.Label(gs, textvariable=self.v_snow_sub, bg=C["panel"], fg=C["muted"],
                 anchor="w", font=(self.F_UI, 9)).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(0, 2))
        srow = tk.Frame(gs, bg=C["panel"])
        self._snow_scale = _SnowSlider(
            srow, C, self.v_snow_amount, width=392, height=54,
            command=self._on_snow_amount, font_family=self.F_UI)
        self._snow_scale.pack(side="left")
        tk.Label(srow, textvariable=self.v_snow_text, bg=C["panel"], fg=C["gold"],
                 font=(self.F_MONO[0], 11, "bold")).pack(side="left", padx=(12, 0))
        self._add_row(gs, 2, "雪量", "雪花密度", srow,
                      "拖动即预览；点「记入卷宗」才生效")
        if not self._snow_open:
            self._snow_scale.set_enabled(False)
        self._snow_note = self._note(
            gs,
            "灵梦：雪大点，作弊的心也凉快点。" if self._snow_open
            else "灵梦：冬天不给雪，紫会把境界冻上哦。", C["muted"])
        self._snow_note.grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))
        save_row = tk.Frame(gs, bg=C["panel"])
        self._toggle(save_row, "雪见省电", self.v_snow_saver,
                     command=self._on_snow_saver).pack(side="left")
        tk.Label(save_row, text="最多 30fps", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left", padx=(10, 0))
        self._add_row(gs, 4, "省电", "帧率上限", save_row,
                      "关掉是 60fps；打开最多 30fps")
        self._snow_power_lbl = tk.Label(
            gs, textvariable=self.v_snow_power, bg=C["panel"], fg=C["muted"],
            anchor="w", font=(self.F_UI, 9))
        self._snow_power_lbl.grid(row=5, column=0, columnspan=3, sticky="w", pady=(0, 2))
        self._set_snow_power_text()
        trow = tk.Frame(gs, bg=C["panel"])
        tk.Label(trow, textvariable=self.v_snow_trust, bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left")
        self._button(trow, "重新对时", self._resync_snow, small=True).pack(
            side="left", padx=(10, 0))
        self._add_row(gs, 6, "授时", "博麗标准时", trow,
                      "改系统月份不计：雪见只认博麗标准时")

        g2 = self._card(body, "式神传讯", "Windows 通知与安静时段")
        self._toggle(g2, "启用式神传讯", self.v_toast).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
        flags = tk.Frame(g2, bg=C["panel"])
        for text, var in (("号外", self.v_toast_update), ("结界", self.v_toast_trial),
                          ("香火钱", self.v_toast_balance), ("退治", self.v_toast_auto)):
            self._toggle(flags, text, var).pack(side="left", padx=(0, 12))
        self._add_row(g2, 1, "栏目", "通知类型", flags, "号外 / 试用 / 余额 / 退治")
        quiet = tk.Frame(g2, bg=C["panel"])
        tk.Label(quiet, text="从", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left")
        self._spin(quiet, self.v_quiet_start, 0, 23, 1, 4).pack(side="left", padx=3)
        tk.Label(quiet, text="点到", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left")
        self._spin(quiet, self.v_quiet_end, 0, 23, 1, 4).pack(side="left", padx=3)
        tk.Label(quiet, text="点", bg=C["panel"], fg=C["muted"],
                 font=(self.F_UI, 9)).pack(side="left")
        self._add_row(g2, 2, "打盹", "安静时段", quiet, "安静时段不打扰；结界到期除外")

        from modules import sound as _sound
        ring = tk.Frame(g2, bg=C["panel"])
        self._toggle(ring, "播放自定义铃声", self.v_toast_sound).pack(
            side="left")
        self._add_row(g2, 3, "铃声", "通知铃声", ring,
                      "关闭后通知静音；文件缺失时退回系统通知音", sticky="w")

        preview = tk.Frame(g2, bg=C["panel"])
        combo = self._combo(preview, self.v_sound_preview,
                            [label for _cue, label in _sound.CUE_LABELS], width=18)
        combo.pack(side="left")
        self._button(preview, "试听", self._preview_sound, small=True).pack(
            side="left", padx=(6, 0))
        self._add_row(g2, 4, "试听", "铃声试听", preview,
                      "选一条试听，不会弹通知", sticky="w")

        self._add_row(g2, 5, "试听", "测试通知",
                      self._button(g2, "让式神传一声", self.ctx.test_toast, small=True),
                      "弹一条测试通知（含铃声）", sticky="w")

    def _preview_sound(self) -> None:
        try:
            from modules import sound as _sound

            cue = _sound.cue_for_label(self.v_sound_preview.get())
            if cue:
                _sound.play(cue)
        except Exception:
            pass

    # ------------------------------------------------------------------ page 5
    def _page_usage(self, body: tk.Frame) -> None:
        C = self.C
        g = self._card(body, "香火钱", "最近的调用与花费")
        try:
            data = usage.summary(30)
            today = data["today"]
            total = data["total"]
            text = (f"今日：{today['calls']} 次 · {today['tokens']} tokens · "
                    f"¥{today['cost']:.4f}    累计：{total['calls']} 次 · "
                    f"{total['tokens']} tokens · ¥{total['cost']:.4f}")
        except Exception as e:
            text = f"账本读取失败：{e}"
        tk.Label(g, text=text, bg=C["panel"], fg=C["text"], anchor="w",
                 justify="left", wraplength=680,
                 font=(self.F_UI, 10)).grid(row=0, column=0, columnspan=3,
                                            sticky="w", pady=(0, 8))
        row = tk.Frame(g, bg=C["panel"])
        has_usage = self._supports("supports_usage")
        if has_usage:
            self._button(row, "打开账本", self.ctx.open_usage, primary=True).pack(side="left")
        self.balance_btn = self._button(row, "清点赛钱箱", self._do_balance, small=True)
        self.balance_btn.pack(side="left", padx=(8, 0) if has_usage else (0, 0))
        self._add_row(g, 1, "账本", "明细与导出", row, "打开完整账本，可导出 CSV")
        tk.Label(g, textvariable=self.v_balance, bg=C["panel"], fg=C["muted"],
                 anchor="w", justify="left", wraplength=680,
                 font=(self.F_UI, 9)).grid(row=2, column=0, columnspan=3,
                                           sticky="w", pady=(6, 0))
        self._note(body, "灵梦：账本只记在本机；清空或导出都在『打开账本』里。",
                   C["muted"]).pack(anchor="w", pady=(0, 8))

    # ------------------------------------------------------------------ page 6
    def _page_about(self, body: tk.Frame) -> None:
        C = self.C
        g = self._card(body, "神社登记", "授权、机器码与激活")
        auth_text, auth_color, machine, auth_state = self._auth_info()
        row = tk.Frame(g, bg=C["panel"])
        try:
            logo_name = "license_ok" if auth_state == "licensed" else "license_no"
            logo_path = os.path.join(_ASSETS, "license", f"{logo_name}.png")
            _im = Image.open(logo_path).convert("RGBA").resize((96, 96), Image.LANCZOS)
            self._license_logo_ref = ImageTk.PhotoImage(_im)
            tk.Label(row, image=self._license_logo_ref, bg=C["panel"], bd=0).pack(
                side="left", padx=(0, 10))
        except Exception:
            pass
        tk.Label(row, text=auth_text, bg=C["panel"], fg=auth_color,
                 font=(self.F_UI, 9)).pack(side="left")
        if self._supports("supports_activation"):
            self._button(row, "查看许可", self.ctx.open_activation, small=True).pack(
                side="left", padx=(10, 0))
        self._button(row, "复制灵符", lambda: self._copy_machine(machine), small=True).pack(
            side="left", padx=(6, 0))
        self._add_row(g, 0, "登记", "授权状态", row, "永久许可 / 试用 / 未登记")
        self._add_row(g, 1, "本机灵符", "机器码",
                      tk.Label(g, text=machine, bg=C["panel"], fg=C["gold"],
                               anchor="w", font=(self.F_MONO[0], 9)),
                      "激活时把这段完整交给神社")

        g3 = self._card(body, "文文的号外", "更新由符卡 Codex 统一管理")
        note = tk.Frame(g3, bg=C["panel"])
        tk.Label(
            note,
            text=("符卡 Codex 版本中，作业簿不再自行检查、下载或安装更新，"
                  "避免旧版更新器覆盖 Codex 的集成与兼容性调整。\n"
                  "自动检查、检查渠道、检查间隔、新版本通知、封笔与下载线程都在"
                  "符卡 Codex 的设置 → 设置目标程序「Codex」→ 统一更新 中。"),
            bg=C["panel"], fg=C["muted"], font=(self.F_UI, 9),
            justify="left", anchor="w", wraplength=780,
        ).pack(side="left", fill="x", expand=True)
        self._add_row(g3, 0, "更新", "统一更新", note,
                      "两册书的版本随符卡 Codex 一起发布和更新")

    # ------------------------------------------------------------- callbacks
    def _sync_provider_from_base(self) -> None:
        base = self.v_base.get().rstrip("/")
        for name, preset in llm.PROVIDER_PRESETS:
            if base == preset.rstrip("/"):
                self.v_provider.set(name)
                return

    def _on_provider(self, _ev=None) -> None:
        old_base = self.v_base.get().strip().rstrip("/")
        for name, preset in llm.PROVIDER_PRESETS:
            if name != self.v_provider.get():
                continue
            self.v_base.set(preset)
            if preset.rstrip("/") == old_base:
                return
            self.v_model.set("")
            self._models = []
            try:
                self.model_box.configure(values=[])
            except Exception:
                pass
            self._set_conn("紫：结界来源换了，先重新拉一次式神名单。", self.C["muted"])
            if self.v_key.get().strip():
                try:
                    self.after(250, self.refresh_models)
                except Exception:
                    pass
            return

    def _auto_fetch_models(self) -> None:
        self._auto_fetch_job = None
        if self._closed:
            return
        if self.v_base.get().strip() and self.v_key.get().strip():
            self.refresh_models(silent=True)

    def refresh_models(self, silent: bool = False) -> None:
        if self._closed or self._models_busy:
            return
        base = self.v_base.get().strip()
        key = self.v_key.get().strip()
        if not base or not key:
            self._set_conn("魔理沙：坐标和通行密钥都没填，名录翻不开。", self.C["warn"])
            return
        self._models_busy = True
        self._set_test_btn_state("disabled")
        if not silent:
            self._set_conn("魔理沙：去名录里翻一翻…", self.C["muted"])

        def work():
            try:
                models = self.ctx.fetch_models(base, key)
            except Exception as e:
                self._q.put(("models_err", str(e)))
                return
            self._q.put(("models_ok", list(models or [])))

        threading.Thread(target=work, daemon=True).start()
        self._ensure_poll()

    def _ensure_poll(self) -> None:
        if self._closed or self._poll_job is not None:
            return
        try:
            self._poll_job = self.after(120, self._poll_jobs)
        except Exception:
            self._poll_job = None

    def _poll_jobs(self) -> None:
        self._poll_job = None
        if self._closed:
            return
        while True:
            try:
                kind, payload = self._q.get_nowait()
            except queue.Empty:
                break
            if kind == "models_ok":
                self._handle_models_ok(payload)
            elif kind == "models_err":
                self._handle_models_err(payload)
            elif kind == "balance":
                self._handle_balance(payload[0], payload[1])
        if not self._closed and (self._models_busy or self._balance_busy):
            self._ensure_poll()

    def _handle_models_ok(self, models: list) -> None:
        self._models_busy = False
        self._set_test_btn_state("normal")
        self._models = list(models or [])
        try:
            self.model_box.configure(values=self._models)
            self.vision_box.configure(values=["（使用答题模型）"] + self._models)
        except Exception:
            pass
        try:
            self.ctx.models_loaded(list(self._models))
        except Exception:
            pass
        self._set_conn(f"慧音：式神回应了，名录上有 {len(self._models)} 位。",
                       self.C["ok"])

    def _handle_models_err(self, message: str) -> None:
        self._models_busy = False
        self._set_test_btn_state("normal")
        self._set_conn(f"魔理沙：式神没应声——{message}", self.C["err"])

    def _set_test_btn_state(self, state: str) -> None:
        try:
            self.test_btn.configure(state=state)
        except Exception:
            pass

    def test_connection(self) -> None:
        self.refresh_models()

    def _do_balance(self) -> None:
        if self._closed or self._balance_busy:
            return
        self._balance_busy = True
        try:
            self.balance_btn.configure(state="disabled")
        except Exception:
            pass
        self.v_balance.set("灵梦：正在清点赛钱箱…")
        key = self.v_key.get().strip()
        base = self.v_base.get().strip()

        def done(text: str, ok: bool) -> None:
            self._q.put(("balance", (str(text), bool(ok))))

        try:
            self.ctx.check_balance(key, base, done)
        except Exception as exc:
            done(f"灵梦：翻赛钱箱失败——{exc}", False)
        self._ensure_poll()

    def _handle_balance(self, text: str, ok: bool) -> None:
        self._balance_busy = False
        self.v_balance.set(text)
        try:
            self.balance_btn.configure(state="normal")
        except Exception:
            pass

    def _set_conn(self, text: str, color: str) -> None:
        try:
            self.v_conn.set(text)
        except Exception:
            pass

    def _auth_info(self) -> tuple[str, str, str, str]:
        C = self.C
        try:
            text, state, machine = self.ctx.license_info()
        except Exception as e:
            return f"授权检查失败：{e}", C["err"], "-", "tampered"
        color = C["ok"] if state == "licensed" else (
            C["warn"] if state == "trial" else C["err"])
        return text, color, machine, state

    def _copy_machine(self, machine: str) -> None:
        try:
            from modules import clipboard

            clipboard.copy_text(machine)
            self._set_status("灵梦：本机灵符已抄进剪贴板。", self.C["ok"])
        except Exception as e:
            self._set_status(f"复制失败：{e}", self.C["err"])

    def _open_onboarding(self) -> None:
        try:
            self.ctx.open_onboarding()
        except Exception:
            pass

    # --------------------------------------------------------------- dirty
    def _wire_dirty(self) -> None:
        for var in self._all_vars:
            try:
                var.trace_add("write", lambda *_a: self._on_change())
            except Exception:
                pass

    def _on_change(self) -> None:
        if self._loading or self._closed:
            return
        if not self._dirty:
            self._dirty = True
            self._set_status("卷宗还有未保存的改动。", self.C["warn"])

    def _values(self) -> tuple:
        out = []
        for var in self._all_vars:
            try:
                out.append(str(var.get()))
            except Exception:
                out.append("")
        return tuple(out)

    def is_dirty(self) -> bool:
        return bool(self._dirty)

    @property
    def has_unsaved_changes(self) -> bool:
        return bool(self._dirty)

    @property
    def status_text(self) -> str:
        return self._status_text

    def _set_status(self, text: str, color: str) -> None:
        self._status_text = text
        try:
            if self.foot_status is not None:
                self.foot_status.configure(text=text, fg=color)
        except Exception:
            pass

    def refresh_update_labels(self) -> None:
        try:
            self.ctx.refresh_update_labels(self.v_update_snooze, self.update_last_var)
        except Exception:
            pass

    # --------------------------------------------------------------- save
    def save(self) -> bool:
        C = self.C

        def number(var, label, default, lo, hi):
            try:
                raw = str(var.get()).strip()
            except Exception:
                return None, f"{label}不是数字"
            if not raw:
                return default, None
            try:
                val = float(raw)
            except (TypeError, ValueError):
                return None, f"{label}不是数字"
            if not (lo <= val <= hi):
                return None, f"{label}要在 {lo}–{hi} 之间"
            return val, None

        nums = {}
        errors = []
        for var, label, default, lo, hi, page in (
            (self.v_temp, "灵力温度", 0.2, 0.0, 2.0, "capture"),
            (self.v_interval, "自动监视间隔", 1.5, 0.5, 600.0, "capture"),
            (self.v_settle, "静置时间", 0.8, 0.0, 600.0, "capture"),
            (self.v_threshold, "变化阈值", 1.5, 0.0, 100.0, "capture"),
            (self.v_port, "结界端口", 9222, 1024, 65535, "auto"),
            (self.v_cx_port, "超星端口", 9223, 1024, 65535, "auto"),
            (self.v_cx_retries, "超星重试", 2, 0, 5, "auto"),
        ):
            val, err = number(var, label, default, lo, hi)
            if err:
                errors.append((err, page))
            else:
                nums[label] = val

        raw_extra = self.v_extra.get().strip()
        if raw_extra:
            try:
                obj = json.loads(raw_extra)
                if not isinstance(obj, dict):
                    errors.append(("附加咒文必须是 JSON 对象", "contract"))
            except Exception:
                errors.append(("附加咒文不是合法 JSON", "contract"))

        if errors:
            msg, page = errors[0]
            self.last_error = msg
            self.show_page(page)
            self._set_status("灵梦：这几格看不懂——" + msg, C["err"])
            return False

        policy = str(self.v_return_policy.get() or "respect_manual_nav")
        if policy not in ("return_unanswered", "respect_manual_nav"):
            policy = "respect_manual_nav"
        chosen = self.v_theme.get()
        if chosen == theme.THEME_NEW and not self._config.get("theme_unlocked"):
            chosen = theme.THEME_CLASSIC
        channel_label = self.v_channel.get()
        channel_code = next(
            (code for code, label in self._channel_labels.items() if label == channel_label),
            "auto")
        interval_label = self.v_update_interval.get()
        hours = next(
            (h for h, label in self._interval_labels.items() if label == interval_label),
            None)
        try:
            custom_raw = int(self.v_update_custom.get())
        except Exception:
            custom_raw = 5
        if hours is None:
            hours = max(1, min(720, custom_raw if custom_raw > 0 else 1))
        try:
            custom = max(1, min(720, custom_raw))
        except Exception:
            custom = 5
        try:
            threads = max(1, min(32, int(self.v_update_threads.get())))
        except Exception:
            threads = 8
        try:
            transparency = max(0, min(60, int(self.v_panel_transparency.get())))
        except Exception:
            transparency = 20
        try:
            snow_amount = max(1, min(100, int(self.v_snow_amount.get())))
        except Exception:
            snow_amount = 40

        values = {
            "base_url": self.v_base.get().strip(),
            "api_key": self.v_key.get().strip(),
            "model": self.v_model.get().strip(),
            "vision_model": self.v_vision.get().strip() or "（使用答题模型）",
            "vision_base_url": self.v_vision_base.get().strip(),
            "vision_api_key": self.v_vision_key.get().strip(),
            "effort": self.v_effort.get(),
            "ocr_mode": self.v_ocr.get(),
            "translate": bool(self.v_translate.get()),
            "show_source": bool(self.v_show_source.get()),
            "startup_enabled": bool(self.v_startup.get()),
            "minimize_to_float": bool(self.v_float.get()),
            "temperature": float(nums["灵力温度"]),
            "extra_json": raw_extra,
            "capture_method": self.v_method.get(),
            "minimize_on_capture": bool(self.v_minimize.get()),
            "auto_interval": float(nums["自动监视间隔"]),
            "auto_settle": float(nums["静置时间"]),
            "auto_threshold": float(nums["变化阈值"]),
            "clipboard_on": bool(self.v_clip.get()),
            "auto_browser_only": bool(self.v_browser.get()),
            "web_port": int(nums["结界端口"]),
            "web_continue_on_wrong": bool(self.v_continue.get()),
            "web_start_url": self.v_start_url.get().strip(),
            "answer_mode": str(self.v_answer_mode.get() or "pearson"),
            "chaoxing_start_url": self.v_cx_start_url.get().strip(),
            "chaoxing_port": int(nums["超星端口"]),
            "chaoxing_max_retries": int(nums["超星重试"]),
            "chaoxing_auto_next": bool(self.v_cx_auto_next.get()),
            "web_return_policy": policy,
            "panel_transparency": transparency,
            "snow_amount": snow_amount,
            "snow_saver": bool(self.v_snow_saver.get()),
            "theme": chosen,
            "update_channel": channel_code,
            "update_enabled": bool(self.v_update_enabled.get()),
            "update_interval_hours": int(hours),
            "update_custom": custom,
            "update_max_threads": threads,
            "toast_enabled": bool(self.v_toast.get()),
            "toast_sound": bool(self.v_toast_sound.get()),
            "toast_update": bool(self.v_toast_update.get()),
            "toast_trial": bool(self.v_toast_trial.get()),
            "toast_balance": bool(self.v_toast_balance.get()),
            "toast_auto": bool(self.v_toast_auto.get()),
            "toast_quiet_start": int(self.v_quiet_start.get()),
            "toast_quiet_end": int(self.v_quiet_end.get()),
        }
        try:
            ok = bool(self.ctx.save_values(values))
        except Exception:
            ok = False
        if not ok:
            self.last_error = "保存失败"
            self._set_status(FAILED_SAVE_TEXT, C["err"])
            return False
        self.last_error = ""
        self._dirty = False
        self._snapshot = self._values()
        self._set_status("灵梦：记下了。", C["ok"])
        try:
            self.ctx.after_save(values)
        except Exception:
            pass
        return True

    # --------------------------------------------------------------- close
    def _cancel(self) -> None:
        if self._on_cancel is not None:
            try:
                self._on_cancel()
            except Exception:
                pass

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        for attr in ("_poll_job", "_auto_fetch_job", "_snow_refresh_job"):
            job = getattr(self, attr, None)
            if job:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        try:
            self.ctx.clear_previews()
        except Exception:
            pass

    def destroy(self) -> None:
        self.shutdown()
        try:
            super().destroy()
        except Exception:
            pass
