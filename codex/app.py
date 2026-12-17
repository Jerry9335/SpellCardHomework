"""Codex 应用入口：启动画面 → 大厅。"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

from . import book_bridge, install, startup, theme as theme_mod, updater
from .books import BookError, BookManager
from .config import load_config, save_config
from .homework_migration import migrate_update_settings
from .homework_license import HomeworkLicenseInfo, read_homework_license
from .paths import ICON_ICO, ICON_PNG, ROOT
from .single_instance import take_restore
from .tray import TrayIcon
from .ui.hall import Hall
from .ui.mini import MiniWindow
from .ui.settings import SettingsWindow
from .ui.splash import SplashWindow
from .ui.update import UpdateWindow
from .ui.update_notes import UpdateNotesWindow
from .version import APP_NAME, APP_VERSION, APP_VERSION_DISPLAY
from .workers import ReminderWorkerSupervisor


class CodexApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.config = load_config()
        try:
            if migrate_update_settings(self.config):
                save_config(self.config)
        except Exception:
            pass
        install.ensure_install_marker()
        self._migrate_legacy_startup()
        self._migrate_background_reminders_default()
        self._autostart = "--autostart" in sys.argv
        self.root.title(APP_NAME)
        self._set_icon()
        self.hall: Hall | None = None
        self.books = BookManager()
        self._tray: TrayIcon | None = None
        self._tray_actions: queue.Queue[str] = queue.Queue()
        self._allow_exit = False
        self._hidden_for_book = False
        self._last_running: tuple[str, ...] = ()
        self._homework_license: HomeworkLicenseInfo | None = None
        self._mini: MiniWindow | None = None
        self._settings_window: SettingsWindow | None = None
        self._update_window: UpdateWindow | None = None
        self._worker_supervisor = ReminderWorkerSupervisor(self.books.get("lexicon"))
        self._notes_window: UpdateNotesWindow | None = None
        self._auto_update_thread: threading.Thread | None = None
        self._auto_update_events: queue.Queue[tuple] = queue.Queue()
        self._last_update_info: dict | None = None
        self._last_interface = "hall"
        self._heartbeat_stop = threading.Event()
        self._heartbeat_thread: threading.Thread | None = None
        self._suppress_mini_until = 0.0
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(120, self._poll_tray_actions)
        self.root.after(600, self._poll_books)
        self.root.after(450, self._poll_mini)
        self.root.after(350, self._poll_restore_request)
        self._start_heartbeat()
        self.root.after(900, self._poll_worker)
        self.root.after(2500, self._poll_auto_update)
        if self._autostart:
            self._splash = None
            self.root.after(150, self._begin_autostart)
        else:
            self._splash = SplashWindow(
                self.root, self._show_hall, theme_mode=self.theme_mode()
            )

    def _begin_autostart(self) -> None:
        """登录静默启动：只建大厅数据并明确把守书小窗亮出来。"""
        self._show_hall(show=False)
        try:
            # Hall 初始化期间某些 Tk 主题/显示驱动会短暂把根窗口状态翻成 normal；
            # 这里再 withdraw 一次，保证 _poll_mini 不会把大厅误判成已显示。
            self.root.withdraw()
        except tk.TclError:
            pass
        self._suppress_mini_until = 0.0
        self.root.after(250, self._ensure_autostart_mini)
        self.root.after(1500, self._ensure_autostart_mini)

    def _ensure_autostart_mini(self) -> None:
        if not self._autostart or self._allow_exit or self.hall is None:
            return
        if not bool((self.config.get("mini") or {}).get("enabled", True)):
            return
        try:
            if self.root.state() in ("normal", "zoomed") and self.root.winfo_viewable():
                return
            if self._interface_visible():
                return
            if self._mini is None or not self._mini.is_visible():
                self._show_mini()
        except tk.TclError:
            pass

    def _set_icon(self) -> None:
        try:
            self.root.iconbitmap(default=str(ICON_ICO))
        except tk.TclError:
            pass

    def _show_hall(self, show: bool = True) -> None:
        self._homework_license = read_homework_license()
        if self.hall is None:
            self.hall = Hall(
                self.root, on_book=self._open_book, on_settings=self._open_settings,
                theme_mode=self.theme_mode(),
            )
            self._start_tray()
        else:
            self.hall.set_theme_mode(self.theme_mode())
        self._refresh_book_states()
        self._hidden_for_book = False
        self._last_interface = "hall"
        self._suppress_mini_until = 0.0
        self._hide_mini()
        self._maybe_show_update_notes()
        # 返回大厅 / 托盘回大厅时，未勾选“留在后台”的书在这里收尾退出。
        self._retire_disallowed_background_books()
        self._refresh_book_states()
        if not show:
            return
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            return

    # ---------------------------------------------------------------- books
    def book_background_enabled(self, book_id: str) -> bool:
        """该册书返回 Codex 后是否允许留在后台（默认两册都不允许）。"""
        try:
            return bool((self.config.get("book_background") or {}).get(book_id, False))
        except Exception:
            return False

    def set_book_background(self, book_id: str, enabled: bool) -> None:
        if book_id not in ("homework", "lexicon"):
            return
        self.config.setdefault("book_background", {})[book_id] = bool(enabled)
        save_config(self.config)
        if not enabled:
            # 已经藏在后台的旧进程按新规矩收卷；正在眼前显示的书等它自己返回时再收。
            self._retire_disallowed_background_books(only_hidden=True, wait=False)

    def _retire_disallowed_background_books(
        self, keep_id: str | None = None, *, only_hidden: bool = False, wait: bool = True
    ) -> None:
        """对未勾选“留在后台”的托管书发送正常退出请求，不强制杀进程。"""
        targets: list[str] = []
        for book_id in self.books.running_ids():
            if book_id == keep_id or self.book_background_enabled(book_id):
                continue
            try:
                if only_hidden and self.books.window_visible(book_id):
                    continue
            except Exception:
                pass
            targets.append(book_id)
        if not targets:
            return
        for book_id in targets:
            try:
                self.books.request_quit(book_id)
            except Exception:
                pass
        if wait:
            try:
                self.books.wait_exit(1.2)
            except Exception:
                pass

    def _open_book(self, book_id: str) -> None:
        spec = self.books.get(book_id)
        if spec is None:
            return
        # 默认无后台：从一册书切去另一册书时，上一册先正常收卷退出。
        self._retire_disallowed_background_books(keep_id=book_id)
        if self.books.is_running(book_id):
            if self.books.focus(book_id):
                self._last_interface = book_id
                self._suppress_mini_until = time.monotonic() + 2.0
                self._hide_mini()
                self._hide_hall_for_book()
            self._refresh_book_states()
            return
        try:
            self.books.launch(book_id)
        except BookError as exc:
            messagebox.showerror(APP_NAME, str(exc), parent=self.root)
            return
        self._last_interface = book_id
        self._suppress_mini_until = time.monotonic() + 3.0
        self._hide_mini()
        self._refresh_book_states()
        self._hide_hall_for_book()

    def _hide_hall_for_book(self) -> None:
        if self._tray is not None:
            try:
                self._tray.wait_ready(0.8)
            except Exception:
                pass
            if self._tray.ready:
                self._hidden_for_book = True
                try:
                    self.root.withdraw()
                except tk.TclError:
                    self._hidden_for_book = False
                return
        # 没有可用的托盘就不隐藏，避免找不到大厅。
        self._hidden_for_book = False

    def _refresh_book_states(self) -> None:
        if self.hall is None:
            return
        access = self._homework_license.access if self._homework_license is not None else "unknown"
        days = self._homework_license.days if self._homework_license is not None else 0
        for spec in self.books.specs:
            self.hall.set_book_state(
                spec.id,
                self.books.is_running(spec.id),
                access if spec.id == "homework" else "open",
                days if spec.id == "homework" else 0,
            )

    def _current_book(self) -> str:
        """托盘/小窗的“当前书”：最后活动的那册，否则只在仅一册运行时选取。"""
        last = self._last_interface
        if last in ("homework", "lexicon") and last in self._last_running:
            return last
        running = list(self._last_running)
        if len(running) == 1:
            return running[0]
        return ""

    def _tray_menu_state(self) -> dict[str, str]:
        # 由托盘线程调用：只读主线程已经缓存好的状态，不碰 Tk 和 subprocess。
        return {"current_book": self._current_book()}

    def _exit_current_book(self) -> None:
        book_id = self._current_book()
        if not book_id:
            return
        self.books.request_quit(book_id)
        self._last_interface = "hall"
        self._show_hall()

    def _poll_books(self) -> None:
        try:
            self.books.poll()
            returned = self.books.consume_return_requests()
            running = tuple(sorted(self.books.running_ids()))
            if running != self._last_running:
                self._last_running = running
                self._refresh_book_states()
            if returned:
                self._hidden_for_book = False
                self._show_hall()
            elif self._hidden_for_book and not running:
                self._show_hall()
        except Exception:
            pass
        try:
            self.root.after(600, self._poll_books)
        except tk.TclError:
            pass

    def _poll_restore_request(self) -> None:
        if self.hall is not None and take_restore() is not None:
            self._show_hall()
        try:
            self.root.after(350, self._poll_restore_request)
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- mini
    def _interface_visible(self) -> bool:
        try:
            if self.root.state() in ("normal", "zoomed") and self.root.winfo_viewable():
                return True
        except tk.TclError:
            return False
        if self._settings_window is not None:
            try:
                if self._settings_window.winfo_exists() and self._settings_window.state() not in (
                    "withdrawn", "iconic"
                ):
                    return True
            except tk.TclError:
                pass
        for spec in self.books.specs:
            if self.books.window_visible(spec.id):
                return True
        return False

    def _show_mini(self) -> None:
        if self._mini is None:
            mini_cfg = self.config.get("mini") or {}
            self._mini = MiniWindow(
                self.root, str(ICON_PNG),
                on_restore=self._restore_last_interface,
                on_action=self._mini_action,
                on_move=self._on_mini_move,
                pos=mini_cfg.get("pos"),
                badge=len(self.books.specs),
            )
        self._mini.show()

    def _hide_mini(self) -> None:
        if self._mini is not None:
            self._mini.hide()

    def _poll_mini(self) -> None:
        try:
            mini_enabled = bool((self.config.get("mini") or {}).get("enabled", True))
            if self.hall is None or not mini_enabled:
                self._hide_mini()
            elif time.monotonic() < self._suppress_mini_until:
                self._hide_mini()
            elif self._interface_visible():
                self._hide_mini()
            else:
                self._show_mini()
        except Exception:
            pass
        try:
            self.root.after(350, self._poll_mini)
        except tk.TclError:
            pass

    def _on_mini_move(self, pos: tuple[int, int]) -> None:
        mini = self.config.setdefault("mini", {})
        mini["pos"] = [int(pos[0]), int(pos[1])]
        save_config(self.config)

    def _restore_last_interface(self) -> None:
        interface = self._last_interface
        if interface in ("homework", "lexicon") and self.books.is_running(interface):
            if self.books.focus(interface):
                self._suppress_mini_until = time.monotonic() + 2.0
                self._hide_mini()
                return
        self._show_hall()

    def _mini_action(self, action: str) -> None:
        if action == "hall":
            self._show_hall()
        elif action in ("homework", "lexicon"):
            self._open_book(action)
        elif action == "about":
            self._show_hall()
            if self.hall is not None:
                self.hall._open_about()
        elif action == "settings":
            self._open_settings()
        elif action == "open_update":
            self.open_update_window(self._last_update_info)
        elif action == "exit":
            self._exit_app()
        elif action == "exit_book":
            self._exit_current_book()

    # -------------------------------------------------------------- settings
    def _migrate_legacy_startup(self) -> None:
        """首次运行处理开机自启：旧作业簿迁移 / 新用户默认开启。

    默认即登记 ``SpellCardCodex --autostart``；用户明确在设置里关掉后
    ``startup.applied`` 会记住，不再在下次启动时强行打开。源码开发运行
    不改真实登录项；打包版使用同一套逻辑（安装器会再校验并更新路径）。
    """
        if os.environ.get("SPELLCARD_CODEX_NO_AUTOSTART") == "1":
            return
        if not getattr(sys, "frozen", False):
            return
        migration = self.config.setdefault("migration", {})
        preference = self.config.setdefault("startup", {})
        app_py = str(ROOT / "codex.pyw")
        if not bool(migration.get("homework_run_migrated")):
            result = startup.migrate_legacy_homework(app_py)
            migration["homework_run_found"] = bool(result.get("found"))
            migration["legacy_homework_command"] = (
                str(result.get("legacy_command") or "")
                if result.get("found") else ""
            )
            if not result.get("ok"):
                # 保留“未迁移”标记，下次启动重试；旧登录项此时仍应还在。
                save_config(self.config)
                return
            migration["homework_run_migrated"] = True
            migration["homework_run_found"] = bool(result.get("found"))
            if result.get("migrated"):
                preference["enabled"] = True
                preference["registered"] = bool(startup.is_enabled())
                preference["applied"] = True
        if not bool(preference.get("applied")):
            if bool(preference.get("enabled", True)):
                ok, _message = startup.sync(True, app_py)
                if ok:
                    preference["applied"] = True
                    preference["registered"] = bool(startup.is_enabled())
            else:
                # 旧配置里已经明确选择关闭：尊重它，不再默认打开。
                preference["applied"] = True
        save_config(self.config)

    def startup_enabled(self) -> bool:
        """以真实 HKCU Run 登录项为准，避免设置页显示与实际不一致。"""
        try:
            return bool(startup.is_enabled())
        except Exception:
            return False

    def set_startup_enabled(self, enabled: bool) -> tuple[bool, str]:
        ok, message = startup.sync(bool(enabled), str(ROOT / "codex.pyw"))
        preference = self.config.setdefault("startup", {})
        if ok:
            preference["enabled"] = bool(enabled)
            preference["applied"] = True
        preference["registered"] = bool(startup.is_enabled())
        save_config(self.config)
        return ok, message

    def mini_enabled(self) -> bool:
        return bool((self.config.get("mini") or {}).get("enabled", True))

    def set_mini_enabled(self, enabled: bool) -> None:
        mini = self.config.setdefault("mini", {})
        mini["enabled"] = bool(enabled)
        save_config(self.config)
        if not enabled:
            self._hide_mini()

    def theme_mode(self) -> str:
        return str(self.config.get("theme_mode") or theme_mod.MODE_FOLLOW)

    def set_theme_mode(self, mode: str) -> None:
        value = str(mode or theme_mod.MODE_FOLLOW)
        if value not in theme_mod.THEME_MODES:
            value = theme_mod.MODE_FOLLOW
        self.config["theme_mode"] = value
        save_config(self.config)
        if self.hall is not None:
            try:
                self.hall.set_theme_mode(value)
            except Exception:
                pass

    def _open_settings(self) -> None:
        window = self._settings_window
        if window is not None:
            try:
                if window.winfo_exists():
                    window.deiconify()
                    window.lift()
                    window.focus_set()
                    return
            except tk.TclError:
                pass
            self._settings_window = None
        self._hide_mini()
        try:
            self._settings_window = SettingsWindow(
                self.root, self, on_close=self._on_settings_closed
            )
        except Exception as exc:
            self._settings_window = None
            messagebox.showerror(APP_NAME, f"设置窗口打开失败：{exc}")

    def _on_settings_closed(self) -> None:
        self._settings_window = None

    def open_about_from_settings(self) -> None:
        self._show_hall()
        if self.hall is None:
            return
        self.hall._open_about()
        about = getattr(self.hall, "_about_window", None)
        if about is not None:
            try:
                about.lift()
                about.focus_set()
            except tk.TclError:
                pass

    # --------------------------------------------------------------- updates
    def open_update_window(self, info: dict | None = None) -> None:
        window = self._update_window
        if window is not None:
            try:
                if window.winfo_exists():
                    window.deiconify()
                    window.lift()
                    window.focus_set()
                    return
            except tk.TclError:
                pass
            self._update_window = None
        try:
            self._update_window = UpdateWindow(
                self.root, self, info=info, on_close=self._on_update_window_closed
            )
        except Exception as exc:
            self._update_window = None
            messagebox.showerror(APP_NAME, f"更新窗口打开失败：{exc}")

    def _on_update_window_closed(self) -> None:
        self._update_window = None

    def install_update(self, installer: str) -> bool:
        """停掉两册书，启动更新助手，然后退出 Codex 让安装器替换整套软件。"""
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(
                APP_NAME,
                "魔理沙：现在的符卡 Codex 还是从书库后门（源码开发模式）点起的灯，"
                "号外房还不能自己搬新刊。\n\n"
                f"小笺 · 统一更新只对打包安装版生效；当前版本 {APP_VERSION_DISPLAY}。"
                "请用构建出的安装包装，或手动运行更新安装程序。",
                parent=self.root,
            )
            return False
        for spec in self.books.specs:
            if self.books.is_running(spec.id):
                self.books.request_quit(spec.id)
        remaining = self.books.wait_exit(5.0)
        for book_id in list(remaining):
            self.books.force_quit(book_id)
        if remaining:
            self.books.wait_exit(1.5)
        app_exe = str(sys.executable)
        app_dir = str(os.path.dirname(app_exe))
        try:
            updater.start_install(installer, app_exe, app_dir)
        except Exception as exc:
            messagebox.showerror(
                APP_NAME, f"文文没能牵来装书的式神（更新助手启动失败）：{exc}", parent=self.root
            )
            return False
        self._exit_app()
        return True

    # ---------------------------------------------------------------- tray
    def _start_tray(self) -> None:
        if self._tray is not None or os.environ.get("SPELLCARD_CODEX_NO_TRAY") == "1":
            return
        try:
            self._tray = TrayIcon(
                str(ICON_ICO), APP_NAME, self._tray_actions.put,
                state_provider=self._tray_menu_state,
            )
            self._tray.start()
        except Exception:
            self._tray = None

    def _poll_tray_actions(self) -> None:
        while True:
            try:
                action = self._tray_actions.get_nowait()
            except queue.Empty:
                break
            self._handle_tray_action(action)
        try:
            self.root.after(120, self._poll_tray_actions)
        except tk.TclError:
            pass

    def _handle_tray_action(self, action: str) -> None:
        if action == "restore":
            self._show_hall()
        elif action == "homework":
            self._open_book("homework")
        elif action == "lexicon":
            self._open_book("lexicon")
        elif action == "about":
            self._show_hall()
            if self.hall is not None:
                self.hall._open_about()
        elif action == "settings":
            self._open_settings()
        elif action == "exit":
            self._exit_app()
        elif action == "exit_book":
            self._exit_current_book()

    # --------------------------------------------------------------- heartbeat
    def _start_heartbeat(self) -> None:
        """独立线程写心跳；Tk 主线程被模态框阻塞时书也不能误判 Codex 失联。"""
        if self._heartbeat_thread is not None and self._heartbeat_thread.is_alive():
            return
        self._heartbeat_stop.clear()
        try:
            book_bridge.write_heartbeat()
        except Exception:
            pass

        def loop() -> None:
            while not self._heartbeat_stop.wait(1.0):
                try:
                    book_bridge.write_heartbeat()
                except Exception:
                    pass

        self._heartbeat_thread = threading.Thread(
            target=loop, daemon=True, name="codex-heartbeat"
        )
        self._heartbeat_thread.start()

    def _stop_heartbeat(self) -> None:
        self._heartbeat_stop.set()
        thread = self._heartbeat_thread
        self._heartbeat_thread = None
        if thread is not None and thread.is_alive():
            try:
                thread.join(timeout=1.5)
            except Exception:
                pass

    # ---------------------------------------------------------------- workers
    def _migrate_background_reminders_default(self) -> None:
        """旧版后台提醒默认开启；新版默认无后台，旧配置未明确开启时迁为关闭。"""
        section = self.config.setdefault("background_reminders", {})
        try:
            version = int(section.get("default_off_version", 0) or 0)
        except Exception:
            version = 0
        if version >= 2:
            return
        if not bool(section.get("explicit", False)):
            section["enabled"] = False
        section["explicit"] = bool(section.get("explicit", False))
        section["default_off_version"] = 2
        save_config(self.config)

    def background_reminders_enabled(self) -> bool:
        try:
            return bool(self.config.get("background_reminders", {}).get("enabled", False))
        except Exception:
            return False

    def set_background_reminders(self, enabled: bool) -> None:
        section = self.config.setdefault("background_reminders", {})
        section["enabled"] = bool(enabled)
        section["explicit"] = True
        section["default_off_version"] = 2
        save_config(self.config)
        try:
            self._worker_supervisor.ensure_running(
                bool(enabled) and not bool(self._allow_exit)
            )
        except Exception:
            pass

    def _poll_worker(self) -> None:
        try:
            enabled = (
                self.background_reminders_enabled()
                and os.environ.get("SPELLCARD_CODEX_NO_WORKER") != "1"
                and not self._allow_exit
            )
            self._worker_supervisor.ensure_running(enabled)
        except Exception:
            pass
        try:
            self.root.after(2000, self._poll_worker)
        except tk.TclError:
            pass

    # ----------------------------------------------------------------- updates
    def update_setting(self, key: str, default=None):
        try:
            return self.config.setdefault("update", {}).get(key, default)
        except Exception:
            return default

    def set_update_setting(self, key: str, value) -> None:
        self.config.setdefault("update", {})[key] = value
        save_config(self.config)

    def update_max_threads(self) -> int:
        try:
            return max(1, min(32, int(self.update_setting("max_threads", 8) or 8)))
        except Exception:
            return 8

    def snooze_update(self, days: int = 0) -> int:
        value = 0 if int(days or 0) <= 0 else updater.snooze_until(int(days))
        self.set_update_setting("snooze_until", int(value))
        return int(value)

    def _maybe_show_update_notes(self) -> None:
        if os.environ.get("SPELLCARD_CODEX_NO_NOTES") == "1":
            return
        if self._notes_window is not None:
            try:
                if self._notes_window.winfo_exists():
                    return
            except tk.TclError:
                pass
            self._notes_window = None
        section = self.config.setdefault("update", {})
        app_dir = install.current_app_dir()
        if (
            str(section.get("notes_seen_version") or "") == APP_VERSION
            and str(section.get("notes_seen_dir") or "") == app_dir
        ):
            return
        notes = updater.current_notes(self.config)
        if not notes:
            return
        try:
            window = UpdateNotesWindow(
                self.root, notes, APP_VERSION_DISPLAY,
                on_close=self._on_update_notes_closed,
            )
        except Exception:
            self._notes_window = None
            return
        self._notes_window = window
        section["notes_seen_version"] = APP_VERSION
        section["notes_seen_dir"] = app_dir
        save_config(self.config)

    def _on_update_notes_closed(self) -> None:
        self._notes_window = None

    def _start_auto_update_check(self) -> None:
        if self._auto_update_thread is not None and self._auto_update_thread.is_alive():
            return
        section = self.config.setdefault("update", {})
        section["last_check"] = int(time.time())
        section["last_error"] = ""
        save_config(self.config)
        snapshot = dict(self.config)

        def worker() -> None:
            try:
                info = updater.check(snapshot, timeout=10.0)
            except Exception as exc:
                self._auto_update_events.put((None, str(exc)))
            else:
                self._auto_update_events.put((info, ""))

        self._auto_update_thread = threading.Thread(
            target=worker, daemon=True, name="codex-auto-update-check",
        )
        self._auto_update_thread.start()

    def _poll_auto_update(self) -> None:
        try:
            if not self._allow_exit and os.environ.get("SPELLCARD_CODEX_NO_AUTO_UPDATE") != "1":
                thread = self._auto_update_thread
                if thread is not None and not thread.is_alive():
                    self._auto_update_thread = None
                    try:
                        info, error = self._auto_update_events.get_nowait()
                    except queue.Empty:
                        info, error = None, "自动检查没有返回结果"
                    self._handle_auto_update_result(info, error)
                elif thread is None and updater.due(self.config):
                    self._start_auto_update_check()
        except Exception:
            pass
        try:
            self.root.after(800, self._poll_auto_update)
        except tk.TclError:
            pass

    def _handle_auto_update_result(self, info: dict | None, error: str) -> None:
        section = self.config.setdefault("update", {})
        section["last_check"] = int(time.time())
        if not info:
            section["last_error"] = str(error or "")[:500]
            save_config(self.config)
            return
        version = str(info.get("version") or "").strip()
        section["last_version"] = version
        section["last_source"] = str(info.get("source") or "")
        section["last_error"] = ""
        notes = str(info.get("notes") or "").strip()
        if notes:
            section["pending_notes_version"] = version
            section["pending_notes"] = notes
        newer = bool(version and updater.is_newer(version, APP_VERSION))
        notify = bool(
            section.get("enabled", True)
            and section.get("notify_new_version", True)
        )
        if (
            newer and notify
            and section.get("last_notified_version") != version
            and section.get("skipped_version") != version
        ):
            section["last_notified_version"] = version
            save_config(self.config)
            self._last_update_info = info
            self._notify_update_available(info)
        else:
            save_config(self.config)
            if not newer:
                self._maybe_show_update_notes()

    def _notify_update_available(self, info: dict) -> None:
        version = str(info.get("version") or "").strip()
        message = f"文文：新刊 v{version} 已经印好，轻轻叩窗报信。点这里翻开号外、看看卷首并取回新刊。"
        if self._tray is not None:
            try:
                self._tray.notify("文文的号外 · 新刊到店", message)
            except Exception:
                pass
        if not self._allow_exit:
            try:
                self.open_update_window(info)
            except Exception:
                pass

    def _on_close(self) -> None:
        if self._allow_exit:
            self._exit_app()
            return
        if self._tray is not None:
            try:
                self._tray.wait_ready(1.0)
            except Exception:
                pass
            if self._tray.ready:
                self._hidden_for_book = False
                self._suppress_mini_until = 0.0
                try:
                    self.root.withdraw()
                except tk.TclError:
                    self._exit_app()
                return
        self._exit_app()

    def _exit_app(self) -> None:
        self._allow_exit = True
        self._stop_heartbeat()
        try:
            self._worker_supervisor.stop()
        except Exception:
            pass
        # 退出 Codex 是一次完整的收尾：托管中的两册书先走 quit 桥正常退出；
        # 不能让它们恢复成独立窗口再让用户关第二次。
        try:
            for spec in self.books.specs:
                if self.books.is_running(spec.id):
                    self.books.request_quit(spec.id)
            remaining = self.books.wait_exit(2.5)
            for book_id in list(remaining):
                self.books.force_quit(book_id)
            if remaining:
                self.books.wait_exit(1.0)
        except Exception:
            pass
        try:
            book_bridge.clear_heartbeat()
        except Exception:
            pass
        if self._mini is not None:
            self._mini.destroy()
            self._mini = None
        if self._settings_window is not None:
            try:
                self._settings_window.destroy()
            except Exception:
                pass
            self._settings_window = None
        if self._update_window is not None:
            try:
                self._update_window.destroy()
            except Exception:
                pass
            self._update_window = None
        if self._notes_window is not None:
            try:
                self._notes_window.close()
            except Exception:
                pass
            self._notes_window = None
        tray = self._tray
        self._tray = None
        if tray is not None:
            try:
                tray.stop()
            except Exception:
                pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def run(self) -> None:
        self.root.mainloop()
