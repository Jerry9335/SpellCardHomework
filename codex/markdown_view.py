"""Small Markdown renderer for Tk Text with mixed Chinese/Latin typography.

Chinese runs use SimSun (宋体); Latin runs use Times New Roman. Supported:
headings, paragraphs, bold/italic, inline code, fenced code, lists, quotes,
links and horizontal rules. HTML is never executed and remote images are not loaded.
"""
from __future__ import annotations

import re
import tkinter as tk
import webbrowser
from typing import Mapping

_DEFAULT_COLORS = {
    "bg": "#17121d",
    "text": "#f2e6d8",
    "gold": "#e8c37c",
    "muted": "#b7a9a5",
    "border": "#3f3044",
    "panel2": "#21182b",
    "link": "#7fd8e8",
}
_DEFAULT_FONTS = {"zh": "SimSun", "latin": "Times New Roman"}
_INLINE = re.compile(
    r"(\*\*.+?\*\*|__.+?__|\*[^*]+\*|_[^_]+_|`[^`]+`|\[[^\]]+\]\([^)]+\))"
)
_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_UNORDERED = re.compile(r"^(\s*)[-*+]\s+(.*)$")
_ORDERED = re.compile(r"^(\s*)(\d+[.)])\s+(.*)$")

_BLOCKS = {
    "body": (0, "normal", "roman"),
    "muted": (-1, "normal", "roman"),
    "h1": (11, "bold", "roman"),
    "h2": (7, "bold", "roman"),
    "h3": (4, "bold", "roman"),
    "h4": (2, "bold", "roman"),
    "h5": (1, "bold", "roman"),
    "h6": (0, "bold", "roman"),
    "quote": (0, "normal", "italic"),
    "bullet": (0, "normal", "roman"),
    "codeblock": (-1, "normal", "roman"),
    "hr": (-1, "normal", "roman"),
}


def _is_cjk(ch: str) -> bool:
    code = ord(ch)
    return (
        0x2E80 <= code <= 0xA4CF
        or 0xAC00 <= code <= 0xD7AF
        or 0xF900 <= code <= 0xFAFF
        or 0xFE30 <= code <= 0xFE4F
        or 0xFF00 <= code <= 0xFFEF
        or 0x20000 <= code <= 0x2FA1F
    )


def _font_tag(
    widget: tk.Text,
    fonts: Mapping[str, str],
    family_key: str,
    size: int,
    weight: str,
    slant: str,
) -> str:
    cache = getattr(widget, "_md_font_tags", None)
    if cache is None:
        cache = set()
        widget._md_font_tags = cache
    tag = f"md_font_{family_key}_{size}_{weight}_{slant}"
    if tag in cache:
        return tag
    family = (
        str(fonts.get("zh") or _DEFAULT_FONTS["zh"])
        if family_key == "zh"
        else str(fonts.get("latin") or _DEFAULT_FONTS["latin"])
    )
    spec: list[object] = [family, int(size)]
    if weight == "bold" or slant == "italic":
        spec.append(weight)
    if slant == "italic":
        spec.append(slant)
    widget.tag_configure(tag, font=tuple(spec))
    cache.add(tag)
    return tag


def _insert_runs(
    widget: tk.Text,
    text: str,
    base_tags: tuple[str, ...],
    *,
    fonts: Mapping[str, str],
    base_size: int,
    block: str,
    weight: str = "normal",
    slant: str = "roman",
) -> None:
    if not text:
        return
    delta, block_weight, block_slant = _BLOCKS.get(block, _BLOCKS["body"])
    if weight == "normal":
        weight = block_weight
    if slant == "roman":
        slant = block_slant
    runs: list[tuple[str, str]] = []
    for ch in text:
        key = "zh" if _is_cjk(ch) else "latin"
        if runs and runs[-1][0] == key:
            runs[-1] = (key, runs[-1][1] + ch)
        else:
            runs.append((key, ch))
    for family_key, chunk in runs:
        tag = _font_tag(widget, fonts, family_key, base_size + delta, weight, slant)
        widget.insert("end", chunk, tuple(base_tags) + (tag,))


def _insert_inline(
    widget: tk.Text,
    text: str,
    base_tags: tuple[str, ...],
    *,
    fonts: Mapping[str, str],
    base_size: int,
    block: str,
    weight: str = "normal",
    slant: str = "roman",
) -> None:
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            _insert_runs(
                widget, text[position:match.start()], base_tags,
                fonts=fonts, base_size=base_size, block=block, weight=weight, slant=slant,
            )
        token = match.group(0)
        if token.startswith(("**", "__")) and token.endswith(("**", "__")):
            _insert_runs(
                widget, token[2:-2], base_tags,
                fonts=fonts, base_size=base_size, block=block, weight="bold", slant=slant,
            )
        elif token.startswith("`") and token.endswith("`"):
            _insert_runs(
                widget, token[1:-1], tuple(base_tags) + ("code",),
                fonts=fonts, base_size=base_size, block=block,
            )
        elif token.startswith("[") and "](" in token:
            label, url = token[1:-1].split("](", 1)
            url = url.rsplit(")", 1)[0].strip()
            link_tag = f"md_link_{len(getattr(widget, '_md_links', {}))}"
            links = getattr(widget, "_md_links", None)
            if links is None:
                links = {}
                widget._md_links = links
            links[link_tag] = url
            widget.tag_bind(link_tag, "<Button-1>", lambda _e, u=url: _open_url(u))
            _insert_runs(
                widget, label, tuple(base_tags) + ("link", link_tag),
                fonts=fonts, base_size=base_size, block=block, weight=weight, slant=slant,
            )
        elif token.startswith(("*", "_")):
            _insert_runs(
                widget, token[1:-1], base_tags,
                fonts=fonts, base_size=base_size, block=block, weight=weight, slant="italic",
            )
        else:
            _insert_runs(
                widget, token, base_tags,
                fonts=fonts, base_size=base_size, block=block, weight=weight, slant=slant,
            )
        position = match.end()
    if position < len(text):
        _insert_runs(
            widget, text[position:], base_tags,
            fonts=fonts, base_size=base_size, block=block, weight=weight, slant=slant,
        )


def render_markdown(
    widget: tk.Text,
    source: str,
    *,
    colors: Mapping[str, str] | None = None,
    fonts: Mapping[str, str] | None = None,
    base_size: int = 11,
) -> None:
    """Render Markdown into an existing Tk Text widget (clears old contents)."""
    palette = dict(_DEFAULT_COLORS)
    palette.update(dict(colors or {}))
    type_fonts = dict(_DEFAULT_FONTS)
    type_fonts.update(dict(fonts or {}))
    widget.configure(
        state="normal", wrap="word", padx=12, pady=10,
        bg=palette["bg"], fg=palette["text"], bd=0,
        cursor="arrow", insertwidth=0,
    )
    widget.delete("1.0", "end")
    widget.tag_configure("h1", foreground=palette["gold"], spacing1=12, spacing3=6)
    widget.tag_configure("h2", foreground=palette["gold"], spacing1=10, spacing3=4)
    widget.tag_configure("h3", foreground=palette["gold"], spacing1=8, spacing3=3)
    widget.tag_configure("h4", foreground=palette["gold"], spacing1=6, spacing3=2)
    widget.tag_configure("h5", foreground=palette["text"], spacing1=6, spacing3=2)
    widget.tag_configure("h6", foreground=palette["text"], spacing1=5, spacing3=2)
    widget.tag_configure("body", foreground=palette["text"], spacing1=2, spacing3=2)
    widget.tag_configure("muted", foreground=palette["muted"], spacing1=2, spacing3=2)
    widget.tag_configure("code", background=palette["panel2"], foreground=palette["gold"])
    widget.tag_configure(
        "codeblock", background=palette["panel2"], foreground=palette["text"],
        lmargin1=16, lmargin2=16, rmargin=12, spacing1=3, spacing3=3,
    )
    widget.tag_configure(
        "quote", foreground=palette["muted"], lmargin1=16, lmargin2=16,
    )
    widget.tag_configure(
        "bullet", foreground=palette["text"], lmargin1=12, lmargin2=30,
    )
    widget.tag_configure("hr", foreground=palette["border"])
    widget.tag_configure("link", foreground=palette["link"], underline=True)
    widget.tag_bind("link", "<Enter>", lambda _e: widget.configure(cursor="hand2"))
    widget.tag_bind("link", "<Leave>", lambda _e: widget.configure(cursor="arrow"))
    widget._md_links = {}

    lines = str(source or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    in_code = False
    code_lines: list[str] = []

    def emit(line: str, tags: tuple[str, ...], block: str = "body") -> None:
        _insert_inline(
            widget, line, tags, fonts=type_fonts, base_size=base_size, block=block,
        )
        widget.insert("end", "\n", (tags[-1],))

    for raw in lines:
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                _insert_runs(
                    widget, "\n".join(code_lines), ("codeblock",),
                    fonts=type_fonts, base_size=base_size, block="codeblock",
                )
                widget.insert("end", "\n", ("codeblock",))
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(raw)
            continue
        if not line.strip():
            widget.insert("end", "\n", ("body",))
            continue
        low = line.strip().lower()
        if low in ("---", "***", "___"):
            _insert_runs(
                widget, "─" * 36, ("muted", "hr"),
                fonts=type_fonts, base_size=base_size, block="hr",
            )
            widget.insert("end", "\n", ("hr",))
            continue
        match = _HEADING.match(line)
        if match:
            level = len(match.group(1))
            emit(match.group(2).strip(), (f"h{level}",), f"h{level}")
            continue
        if low.startswith(">"):
            emit(line.strip()[1:].strip(), ("quote",), "quote")
            continue
        match = _UNORDERED.match(line)
        if match:
            emit("• " + match.group(2), ("bullet",), "bullet")
            continue
        match = _ORDERED.match(line)
        if match:
            emit(f"{match.group(2)} {match.group(3)}", ("bullet",), "bullet")
            continue
        emit(line, ("body",), "body")

    if in_code and code_lines:
        _insert_runs(
            widget, "\n".join(code_lines), ("codeblock",),
            fonts=type_fonts, base_size=base_size, block="codeblock",
        )
        widget.insert("end", "\n", ("codeblock",))
    widget.configure(state="disabled")


def _open_url(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:
        pass
