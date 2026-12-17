# -*- coding: utf-8 -*-
from __future__ import annotations

import datetime as dt
import math
import os
import sqlite3
import sys
import tempfile
import time
import tkinter as tk
from tkinter import font as tkfont
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lexicon.config import LEXICON_DB  # noqa: E402
from lexicon.database import ProgressDatabase, Repository  # noqa: E402
from lexicon.game import (  # noqa: E402
    BattleStats, CARD_FRAMES, rank_bonus, rank_for,
)
from lexicon.instance import (  # noqa: E402
    SingleInstance, take_pending_action, write_pending_action,
)
from lexicon.notifications import (  # noqa: E402
    mark_reminder_sent, reminder_status,
)
from lexicon.plan import forecast_retention  # noqa: E402
from lexicon.scheduler import (  # noqa: E402
    TIER_NEW, TIER_SEEDED, TIER_RESONANCE, TIER_SKILLED, TIER_TRUE_NAME,
    apply_rating, new_review_state, retention_for_state, tier_for_state,
)
from lexicon import sound  # noqa: E402
from lexicon.ui.scaled_canvas import ScaledCanvas, ScaledImage  # noqa: E402
from PIL import Image  # noqa: E402

DAY = 86400.0


class SchedulerV2Tests(unittest.TestCase):
    def test_tiers_and_streak(self):
        now = 1_000_000.0
        state = new_review_state(now)
        self.assertEqual(tier_for_state(state), TIER_SEEDED)
        self.assertEqual(state["good_count"], 0)
        self.assertEqual(state["success_streak"], 0)
        seen = []
        for _ in range(4):
            state = apply_rating(state, "good", now)
            seen.append((state["interval"], state["success_streak"], tier_for_state(state)))
        self.assertEqual(seen[0][2], TIER_RESONANCE)
        self.assertEqual(seen[2][2], TIER_SKILLED)
        self.assertEqual(seen[3][2], TIER_TRUE_NAME)
        self.assertEqual(state["good_count"], 4)
        missed = apply_rating(state, "again", now)
        self.assertEqual(missed["success_streak"], 0)
        self.assertEqual(missed["state"], "learning")
        self.assertEqual(missed["good_count"], 4)
        self.assertEqual(tier_for_state(missed), TIER_SEEDED)
        self.assertEqual(tier_for_state(None), TIER_NEW)

    def test_retention_at_due_is_target(self):
        now = 2_000_000.0
        state = {
            "state": "review", "interval": 10.0, "last_review_at": now,
            "created_at": now,
        }
        self.assertAlmostEqual(retention_for_state(state, now), 1.0, places=6)
        due_retention = retention_for_state(state, now + 10 * DAY)
        self.assertAlmostEqual(due_retention, 0.9, places=5)

    def test_forecast_curve(self):
        now = time.time()
        state = {
            "state": "review", "interval": 10.0,
            "last_review_at": now - DAY, "created_at": now - DAY,
        }
        curve = forecast_retention([state], now, 8)
        self.assertEqual(len(curve), 8)
        self.assertGreater(curve[0], curve[-1])
        self.assertTrue(all(0 <= v <= 1 for v in curve))


class ProfileAndMigrationTests(unittest.TestCase):
    def test_legacy_mastered_is_converted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.db"
            con = sqlite3.connect(path)
            con.executescript(
                """
                CREATE TABLE card_state (
                    word_id INTEGER PRIMARY KEY,
                    state TEXT NOT NULL DEFAULT 'review',
                    ease REAL NOT NULL DEFAULT 2.5,
                    interval REAL NOT NULL DEFAULT 1.0,
                    due_at REAL,
                    reps INTEGER NOT NULL DEFAULT 0,
                    lapses INTEGER NOT NULL DEFAULT 0,
                    created_at REAL,
                    last_review_at REAL,
                    last_rating TEXT
                );
                INSERT INTO card_state
                    (word_id, state, ease, interval, due_at, reps, lapses,
                     created_at, last_review_at, last_rating)
                VALUES (7, 'mastered', 2.5, 0, NULL, 2, 0, 100, 100, 'mastered');
                """
            )
            con.commit()
            con.close()
            db = ProgressDatabase(path)
            try:
                row = dict(db.conn.execute(
                    "SELECT * FROM card_state WHERE word_id=7").fetchone())
                self.assertEqual(row["state"], "review")
                self.assertGreaterEqual(row["interval"], 30)
                self.assertIsNotNone(row["due_at"])
                self.assertGreaterEqual(row["success_streak"], 3)
                version = db.conn.execute("PRAGMA user_version").fetchone()[0]
                self.assertGreaterEqual(version, 3)
                self.assertEqual(db.profile()["coins"], 0)
            finally:
                db.close()

    def test_game_profile_and_cosmetics(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repository(LEXICON_DB, Path(tmp) / "progress.db")
            try:
                self.assertEqual(repo.profile()["coins"], 0)
                self.assertFalse(repo.purchase_cosmetic("red", 120))
                self.assertEqual(repo.add_coins(150), 150)
                self.assertTrue(repo.purchase_cosmetic("red", 120))
                self.assertIn("red", repo.purchased_cosmetics())
                self.assertEqual(repo.profile()["coins"], 30)
                self.assertEqual(repo.profile()["total_coins"], 150)
                repo.set_equipped_frame("red")
                self.assertEqual(repo.profile()["equipped_frame"], "red")
                repo.record_stage(12, True)
                self.assertEqual(repo.profile()["stages_cleared"], 1)
                self.assertEqual(repo.profile()["best_combo"], 12)
            finally:
                repo.close()

    def test_book_plan_matches_book(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Repository(LEXICON_DB, Path(tmp) / "progress.db")
            try:
                book = repo.main_books()[0]
                plan = repo.book_plan(book["id"], group_size=15, daily_new=15)
                self.assertEqual(plan.total_words, book["word_count"])
                self.assertEqual(plan.total_stages, math.ceil(book["word_count"] / 15))
                self.assertEqual(plan.current_stage, 1)
                self.assertEqual(len(plan.retention_curve), 0)
                card = repo.select_new_cards(book["id"], 1)[0]
                repo.learn_word(card.word_id, book["id"])
                plan = repo.book_plan(book["id"], group_size=15, daily_new=15)
                self.assertEqual(plan.learned_words, 1)
                self.assertEqual(plan.new_words, book["word_count"] - 1)
                self.assertEqual(len(plan.retention_curve), 8)
            finally:
                repo.close()


class ReminderTests(unittest.TestCase):
    def cfg(self, **overrides):
        cfg = {
            "reminders_enabled": True,
            "reminder_time": "20:00",
            "reminder_quiet_start": "23:00",
            "reminder_quiet_end": "07:00",
            "reminder_max_per_day": 2,
            "reminder_interval_minutes": 240,
            "reminder_last_ts": 0.0,
            "reminder_sent_date": "",
            "reminder_sent_count": 0,
        }
        cfg.update(overrides)
        return cfg

    def test_time_window_and_quiet_hours(self):
        cfg = self.cfg()
        self.assertFalse(reminder_status(dt.datetime(2026, 1, 1, 19, 0), 3, cfg).allowed)
        self.assertTrue(reminder_status(dt.datetime(2026, 1, 1, 20, 1), 3, cfg).allowed)
        self.assertFalse(reminder_status(dt.datetime(2026, 1, 1, 23, 30), 3, cfg).allowed)
        self.assertFalse(reminder_status(dt.datetime(2026, 1, 2, 6, 30), 3, cfg).allowed)
        self.assertFalse(reminder_status(dt.datetime(2026, 1, 1, 20, 1), 0, cfg).allowed)
        self.assertFalse(reminder_status(
            dt.datetime(2026, 1, 1, 20, 1), 3, self.cfg(reminders_enabled=False)).allowed)

    def test_daily_limit_and_interval(self):
        cfg = self.cfg(reminder_time="06:00")
        now = dt.datetime(2026, 1, 1, 8, 1)
        mark_reminder_sent(cfg, now)
        self.assertEqual(cfg["reminder_sent_count"], 1)
        self.assertFalse(reminder_status(now + dt.timedelta(minutes=30), 3, cfg).allowed)
        self.assertTrue(reminder_status(now + dt.timedelta(hours=5), 3, cfg).allowed)
        mark_reminder_sent(cfg, now + dt.timedelta(hours=5))
        self.assertEqual(cfg["reminder_sent_count"], 2)
        self.assertFalse(reminder_status(
            now + dt.timedelta(hours=10), 3, cfg).allowed)
        next_day = now + dt.timedelta(days=1, hours=5)
        self.assertTrue(reminder_status(next_day, 3, cfg).allowed)
        mark_reminder_sent(cfg, next_day)
        self.assertEqual(cfg["reminder_sent_count"], 1)


class GameValueTests(unittest.TestCase):
    def test_rank_and_stats(self):
        stats = BattleStats(hits=19, misses=1, combo=10, max_combo=18)
        self.assertEqual(stats.accuracy_percent, 95)
        self.assertEqual(rank_for(stats.accuracy, stats.max_combo), "S")
        self.assertEqual(rank_bonus("S"), 30)
        self.assertEqual(rank_for(0.9, 8), "A")
        self.assertEqual(rank_for(0.5, 0), "C")

    def test_cosmetic_catalog(self):
        self.assertEqual(len(CARD_FRAMES), 4)
        self.assertEqual(CARD_FRAMES[0]["id"], "gold")
        self.assertEqual(CARD_FRAMES[0]["price"], 0)
        self.assertTrue(all(item["color"].startswith("#") for item in CARD_FRAMES))


@unittest.skipUnless(os.name == "nt", "Windows single-instance test")
class InstanceTests(unittest.TestCase):
    def test_mutex_and_pending_action(self):
        old = os.environ.get("SPELLCARD_LEXICON_HOME")
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["SPELLCARD_LEXICON_HOME"] = tmp
            try:
                first = SingleInstance()
                second = SingleInstance()
                self.assertFalse(first.already_running)
                self.assertTrue(second.already_running)
                second.close()
                first.close()
                self.assertIsNone(take_pending_action())
                self.assertTrue(write_pending_action("review"))
                self.assertEqual(take_pending_action(), "review")
                self.assertIsNone(take_pending_action())
            finally:
                if old is None:
                    os.environ.pop("SPELLCARD_LEXICON_HOME", None)
                else:
                    os.environ["SPELLCARD_LEXICON_HOME"] = old


class SoundTests(unittest.TestCase):
    def test_all_spellcard_homework_cues_are_present(self):
        self.assertEqual(len(sound.CUE_LABELS), 12)
        for cue, label in sound.CUE_LABELS:
            self.assertTrue(sound.available(cue), cue)
            self.assertEqual(sound.cue_for_label(label), cue)
            self.assertEqual(sound.label(cue), label)

    def test_rotation_and_selection(self):
        self.assertEqual(len(sound.available_cues()), 12)
        cfg = {"toast_sound": True, "toast_sound_cue": "rotate",
               "toast_sound_index": 0}
        heard = []
        for _ in range(12):
            heard.append(sound.pick_cue(cfg))
            sound.advance_cue(cfg)
        self.assertEqual(len(set(heard)), 12)
        self.assertEqual(heard[0], sound.CUE_LABELS[0][0])
        self.assertEqual(sound.pick_cue(
            {"toast_sound": True, "toast_sound_cue": "kourindou_coin"}),
            "kourindou_coin")
        self.assertEqual(sound.pick_cue({"toast_sound": False}), "")


class ScaledCanvasTests(unittest.TestCase):
    def test_coordinates_fonts_and_images_scale(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display is unavailable")
        root.withdraw()
        try:
            canvas = ScaledCanvas(root, base_size=(1280, 720), width=1280, height=720)
            canvas.pack()
            rect = canvas.create_rectangle(10, 20, 30, 40)
            text = canvas.create_text(
                500, 300, text="x", font=("Arial", 10, "bold"))
            canvas.set_viewport(1920, 1080)
            self.assertEqual(tuple(round(v) for v in canvas.coords(rect)),
                             (15, 30, 45, 60))
            self.assertEqual(
                tkfont.Font(font=canvas.itemcget(text, "font")).actual("size"), 15)
            small = ScaledImage(Image.new("RGB", (10, 10), "red"))
            image = canvas.create_image(100, 100, anchor="nw", image=small)
            self.assertTrue(canvas.coords(image))
            self.assertIsNotNone(small.photo(1.5))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
