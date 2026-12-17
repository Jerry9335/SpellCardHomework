"""退治进度条：总进度 + 子进度、实时百分比、图例、平滑推进与终止态配色。"""
from __future__ import annotations

import math
import time
import tkinter as tk

from modules import auto_progress

SEG_COLORS = {
    "correct": "#8fd3a8",
    "incorrect": "#e77a86",
    "partial": "#e7b96a",
    "blocked": "#8d94a8",
    "current": "#f1c75b",
    "remaining": "#241d30",
}
TRACK = "#2e2542"
TEXT_DARK = "#0c0912"
VIDEO_COLOR = "#72b6ff"


def _hex_rgb(value: str):
    value = (value or "#000000").lstrip("#")
    if len(value) != 6:
        value = "000000"
    return [int(value[i:i + 2], 16) for i in (0, 2, 4)]


def _rgb_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in rgb)


class ProgressStrip(tk.Frame):
    """两条进度条 + 实时百分比 + 颜色图例；只在全自动期间显示。"""

    def __init__(self, master, colors, font_ui, on_stop=None, on_close=None,
                 on_resize=None, on_mini=None):
        super().__init__(master, bg=colors["bg"])
        self.C = colors
        self.F = font_ui
        self.on_stop = on_stop
        self.on_close = on_close
        self.on_resize = on_resize
        self.on_mini = on_mini
        self._snap = None
        self._first = True
        self._detail_open = False
        self._anim_job = None
        self._shown = {k: 0.0 for k in SEG_COLORS}
        self._target = dict(self._shown)
        self._sub_shown = 0.0
        self._sub_target = 0.0
        self._video_shown = 0.0
        self._video_target = 0.0
        self._video_visible = False
        self._last_qno = None
        self._state_rgb = _hex_rgb(auto_progress.STATE_COLORS["running"])
        self._state_target = list(self._state_rgb)
        self._build()

    # ---------------------------------------------------------------- 布局
    def _build(self) -> None:
        C, F = self.C, self.F
        card = tk.Frame(self, bg=C["panel"], highlightbackground=C["border"],
                        highlightthickness=1, bd=0)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=C["panel"])
        inner.pack(fill="x", padx=14, pady=(8, 6))

        inner.grid_columnconfigure(0, weight=1)
        self._inner = inner

        left = tk.Frame(inner, bg=C["panel"])
        left.grid(row=0, column=0, sticky="nsew")
        right = tk.Frame(inner, bg=C["panel"])
        right.grid(row=0, column=1, sticky="nw", padx=(14, 0))
        self._left = left
        self._right = right
        inner.grid_columnconfigure(1, minsize=360)

        head1 = tk.Frame(left, bg=C["panel"])
        head1.pack(fill="x")
        self.total_lbl = tk.Label(head1, text="本套作业 —", bg=C["panel"],
                                  fg=C["muted"], font=(F, 10), anchor="w")
        self.total_lbl.pack(side="left")
        self.total_pct = tk.Label(head1, text="—%", bg=C["panel"], fg=C["gold"],
                                  font=(F, 12, "bold"), anchor="e")
        self.total_pct.pack(side="right", padx=(0, 18))

        self.total_cv = tk.Canvas(left, height=16, bg=C["panel"],
                                  highlightthickness=0, bd=0)
        self.total_cv.pack(fill="x", pady=(3, 0))
        self.total_cv.bind("<Configure>", lambda _e: self._draw())

        head2 = tk.Frame(left, bg=C["panel"])
        head2.pack(fill="x", pady=(7, 0))
        self.sub_lbl = tk.Label(head2, text="当前题 —", bg=C["panel"],
                                fg=C["muted"], font=(F, 9), anchor="w")
        self.sub_lbl.pack(side="left")
        self.timing_lbl = tk.Label(head2, text="", bg=C["panel"],
                                   fg=C["muted"], font=(F, 9), anchor="e")
        self.timing_lbl.pack(side="right")

        self.sub_cv = tk.Canvas(left, height=10, bg=C["panel"],
                                highlightthickness=0, bd=0)
        self.sub_cv.pack(fill="x", pady=(3, 0))
        self.sub_cv.bind("<Configure>", lambda _e: self._draw())

        self.video_head = tk.Frame(left, bg=C["panel"])
        self.video_lbl = tk.Label(self.video_head, text="视频进度 —", bg=C["panel"],
                                  fg=C["muted"], font=(F, 9), anchor="w")
        self.video_lbl.pack(side="left")
        self.video_pct = tk.Label(self.video_head, text="", bg=C["panel"],
                                  fg=C["muted"], font=(F, 9), anchor="e")
        self.video_pct.pack(side="right")
        self.video_cv = tk.Canvas(left, height=10, bg=C["panel"],
                                  highlightthickness=0, bd=0)
        self.video_cv.bind("<Configure>", lambda _e: self._draw())

        # 右侧：当前状态 + 两组图例
        state_row = tk.Frame(right, bg=C["panel"])
        state_row.pack(fill="x")
        self.state_cv = tk.Canvas(state_row, width=12, height=12, bg=C["panel"],
                                  highlightthickness=0, bd=0)
        self.state_cv.pack(side="left")
        self.state_lbl = tk.Label(state_row, text="待命", bg=C["panel"],
                                  fg=C["gold"], font=(F, 10, "bold"), anchor="w")
        self.state_lbl.pack(side="left", padx=(5, 0))

        grid = tk.Frame(right, bg=C["panel"])
        grid.pack(fill="x", pady=(5, 0))
        self._chips = {}
        defs = (("correct", "对"), ("incorrect", "错"), ("partial", "部分对"),
                ("blocked", "待人工"), ("current", "进行中"), ("remaining", "未做"))
        for i, (key, label) in enumerate(defs):
            row, col = divmod(i, 3)
            cell = tk.Frame(grid, bg=C["panel"])
            cell.grid(row=row, column=col, sticky="w", padx=(0, 12), pady=1)
            cv = tk.Canvas(cell, width=8, height=8, bg=C["panel"],
                           highlightthickness=0, bd=0)
            cv.pack(side="left")
            lbl = tk.Label(cell, text=f"{label} 0", bg=C["panel"], fg=C["muted"],
                           font=(F, 9), anchor="w")
            lbl.pack(side="left", padx=(4, 0))
            self._chips[key] = (cv, lbl, label)

        # 底部：阶段说明 + 按钮
        bottom = tk.Frame(inner, bg=C["panel"])
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.detail_lbl = tk.Label(bottom, text="", bg=C["panel"], fg=C["muted"],
                                   font=(F, 9), anchor="w")
        self.detail_lbl.pack(side="left", fill="x", expand=True)
        self.close_btn = self._small_btn(bottom, "×", self._on_close)
        self.close_btn.pack(side="right", padx=(6, 0))
        self.detail_btn = self._small_btn(bottom, "详情 ▸", self._toggle_detail)
        self.detail_btn.pack(side="right", padx=(6, 0))
        self.mini_btn = self._small_btn(bottom, "悬浮", self._on_mini)
        self.mini_btn.pack(side="right", padx=(6, 0))
        self.stop_btn = self._small_btn(bottom, "■ 停止", self._on_stop, accent=True)
        self.stop_btn.pack(side="right")

        self._detail_frame = tk.Frame(inner, bg=C["panel"])
        self._detail_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        self._detail_text = tk.Label(self._detail_frame, text="", bg=C["panel"],
                                     fg=C["muted"], font=(F, 9), justify="left",
                                     anchor="w", wraplength=1100)
        self._detail_text.pack(fill="x", padx=(2, 0), pady=(4, 2))
        self._detail_frame.grid_remove()
        self._narrow = False
        self.bind("<Configure>", self._on_configure, add="+")

    def _on_configure(self, ev=None) -> None:
        if ev is not None and getattr(ev, "widget", None) is not self:
            return
        self._apply_responsive(self.winfo_width() < 1100)

    def _apply_responsive(self, narrow: bool) -> None:
        if narrow == self._narrow:
            return
        self._narrow = bool(narrow)
        if narrow:
            self._inner.grid_columnconfigure(1, minsize=0)
            self._right.grid_configure(row=2, column=0, columnspan=2, sticky="w",
                                       padx=0, pady=(4, 0))
            self._detail_frame.grid_configure(row=3, column=0, columnspan=2)
        else:
            self._inner.grid_columnconfigure(1, minsize=360)
            self._right.grid_configure(row=0, column=1, columnspan=1, sticky="nw",
                                       padx=(14, 0), pady=0)
            self._detail_frame.grid_configure(row=2, column=0, columnspan=2)
        if self.on_resize:
            try:
                self.on_resize()
            except Exception:
                pass

    def _small_btn(self, parent, text, command, accent=False):
        C, F = self.C, self.F
        btn = tk.Label(parent, text=text, bg=(C["accent_dark"] if accent else C["panel2"]),
                       fg=("#ffffff" if accent else C["muted"]),
                       font=(F, 9), padx=8, pady=2, cursor="hand2")
        btn.bind("<Button-1>", lambda _e: command() if command else None)
        return btn

    # ---------------------------------------------------------------- 对外
    def show(self) -> None:
        if not self.winfo_manager():
            self.pack(fill="x", padx=0, pady=(2, 6))

    def hide(self) -> None:
        if self.winfo_manager():
            self.pack_forget()

    def update_snapshot(self, snap: dict) -> None:
        if not snap:
            return
        self._snap = snap
        seg = snap.get("segments") or {}
        self._target = {k: float(seg.get(k, 0.0) or 0.0) for k in SEG_COLORS}
        part_total = int(snap.get("part_total") or 0)
        self._sub_target = (float(snap.get("part_done") or 0) / part_total
                            if part_total > 0 else 0.0)
        cx = snap.get("cx") or {}
        self._video_visible = snap.get("mode") == "chaoxing"
        if self._video_visible:
            dur = float(cx.get("video_duration") or 0.0)
            cur = float(cx.get("video_current") or 0.0)
            if dur > 0:
                pct = min(1.0, max(0.0, cur / dur))
            else:
                pct = min(1.0, max(0.0, float(cx.get("video_pct") or 0.0) / 100.0))
            self._video_target = pct
        else:
            self._video_target = 0.0
        self._sync_video_widgets()
        qno = int(snap.get("qno") or 0)
        if qno != self._last_qno:
            # 换题时子条直接落位，不从上一题的高位往回缩。
            self._last_qno = qno
            self._sub_shown = self._sub_target
            self._shown["current"] = self._target.get("current", 0.0)
        role = str(snap.get("state_role") or "running")
        stuck = int(snap.get("stuck") or 0)
        if not snap.get("finished") and stuck:
            role = "error" if stuck >= 2 else "stuck"
        self._state_target = _hex_rgb(auto_progress.STATE_COLORS.get(role, "#f1c75b"))
        if self._first:
            self._first = False
            self._shown = dict(self._target)
            self._sub_shown = self._sub_target
            self._video_shown = self._video_target
            self._state_rgb = list(self._state_target)
        self._update_texts()
        self._draw()
        if self._anim_job is None:
            self._anim_job = self.after(16, self._animate)

    def _sync_video_widgets(self) -> None:
        try:
            if self._video_visible:
                if not self.video_head.winfo_manager():
                    self.video_head.pack(fill="x", pady=(7, 0), after=self.sub_cv)
                if not self.video_cv.winfo_manager():
                    self.video_cv.pack(fill="x", pady=(3, 0), after=self.video_head)
            else:
                if self.video_head.winfo_manager():
                    self.video_head.pack_forget()
                if self.video_cv.winfo_manager():
                    self.video_cv.pack_forget()
        except Exception:
            pass

    # ---------------------------------------------------------------- 文案
    def _update_texts(self) -> None:
        snap = self._snap or {}
        C, F = self.C, self.F
        total = int(snap.get("q_total") or 0)
        resuming = " · 核对中" if snap.get("resumed") else ""
        if snap.get("unknown_total") or total <= 0:
            self.total_lbl.configure(text="本套作业 · 读取题数中…" + resuming)
        else:
            self.total_lbl.configure(
                text=f"本套作业  {int(snap.get('processed') or 0)}/{total}"
                     f"   对 {snap.get('correct', 0)} · 错 {snap.get('incorrect', 0)}"
                     f" · 待人工 {snap.get('blocked', 0)}" + resuming)
        role = str(snap.get("state_role") or "running")
        stuck = int(snap.get("stuck") or 0)
        if not snap.get("finished") and stuck:
            role = "error" if stuck >= 2 else "stuck"
        state_fg = auto_progress.STATE_COLORS.get(role, C["gold"])
        self.total_pct.configure(fg=state_fg)
        self.state_lbl.configure(text=str(snap.get("status_label") or "● 待命"),
                                 fg=state_fg)

        qno = int(snap.get("qno") or 0)
        qtext = f"Q{qno}" if qno > 0 else "—"
        part_total = int(snap.get("part_total") or 0)
        if qno <= 0:
            self.sub_lbl.configure(text="当前题 — · 等待读题")
        elif part_total > 1:
            self.sub_lbl.configure(
                text=f"当前题 {qtext} · Part {int(snap.get('part_cur', 0))}"
                     f"/{part_total} · 已完成 {int(snap.get('part_done') or 0)} 问")
        else:
            self.sub_lbl.configure(text=f"当前题 {qtext} · 单问 · 无子进度")

        running = bool(snap.get("running"))
        if running:
            self.timing_lbl.configure(
                text=f"{snap.get('stage_label', '')} {int(snap.get('stage_elapsed') or 0)}s"
                     f" · 本题 {int(snap.get('question_elapsed') or 0)}s"
                     f" · 总 {auto_progress.fmt_duration(snap.get('elapsed') or 0)}")
            detail = str(snap.get("stage_detail") or "")
            label = str(snap.get("stage_label") or "")
            if not detail:
                detail = label
            elif label and label not in detail:
                detail = f"{label} · {detail}"
            if snap.get("stuck") == 1:
                detail += f" · 已 {int(snap.get('stage_elapsed') or 0)}s 无进展"
            elif snap.get("stuck") == 2:
                detail += f" · 疑似卡住 {int(snap.get('stage_elapsed') or 0)}s"
            self.detail_lbl.configure(text=detail, fg=state_fg if snap.get("stuck") else C["muted"])
        else:
            self.timing_lbl.configure(
                text=f"总 {auto_progress.fmt_duration(snap.get('elapsed') or 0)}")
            self.detail_lbl.configure(
                text=str(snap.get("status_detail") or ""), fg=state_fg)

        finished = bool(snap.get("finished"))
        stopping = snap.get("status_key") == "stopping"
        self.stop_btn.configure(
            bg=(C["accent_dark"] if running else C["panel2"]),
            fg=("#ffffff" if running else C["muted"]),
            text=("… 停止中" if stopping else ("■ 停止" if running else "■ 已停")))
        self.close_btn.configure(fg=(C["muted"] if finished else C["border"]))
        self.detail_btn.configure(text=("详情 ▾" if self._detail_open else "详情 ▸"))

        counts = {
            "correct": snap.get("correct", 0),
            "incorrect": snap.get("incorrect", 0),
            "partial": snap.get("partial", 0),
            "blocked": snap.get("blocked", 0),
            "current": (f"Q{snap.get('qno', 0)}" if running and int(snap.get('qno') or 0) > 0 else "—"),
            "remaining": (snap.get("remaining", 0) if not finished else
                          f"{snap.get('remaining', 0)} 未完成"),
        }
        for key, (cv, lbl, base) in self._chips.items():
            if key == "current":
                text, active = f"进行中 {counts['current']}", running
            elif key == "remaining":
                n = snap.get("remaining", 0)
                text, active = (f"未完成 {n}" if finished else f"未做 {n}"), bool(n)
            else:
                n = counts.get(key, 0)
                text, active = f"{base} {n}", bool(n)
            lbl.configure(text=text, fg=(C["muted"] if active else "#7a7196"))
            self._draw_chip(cv, key, finished)
        if snap.get("mode") == "chaoxing":
            self._update_chaoxing_texts()
        if self._detail_open:
            self._update_detail()

    def _update_chaoxing_texts(self) -> None:
        snap = self._snap or {}
        cx = snap.get("cx") or {}
        C = self.C
        total = int(cx.get("task_total") or 0)
        done = int(cx.get("task_done") or 0)
        failed = int(cx.get("task_failed") or 0)
        blocked = int(cx.get("blocked") or 0)
        chapters = int(cx.get("chapters_done") or 0)
        chapter_id = str(cx.get("chapter_id") or "")
        if total > 0:
            text = f"超星章节  {done}/{total} 任务点完成"
            if chapter_id:
                text += f" · {chapter_id}"
            text += f" · 已完成章节 {chapters}"
        else:
            text = "超星章节 · 识别任务点中…"
        self.total_lbl.configure(text=text)
        qtot = int(cx.get("question_total") or 0)
        qdone = int(cx.get("question_done") or 0)
        qcur = int(cx.get("question_current") or 0)
        if snap.get("question_archived"):
            # 任务点已确认完成但本轮没有重新作答：这是上一轮已提交的结果，
            # 子条应画满并明确标注，而不是空条写“等待题目任务”。
            sub = "题目进度 · 已提交完成（上一轮）"
        elif qtot > 0:
            sub = f"题目进度  {qdone}/{qtot}"
            if qdone >= qtot:
                sub += " · 已全部完成"
            elif qcur > 0:
                sub += f" · 当前第 {qcur} 题"
        else:
            sub = "题目进度 — · 等待题目任务"
        self.sub_lbl.configure(text=sub)
        dur = float(cx.get("video_duration") or 0.0)
        cur = float(cx.get("video_current") or 0.0)
        vstate = str(cx.get("video_state") or "")
        if dur > 0:
            pct = int(min(100, max(0, cur * 100.0 / dur)))
            text = f"视频进度  {auto_progress.fmt_duration(cur)} / {auto_progress.fmt_duration(dur)}"
            if vstate:
                text += f" · {vstate}"
            self.video_lbl.configure(text=text)
            self.video_pct.configure(text=f"{pct}%")
        else:
            self.video_lbl.configure(
                text="视频进度 — · 等待视频加载" + (f" · {vstate}" if vstate else "")
            )
            self.video_pct.configure(text="")
        self.timing_lbl.configure(
            text=f"已运行 {auto_progress.fmt_duration(snap.get('elapsed') or 0)}"
        )
        remaining = max(0, int(snap.get("remaining") or 0))
        chip_texts = {
            "correct": f"已完成 {done}",
            "incorrect": f"失败 {failed}",
            "partial": f"完成章节 {chapters}",
            "blocked": f"待人工 {blocked}",
            "current": f"当前 {cx.get('task_current_name') or '—'}",
            "remaining": f"未完成 {remaining}",
        }
        active_map = {
            "correct": done > 0, "incorrect": failed > 0,
            "partial": chapters > 0, "blocked": blocked > 0,
            "current": bool(cx.get("task_current_name")),
            "remaining": remaining > 0,
        }
        for key, (_cv, lbl, _base) in self._chips.items():
            lbl.configure(
                text=chip_texts.get(key, ""),
                fg=(C["muted"] if active_map.get(key) else "#7a7196"),
            )

    def _draw_chip(self, cv, key, finished) -> None:
        C = self.C
        cv.delete("all")
        color = SEG_COLORS.get(key, C["muted"])
        if key == "remaining" and finished:
            self._hatch(cv, 1, 1, 7, 7, auto_progress.STATE_COLORS.get(
                (self._snap or {}).get("state_role", "stopped"), C["muted"]), step=3)
            return
        cv.create_oval(1, 1, 7, 7, fill=color, outline="")

    # ---------------------------------------------------------------- 动画
    def _animate(self) -> None:
        self._anim_job = None
        if self._snap is None:
            return
        moving = False
        for key in self._shown:
            diff = self._target[key] - self._shown[key]
            if abs(diff) > 0.0008:
                self._shown[key] += diff * 0.22
                moving = True
            else:
                self._shown[key] = self._target[key]
        diff = self._sub_target - self._sub_shown
        if abs(diff) > 0.001:
            self._sub_shown += diff * 0.22
            moving = True
        else:
            self._sub_shown = self._sub_target
        diff = self._video_target - self._video_shown
        if abs(diff) > 0.0008:
            self._video_shown += diff * 0.22
            moving = True
        else:
            self._video_shown = self._video_target
        for i in range(3):
            diff = self._state_target[i] - self._state_rgb[i]
            if abs(diff) > 0.5:
                self._state_rgb[i] += diff * 0.2
                moving = True
            else:
                self._state_rgb[i] = self._state_target[i]
        self._draw()
        indeterminate = bool(self._snap and self._snap.get("unknown_total")
                             and self._snap.get("running"))
        if moving or indeterminate:
            self._anim_job = self.after(16 if moving else 33, self._animate)

    # ---------------------------------------------------------------- 绘制
    def _draw(self) -> None:
        if self._snap is None:
            return
        self._draw_total()
        self._draw_sub()
        if self._video_visible:
            self._draw_video()
        self._draw_state()
        snap = self._snap
        total = int(snap.get("q_total") or 0)
        if snap.get("mode") == "chaoxing":
            pct_text = str(snap.get("overall_pct_text") or snap.get("total_pct_text") or "—%")
            self.total_pct.configure(
                text=(f"总进度 {pct_text}" if pct_text not in ("", "—%") else "总进度 —")
            )
        elif total > 0:
            done = self._shown["correct"] + self._shown["incorrect"] \
                + self._shown["partial"] + self._shown["blocked"]
            pct = 100 if done >= 1.0 else int(done * 100)
            self.total_pct.configure(text=f"已处理 {pct}%")
        else:
            self.total_pct.configure(text="—%")
        qno_draw = int(snap.get("qno") or 0)
        qtext_draw = f"Q{qno_draw}" if qno_draw > 0 else "—"
        part_total = int(snap.get("part_total") or 0)
        if snap.get("mode") == "chaoxing":
            self._update_chaoxing_texts()
        elif part_total > 1:
            self.sub_lbl.configure(
                text=f"当前题 {qtext_draw} · Part {int(snap.get('part_cur', 0))}"
                     f"/{part_total} · 已完成 {int(snap.get('part_done') or 0)} 问"
                     f" · {int(self._sub_shown * 100)}%")

    def _draw_total(self) -> None:
        c = self.total_cv
        w = c.winfo_width()
        h = 16
        if w < 12:
            return
        c.delete("all")
        outline = (_rgb_hex(self._state_rgb)
                   if (self._snap.get("finished") or self._snap.get("stuck"))
                   else self.C["border"])
        self._pill_track(c, 0, 0, w, h, TRACK)
        if self._snap.get("unknown_total") and self._snap.get("running"):
            phase = (time.monotonic() * 0.45) % 1.0
            band = max(90, int(w * 0.2))
            x0 = -band + (w + band) * phase
            bx0 = max(h / 2, x0)
            bx1 = min(w - h / 2, x0 + band)
            if bx1 > bx0:
                c.create_rectangle(bx0, 2, bx1, h - 2, fill="#5a4a2a",
                                   outline="", stipple="gray50")
        x = 0.0
        segs = []
        for key in ("correct", "incorrect", "partial", "blocked", "current"):
            val = self._shown.get(key, 0.0)
            if val <= 0:
                continue
            x2 = min(w, x + val * w)
            if x2 - x < 0.6:
                x = x2
                continue
            segs.append((x, x2, SEG_COLORS[key], key))
            x = x2
        for i, (x0, x2, color, key) in enumerate(segs):
            self._pill_fill(c, x0, 0, x2, h, color,
                            left_cap=(i == 0),
                            right_cap=(i == len(segs) - 1 and x >= w - 0.5))
            if x2 - x0 >= 64 and key != "current":
                count = {"correct": self._snap.get("correct", 0),
                         "incorrect": self._snap.get("incorrect", 0),
                         "partial": self._snap.get("partial", 0),
                         "blocked": self._snap.get("blocked", 0)}.get(key, "")
                if self._snap.get("mode") == "chaoxing":
                    label = {"correct": "已完成", "incorrect": "失败",
                             "partial": "部分", "blocked": "待人工"}.get(key, key)
                else:
                    label = {"correct": "对", "incorrect": "错",
                             "partial": "部分对", "blocked": "待人工"}.get(key, key)
                c.create_text((x0 + x2) / 2, h / 2,
                              text=f"{label} {count}",
                              fill=TEXT_DARK, font=(self.F, 8, "bold"))
        # 终止态：未完成段斜纹（右侧圆弧留给圆帽，不画方角）
        state = _rgb_hex(self._state_rgb)
        if (self._snap.get("finished") and x < w - 1
                and self._snap.get("finish_kind") not in ("done", "done_blocked")):
            self._hatch(c, x, 0, max(x, w - h / 2), h, state)
        # 刻度（Pearson 题数 ≤40 时每 5 题）。超星是连续时间/逐题加权
        # 进度，不画离散任务点刻度，避免看起来像完成率。
        total = int(self._snap.get("q_total") or 0)
        if self._snap.get("mode") != "chaoxing" and 0 < total <= 40:
            for n in range(5, total, 5):
                xx = w * n / total
                if h / 2 < xx < w - h / 2:
                    c.create_line(xx, 1, xx, h - 1, fill=TRACK)
        # 最后重画胶囊描边，保证两头的圆弧不被填充盖掉
        self._pill_outline(c, 0, 0, w, h, outline)

    def _draw_video(self) -> None:
        c = self.video_cv
        w = c.winfo_width()
        h = 10
        if w < 12:
            return
        c.delete("all")
        outline = (_rgb_hex(self._state_rgb)
                   if (self._snap.get("finished") or self._snap.get("stuck"))
                   else self.C["border"])
        self._pill_track(c, 0, 0, w, h, TRACK)
        frac = max(0.0, min(1.0, self._video_shown))
        x = frac * w
        if x > 0.5:
            self._pill_fill(c, 0, 0, x, h, VIDEO_COLOR,
                            left_cap=True, right_cap=(x >= w - 0.5))
        self._pill_outline(c, 0, 0, w, h, outline)

    def _draw_sub(self) -> None:
        c = self.sub_cv
        w = c.winfo_width()
        h = 10
        if w < 12:
            return
        c.delete("all")
        outline = (_rgb_hex(self._state_rgb)
                   if (self._snap.get("finished") or self._snap.get("stuck"))
                   else self.C["border"])
        self._pill_track(c, 0, 0, w, h, TRACK)
        part_total = int((self._snap or {}).get("part_total") or 0)
        frac = max(0.0, min(1.0, self._sub_shown))
        x = frac * w
        if x > 0.5:
            self._pill_fill(c, 0, 0, x, h, SEG_COLORS["current"],
                            left_cap=True, right_cap=(x >= w - 0.5))
        state = _rgb_hex(self._state_rgb)
        if (self._snap.get("finished") and x < w - 1
                and self._snap.get("finish_kind") not in ("done", "done_blocked")):
            # 左侧圆帽不画斜纹，避免方角线跑到胶囊外面
            self._hatch(c, max(x, h / 2), 0, max(x, w - h / 2), h, state)
        if 1 < part_total <= 12:
            for n in range(1, part_total):
                xx = w * n / part_total
                if h / 2 < xx < w - h / 2:
                    c.create_line(xx, 1, xx, h - 1, fill=TRACK)
        self._pill_outline(c, 0, 0, w, h, outline)

    # ---------------------------------------------------------------- 细节
    def _toggle_detail(self) -> None:
        self._detail_open = not self._detail_open
        if self._detail_open:
            self._detail_frame.grid()
            self._update_detail()
            self.detail_btn.configure(text="详情 ▾")
        else:
            self._detail_frame.grid_remove()
            self.detail_btn.configure(text="详情 ▸")
        if self.on_resize:
            try:
                self.on_resize()
            except Exception:
                pass

    def _update_detail(self) -> None:
        snap = self._snap or {}
        lines = []
        for ts, text in snap.get("events") or []:
            try:
                stamp = time.strftime("%H:%M:%S", time.localtime(ts))
            except Exception:
                stamp = "--:--:--"
            lines.append(f"{stamp}  {text}")
        blocked = snap.get("blocked_list") or []
        if blocked:
            lines.append("待人工：" + "、".join(f"Q{n}" for n in blocked))
        self._detail_text.configure(text="\n".join(lines[-6:]) or "暂无事件")

    def _draw_state(self) -> None:
        c = self.state_cv
        c.delete("all")
        color = _rgb_hex(self._state_rgb)
        if (self._snap or {}).get("finished"):
            self._hatch(c, 1, 1, 11, 11, color, step=3)
        else:
            c.create_oval(1, 1, 11, 11, fill=color, outline="")

    # ---------------------------------------------------------------- 图形
    @staticmethod
    def _round_rect(c, x0, y0, x1, y1, r, fill, outline="", width=1):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        c.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline=outline, width=width)
        c.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline=outline, width=width)
        c.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline="")
        if outline:
            c.create_line(x0 + r, y0, x1 - r, y0, fill=outline)
            c.create_line(x0 + r, y1, x1 - r, y1, fill=outline)

    @staticmethod
    def _pill_track(c, x0, y0, x1, y1, fill):
        r = (y1 - y0) / 2
        c.create_oval(x0, y0, x0 + 2 * r, y1, fill=fill, outline="")
        c.create_oval(x1 - 2 * r, y0, x1, y1, fill=fill, outline="")
        c.create_rectangle(x0 + r, y0, x1 - r, y1, fill=fill, outline="")

    @staticmethod
    def _pill_outline(c, x0, y0, x1, y1, color, width=1):
        r = (y1 - y0) / 2
        c.create_arc(x0, y0, x0 + 2 * r, y1, start=90, extent=180,
                     style="arc", outline=color, width=width)
        c.create_arc(x1 - 2 * r, y0, x1, y1, start=270, extent=180,
                     style="arc", outline=color, width=width)
        c.create_line(x0 + r, y0, x1 - r, y0, fill=color, width=width)
        c.create_line(x0 + r, y1, x1 - r, y1, fill=color, width=width)

    @staticmethod
    def _pill_fill(c, x0, y0, x1, y1, color, left_cap=False, right_cap=False):
        r = (y1 - y0) / 2
        if left_cap and (x1 - x0) >= r:
            c.create_arc(x0, y0, x0 + 2 * r, y1, start=90, extent=180,
                         style="pieslice", fill=color, outline="")
            x0 += r
        if right_cap and (x1 - x0) >= r:
            c.create_arc(x1 - 2 * r, y0, x1, y1, start=270, extent=180,
                         style="pieslice", fill=color, outline="")
            x1 -= r
        if x1 > x0:
            c.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

    @staticmethod
    def _hatch(c, x0, y0, x1, y1, color, step=7):
        if x1 - x0 < 1:
            return
        for k in range(-int(y1 - y0) - step, int(x1 - x0) + step, step):
            # 45°线：y = x - k，在矩形内取端点
            xa = max(x0, y0 + k)
            xb = min(x1, y1 + k)
            if xb > xa:
                c.create_line(xa, xa - k, xb, xb - k, fill=color, width=1)

    def _on_mini(self) -> None:
        if self.on_mini:
            self.on_mini()

    def set_mini_enabled(self, enabled: bool) -> None:
        try:
            self.mini_btn.configure(
                text=("悬浮 ✓" if enabled else "悬浮"),
                fg=(self.C["gold"] if enabled else self.C["muted"]))
        except Exception:
            pass

    def _on_stop(self) -> None:
        if (self._snap and self._snap.get("running")
                and self._snap.get("status_key") != "stopping" and self.on_stop):
            self.on_stop()

    def _on_close(self) -> None:
        if self._snap and self._snap.get("finished") and self.on_close:
            self.on_close()

    def destroy(self) -> None:
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        super().destroy()
