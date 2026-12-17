"""Update-settings migration, scheduler math, Markdown and release notes."""
from __future__ import annotations

import json
import os
import copy
import gc
import tempfile
import time
import unittest
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest import mock

from codex import theme, updater
from codex.app import CodexApp
from codex import install
from codex.homework_migration import migrate_update_settings
from codex.markdown_view import render_markdown


ROOT = Path(__file__).resolve().parents[1]


class UpdateMigrationTests(unittest.TestCase):
    def test_user_customisations_are_migrated_including_32_threads(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            old = {
                "update_enabled": False,
                "update_channel": "gitee",
                "update_interval_hours": 5,
                "update_max_threads": 32,
                "toast_update": False,
                "update_snooze_until": 1799000000,
                "update_last_check": 1798000000,
                "update_last_version": "v1.2.3",
                "update_repo": "Old/SpellCardHomework",
                "update_gitee_repo": "old/SpellCardHomework",
            }
            (Path(temp) / "config.json").write_text(json.dumps(old), encoding="utf-8")
            config: dict = {"update": {}}
            with mock.patch.dict(os.environ, {"SHINICHI_CONFIG_DIR": temp}, clear=False):
                self.assertTrue(migrate_update_settings(config))
                section = config["update"]
                self.assertTrue(section["legacy_homework_migrated"])
                self.assertFalse(section["enabled"])
                self.assertEqual(section["channel"], "gitee")
                self.assertEqual(section["interval_hours"], 5)
                self.assertEqual(section["max_threads"], 32)
                self.assertFalse(section["notify_new_version"])
                self.assertEqual(section["snooze_until"], 1799000000)
                self.assertEqual(section["last_check"], 1798000000)
                self.assertEqual(section["last_version"], "v1.2.3")
                # Codex keeps its own update repository identity.
                self.assertNotIn("repo", section)
                # One-time: later manual changes are never overwritten by old data.
                section["max_threads"] = 12
                old["update_max_threads"] = 32
                (Path(temp) / "config.json").write_text(json.dumps(old), encoding="utf-8")
                self.assertFalse(migrate_update_settings(config))
                self.assertEqual(section["max_threads"], 12)


class UpdateScheduleTests(unittest.TestCase):
    def test_default_interval_is_one_hour(self) -> None:
        cfg = {"update": {"enabled": True, "last_check": 1000}}
        self.assertFalse(updater.due(cfg, now=1000 + 3599))
        self.assertTrue(updater.due(cfg, now=1000 + 3600))

    def test_snooze_blocks_only_automatic_check(self) -> None:
        now = time.time()
        cfg = {"update": {
            "enabled": True, "last_check": 0, "interval_hours": 1,
            "snooze_until": int(now) + 86400,
        }}
        self.assertFalse(updater.due(cfg, now=now))
        cfg["update"]["snooze_until"] = int(now) - 10
        self.assertTrue(updater.due(cfg, now=now))

    def test_snooze_days_end_at_day_end(self) -> None:
        target = updater.snooze_until(3)
        self.assertGreater(target, time.time() + 2 * 86400)
        self.assertLess(target, time.time() + 5 * 86400)


class ReleaseNotesTests(unittest.TestCase):
    def test_bundled_current_notes_are_markdown(self) -> None:
        path = updater.notes_path(updater.APP_VERSION)
        self.assertTrue(path.is_file())
        notes = path.read_text(encoding="utf-8")
        self.assertIn("# 符卡 Codex", notes)
        self.assertIn("**", notes)
        self.assertEqual(updater.current_notes({}), notes.strip())

    def test_pending_notes_fallback(self) -> None:
        with mock.patch.object(updater, "notes_path", return_value=Path("missing.md")):
            cfg = {"update": {
                "pending_notes_version": updater.APP_VERSION,
                "pending_notes": "# 来自更新的说明",
            }}
            self.assertEqual(updater.current_notes(cfg), "# 来自更新的说明")

    def test_update_notes_popup_once_per_version_and_install_dir(self) -> None:
        dummy = SimpleNamespace(
            config={"update": {}}, _notes_window=None,
            root=object(), _on_update_notes_closed=lambda: None,
        )
        with mock.patch.object(updater, "current_notes", return_value="# 说明"), \
                mock.patch.object(install, "current_app_dir", return_value="C:\\Alpha"), \
                mock.patch("codex.app.UpdateNotesWindow") as window_cls, \
                mock.patch("codex.app.save_config"):
            CodexApp._maybe_show_update_notes(dummy)
            self.assertIsNotNone(dummy._notes_window)
            self.assertEqual(
                dummy.config["update"]["notes_seen_version"], updater.APP_VERSION
            )
            self.assertEqual(dummy.config["update"]["notes_seen_dir"], "C:\\Alpha")
            window_cls.assert_called_once()
            dummy._notes_window = None
            CodexApp._maybe_show_update_notes(dummy)
            window_cls.assert_called_once()


class AutoUpdateResultTests(unittest.TestCase):
    def _dummy(self, **overrides):
        section = {
            "enabled": True, "notify_new_version": True,
            "last_notified_version": "", "skipped_version": "",
            "pending_notes_version": "", "pending_notes": "",
        }
        section.update(overrides)
        dummy = SimpleNamespace(
            config={"update": section}, _last_update_info=None,
            notified=[], notes_checks=0,
        )
        dummy._notify_update_available = lambda info: dummy.notified.append(info)
        dummy._maybe_show_update_notes = lambda: setattr(
            dummy, "notes_checks", dummy.notes_checks + 1
        )
        return dummy

    def test_new_version_notifies_once_and_caches_markdown_notes(self) -> None:
        dummy = self._dummy()
        info = {
            "version": "2.1.0", "source": "github",
            "notes": "# 新版本\n\n- 内容",
        }
        with mock.patch("codex.app.save_config"):
            CodexApp._handle_auto_update_result(dummy, info, "")
            CodexApp._handle_auto_update_result(dummy, info, "")
        self.assertEqual(len(dummy.notified), 1)
        self.assertEqual(dummy.config["update"]["last_notified_version"], "2.1.0")
        self.assertEqual(dummy.config["update"]["pending_notes_version"], "2.1.0")
        self.assertIn("# 新版本", dummy.config["update"]["pending_notes"])

    def test_notification_toggle_off_is_silent(self) -> None:
        dummy = self._dummy(notify_new_version=False)
        with mock.patch("codex.app.save_config"):
            CodexApp._handle_auto_update_result(
                dummy, {"version": "2.1.0", "source": "gitee", "notes": ""}, ""
            )
        self.assertEqual(dummy.notified, [])
        self.assertEqual(dummy.config["update"]["last_version"], "2.1.0")

    def test_up_to_date_check_may_show_pending_current_notes(self) -> None:
        dummy = self._dummy()
        with mock.patch("codex.app.save_config"):
            CodexApp._handle_auto_update_result(
                dummy, {"version": updater.APP_VERSION, "notes": ""}, ""
            )
        self.assertEqual(dummy.notified, [])
        self.assertEqual(dummy.notes_checks, 1)
        self.assertEqual(dummy.config["update"]["last_check"] > 0, True)


class MarkdownRendererTests(unittest.TestCase):
    def test_mixed_fonts_and_common_markdown(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        widget = None
        try:
            widget = tk.Text(root)
            source = (
                "# 标题 Heading\n\n"
                "中文段落与 **粗体** 和 English *italic*、`code`。\n\n"
                "- 列表 item\n> 引用 quote\n\n"
                "```\nprint('你好')\n```\n"
                "[链接](https://example.test) ---\n"
            )
            render_markdown(
                widget, source,
                fonts={"zh": "SimSun", "latin": "Times New Roman"},
                base_size=11,
            )
            text = widget.get("1.0", "end")
            self.assertIn("标题 Heading", text)
            self.assertIn("中文段落与 粗体 和 English italic、code。", text)
            self.assertNotIn("**", text)
            self.assertIn("• 列表 item", text)
            self.assertIn("引用 quote", text)
            self.assertIn("print('你好')", text)

            def fonts_at(sample: str) -> str:
                index = widget.search(sample, "1.0", "end")
                self.assertTrue(index, sample)
                values = []
                for tag in widget.tag_names(index):
                    font = widget.tag_cget(tag, "font")
                    if font:
                        values.append(str(font))
                return " ".join(values)

            self.assertIn("SimSun", fonts_at("标题"))
            self.assertIn("Times New Roman", fonts_at("Heading"))
            self.assertIn("SimSun", fonts_at("中文段落"))
            self.assertIn("Times New Roman", fonts_at("English"))
            self.assertIn("bold", fonts_at("粗体"))
            self.assertIn("italic", fonts_at("italic"))
        finally:
            if widget is not None:
                try:
                    widget.destroy()
                except Exception:
                    pass
            root.destroy()
            widget = None
            gc.collect()


class UpdateSettingsWiringTests(unittest.TestCase):
    def test_codex_settings_exposes_all_update_controls(self) -> None:
        settings = (ROOT / "codex" / "ui" / "settings.py").read_text(encoding="utf-8")
        for text in (
            "自动检查更新", "新版本通知", "检查渠道", "检查间隔", "下载线程",
            "暂停自动检查", "封笔 3 日", "封笔 7 日", "解封开笔",
            "UPDATE_CHANNEL_LABELS", "max_threads", "notify_new_version",
            "记入卷宗", "收回符纸", "is_dirty", "def save", "def discard",
        ):
            self.assertIn(text, settings)
        app = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        for text in (
            "UpdateNotesWindow", "_poll_auto_update", "updater.due(self.config)",
            "notify_new_version", "notes_seen_version", "current_notes",
        ):
            self.assertIn(text, app)
        update_window = (ROOT / "codex" / "ui" / "update.py").read_text(encoding="utf-8")
        self.assertIn("max_threads=self._app.update_max_threads()", update_window)
        self.assertIn("render_markdown", update_window)
        self.assertNotIn("book_versions", settings)
        self.assertNotIn("for spec in self._app.books.specs", update_window)
        self.assertNotIn("tk.Button(\n            head, text=\"×\"", settings)
        tray = (ROOT / "codex" / "tray.py").read_text(encoding="utf-8")
        self.assertIn("NIN_BALLOONUSERCLICK", tray)
        self.assertIn("open_update", tray)

    def test_homework_onboarding_and_fullscreen_notes_are_disabled(self) -> None:
        app_src = (ROOT / "books" / "homework" / "app.pyw").read_text(encoding="utf-8")
        self.assertIn("Codex 版本不提供新手引导", app_src)
        self.assertIn("旧版全屏更新说明不再提供", app_src)
        self.assertIn("Codex 版本不提供新手全屏引导", app_src)
        panel = (ROOT / "books" / "homework" / "modules" / "settings_panel.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("引路与契约", panel)
        self.assertNotIn("重看引路", panel)
        self.assertNotIn("让文文定期去打听新版本", panel)

    def test_direct_about_author_thanks_links_and_lexicon_combobox_style(self) -> None:
        hall = (ROOT / "codex" / "ui" / "hall.py").read_text(encoding="utf-8")
        for text in ("关于软件", "关于作者", "感谢同行", "_open_authors", "_open_thanks", "authors_link", "thanks_link", "top_font.measure"):
            self.assertIn(text, hall)
        self.assertNotIn('text="关于"', hall)
        lex = (ROOT / "books" / "lexicon" / "lexicon" / "ui" / "settings_panel.py").read_text(
            encoding="utf-8"
        )
        for text in ('theme_use("clam")', "*TCombobox*Listbox.foreground", 'fieldbackground=[("readonly", t["panel2"])]'):
            self.assertIn(text, lex)


class CodexSettingsDraftTests(unittest.TestCase):
    class _FakeApp:
        def __init__(self):
            self.config = {
                "update": {
                    "enabled": True, "notify_new_version": True, "channel": "auto",
                    "interval_hours": 1, "max_threads": 8, "snooze_until": 0,
                },
            }
            self.books = SimpleNamespace(specs=[])
            self.startup = False
            self.mini = True
            self.worker = True
            self.theme = "follow_homework"
            self.book_background = {"homework": False, "lexicon": False}
            self.calls = []

        def startup_enabled(self): return self.startup
        def mini_enabled(self): return self.mini
        def background_reminders_enabled(self): return self.worker
        def theme_mode(self): return self.theme
        def update_setting(self, key, default=None): return self.config["update"].get(key, default)

        def set_startup_enabled(self, value):
            self.startup = bool(value); self.calls.append("startup"); return True, "ok"
        def set_mini_enabled(self, value):
            self.mini = bool(value); self.calls.append("mini")
        def set_background_reminders(self, value):
            self.worker = bool(value); self.calls.append("worker")
        def set_theme_mode(self, value):
            self.theme = str(value); self.calls.append("theme")
        def book_background_enabled(self, book_id):
            return bool(self.book_background.get(book_id, False))
        def set_book_background(self, book_id, value):
            self.book_background[book_id] = bool(value); self.calls.append("keep_" + book_id)
        def open_update_window(self, *_a, **_k): pass
        def open_about_from_settings(self): pass

    def test_unsaved_changes_do_not_apply_and_discard_reverts(self) -> None:
        import tkinter as tk
        from codex.ui.settings import CodexSettingsPage

        root = tk.Tk()
        root.withdraw()
        page = None
        try:
            app = self._FakeApp()
            page = CodexSettingsPage(root, app)
            root.update()
            before = copy.deepcopy(page._draft)
            self.assertFalse(page.is_dirty())

            page._toggle_auto_update()
            page._toggle_update_notify()
            page._cycle_update_channel()
            page._update_interval_var.set("5")
            page._save_update_interval()
            page._update_threads_var.set("32")
            page._save_update_threads()
            page._snooze_update_days(3)
            page._toggle_worker()
            page._toggle_startup()
            page._cycle_theme()
            page._keep_homework_var.set(True)
            page._toggle_keep_background("homework")
            page._keep_lexicon_var.set(True)
            page._toggle_keep_background("lexicon")

            self.assertTrue(page.is_dirty())
            self.assertEqual(app.calls, [], "draft must not touch live app before save")
            self.assertEqual(app.config["update"]["max_threads"], 8)
            self.assertEqual(app.theme, "follow_homework")
            self.assertEqual(app.book_background, {"homework": False, "lexicon": False})

            page.discard()
            self.assertFalse(page.is_dirty())
            self.assertEqual(page._draft, before)
            self.assertEqual(app.calls, [])
            self.assertEqual(app.config["update"]["max_threads"], 8)

            page._toggle_auto_update()
            page._toggle_update_notify()
            page._cycle_update_channel()
            page._update_interval_var.set("5")
            page._save_update_interval()
            page._update_threads_var.set("32")
            page._save_update_threads()
            page._snooze_update_days(3)
            page._toggle_worker()
            page._toggle_startup()
            page._cycle_theme()
            page._keep_homework_var.set(True)
            page._toggle_keep_background("homework")
            page._keep_lexicon_var.set(True)
            page._toggle_keep_background("lexicon")
            with mock.patch("codex.ui.settings.save_config") as save, \
                    mock.patch("codex.ui.settings.messagebox.showinfo"):
                self.assertTrue(page.save())
                save.assert_called_once()
            self.assertFalse(page.is_dirty())
            self.assertEqual(app.startup, True)
            self.assertEqual(app.worker, False)
            self.assertEqual(app.theme, "classic")
            self.assertEqual(app.config["update"]["enabled"], False)
            self.assertEqual(app.config["update"]["notify_new_version"], False)
            self.assertEqual(app.config["update"]["channel"], "github")
            self.assertEqual(app.config["update"]["interval_hours"], 5)
            self.assertEqual(app.config["update"]["max_threads"], 32)
            self.assertGreater(app.config["update"]["snooze_until"], int(time.time()))
            self.assertEqual(app.book_background, {"homework": True, "lexicon": True})
            for expected in ("startup", "worker", "theme", "keep_homework", "keep_lexicon"):
                self.assertIn(expected, app.calls)
        finally:
            # Destroy every Tk variable while still on the main thread; otherwise
            # the GC can later run Variable.__del__ on an updater worker thread.
            if page is not None:
                try:
                    page.destroy()
                except Exception:
                    pass
            try:
                root.update_idletasks()
            except Exception:
                pass
            try:
                root.destroy()
            except Exception:
                pass
            page = None
            gc.collect()

    def test_exit_codex_quits_managed_books_instead_of_revealing_them(self) -> None:
        app = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        exit_part = app[app.index("    def _exit_app(self) -> None:"):]
        exit_part = exit_part[:exit_part.index("    def run(self) -> None:")]
        self.assertIn("self.books.request_quit(spec.id)", exit_part)
        self.assertIn("self.books.wait_exit(2.5)", exit_part)
        self.assertIn("self.books.force_quit(book_id)", exit_part)
        self.assertNotIn("reveal_running_books", exit_part)


class BookBackgroundPolicyTests(unittest.TestCase):
    class _Books:
        def __init__(self, running, visible=()):
            self.running = list(running)
            self.visible = set(visible)
            self.requested = []
            self.wait_timeouts = []

        def running_ids(self):
            return list(self.running)

        def window_visible(self, book_id):
            return book_id in self.visible

        def request_quit(self, book_id):
            self.requested.append(book_id)
            if book_id in self.running:
                self.running.remove(book_id)
            return True

        def wait_exit(self, timeout=3.0):
            self.wait_timeouts.append(timeout)
            return list(self.running)

    def _app(self, running, visible=(), homework=True, lexicon=True):
        dummy = SimpleNamespace(
            config={"book_background": {"homework": homework, "lexicon": lexicon}},
            books=self._Books(running, visible),
        )
        dummy.book_background_enabled = MethodType(CodexApp.book_background_enabled, dummy)
        return dummy

    def test_defaults_are_no_background_for_both_books(self) -> None:
        from codex.config import DEFAULTS
        self.assertEqual(DEFAULTS["book_background"], {"homework": False, "lexicon": False})

    def test_disallowed_books_are_asked_to_quit_and_waited_for(self) -> None:
        app = self._app(["homework", "lexicon"], homework=False, lexicon=False)
        CodexApp._retire_disallowed_background_books(app, wait=True)
        self.assertEqual(app.books.requested, ["homework", "lexicon"])
        self.assertEqual(app.books.wait_timeouts, [1.2])

    def test_only_checked_book_may_remain_in_background(self) -> None:
        app = self._app(["homework", "lexicon"], homework=True, lexicon=False)
        CodexApp._retire_disallowed_background_books(app, wait=True)
        self.assertEqual(app.books.requested, ["lexicon"])
        self.assertEqual(app.books.running, ["homework"])

    def test_changing_setting_does_not_close_visible_book(self) -> None:
        app = self._app(["homework"], visible={"homework"}, homework=False, lexicon=False)
        CodexApp._retire_disallowed_background_books(app, only_hidden=True, wait=False)
        self.assertEqual(app.books.requested, [])

    def test_hall_return_and_book_switch_apply_policy(self) -> None:
        app_source = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        hall_part = app_source[app_source.index("    def _show_hall("):app_source.index("    # ---------------------------------------------------------------- books")]
        self.assertIn("self._retire_disallowed_background_books()", hall_part)
        open_part = app_source[app_source.index("    def _open_book("):app_source.index("    def _hide_hall_for_book(")]
        self.assertIn("self._retire_disallowed_background_books(keep_id=book_id)", open_part)

    def test_autostart_explicitly_hides_root_and_shows_mini(self) -> None:
        app_source = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        self.assertIn("self.root.after(150, self._begin_autostart)", app_source)
        begin = app_source[app_source.index("    def _begin_autostart("):app_source.index("    def _set_icon(")]
        for text in ("self.root.withdraw()", "self._suppress_mini_until = 0.0", "self._ensure_autostart_mini"):
            self.assertIn(text, begin)
        visible = app_source[app_source.index("    def _interface_visible("):app_source.index("    def _show_mini(")]
        self.assertIn("self.root.winfo_viewable()", visible)


class BackgroundReminderDefaultTests(unittest.TestCase):
    class _Supervisor:
        def __init__(self):
            self.calls = []

        def ensure_running(self, enabled):
            self.calls.append(bool(enabled))
            return bool(enabled)

    def test_default_is_off(self) -> None:
        from codex.config import DEFAULTS
        self.assertFalse(DEFAULTS["background_reminders"]["enabled"])
        self.assertFalse(DEFAULTS["background_reminders"]["explicit"])
        dummy = SimpleNamespace(config={})
        self.assertFalse(MethodType(CodexApp.background_reminders_enabled, dummy)())

    def test_old_implicit_default_true_is_migrated_to_off(self) -> None:
        dummy = SimpleNamespace(config={"background_reminders": {"enabled": True}})
        with mock.patch("codex.app.save_config") as save:
            CodexApp._migrate_background_reminders_default(dummy)
        section = dummy.config["background_reminders"]
        self.assertFalse(section["enabled"])
        self.assertFalse(section["explicit"])
        self.assertEqual(section["default_off_version"], 2)
        save.assert_called_once()
        self.assertFalse(MethodType(CodexApp.background_reminders_enabled, dummy)())

    def test_explicit_opt_in_is_preserved(self) -> None:
        dummy = SimpleNamespace(config={
            "background_reminders": {"enabled": True, "explicit": True}
        })
        with mock.patch("codex.app.save_config"):
            CodexApp._migrate_background_reminders_default(dummy)
        section = dummy.config["background_reminders"]
        self.assertTrue(section["enabled"])
        self.assertEqual(section["default_off_version"], 2)

    def test_user_toggle_persists_explicit_choice_and_starts_or_stops_worker(self) -> None:
        dummy = SimpleNamespace(
            config={}, _allow_exit=False, _worker_supervisor=self._Supervisor()
        )
        dummy.set_background_reminders = MethodType(CodexApp.set_background_reminders, dummy)
        with mock.patch("codex.app.save_config"):
            dummy.set_background_reminders(True)
            self.assertEqual(dummy.config["background_reminders"], {
                "enabled": True, "explicit": True, "default_off_version": 2,
            })
            dummy.set_background_reminders(False)
            self.assertFalse(dummy.config["background_reminders"]["enabled"])
            self.assertTrue(dummy.config["background_reminders"]["explicit"])
        self.assertEqual(dummy._worker_supervisor.calls, [True, False])

    def test_settings_explain_worker_is_opt_in(self) -> None:
        settings = (ROOT / "codex" / "ui" / "settings.py").read_text(encoding="utf-8")
        self.assertIn("默认关闭", settings)
        self.assertIn("SpellCardLexicon.exe --reminder-worker", settings)
        self.assertIn('"worker": bool(safe(lambda: app.background_reminders_enabled(), False))', settings)


if __name__ == "__main__":
    unittest.main()
