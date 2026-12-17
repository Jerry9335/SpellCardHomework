"""轻量 Markdown -> Tk Text 渲染。

只支持号外里会用到的常用语法：标题、粗体/斜体、行内代码、代码块、
无序/有序列表、引用、链接、分隔线。不执行 HTML，不远程加载图片。
"""
from __future__ import annotations

import re
import tkinter as tk
import webbrowser

_INLINE = re.compile(
    r"(\*\*.+?\*\*|__.+?__|\*[^*]+\*|_[^_]+_|`[^`]+`|\[[^\]]+\]\([^)]+\))"
)


def _font(fonts: dict, key: str):
    return fonts.get(key) or fonts.get("body") or ("Microsoft YaHei UI", 10)


def render_markdown(widget: tk.Text, source: str, *, colors: dict,
                    fonts: dict) -> None:
    """把 Markdown 渲染到已存在的 Text；调用方负责滚动条和禁用状态。"""
    widget.configure(state="normal", wrap="word", padx=10, pady=8,
                     bg=colors.get("input", colors.get("panel2", "#211a2b")),
                     fg=colors.get("text", "#f2eef8"), bd=0,
                     font=_font(fonts, "body"), cursor="arrow")
    widget.tag_configure("h1", font=_font(fonts, "h1"),
                         foreground=colors.get("gold", "#e8c46a"),
                         spacing1=10, spacing3=6)
    widget.tag_configure("h2", font=_font(fonts, "h2"),
                         foreground=colors.get("gold", "#e8c46a"),
                         spacing1=8, spacing3=4)
    widget.tag_configure("h3", font=_font(fonts, "h3"),
                         foreground=colors.get("gold", "#e8c46a"),
                         spacing1=6, spacing3=3)
    widget.tag_configure("body", font=_font(fonts, "body"), spacing1=2, spacing3=2)
    widget.tag_configure("muted", font=_font(fonts, "small"),
                         foreground=colors.get("muted", "#a89fc7"))
    widget.tag_configure("bold", font=_font(fonts, "bold"))
    widget.tag_configure("italic", font=_font(fonts, "italic"))
    widget.tag_configure("code", font=_font(fonts, "mono"),
                         background=colors.get("panel2", "#211a2b"),
                         foreground=colors.get("gold", "#e8c46a"))
    widget.tag_configure("codeblock", font=_font(fonts, "mono"),
                         background=colors.get("panel2", "#211a2b"),
                         foreground=colors.get("text", "#f2eef8"),
                         lmargin1=14, lmargin2=14, spacing1=3, spacing3=3)
    widget.tag_configure("quote", font=_font(fonts, "body"),
                         foreground=colors.get("muted", "#a89fc7"),
                         lmargin1=16, lmargin2=16)
    widget.tag_configure("bullet", font=_font(fonts, "body"),
                         lmargin1=10, lmargin2=30)
    widget.tag_configure("hr", font=_font(fonts, "small"),
                         foreground=colors.get("border", "#3a2d47"))
    widget.tag_configure("link", foreground="#7fd8e8", underline=True)
    widget.tag_bind("link", "<Enter>", lambda _e: widget.configure(cursor="hand2"))
    widget.tag_bind("link", "<Leave>", lambda _e: widget.configure(cursor="arrow"))
    widget._md_links = getattr(widget, "_md_links", {})

    lines = str(source or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    in_code = False
    code_lines: list[str] = []
    for raw in lines:
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                _insert_code(widget, "\n".join(code_lines))
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(raw)
            continue
        if not line.strip():
            widget.insert("end", "\n")
            continue
        low = line.strip().lower()
        if low in ("---", "***", "___"):
            widget.insert("end", "─" * 36 + "\n", ("muted", "hr"))
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            widget.insert("end", m.group(2).strip() + "\n", (f"h{level}",))
            continue
        if low.startswith(">"):
            _insert_inline(widget, line.strip()[1:].strip() + "\n", ("quote",))
            continue
        m = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        if m:
            _insert_inline(widget, "• " + m.group(2) + "\n", ("bullet",))
            continue
        m = re.match(r"^(\s*)(\d+[.)])\s+(.*)$", line)
        if m:
            _insert_inline(widget, f"{m.group(2)} {m.group(3)}\n", ("bullet",))
            continue
        _insert_inline(widget, line + "\n", ("body",))
    if in_code and code_lines:
        _insert_code(widget, "\n".join(code_lines))
    widget.configure(state="disabled")


def _insert_code(widget: tk.Text, text: str) -> None:
    widget.insert("end", text + "\n", ("codeblock",))


def _insert_inline(widget: tk.Text, text: str, base_tags: tuple) -> None:
    pos = 0
    for m in _INLINE.finditer(text):
        if m.start() > pos:
            widget.insert("end", text[pos:m.start()], base_tags)
        token = m.group(0)
        if token.startswith(("**", "__")) and token.endswith(("**", "__")):
            widget.insert("end", token[2:-2], base_tags + ("bold",))
        elif token.startswith("`") and token.endswith("`"):
            widget.insert("end", token[1:-1], base_tags + ("code",))
        elif token.startswith("[") and "](" in token:
            label, url = token[1:-1].split("](", 1)
            url = url.rsplit(")", 1)[0].strip()
            tag = f"link_{len(getattr(widget, '_md_links', {}))}"
            widget._md_links[tag] = url
            widget.insert("end", label, base_tags + ("link", tag))
            widget.tag_bind(tag, "<Button-1>", lambda _e, u=url: _open_url(u))
        elif token.startswith("*") or token.startswith("_"):
            widget.insert("end", token[1:-1], base_tags + ("italic",))
        else:
            widget.insert("end", token, base_tags)
        pos = m.end()
    if pos < len(text):
        widget.insert("end", text[pos:], base_tags)


def _open_url(url: str) -> None:
    try:
        webbrowser.open(url)
    except Exception:
        pass


def _open_link(_event=None) -> str:
    return "break"
