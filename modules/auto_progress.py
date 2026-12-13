"""全自动退治进度：纯逻辑（无 tk），负责两条进度条的全部数值与状态。"""
from __future__ import annotations

import collections
import math
import threading
import time

STAGES = {
    "idle": "待命",
    "connecting": "连接结界",
    "reading": "读题",
    "waiting_controls": "等控件",
    "thinking": "式神思考中",
    "filling": "落笔",
    "checking": "判分",
    "next": "翻页",
    "stopping": "正在停止",
    "done": "完成",
    "blocked": "待人工",
    "error": "出错",
}

FINISH = {
    "done": ("已收工", "✓", "done"),
    "done_blocked": ("收工 · 待人工", "◇", "blocked"),
    "stopped": ("已停止", "■", "stopped"),
    "stuck": ("卡住", "⚠", "stuck"),
    "error": ("出错", "✕", "error"),
    "needs_human": ("待确认", "?", "human"),
    "disconnected": ("结界断开", "⚡", "disconnected"),
}

# 状态色（视图层用）
STATE_COLORS = {
    "running": "#f1c75b",
    "done": "#8fd3a8",
    "blocked": "#8d94a8",
    "stopped": "#7f8aa3",
    "stuck": "#e7b96a",
    "error": "#e77a86",
    "human": "#9b8fd0",
    "disconnected": "#e08a4a",
    "idle": "#8d94a8",
    "stopping": "#9a9aa8",
}

STUCK_WARN = 20.0
STUCK_BAD = 60.0
QUESTION_BAD = 180.0


def fmt_duration(sec: float) -> str:
    sec = max(0, int(sec or 0))
    if sec >= 3600:
        return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _pct_text(done: int, total: int) -> str:
    if total <= 0:
        return "—%"
    if done >= total:
        return "100%"
    pct = done * 100.0 / total
    if pct < 10:
        return f"{math.floor(pct * 10) / 10:.1f}%"
    return f"{int(pct)}%"


class AutoProgress:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._lock = threading.RLock()
        self.reset()

    # ---------------------------------------------------------------- 生命周期
    def reset(self) -> None:
        with self._lock:
            self.running = False
            self.finished = False
            self.finish_kind = ""
            self.finish_detail = ""
            self.started_at = 0.0
            self.finished_at = 0.0
            self.qno = 0
            self.q_total = 0
            self.part_cur = 0
            self.part_total = 0
            self.part_judged = False
            self.part_high = 0
            self.kind = ""
            self.stage = "idle"
            self.stage_since = 0.0
            self.stage_detail = ""
            self.question_since = 0.0
            self.marks: dict[int, str] = {}
            self.blocked: set[int] = set()
            self.ok = 0
            self.fail = 0
            self.events = collections.deque(maxlen=6)
            self.last_event = ""
            self.last_event_at = 0.0
            self.resumed = False
            self.stopping = False

    def start(self, total: int = 0, resume: bool = False) -> None:
        """resume=True 时先用上一轮的题/对错/Part 垫底，等页面快照到了再校正。"""
        with self._lock:
            prev = None
            if resume and (self.q_total or self.marks):
                prev = {
                    "q_total": self.q_total,
                    "marks": dict(self.marks),
                    "blocked": set(self.blocked),
                    "qno": self.qno,
                    "part_cur": self.part_cur,
                    "part_total": self.part_total,
                    "part_high": self.part_high,
                }
            self.reset()
            now = self._clock()
            self.running = True
            self.finished = False
            self.finish_kind = ""
            self.finish_detail = ""
            self.started_at = now
            self.finished_at = 0.0
            if prev is not None:
                self.q_total = prev["q_total"]
                self.marks = prev["marks"]
                self.blocked = prev["blocked"]
                self.qno = prev["qno"]
                self.part_cur = prev["part_cur"]
                self.part_total = prev["part_total"]
                self.part_high = prev["part_high"]
                self.resumed = True
            else:
                self.q_total = max(0, int(total or 0))
            self.part_judged = False
            self.kind = ""
            self.stage = "connecting"
            self.stage_since = now
            self.stage_detail = ("恢复上次进度，正在核对作业状态" if self.resumed else "")
            self.question_since = now
            self.ok = 0
            self.fail = 0
            self.events.clear()
            self.last_event = ""
            self.last_event_at = 0.0

    def set_stage(self, name: str, detail: str = "") -> None:
        with self._lock:
            if not self.running or self.finished:
                return
            now = self._clock()
            if name != self.stage:
                self.stage = name
                self.stage_since = now
                if name == "stopping":
                    self.stopping = True
                label = STAGES.get(name, name)
                self._note_locked(f"{label}…" if detail == "" else f"{label}：{detail}")
            self.stage_detail = detail or ""

    def note(self, text: str) -> None:
        with self._lock:
            if not self.running:
                return
            self._note_locked(str(text or ""))

    def _note_locked(self, text: str) -> None:
        text = str(text or "").strip()
        if not text:
            return
        stamp = time.time()
        self.last_event = text
        self.last_event_at = stamp
        self.events.append((stamp, text))

    def finish(self, kind: str, detail: str = "") -> None:
        with self._lock:
            if self.finished:
                return
            now = self._clock()
            self.running = False
            self.finished = True
            self.stopping = False
            self.finish_kind = kind if kind in FINISH else "stopped"
            self.finish_detail = detail or self.last_event
            self.finished_at = now
            self.stage = "done" if self.finish_kind in ("done", "done_blocked") else "stopped"

    # ---------------------------------------------------------------- 观测
    def observe(self, *, qno: int = 0, total: int = 0, marks=None, blocked=(),
                part=None, part_judged: bool = False, kind: str = "",
                ok: int = 0, fail: int = 0) -> None:
        with self._lock:
            if not self.running or self.finished:
                return
            now = self._clock()
            if total and total > 0:
                self.q_total = int(total)
            if marks is not None:
                self.marks = {int(n): str(k) for n, k in marks.items()}
            if blocked is not None:
                self.blocked = {int(n) for n in blocked}
            self.resumed = False
            self.stopping = False
            self.ok = int(ok or 0)
            self.fail = int(fail or 0)
            self.kind = kind or ""
            qno = int(qno or 0)
            if qno != self.qno:
                self.qno = qno
                self.question_since = now
                self.part_high = 0
                self.part_cur = 0
                self.part_total = 0
                self.part_judged = False
            if part and len(part) == 2:
                cur, tot = int(part[0]), int(part[1])
                # Pearson 的 .progressText 是 1-based：Part 1/5 的 cur=1。
                # Part 1 起始 0%，翻到 Part 2 才说明第 1 问已完成（20%）。
                if 1 <= cur <= tot:
                    self.part_cur = cur
                    self.part_total = tot
                    self.part_judged = bool(part_judged)
                    self.part_high = max(self.part_high, min(tot, cur - 1))
                    if part_judged:
                        self.part_high = max(self.part_high, min(tot, cur))
                elif tot == 0:
                    self.part_total = 0

    # ---------------------------------------------------------------- 计算
    def _sets_locked(self):
        correct = {n for n, k in self.marks.items() if k == "correct"}
        incorrect = {n for n, k in self.marks.items() if k == "incorrect"}
        partial = {n for n, k in self.marks.items() if k == "partial"}
        done = set(correct) | set(incorrect) | set(partial) | set(self.blocked)
        # 当前题还有后续小问：侧栏可能已判过分，但整题没做完，不能算进总进度。
        if (self.qno in done and self.qno not in self.blocked
                and self.part_total > 1 and self.part_high < self.part_total):
            done.discard(self.qno)
            correct.discard(self.qno)
            incorrect.discard(self.qno)
            partial.discard(self.qno)
        return done, correct, incorrect, partial

    def _stuck_locked(self, now: float) -> int:
        if not self.running or self.finished:
            return 0
        if self.stage in ("connecting", "stopping"):
            return 0
        stage_elapsed = now - self.stage_since if self.stage_since else 0.0
        question_elapsed = now - self.question_since if self.question_since else 0.0
        if stage_elapsed >= STUCK_BAD or question_elapsed >= QUESTION_BAD:
            return 2
        if stage_elapsed >= STUCK_WARN:
            return 1
        return 0

    def snapshot(self, now: float | None = None) -> dict:
        with self._lock:
            now = float(now if now is not None else self._clock())
            total = int(self.q_total)
            done, correct, incorrect, partial = self._sets_locked()
            processed = len(done)
            if total <= 0:
                total = 0
            blocked_n = len(self.blocked)
            remaining = max(0, total - processed) if total else 0

            part_total = int(self.part_total)
            part_done = min(part_total, self.part_high) if part_total > 1 else 0
            part_pct = (100 if part_done >= part_total else
                        int(part_done * 100 / part_total)) if part_total > 1 else None

            current = 0.0
            if (total > 0 and self.running and part_total > 1
                    and part_done < part_total and self.qno not in done):
                current = (part_done / part_total) / total

            seg = {"correct": 0.0, "incorrect": 0.0, "partial": 0.0,
                   "blocked": 0.0, "current": current, "remaining": 1.0}
            if total > 0:
                seg["correct"] = len(correct) / total
                seg["incorrect"] = len(incorrect) / total
                seg["partial"] = len(partial) / total
                seg["blocked"] = len(self.blocked) / total
                seg["remaining"] = max(0.0, 1.0 - (seg["correct"] + seg["incorrect"]
                                                   + seg["partial"] + seg["blocked"]
                                                   + seg["current"]))

            stuck = self._stuck_locked(now)
            if self.finished:
                status_key = self.finish_kind
                label, icon, state_role = FINISH.get(
                    self.finish_kind, ("已停止", "⏹", "stopped"))
                status_label = f"{icon} {label}"
                status_detail = self.finish_detail
            elif self.stopping:
                status_key = "stopping"
                status_label = "… 正在停止"
                status_detail = "等当前步骤收尾"
                state_role = "stopping"
            elif self.running:
                status_key = "running"
                status_label = "运行中"
                status_detail = STAGES.get(self.stage, self.stage)
                state_role = "running"
            else:
                status_key = "idle"
                status_label = "待命"
                status_detail = ""
                state_role = "idle"

            stage_elapsed = (now - self.stage_since) if self.running else 0.0
            question_elapsed = (now - self.question_since) if self.running else 0.0
            elapsed = ((self.finished_at or now) - self.started_at) if self.started_at else 0.0

            return {
                "running": self.running,
                "finished": self.finished,
                "status_key": status_key,
                "status_label": status_label,
                "status_detail": status_detail,
                "resumed": bool(self.resumed),
                "finish_kind": self.finish_kind,
                "state_role": state_role,
                "qno": int(self.qno),
                "q_total": total,
                "unknown_total": total <= 0,
                "processed": processed,
                "correct": len(correct),
                "incorrect": len(incorrect),
                "partial": len(partial),
                "blocked": blocked_n,
                "blocked_list": sorted(int(n) for n in self.blocked),
                "remaining": remaining,
                "total_pct": (None if total <= 0 else
                              (100 if processed >= total else int(processed * 100 / total))),
                "total_pct_text": _pct_text(processed, total),
                "part_cur": int(self.part_cur),
                "part_total": part_total,
                "part_done": part_done,
                "part_pct": part_pct,
                "part_pct_text": _pct_text(part_done, part_total) if part_total > 1 else "—",
                "part_label": (f"Part {self.part_cur}/{part_total}"
                               if part_total > 1 else "单问"),
                "stage": self.stage,
                "stage_label": STAGES.get(self.stage, self.stage),
                "stage_detail": self.stage_detail,
                "stage_elapsed": stage_elapsed,
                "question_elapsed": question_elapsed,
                "elapsed": elapsed,
                "stuck": stuck,
                "kind": self.kind,
                "last_event": self.last_event,
                "events": [(t, s) for t, s in self.events],
                "segments": seg,
            }
