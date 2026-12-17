"""文文的号外房：检查整套新刊、取回、验封并交给安装助手。"""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Callable

from .. import updater
from ..config import save_config
from ..markdown_view import render_markdown
from ..paths import ICON_ICO
from ..version import APP_NAME, APP_VERSION, APP_VERSION_DISPLAY

if TYPE_CHECKING:
    from ..app import CodexApp


C_BG = "#0b0a12"
C_PANEL = "#17121d"
C_PANEL_2 = "#21182b"
C_GOLD = "#e8c37c"
C_TEXT = "#f2e6d8"
C_MUTED = "#b7a9a5"
C_BORDER = "#3f3044"


def _pick_font(master: tk.Misc, candidates: tuple[str, ...], fallback: str) -> str:
    try:
        families = set(tkfont.families(master))
    except tk.TclError:
        families = set()
    for name in candidates:
        if name in families:
            return name
    return fallback


def _fmt_size(value: int | float) -> str:
    n = max(0.0, float(value or 0))
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{n:.1f} GiB"


class UpdateWindow(tk.Toplevel):
    """手动检查 + 下载 + 安装；所有网络/下载工作都在后台线程执行。"""

    def __init__(
        self,
        parent: tk.Misc,
        app: "CodexApp",
        info: dict | None = None,
        on_close: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self._app = app
        self._on_close = on_close
        self._info: dict | None = dict(info) if info else None
        self._events: "queue.Queue[tuple]" = queue.Queue()
        self._checking = False
        self._downloading = False
        self._job: updater.UpdateDownloadJob | None = None
        self._downloaded = ""
        self._closing = False
        self._destroyed = False
        self._ui_font = _pick_font(
            self, ("Microsoft YaHei UI", "Microsoft YaHei", "SimSun"), "Microsoft YaHei"
        )
        self._title_font = _pick_font(
            self, ("STZhongsong", "华文中宋", "Microsoft YaHei UI", "Microsoft YaHei"), "Microsoft YaHei"
        )
        self.withdraw()
        self.title(f"文文的号外 · {APP_NAME}")
        self.configure(bg=C_BG)
        try:
            self.iconbitmap(default=str(ICON_ICO))
        except tk.TclError:
            pass
        self.resizable(False, False)
        if bool(parent.winfo_viewable()):
            try:
                self.transient(parent.winfo_toplevel())
            except tk.TclError:
                pass
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._request_close)
        self._center()
        self.deiconify()
        try:
            self.lift()
            self.focus_set()
        except tk.TclError:
            pass
        self.after(100, self._poll)
        if self._info is None:
            self.after(150, self._start_check)
        else:
            self._apply_info(self._info)

    # ---------------------------------------------------------------- chrome
    def _center(self) -> None:
        width, height = 780, 650
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build(self) -> None:
        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=26, pady=(20, 6))
        tk.Label(
            head, text="文文的号外", bg=C_BG, fg=C_GOLD,
            font=(self._title_font, 23, "bold"), anchor="w",
        ).pack(side="left")
        tk.Label(
            head, text=f"符卡 Codex {APP_VERSION_DISPLAY} · 统一更新：一次搬回整套新刊",
            bg=C_BG, fg=C_MUTED, font=(self._ui_font, 9), anchor="w",
        ).pack(side="left", padx=(14, 0), pady=(7, 0))
        tk.Frame(self, bg=C_BORDER, height=1).pack(fill="x", padx=26)
        body = tk.Frame(self, bg=C_BG)
        body.pack(fill="both", expand=True, padx=26, pady=(14, 10))

        self._version_label = tk.Label(
            body, text="", bg=C_BG, fg=C_TEXT,
            font=(self._ui_font, 12, "bold"), anchor="w",
        )
        self._version_label.pack(fill="x")
        self._meta_label = tk.Label(
            body, text="", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9), anchor="w", justify="left",
        )
        self._meta_label.pack(fill="x", pady=(4, 0))
        self._components_label = tk.Label(
            body, text=self._component_text(), bg=C_BG, fg="#8d8185",
            font=(self._ui_font, 9), anchor="w", justify="left",
        )
        self._components_label.pack(fill="x", pady=(4, 12))

        notes_box = tk.Frame(
            body, bg=C_PANEL, highlightbackground=C_BORDER, highlightthickness=1
        )
        notes_box.pack(fill="both", expand=True)
        tk.Label(
            notes_box, text="号外正文 · 更新内容", bg=C_PANEL, fg=C_GOLD,
            font=(self._ui_font, 10, "bold"), anchor="w",
        ).pack(fill="x", padx=14, pady=(10, 4))
        self._notes = tk.Text(
            notes_box, height=10, wrap="word", bg=C_PANEL, fg=C_TEXT,
            insertbackground=C_GOLD, relief="flat", bd=0,
            font=(self._ui_font, 10), padx=14, pady=4,
            state="disabled",
        )
        notes_scroll = tk.Scrollbar(
            notes_box, orient="vertical", command=self._notes.yview,
            bg=C_PANEL_2, troughcolor=C_PANEL, bd=0,
            activebackground=C_BORDER, highlightthickness=0,
        )
        self._notes.configure(yscrollcommand=notes_scroll.set)
        self._notes.pack(side="left", fill="both", expand=True, padx=(0, 0))
        notes_scroll.pack(side="right", fill="y")

        self._status = tk.Label(
            body, text="文文：墨迹未干，号外房已经点灯。", bg=C_BG, fg=C_MUTED,
            font=(self._ui_font, 9), anchor="w", justify="left",
        )
        self._status.pack(fill="x", pady=(10, 4))
        self._progress = ttk.Progressbar(
            body, orient="horizontal", mode="determinate", maximum=100,
        )
        self._progress.pack(fill="x", pady=(0, 12))

        self._update_fields(0, 0)

        foot = tk.Frame(self, bg=C_BG)
        foot.pack(fill="x", padx=26, pady=(0, 18))
        self._check_btn = tk.Button(
            foot, text="请文文打听（检查更新）", command=self._start_check,
            bg=C_PANEL_2, fg=C_TEXT, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2", font=(self._ui_font, 10),
        )
        self._check_btn.pack(side="left")
        self._release_btn = tk.Button(
            foot, text="去人间之里看原榜（发布页）", command=self._open_release, state="disabled",
            bg=C_PANEL_2, fg=C_TEXT, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2", font=(self._ui_font, 10),
        )
        self._release_btn.pack(side="left", padx=(10, 0))
        self._download_btn = tk.Button(
            foot, text="取回新刊并更新", command=self._download_or_install, state="disabled",
            bg=C_GOLD, fg="#2a1d13", activebackground="#ffe3a1",
            activeforeground="#1a120d", relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2", font=(self._ui_font, 10, "bold"),
        )
        self._download_btn.pack(side="right")
        tk.Button(
            foot, text="合上号外", command=self._request_close,
            bg=C_PANEL_2, fg=C_MUTED, activebackground="#3a2a1f",
            activeforeground=C_GOLD, relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2", font=(self._ui_font, 10),
        ).pack(side="right", padx=(0, 10))

    # ------------------------------------------------------------- data view
    def _component_text(self) -> str:
        # 更新窗口只展示整套 Codex 的刊号；两册书的内部版本号不在这里露出。
        return f"当前刊号：符卡 Codex {APP_VERSION_DISPLAY}"

    def _set_notes(self, text: str) -> None:
        render_markdown(
            self._notes, text.strip() or "（这一期号外没有另附卷首语）",
            colors={
                "bg": C_PANEL, "text": C_TEXT, "gold": C_GOLD, "muted": C_MUTED,
                "border": C_BORDER, "panel2": C_PANEL_2, "link": "#7fd8e8",
            },
            fonts={"zh": "SimSun", "latin": "Times New Roman"},
            base_size=10,
        )

    def _update_fields(self, done: int, total: int) -> None:
        self._progress.configure(value=(done / total * 100.0) if total else 0)
        if total:
            self._progress.configure(maximum=100)

    def _apply_info(self, info: dict) -> None:
        self._info = info
        version = str(info.get("version") or "").strip()
        newer = updater.is_newer(version, APP_VERSION)
        source = str(info.get("source") or "")
        date = str(info.get("date") or "")
        self._version_label.configure(
            text=(
                f"文文：新号外已经印好了！v{version}" if newer
                else f"文文：今天的号外翻遍了，{APP_VERSION_DISPLAY} 仍是最新一期。"
            ),
            fg=C_GOLD if newer else C_TEXT,
        )
        meta = []
        if version:
            meta.append(f"最新刊号 v{version}")
        if date:
            meta.append(f"出刊日 {date}")
        if source:
            meta.append(f"报信路线 {source}")
        min_codex = str(info.get("min_codex") or "").strip()
        if min_codex:
            meta.append(f"最低 Codex {min_codex}")
        self._meta_label.configure(text=" · ".join(meta) or " ")
        self._components_label.configure(text=self._component_text())
        self._set_notes(str(info.get("notes") or ""))
        self._release_btn.configure(
            state="normal" if info.get("url") else "disabled"
        )
        if not newer:
            self._status.configure(text="文文：没有更新的号外，书架已经是最新的一期。", fg=C_MUTED)
            self._download_btn.configure(state="disabled", text="取回新刊并更新")
            return
        if not info.get("installable"):
            self._status.configure(
                text="文文：这期号外缺少取件路引或封缄（安装包地址 / SHA256），暂不能自动搬回；请先去原榜看看。",
                fg="#f2a65a",
            )
            self._download_btn.configure(state="disabled", text="取回新刊并更新")
            return
        self._status.configure(
            text=(f"文文：新刊约 {_fmt_size(info.get('size') or 0)}，会派最多 "
                  f"{self._app.update_max_threads()} 位式神同时搬书"
                  "（服务器不支持 Range 时只派 1 位）。搬回后先验 SHA256 封缄，"
                  "再合上 Codex 与两册书，请文文装机。"),
            fg=C_MUTED,
        )
        self._download_btn.configure(state="normal", text="取回新刊并更新")

    # ---------------------------------------------------------------- check
    def _start_check(self) -> None:
        if self._checking or self._downloading or self._closing:
            return
        self._checking = True
        self._downloaded = ""
        self._check_btn.configure(state="disabled")
        self._download_btn.configure(state="disabled")
        self._release_btn.configure(state="disabled")
        self._status.configure(text="文文：这就提着灯笼去人间之里，打听有没有新刊……（检查更新）", fg=C_MUTED)
        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self) -> None:
        try:
            info = updater.check(self._app.config, timeout=10.0)
        except Exception as exc:
            self._events.put(("check_error", str(exc)))
        else:
            self._events.put(("check_ok", info))

    # --------------------------------------------------------------- download
    def _download_or_install(self) -> None:
        if self._downloading:
            return
        if self._downloaded:
            if self._app.install_update(self._downloaded):
                self._closing = True
            return
        info = self._info
        if not info or not info.get("installable"):
            return
        dest = updater.installer_path(info)
        self._job = updater.UpdateDownloadJob(
            str(info.get("installer_url") or ""), dest, str(info.get("sha256") or ""),
            max_threads=self._app.update_max_threads(),
        )
        self._downloading = True
        self._check_btn.configure(state="disabled")
        self._release_btn.configure(state="disabled")
        self._download_btn.configure(state="disabled", text="式神搬书中…")
        self._status.configure(
            text=f"文文：式神搬运队出发了！最多 {self._job.max_workers} 位同时搬书（服务器不支持 Range 时只派 1 位）……",
            fg=C_MUTED,
        )
        self._progress.configure(value=0)
        self._job.start()

    def _poll(self) -> None:
        if self._closing or self._destroyed:
            return
        try:
            while True:
                event = self._events.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        job = self._job
        if job is not None:
            while True:
                try:
                    event = job.events.get_nowait()
                except queue.Empty:
                    break
                self._handle_download(event)
        try:
            self.after(120, self._poll)
        except tk.TclError:
            pass

    def _handle_event(self, event: tuple) -> None:
        kind = event[0] if event else ""
        if kind == "check_ok":
            self._checking = False
            self._check_btn.configure(state="normal")
            info = event[1]
            section = self._app.config.setdefault("update", {})
            section["last_check"] = int(time.time())
            section["last_version"] = str(info.get("version") or "")
            section["last_source"] = str(info.get("source") or "")
            notes = str(info.get("notes") or "").strip()
            if notes:
                section["pending_notes_version"] = str(info.get("version") or "")
                section["pending_notes"] = notes
            try:
                save_config(self._app.config)
            except Exception:
                pass
            self._apply_info(info)
        elif kind == "check_error":
            self._checking = False
            self._check_btn.configure(state="normal")
            self._status.configure(text=f"文文：报信的路被结界挡住了——{event[1]}", fg="#ff8080")
            self._download_btn.configure(state="disabled")

    def _handle_download(self, event: dict) -> None:
        kind = str(event.get("type") or "")
        if kind == "progress":
            done = int(event.get("done") or 0)
            total = int(event.get("total") or 0)
            self._update_fields(done, total)
            if total:
                percent = min(100, int(done / total * 100))
                threads = int(event.get("threads") or 0)
                thread_text = f" · {threads} 位式神" if threads else ""
                self._status.configure(
                    text=f"文文：式神们正在搬新刊…… {percent}% · {_fmt_size(done)} / {_fmt_size(total)}{thread_text}",
                    fg=C_MUTED,
                )
        elif kind == "done":
            self._downloading = False
            self._job = None
            self._downloaded = str(event.get("path") or "")
            self._progress.configure(value=100)
            self._status.configure(
                text="文文：新刊已搬回，封缄完好通过校验；可以合上 Codex 与两册书，请文文装机了。", fg="#8fd3a8"
            )
            self._download_btn.configure(state="normal", text="封好行李，退出并安装")
            self._check_btn.configure(state="normal")
            self._release_btn.configure(state="normal" if self._info and self._info.get("url") else "disabled")
        elif kind == "error":
            self._downloading = False
            self._job = None
            self._status.configure(text=f"文文：搬运途中出了岔子——{event.get('message') or event.get('code')}", fg="#ff8080")
            self._download_btn.configure(state="normal", text="再跑一趟（重新下载）")
            self._check_btn.configure(state="normal")
            self._release_btn.configure(state="normal" if self._info and self._info.get("url") else "disabled")
        elif kind == "canceled":
            self._downloading = False
            self._job = None
            self._status.configure(text="文文：先不搬了，新刊还寄在人间之里。", fg=C_MUTED)
            self._download_btn.configure(state="normal", text="取回新刊并更新")
            self._check_btn.configure(state="normal")

    # ---------------------------------------------------------------- other
    def _open_release(self) -> None:
        if not self._info:
            return
        url = str(self._info.get("url") or "")
        if url:
            try:
                webbrowser.open(url)
            except Exception:
                pass

    def _request_close(self) -> None:
        if self._closing:
            return
        if self._downloading:
            if not messagebox.askyesno(
                "先把号外合上？",
                "式神还在搬新刊，现在合上号外会让搬了一半的行囊放下（取消下载）。\n\n文文问你：真要合上吗？",
                parent=self,
            ):
                return
            if self._job is not None:
                self._job.cancel()
        self._closing = True
        self.destroy()

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        if self._job is not None:
            self._job.cancel()
            self._job = None
        try:
            super().destroy()
        except tk.TclError:
            pass
        if self._on_close is not None:
            callback = self._on_close
            self._on_close = None
            try:
                callback()
            except Exception:
                pass
