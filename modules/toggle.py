"""统一的勾选控件：选中画金色「√」，不再使用系统 Checkbutton 的「×」观感。"""
from __future__ import annotations

import tkinter as tk


class CheckToggle(tk.Frame):
    """可点击/空格切换的勾选行；外观在晨午宵主题下也保持一致。"""

    def __init__(self, master, text: str, variable, *, bg: str, fg: str,
                 muted: str, gold: str, accent: str, font_ui,
                 command=None, box: int = 18) -> None:
        super().__init__(master, bg=bg, bd=0, highlightthickness=0)
        self._var = variable
        self._bg = bg
        self._fg = fg
        self._muted = muted
        self._gold = gold
        self._accent = accent
        self._font_ui = font_ui
        self._command = command
        self._box = int(box)
        self.text = text
        self._checked = bool(variable.get())
        self._trace = variable.trace_add("write", self._on_var)
        self._cv = tk.Canvas(self, width=self._box, height=self._box, bg=bg,
                             bd=0, highlightthickness=0, cursor="hand2",
                             takefocus=1)
        self._cv.pack(side="left", pady=1)
        self._lbl = tk.Label(self, text=text, bg=bg, fg=fg,
                             font=(font_ui, 9), cursor="hand2", anchor="w")
        self._lbl.pack(side="left", padx=(6, 0))
        for w in (self, self._cv, self._lbl):
            w.bind("<Button-1>", self._toggle, add="+")
        self._cv.bind("<space>", self._toggle, add="+")
        self._cv.bind("<Return>", self._toggle, add="+")
        self._cv.bind("<FocusIn>", lambda _e: self._draw(focus=True), add="+")
        self._cv.bind("<FocusOut>", lambda _e: self._draw(focus=False), add="+")
        self._draw()

    def _on_var(self, *_a) -> None:
        self._checked = bool(self._var.get())
        self._draw()

    def _toggle(self, _ev=None) -> str:
        self._var.set(not bool(self._var.get()))
        if self._command is not None:
            try:
                self._command()
            except Exception:
                pass
        return "break"

    def invoke(self) -> None:
        self._toggle()

    def _draw(self, focus: bool = False) -> None:
        c = self._cv
        try:
            c.delete("all")
        except tk.TclError:
            return
        b = self._box
        if self._checked:
            fill, outline, mark = self._gold, self._gold, "#241226"
        else:
            fill, outline, mark = self._bg, (self._gold if focus else self._muted), ""
        c.create_rectangle(1, 1, b - 1, b - 1, fill=fill, outline=outline, width=1)
        if self._checked:
            c.create_text(b / 2, b / 2 - 1, text="√", fill=mark,
                          font=(self._font_ui, max(9, b - 6), "bold"))

    def set_colors(self, *, bg: str | None = None, fg: str | None = None,
                   muted: str | None = None, gold: str | None = None) -> None:
        if bg is not None:
            self._bg = bg
            self.configure(bg=bg)
            self._cv.configure(bg=bg)
            self._lbl.configure(bg=bg)
        if fg is not None:
            self._fg = fg
            self._lbl.configure(fg=fg)
        if muted is not None:
            self._muted = muted
        if gold is not None:
            self._gold = gold
        self._draw()

    def destroy(self) -> None:
        try:
            self._var.trace_remove("write", self._trace)
        except Exception:
            pass
        super().destroy()
