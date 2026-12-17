"""博麗神社 · 境界設定（独立设置窗口）。

界面本体已抽到 ``modules/settings_panel.py``；这里只保留：
- Toplevel 窗口壳与几何/快捷键/未保存确认；
- 面向现有 App 的 ``AppSettingsContext`` 适配器；
- 兼容旧调用点的少量转发方法（show_page / refresh_models / _refresh_snow）。

独立设置窗口与符卡 Codex 内嵌的是同一个 SettingsPanel 实现。
"""
from __future__ import annotations

import tkinter as tk

from modules import llm, theme
from modules import settings_panel as sp

# 兼容旧的导入/属性（界面本身搬到了 settings_panel）。
NAV = sp.NAV
QUOTES = sp.QUOTES
_SnowSlider = sp._SnowSlider


class AppSettingsContext:
    """把旧 App 的变量、保存流程与回调包装成 SettingsPanel 可用的服务。"""

    supports_activation = True
    supports_usage = True
    supports_onboarding = True
    supports_update_check = True

    def __init__(self, center: "SettingsCenter") -> None:
        self.center = center
        self.app = center.app
        self._pending_theme: tuple[str, str] | None = None

    # ----------------------------------------------------------- 配置
    def config_snapshot(self) -> dict:
        return dict(getattr(self.app, "cfg", None) or {})

    def load_values(self) -> dict:
        a = self.app
        cfg = getattr(a, "cfg", None) or {}

        def _int(var, default):
            try:
                return int(var.get() or default)
            except Exception:
                return default

        return {
            "base_url": a.base_var.get(),
            "api_key": a.key_var.get(),
            "model": a.model_var.get(),
            "vision_model": a.vision_var.get(),
            "vision_base_url": a.vision_base_var.get(),
            "vision_api_key": a.vision_key_var.get(),
            "effort": a.effort_var.get(),
            "ocr_mode": a.ocr_var.get(),
            "translate": bool(a.trans_var.get()),
            "show_source": bool(a.show_source_var.get()),
            "startup_enabled": bool(a.startup_enabled_var.get()),
            "minimize_to_float": bool(a.minimize_to_float_var.get()),
            "temperature": float(a.temp_var.get() or 0.2),
            "extra_json": a.extra_var.get(),
            "capture_method": a.method_var.get(),
            "minimize_on_capture": bool(a.minimize_var.get()),
            "auto_interval": float(a.interval_var.get() or 1.5),
            "auto_settle": float(a.settle_var.get() or 0.8),
            "auto_threshold": float(a.threshold_var.get() or 1.5),
            "clipboard_on": bool(a.clip_var.get()),
            "auto_browser_only": bool(a.browser_only_var.get()),
            "web_port": _int(a.web_port_var, 9222),
            "web_continue_on_wrong": bool(a.continue_wrong_var.get()),
            "web_start_url": a.start_url_var.get(),
            "web_return_policy": str(getattr(a, "web_return_policy", "respect_manual_nav")),
            "answer_mode": str(cfg.get("answer_mode") or "pearson"),
            "chaoxing_start_url": str(cfg.get("chaoxing_start_url") or "https://i.chaoxing.com/base"),
            "chaoxing_port": int(cfg.get("chaoxing_port") or 9223),
            "chaoxing_max_retries": int(cfg.get("chaoxing_max_retries") or 0),
            "chaoxing_auto_next": bool(cfg.get("chaoxing_auto_next", True)),
            "panel_transparency": _int(a.panel_transparency_var, 20),
            "snow_amount": max(1, min(100, _int(a.snow_amount_var, 40))),
            "snow_saver": bool(a.snow_saver_var.get()),
            "theme": str(cfg.get("theme", theme.THEME_CLASSIC)),
            "update_channel": a._channel_code(),
            "update_enabled": bool(a.update_enabled_var.get()),
            "update_interval_hours": a._interval_hours(),
            "update_custom": _int(a.update_custom_var, 5),
            "update_max_threads": _int(a.update_max_threads_var, 8),
            "toast_enabled": bool(a.toast_enabled_var.get()),
            "toast_sound": bool(a.toast_sound_var.get()),
            "toast_update": bool(a.toast_update_var.get()),
            "toast_trial": bool(a.toast_trial_var.get()),
            "toast_balance": bool(a.toast_balance_var.get()),
            "toast_auto": bool(a.toast_auto_var.get()),
            "toast_quiet_start": _int(a.toast_quiet_start_var, 23),
            "toast_quiet_end": _int(a.toast_quiet_end_var, 8),
        }

    def save_values(self, values: dict) -> bool:
        a = self.app
        old_startup = bool(a.startup_enabled_var.get())
        a.base_var.set(str(values.get("base_url", "")).strip())
        a.key_var.set(str(values.get("api_key", "")).strip())
        a.model_var.set(str(values.get("model", "")).strip())
        a.vision_var.set(
            str(values.get("vision_model", "")).strip() or "（使用答题模型）")
        a.vision_base_var.set(str(values.get("vision_base_url", "")).strip())
        a.vision_key_var.set(str(values.get("vision_api_key", "")).strip())
        a.effort_var.set(values.get("effort", "自动（默认）"))
        a.ocr_var.set(values.get("ocr_mode", "自动"))
        a.trans_var.set(bool(values.get("translate", True)))
        a.show_source_var.set(bool(values.get("show_source", True)))
        a.startup_enabled_var.set(bool(values.get("startup_enabled", True)))
        a.minimize_to_float_var.set(bool(values.get("minimize_to_float", True)))
        a.temp_var.set(float(values.get("temperature", 0.2)))
        a.extra_var.set(str(values.get("extra_json", "")))
        a.method_var.set(values.get("capture_method", ""))
        a.minimize_var.set(bool(values.get("minimize_on_capture", False)))
        a.interval_var.set(float(values.get("auto_interval", 1.5)))
        a.settle_var.set(float(values.get("auto_settle", 0.8)))
        a.threshold_var.set(float(values.get("auto_threshold", 1.5)))
        a.clip_var.set(bool(values.get("clipboard_on", False)))
        a.browser_only_var.set(bool(values.get("auto_browser_only", True)))
        a.web_port_var.set(int(values.get("web_port", 9222)))
        a.continue_wrong_var.set(bool(values.get("web_continue_on_wrong", True)))
        policy = str(values.get("web_return_policy", "respect_manual_nav") or "respect_manual_nav")
        if policy not in ("return_unanswered", "respect_manual_nav"):
            policy = "respect_manual_nav"
        a.web_return_policy = policy
        try:
            a.panel_transparency_var.set(
                max(0, min(60, int(values.get("panel_transparency", 20)))))
        except Exception:
            a.panel_transparency_var.set(20)
        a._panel_transparency_preview = None
        try:
            a.snow_amount_var.set(max(1, min(100, int(values.get("snow_amount", 40)))))
        except Exception:
            pass
        a._snow_amount_preview = None
        try:
            a._snow_apply_amount()
        except Exception:
            pass
        try:
            a.snow_saver_var.set(bool(values.get("snow_saver", False)))
        except Exception:
            pass
        a._snow_saver_preview = None
        try:
            a._snow_apply_saver()
        except Exception:
            pass
        a.start_url_var.set(
            str(values.get("web_start_url", "")).strip() or "https://kysu.edu")
        mode = str(values.get("answer_mode", a.cfg.get("answer_mode", "pearson")) or "pearson").strip().lower()
        if mode not in ("pearson", "chaoxing"):
            mode = "pearson"
        a.cfg["answer_mode"] = mode
        a.cfg["chaoxing_start_url"] = (
            str(values.get("chaoxing_start_url", a.cfg.get("chaoxing_start_url", "https://i.chaoxing.com/base"))).strip()
            or "https://i.chaoxing.com/base"
        )
        try:
            a.cfg["chaoxing_port"] = max(1024, min(65535, int(values.get("chaoxing_port", a.cfg.get("chaoxing_port", 9223)))))
        except Exception:
            a.cfg["chaoxing_port"] = 9223
        try:
            a.cfg["chaoxing_max_retries"] = max(0, min(5, int(values.get("chaoxing_max_retries", a.cfg.get("chaoxing_max_retries", 2)))))
        except Exception:
            a.cfg["chaoxing_max_retries"] = 2
        a.cfg["chaoxing_auto_next"] = bool(
            values.get("chaoxing_auto_next", a.cfg.get("chaoxing_auto_next", True))
        )
        channel = str(values.get("update_channel", "auto"))
        a.update_channel_var.set(
            a.CHANNEL_LABELS.get(channel, a.CHANNEL_LABELS["auto"]))
        a.update_enabled_var.set(bool(values.get("update_enabled", True)))
        hours = int(values.get("update_interval_hours", 1) or 1)
        a.update_interval_var.set(a.INTERVAL_LABELS.get(hours, "自定义"))
        try:
            a.update_custom_var.set(
                max(1, min(720, int(values.get("update_custom", 5)))))
        except Exception:
            a.update_custom_var.set(5)
        try:
            a.update_max_threads_var.set(
                max(1, min(32, int(values.get("update_max_threads", 8)))))
        except Exception:
            a.update_max_threads_var.set(8)
        a.toast_enabled_var.set(bool(values.get("toast_enabled", True)))
        a.toast_sound_var.set(bool(values.get("toast_sound", True)))
        a.toast_update_var.set(bool(values.get("toast_update", True)))
        a.toast_trial_var.set(bool(values.get("toast_trial", True)))
        a.toast_balance_var.set(bool(values.get("toast_balance", True)))
        a.toast_auto_var.set(bool(values.get("toast_auto", True)))
        a.toast_quiet_start_var.set(int(values.get("toast_quiet_start", 23)))
        a.toast_quiet_end_var.set(int(values.get("toast_quiet_end", 8)))

        chosen = str(values.get("theme", theme.THEME_CLASSIC))
        if chosen == theme.THEME_NEW and not a.cfg.get("theme_unlocked"):
            chosen = theme.THEME_CLASSIC
        old_theme = a.theme
        a.cfg["theme"] = chosen
        try:
            ok = a._save_config()
        except Exception:
            ok = False
        if not ok:
            return False
        try:
            a._apply_panel_visibility()
        except Exception:
            pass
        try:
            a._apply_theme_surfaces()
        except Exception:
            pass
        if old_startup != bool(a.startup_enabled_var.get()):
            try:
                a._sync_startup_registration()
            except Exception:
                pass
        self._pending_theme = (chosen, old_theme)
        return True

    # ----------------------------------------------------------- 服务
    def fetch_models(self, base: str, key: str) -> list[str]:
        return llm.list_models(base, key)

    def check_balance(self, key: str, base: str, done) -> None:
        self.app._check_balance_async(key, base, done)

    def license_info(self) -> tuple[str, str, str]:
        return sp.module_license_info()

    def test_toast(self) -> None:
        self.app._test_toast()

    def open_activation(self) -> None:
        self.app._open_activation()

    def open_usage(self) -> None:
        self.app._open_usage()

    def open_onboarding(self) -> None:
        self.center._destroy()
        self.app.open_onboarding(manual=True)

    def channel_labels(self) -> dict[str, str]:
        return dict(self.app.CHANNEL_LABELS)

    def interval_labels(self) -> dict[int, str]:
        return dict(self.app.INTERVAL_LABELS)

    def refresh_update_labels(self, snooze_var, last_var) -> None:
        self.app._snooze_var = snooze_var
        self.app._update_last_var = last_var
        self.app._refresh_update_labels()

    def pick_snooze(self) -> None:
        self.app._pick_snooze()

    def snooze_days(self, days: int) -> None:
        self.app._snooze_days(days)

    def check_updates(self, manual: bool = True) -> None:
        self.app._check_updates(manual=True)

    def snow_snapshot(self, refresh: bool = False) -> dict:
        return self.app._snow_snapshot(refresh=refresh)

    def snow_resync(self) -> None:
        self.app._snow_resync()

    def snow_power_on(self) -> bool:
        return bool(getattr(self.app, "_snow_win_saver", False))

    def preview_panel_transparency(self, value: int) -> None:
        self.app._panel_transparency_preview = value
        self.app._apply_theme_surfaces()

    def preview_snow_amount(self, value: int) -> None:
        self.app._snow_amount_preview = value
        self.app._snow_apply_amount()

    def preview_snow_saver(self, enabled: bool) -> None:
        self.app._snow_saver_preview = bool(enabled)
        self.app._snow_apply_saver()

    def clear_previews(self) -> None:
        a = self.app
        try:
            # 未保存的透明度预览必须撤销；已保存时 preview 已清空。
            a._panel_transparency_preview = None
            a._apply_theme_surfaces()
        except Exception:
            pass
        try:
            a._snow_amount_preview = None
            a._snow_apply_amount()
        except Exception:
            pass
        try:
            a._snow_saver_preview = None
            a._snow_apply_saver()
        except Exception:
            pass

    def after_save(self, values: dict) -> None:
        chosen, old_theme = self._pending_theme or (self.app.theme, self.app.theme)
        self.center._destroy()
        try:
            self.app._status("灵梦：记下了。", "ok")
        except Exception:
            pass
        if chosen != old_theme:
            try:
                self.app._request_theme_change(chosen)
            except Exception:
                pass

    def bind_model_widgets(self, model_box, model_var, vision_box,
                           key_var, base_var) -> None:
        a = self.app
        a._dlg_model_box = model_box
        a._dlg_model_var = model_var
        a._dlg_vision_box = vision_box
        a._dlg_key_var = key_var
        a._dlg_base_var = base_var

    def models_loaded(self, models: list[str]) -> None:
        self.app._models = list(models)

    def detach(self) -> None:
        a = self.app
        if getattr(a, "_settings_win", None) is self.center:
            a._settings_win = None
        for name in ("_dlg_model_box", "_dlg_vision_box", "_dlg_model_var",
                     "_dlg_key_var", "_dlg_base_var", "_update_last_var",
                     "_snooze_var"):
            try:
                setattr(a, name, None)
            except Exception:
                pass


class SettingsCenter(tk.Toplevel):
    """独立设置窗口；所有页面与保存逻辑来自同一个 SettingsPanel。"""

    def __init__(self, app, palette: dict):
        super().__init__(app.root)
        self.app = app
        self.C = palette
        self.F_UI = app.F_UI
        self.F_TITLE = app.F_TITLE
        self.F_JP = app.F_JP
        self.F_MONO = app.F_MONO
        self.cfg = app.cfg
        self._closed = False
        self._build_window()
        self._context = AppSettingsContext(self)
        self.panel = sp.SettingsPanel(
            self,
            self._context,
            palette=palette,
            fonts={
                "ui": self.F_UI,
                "title": self.F_TITLE,
                "jp": self.F_JP,
                "mono": self.F_MONO,
            },
            on_cancel=self._on_close,
            initial_models=list(getattr(app, "_models", []) or []),
        )
        self.panel.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda _e: self._on_close())
        self.bind("<Control-s>", lambda _e: self._save())
        self.app._settings_win = self

    # ------------------------------------------------------------------ 窗口
    def _build_window(self) -> None:
        C = self.C
        self.title("博麗神社 · 境界設定")
        self.configure(bg=C["bg"])
        self.transient(self.app.root)
        self.resizable(True, True)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        # 设置中心做成宽长方形；小屏仍留出标题栏/任务栏空间。
        min_w = max(720, min(1020, sw - 80))
        min_h = max(520, min(660, sh - 90))
        self.minsize(min_w, min_h)
        w = max(min_w, min(1200, sw - 80))
        h = max(min_h, min(780, sh - 90))
        x = min(max(20, self.app.root.winfo_rootx() + 40), max(20, sw - w - 20))
        y = min(max(20, self.app.root.winfo_rooty() + 20), max(20, sh - h - 20))
        self.geometry(f"{w}x{h}+{x}+{y}")

    # ------------------------------------------------------- 兼容转发
    def show_page(self, key: str) -> None:
        panel = getattr(self, "panel", None)
        if panel is not None:
            panel.show_page(key)

    def refresh_models(self, silent: bool = False) -> None:
        panel = getattr(self, "panel", None)
        if panel is not None:
            panel.refresh_models(silent=silent)

    def _refresh_snow(self) -> None:
        panel = getattr(self, "panel", None)
        if panel is not None:
            try:
                panel._refresh_snow()
            except Exception:
                pass

    # ----------------------------------------------------------- 保存/关闭
    def _save(self) -> bool:
        panel = getattr(self, "panel", None)
        return bool(panel.save()) if panel is not None else False

    def _on_close(self) -> None:
        panel = getattr(self, "panel", None)
        if panel is None or not panel.is_dirty():
            self._destroy()
            return
        if self._ask_unsaved() == "save":
            self._save()

    def _ask_unsaved(self) -> str:
        C = self.C
        dlg = tk.Toplevel(self)
        dlg.title("紫：卷宗还没合上")
        dlg.configure(bg=C["bg"])
        dlg.transient(self)
        dlg.resizable(False, False)
        dlg.geometry(f"460x220+{self.winfo_rootx() + 260}+{self.winfo_rooty() + 220}")
        result = {"v": "cancel"}
        tk.Label(dlg, text="紫：卷宗还没合上", bg=C["bg"], fg=C["gold"],
                 font=(self.F_TITLE, 18)).pack(pady=(18, 4))
        tk.Label(dlg, text="要先把改动记进卷宗，还是就这么丢下它？",
                 bg=C["bg"], fg=C["text"], font=(self.F_UI, 10)).pack()
        row = tk.Frame(dlg, bg=C["bg"])
        row.pack(pady=22)

        def pick(v: str) -> None:
            result["v"] = v
            dlg.destroy()

        button = self.panel._button if self.panel is not None else None
        if button is not None:
            button(row, "记入卷宗", lambda: pick("save"), primary=True).pack(side="left")
            button(row, "收回符纸", lambda: pick("discard"), small=True).pack(
                side="left", padx=(10, 0))
            button(row, "继续写", lambda: pick("cancel"), small=True).pack(
                side="left", padx=(10, 0))
        dlg.protocol("WM_DELETE_WINDOW", lambda: pick("cancel"))
        dlg.bind("<Escape>", lambda _e: pick("cancel"))
        dlg.grab_set()
        self.wait_window(dlg)
        if result["v"] == "discard":
            self._destroy()
        return result["v"]

    def _destroy(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.panel.shutdown()
        except Exception:
            pass
        try:
            self._context.detach()
        except Exception:
            pass
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

    def destroy(self) -> None:
        """直接 destroy()（例如测试脚本）也要清理预览与 App 上的临时引用。"""
        if not getattr(self, "_closed", False):
            self._closed = True
            try:
                self.panel.shutdown()
            except Exception:
                pass
            try:
                self._context.detach()
            except Exception:
                pass
        try:
            super().destroy()
        except Exception:
            pass
