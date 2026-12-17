"""只读词库 + 用户进度数据库。"""
from __future__ import annotations

import datetime as _dt
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .plan import BookPlan, build_book_plan, forecast_retention
from .scheduler import (
    TIER_TRUE_NAME, apply_rating, new_review_state, retention_for_state,
    tier_for_state,
)


@dataclass(frozen=True)
class Card:
    word_id: int
    key: str
    display: str
    ipa_uk: str
    ipa_us: str
    definition: str
    book_id: int = 0


class LexiconDatabase:
    """只读访问 data/lexicon.db。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.conn = sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
        self.conn.row_factory = sqlite3.Row

    def books(self) -> list[dict]:
        rows = self.conn.execute(
            """SELECT * FROM books
               ORDER BY CASE kind WHEN 'main' THEN 0 WHEN 'source' THEN 1 ELSE 2 END,
                        CASE kind WHEN 'main' THEN sort_no ELSE 0 END,
                        parent_id, sort_no, id"""
        ).fetchall()
        return [dict(r) for r in rows]

    def main_books(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM books WHERE kind='main' ORDER BY sort_no"
        ).fetchall()
        return [dict(r) for r in rows]

    def book(self, book_id: int) -> dict | None:
        r = self.conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
        return dict(r) if r else None

    def entry_word_ids(self, book_id: int) -> list[int]:
        rows = self.conn.execute(
            "SELECT word_id FROM entries WHERE book_id=? ORDER BY seq", (book_id,)
        ).fetchall()
        return [int(r[0]) for r in rows]

    def _row_to_card(self, row, book_id: int = 0) -> Card:
        return Card(
            word_id=int(row["word_id"]),
            key=row["key"],
            display=row["display"],
            ipa_uk=row["ipa_uk"] or "",
            ipa_us=row["ipa_us"] or "",
            definition=row["definition"] or "",
            book_id=book_id,
        )

    def entry_cards(self, book_id: int, word_ids: Iterable[int] | None = None) -> list[Card]:
        base = """
            SELECT e.word_id, w.key, w.display, w.ipa_uk, w.ipa_us,
                   COALESCE(ed.text, wd.text, '') AS definition
            FROM entries e
            JOIN words w ON w.id = e.word_id
            LEFT JOIN definitions ed ON ed.id = e.def_id
            LEFT JOIN definitions wd ON wd.id = w.def_id
            WHERE e.book_id = ?
        """
        if word_ids is None:
            rows = self.conn.execute(base + " ORDER BY e.seq", (book_id,)).fetchall()
            return [self._row_to_card(r, book_id) for r in rows]
        ids = list(dict.fromkeys(word_ids))
        out: list[Card] = []
        for i in range(0, len(ids), 700):
            chunk = ids[i:i + 700]
            qs = ",".join("?" for _ in chunk)
            rows = self.conn.execute(
                base + f" AND e.word_id IN ({qs}) ORDER BY e.seq",
                (book_id, *chunk),
            ).fetchall()
            out.extend(self._row_to_card(r, book_id) for r in rows)
        return out

    def cards_for_words(self, word_ids: Iterable[int]) -> list[Card]:
        ids = list(dict.fromkeys(word_ids))
        out = []
        for i in range(0, len(ids), 700):
            chunk = ids[i:i + 700]
            qs = ",".join("?" for _ in chunk)
            rows = self.conn.execute(
                f"""SELECT w.id AS word_id, w.key, w.display, w.ipa_uk, w.ipa_us,
                           COALESCE(d.text, '') AS definition
                    FROM words w LEFT JOIN definitions d ON d.id = w.def_id
                    WHERE w.id IN ({qs})""",
                tuple(chunk),
            ).fetchall()
            out.extend(self._row_to_card(r) for r in rows)
        return out

    def random_definition_pool(self, book_id: int, limit: int = 300) -> list[tuple[int, str]]:
        rows = self.conn.execute(
            """SELECT e.word_id, COALESCE(ed.text, wd.text, '') AS definition
               FROM entries e
               JOIN words w ON w.id=e.word_id
               LEFT JOIN definitions ed ON ed.id=e.def_id
               LEFT JOIN definitions wd ON wd.id=w.def_id
               WHERE e.book_id=? AND COALESCE(ed.text, wd.text, '') <> ''
               ORDER BY RANDOM() LIMIT ?""",
            (book_id, limit),
        ).fetchall()
        return [(int(r[0]), r[1]) for r in rows]

    def close(self):
        self.conn.close()


class ProgressDatabase:
    """用户学习状态，保存在用户目录，更新词库不会丢。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self._schema()

    def _schema(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS card_state (
                word_id INTEGER PRIMARY KEY,
                state TEXT NOT NULL DEFAULT 'review',
                ease REAL NOT NULL DEFAULT 2.5,
                interval REAL NOT NULL DEFAULT 1.0,
                due_at REAL,
                reps INTEGER NOT NULL DEFAULT 0,
                lapses INTEGER NOT NULL DEFAULT 0,
                created_at REAL,
                last_review_at REAL,
                last_rating TEXT,
                good_count INTEGER NOT NULL DEFAULT 0,
                success_streak INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS favorites (
                word_id INTEGER PRIMARY KEY,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS review_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                word_id INTEGER NOT NULL,
                book_id INTEGER,
                kind TEXT NOT NULL,
                rating TEXT,
                correct INTEGER
            );
            CREATE INDEX IF NOT EXISTS idx_log_ts ON review_log(ts);
            CREATE INDEX IF NOT EXISTS idx_log_word ON review_log(word_id);
            """
        )
        self.conn.commit()
        self._migrate()

    def _migrate(self):
        version = int(self.conn.execute("PRAGMA user_version").fetchone()[0])
        if version < 2:
            columns = {
                row[1] for row in self.conn.execute("PRAGMA table_info(card_state)").fetchall()
            }
            if "good_count" not in columns:
                self.conn.execute(
                    "ALTER TABLE card_state ADD COLUMN good_count INTEGER NOT NULL DEFAULT 0")
            if "success_streak" not in columns:
                self.conn.execute(
                    "ALTER TABLE card_state ADD COLUMN success_streak INTEGER NOT NULL DEFAULT 0")
            # 旧版本的一键“熟”不再使用；转回可调度的长间隔复习，保留已经取得的进度。
            now = time.time()
            self.conn.execute(
                """UPDATE card_state
                   SET state='review',
                       interval=CASE WHEN interval < 30 THEN 30 ELSE interval END,
                       due_at=COALESCE(due_at, ?),
                       good_count=MAX(good_count, 3),
                       success_streak=MAX(success_streak, 3)
                   WHERE state='mastered'""",
                (now + 30 * 86400.0,),
            )
        if version < 3:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS game_profile (
                    id INTEGER PRIMARY KEY CHECK (id=1),
                    coins INTEGER NOT NULL DEFAULT 0,
                    total_coins INTEGER NOT NULL DEFAULT 0,
                    stages_cleared INTEGER NOT NULL DEFAULT 0,
                    best_combo INTEGER NOT NULL DEFAULT 0,
                    equipped_frame TEXT NOT NULL DEFAULT 'gold',
                    updated_at REAL
                );
                INSERT OR IGNORE INTO game_profile(id) VALUES (1);
                CREATE TABLE IF NOT EXISTS cosmetics (
                    item_id TEXT PRIMARY KEY,
                    purchased_at REAL NOT NULL
                );
                """
            )
        self.conn.execute(f"PRAGMA user_version = {max(version, 3)}")
        self.conn.commit()

    def profile(self) -> dict:
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        row = self.conn.execute("SELECT * FROM game_profile WHERE id=1").fetchone()
        self.conn.commit()
        return dict(row)

    def add_coins(self, amount: int) -> int:
        amount = max(0, int(amount))
        now = time.time()
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        self.conn.execute(
            """UPDATE game_profile
               SET coins=coins+?, total_coins=total_coins+?, updated_at=?
               WHERE id=1""",
            (amount, amount, now),
        )
        self.conn.commit()
        return int(self.profile()["coins"])

    def spend_coins(self, amount: int) -> bool:
        amount = max(0, int(amount))
        now = time.time()
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        cursor = self.conn.execute(
            """UPDATE game_profile
               SET coins=coins-?, updated_at=?
               WHERE id=1 AND coins>=?""",
            (amount, now, amount),
        )
        self.conn.commit()
        return cursor.rowcount > 0

    def record_stage(self, best_combo: int = 0, cleared: bool = True) -> None:
        now = time.time()
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        self.conn.execute(
            """UPDATE game_profile
               SET stages_cleared=stages_cleared+?,
                   best_combo=MAX(best_combo, ?),
                   updated_at=?
               WHERE id=1""",
            (1 if cleared else 0, max(0, int(best_combo)), now),
        )
        self.conn.commit()

    def purchased_cosmetics(self) -> set[str]:
        return {str(r[0]) for r in self.conn.execute(
            "SELECT item_id FROM cosmetics").fetchall()}

    def purchase_cosmetic(self, item_id: str, price: int) -> bool:
        if item_id in self.purchased_cosmetics():
            return True
        price = max(0, int(price))
        now = time.time()
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        cursor = self.conn.execute(
            """UPDATE game_profile
               SET coins=coins-?, updated_at=?
               WHERE id=1 AND coins>=?""",
            (price, now, price),
        )
        if cursor.rowcount <= 0:
            self.conn.rollback()
            return False
        self.conn.execute(
            "INSERT OR IGNORE INTO cosmetics(item_id, purchased_at) VALUES (?,?)",
            (item_id, now),
        )
        self.conn.commit()
        return True

    def set_equipped_frame(self, item_id: str) -> None:
        self.conn.execute("INSERT OR IGNORE INTO game_profile(id) VALUES (1)")
        self.conn.execute(
            "UPDATE game_profile SET equipped_frame=?, updated_at=? WHERE id=1",
            (item_id, time.time()),
        )
        self.conn.commit()

    def all_states(self) -> dict[int, dict]:
        rows = self.conn.execute("SELECT * FROM card_state").fetchall()
        return {int(r["word_id"]): dict(r) for r in rows}

    def state(self, word_id: int) -> dict | None:
        r = self.conn.execute("SELECT * FROM card_state WHERE word_id=?", (word_id,)).fetchone()
        return dict(r) if r else None

    def _log(self, word_id: int, book_id: int | None, kind: str,
             rating: str | None = None, correct: int | None = None, ts: float | None = None):
        self.conn.execute(
            "INSERT INTO review_log(ts, word_id, book_id, kind, rating, correct) VALUES (?,?,?,?,?,?)",
            (time.time() if ts is None else ts, word_id, book_id, kind, rating, correct),
        )

    def learn_word(self, word_id: int, book_id: int | None):
        now = time.time()
        st = new_review_state(now)
        self.conn.execute(
            """INSERT OR IGNORE INTO card_state
               (word_id, state, ease, interval, due_at, reps, lapses, created_at,
                last_review_at, last_rating, good_count, success_streak)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'learned', 0, 0)""",
            (word_id, st["state"], st["ease"], st["interval"], st["due_at"],
             st["reps"], st["lapses"], now, now),
        )
        if self.conn.execute("SELECT changes()").fetchone()[0]:
            self._log(word_id, book_id, "learn", "learned", 1, now)
        self.conn.commit()

    def review_word(self, word_id: int, book_id: int | None, rating: str):
        now = time.time()
        old = self.state(word_id)
        if old is None:
            old = new_review_state(now)
            old["interval"] = 0.0
            old["state"] = "learning"
            old["created_at"] = now
        new = apply_rating(old, rating, now)
        self.conn.execute(
            """INSERT INTO card_state
               (word_id, state, ease, interval, due_at, reps, lapses, created_at,
                last_review_at, last_rating, good_count, success_streak)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(word_id) DO UPDATE SET
                 state=excluded.state, ease=excluded.ease, interval=excluded.interval,
                 due_at=excluded.due_at, reps=excluded.reps, lapses=excluded.lapses,
                 last_review_at=excluded.last_review_at, last_rating=excluded.last_rating,
                 good_count=excluded.good_count, success_streak=excluded.success_streak""",
            (word_id, new["state"], new["ease"], new["interval"], new["due_at"],
             new["reps"], new["lapses"], old.get("created_at", now),
             now, rating, new.get("good_count", 0), new.get("success_streak", 0)),
        )
        self._log(word_id, book_id, "review", rating, 1 if rating == "good" else 0, now)
        self.conn.commit()
        return new

    def spelling_result(self, word_id: int, book_id: int | None, correct: bool):
        now = time.time()
        self._log(word_id, book_id, "spell", "correct" if correct else "wrong", 1 if correct else 0, now)
        if not correct:
            st = self.state(word_id)
            if st is not None and st.get("state") != "mastered":
                due = st.get("due_at")
                new_due = now + 10 * 60.0
                if due is not None:
                    new_due = min(float(due), new_due)
                self.conn.execute(
                    """UPDATE card_state
                       SET state='learning', interval=0, due_at=?, last_review_at=?,
                           success_streak=0
                       WHERE word_id=?""",
                    (new_due, now, word_id),
                )
        self.conn.commit()

    def favorite_ids(self) -> set[int]:
        rows = self.conn.execute("SELECT word_id FROM favorites").fetchall()
        return {int(r[0]) for r in rows}

    def is_favorite(self, word_id: int) -> bool:
        r = self.conn.execute("SELECT 1 FROM favorites WHERE word_id=?", (word_id,)).fetchone()
        return r is not None

    def toggle_favorite(self, word_id: int) -> bool:
        if self.is_favorite(word_id):
            self.conn.execute("DELETE FROM favorites WHERE word_id=?", (word_id,))
            self.conn.commit()
            return False
        self.conn.execute(
            "INSERT OR IGNORE INTO favorites(word_id, created_at) VALUES (?,?)",
            (word_id, time.time()),
        )
        self.conn.commit()
        return True

    def add_favorite(self, word_id: int) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO favorites(word_id, created_at) VALUES (?,?)",
            (word_id, time.time()),
        )
        self.conn.commit()

    def stats(self) -> dict:
        now = _dt.datetime.now()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        end = (now.replace(hour=0, minute=0, second=0, microsecond=0)
               + _dt.timedelta(days=1)).timestamp()
        today_learn = self.conn.execute(
            "SELECT COUNT(*) FROM review_log WHERE kind='learn' AND ts>=? AND ts<?",
            (start, end),
        ).fetchone()[0]
        today_review = self.conn.execute(
            "SELECT COUNT(*) FROM review_log WHERE kind='review' AND ts>=? AND ts<?",
            (start, end),
        ).fetchone()[0]
        total_review = self.conn.execute(
            "SELECT COUNT(*) FROM review_log WHERE kind='review'"
        ).fetchone()[0]
        total_learn = self.conn.execute(
            "SELECT COUNT(*) FROM card_state"
        ).fetchone()[0]
        state_rows = [dict(r) for r in self.conn.execute("SELECT * FROM card_state").fetchall()]
        mastered = sum(1 for st in state_rows if tier_for_state(st) == TIER_TRUE_NAME)
        tier_counts: dict[str, int] = {}
        for st in state_rows:
            tier = tier_for_state(st)
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
        dates = set()
        for (ts,) in self.conn.execute(
            "SELECT ts FROM review_log WHERE kind IN ('learn','review','spell')"
        ).fetchall():
            dates.add(_dt.datetime.fromtimestamp(ts).date())
        # 今天没有记录时，连续天数从昨天向前算；今天有记录才算连续。
        today = now.date()
        cursor = today if today in dates else today - _dt.timedelta(days=1)
        streak = 0
        while cursor in dates:
            streak += 1
            cursor -= _dt.timedelta(days=1)
        return {
            "today_learn": int(today_learn),
            "today_review": int(today_review),
            "total_review": int(total_review),
            "total_learned": int(total_learn),
            "mastered": int(mastered),
            "tier_counts": tier_counts,
            "streak": streak,
        }

    def close(self):
        self.conn.close()


class Repository:
    """界面与会话层使用的组合访问入口。"""

    def __init__(self, lexicon_path: Path, progress_path: Path):
        self.lex = LexiconDatabase(lexicon_path)
        self.progress = ProgressDatabase(progress_path)

    # ---- 词书
    def books(self) -> list[dict]:
        return self.lex.books()

    def main_books(self) -> list[dict]:
        return self.lex.main_books()

    def book(self, book_id: int) -> dict | None:
        return self.lex.book(book_id)

    def book_summary(self, book_id: int, states: dict[int, dict] | None = None) -> dict:
        ids = self.lex.entry_word_ids(book_id)
        if states is None:
            states = self.progress.all_states()
        now = time.time()
        total = len(ids)
        new = learning = review = mastered = due = 0
        tier_counts: dict[str, int] = {}
        for wid in ids:
            st = states.get(wid)
            if st is None:
                new += 1
                tier_counts["new"] = tier_counts.get("new", 0) + 1
                continue
            kind = st.get("state")
            if kind == "learning":
                learning += 1
            elif kind == "review":
                review += 1
            elif kind == "mastered":
                mastered += 1
            if kind in ("learning", "review") and st.get("due_at") is not None and float(st["due_at"]) <= now:
                due += 1
            tier = tier_for_state(st)
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
            if tier == TIER_TRUE_NAME:
                mastered += 1
        return {
            "total": total, "new": new, "learning": learning,
            "review": review, "mastered": mastered, "due": due,
            "tiers": tier_counts,
        }

    def book_plan(self, book_id: int, group_size: int = 15, daily_new: int = 15,
                  states: dict[int, dict] | None = None) -> BookPlan:
        ids = self.lex.entry_word_ids(book_id)
        if states is None:
            states = self.progress.all_states()
        summary = self.book_summary(book_id, states)
        now = time.time()
        retentions: list[float] = []
        review_states: list[dict] = []
        for wid in ids:
            st = states.get(wid)
            if not st:
                continue
            value = retention_for_state(st, now)
            if value is not None:
                retentions.append(value)
                review_states.append(st)
        return build_book_plan(
            total_words=summary["total"],
            learned_words=summary["total"] - summary["new"],
            due_words=summary["due"],
            new_words=summary["new"],
            group_size=group_size,
            daily_new=daily_new,
            retention_values=retentions,
            tiers=summary.get("tiers", {}),
            retention_curve=forecast_retention(review_states, now, 8),
        )

    # ---- 卡片
    def _learned_ids(self, states: dict[int, dict] | None = None) -> set[int]:
        if states is None:
            states = self.progress.all_states()
        return set(states.keys())

    def select_new_cards(self, book_id: int, limit: int) -> list[Card]:
        ids = self.lex.entry_word_ids(book_id)
        states = self.progress.all_states()
        candidates = [wid for wid in ids if wid not in states]
        cards = self.lex.entry_cards(book_id, candidates)
        cards = [c for c in cards if c.definition.strip()]
        return cards[:limit]

    def select_due_cards(self, book_id: int, limit: int) -> list[Card]:
        ids = self.lex.entry_word_ids(book_id)
        states = self.progress.all_states()
        now = time.time()
        due_ids = [
            wid for wid in ids
            if states.get(wid)
            and states[wid].get("state") in ("learning", "review")
            and states[wid].get("due_at") is not None
            and float(states[wid]["due_at"]) <= now
        ]
        due_ids.sort(key=lambda wid: float(states[wid]["due_at"]))
        cards = self.lex.entry_cards(book_id, due_ids[:limit])
        order = {wid: i for i, wid in enumerate(due_ids)}
        cards.sort(key=lambda c: order.get(c.word_id, 1e9))
        return cards

    def random_definition_pool(self, book_id: int, limit: int = 300) -> list[tuple[int, str]]:
        return self.lex.random_definition_pool(book_id, limit)

    def favorite_cards(self) -> list[Card]:
        ids = self.progress.favorite_ids()
        if not ids:
            return []
        return self.lex.cards_for_words(ids)

    # ---- 学习动作
    def learn_word(self, word_id: int, book_id: int):
        self.progress.learn_word(word_id, book_id)

    def review_word(self, word_id: int, book_id: int, rating: str):
        return self.progress.review_word(word_id, book_id, rating)

    def spelling_result(self, word_id: int, book_id: int, correct: bool):
        self.progress.spelling_result(word_id, book_id, correct)

    def toggle_favorite(self, word_id: int) -> bool:
        return self.progress.toggle_favorite(word_id)

    def add_favorite(self, word_id: int) -> None:
        self.progress.add_favorite(word_id)

    def is_favorite(self, word_id: int) -> bool:
        return self.progress.is_favorite(word_id)

    def stats(self) -> dict:
        return self.progress.stats()

    # ---- 游戏进度
    def profile(self) -> dict:
        return self.progress.profile()

    def add_coins(self, amount: int) -> int:
        return self.progress.add_coins(amount)

    def spend_coins(self, amount: int) -> bool:
        return self.progress.spend_coins(amount)

    def record_stage(self, best_combo: int = 0, cleared: bool = True) -> None:
        self.progress.record_stage(best_combo, cleared)

    def purchased_cosmetics(self) -> set[str]:
        return self.progress.purchased_cosmetics()

    def purchase_cosmetic(self, item_id: str, price: int) -> bool:
        return self.progress.purchase_cosmetic(item_id, price)

    def set_equipped_frame(self, item_id: str) -> None:
        self.progress.set_equipped_frame(item_id)

    def all_states(self) -> dict[int, dict]:
        return self.progress.all_states()

    def close(self):
        try:
            self.progress.close()
        finally:
            self.lex.close()
