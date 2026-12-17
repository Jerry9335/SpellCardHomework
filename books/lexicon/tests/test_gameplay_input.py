# -*- coding: utf-8 -*-
"""Regression tests for the two gameplay input defects fixed in 0.2.x."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lexicon.database import Card  # noqa: E402
from lexicon.study import SpellingSession, norm_answer  # noqa: E402
from lexicon.ui.arena import BattleArena  # noqa: E402


def _card(key: str, definition: str = "测试释义") -> Card:
    return Card(
        word_id=1, key=key, display=key, ipa_uk="", ipa_us="", definition=definition,
    )


class _FakeCanvas:
    def __init__(self):
        self.created = []
        self.bound = []

    def create_rectangle(self, *args, **kwargs):
        self.created.append(("rect", kwargs.get("tags")))
        return len(self.created)

    def create_text(self, *args, **kwargs):
        self.created.append(("text", kwargs.get("tags"), kwargs.get("text")))
        return len(self.created)

    def tag_bind(self, tag, sequence, handler):
        self.bound.append((tag, sequence))


class SpellingInputTests(unittest.TestCase):
    def _arena(self):
        arena = object.__new__(BattleArena)
        arena._closed = False
        arena._phase = "spell"
        arena.spell_submitted = False
        arena.spell_text = ""
        arena._refresh_spell_input = lambda: None
        submitted = []
        arena._submit_spelling = lambda: submitted.append(arena.spell_text)
        return arena, submitted

    def _type(self, arena, text: str) -> None:
        for char in text:
            key = "space" if char == " " else char.lower()
            arena._on_key_press(SimpleNamespace(keysym=key, char=char))

    def test_space_is_typed_not_submitted_and_enter_submits(self) -> None:
        arena, submitted = self._arena()
        self._type(arena, "a lot of")
        self.assertEqual(arena.spell_text, "a lot of")
        self.assertEqual(submitted, [])
        arena._on_key_press(SimpleNamespace(keysym="Return", char="\r"))
        self.assertEqual(submitted, ["a lot of"])

    def test_accented_and_long_answers_are_typable(self) -> None:
        arena, _submitted = self._arena()
        self._type(arena, "café résumé à la carte")
        self.assertEqual(arena.spell_text, "café résumé à la carte")

        long_key = "a" * 150
        arena, _submitted = self._arena()
        self._type(arena, long_key)
        self.assertEqual(len(arena.spell_text), 150)

    def test_phrase_and_unicode_normalization(self) -> None:
        cases = [
            ("a lot of", "a lot of"),
            ("a  lot\tof", "a lot of"),
            ("don’t", "don't"),
            ("deal！", "deal!"),
            ("café", "cafe\u0301"),
            ("café", "CAFÉ"),
            ("a bit of ...", "a bit of ..."),
        ]
        for key, typed in cases:
            with self.subTest(key=key, typed=typed):
                self.assertEqual(norm_answer(key), norm_answer(typed))
                self.assertTrue(SpellingSession([_card(key)]).submit(typed))
        self.assertFalse(SpellingSession([_card("a lot of")]).submit("a lot"))


class OptionClickTagTests(unittest.TestCase):
    def test_option_text_and_letter_share_the_clickable_rectangle_tag(self) -> None:
        arena = object.__new__(BattleArena)
        arena.canvas = _FakeCanvas()
        arena.f = {
            "small_bold": ("Microsoft YaHei UI", 10, "bold"),
            "body": ("Microsoft YaHei UI", 11),
        }
        arena._tag_seq = 0
        clicked = []
        arena._draw_options(["first option", "second option"], clicked.append)
        created = arena.canvas.created
        self.assertEqual(len(created), 6)
        for index in range(2):
            rectangle = created[index * 3]
            letter = created[index * 3 + 1]
            definition = created[index * 3 + 2]
            self.assertEqual(rectangle[0], "rect")
            self.assertEqual(letter[0], "text")
            self.assertEqual(definition[0], "text")
            rectangle_tag = rectangle[1][1]
            self.assertIn(rectangle_tag, letter[1])
            self.assertIn(rectangle_tag, definition[1])
            self.assertTrue(any(tag == rectangle_tag for tag, _seq in arena.canvas.bound))


if __name__ == "__main__":
    unittest.main(verbosity=2)
