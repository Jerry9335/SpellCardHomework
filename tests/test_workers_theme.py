"""Codex P1 worker supervisor, theme and multi-monitor helpers."""
from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from codex import theme
from codex.books import BookSpec
from codex.workers import ReminderWorkerSupervisor
from codex.win32 import monitor_work_area


ROOT = Path(__file__).resolve().parents[1]


class _FakeProc:
    def __init__(self) -> None:
        self.stopped = False
        self.killed = False

    def poll(self):
        return 1 if self.stopped or self.killed else None

    def terminate(self):
        self.stopped = True

    def wait(self, timeout=None):
        return 0 if self.stopped else 1

    def kill(self):
        self.killed = True


class SupervisorTests(unittest.TestCase):
    def test_dev_command_and_start_stop(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            app = Path(temp) / "app.pyw"
            app.write_text("# worker entry\n", encoding="utf-8")
            runtime = Path(temp) / "runtime"
            runtime.mkdir()
            spec = BookSpec(
                id="lexicon", title="L", subtitle="", working_dir=Path(temp),
                exe=Path(temp) / "missing.exe", dev_app=app, args=(),
            )
            spawned: list[list[str]] = []
            proc = _FakeProc()

            def spawn(command, **kwargs):
                spawned.append(list(command))
                return proc

            sup = ReminderWorkerSupervisor(spec, runtime=runtime, spawn=spawn)
            self.assertTrue(sup.ensure_running(True))
            self.assertEqual(len(spawned), 1)
            self.assertIn("--reminder-worker", spawned[0])
            self.assertTrue(sup.running)
            self.assertTrue(sup.ensure_running(True))
            self.assertEqual(len(spawned), 1)
            sup.stop()
            self.assertTrue(proc.stopped)
            self.assertFalse(sup.running)


class ThemeTests(unittest.TestCase):
    def test_phase_schedule(self) -> None:
        self.assertEqual(theme.phase_for_hour(5), "night")
        self.assertEqual(theme.phase_for_hour(6), "day")
        self.assertEqual(theme.phase_for_hour(12), "afternoon")
        self.assertEqual(theme.phase_for_hour(18), "night")

    def test_follow_homework_reads_theme_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            cfg = Path(temp) / "config.json"
            cfg.write_text(json.dumps({"theme": "chenwuxiao", "theme_unlocked": True}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"SHINICHI_CONFIG_DIR": temp}, clear=False):
                active, phase = theme.resolve_theme_mode(
                    theme.MODE_FOLLOW, dt.datetime(2026, 1, 1, 20, 0)
                )
            self.assertEqual(active, theme.MODE_MOOD)
            self.assertEqual(phase, "night")
            self.assertEqual(
                theme.resolve_theme_mode(theme.MODE_CLASSIC), (theme.MODE_CLASSIC, "classic")
            )

    def test_locked_homework_theme_falls_back_to_classic(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            cfg = Path(temp) / "config.json"
            cfg.write_text(json.dumps({"theme": "chenwuxiao", "theme_unlocked": False}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"SHINICHI_CONFIG_DIR": temp}, clear=False):
                self.assertEqual(
                    theme.resolve_theme_mode(theme.MODE_FOLLOW),
                    (theme.MODE_CLASSIC, "classic"),
                )


class MultiMonitorTests(unittest.TestCase):
    def test_work_area_contains_point_when_api_available(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows only")
        area = monitor_work_area(160, 120)
        self.assertIsNotNone(area)
        left, top, right, bottom = area
        self.assertLess(left, right)
        self.assertLess(top, bottom)


if __name__ == "__main__":
    unittest.main()
