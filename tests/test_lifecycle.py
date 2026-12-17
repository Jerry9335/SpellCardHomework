"""Book lifecycle, startup migration, install marker and source guards."""
from __future__ import annotations

import os
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from codex import book_bridge, install, startup
from codex.app import CodexApp
from codex.books import BookManager
from codex.config import load_config
from codex.paths import BOOKS_DIR


ROOT = Path(__file__).resolve().parents[1]


class HeartbeatTests(unittest.TestCase):
    def test_heartbeat_roundtrip_and_staleness(self) -> None:
        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(
                os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}, clear=False
            ):
                self.assertTrue(book_bridge.write_heartbeat(now=100.0))
                self.assertEqual(book_bridge.read_heartbeat(), 100.0)
                self.assertTrue(book_bridge.codex_alive(max_age=5, now=104.9))
                self.assertFalse(book_bridge.codex_alive(max_age=5, now=105.1))
                book_bridge.clear_heartbeat()
                self.assertFalse(book_bridge.codex_alive(max_age=5, now=104.0))

    def test_book_manager_quit_request_uses_bridge(self) -> None:
        class _Proc:
            pid = 4321

            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(
                os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}, clear=False
            ):
                book_bridge.prepare_launch("homework")
                status = {
                    "schema": 1, "id": "homework", "pid": 4321,
                    "started_at": 0, "heartbeat_at": time.time(),
                    "window": "withdrawn",
                }
                book_bridge.status_path("homework").write_text(
                    json.dumps(status), encoding="utf-8"
                )
                manager = BookManager()
                manager._procs["homework"] = _Proc()
                self.assertTrue(manager.request_quit("homework"))
                self.assertTrue(book_bridge.quit_path("homework").is_file())


class StartupMigrationTests(unittest.TestCase):
    APP = str(ROOT / "codex.pyw")

    def test_current_accepts_named_run_value(self) -> None:
        # Regression: migrate_legacy_homework calls current(LEGACY_HOMEWORK_VALUE);
        # current() must accept that explicit value name in the real/frozen path.
        self.assertIsInstance(
            startup.current(startup.LEGACY_HOMEWORK_VALUE), str
        )

    def test_no_legacy_run_does_not_create_codex_run(self) -> None:
        with mock.patch("codex.startup.current", return_value=""), \
                mock.patch("codex.startup.sync") as sync, \
                mock.patch("codex.startup.delete_value") as delete:
            result = startup.migrate_legacy_homework(self.APP)
        self.assertFalse(result["found"])
        self.assertFalse(result["migrated"])
        sync.assert_not_called()
        delete.assert_not_called()

    def test_legacy_run_migrates(self) -> None:
        with mock.patch(
            "codex.startup.current", return_value='"C:\\old\\SpellCardHomework.exe" --autostart'
        ), mock.patch("codex.startup.sync", return_value=(True, "ok")) as sync, \
                mock.patch("codex.startup.delete_value", return_value=(True, "removed")) as delete:
            result = startup.migrate_legacy_homework(self.APP)
        self.assertTrue(result["found"])
        self.assertTrue(result["migrated"])
        self.assertIn("SpellCardHomework.exe", str(result["legacy_command"]))
        sync.assert_called_once_with(True, self.APP)
        delete.assert_called_once_with(startup.LEGACY_HOMEWORK_VALUE)

    def test_failed_write_keeps_old_value(self) -> None:
        with mock.patch(
            "codex.startup.current", return_value="old --autostart"
        ), mock.patch("codex.startup.sync", return_value=(False, "denied")), \
                mock.patch("codex.startup.delete_value") as delete:
            result = startup.migrate_legacy_homework(self.APP)
        self.assertTrue(result["found"])
        self.assertFalse(result["ok"])
        self.assertFalse(result["migrated"])
        delete.assert_not_called()

    def test_failed_delete_rolls_back_new_value(self) -> None:
        with mock.patch(
            "codex.startup.current", return_value="old --autostart"
        ), mock.patch("codex.startup.sync", return_value=(True, "ok")) as sync, \
                mock.patch("codex.startup.delete_value", return_value=(False, "denied")):
            result = startup.migrate_legacy_homework(self.APP)
        self.assertTrue(result["found"])
        self.assertFalse(result["ok"])
        self.assertFalse(result["migrated"])
        sync.assert_any_call(False, self.APP)


class InstallMarkerTests(unittest.TestCase):
    def test_marker_write_read_in_isolated_local_dir(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with mock.patch.dict(
                os.environ, {"SPELLCARD_CODEX_LOCAL_HOME": temp}, clear=False
            ):
                self.assertIsNone(install.read_marker())
                self.assertTrue(install.write_marker("2.0.0", "C:\\Codex"))
                marker = install.read_marker()
                self.assertIsNotNone(marker)
                self.assertEqual(marker["version"], "2.0.0")
                self.assertEqual(marker["install_dir"], "C:\\Codex")
                self.assertTrue((Path(temp) / "install.marker").is_file())

    def test_install_marker_source_classification(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            with mock.patch.dict(
                os.environ, {"SPELLCARD_CODEX_LOCAL_HOME": temp}, clear=False
            ):
                install.write_marker("2.0.0", "C:\\dist", "app")
                self.assertFalse(install.is_setup_installed())
                install.write_marker("2.0.0", "C:\\Program Files\\SpellCardCodex", "installer")
                self.assertTrue(install.is_setup_installed())


class DefaultStartupApplicationTests(unittest.TestCase):
    APP = str(ROOT / "codex.pyw")

    def _dummy(self, enabled: bool = True, applied: bool = False):
        return SimpleNamespace(config={
            "startup": {"enabled": enabled, "applied": applied, "registered": False},
            "migration": {},
        })

    def test_frozen_default_registers_codex_run(self) -> None:
        dummy = self._dummy()
        with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_NO_AUTOSTART": "0"}), \
                mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch("codex.app.startup.migrate_legacy_homework", return_value={
                    "found": False, "ok": True, "migrated": False,
                }) as migrate, \
                mock.patch("codex.app.startup.sync", return_value=(True, "ok")) as sync, \
                mock.patch("codex.app.startup.is_enabled", return_value=True), \
                mock.patch("codex.app.save_config"):
            CodexApp._migrate_legacy_startup(dummy)
        migrate.assert_called_once_with(self.APP)
        sync.assert_called_once_with(True, self.APP)
        self.assertTrue(dummy.config["startup"]["applied"])
        self.assertTrue(dummy.config["startup"]["registered"])
        self.assertTrue(dummy.config["migration"]["homework_run_migrated"])

    def test_explicitly_disabled_preference_is_not_reopened(self) -> None:
        dummy = self._dummy(enabled=False)
        with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_NO_AUTOSTART": "0"}), \
                mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch("codex.app.startup.migrate_legacy_homework", return_value={
                    "found": False, "ok": True, "migrated": False,
                }), \
                mock.patch("codex.app.startup.sync") as sync, \
                mock.patch("codex.app.save_config"):
            CodexApp._migrate_legacy_startup(dummy)
        sync.assert_not_called()
        self.assertTrue(dummy.config["startup"]["applied"])

    def test_migrated_legacy_run_sets_applied(self) -> None:
        dummy = self._dummy()
        with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_NO_AUTOSTART": "0"}), \
                mock.patch.object(sys, "frozen", True, create=True), \
                mock.patch("codex.app.startup.migrate_legacy_homework", return_value={
                    "found": True, "ok": True, "migrated": True,
                    "legacy_command": "old --autostart",
                }), \
                mock.patch("codex.app.startup.sync") as sync, \
                mock.patch("codex.app.startup.is_enabled", return_value=True), \
                mock.patch("codex.app.save_config"):
            CodexApp._migrate_legacy_startup(dummy)
        sync.assert_not_called()
        self.assertTrue(dummy.config["startup"]["applied"])
        self.assertEqual(dummy.config["migration"]["legacy_homework_command"], "old --autostart")


class SourceGuardTests(unittest.TestCase):
    def test_codex_update_config_and_ui_hooks_exist(self) -> None:
        config = load_config()
        self.assertIn("update", config)
        self.assertIn("repo", config["update"])
        settings = (ROOT / "codex" / "ui" / "settings.py").read_text(encoding="utf-8")
        self.assertIn("统一更新", settings)
        self.assertIn("检查更新", settings)
        app = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        for text in (
            "open_update_window", "install_update", "_exit_current_book",
            "state_provider=self._tray_menu_state", "book_bridge.write_heartbeat",
        ):
            self.assertIn(text, app)

    def test_tray_and_mini_have_exit_current_book(self) -> None:
        tray = (ROOT / "codex" / "tray.py").read_text(encoding="utf-8")
        self.assertIn("退出当前书", tray)
        self.assertIn('_emit("exit_book")', tray)
        mini = (ROOT / "codex" / "ui" / "mini.py").read_text(encoding="utf-8")
        self.assertIn("退出当前书", mini)
        self.assertIn('("exit_book", "退出当前书")', mini)

    def test_book_windows_hide_and_exit_hooks(self) -> None:
        hw = (BOOKS_DIR / "homework" / "app.pyw").read_text(encoding="utf-8")
        lex = (BOOKS_DIR / "lexicon" / "lexicon" / "ui" / "app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("_codex_hide_to_background", hw)
        self.assertIn("_on_codex_lost", hw)
        self.assertIn("_on_close_request", lex)
        self.assertIn("_hide_to_codex_background", lex)
        self.assertIn("_on_codex_lost", lex)
        self.assertIn("on_codex_lost=", hw)
        self.assertIn("on_codex_lost=", lex)

    def test_homework_self_update_is_disabled(self) -> None:
        app = (BOOKS_DIR / "homework" / "app.pyw").read_text(encoding="utf-8")
        panel = (BOOKS_DIR / "homework" / "modules" / "settings_panel.py").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("app._schedule_update_check(first_launch=", app)
        self.assertIn("Codex 分发版：更新由符卡 Codex 整包接管", app)
        self.assertNotIn("让文文定期去打听新版本", panel)
        self.assertNotIn('"立即打听"', panel)
        self.assertIn("更新由符卡 Codex 统一管理", panel)

    def test_installer_and_build_files_exist(self) -> None:
        for relative in (
            "SpellCardCodex.spec",
            "installer/SpellCardCodex.iss",
            "installer/version_info_codex.txt",
            "books/lexicon/SpellCardLexicon.spec",
            "tools/build_codex.ps1",
            "tools/build_lexicon_exe.ps1",
            "tools/make_update_manifest.py",
        ):
            self.assertTrue((ROOT / relative).is_file(), relative)
        iss = (ROOT / "installer" / "SpellCardCodex.iss").read_text(encoding="utf-8")
        for text in (
            "AppId={{8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10}",
            "AppMutex=Local\\SpellCardCodex.SingleInstance",
            "CloseApplicationsFilter=SpellCardCodex.exe,SpellCardHomework.exe,SpellCardLexicon.exe",
            "MigrateLegacyRun", "WriteInstallMarker", "RemoveUserData",
        ):
            self.assertIn(text, iss)

    def test_app_menu_state_does_not_touch_tk(self) -> None:
        app = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        self.assertIn("_tray_menu_state", app)
        self.assertIn("self._last_running", app)

if __name__ == "__main__":
    unittest.main()
