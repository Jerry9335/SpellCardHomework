# -*- coding: utf-8 -*-
from __future__ import annotations

import csv
import random
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lexicon import bookshelf, greetings  # noqa: E402
from lexicon.backgrounds import PHASE_FILES, background_dir, phase_for_hour  # noqa: E402
from lexicon.config import LEXICON_DB  # noqa: E402
from lexicon.database import Card, Repository  # noqa: E402
from lexicon.scheduler import apply_rating, new_review_state  # noqa: E402
from lexicon.study import LearnSession, SpellingSession  # noqa: E402


class SchedulerTests(unittest.TestCase):
    def test_phase_boundaries(self):
        self.assertEqual(phase_for_hour(5), "night")
        self.assertEqual(phase_for_hour(6), "morning")
        self.assertEqual(phase_for_hour(11), "morning")
        self.assertEqual(phase_for_hour(12), "afternoon")
        self.assertEqual(phase_for_hour(17), "afternoon")
        self.assertEqual(phase_for_hour(18), "night")
        for filename in PHASE_FILES.values():
            self.assertTrue((background_dir() / filename).exists(), filename)

    def test_rating(self):
        now = 1_000_000.0
        st = new_review_state(now)
        good = apply_rating(st, "good", now)
        self.assertEqual(good["state"], "review")
        self.assertGreater(good["interval"], 0)
        self.assertGreater(good["due_at"], now)
        again = apply_rating(st, "again", now)
        self.assertEqual(again["state"], "learning")
        self.assertEqual(again["due_at"], now + 600)
        hard = apply_rating(st, "hard", now)
        self.assertEqual(hard["state"], "review")


class GreetingTests(unittest.TestCase):
    def test_slots_and_boundaries(self):
        self.assertEqual(greetings.slot_for_hour(5), greetings.LATE)
        self.assertEqual(greetings.slot_for_hour(6), greetings.MORNING)
        self.assertEqual(greetings.slot_for_hour(12), greetings.AFTERNOON)
        self.assertEqual(greetings.slot_for_hour(18), greetings.EVENING)
        self.assertEqual(greetings.slot_for_hour(23), greetings.LATE)

    def test_pick_avoids_recent_and_same_avatar(self):
        for slot in (greetings.MORNING, greetings.AFTERNOON,
                     greetings.EVENING, greetings.LATE):
            recent = []
            last = ""
            for seed in range(24):
                entry = greetings.pick_entry(
                    slot, recent, last, rng=random.Random(seed))
                self.assertNotEqual(entry["avatar"], last)
                self.assertNotIn(entry["id"], recent)
                recent = (recent + [entry["id"]])[-10:]
                last = entry["avatar"]

    def test_every_entry_has_avatar(self):
        self.assertEqual(len(greetings.ENTRIES), len(greetings._RAW))
        for entry in greetings.ENTRIES:
            self.assertTrue(entry["text"])
            path = ROOT / "assets" / "avatars" / f"avatar_{entry['avatar']}.png"
            self.assertTrue(path.exists(), str(path))


class BookshelfTests(unittest.TestCase):
    def test_assets_and_grid(self):
        self.assertTrue(bookshelf.SHELF_IMAGE.exists())
        self.assertEqual(len(bookshelf.MAIN_COVER_FILES), 10)
        self.assertEqual(len(bookshelf.SHELF_COLUMNS_SRC), 5)
        self.assertEqual(len(bookshelf.SHELF_ROWS_SRC), 2)
        for code in bookshelf.MAIN_COVER_FILES:
            self.assertTrue(bookshelf.cover_path(code).exists(), code)

    def test_book_art(self):
        with Image.open(bookshelf.cover_path("ZHK")) as cover:
            art = bookshelf.make_book_art(cover.convert("RGB"), 80)
        self.assertEqual(art.normal.size, art.hover.size)
        self.assertEqual(art.normal.mode, "RGBA")
        self.assertGreater(art.normal.width, 80)
        self.assertGreater(art.pad, 0)
        self.assertNotEqual(art.normal.tobytes(), art.hover.tobytes())


class StudySessionTests(unittest.TestCase):
    def test_learn_session_needs_three_consecutive(self):
        c = Card(1, "alpha", "alpha", "", "", "第一个词")
        d = Card(2, "beta", "beta", "", "", "第二个词")
        s = LearnSession([c, d], [(1, "第一个词"), (2, "第二个词")])
        steps = 0
        while not s.done and steps < 30:
            steps += 1
            card = s.current
            self.assertIsNotNone(card)
            self.assertIn(card.definition, s.options)
            self.assertTrue(s.answer(card.definition))
            if s.last_graduated and s.current is not None:
                # UI 在 graduated 时会写进度；这里只统计会话
                pass
            s.next()
        self.assertTrue(s.done)
        self.assertEqual(len(s.graduated), 2)
        self.assertEqual(steps, 6)  # 每个词 3 次

    def test_learn_session_wrong_resets(self):
        c = Card(1, "alpha", "alpha", "", "", "第一个词")
        d = Card(2, "beta", "beta", "", "", "第二个词")
        s = LearnSession([c, d], [(1, "第一个词"), (2, "第二个词")])
        card = s.current
        s.answer(card.definition)
        s.next()
        card2 = s.current
        self.assertFalse(s.answer("错误释义"))
        self.assertEqual(s.streak[card2.word_id], 0)
        self.assertIn(card2.word_id, s.queue)

    def test_spelling(self):
        c = Card(1, "alpha", "alpha", "", "", "第一个词")
        s = SpellingSession([c])
        self.assertTrue(s.submit("  ALPHA  "))
        self.assertEqual(s.correct, 1)
        s.next()
        self.assertTrue(s.done)


class DatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.progress = Path(cls.tmp.name) / "progress.db"
        cls.repo = Repository(LEXICON_DB, cls.progress)

    @classmethod
    def tearDownClass(cls):
        cls.repo.close()
        cls.tmp.cleanup()

    def test_book_counts_and_names(self):
        books = self.repo.books()
        self.assertEqual(len(books), 508)
        mains = self.repo.main_books()
        self.assertEqual([m["spell_name"] for m in mains], [
            "慧符「寺子屋启明」", "月符「月都登科」", "红符「红魔星火」",
            "魔符「雾雨流光」", "竹符「永远亭竹影」", "境符「八云境界」",
            "灵符「博丽求道」", "史符「白泽万识」", "通符「香霖万国」",
            "渡符「星莲远渡」",
        ])
        self.assertEqual(sum(1 for b in books if b["kind"] == "source"), 398)
        self.assertEqual(sum(1 for b in books if b["kind"] == "story"), 100)
        self.assertEqual(len({b["spell_name"] for b in books}), 508)
        csv_path = ROOT / "data" / "book_names.csv"
        with open(csv_path, encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        self.assertEqual(len(rows) - 1, 508)

    def test_new_cards_and_learning_progress(self):
        story = next(b for b in self.repo.books() if b["kind"] == "story" and b["sort_no"] == 96)
        self.assertEqual(story["word_count"], 20)
        cards = self.repo.select_new_cards(story["id"], 5)
        self.assertEqual(len(cards), 5)
        self.assertTrue(all(c.definition for c in cards))
        self.repo.learn_word(cards[0].word_id, story["id"])
        summary = self.repo.book_summary(story["id"])
        self.assertEqual(summary["total"], 20)
        self.assertEqual(summary["new"], 19)
        self.assertEqual(summary["review"], 1)
        self.assertEqual(self.repo.stats()["today_learn"], 1)

    def test_review_scheduling(self):
        book = self.repo.main_books()[0]
        cards = self.repo.select_new_cards(book["id"], 2)
        self.assertTrue(cards)
        card = cards[0]
        self.repo.learn_word(card.word_id, book["id"])
        self.repo.progress.conn.execute(
            "UPDATE card_state SET due_at=? WHERE word_id=?", (time.time() - 1, card.word_id))
        self.repo.progress.conn.commit()
        due = self.repo.select_due_cards(book["id"], 10)
        self.assertTrue(any(c.word_id == card.word_id for c in due))
        self.repo.review_word(card.word_id, book["id"], "good")
        self.assertEqual(self.repo.progress.state(card.word_id)["state"], "review")
        self.assertGreater(self.repo.progress.state(card.word_id)["due_at"], time.time())

    def test_favorite(self):
        card = self.repo.select_new_cards(self.repo.main_books()[0]["id"], 1)[0]
        self.repo.add_favorite(card.word_id)
        self.assertTrue(self.repo.is_favorite(card.word_id))
        self.assertTrue(any(c.word_id == card.word_id for c in self.repo.favorite_cards()))
        self.repo.toggle_favorite(card.word_id)
        self.assertFalse(self.repo.is_favorite(card.word_id))


if __name__ == "__main__":
    unittest.main(verbosity=2)
