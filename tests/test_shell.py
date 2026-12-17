"""Codex 壳与关于页迁移的静态回归测试（不启动 GUI）。"""
from __future__ import annotations

import json
import hashlib
import os
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

from PIL import Image

from codex.books import BookManager
from codex import book_bridge
from codex.config import load_config, save_config
from codex.homework_license import HomeworkLicenseInfo
from codex.single_instance import request_restore, take_restore
from codex.startup import command as startup_command
from codex.paths import ASSETS_DIR, BOOKS_DIR
from codex.ui.about import AUTHORS, AUTHORS_DIR, CONTRIBUTORS_DIR
from codex.ui.splash import STAGES
from codex.version import APP_VERSION, APP_VERSION_DISPLAY

ROOT = Path(__file__).resolve().parents[1]


class SplashTests(unittest.TestCase):
    def test_version(self) -> None:
        self.assertEqual(APP_VERSION, "2.0.0")
        self.assertEqual(APP_VERSION_DISPLAY, "v2.0")

    def test_book_loading_stages_exist(self) -> None:
        labels = [label for label, _ in STAGES]
        self.assertIn("正在加载符卡作业簿相关文件…", labels)
        self.assertIn("正在加载符卡单词簿相关文件…", labels)
        self.assertEqual(STAGES[0][1], 0.0)
        self.assertEqual(STAGES[-1][1], 1.0)

    def test_splash_blocks_early_skip(self) -> None:
        source = (ROOT / "codex" / "ui" / "splash.py").read_text(encoding="utf-8")
        self.assertNotIn('bind("<Button-1>", lambda _e: self._finish())', source)
        self.assertNotIn('bind("<Key>", lambda _e: self._finish())', source)
        self.assertIn("self._hold", source)


class AboutAssetsTests(unittest.TestCase):
    def test_codex_assets(self) -> None:
        self.assertTrue((ASSETS_DIR / "splash.png").is_file())
        self.assertTrue((ASSETS_DIR / "icon.ico").is_file())
        self.assertTrue((ASSETS_DIR / "icon.png").is_file())
        self.assertTrue((ROOT / "LICENSE").is_file())

    def test_author_avatars(self) -> None:
        self.assertEqual(len(AUTHORS), 3)
        for author in AUTHORS:
            self.assertTrue((AUTHORS_DIR / f"{author['key']}.png").is_file(), author["key"])

    def test_contributor_manifest_and_avatars(self) -> None:
        data = json.loads((CONTRIBUTORS_DIR / "contributors.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["developers"]), 3)
        self.assertGreaterEqual(len(data["code"]), 1)
        self.assertGreaterEqual(len(data["supporters"]), 8)
        for entry in data["developers"] + data["code"] + data["supporters"]:
            avatar = entry.get("avatar")
            self.assertTrue(avatar, entry)
            self.assertTrue((CONTRIBUTORS_DIR / avatar).is_file(), avatar)

    def test_about_text_is_adapted(self) -> None:
        source = (ROOT / "codex" / "ui" / "about.py").read_text(encoding="utf-8")
        self.assertIn("两册秘典，一页一页翻开", source)
        self.assertIn("这座书库不是一个人建起来的", source)
        self.assertIn("谢谢你们真的把它翻开", source)
        self.assertIn("关于程序", source)
        self.assertIn("关于作者", source)
        self.assertIn("感谢同行", source)


class HomeworkEntryRemovalTests(unittest.TestCase):
    def test_topbar_entries_removed(self) -> None:
        source = (BOOKS_DIR / "homework" / "app.pyw").read_text(encoding="utf-8")
        for text in ("✦  关于程序", "✿  关于作者", "✿  感谢同行"):
            self.assertNotIn(text, source)

    def test_settings_about_card_removed(self) -> None:
        source = (BOOKS_DIR / "homework" / "modules" / "settings_center.py").read_text(encoding="utf-8")
        self.assertNotIn('self._button(row, "关于程序"', source)
        self.assertNotIn('self._card(body, "关于"', source)


class TrayTests(unittest.TestCase):
    def test_codex_tray_menu(self) -> None:
        source = (ROOT / "codex" / "tray.py").read_text(encoding="utf-8")
        self.assertIn("符卡 Codex 大厅", source)
        self.assertIn("符卡作业簿", source)
        self.assertIn("符卡单词簿", source)
        self.assertIn("设置", source)
        self.assertIn("关于符卡 Codex", source)
        self.assertIn("退出符卡 Codex", source)
        self.assertNotIn("SpellCardHomeworkTray", source)


class BookIntegrationTests(unittest.TestCase):
    def test_book_manifests(self) -> None:
        manager = BookManager()
        self.assertEqual([spec.id for spec in manager.specs], ["homework", "lexicon"])
        for spec in manager.specs:
            self.assertTrue(spec.working_dir.is_dir(), spec.id)
            self.assertIn("--from-codex", spec.args)
            self.assertTrue(spec.dev_app is not None and spec.dev_app.is_file(), spec.id)
            command, cwd = manager._command(spec)
            self.assertTrue(any("app.pyw" in str(part) for part in command))
            self.assertEqual(cwd, spec.working_dir)

    def test_launch_args_include_codex_ipc(self) -> None:
        manager = BookManager()
        spec = manager.get("homework")
        self.assertIsNotNone(spec)
        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}):
                command, _cwd = manager._command(spec)
                self.assertIn("--from-codex", command)
                self.assertIn("--codex-ipc", command)
                self.assertIn(runtime, command)

    def test_return_request_roundtrip(self) -> None:
        class _Proc:
            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}):
                book_bridge.prepare_launch("homework")
                manager = BookManager()
                manager._procs["homework"] = _Proc()
                path = book_bridge.return_path("homework")
                path.write_text('{"pid": 1}', encoding="utf-8")
                self.assertEqual(manager.consume_return_requests(), ["homework"])
                self.assertFalse(path.exists())
                self.assertEqual(manager.consume_return_requests(), [])

    def test_show_and_status_files(self) -> None:
        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}):
                book_bridge.prepare_launch("lexicon")
                self.assertTrue(book_bridge.request_show("lexicon", 123))
                self.assertTrue(book_bridge.show_path("lexicon").is_file())
                status = {
                    "schema": 1, "id": "lexicon", "pid": 123,
                    "started_at": 0, "heartbeat_at": time.time(),
                    "window": "normal",
                }
                book_bridge.status_path("lexicon").write_text(
                    json.dumps(status), encoding="utf-8"
                )
                self.assertTrue(book_bridge.bridge_alive("lexicon", 123))
                self.assertFalse(book_bridge.bridge_alive("lexicon", 456))

    def test_focus_uses_bridge_when_window_is_hidden(self) -> None:
        class _Proc:
            pid = 4321

            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}):
                book_bridge.prepare_launch("homework")
                manager = BookManager()
                manager._procs["homework"] = _Proc()
                book_bridge.status_path("homework").write_text(
                    json.dumps({
                        "schema": 1, "id": "homework", "pid": 4321,
                        "started_at": 0, "heartbeat_at": time.time(),
                        "window": "withdrawn",
                    }),
                    encoding="utf-8",
                )
                with mock.patch("codex.books.find_process_main_window", return_value=0):
                    self.assertTrue(manager.focus("homework"))
                self.assertTrue(book_bridge.show_path("homework").is_file())

    def test_reveal_running_books_requests_show(self) -> None:
        class _Proc:
            pid = 4321

            def poll(self):
                return None

        with tempfile.TemporaryDirectory() as runtime:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": runtime}):
                book_bridge.prepare_launch("homework")
                manager = BookManager()
                manager._procs["homework"] = _Proc()
                book_bridge.status_path("homework").write_text(
                    json.dumps({
                        "schema": 1, "id": "homework", "pid": 4321,
                        "started_at": 0, "heartbeat_at": time.time(),
                        "window": "withdrawn",
                    }),
                    encoding="utf-8",
                )
                with mock.patch("codex.books.find_process_main_window", return_value=0):
                    manager.reveal_running_books()
                self.assertTrue(book_bridge.show_path("homework").is_file())

    def test_homework_codex_mode_guards(self) -> None:
        source = (BOOKS_DIR / "homework" / "app.pyw").read_text(encoding="utf-8")
        self.assertIn('self._from_codex = "--from-codex" in sys.argv', source)
        self.assertIn('splash = None', source)
        self.assertIn('if self._from_codex:', source)


class LicenseStateTests(unittest.TestCase):
    def test_locked_access_states(self) -> None:
        for access in ("fresh", "expired", "tampered"):
            self.assertTrue(HomeworkLicenseInfo(access, "", 0, "-").is_locked, access)
        for access in ("licensed", "trial", "unknown"):
            self.assertFalse(HomeworkLicenseInfo(access, "", 0, "-").is_locked, access)
        self.assertTrue(HomeworkLicenseInfo("trial", "", 2, "-").is_trial)

    def test_card_license_texts(self) -> None:
        source = (ROOT / "codex" / "ui" / "hall.py").read_text(encoding="utf-8")
        self.assertIn("试炼中（剩余", source)
        self.assertIn("锁定 · 需要激活授权", source)
        self.assertIn("锁定 · 试用到期", source)
        self.assertIn("点击解锁", source)


class IconTests(unittest.TestCase):
    def test_icon_copies_match(self) -> None:
        master = ASSETS_DIR / "icon.png"
        expected = hashlib.sha256(master.read_bytes()).hexdigest()
        for path in (
            BOOKS_DIR / "homework" / "assets" / "icon.png",
            BOOKS_DIR / "lexicon" / "assets" / "icon.png",
            BOOKS_DIR / "homework" / "Pictures" / "程序图标.png",
        ):
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected, str(path))
        with Image.open(master) as image:
            self.assertEqual(image.size, (1024, 1024))

    def test_ico_has_small_to_large_sizes(self) -> None:
        for path in (
            ASSETS_DIR / "icon.ico",
            BOOKS_DIR / "homework" / "assets" / "icon.ico",
            BOOKS_DIR / "lexicon" / "assets" / "icon.ico",
        ):
            with Image.open(path) as image:
                sizes = set(image.info.get("sizes") or [])
                self.assertIn((16, 16), sizes, str(path))
                self.assertIn((32, 32), sizes, str(path))
                self.assertIn((256, 256), sizes, str(path))
                self.assertEqual(image.format, "ICO")

    def test_derived_icons_exist(self) -> None:
        expected = {
            "assets/toast_icon.png": (96, 96),
            "docs/assets/img/favicon.png": (64, 64),
        }
        for relative, size in expected.items():
            path = BOOKS_DIR / "homework" / relative
            with Image.open(path) as image:
                self.assertEqual(image.size, size, str(path))


class SingleInstanceTests(unittest.TestCase):
    def test_restore_request_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_RUNTIME": temp_dir}):
                request_restore()
                self.assertIsNotNone(take_restore())
                self.assertIsNone(take_restore())

    def test_entrypoint_uses_single_instance(self) -> None:
        source = (ROOT / "codex.pyw").read_text(encoding="utf-8")
        self.assertIn("from codex.single_instance import begin, request_restore", source)
        self.assertIn("if not begin():", source)


class MiniWindowTests(unittest.TestCase):
    def test_mini_actions(self) -> None:
        source = (ROOT / "codex" / "ui" / "mini.py").read_text(encoding="utf-8")
        for label in ("符卡 Codex 大厅", "符卡作业簿", "符卡单词簿", "设置", "退出符卡 Codex"):
            self.assertIn(label, source)
        self.assertIn("CAPSULE_W = 348", source)
        self.assertIn("_schedule_capsule", source)
        self.assertIn("on_restore=self._restore_last_interface", (ROOT / "codex" / "app.py").read_text(encoding="utf-8"))


class ConfigTests(unittest.TestCase):
    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            with mock.patch.dict(os.environ, {"SPELLCARD_CODEX_HOME": temp_dir}):
                config = load_config()
                self.assertEqual(config["version"], "2.0.0")
                self.assertTrue(config["startup"]["enabled"])
                config["mini"]["pos"] = [123, 456]
                self.assertTrue(save_config(config))
                self.assertEqual(load_config()["mini"]["pos"], [123, 456])

    def test_startup_command_is_codex(self) -> None:
        result = startup_command(str(ROOT / "codex.pyw"))
        self.assertIn("--autostart", result)
        self.assertIn("codex.pyw", result.lower())

    def test_autostart_branch_exists(self) -> None:
        source = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        self.assertIn("if self._autostart:", source)
        self.assertIn("self._show_hall(show=False)", source)


class SettingsIntegrationTests(unittest.TestCase):
    def test_settings_targets_are_wired(self) -> None:
        source = (ROOT / "codex" / "ui" / "settings.py").read_text(encoding="utf-8")
        for text in (
            "设置目标程序", "符卡作业簿", "符卡单词簿",
            "LexiconSettingsPanel", "ModuleSettingsContext",
            "SettingsPanel", "开机自启", "桌面小窗",
        ):
            self.assertIn(text, source)
        app_source = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        self.assertIn("on_settings=self._open_settings", app_source)
        self.assertIn("SettingsWindow", app_source)
        hall_source = (ROOT / "codex" / "ui" / "hall.py").read_text(encoding="utf-8")
        self.assertIn("settings_link", hall_source)
        tray_source = (ROOT / "codex" / "tray.py").read_text(encoding="utf-8")
        self.assertIn('self._emit("settings")', tray_source)
        mini_source = (ROOT / "codex" / "ui" / "mini.py").read_text(encoding="utf-8")
        self.assertIn('("settings", "设置")', mini_source)


class BookBridgeTests(unittest.TestCase):
    def test_book_bridges_and_return_buttons_exist(self) -> None:
        hw_bridge = (BOOKS_DIR / "homework" / "modules" / "codex_bridge.py").read_text(
            encoding="utf-8"
        )
        lex_bridge = (BOOKS_DIR / "lexicon" / "lexicon" / "codex_bridge.py").read_text(
            encoding="utf-8"
        )
        for source in (hw_bridge, lex_bridge):
            self.assertIn(".status.json", source)
            self.assertIn(".return.json", source)
            self.assertIn(".show.json", source)
            self.assertIn(".quit.json", source)
        hw_app = (BOOKS_DIR / "homework" / "app.pyw").read_text(encoding="utf-8")
        lex_app = (BOOKS_DIR / "lexicon" / "lexicon" / "ui" / "app.py").read_text(
            encoding="utf-8"
        )
        for source in (hw_app, lex_app):
            self.assertIn("返回符卡 Codex", source)
        app_source = (ROOT / "codex" / "app.py").read_text(encoding="utf-8")
        self.assertIn("consume_return_requests", app_source)
        books_source = (ROOT / "codex" / "books.py").read_text(encoding="utf-8")
        self.assertIn("request_show", books_source)
        self.assertIn("--codex-ipc", books_source)


if __name__ == "__main__":
    unittest.main()
