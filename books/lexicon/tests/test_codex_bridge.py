# -*- coding: utf-8 -*-
"""Codex IPC 桥的自检（无交互，Tk 不可用时自动跳过界面相关用例）。"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lexicon import codex_bridge as cb  # noqa: E402
from lexicon.codex_bridge import CodexBridge, parse_codex_bridge_argv  # noqa: E402


def _make_root(test: unittest.TestCase) -> tk.Tk:
    try:
        root = tk.Tk()
    except tk.TclError:
        test.skipTest("Tk display is unavailable")
    root.withdraw()
    return root


class ParseTests(unittest.TestCase):
    def test_requires_both_flags(self):
        runtime = str(Path(tempfile.gettempdir()) / "lexicon ipc test")
        self.assertEqual(parse_codex_bridge_argv([]), (False, None))
        self.assertEqual(parse_codex_bridge_argv(["--review"]), (False, None))
        self.assertEqual(parse_codex_bridge_argv(["--from-codex"]), (False, None))
        self.assertEqual(parse_codex_bridge_argv(["--codex-ipc", runtime]), (False, None))

    def test_separate_pair(self):
        runtime = str(Path(tempfile.gettempdir()) / "lexicon ipc test")
        enabled, path = parse_codex_bridge_argv(
            ["--from-codex", "--codex-ipc", runtime, "--review"]
        )
        self.assertTrue(enabled)
        self.assertEqual(path, Path(runtime).expanduser().resolve())

    def test_equals_form(self):
        runtime = str(Path(tempfile.gettempdir()) / "lexicon-equals")
        enabled, path = parse_codex_bridge_argv(
            [f"--codex-ipc={runtime}", "--from-codex"]
        )
        self.assertTrue(enabled)
        self.assertEqual(path, Path(runtime).expanduser().resolve())

    def test_missing_value_disables(self):
        self.assertEqual(
            parse_codex_bridge_argv(["--from-codex", "--codex-ipc"]), (False, None)
        )
        self.assertEqual(
            parse_codex_bridge_argv(["--from-codex", "--codex-ipc", "--review"]),
            (False, None),
        )


class BridgeFileTests(unittest.TestCase):
    def test_disabled_bridge_has_no_side_effects(self):
        root = _make_root(self)
        then = time.time()
        try:
            bridge = CodexBridge(root, on_show=lambda: None, argv=["--from-codex"])
            self.assertFalse(bridge.enabled)
            self.assertIsNone(bridge.runtime_dir)
            self.assertIsNone(bridge.status_path)
            self.assertIsNone(bridge.return_path)
            self.assertIsNone(bridge.show_path)
            self.assertIsNone(bridge.quit_path)
            self.assertIsNone(bridge._heartbeat_job)
            self.assertIsNone(bridge._poll_job)
            self.assertFalse(bridge.request_return())
            self.assertFalse(bridge.refresh_status())
            bridge.poll_once()
            bridge.shutdown()
            self.assertLess(time.time() - then, 3.0)
        finally:
            root.destroy()

    def test_status_return_and_shutdown(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            bridge = None
            try:
                bridge = CodexBridge(
                    root,
                    on_show=lambda: None,
                    argv=["--from-codex", "--codex-ipc", tmp],
                )
                self.assertTrue(bridge.enabled)
                status_path = Path(tmp) / "book_lexicon.status.json"
                return_path = Path(tmp) / "book_lexicon.return.json"
                self.assertTrue(status_path.exists())
                self.assertFalse(return_path.exists())
                first = json.loads(status_path.read_text(encoding="utf-8"))
                self.assertEqual(first["schema"], 1)
                self.assertEqual(first["id"], "lexicon")
                self.assertEqual(first["pid"], os.getpid())
                self.assertIsInstance(first["started_at"], float)
                self.assertIsInstance(first["heartbeat_at"], float)
                self.assertEqual(first["window"], "withdrawn")

                time.sleep(0.02)
                self.assertTrue(bridge.refresh_status())
                second = json.loads(status_path.read_text(encoding="utf-8"))
                self.assertEqual(second["started_at"], first["started_at"])
                self.assertGreaterEqual(second["heartbeat_at"], first["heartbeat_at"])

                self.assertTrue(bridge.request_return())
                data = json.loads(return_path.read_text(encoding="utf-8"))
                self.assertEqual(
                    set(data), {"schema", "id", "pid", "time"}
                )
                self.assertEqual(data["schema"], 1)
                self.assertEqual(data["id"], "lexicon")
                self.assertEqual(data["pid"], os.getpid())
                self.assertIsInstance(data["time"], float)
                self.assertFalse(list(Path(tmp).glob("*.tmp")))

                bridge.shutdown()
                bridge.shutdown()  # 幂等
                self.assertFalse(status_path.exists())
                self.assertFalse(return_path.exists())
            finally:
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_poll_consumes_show_and_quit(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[str] = []
            bridge = None
            try:
                bridge = CodexBridge(
                    root,
                    on_show=lambda: calls.append("show"),
                    on_quit=lambda: calls.append("quit"),
                    argv=["--from-codex", "--codex-ipc", tmp],
                )
                show = Path(tmp) / "book_lexicon.show.json"
                quit_file = Path(tmp) / "book_lexicon.quit.json"
                show.write_text("{}", encoding="utf-8")
                bridge.poll_once()
                self.assertEqual(calls, ["show"])
                self.assertFalse(show.exists())
                bridge.poll_once()
                self.assertEqual(calls, ["show"])

                quit_file.write_text("{}", encoding="utf-8")
                bridge.poll_once()
                self.assertEqual(calls, ["show", "quit"])
                self.assertFalse(quit_file.exists())
                bridge.poll_once()
                self.assertEqual(calls, ["show", "quit"])
            finally:
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_callback_errors_are_swallowed(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[str] = []
            bridge = None
            try:
                def boom():
                    raise RuntimeError("boom")

                bridge = CodexBridge(
                    root,
                    book_id="probe",
                    on_show=boom,
                    on_quit=lambda: calls.append("quit"),
                    argv=["--from-codex", "--codex-ipc", tmp],
                )
                show = Path(tmp) / "book_probe.show.json"
                quit_file = Path(tmp) / "book_probe.quit.json"
                show.write_text("{}", encoding="utf-8")
                quit_file.write_text("{}", encoding="utf-8")
                bridge.poll_once()  # 不应抛异常
                self.assertEqual(calls, ["quit"])
                self.assertFalse(show.exists())
                self.assertFalse(quit_file.exists())
            finally:
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_timers_heartbeat_and_poll(self):
        old_status = cb.STATUS_INTERVAL_MS
        old_poll = cb.POLL_INTERVAL_MS
        cb.STATUS_INTERVAL_MS = 40
        cb.POLL_INTERVAL_MS = 40
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            calls: list[str] = []
            bridge = None
            try:
                bridge = CodexBridge(
                    root,
                    on_show=lambda: calls.append("show"),
                    argv=["--from-codex", "--codex-ipc", tmp],
                )
                status_path = Path(tmp) / "book_lexicon.status.json"
                first = json.loads(status_path.read_text(encoding="utf-8"))
                show = Path(tmp) / "book_lexicon.show.json"
                show.write_text("{}", encoding="utf-8")
                time.sleep(0.25)
                root.update()
                second = json.loads(status_path.read_text(encoding="utf-8"))
                self.assertGreaterEqual(second["heartbeat_at"], first["heartbeat_at"])
                self.assertGreater(second["heartbeat_at"], first["heartbeat_at"])
                self.assertEqual(calls, ["show"])
                self.assertFalse(show.exists())
                self.assertIsNotNone(bridge._heartbeat_job)
                self.assertIsNotNone(bridge._poll_job)
            finally:
                cb.STATUS_INTERVAL_MS = old_status
                cb.POLL_INTERVAL_MS = old_poll
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_creates_missing_runtime_dir(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "runtime"
            bridge = None
            try:
                bridge = CodexBridge(
                    root,
                    on_show=lambda: None,
                    argv=["--from-codex", "--codex-ipc", str(target)],
                )
                self.assertTrue(target.is_dir())
                self.assertTrue((target / "book_lexicon.status.json").exists())
            finally:
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_unwritable_runtime_dir_is_tolerated(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "blocker"
            blocker.write_text("x", encoding="utf-8")
            bridge = None
            try:
                bridge = CodexBridge(
                    root,
                    on_show=lambda: None,
                    argv=["--from-codex", "--codex-ipc", str(blocker / "sub")],
                )
                self.assertTrue(bridge.enabled)
                self.assertFalse(bridge.refresh_status())
                self.assertFalse(bridge.request_return())
                bridge.poll_once()
                root.update()  # 定时器回调也不能抛异常
            finally:
                if bridge is not None:
                    bridge.shutdown()
                root.destroy()

    def test_root_destroy_cleans_up_files(self):
        root = _make_root(self)
        with tempfile.TemporaryDirectory() as tmp:
            bridge = CodexBridge(
                root,
                on_show=lambda: None,
                argv=["--from-codex", "--codex-ipc", tmp],
            )
            status_path = Path(tmp) / "book_lexicon.status.json"
            return_path = Path(tmp) / "book_lexicon.return.json"
            self.assertTrue(status_path.exists())
            self.assertTrue(bridge.request_return())
            self.assertTrue(return_path.exists())
            root.destroy()
            self.assertFalse(status_path.exists())
            self.assertFalse(return_path.exists())
            self.assertIsNone(bridge._heartbeat_job)
            self.assertIsNone(bridge._poll_job)
            bridge.shutdown()

    def test_codex_lost_callback_fires_once(self):
        root = _make_root(self)
        lost = []
        with tempfile.TemporaryDirectory() as tmp:
            heartbeat = Path(tmp) / "codex_alive.ts"
            heartbeat.write_text(str(time.time()), encoding="utf-8")
            bridge = CodexBridge(
                root,
                on_show=lambda: None,
                on_codex_lost=lambda: lost.append("lost"),
                argv=["--from-codex", "--codex-ipc", tmp],
            )
            try:
                bridge.poll_once()
                heartbeat.write_text(str(time.time() - 60.0), encoding="utf-8")
                bridge._codex_last_seen = time.time() - 10.0
                bridge.poll_once()
                bridge.poll_once()
                self.assertEqual(lost, ["lost"])
            finally:
                bridge.shutdown()
        root.destroy()


class AppIntegrationTests(unittest.TestCase):
    def _restore_home(self, old_home):
        if old_home is None:
            os.environ.pop("SPELLCARD_LEXICON_HOME", None)
        else:
            os.environ["SPELLCARD_LEXICON_HOME"] = old_home

    def _launch(self, extra_args):
        from lexicon.ui.app import LexiconApp

        old_argv = sys.argv[:]
        old_home = os.environ.get("SPELLCARD_LEXICON_HOME")
        home = tempfile.mkdtemp(prefix="lexicon-bridge-test-")
        os.environ["SPELLCARD_LEXICON_HOME"] = home
        sys.argv = ["app.pyw", *extra_args]
        try:
            app = LexiconApp()
        except tk.TclError:
            sys.argv = old_argv
            self._restore_home(old_home)
            shutil.rmtree(home, ignore_errors=True)
            self.skipTest("Tk display is unavailable")
        except Exception:
            sys.argv = old_argv
            self._restore_home(old_home)
            shutil.rmtree(home, ignore_errors=True)
            raise
        try:
            app.withdraw()
            # 让 App 里 after(100, _apply_window_icon) 的定时任务先跑掉，
            # 避免测试快速销毁 root 时留下 Tk 的 “invalid command name” 噪声。
            time.sleep(0.12)
            app.update()
        except tk.TclError:
            pass
        return app, old_argv, old_home, home

    def _close(self, app, old_argv, old_home, home):
        try:
            # 取消 App 自身挂起的 after 任务，避免测试快速销毁 root 后
            # 这些 Tk 回调在后续解释器里报 “invalid command name”。
            try:
                for job in app.tk.splitlist(app.tk.call("after", "info")):
                    try:
                        app.after_cancel(job)
                    except Exception:
                        pass
            except Exception:
                pass
            app._on_close()
        except Exception:
            try:
                app.destroy()
            except Exception:
                pass
        finally:
            sys.argv = old_argv
            self._restore_home(old_home)
            shutil.rmtree(home, ignore_errors=True)

    def test_bridge_mode_shows_button_and_returns(self):
        with tempfile.TemporaryDirectory() as runtime:
            app, old_argv, old_home, home = self._launch(
                ["--from-codex", "--codex-ipc", runtime]
            )
            try:
                self.assertIsNotNone(app.codex_bridge)
                self.assertTrue(app.codex_bridge.enabled)
                button = app.codex_return_button
                self.assertIsNotNone(button)
                self.assertEqual(button.cget("text"), "返回符卡 Codex")
                status_path = Path(runtime) / "book_lexicon.status.json"
                return_path = Path(runtime) / "book_lexicon.return.json"
                self.assertTrue(status_path.exists())

                button.invoke()
                app.update_idletasks()
                self.assertEqual(app.state(), "withdrawn")
                self.assertTrue(return_path.exists())
                data = json.loads(return_path.read_text(encoding="utf-8"))
                self.assertEqual(data["schema"], 1)
                self.assertEqual(data["id"], "lexicon")
                self.assertEqual(data["pid"], os.getpid())
                self.assertIsInstance(data["time"], float)
                status = json.loads(status_path.read_text(encoding="utf-8"))
                self.assertEqual(status["window"], "withdrawn")
                self.assertTrue(app.winfo_exists())

                show = Path(runtime) / "book_lexicon.show.json"
                show.write_text("{}", encoding="utf-8")
                app.codex_bridge.poll_once()
                app.update_idletasks()
                self.assertEqual(app.state(), "normal")
                self.assertFalse(show.exists())
            finally:
                self._close(app, old_argv, old_home, home)
            self.assertFalse(status_path.exists())
            self.assertFalse(return_path.exists())

    def test_codex_close_request_hides_instead_of_exiting(self):
        with tempfile.TemporaryDirectory() as runtime:
            app, old_argv, old_home, home = self._launch(
                ["--from-codex", "--codex-ipc", runtime]
            )
            try:
                app.deiconify()
                app.update_idletasks()
                app._on_close_request()
                app.update_idletasks()
                self.assertEqual(app.state(), "withdrawn")
                self.assertTrue(app.winfo_exists())
                self.assertFalse(app._codex_lost)
            finally:
                self._close(app, old_argv, old_home, home)

    def test_codex_lost_restores_window(self):
        with tempfile.TemporaryDirectory() as runtime:
            app, old_argv, old_home, home = self._launch(
                ["--from-codex", "--codex-ipc", runtime]
            )
            try:
                app.withdraw()
                app._on_codex_lost()
                app.update_idletasks()
                self.assertTrue(app._codex_lost)
                self.assertEqual(app.state(), "normal")
            finally:
                self._close(app, old_argv, old_home, home)

    def test_no_button_and_no_bridge_without_both_flags(self):
        with tempfile.TemporaryDirectory() as runtime:
            for extra in (
                [],
                ["--from-codex"],
                ["--codex-ipc", runtime],
            ):
                with self.subTest(args=extra):
                    app, old_argv, old_home, home = self._launch(extra)
                    try:
                        self.assertFalse(app._codex_bridge_enabled)
                        self.assertIsNone(app.codex_bridge)
                        self.assertIsNone(app.codex_return_button)
                    finally:
                        self._close(app, old_argv, old_home, home)
            self.assertEqual(list(Path(runtime).glob("book_lexicon.*.json")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
