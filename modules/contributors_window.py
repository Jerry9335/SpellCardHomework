"""感谢同行 · 缘结之证小窗。

只读取 assets/contributors 的圆形头像副本，不碰「关于作者」的原始素材。
"""
from __future__ import annotations

import json
import os
import random
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk


def _manifest_path(assets_dir: str) -> str:
    return os.path.join(assets_dir, "contributors", "contributors.json")


def _load_manifest(assets_dir: str) -> dict:
    try:
        with open(_manifest_path(assets_dir), encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            data.setdefault("developers", [])
            data.setdefault("code", [])
            data.setdefault("supporters", [])
            return data
    except Exception:
        pass
    return {"developers": [], "code": [], "supporters": []}


class ContributorsWindow(tk.Toplevel):
    """非模态小感谢墙：开发者固定、代码贡献者单列、使用支持者随机。"""

    WIDTH = 1120

    def __init__(self, app, palette: dict, assets_dir: str):
        super().__init__(app.root)
        self.app = app
        self.C = palette
        self.assets_dir = assets_dir
        self.data = _load_manifest(assets_dir)
        self._photos: list = []
        self._closed = False

        self.title("缘结之证")
        self.configure(bg=self.C["bg"])
        self.transient(app.root)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())

        self._build()
        self.update_idletasks()
        h = max(460, self.winfo_reqheight() + 8)
        try:
            rx, ry = app.root.winfo_rootx(), app.root.winfo_rooty()
            rw = app.root.winfo_width()
            x = max(20, min(rx + max(40, (rw - self.WIDTH) // 2), self.winfo_screenwidth() - self.WIDTH - 20))
            y = max(20, ry + 70)
        except Exception:
            x, y = 120, 120
        self.geometry(f"{self.WIDTH}x{h}+{x}+{y}")
        try:
            self.lift()
            self.focus_set()
        except Exception:
            pass

    # ------------------------------------------------------------------ build
    def _label(self, parent, text: str, *, fg=None, bg=None, font=None,
               anchor="w", **kw) -> tk.Label:
        C = self.C
        return tk.Label(parent, text=text, fg=fg or C["text"], bg=bg or C["bg"],
                        font=font or (self.app.F_UI, 10), anchor=anchor, **kw)

    def _header(self) -> None:
        C = self.C
        head = tk.Frame(self, bg=C["bg"])
        head.pack(fill="x", padx=30, pady=(18, 0))
        title_box = tk.Frame(head, bg=C["bg"])
        title_box.pack(side="left", fill="x", expand=True)
        self._label(title_box, "缘结之证", fg=C["gold"],
                    font=(self.app.F_TITLE, 28, "bold")).pack(anchor="w")
        self._label(title_box, "感谢每一位把香火留在这里的人", fg=C["muted"],
                    font=(self.app.F_UI, 12)).pack(anchor="w", pady=(1, 0))

        thanks = (
            "这片境界不是一个人撑起来的。感谢 Shinichi、Fastrof、会哈气の祥 三位开发者，"
            "感谢代码贡献者，也感谢每一位真正使用、反馈、催促、陪伴的同行者。"
            "你们每一次启动、每一道题、每一条建议，都是让神社继续亮着的香火。"
        )
        self._label(self, thanks, fg=C["text"], font=(self.app.F_UI, 11),
                    wraplength=1040, justify="left").pack(
            fill="x", padx=30, pady=(11, 5))
        self._label(self, "谢谢你们真的把它用起来。", fg=C["gold"],
                    font=(self.app.F_UI, 14, "bold")).pack(
            fill="x", padx=30, pady=(0, 10))

    def _section(self, title: str, note: str) -> None:
        C = self.C
        row = tk.Frame(self, bg=C["bg"])
        row.pack(fill="x", padx=30, pady=(0, 4))
        self._label(row, title, fg=C["gold"],
                    font=(self.app.F_TITLE, 18, "bold")).pack(side="left")
        self._label(row, f"  （{note}）", fg=C["muted"],
                    font=(self.app.F_UI, 11)).pack(side="left", pady=(3, 0))

    def _separator(self) -> None:
        tk.Frame(self, bg=self.C["border"], height=1).pack(
            fill="x", padx=30, pady=(9, 8))

    def _avatar(self, filename: str, size: int):
        path = os.path.join(self.assets_dir, "contributors", filename)
        try:
            im = Image.open(path).convert("RGBA")
            im = im.resize((size, size), Image.LANCZOS)
            mask = Image.new("L", (size * 4, size * 4), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
            mask = mask.resize((size, size), Image.LANCZOS)
            im.putalpha(mask)
            photo = ImageTk.PhotoImage(im)
            self._photos.append(photo)
            return photo
        except Exception:
            return None

    def _developer_row(self) -> None:
        C = self.C
        devs = list(self.data.get("developers") or [])
        row = tk.Frame(self, bg=C["bg"])
        row.pack(fill="x", padx=34, pady=(0, 2))
        if not devs:
            self._label(row, "开发者资料未找到。", fg=C["muted"]).pack(anchor="w")
            return
        for i, dev in enumerate(devs):
            cell = tk.Frame(row, bg=C["bg"])
            cell.grid(row=0, column=i, sticky="n", padx=(0, 28))
            row.grid_columnconfigure(i, weight=1)
            photo = self._avatar(str(dev.get("avatar") or ""), 86)
            if photo is not None:
                tk.Label(cell, image=photo, bg=C["bg"], bd=0).pack()
            self._label(cell, str(dev.get("name") or ""), fg=C["text"],
                        font=(self.app.F_UI, 13, "bold")).pack(pady=(5, 0))
            self._label(cell, str(dev.get("role") or ""), fg=C["muted"],
                        font=(self.app.F_UI, 11)).pack()

    def _code_row(self) -> None:
        C = self.C
        code = list(self.data.get("code") or [])
        row = tk.Frame(self, bg=C["bg"])
        row.pack(fill="x", padx=34, pady=(0, 0), anchor="w")
        if not code:
            self._label(row, "代码贡献者资料未找到。", fg=C["muted"]).pack(anchor="w")
            return
        cell = tk.Frame(row, bg=C["bg"])
        cell.pack(side="left", anchor="w")
        photo = self._avatar(str(code[0].get("avatar") or ""), 86)
        if photo is not None:
            tk.Label(cell, image=photo, bg=C["bg"], bd=0).pack(anchor="w")

    def _supporter_grid(self) -> None:
        C = self.C
        people = list(self.data.get("supporters") or [])
        random.shuffle(people)
        grid = tk.Frame(self, bg=C["bg"])
        grid.pack(fill="x", padx=34, pady=(0, 4))
        for i, person in enumerate(people):
            r, c = divmod(i, 4)
            cell = tk.Frame(grid, bg=C["bg"])
            cell.grid(row=r, column=c, padx=(0, 24), pady=(0, 8))
            photo = self._avatar(str(person.get("avatar") or ""), 82)
            if photo is not None:
                tk.Label(cell, image=photo, bg=C["bg"], bd=0).pack()

    def _build(self) -> None:
        C = self.C
        self._header()
        self._section("境界构筑", "开发")
        self._developer_row()
        self._separator()
        self._section("符卡修补", "代码贡献")
        self._code_row()
        self._separator()
        self._section("神社访客", "使用支持 · 随机排列")
        self._supporter_grid()

    def _close(self) -> None:
        self._closed = True
        try:
            if getattr(self.app, "_contributors_window", None) is self:
                self.app._contributors_window = None
        except Exception:
            pass
        self.destroy()


def show(app, palette: dict, assets_dir: str) -> None:
    old = getattr(app, "_contributors_window", None)
    try:
        if old is not None and old.winfo_exists():
            old.lift()
            old.focus_set()
            return
    except Exception:
        app._contributors_window = None
    app._contributors_window = ContributorsWindow(app, palette, assets_dir)
