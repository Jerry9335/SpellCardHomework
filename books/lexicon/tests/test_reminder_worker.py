"""Backend reminder worker tests (no Tk, no real toast/audio)."""
from __future__ import annotations

import datetime as dt
import os
import tempfile
import unittest
from unittest import mock

from lexicon import reminder_worker as rw
from lexicon.instance import SingleInstance, is_ui_running


class _FakePlan:
    learned_words = 120
    total_words = 200


class _FakeRepo:
    def books(self):
        return [{"id": 1, "spell_name": "测试词书"}]

    def book_summary(self, _book_id):
        return {"due": 5}

    def book_plan(self, _book_id, **_kwargs):
        return _FakePlan()


class WorkerRuleTests(unittest.TestCase):
    def _cfg(self) -> dict:
        return {
            "selected_book_id": 1,
            "group_size": 15,
            "reminders_enabled": True,
            "reminder_time": "19:00",
            "reminder_quiet_start": "23:00",
            "reminder_quiet_end": "07:00",
            "reminder_max_per_day": 2,
            "reminder_interval_minutes": 0,
            "reminder_last_ts": 0.0,
            "reminder_sent_date": "",
            "reminder_sent_count": 0,
            "toast_sound": False,
            "toast_sound_cue": "rotate",
            "toast_sound_index": 0,
        }

    def test_due_reminder_is_sent_once_and_marks_state(self) -> None:
        cfg = self._cfg()
        sent = []
        now = dt.datetime(2026, 1, 1, 20, 0)
        with mock.patch("lexicon.reminder_worker.save_config") as save:
            ok = rw.maybe_send_reminder(
                _FakeRepo(), cfg, now,
                toast=lambda *a, **k: sent.append((a, k)) or True,
                play_sound=False,
            )
        self.assertTrue(ok)
        self.assertEqual(len(sent), 1)
        self.assertIn("spellcard-lexicon:review", sent[0][1]["launch"])
        self.assertEqual(cfg["reminder_sent_count"], 1)
        self.assertEqual(cfg["reminder_sent_date"], "2026-01-01")
        save.assert_called_once()

    def test_disabled_reminders_do_not_send(self) -> None:
        cfg = self._cfg()
        cfg["reminders_enabled"] = False
        sent = []
        ok = rw.maybe_send_reminder(
            _FakeRepo(), cfg, dt.datetime(2026, 1, 1, 20, 0),
            toast=lambda *a, **k: sent.append(1) or True,
            play_sound=False,
        )
        self.assertFalse(ok)
        self.assertEqual(sent, [])

    def test_parse_runtime_dir(self) -> None:
        self.assertEqual(rw.parse_runtime_dir([]), "")
        value = os.path.abspath("runtime-test")
        self.assertEqual(
            rw.parse_runtime_dir(["--from-codex", "--codex-ipc", "runtime-test"]),
            value,
        )
        self.assertEqual(
            rw.parse_runtime_dir(["--codex-ipc=runtime-test"]),
            value,
        )


class MutexTests(unittest.TestCase):
    def test_ui_running_checks_mutex_without_taking_it(self) -> None:
        if os.name != "nt":
            self.skipTest("Windows mutex only")
        instance = SingleInstance()
        try:
            self.assertTrue(is_ui_running())
        finally:
            instance.close()
        self.assertFalse(is_ui_running())


if __name__ == "__main__":
    unittest.main()
