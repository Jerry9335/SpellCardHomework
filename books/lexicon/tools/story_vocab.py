"""从雅思故事词汇表 PDF 中提取词汇。

只读故事的【词汇表】PDF，不读取学习版、复习版或漫画版。
这部分代码是构建期依赖，运行程序不需要 PyMuPDF。
"""
from __future__ import annotations

import os
import re

import pymupdf

WATERMARKS = ("jessica教你ABC", "公众号：密知圈")
HEADER_TOKENS = {
    "序号", "行号", "单词", "词汇", "英文", "英文单词", "重点单词", "雅思单词",
    "短语", "词组", "单词/词组", "单词（英）", "单词/短语", "英文单词/短语",
    "单词（音标）", "音标", "音标(IPA)", "音标（IPA）", "英式音标", "美式音标",
    "中文", "中文含义", "中文释义", "释义", "IPA 音标", "音标（英音）", "音标（BrE）",
}


def _content_parts(line):
    content = line[1:] if line.startswith("|") else line
    return [p.strip() for p in content.split("|") if p.strip()]


def _is_header_part(p):
    if re.fullmatch(r"[-:—=\s]+", p):
        return True
    if p in HEADER_TOKENS:
        return True
    if re.match(r"^(序号|行号|单词|词汇|英文|重点单词|雅思单词|短语|词组)([（(].*)?$", p):
        return True
    if re.match(r"^(音标|英式音标|美式音标|IPA).*$", p):
        return True
    if re.match(r"^(中文含义|中文释义|中文|释义)([（(].*)?$", p):
        return True
    if re.match(r"^(中文含义|中文释义|中文|释义).*---", p):
        return True
    return False


def _strip_header_runs(lines):
    flags = []
    for line in lines:
        parts = _content_parts(line)
        if not parts:
            flags.append(None)
        elif all(_is_header_part(p) for p in parts):
            flags.append("multi" if len(parts) >= 2 else "single")
        else:
            flags.append(None)
    remove = set()
    for i, f in enumerate(flags):
        if f == "multi":
            remove.add(i)
    for i, f in enumerate(flags):
        if f == "single" and ((i - 1 in remove) or (i + 1 in remove)):
            remove.add(i)
    i = 0
    while i < len(flags):
        if flags[i] == "single":
            j = i
            while j < len(flags) and flags[j] == "single":
                j += 1
            if j - i >= 2:
                remove.update(range(i, j))
            i = j
        else:
            i += 1
    return [l for k, l in enumerate(lines) if k not in remove]


def _fix_columns(rows, text):
    fixed = []
    for n, w, ipa, deff in rows:
        m = re.match(r"^(.*?)\s*(/[^/]{1,80}/)\s*$", w)
        if not m:
            m = re.match(r"^(.*?)\s*(\[[^\]]{1,80}\])\s*$", w)
        if m and re.search(r"[\u4e00-\u9fff]", ipa) and not deff.strip():
            w, ipa, deff = m.group(1), m.group(2), ipa
        fixed.append((n, w, ipa, deff))
    rows = fixed
    cjk = re.compile(r"[\u4e00-\u9fff]")
    swap = sum(1 for r in rows if cjk.search(r[2]) and r[3] and not cjk.search(r[3]))
    ok = sum(1 for r in rows if cjk.search(r[3]) and r[2] and not cjk.search(r[2]))
    if swap > ok:
        rows = [(n, w, deff, ipa) for n, w, ipa, deff in rows]
    return rows


def _parse_plain(text):
    header_words = {
        "单词", "音标", "中文含义", "中文释义", "英文单词/短语", "单词/词组", "雅思单词",
    }
    rows = []
    word = None
    ipa = None

    def add(w, ip, d):
        if w and re.search(r"[A-Za-z]", w):
            rows.append((len(rows) + 1, w.strip(), (ip or "").strip(), (d or "").strip()))

    for raw in text.split("\n"):
        s = raw.replace("\u200b", "").strip()
        if not s or any(w in s for w in WATERMARKS):
            continue
        if s in header_words:
            continue
        m = re.search(r"\[([^\]]{1,80})\]|(/[^/]{1,80}/)", s)
        if m:
            ipa_val = m.group(0).strip()
            before = s[: m.start()].strip().strip("`")
            after = s[m.end():].strip()
            if before:
                if word and ipa:
                    add(word, ipa, "")
                word = before
            ipa = ipa_val
            if after:
                add(word, ipa, after)
                word = None
                ipa = None
        else:
            if word is None:
                word = s
            elif ipa is None:
                if re.search(r"[\u4e00-\u9fff]", s):
                    add(word, "", s)
                    word = None
                else:
                    word = s
            else:
                add(word, ipa, s)
                word = None
                ipa = None
    return rows


def parse_vocab_text(text):
    if text.count("|") < 5:
        return _fix_columns(_parse_plain(text), text)
    merged = []
    for raw in text.split("\n"):
        s = raw.strip()
        if not s:
            continue
        if any(w in s for w in WATERMARKS):
            continue
        if s.startswith("|") or re.match(r"^\d+\s*\|", s):
            merged.append(s)
        elif merged:
            merged[-1] += " " + s
    merged = _strip_header_runs(merged)
    has_seq = any(
        re.match(r"^\|\s*\d+\s*(?:\||$)", l) or re.match(r"^\d+\s*\|", l)
        for l in merged
    )
    if not has_seq:
        head = text[:1500]
        reversed_cols = (
            head.find("中文") != -1
            and head.find("单词") != -1
            and head.find("中文") < head.find("单词")
        )
        start = 0
        for i, l in enumerate(merged):
            if "---" in l:
                start = i + 1
                break
        cells = []
        for l in merged[start:]:
            content = l[1:] if l.startswith("|") else l
            cells.extend([p.strip() for p in content.split("|") if p.strip()])
        rows = []
        for i in range(0, len(cells) - 2, 3):
            if reversed_cols:
                deff, w, ipa = cells[i], cells[i + 1], cells[i + 2]
            else:
                w, ipa, deff = cells[i], cells[i + 1], cells[i + 2]
            if w.strip():
                rows.append((len(rows) + 1, w, ipa, deff))
        return _fix_columns(rows, text)

    rows = []
    pending = None
    cells = []
    combined = "单词（音标）" in text or "单词(音标)" in text
    expected_cells = 2 if combined else 3

    def finalize():
        nonlocal pending, cells
        if pending is not None and cells and cells[0].strip():
            word = cells[0]
            ipa = cells[1] if len(cells) > 1 else ""
            deff = " ".join(c for c in cells[2:] if c).strip()
            rows.append((pending, word, ipa, deff))
        pending = None
        cells = []

    for l in merged:
        content = l[1:] if l.startswith("|") else l
        parts = [p.strip() for p in content.split("|")]
        while parts and parts[-1] == "":
            parts.pop()
        m = re.fullmatch(r"(\d+)", parts[0]) if parts else None
        if m and pending is not None and len(cells) < expected_cells:
            m = None
        if m:
            finalize()
            num = int(m.group(1))
            if len(parts) >= 4 and parts[1] != "":
                rows.append((num, parts[1], parts[2], " ".join(parts[3:]).strip()))
            else:
                pending = num
                cells = [p for p in parts[1:] if p != ""]
        elif pending is not None:
            cells.extend(p for p in parts if p != "")
    finalize()
    return _fix_columns(rows, text)


def pdf_text(path):
    doc = pymupdf.open(path)
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def find_story_vocab_files(story_root):
    """返回顶层 100 个故事的词汇表 PDF。

    不进入故事目录内部的嵌套目录，避免 Story18/Story17 的重复副本。
    """
    result = []
    for name in sorted(os.listdir(story_root)):
        folder = os.path.join(story_root, name)
        if not os.path.isdir(folder):
            continue
        m = re.match(r"Story\s*(\d+)", name)
        if not m:
            continue
        vocab = None
        for f in os.listdir(folder):
            if f.lower().endswith(".pdf") and "词汇表" in f:
                vocab = os.path.join(folder, f)
                break
        if vocab:
            result.append((int(m.group(1)), name, vocab))
    result.sort(key=lambda x: x[0])
    return result
