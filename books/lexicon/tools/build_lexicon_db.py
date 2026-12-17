# -*- coding: utf-8 -*-
"""构建符卡单词簿数据库。

输入：
  D:\\zack\\Desktop\\Develop\\English-main 下的 398 个 Excel 词表
  以及 100 篇雅思故事中的【词汇表】PDF（只取词汇，不取正文/漫画）

输出：
  data/lexicon.db     只读词库
  data/book_names.csv 各词书/分册名称对照表
  data/build_report.json 构建报告

运行：
  python tools/build_lexicon_db.py
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lexicon.catalog import (  # noqa: E402
    DEFAULT_SOURCE_SUFFIX, EXAMS, EXAM_BY_CODE, SOURCE_VOLUME_OVERRIDES,
    exam_for_source, pretty_source_title, source_spell_name, story_spell_name,
)
from story_vocab import (  # noqa: E402
    find_story_vocab_files, parse_vocab_text, pdf_text,
)

DEFAULT_SOURCE = Path(r"D:\zack\Desktop\Develop\English-main")
STORY_DIR = Path("7.雅思") / "雅思9400词（词汇版、复习版、学习版、漫画版）"
PLACEHOLDER_DEFS = {"", "无", "无。", "无；", "无;", "无."}


def cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.replace("\u200b", "").strip()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def norm_key(word: str) -> str:
    word = str(word).replace("\u200b", "").strip().lower()
    return re.sub(r"\s+", " ", word)


def missing_definition(text: str) -> bool:
    return (text or "").strip() in PLACEHOLDER_DEFS


def clean_ipa(text: str) -> str:
    text = (text or "").strip()
    return text


def looks_like_none_definition(defn: str) -> bool:
    return ("无效的" in defn and "等于零" in defn) or ("无价值的" in defn and "零" in defn)


def iter_xlsx_entries(path: Path):
    """产出一个 Excel 词表的 (word, uk, us, definition)。

    不用 data_only，避免丢失那 13 个被 Excel 当成公式存储的释义字符串。
    """
    wb = load_workbook(path, read_only=True, data_only=False)
    try:
        ws = wb.worksheets[0]
        max_cols = ws.max_column or 0
        first = True
        for row in ws.iter_rows(values_only=True):
            vals = list(row) if row else []
            word = cell_text(vals[0]) if vals else ""
            if first:
                first = False
                # 标准 4 列表头；5 个 2 列文件无表头，直接当数据。
                if word == "单词" and max_cols >= 4:
                    continue
            if max_cols <= 2:
                uk = us = ""
                definition = cell_text(vals[1]) if len(vals) > 1 else ""
            else:
                uk = cell_text(vals[1]) if len(vals) > 1 else ""
                us = cell_text(vals[2]) if len(vals) > 2 else ""
                definition = cell_text(vals[3]) if len(vals) > 3 else ""
            yield word, clean_ipa(uk), clean_ipa(us), definition
    finally:
        wb.close()


def find_excel_sources(root: Path) -> list[str]:
    rels = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            if fn.lower().endswith(".xlsx"):
                rels.append(os.path.relpath(os.path.join(dirpath, fn), root))
    rels.sort()
    return rels


class Builder:
    def __init__(self, source_root: Path, out_dir: Path):
        self.source_root = source_root
        self.out_dir = out_dir
        self.db_path = out_dir / "lexicon.db"
        self.tmp_path = out_dir / "lexicon.db.tmp"
        self.conn = None  # type: sqlite3.Connection | None
        self.word_ids: dict[str, int] = {}
        self.word_display: defaultdict[str, Counter] = defaultdict(Counter)
        self.word_uk: defaultdict[str, Counter] = defaultdict(Counter)
        self.word_us: defaultdict[str, Counter] = defaultdict(Counter)
        self.word_defs: defaultdict[str, Counter] = defaultdict(Counter)
        self.def_ids: dict[str, int] = {}
        self.def_texts: list[str] = []
        self.main_word_books: dict[str, defaultdict[str, set]] = {
            e.code: defaultdict(set) for e in EXAMS
        }
        self.book_word_counts: dict[int, int] = {}
        self.book_duplicates: dict[int, int] = {}
        self.book_records: list[dict] = []
        self.source_records: dict[str, dict] = {}
        self.story_records: list[dict] = []
        self.errors: list[dict] = []
        self.missing_def_rows = 0
        self.empty_word_rows = 0
        self.fixed_none_rows = 0
        self.skipped_rows = 0
        self.next_book_id = 1

    # ------------------------------------------------------------------ setup
    def _schema(self):
        c = self.conn
        c.executescript(
            """
            PRAGMA journal_mode=OFF;
            PRAGMA synchronous=OFF;
            PRAGMA temp_store=MEMORY;
            CREATE TABLE books (
                id INTEGER PRIMARY KEY,
                code TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL,
                parent_id INTEGER,
                spell_name TEXT NOT NULL,
                exam_label TEXT NOT NULL,
                exam_code TEXT NOT NULL,
                source_title TEXT NOT NULL DEFAULT '',
                source_path TEXT NOT NULL DEFAULT '',
                sort_no INTEGER NOT NULL DEFAULT 0,
                word_count INTEGER NOT NULL DEFAULT 0,
                raw_count INTEGER NOT NULL DEFAULT 0,
                duplicate_count INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE definitions (
                id INTEGER PRIMARY KEY,
                text TEXT NOT NULL UNIQUE
            );
            CREATE TABLE words (
                id INTEGER PRIMARY KEY,
                key TEXT NOT NULL UNIQUE,
                display TEXT NOT NULL,
                ipa_uk TEXT NOT NULL DEFAULT '',
                ipa_us TEXT NOT NULL DEFAULT '',
                def_id INTEGER,
                is_phrase INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE entries (
                book_id INTEGER NOT NULL,
                seq INTEGER NOT NULL,
                word_id INTEGER NOT NULL,
                def_id INTEGER
            );
            """
        )

    def _add_book(self, **kwargs) -> dict:
        book = dict(kwargs)
        book["id"] = self.next_book_id
        self.next_book_id += 1
        self.book_records.append(book)
        return book

    def create_books(self):
        # 10 本主词书
        for order, exam in enumerate(EXAMS, 1):
            self._add_book(
                code=f"main:{exam.code}", kind="main", parent_id=None,
                spell_name=exam.spell_name, exam_label=exam.label,
                exam_code=exam.code, source_title="", source_path="",
                sort_no=order,
            )

        # 398 个原始 Excel 词表
        rels = find_excel_sources(self.source_root)
        grouped: dict[str, list[str]] = defaultdict(list)
        for rel in rels:
            exam = exam_for_source(rel)
            grouped[exam.code].append(rel)

        for exam in EXAMS:
            for idx, rel in enumerate(grouped[exam.code], 1):
                filename = os.path.basename(rel)
                book = self._add_book(
                    code=f"source:{exam.code}:{idx:03d}", kind="source",
                    parent_id=self._main_id(exam.code),
                    spell_name=source_spell_name(exam.code, filename, idx),
                    exam_label=exam.label, exam_code=exam.code,
                    source_title=pretty_source_title(filename),
                    source_path=rel, sort_no=idx,
                )
                self.source_records[rel] = book

        # 100 个故事词汇表（只含词汇）
        story_dir = self.source_root / STORY_DIR
        story_files = find_story_vocab_files(str(story_dir))
        for num, folder, path in story_files:
            book = self._add_book(
                code=f"story:IELTS:{num:03d}", kind="story",
                parent_id=self._main_id("IELTS"),
                spell_name=story_spell_name(num),
                exam_label="雅思", exam_code="IELTS",
                source_title=f"故事词汇 {num:02d}",
                source_path=os.path.relpath(path, self.source_root),
                sort_no=num,
            )
            self.story_records.append({"book": book, "num": num, "folder": folder, "path": path})

        self.conn.executemany(
            """INSERT INTO books (id, code, kind, parent_id, spell_name, exam_label,
               exam_code, source_title, source_path, sort_no)
               VALUES (:id, :code, :kind, :parent_id, :spell_name, :exam_label,
               :exam_code, :source_title, :source_path, :sort_no)""",
            self.book_records,
        )

    def _main_id(self, exam_code: str) -> int:
        for b in self.book_records:
            if b["kind"] == "main" and b["exam_code"] == exam_code:
                return b["id"]
        raise KeyError(exam_code)

    # ------------------------------------------------------------- word/def
    def _ensure_word(self, raw_word: str):
        raw_word = cell_text(raw_word)
        key = norm_key(raw_word)
        if not key:
            return None
        wid = self.word_ids.get(key)
        if wid is None:
            wid = len(self.word_ids) + 1
            self.word_ids[key] = wid
        self.word_display[key][raw_word] += 1
        return wid, key

    def _ensure_def(self, text: str):
        if missing_definition(text):
            return None
        stored = (text or "").strip()
        if not stored:
            return None
        did = self.def_ids.get(stored)
        if did is None:
            did = len(self.def_texts) + 1
            self.def_ids[stored] = did
            self.def_texts.append(stored)
        return did

    def _add_entries(self, book_id: int, exam_code: str, rows, count_missing: bool = True) -> int:
        seen = set()
        seq = 0
        raw_count = 0
        duplicate_count = 0
        out = []
        for row in rows:
            raw_word, uk, us, definition = row
            raw_count += 1
            raw_word = cell_text(raw_word)
            definition = (definition or "").replace("\r\n", "\n").strip()
            if not raw_word:
                if looks_like_none_definition(definition):
                    raw_word = "none"
                    self.fixed_none_rows += 1
                else:
                    self.empty_word_rows += 1
                    continue
            key = norm_key(raw_word)
            if not key:
                self.empty_word_rows += 1
                continue
            if key in seen:
                duplicate_count += 1
                continue
            seen.add(key)
            if not definition or missing_definition(definition):
                self.missing_def_rows += 1
                if count_missing:
                    pass
            wid, key = self._ensure_word(raw_word)
            did = self._ensure_def(definition)
            if uk:
                self.word_uk[key][uk] += 1
            if us:
                self.word_us[key][us] += 1
            if did is not None:
                self.word_defs[key][definition] += 1
            seq += 1
            out.append((book_id, seq, wid, did))
            self.main_word_books[exam_code][key].add(book_id)
        self.conn.executemany("INSERT INTO entries VALUES (?, ?, ?, ?)", out)
        self.book_word_counts[book_id] = seq
        self.book_duplicates[book_id] = duplicate_count
        if out:
            self.conn.execute(
                "UPDATE books SET raw_count=?, duplicate_count=? WHERE id=?",
                (raw_count, duplicate_count, book_id),
            )
        return seq

    # ------------------------------------------------------------- source IO
    def process_excel_sources(self):
        for rel, book in sorted(self.source_records.items()):
            path = self.source_root / rel
            try:
                n = self._add_entries(book["id"], book["exam_code"], iter_xlsx_entries(path))
                print(f"  [source] {book['spell_name']}  {n} words  ({rel})", flush=True)
            except Exception as e:  # keep building; report the error
                self.errors.append({"path": rel, "error": repr(e)})
                print(f"  [ERROR] {rel}: {e!r}", flush=True)
                self.book_word_counts[book["id"]] = 0

    def process_story_sources(self):
        for rec in self.story_records:
            path = Path(rec["path"])
            book = rec["book"]
            try:
                rows = parse_vocab_text(pdf_text(str(path)))
                feed = [(w, ipa, "", deff) for _num, w, ipa, deff in rows]
                n = self._add_entries(book["id"], "IELTS", feed)
                print(f"  [story ] {book['spell_name']}  {n} words", flush=True)
            except Exception as e:
                self.errors.append({"path": str(path), "error": repr(e)})
                print(f"  [ERROR] {path}: {e!r}", flush=True)
                self.book_word_counts[book["id"]] = 0

    # --------------------------------------------------------- finalize DB
    def finish_words_and_main(self):
        c = self.conn
        c.executemany(
            "INSERT INTO definitions (id, text) VALUES (?, ?)",
            [(i, t) for i, t in enumerate(self.def_texts, 1)],
        )
        word_rows = []
        canonical_def: dict[str, int | None] = {}
        for key, wid in self.word_ids.items():
            display = self.word_display[key].most_common(1)[0][0] if self.word_display[key] else key
            uk = self.word_uk[key].most_common(1)[0][0] if self.word_uk[key] else ""
            us = self.word_us[key].most_common(1)[0][0] if self.word_us[key] else ""
            if self.word_defs[key]:
                # 出现次数最多的释义；并列时优先更完整的释义。
                dtext = sorted(
                    self.word_defs[key].items(),
                    key=lambda kv: (-kv[1], -len(kv[0]), kv[0]),
                )[0][0]
                did = self.def_ids[dtext]
            else:
                did = None
            canonical_def[key] = did
            word_rows.append((wid, key, display, uk, us, did, 1 if " " in key else 0))
        c.executemany(
            "INSERT INTO words (id, key, display, ipa_uk, ipa_us, def_id, is_phrase) VALUES (?, ?, ?, ?, ?, ?, ?)",
            word_rows,
        )

        for exam in EXAMS:
            main_id = self._main_id(exam.code)
            word_books = self.main_word_books[exam.code]
            ordered = sorted(word_books.keys(), key=lambda k: (-len(word_books[k]), k))
            entries = []
            for seq, key in enumerate(ordered, 1):
                wid = self.word_ids[key]
                entries.append((main_id, seq, wid, canonical_def[key]))
            c.executemany("INSERT INTO entries VALUES (?, ?, ?, ?)", entries)
            self.book_word_counts[main_id] = len(entries)
            print(f"  [main  ] {exam.spell_name}  {len(entries)} words", flush=True)

        for book_id, count in self.book_word_counts.items():
            c.execute("UPDATE books SET word_count=? WHERE id=?", (count, book_id))
        c.execute(
            """UPDATE books SET word_count = (SELECT COUNT(*) FROM entries e WHERE e.book_id = books.id)
               WHERE word_count = 0"""
        )
        c.execute("UPDATE books SET word_count=0 WHERE word_count IS NULL")
        c.executescript(
            """
            CREATE INDEX idx_entries_book ON entries(book_id, seq);
            CREATE INDEX idx_entries_word ON entries(word_id);
            CREATE INDEX idx_words_key ON words(key);
            CREATE INDEX idx_defs_text ON definitions(text);
            """
        )
        c.commit()
        c.close()
        self.conn = None

    # ------------------------------------------------------------------ run
    def run(self):
        t0 = time.time()
        self.out_dir.mkdir(parents=True, exist_ok=True)
        if self.tmp_path.exists():
            self.tmp_path.unlink()
        self.conn = sqlite3.connect(str(self.tmp_path))
        self._schema()
        self.create_books()
        print(f"books: {len(self.book_records)} "
              f"(10 main + {len(self.source_records)} source + {len(self.story_records)} story)", flush=True)
        self.process_excel_sources()
        self.process_story_sources()
        self.finish_words_and_main()
        os.replace(self.tmp_path, self.db_path)
        self.write_reports(time.time() - t0)
        print(f"done: {self.db_path}  words={len(self.word_ids)}  "
              f"definitions={len(self.def_texts)}  time={time.time()-t0:.1f}s")
        if self.errors:
            print(f"ERRORS: {len(self.errors)}", flush=True)

    def write_reports(self, elapsed: float):
        # 词书名对照表
        rows = []
        kind_label = {"main": "主词书", "source": "原始词表", "story": "故事词汇"}
        for b in self.book_records:
            rows.append([
                kind_label.get(b["kind"], b["kind"]),
                b["exam_label"],
                b["spell_name"],
                b["source_title"],
                b["source_path"],
                self.book_word_counts.get(b["id"], 0),
                self.book_duplicates.get(b["id"], 0),
            ])
        csv_path = self.out_dir / "book_names.csv"
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["类型", "考试", "符卡名", "原始词表/来源", "来源路径", "词数", "文件内重复行"])
            w.writerows(rows)

        # 构建报告
        report = {
            "elapsed_seconds": round(elapsed, 2),
            "source_root": str(self.source_root),
            "db_path": str(self.db_path),
            "counts": {
                "main_books": len(EXAMS),
                "source_books": len(self.source_records),
                "story_books": len(self.story_records),
                "words": len(self.word_ids),
                "definitions": len(self.def_texts),
                "entries": sum(self.book_word_counts.values()),
                "missing_definition_rows": self.missing_def_rows,
                "empty_word_rows": self.empty_word_rows,
                "fixed_none_rows": self.fixed_none_rows,
            },
            "per_exam": {},
            "errors": self.errors,
            "story_files": len(self.story_records),
            "naming": {
                "main_volumes": [
                    {"code": e.code, "label": e.label, "spell_name": e.spell_name, "folder": e.folder}
                    for e in EXAMS
                ],
                "source_suffix_rules": SOURCE_VOLUME_OVERRIDES,
            },
        }
        for e in EXAMS:
            mains = [b for b in self.book_records if b["kind"] == "main" and b["exam_code"] == e.code]
            report["per_exam"][e.code] = {
                "label": e.label,
                "spell_name": e.spell_name,
                "main_words": self.book_word_counts.get(mains[0]["id"], 0) if mains else 0,
                "source_books": sum(1 for b in self.book_records if b["kind"] == "source" and b["exam_code"] == e.code),
                "story_books": sum(1 for b in self.book_records if b["kind"] == "story" and b["exam_code"] == e.code),
            }
        with open(self.out_dir / "build_report.json", "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"report: {self.out_dir / 'build_report.json'}")
        print(f"names : {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.environ.get("LEXICON_SOURCE_ROOT", str(DEFAULT_SOURCE)))
    ap.add_argument("--out", default=str(PROJECT_ROOT / "data"))
    args = ap.parse_args()
    Builder(Path(args.source), Path(args.out)).run()


if __name__ == "__main__":
    main()
