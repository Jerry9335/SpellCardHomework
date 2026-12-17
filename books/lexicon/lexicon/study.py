"""学习会话：新词组内多轮回访、拼写测试。"""
from __future__ import annotations

import random
import re
import unicodedata
from collections import deque

from .database import Card


_APOSTROPHES = str.maketrans({
    "\u2018": "'",  # ‘
    "\u2019": "'",  # ’
    "\u02bc": "'",  # ʼ
    "`": "'",
})


def norm_answer(text: str) -> str:
    """比较拼写时忽略大小写、空白差异、全角/组合字符与弯引号差异。"""
    value = unicodedata.normalize("NFKC", text or "")
    value = value.translate(_APOSTROPHES)
    return re.sub(r"\s+", " ", value.strip().lower())


class LearnSession:
    """一组新词。

    每个词需要在组内连续答对 NEEDED 次才算学会；
    答错会重置该词的计数并排到队尾。最后一个“学会”的动作会写进进度库。
    """

    NEEDED = 3

    def __init__(self, cards: list[Card], definition_pool: list[tuple[int, str]]):
        self.cards = {c.word_id: c for c in cards}
        self.order = [c.word_id for c in cards]
        self.queue = deque(self.order)
        self.streak = {wid: 0 for wid in self.order}
        self.graduated: list[Card] = []
        self.pool = [(wid, d.strip()) for wid, d in definition_pool if d and d.strip()]
        self.current: Card | None = None
        self.options: list[str] = []
        self.last_correct = False
        self.last_graduated = False
        self._pick()

    @property
    def done(self) -> bool:
        return self.current is None

    @property
    def total(self) -> int:
        return len(self.order)

    @property
    def completed(self) -> int:
        return len(self.graduated)

    def _build_options(self, card: Card) -> list[str]:
        correct = card.definition.strip()
        candidates = []
        seen = {correct}
        pool = list(self.pool)
        random.shuffle(pool)
        for wid, definition in pool:
            if wid == card.word_id:
                continue
            if definition in seen:
                continue
            seen.add(definition)
            candidates.append(definition)
            if len(candidates) >= 3:
                break
        options = [correct] + candidates
        random.shuffle(options)
        return options

    def _pick(self):
        if not self.queue:
            self.current = None
            self.options = []
            return
        wid = self.queue.popleft()
        card = self.cards[wid]
        self.current = card
        self.options = self._build_options(card)
        self.last_correct = False
        self.last_graduated = False

    def answer(self, chosen_definition: str) -> bool:
        """回答当前卡片；返回是否正确。"""
        card = self.current
        if card is None:
            return False
        correct = chosen_definition.strip() == card.definition.strip()
        self.last_correct = correct
        self.last_graduated = False
        if correct:
            self.streak[card.word_id] += 1
            if self.streak[card.word_id] >= self.NEEDED:
                self.graduated.append(card)
                self.last_graduated = True
            else:
                self.queue.append(card.word_id)
        else:
            self.streak[card.word_id] = 0
            self.queue.append(card.word_id)
        return correct

    def next(self):
        self._pick()

class SpellingSession:
    def __init__(self, cards: list[Card]):
        self.cards = list(cards)
        self.index = 0
        self.correct = 0
        self.wrong = 0
        self.last_result: bool | None = None

    @property
    def done(self) -> bool:
        return self.index >= len(self.cards)

    @property
    def current(self) -> Card | None:
        return None if self.done else self.cards[self.index]

    def submit(self, text: str) -> bool:
        card = self.current
        if card is None:
            return False
        ok = norm_answer(text) == norm_answer(card.key)
        self.last_result = ok
        if ok:
            self.correct += 1
        else:
            self.wrong += 1
        return ok

    def next(self):
        if not self.done:
            self.index += 1
