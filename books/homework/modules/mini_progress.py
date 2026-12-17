"""全自动退治的悬浮小条：置顶、可拖、默认关，给浏览器全屏/双屏用户。"""
from __future__ import annotations

import time
import tkinter as tk

from modules import auto_progress
from modules.progress_strip import SEG_COLORS, TRACK, ProgressStrip, VIDEO_COLOR


def _rgb(value: str):
    value = (value or "#000000").lstrip("#")
    return [int(value[i:i + 2], 16) for i in (0, 2, 4)]


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in rgb)


class MiniProgress(tk.Toplevel):
    def __init__(self, master, colors, font_ui, on_stop=None, on_close=None,
                 on_focus=None, on_move=None, pos: str = ""):
        super().__init__(master)
        self.C = colors
        self.F = font_ui
        self.on_stop = on_stop
        self.on_close = on_close
        self.on_focus = on_focus
        self.on_move = on_move
        self._snap = None
        self._shown = {k: 0.0 for k in SEG_COLORS}
        self._target = dict(self._shown)
        self._sub_shown = 0.0
        self._sub_target = 0.0
        self._video_shown = 0.0
        self._video_target = 0.0
        self._last_qno = None
        self._job = None
        self._drag = None
        self._state_rgb = _rgb(auto_progress.STATE_COLORS["running"])
        self._state_target = list(self._state_rgb)
        self.withdraw()
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
            self.attributes("-alpha", 0.96)
        except Exception:
            pass
        self.configure(bg=colors["panel"])
        self._build()
        width, height = 372, 88
        x, y = self._default_pos(width, height)
        self.geometry(pos or f"{width}x{height}+{x}+{y}")

    def _default_pos(self, w: int, h: int):
        try:
            x = max(0, self.winfo_screenwidth() - w - 28)
            y = 42
        except Exception:
            x, y = 40, 40
        return x, y

    def _build(self) -> None:
        C, F = self.C, self.F
        card = tk.Frame(self, bg=C["panel"], highlightbackground=C["border"],
                        highlightthickness=1, bd=0)
        card.pack(fill="both", expand=True)
        inner = tk.Frame(card, bg=C["panel"])
        inner.pack(fill="both", expand=True, padx=10, pady=7)

        head = tk.Frame(inner, bg=C["panel"])
        head.pack(fill="x")
        self.title_lbl = tk.Label(head, text="退治 · 待命", bg=C["panel"],
                                  fg=C["gold"], font=(F, 10, "bold"), anchor="w")
        self.title_lbl.pack(side="left")
        self.close_btn = tk.Label(head, text="×", bg=C["panel"], fg=C["muted"],
                                  font=(F, 10, "bold"), padx=4, cursor="hand2")
        self.close_btn.pack(side="right")
        self.close_btn.bind("<Button-1>", lambda _e: self._close())
        self.stop_btn = tk.Label(head, text="停", bg=C["accent_dark"], fg="#ffffff",
                                 font=(F, 9), padx=8, cursor="hand2")
        self.stop_btn.pack(side="right", padx=(0, 6))
        self.stop_btn.bind("<Button-1>", lambda _e: self._stop())

        self.total_cv = tk.Canvas(inner, height=8, bg=C["panel"],
                                  highlightthickness=0, bd=0)
        self.total_cv.pack(fill="x", pady=(4, 0))
        self.total_cv.bind("<Configure>", lambda _e: self._draw())

        row = tk.Frame(inner, bg=C["panel"])
        row.pack(fill="x", pady=(3, 0))
        self.stage_lbl = tk.Label(row, text="", bg=C["panel"], fg=C["muted"],
                                  font=(F, 8), anchor="w")
        self.stage_lbl.pack(side="left")
        self.state_lbl = tk.Label(row, text="待命", bg=C["panel"], fg=C["gold"],
                                  font=(F, 8, "bold"), anchor="e")
        self.state_lbl.pack(side="right")

        self.sub_cv = tk.Canvas(inner, height=5, bg=C["panel"],
                                highlightthickness=0, bd=0)
        self.sub_cv.pack(fill="x", pady=(3, 0))
        self.sub_cv.bind("<Configure>", lambda _e: self._draw())

        self.video_cv = tk.Canvas(inner, height=5, bg=C["panel"],
                                  highlightthickness=0, bd=0)
        self.video_cv.bind("<Configure>", lambda _e: self._draw())

        for w in (self, card, inner, head, self.title_lbl, self.stage_lbl,
                  self.total_cv, self.sub_cv, self.video_cv, self.state_lbl):
            w.bind("<Button-1>", self._drag_start, add="+")
            w.bind("<B1-Motion>", self._drag_move, add="+")
            w.bind("<ButtonRelease-1>", self._drag_end, add="+")
            w.bind("<Double-Button-1>", lambda _e: self._focus(), add="+")

    def _close(self) -> None:
        if self.on_close:
            self.on_close()

    def _stop(self) -> None:
        if self.on_stop:
            self.on_stop()

    def _focus(self) -> None:
        if self.on_focus:
            self.on_focus()

    # ---------------------------------------------------------------- 拖动
    def _drag_start(self, ev) -> None:
        self._drag = (ev.x_root - self.winfo_x(), ev.y_root - self.winfo_y())

    def _drag_move(self, ev) -> None:
        if not self._drag:
            return
        dx, dy = self._drag
        self.geometry(f"+{max(0, ev.x_root - dx)}+{max(0, ev.y_root - dy)}")

    def _drag_end(self, _ev) -> None:
        if not self._drag:
            return
        self._drag = None
        if self.on_move:
            try:
                self.on_move(self.geometry())
            except Exception:
                pass

    # ---------------------------------------------------------------- 对外
    def show(self) -> None:
        self.deiconify()
        self.lift()
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass

    def hide(self) -> None:
        self.withdraw()

    def update_snapshot(self, snap: dict) -> None:
        if not snap:
            return
        self._snap = snap
        seg = snap.get("segments") or {}
        self._target = {k: float(seg.get(k, 0.0) or 0.0) for k in SEG_COLORS}
        part_total = int(snap.get("part_total") or 0)
        self._sub_target = (min(1.0, float(snap.get("part_done") or 0) / part_total)
                            if part_total > 0 else 0.0)
        cx = snap.get("cx") or {}
        if snap.get("mode") == "chaoxing":
            try:
                if not self.video_cv.winfo_manager():
                    self.video_cv.pack(fill="x", pady=(3, 0), after=self.sub_cv)
            except Exception:
                pass
            dur = float(cx.get("video_duration") or 0.0)
            cur = float(cx.get("video_current") or 0.0)
            self._video_target = (min(1.0, max(0.0, cur / dur)) if dur > 0 else 0.0)
        else:
            try:
                if self.video_cv.winfo_manager():
                    self.video_cv.pack_forget()
            except Exception:
                pass
            self._video_target = 0.0
        qno = int(snap.get("qno") or 0)
        if qno != self._last_qno:
            self._last_qno = qno
            self._sub_shown = self._sub_target
        role = str(snap.get("state_role") or "running")
        stuck = int(snap.get("stuck") or 0)
        if not snap.get("finished") and stuck:
            role = "error" if stuck >= 2 else "stuck"
        self._state_target = _rgb(auto_progress.STATE_COLORS.get(role, "#f1c75b"))
        if not snap.get("running") and not snap.get("finished"):
            return
        self._update_text()
        self._draw()
        if self._job is None:
            self._job = self.after(33, self._animate)

    def _update_text(self) -> None:
        snap = self._snap or {}
        qno = int(snap.get("qno") or 0)
        total = int(snap.get("q_total") or 0)
        pct = snap.get("total_pct_text") or "—%"
        suffix = " · 核对中" if snap.get("resumed") else ""
        if snap.get("mode") == "chaoxing":
            cx = snap.get("cx") or {}
            done = int(cx.get("task_done") or 0)
            tt = int(cx.get("task_total") or 0)
            qt = int(cx.get("question_total") or 0)
            qd = int(cx.get("question_done") or 0)
            title = f"超星 · 总进度 {pct}"
            if tt > 0:
                title += f" · 任务点 {done}/{tt}"
            if qt > 0:
                title += f" · 题目 {qd}/{qt}"
            elif snap.get("question_archived"):
                title += " · 题目已完成（上一轮）"
            self.title_lbl.configure(text=title)
        elif total > 0:
            self.title_lbl.configure(text=f"退治 Q{qno}/{total} · {pct}" + suffix)
        else:
            self.title_lbl.configure(text=("退治 · 核对中…" if snap.get("resumed")
                                           else "退治 · 读取题数…"))
        if snap.get("finished"):
            self.stage_lbl.configure(text=str(snap.get("status_detail") or ""))
        elif snap.get("running"):
            if snap.get("mode") == "chaoxing":
                cx = snap.get("cx") or {}
                dur = float(cx.get("video_duration") or 0.0)
                cur = float(cx.get("video_current") or 0.0)
                if dur > 0:
                    self.stage_lbl.configure(
                        text=f"视频 {auto_progress.fmt_duration(cur)}/{auto_progress.fmt_duration(dur)}"
                    )
                else:
                    self.stage_lbl.configure(text=str(cx.get("detail") or "超星任务处理中"))
            else:
                sec = int(snap.get("stage_elapsed") or 0)
                self.stage_lbl.configure(text=f"{snap.get('stage_label', '')} {sec}s")
        self.state_lbl.configure(text=str(snap.get("status_label") or "待命"),
                                 fg=_hex(self._state_target))

    def _animate(self) -> None:
        self._job = None
        if self._snap is None:
            return
        moving = False
        for key in self._shown:
            diff = self._target[key] - self._shown[key]
            if abs(diff) > 0.001:
                self._shown[key] += diff * 0.25
                moving = True
            else:
                self._shown[key] = self._target[key]
        diff = self._sub_target - self._sub_shown
        if abs(diff) > 0.001:
            self._sub_shown += diff * 0.25
            moving = True
        else:
            self._sub_shown = self._sub_target
        diff = self._video_target - self._video_shown
        if abs(diff) > 0.001:
            self._video_shown += diff * 0.25
            moving = True
        else:
            self._video_shown = self._video_target
        for i in range(3):
            diff = self._state_target[i] - self._state_rgb[i]
            if abs(diff) > 0.5:
                self._state_rgb[i] += diff * 0.25
                moving = True
            else:
                self._state_rgb[i] = self._state_target[i]
        self._draw()
        indeterminate = bool(self._snap and self._snap.get("unknown_total")
                             and self._snap.get("running"))
        if moving or indeterminate:
            self._job = self.after(33, self._animate)

    def _draw(self) -> None:
        if self._snap is None:
            return
        c = self.total_cv
        w, h = c.winfo_width(), 8
        if w < 10:
            return
        c.delete("all")
        state = _hex(self._state_rgb)
        outline = (state if (self._snap.get("finished") or self._snap.get("stuck"))
                   else self.C["border"])
        ProgressStrip._pill_track(c, 0, 0, w, h, TRACK)
        if self._snap.get("unknown_total") and self._snap.get("running"):
            phase = (time.monotonic() * 0.45) % 1.0
            band = max(50, int(w * 0.22))
            x0 = -band + (w + band) * phase
            bx0 = max(h / 2, x0)
            bx1 = min(w - h / 2, x0 + band)
            if bx1 > bx0:
                c.create_rectangle(bx0, 1, bx1, h - 1, fill="#5a4a2a",
                                   outline="", stipple="gray50")
        x = 0.0
        segs = []
        for key in ("correct", "incorrect", "partial", "blocked", "current"):
            val = self._shown.get(key, 0.0)
            if val <= 0:
                continue
            x2 = min(w, x + val * w)
            if x2 - x < 0.4:
                x = x2
                continue
            segs.append((x, x2, SEG_COLORS[key]))
            x = x2
        for i, (sx0, sx2, color) in enumerate(segs):
            ProgressStrip._pill_fill(c, sx0, 0, sx2, h, color,
                                     left_cap=(i == 0),
                                     right_cap=(i == len(segs) - 1 and x >= w - 0.5))
        if (self._snap.get("finished") and x < w - 1
                and self._snap.get("finish_kind") not in ("done", "done_blocked")):
            ProgressStrip._hatch(c, x, 0, max(x, w - h / 2), h, state, step=5)
        ProgressStrip._pill_outline(c, 0, 0, w, h, outline)

        sc = self.sub_cv
        sw, sh = sc.winfo_width(), 5
        if sw < 10:
            return
        sc.delete("all")
        part_total = int(self._snap.get("part_total") or 0)
        ProgressStrip._pill_track(sc, 0, 0, sw, sh, TRACK)
        if part_total > 0:
            sx = max(0.0, min(1.0, self._sub_shown)) * sw
            if sx > 0.5:
                ProgressStrip._pill_fill(sc, 0, 0, sx, sh, SEG_COLORS["current"],
                                         left_cap=True, right_cap=(sx >= sw - 0.5))
            if (self._snap.get("finished") and sx < sw - 1
                    and self._snap.get("finish_kind") not in ("done", "done_blocked")):
                ProgressStrip._hatch(sc, max(sx, sh / 2), 0, max(sx, sw - sh / 2), sh, state, step=4)
        ProgressStrip._pill_outline(sc, 0, 0, sw, sh, outline)

        if self._snap.get("mode") == "chaoxing" and self.video_cv.winfo_manager():
            vc = self.video_cv
            vw, vh = vc.winfo_width(), 5
            if vw >= 10:
                vc.delete("all")
                ProgressStrip._pill_track(vc, 0, 0, vw, vh, TRACK)
                vx = max(0.0, min(1.0, self._video_shown)) * vw
                if vx > 0.5:
                    ProgressStrip._pill_fill(vc, 0, 0, vx, vh, VIDEO_COLOR,
                                             left_cap=True, right_cap=(vx >= vw - 0.5))
                ProgressStrip._pill_outline(vc, 0, 0, vw, vh, outline)

    def destroy(self) -> None:
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        super().destroy()
