"""超星学习通（实验室项目）章节联合模式。

范围：
- 只处理当前章节页：1.0x 正常播放当前 HTML5 视频（受信任的鼠标点击播放按钮，不伪造进度）；
- 同时处理下方普通知识测试任务点：AI 填写、回读校验；整页全部由本轮填写且
  没有已有作答/待人工题时才点击提交并确认，以任务点完成状态为准；
- 视频中检测到弹题/弹窗立即停下；播放中被迫暂停会有限尝试恢复，两次无效停下；
- 默认只处理明确识别为章节的任务点；遇到考试、未知任务或结构不匹配时停下；
  是否自动进入下一节由配置 `chaoxing_auto_next` 控制。
- 只有视频任务点与题目任务点都完成后才判定当前章节完成。
"""
from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.parse import parse_qs, urlsplit
from pathlib import Path

from modules import web
from .session import ChaoxingSession


def _fmt_time(sec: Any) -> str:
    try:
        n = max(0, int(float(sec or 0)))
    except Exception:
        n = 0
    if n >= 3600:
        return f"{n // 3600}:{n % 3600 // 60:02d}:{n % 60:02d}"
    return f"{n // 60:02d}:{n % 60:02d}"


PROBE_JS = r"""
(() => {
  const v = document.querySelector('video');
  if (!v) return { ok: false, hasVideo: false, url: String(location.href || '') };
  const visible = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  const popups = [...document.querySelectorAll('.TiMu, .questionLi, .popup, .popupWindow, [role="dialog"], .ans-video-question')]
    .filter(visible).slice(0, 3).map((el) => ({ cls: String(el.className || '').slice(0, 80) }));
  const wrap = document.querySelector('#video') || v.parentElement;
  return {
    ok: true, hasVideo: true, url: String(location.href || ''),
    readyState: Number(v.readyState || 0), networkState: Number(v.networkState || 0),
    duration: Number.isFinite(v.duration) ? v.duration : null,
    currentTime: Number(v.currentTime || 0), paused: !!v.paused, ended: !!v.ended,
    muted: !!v.muted, volume: Number(v.volume || 0), playbackRate: Number(v.playbackRate || 1),
    error: v.error ? v.error.code : null, wrapperClass: wrap ? String(wrap.className || '') : '',
    hasPopup: popups.length > 0, popups
  };
})()
"""


PLAY_BUTTON_JS = r"""
(() => {
  const v = document.querySelector('video');
  if (!v) return { ok: false };
  const candidates = [...document.querySelectorAll('.vjs-big-play-button, .vjs-play-control')];
  let button = null;
  for (const el of candidates) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
    const r = el.getBoundingClientRect();
    if (r.width > 1 && r.height > 1) {
      button = { x: r.x, y: r.y, w: r.width, h: r.height, cls: String(el.className || '') };
      break;
    }
  }
  return { ok: true, paused: !!v.paused, ended: !!v.ended, button };
})()
"""

NORMAL_PLAYBACK_RATE_JS = r"""
(() => {
  const v = document.querySelector('video');
  if (!v) return { ok: false, rate: 0 };
  try { if (Math.abs(Number(v.playbackRate || 1) - 1) > 0.001) v.playbackRate = 1.0; }
  catch (e) { return { ok: false, rate: Number(v.playbackRate || 0), error: String(e && e.message || e) }; }
  return { ok: true, rate: Number(v.playbackRate || 1) };
})()
"""


COURSE_PROBE_JS = r"""
(() => {
  const wrappers = [...document.querySelectorAll('.ans-attach-ct.videoContainer')];
  const tasks = wrappers.map((w) => {
    const icon = w.querySelector('.ans-job-icon.ans-job-video, .ans-job-video, .ans-job-icon');
    const label = String(icon ? icon.getAttribute('aria-label') || '' : '');
    const cls = String(icon && typeof icon.className === 'string' ? icon.className : '');
    const iframe = w.querySelector('iframe.ans-insertvideo-online, iframe[src*="ananas/modules/video"]');
    let data = {};
    try { data = JSON.parse(String(iframe && iframe.getAttribute('data') || '{}')); } catch (e) {}
    return {
      jobid: String(data.jobid || data._jobid || ''),
      name: String(data.name || ''),
      label, cls,
      finished: (label.includes('完成') && !label.includes('未完成')) || /ans-job-finished|ans-job-icon-finished/.test(cls),
      condition: String((w.querySelector('.task-condition-text, .task-condition') || {}).textContent || '').replace(/\s+/g, ' ').trim().slice(0, 160)
    };
  });
  return { url: String(location.href || ''), tasks };
})()
"""


POPUP_PROBE_JS = r"""
(() => {
  const visible = (el) => {
    if (!el) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') return false;
    const r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2;
  };
  for (const sel of ['#popFrameId', '#hidePopFrameId']) {
    const f = document.querySelector(sel);
    if (f && String(f.getAttribute('src') || '').trim() && visible(f)) {
      return { blocked: true, detail: '超星弹出窗口' };
    }
  }
  return { blocked: false };
})()
"""


CHAPTER_TASKS_JS = r"""
(() => {
  const wrappers = [...document.querySelectorAll('.ans-attach-ct')];
  const tasks = wrappers.map((w, i) => {
    const iframe = w.querySelector('iframe');
    const src = String(iframe ? iframe.getAttribute('src') || '' : '');
    const icon = w.querySelector('.ans-job-icon');
    const label = String(icon ? icon.getAttribute('aria-label') || '' : '');
    let kind = 'other';
    if (w.classList.contains('videoContainer') || src.includes('ananas/modules/video')) kind = 'video';
    else if (src.includes('ananas/modules/work')) kind = 'work';
    else if (src.includes('ananas/modules/audio')) kind = 'audio';
    else if (src.includes('ananas/modules/pdf')) kind = 'pdf';
    const finished = (label.includes('完成') && !label.includes('未完成')) || w.classList.contains('ans-job-finished');
    return { i, kind, finished, label, cls: String(w.className || ''), src: src.slice(0, 220) };
  });
  return {
    url: String(location.href || ''), tasks,
    allFinished: tasks.length > 0 && tasks.every((t) => t.finished)
  };
})()
"""


WORK_READY_JS = r"""
(() => {
  const tm = [...document.querySelectorAll('.TiMu')].find((e) => {
    const cs = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 1 && r.height > 1;
  });
  if (!tm) return { ready: false, count: 0 };
  return { ready: true, count: document.querySelectorAll('.TiMu').length, title: String(document.title || '') };
})()
"""


SUBMIT_CLICK_JS = r"""
(() => {
  const btn = [...document.querySelectorAll('a, button, input[type=button]')].find((e) => {
    const t = String(e.innerText || e.value || '').trim();
    if (!/^提交$/.test(t)) return false;
    const r = e.getBoundingClientRect();
    const cs = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && cs.display !== 'none' && cs.visibility !== 'hidden';
  });
  if (!btn) return { ok: false, error: '找不到提交按钮' };
  btn.click();
  return { ok: true };
})()
"""


CONFIRM_STATE_JS = r"""
(() => {
  const m = document.querySelector('#confirmSubWin');
  if (!m) return { visible: false };
  const cs = getComputedStyle(m);
  const r = m.getBoundingClientRect();
  return {
    visible: cs.display !== 'none' && cs.visibility !== 'hidden' && r.width > 2 && r.height > 2,
    text: String((document.querySelector('#tipContent') || {}).innerText || '')
  };
})()
"""


CONFIRM_CLICK_JS = r"""
(() => {
  const m = document.querySelector('#confirmSubWin');
  if (!m) return { ok: false, error: '没有确认弹窗' };
  const btn = [...m.querySelectorAll('a, button')].find((e) => /确定/.test(String(e.innerText || '')));
  if (!btn) return { ok: false, error: '找不到确定按钮' };
  btn.click();
  return { ok: true };
})()
"""


PAUSE_VIDEO_JS = r"""
(() => {
  const v = document.querySelector('video');
  if (!v) return 'no-video';
  try { if (!v.paused) v.pause(); } catch (e) {}
  return v.paused ? 'paused' : 'playing';
})()
"""


NEXT_SECTION_CLICK_JS = r"""
(() => {
  const btn = document.querySelector('#right1') || [...document.querySelectorAll('a, button, div')].find((e) => {
    if (!/^下一节$/.test(String(e.innerText || '').trim())) return false;
    const r = e.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  });
  if (!btn) return { ok: false, reason: '找不到下一节按钮' };
  const cs = getComputedStyle(btn);
  const r = btn.getBoundingClientRect();
  if (cs.display === 'none' || cs.visibility === 'hidden' || r.width < 1 || r.height < 1) {
    return { ok: false, reason: '下一节按钮不可见' };
  }
  const onclick = String(btn.getAttribute('onclick') || '');
  const cls = typeof btn.className === 'string' ? btn.className : '';
  if (!/PCount\.next\s*\(/.test(onclick)) {
    return { ok: false, reason: '下一节按钮不是预期的 PCount.next，未点击' };
  }
  if (/(^|\s)(gray|disabled)(\s|$)/i.test(cls)) {
    return { ok: false, reason: '下一节按钮当前标记为不可用' };
  }
  btn.click();
  return { ok: true, onclick: onclick.slice(0, 180), cls };
})()
"""


class VideoBlocked(RuntimeError):
    pass


class _EmbeddedProgress:
    """把内嵌 ChaoxingRunner 的题目进度映射到外层章节进度条，不重置它。"""

    def __init__(self, runner: "VideoRunner") -> None:
        self.runner = runner

    def start(self, total: int = 0, resume: bool = False, mode: str = "") -> None:
        self.runner._question_reset(int(total or 0))

    def set_stage(self, name: str = "", detail: str = "") -> None:
        try:
            self.runner._stage(name, detail)
        except Exception:
            pass
        self.runner._update_question_detail(name, detail)

    def observe(self, **kwargs) -> None:
        self.runner._question_observe(kwargs)

    def note(self, text: str = "") -> None:
        pass

    def finish(self, *args, **kwargs) -> None:
        pass


class _EmbeddedAppProxy:
    """让内嵌答题器复用父 App 的配置/模型/停止事件，但不污染外层进度与队列。"""

    def __init__(self, parent, runner: "VideoRunner") -> None:
        object.__setattr__(self, "_parent", parent)
        object.__setattr__(self, "_runner", runner)
        # 始终把真正的 VideoRunner 交给进度适配器。旧实现曾在某次重构中
        # 把 _EmbeddedProgress 自己传进来，导致章节联合第一题就报
        # “'_EmbeddedProgress' object has no attribute '_question_reset'”。
        object.__setattr__(self, "_progress_adapter", _EmbeddedProgress(runner))

    def __getattr__(self, name):
        if name == "_prog":
            return self._progress_adapter
        if name == "_finish_progress":
            return lambda *_a, **_k: None
        return getattr(self._parent, name)

    def __setattr__(self, name, value):
        if name in ("_parent", "_runner", "_progress_adapter"):
            object.__setattr__(self, name, value)
        else:
            setattr(self._parent, name, value)

    @property
    def _prog(self):
        return self._progress_adapter


class VideoRunner:
    def __init__(self, app, gen: int = 0, off_event: str = "video_off") -> None:
        self.app = app
        self.gen = gen
        self.off_event = str(off_event or "video_off")
        self.stop = app.web_stop
        self.port = int(getattr(app, "_web_port", 0) or 0)
        self.cfg = dict(getattr(app, "cfg", {}) or {})
        self.auto_next = bool(self.cfg.get("chaoxing_auto_next", True))
        self.chapters_completed = 0
        self.session: ChaoxingSession | None = None
        self.video_cid: int | None = None
        self.course_cid: int | None = None
        self.top_cid: int | None = None
        self.video_frame_id = ""
        self._chapter_id = ""
        self._q_total = 0
        self._q_done = 0
        self._q_current = 0
        self._q_ok = 0
        self._q_failed = 0
        self._q_blocked = 0
        self._q_skipped = 0
        self._q_blocked_ids: list[int] = []
        self._q_detail = ""
        self._last_video_current = 0.0
        self._last_video_duration = 0.0
        # 不可逆动作/本轮重试边界，必须每个章节重新归零。
        self._submission_started = False
        self._work_no_retry = False

    def _status(self, text: str, level: str = "info") -> None:
        try:
            self.app._web_status(text, level)
        except Exception:
            pass

    def _stage(self, name: str, detail: str = "") -> None:
        try:
            self.app._prog.set_stage(name, detail)
        except Exception:
            pass

    def _prog_update(self, **fields) -> None:
        try:
            updater = getattr(self.app._prog, "update_chaoxing", None)
            if updater:
                updater(**fields)
        except Exception:
            pass

    def _task_label(self, tasks: list[dict[str, Any]]) -> str:
        labels = []
        if any(t.get("kind") == "video" and not t.get("finished") for t in tasks):
            labels.append("视频")
        if any(t.get("kind") == "work" and not t.get("finished") for t in tasks):
            labels.append("题目")
        return "+".join(labels) if labels else "已完成"

    def _sync_progress(self, *, chapter: dict[str, Any] | None = None,
                       video: dict[str, Any] | None = None,
                       detail: str | None = None) -> None:
        fields: dict[str, Any] = {"chapters_done": int(self.chapters_completed or 0)}
        if self._chapter_id:
            fields["chapter_id"] = self._chapter_id
        if chapter is not None:
            tasks = list(chapter.get("tasks") or [])
            video_tasks = [t for t in tasks if t.get("kind") == "video"]
            work_tasks = [t for t in tasks if t.get("kind") == "work"]
            fields.update(
                task_total=len(tasks),
                task_done=sum(1 for t in tasks if t.get("finished")),
                task_current_name=self._task_label(tasks),
                # 供连续总进度区分“视频时间轴”与“逐题作答”两个分量。
                video_task_total=len(video_tasks),
                video_task_done=sum(1 for t in video_tasks if t.get("finished")),
                work_task_total=len(work_tasks),
                work_task_done=sum(1 for t in work_tasks if t.get("finished")),
            )
        fields.update(
            question_total=int(self._q_total or 0),
            question_done=int(self._q_done or 0),
            question_current=int(self._q_current or 0),
            question_detail=str(self._q_detail or ""),
            task_failed=int(self._q_failed or 0),
            question_skipped=int(self._q_skipped or 0),
            blocked=int(self._q_blocked or 0),
            blocked_ids=list(self._q_blocked_ids or []),
        )
        if video is not None:
            dur = float(video.get("duration") or 0.0)
            cur = float(video.get("currentTime") or 0.0)
            if dur > 0:
                self._last_video_duration = dur
            self._last_video_current = cur
            if video.get("hasPopup"):
                vstate = "检测到弹题"
            elif video.get("ended"):
                vstate = "已结束"
            elif video.get("paused"):
                vstate = "已暂停"
            elif dur <= 0:
                vstate = "加载中"
            else:
                vstate = "播放中"
            fields.update(
                video_current=cur, video_duration=dur,
                video_pct=(min(100.0, cur * 100.0 / dur) if dur > 0 else 0.0),
                video_state=vstate,
            )
        elif chapter is not None:
            # 当前章节没有未完成的视频任务时，明确显示视频任务已经完成。
            if not any(t.get("kind") == "video" and not t.get("finished") for t in (chapter.get("tasks") or [])):
                dur = float(self._last_video_duration or 0.0)
                fields.update(
                    video_state="任务已完成",
                    video_current=dur or self._last_video_current,
                    video_duration=dur, video_pct=100.0 if dur > 0 else 0.0,
                )
        if detail is not None:
            fields["detail"] = str(detail)
        elif self._q_detail and self._q_total and 0 < self._q_done <= self._q_total:
            fields["detail"] = str(self._q_detail)
        self._prog_update(**fields)

    def _question_reset(self, total: int) -> None:
        self._q_total = max(0, int(total or 0))
        self._q_done = 0
        self._q_current = 1 if self._q_total > 0 else 0
        self._q_ok = 0
        self._q_failed = 0
        self._q_blocked = 0
        self._q_skipped = 0
        self._q_blocked_ids = []
        self._q_detail = ""
        self._sync_progress()

    def _update_question_detail(self, name: str, detail: str = "") -> None:
        label = {"thinking": "题目：向式神求证", "filling": "题目：填写并回读",
                 "reading": "题目：读取"}.get(str(name or ""), str(name or "题目"))
        self._q_detail = str(detail or label)
        self._sync_progress()

    def _question_observe(self, kwargs: dict[str, Any]) -> None:
        total = int(kwargs.get("total") or 0)
        qno = int(kwargs.get("qno") or 0)
        ok = int(kwargs.get("ok") or 0)
        failed = int(kwargs.get("fail") or 0)
        skipped = int(kwargs.get("already") or 0)
        blocked = list(kwargs.get("blocked") or [])
        if total > 0:
            self._q_total = total
        self._q_ok = ok
        self._q_failed = failed
        self._q_skipped = max(0, skipped)
        self._q_blocked = len(blocked)
        self._q_blocked_ids = [int(x) for x in blocked]
        if self._q_total > 0:
            done = max(ok + failed + len(blocked) + self._q_skipped, max(0, qno - 1))
            done = min(self._q_total, done)
            self._q_done = done
            if done >= self._q_total:
                self._q_current = self._q_total
            else:
                self._q_current = max(1, min(self._q_total, qno or (done + 1)))
        self._sync_progress()

    def _finish(self, kind: str, detail: str) -> None:
        try:
            self.app._prog.finish(kind, detail)
        except Exception:
            pass
        try:
            self.app._video_stop_reason = kind
            self.app._video_stop_detail = detail
        except Exception:
            pass

    def _notify(self, summary: str, blocked: bool = False) -> None:
        try:
            self.app._notify(
                "auto", "符卡作业簿 · 超星视频任务", summary,
                force=True, avatar="reimu",
                sound="youkai_warning" if blocked else "seal_complete",
            )
        except Exception:
            pass

    def run(self) -> None:
        kind = "error"
        detail = ""
        try:
            while not self.stop.is_set():
                kind, detail = self._run_inner()
                if kind != "done":
                    break
                self.chapters_completed += 1
                if not self.auto_next:
                    detail = detail + " 自动下一节已关闭，已停下。"
                    break
                moved, next_detail = self._go_next_section()
                if not moved:
                    kind = "needs_human" if not self.stop.is_set() else "stopped"
                    detail = f"本章任务点已完成，但自动进入下一节停止：{next_detail}"
                    self._status("超星章节联合（实验室项目）：" + detail, "warn")
                    self._notify(detail, blocked=True)
                    break
                self._status(
                    f"超星章节联合（实验室项目）：{next_detail}；"
                    f"已完成 {self.chapters_completed} 个章节，继续识别新章节任务点…",
                    "ok",
                )
                if self.session is not None:
                    try:
                        self.session.close()
                    except Exception:
                        pass
                self.session = None
                self.video_cid = None
                self.course_cid = None
                self.top_cid = None
                self.video_frame_id = ""
                if self.stop.wait(1.5):
                    break
            if kind == "done" and self.stop.is_set():
                kind, detail = "stopped", "已停止"
        except Exception as exc:
            if self.stop.is_set():
                kind, detail = "stopped", "已停止刷视频"
            else:
                kind, detail = "error", str(exc)[:240] or exc.__class__.__name__
        finally:
            if self.stop.is_set() and kind not in ("stopped",):
                kind, detail = "stopped", "已停止刷视频"
            if kind != "done" and self.session is not None and self.video_cid is not None:
                try:
                    self._pause_video()
                    stopped_state = self._video_state()
                    self._sync_progress(video=stopped_state, detail="已停止" if kind == "stopped" else "任务已停止")
                except Exception:
                    pass
            if self.session is not None:
                try:
                    self.session.close()
                except Exception:
                    pass
            self._finish(kind, detail)
            try:
                self.app.q.put((self.off_event, self.gen if self.gen else getattr(self.app, "_video_gen", 0)))
            except Exception:
                pass

    def _connect(self) -> bool:
        attempts = 0
        while not self.stop.is_set():
            try:
                self._stage("connecting", "连接超星视频答题浏览器")
                self._status("超星视频任务（实验室项目）：正在连接答题浏览器…", "info")
                self.session = ChaoxingSession(
                    self.port,
                    log=lambda m: self._status("超星视频任务：" + str(m), "info"),
                ).connect()
                return True
            except Exception as exc:
                self.session = None
                attempts += 1
                if attempts >= 8:
                    self._status(
                        "超星视频任务（实验室项目）：浏览器连续 8 次连不上。请先点「张开结界」并确认端口。",
                        "err",
                    )
                    return False
                self._status(
                    f"超星视频任务（实验室项目）：还没连上浏览器（{exc}），稍后重试（{attempts}/8）…",
                    "warn",
                )
                if self.stop.wait(2.5):
                    return False
        return False

    def _eval_checked(self, cid: int, expr: str, timeout: float = 8.0) -> Any:
        if self.session is None:
            raise web.CDPError("超星浏览器尚未连接")
        return self.session.eval_context(cid, expr, timeout=timeout)

    def _find_contexts(self, wait_sec: float = 15.0) -> None:
        if self.session is None:
            raise web.CDPError("超星浏览器尚未连接")
        deadline = time.monotonic() + wait_sec
        while time.monotonic() < deadline and not self.stop.is_set():
            refs = self.session.eval_all("location.href", timeout=4.0)
            self.course_cid = None
            self.top_cid = None
            self.video_cid = None
            for item in refs:
                href = str(item.get("value") or "")
                cid = int(item.get("context_id") or 0)
                if "knowledge/cards" in href:
                    self.course_cid = cid
                elif "studentstudy" in href:
                    self.top_cid = cid
                    try:
                        self._chapter_id = str((parse_qs(urlsplit(href).query).get("chapterId") or [""])[0])
                    except Exception:
                        self._chapter_id = ""
            for item in refs:
                href = str(item.get("value") or "")
                cid = int(item.get("context_id") or 0)
                if "ananas/modules/video" not in href:
                    continue
                try:
                    value = self._eval_checked(cid, PROBE_JS, timeout=4.0)
                except Exception:
                    continue
                if isinstance(value, dict) and value.get("hasVideo"):
                    self.video_cid = cid
                    self.video_frame_id = str(item.get("frame_id") or "")
                    return
            if self.stop.wait(0.35):
                return

    def _video_state(self) -> dict[str, Any]:
        if self.video_cid is None:
            raise web.CDPError("找不到视频播放器")
        value = self._eval_checked(self.video_cid, PROBE_JS, timeout=6.0)
        if not isinstance(value, dict) or not value.get("ok"):
            raise web.CDPError("视频播放器不存在或已被页面替换")
        return value

    def _normalize_playback_rate(self) -> float:
        """只把异常倍速归一为正常 1.0x；绝不加速、不改 currentTime。

        某些浏览器 profile 会记住之前的播放速度。旧实现只在探测结果里附带
        playbackRate 却从不校验，于是页面以 1.25x/2x 播放时仍宣称“1.0x”。
        """
        if self.video_cid is None:
            return 0.0
        try:
            value = self._eval_checked(self.video_cid, NORMAL_PLAYBACK_RATE_JS, timeout=4.0)
        except Exception:
            return 0.0
        if not isinstance(value, dict) or not value.get("ok"):
            return 0.0
        try:
            return float(value.get("rate") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _course_state(self) -> dict[str, Any]:
        if self.course_cid is None:
            return {"tasks": [], "finished": False, "found": False}
        value = self._eval_checked(self.course_cid, COURSE_PROBE_JS, timeout=6.0)
        tasks = list((value or {}).get("tasks") or []) if isinstance(value, dict) else []
        return {"tasks": tasks, "finished": any(bool(t.get("finished")) for t in tasks), "found": bool(tasks)}

    def _find_blocker(self, state: dict[str, Any] | None = None) -> str:
        if state and state.get("hasPopup"):
            return "检测到视频弹题/弹窗"
        if self.session is None:
            return ""
        for item in self.session.eval_all(POPUP_PROBE_JS, timeout=3.0):
            value = item.get("value")
            if isinstance(value, dict) and value.get("blocked"):
                return str(value.get("detail") or "超星弹出窗口")
        return ""

    def _rect(self, cid: int | None, selector_js: str) -> dict[str, Any] | None:
        if cid is None:
            return None
        expr = f"(() => {{ const e = {selector_js}; if (!e) return null; const r = e.getBoundingClientRect(); return {{ x: r.x, y: r.y, w: r.width, h: r.height, left: e.clientLeft || 0, top: e.clientTop || 0 }}; }})()"
        try:
            value = self._eval_checked(int(cid), expr, timeout=4.0)
        except Exception:
            return None
        return value if isinstance(value, dict) and value.get("w", 0) > 0 and value.get("h", 0) > 0 else None

    def _trusted_click(self, video_info: dict[str, Any]) -> bool:
        """在视频控制条使用 CDP 受信任鼠标点击；坐标由嵌套 iframe 矩形相加。"""
        if self.session is None or self.video_cid is None:
            return False
        try:
            button = self._eval_checked(self.video_cid, PLAY_BUTTON_JS, timeout=4.0)
        except Exception:
            return False
        if not isinstance(button, dict) or not button.get("button"):
            return False
        btn = button["button"]
        # 尽量把播放器滚到可视区域内，再重新计算绝对坐标。
        for cid, expr in (
            (self.top_cid, "const f=document.querySelector('#iframe')||document.querySelector('iframe[src*=\"knowledge/cards\"]'); if(f) f.scrollIntoView({block:'start'});"),
            (self.course_cid, "const f=document.querySelector('iframe.ans-insertvideo-online')||document.querySelector('iframe[src*=\"ananas/modules/video\"]'); if(f) f.scrollIntoView({block:'center'});"),
        ):
            if cid is not None:
                try:
                    self._eval_checked(int(cid), f"(() => {{ {expr} return 1; }})()", timeout=4.0)
                except Exception:
                    pass
        top = self._rect(self.top_cid, "document.querySelector('#iframe') || document.querySelector('iframe[src*=\"knowledge/cards\"]')")
        parent = self._rect(self.course_cid, "document.querySelector('iframe.ans-insertvideo-online') || document.querySelector('iframe[src*=\"ananas/modules/video\"]')")
        if not top or not parent:
            return False
        x = float(top["x"]) + float(top.get("left", 0)) + float(parent["x"]) + float(parent.get("left", 0)) + float(btn["x"]) + float(btn["w"]) / 2.0
        y = float(top["y"]) + float(top.get("top", 0)) + float(parent["y"]) + float(parent.get("top", 0)) + float(btn["y"]) + float(btn["h"]) / 2.0
        try:
            ws = self.session.ws
            ws.call("Page.bringToFront", timeout=5.0)
            for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                params: dict[str, Any] = {"type": typ, "x": x, "y": y}
                if typ != "mouseMoved":
                    params.update({"button": "left", "clickCount": 1})
                    if typ == "mousePressed":
                        params["buttons"] = 1
                ws.call("Input.dispatchMouseEvent", params, timeout=5.0)
            return True
        except Exception:
            return False

    def _start_playback(self) -> bool:
        before = self._video_state()
        if not before.get("paused") and not before.get("ended"):
            return True
        self._trusted_click(before)
        if self.stop.wait(1.2):
            return False
        after = self._video_state()
        if not after.get("paused") or after.get("ended"):
            return True
        # 有些页面在用户手势后允许 video.play()；只调用播放，不伪造进度。
        if self.video_cid is not None:
            try:
                self._eval_checked(
                    self.video_cid,
                    "(() => { const v=document.querySelector('video'); if(v){ const p=v.play(); if(p && p.catch) p.catch(()=>{}); } return 1; })()",
                    timeout=4.0,
                )
            except Exception:
                pass
        if self.stop.wait(1.5):
            return False
        after2 = self._video_state()
        return (not after2.get("paused")) or bool(after2.get("ended"))

    def _wait_completion(self, timeout: float = 18.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and not self.stop.is_set():
            try:
                if self._course_state().get("finished"):
                    return True
            except Exception:
                pass
            if self.stop.wait(0.7):
                return False
        return False

    def _chapter_state(self) -> dict[str, Any]:
        if self.course_cid is None:
            return {"tasks": [], "allFinished": False, "found": False}
        value = self._eval_checked(self.course_cid, CHAPTER_TASKS_JS, timeout=6.0)
        if not isinstance(value, dict):
            return {"tasks": [], "allFinished": False, "found": False}
        tasks = list(value.get("tasks") or [])
        return {"tasks": tasks, "allFinished": bool(value.get("allFinished")), "found": bool(tasks)}

    def _find_work_context(self) -> int | None:
        if self.session is None:
            return None
        for item in self.session.eval_all("location.href", timeout=4.0):
            href = str(item.get("value") or "")
            if "doHomeWorkNew" in href or "/work/dowork" in href or "/work/doHomeWork" in href:
                return int(item.get("context_id") or 0) or None
        return None

    def _work_can_answer(self) -> tuple[int | None, dict[str, Any]]:
        cid = self._find_work_context()
        if cid is None:
            return None, {"ready": False, "count": 0, "reason": "页面没有作业答题区"}
        try:
            value = self._eval_checked(cid, WORK_READY_JS, timeout=4.0)
        except Exception as exc:
            return cid, {"ready": False, "count": 0, "reason": str(exc)[:120]}
        return cid, value if isinstance(value, dict) else {"ready": False, "count": 0}

    def _pause_video(self) -> None:
        if self.video_cid is None:
            return
        try:
            self._eval_checked(self.video_cid, PAUSE_VIDEO_JS, timeout=4.0)
        except Exception:
            pass

    def _drain_dialogs(self) -> str:
        """取消意外出现的原生 JS 对话框；返回阻断说明，空串表示没有。

        绝不自动接受未知对话框：它可能是离开页面、未保存修改或平台规则警告。
        只处理当前连接事件列表里尚未消费过的 Dialog 事件，并回传“取消”。
        """
        if self.session is None or self.session.ws is None:
            return ""
        ws = self.session.ws
        events = getattr(ws, "events", [])
        for ev in list(events):
            if ev.get("method") == "Page.javascriptDialogOpening":
                try:
                    events.remove(ev)
                except (ValueError, AttributeError):
                    pass
                params = ev.get("params") or {}
                message = " ".join(str(params.get("message") or "").split())[:80]
                try:
                    ws.call("Page.handleJavaScriptDialog", {"accept": False}, timeout=4.0)
                except Exception:
                    pass
                return f"页面弹出对话框（{message or '无文字'}），已取消并停手，请人工查看"
        return ""

    def _submit_work(self, work_cid: int) -> tuple[bool, str]:
        blocker = self._drain_dialogs()
        if blocker:
            return False, blocker
        # 进入“可能已经送出不可逆提交”的区间。此后外层只允许等待核验，
        # 不允许因为超时/异常再次进入本函数。
        self._submission_started = True
        try:
            clicked = self._eval_checked(work_cid, SUBMIT_CLICK_JS, timeout=5.0)
        except Exception as exc:
            return False, f"点击提交按钮失败：{exc}"
        if not isinstance(clicked, dict) or not clicked.get("ok"):
            error = str((clicked or {}).get("error") or "点击提交按钮失败")
            # 明确返回“找不到提交按钮”说明 JS 已完整执行且没有发生点击，
            # 此时才允许外层做一次有限重试。
            if error == "找不到提交按钮":
                self._submission_started = False
            return False, error
        confirmed = False
        tip = ""
        for _ in range(20):
            if self.stop.wait(0.4):
                return False, "已停止"
            blocker = self._drain_dialogs()
            if blocker:
                return False, blocker
            try:
                info = self._eval_checked(work_cid, CONFIRM_STATE_JS, timeout=4.0)
            except Exception:
                info = None
            if isinstance(info, dict) and info.get("visible"):
                tip = str(info.get("text") or "")
                if "未做完" in tip or "还有" in tip:
                    return False, "提交确认框提示还有未完成题目，未提交"
                r = self._eval_checked(work_cid, CONFIRM_CLICK_JS, timeout=4.0)
                if isinstance(r, dict) and r.get("ok"):
                    confirmed = True
                    break
                return False, str((r or {}).get("error") or "点击确认提交失败")
        if not confirmed:
            return False, "没有等到提交确认框"
        self._status("超星章节联合（实验室项目）：已点击提交并确认，等待任务点状态更新…", "info")
        for _ in range(50):
            if self.stop.wait(0.4):
                return False, "已停止"
            blocker = self._drain_dialogs()
            if blocker:
                return False, blocker
            try:
                chapter = self._chapter_state()
                work_tasks = [t for t in chapter.get("tasks") or [] if t.get("kind") == "work"]
                if work_tasks and all(t.get("finished") for t in work_tasks):
                    return True, "知识测试任务点已完成"
            except Exception:
                pass
        return False, "提交后 20 秒内没有等到题目任务点变成完成"

    def _handle_work_task(self) -> tuple[bool, str]:
        cid, ready = self._work_can_answer()
        if cid is None or not ready.get("ready"):
            return False, str(ready.get("reason") or "题目尚未解锁或尚未加载")
        blocker = self._drain_dialogs()
        if blocker:
            self._work_no_retry = True
            return False, blocker
        try:
            from .runner import ChaoxingRunner
            for key, value in (
                ("_web_all_done", False), ("_web_blocked", []),
                ("_web_skipped", 0),
                ("_web_ok", 0), ("_web_fail", 0),
                ("_web_stop_reason", ""), ("_web_stop_detail", ""),
            ):
                try:
                    setattr(self.app, key, value)
                except Exception:
                    pass
            self._question_reset(0)
            self._q_detail = "题目：准备读取"
            ChaoxingRunner(
                _EmbeddedAppProxy(self.app, self), self.gen,
                manage_output=False, submission_mode=True,
            ).run()
        except Exception as exc:
            self._work_no_retry = True
            return False, f"答题器异常：{type(exc).__name__}: {exc}"
        if self.stop.is_set():
            return False, "已停止"
        blocked = list(getattr(self.app, "_web_blocked", []) or [])
        if blocked or not getattr(self.app, "_web_all_done", False):
            return False, "题目没有全部填写/回读通过，未提交" + (f"（待人工题：{blocked}）" if blocked else "")
        skipped = max(0, int(getattr(self.app, "_web_skipped", 0) or 0))
        filled = max(0, int(getattr(self.app, "_web_ok", 0) or 0))
        if skipped > 0:
            # 原作答可能是用户自己的草稿，外层无权替用户交卷。
            self._work_no_retry = True
            return False, (
                f"检测到 {skipped} 题已有作答，已保留不覆盖；"
                "自动提交已取消，请人工核对后自己保存或交卷"
            )
        if self._q_total > 0 and filled < self._q_total:
            self._work_no_retry = True
            return False, f"本轮仅确认填写 {filled}/{self._q_total} 题，未自动提交"
        if self._q_total > 0:
            self._q_done = self._q_total
            self._q_current = self._q_total
            self._q_detail = "题目：已全部完成"
            self._sync_progress()
        ok, msg = self._submit_work(cid)
        if ok:
            self._remember_question_summary(filled, skipped)
        return ok, msg

    # ------------------------------------------------- 题目子进度（跨轮显示）
    @staticmethod
    def _summary_store_path() -> Path:
        """只存各章节的答题数量摘要，不存题目/答案/Cookie。"""
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / "SpellCardHomework" / "chaoxing_progress.json"

    def _read_question_summaries(self) -> dict[str, dict[str, Any]]:
        try:
            data = json.loads(self._summary_store_path().read_text(encoding="utf-8"))
            chapters = data.get("chapters") if isinstance(data, dict) else None
            return chapters if isinstance(chapters, dict) else {}
        except Exception:
            return {}

    def _remember_question_summary(self, filled: int, skipped: int) -> None:
        """提交确认成功后保存本轮数量，供关闭重开后恢复上一轮完成显示。"""
        chapter = str(self._chapter_id or "").strip()
        if not chapter or self._q_total <= 0:
            return
        try:
            path = self._summary_store_path()
            chapters = self._read_question_summaries()
            chapters[chapter] = {
                "total": int(self._q_total), "done": int(self._q_done),
                "filled": int(filled), "skipped": int(skipped),
                "updated_at": time.time(),
            }
            ordered = sorted(
                chapters.items(),
                key=lambda kv: float((kv[1] or {}).get("updated_at") or 0),
                reverse=True,
            )[:30]
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            temp.write_text(
                json.dumps({"schema": 1, "chapters": dict(ordered)}, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temp, path)
        except Exception:
            pass

    def _restore_question_summary(self, chapter: dict[str, Any]) -> None:
        """题目点已完成且本轮没开新答题时，恢复上一轮的 N/N 子进度。"""
        tasks = list(chapter.get("tasks") or [])
        work = [t for t in tasks if t.get("kind") == "work"]
        if not work or any(not t.get("finished") for t in work):
            return
        if self._q_total > 0:
            return
        chapter_id = str(self._chapter_id or "").strip()
        rec = self._read_question_summaries().get(chapter_id) if chapter_id else None
        if not isinstance(rec, dict):
            return
        try:
            total = max(0, int(rec.get("total") or 0))
            done = max(0, min(total, int(rec.get("done") or 0)))
            filled = max(0, min(done, int(rec.get("filled") or 0)))
            skipped = max(0, int(rec.get("skipped") or 0))
        except (TypeError, ValueError):
            return
        if total <= 0:
            return
        self._q_total = total
        self._q_done = done
        self._q_current = done
        self._q_ok = filled
        self._q_failed = 0
        self._q_blocked = 0
        self._q_skipped = skipped
        self._q_blocked_ids = []
        self._q_detail = "上一轮已完成并提交"

    def _work_retry_allowed(self, work_attempts: int) -> bool:
        """题目处理失败后是否还允许整轮重试。

        提交按钮一旦可能已经被点到，或者拦截是确定性的（已有作答/意外
        对话框/未知结构），就绝不再来一遍；只有明确的提交前临时失败且
        次数未满时才允许有限重试。
        """
        if self._submission_started or self._work_no_retry:
            return False
        return int(work_attempts) < 2

    def _chapter_identity(self) -> dict[str, str]:
        if self.session is None:
            return {}
        for item in self.session.eval_all(
            "({ url: String(location.href || ''), cur: String((document.querySelector('#curChapterId') || {}).value || '') })",
            timeout=4.0,
        ):
            value = item.get("value")
            if isinstance(value, dict) and "studentstudy" in str(value.get("url") or ""):
                return {"url": str(value.get("url") or ""), "cur": str(value.get("cur") or "")}
        return {}

    def _go_next_section(self) -> tuple[bool, str]:
        if self.session is None:
            return False, "浏览器连接已断开，无法进入下一节"
        try:
            chapter = self._chapter_state()
        except Exception as exc:
            return False, f"进入下一节前读取任务点失败：{exc}"
        tasks = list(chapter.get("tasks") or [])
        if not tasks or not chapter.get("allFinished"):
            return False, "当前章节仍有任务点未完成，拒绝进入下一节"
        before = self._chapter_identity()
        if not before:
            return False, "找不到学习页面顶层，无法点击下一节"
        top_cid = self.top_cid
        if top_cid is None:
            try:
                self._find_contexts(wait_sec=5.0)
            except Exception:
                pass
            top_cid = self.top_cid
        if top_cid is None:
            return False, "找不到学习页面顶层上下文"
        try:
            clicked = self._eval_checked(int(top_cid), NEXT_SECTION_CLICK_JS, timeout=6.0)
        except Exception as exc:
            return False, f"点击下一节失败：{exc}"
        if not isinstance(clicked, dict) or not clicked.get("ok"):
            return False, str((clicked or {}).get("reason") or "点击下一节失败")
        self._status(
            f"超星章节联合（实验室项目）：本章全部任务点已完成，已点击『下一节』"
            f"（{str(clicked.get('onclick') or '')[:120]}），等待页面加载…",
            "info",
        )
        self._prog_update(detail="本章任务点已完成，已点击下一节，等待页面加载…")
        for _ in range(50):
            if self.stop.wait(0.5):
                return False, "已停止"
            try:
                # 只观察本次已经锁定的 CDP 页面（session.ws 绑定单一 page
                # target）。旧实现枚举该端口上的所有标签，会把另一个早已
                # 打开的章节误当成“点击后页面发生了变化”，随后重连甚至
                # 切到错误的标签。
                refs = self.session.eval_all("location.href", timeout=4.0)
                urls = []
                for item in refs:
                    value = item.get("value") if isinstance(item, dict) else ""
                    if isinstance(value, str) and "studentstudy" in value:
                        urls.append(value)
            except Exception:
                urls = []
            for url in urls:
                if url and url != before.get("url"):
                    cur = ""
                    try:
                        from urllib.parse import parse_qs, urlsplit
                        cur = str((parse_qs(urlsplit(url).query).get("chapterId") or [""])[0])
                    except Exception:
                        pass
                    if cur and cur == str(before.get("cur") or ""):
                        # 只有 URL 变化但 chapterId 未变（可能只是锚点/参数
                        # 抖动）不算进入了新章节。
                        continue
                    return True, f"已进入下一节（chapterId={cur or '未知'}）"
        return False, "点击下一节后 20 秒内页面没有变化，已停下"

    def _run_inner(self) -> tuple[str, str]:
        """低风险章节联合模式：1x 正常播放当前视频，同时完成下方题目任务点。"""
        # 新一轮章节的不可逆动作/重试边界必须重新开始；同一章节内的两次
        # 题目处理尝试仍共享这两个标志，避免提交结果未知时重复点击。
        self._submission_started = False
        self._work_no_retry = False
        if not self._connect() or self.session is None:
            return ("stopped" if self.stop.is_set() else "disconnected", "超星章节联合模式未连接到浏览器")
        top_url = self.session.top_url()
        if "studentstudy" not in top_url and "/knowledge/cards" not in top_url:
            msg = "请先在超星答题浏览器里打开一个章节页面（学习页面）。"
            self._status("超星章节联合（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        try:
            if not (getattr(self.app._prog, "running", False)
                    and getattr(self.app._prog, "mode", "") == "chaoxing"):
                self.app._prog.start(total=1, resume=False, mode="chaoxing")
        except Exception:
            pass
        self._question_reset(0)
        self._stage("reading", "识别当前章节的任务点")
        self._sync_progress(detail="识别当前章节任务点")
        self._status("超星章节联合（实验室项目）：正在识别当前章节的视频任务和题目任务…", "info")
        self._find_contexts()
        if self.stop.is_set():
            return "stopped", "已停止"
        if self.course_cid is None:
            msg = "没有找到章节任务点状态，无法判断视频和题目是否完成。"
            self._status("超星章节联合（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        try:
            chapter = self._chapter_state()
        except Exception as exc:
            msg = f"读取章节任务点失败：{exc}"
            self._status("超星章节联合（实验室项目）：" + msg, "err")
            return "needs_human", msg
        tasks = list(chapter.get("tasks") or [])
        self._restore_question_summary(chapter)
        self._sync_progress(chapter=chapter, detail="已识别当前章节任务点")
        if not tasks:
            msg = "当前页面没有识别到章节任务点。"
            self._status("超星章节联合（实验室项目）：" + msg, "warn")
            return "needs_human", msg
        video_tasks = [t for t in tasks if t.get("kind") == "video"]
        work_tasks = [t for t in tasks if t.get("kind") == "work"]
        other_open = [t for t in tasks if t.get("kind") not in ("video", "work") and not t.get("finished")]
        if other_open:
            msg = "当前章节还有实验室暂不支持的其它任务点，联合模式先停下。"
            self._status("超星章节联合（实验室项目）：" + msg, "warn")
            return "needs_human", msg
        video_open = any(not t.get("finished") for t in video_tasks)
        work_open = any(not t.get("finished") for t in work_tasks)
        if not video_open and not work_open:
            self._pause_video()
            msg = (
                "当前章节全部任务点都已完成，准备自动进入下一节。"
                if self.auto_next else
                "当前章节的视频任务点和题目任务点都已完成，不需要再处理；自动下一节已关闭。"
            )
            self._status("超星章节联合（实验室项目）：" + msg, "ok")
            self._notify(msg, blocked=False)
            return "done", msg
        if video_open and self.video_cid is None:
            msg = "当前页有未完成的视频任务，但没有找到视频播放器。请等待加载或刷新页面后再试。"
            self._status("超星章节联合（实验室项目）：" + msg, "warn")
            return "needs_human", msg
        parts = []
        parts.append(f"视频任务 {sum(1 for t in video_tasks if t.get('finished'))}/{len(video_tasks)} 完成")
        parts.append(f"题目任务 {sum(1 for t in work_tasks if t.get('finished'))}/{len(work_tasks)} 完成")
        self._status(
            "超星章节联合（实验室项目）：识别到本章节 "
            + "，".join(parts)
            + "。只正常播放当前视频并处理本页题目；全部任务点完成后停下。",
            "info",
        )

        state: dict[str, Any] = {}
        wall_start = time.monotonic()
        last_progress_wall = wall_start
        last_time = 0.0
        last_log = 0.0
        last_press = 0.0
        paused_retries = 0
        work_attempts = 0
        work_wait_since: float | None = None
        if video_open:
            state = self._video_state()
            rate = float(state.get("playbackRate") if state.get("playbackRate") is not None else 1.0)
            if abs(rate - 1.0) > 0.05:
                normalized = self._normalize_playback_rate()
                if abs(normalized - 1.0) > 0.05:
                    msg = f"视频播放速度异常（实测 {normalized:.2f}x），已停下，请人工把播放器恢复为 1.0x。"
                    self._status("超星章节联合（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
                self._status(
                    f"超星章节联合（实验室项目）：检测到播放速度为 {rate:.2f}x，已恢复为 1.0x 正常播放。",
                    "info",
                )
                state = self._video_state()
            duration = float(state.get("duration") or 0.0)
            current = float(state.get("currentTime") or 0.0)
            last_time = current
            self._sync_progress(
                chapter=chapter, video=state,
                detail=f"视频 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}",
            )
            self._status(
                f"超星章节联合（实验室项目）：当前视频时长 {_fmt_time(duration) if duration else '加载中'}，"
                f"已看 {_fmt_time(current)}，按 1.0x 正常播放。",
                "info",
            )
            blocker = self._find_blocker(state)
            if blocker:
                msg = f"{blocker}，视频没有开始。请人工处理后重试。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            if state.get("paused") and not self._start_playback():
                msg = "视频没有开始播放（可能被浏览器自动播放限制、弹题或验证拦住）。请人工点一次播放或处理后重试。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            last_progress_wall = time.monotonic()
            last_log = time.monotonic()
            self._sync_progress(
                chapter=chapter, video=self._video_state(),
                detail="视频正在 1.0x 播放",
            )

        while not self.stop.is_set():
            now = time.monotonic()
            try:
                chapter = self._chapter_state()
            except Exception as exc:
                msg = f"读取任务点状态失败：{exc}"
                self._status("超星章节联合（实验室项目）：" + msg, "err")
                return "needs_human", msg
            tasks = list(chapter.get("tasks") or [])
            other_open = [t for t in tasks if t.get("kind") not in ("video", "work") and not t.get("finished")]
            if other_open:
                msg = "当前章节出现了暂不支持的其它任务点，已停下。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                return "needs_human", msg
            video_open = any(t.get("kind") == "video" and not t.get("finished") for t in tasks)
            work_open = any(t.get("kind") == "work" and not t.get("finished") for t in tasks)
            self._sync_progress(chapter=chapter)
            if not video_open and not work_open:
                self._pause_video()
                msg = (
                    "当前章节全部任务点都已完成（视频任务点 + 题目任务点），准备自动进入下一节。"
                    if self.auto_next else
                    "当前章节全部任务点都已完成（视频任务点 + 题目任务点）。已停在本题页，没有自动翻到下一节。"
                )
                self._status("超星章节联合（实验室项目）：" + msg, "ok")
                self._notify(msg, blocked=False)
                return "done", msg
            if video_open and self.video_cid is None:
                msg = "视频播放器消失了，已停下。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                return "needs_human", msg

            # 下方题目任务点：若已解锁就立刻作答；做题时视频继续在浏览器中真实播放。
            if work_open and work_attempts < 2:
                _work_cid, ready = self._work_can_answer()
                if ready.get("ready"):
                    work_wait_since = None
                    if video_open:
                        self._status("超星章节联合（实验室项目）：视频正在播放，同时处理下方题目任务点…", "info")
                    else:
                        self._status("超星章节联合（实验室项目）：视频任务点已完成，继续处理下方题目任务点…", "info")
                    self._sync_progress(
                        chapter=chapter,
                        detail="视频正在播放，同时处理下方题目" if video_open else "视频已完成，正在处理下方题目",
                    )
                    ok, detail = self._handle_work_task()
                    work_attempts += 1
                    if ok:
                        self._status(
                            "超星章节联合（实验室项目）：下方题目已填写、回读并通过普通知识测试提交；"
                            "任务点状态已更新。",
                            "ok",
                        )
                        work_wait_since = None
                        self._sync_progress(
                            chapter=chapter,
                            detail="题目任务已完成，继续播放视频" if video_open else "题目任务已完成，等待章节状态更新",
                        )
                    else:
                        self._status(
                            f"超星章节联合（实验室项目）：下方题目第 {work_attempts}/2 次处理没有完成：{detail}",
                            "warn",
                        )
                        if self._submission_started:
                            # 已经进入点击提交/确认的不可逆区间：只能提示人工
                            # 核对，绝不能把超时当作失败再点一次。
                            self._pause_video()
                            msg = (
                                "提交/确认操作已经发出，但未能在限时内确认任务点完成；"
                                f"已停止自动重试，请到浏览器核对是否已提交（{detail}）。"
                            )
                            self._notify(msg, blocked=True)
                            return "needs_human", msg
                        if not self._work_retry_allowed(work_attempts):
                            self._pause_video()
                            self._notify("下方题目处理失败，已暂停视频，请人工查看。", blocked=True)
                            return "needs_human", f"下方题目处理失败：{detail}"
                        if self.stop.wait(2.0):
                            break
                        continue
                elif not video_open:
                    if work_wait_since is None:
                        work_wait_since = time.monotonic()
                    elif time.monotonic() - work_wait_since > 25.0:
                        msg = "视频任务点已完成，但下方题目 25 秒内仍没有变为可作答状态，已停下。"
                        self._status("超星章节联合（实验室项目）：" + msg, "warn")
                        return "needs_human", msg

            if not video_open:
                # 视频任务点已完成，不必继续占用带宽；处理剩余题目/等待状态更新。
                self._pause_video()
                self._sync_progress(chapter=chapter, detail="视频任务已完成，等待剩余题目/状态更新")
                if self.stop.wait(1.0):
                    break
                continue

            state = self._video_state()
            try:
                rate = float(state.get("playbackRate") if state.get("playbackRate") is not None else 1.0)
            except (TypeError, ValueError):
                rate = 0.0
            if abs(rate - 1.0) > 0.05:
                normalized = self._normalize_playback_rate()
                if abs(normalized - 1.0) > 0.05:
                    self._pause_video()
                    msg = f"视频播放速度异常（实测 {normalized:.2f}x），无法保持 1.0x，已停下。"
                    self._status("超星章节联合（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
                state = self._video_state()
                state["playbackRate"] = normalized
            duration = float(state.get("duration") or 0.0)
            current = float(state.get("currentTime") or 0.0)
            self._sync_progress(
                chapter=chapter, video=state,
                detail=f"视频 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}",
            )
            if state.get("hasPopup"):
                self._pause_video()
                msg = "检测到视频弹题/弹窗，已暂停视频并停下。请人工处理后重新点刷视频。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            blocker = self._find_blocker(state)
            if blocker:
                self._pause_video()
                msg = f"检测到{blocker}，已停下。请人工处理后重新点刷视频。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            try:
                chapter = self._chapter_state()
                if not any(t.get("kind") == "video" and not t.get("finished") for t in chapter.get("tasks") or []):
                    # 视频任务点刚完成：暂停视频，回到循环顶部处理剩余题目。
                    self._pause_video()
                    if self.stop.wait(0.4):
                        break
                    continue
            except Exception as exc:
                msg = f"读取任务点状态失败：{exc}"
                self._status("超星章节联合（实验室项目）：" + msg, "err")
                return "needs_human", msg
            if state.get("ended") or (duration > 0 and current >= duration - 0.6):
                if self._wait_completion():
                    continue
                msg = "视频已经到结尾，但页面任务点还没有显示完成。请人工查看页面状态。"
                self._status("超星章节联合（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            if current > last_time + 0.05:
                last_time = current
                last_progress_wall = now
                paused_retries = 0
            if state.get("paused"):
                if now - last_press > 3.5 and paused_retries < 2:
                    self._stage("reading", f"恢复播放 {paused_retries + 1}/2")
                    self._start_playback()
                    last_press = time.monotonic()
                    paused_retries += 1
                elif now - last_press > 8.0 and paused_retries >= 2:
                    msg = "视频被页面暂停且两次恢复播放都无效，可能遇到弹题、验证、切屏检测或人工暂停。已停下，请人工查看。"
                    self._status("超星章节联合（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
            else:
                last_press = now
                if now - last_progress_wall > 30.0:
                    msg = "视频超过 30 秒没有进度，可能在缓冲、网络异常或遇到页面限制。已停下，请人工查看。"
                    self._status("超星章节联合（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
                if duration <= 0 and now - wall_start > 45.0:
                    msg = "视频元数据超过 45 秒仍未加载，已停下，请检查网络或页面。"
                    self._status("超星章节联合（实验室项目）：" + msg, "warn")
                    return "needs_human", msg
            if now - last_log >= 15.0:
                last_log = now
                self._stage("reading", f"视频 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}")
                self._status(
                    f"超星章节联合（实验室项目）：正在播放 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}。",
                    "info",
                )
            if duration > 0 and now - wall_start > duration * 1.5 + 180.0:
                msg = "视频耗时超过安全上限，已停下，请检查页面是否卡住。"
                self._status("超星章节联合（实验室项目）：" + msg, "err")
                return "needs_human", msg
            if self.stop.wait(1.0):
                break
        return "stopped", "已停止"

    def _run_inner_legacy(self) -> tuple[str, str]:
        if not self._connect() or self.session is None:
            return ("stopped" if self.stop.is_set() else "disconnected", "超星视频任务未连接到浏览器")
        top_url = self.session.top_url()
        if "studentstudy" not in top_url and "/knowledge/cards" not in top_url:
            msg = "请先在超星答题浏览器里打开一个带视频的章节页面（学习页面）。"
            self._status("超星视频任务（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        try:
            self.app._prog.start(total=1, resume=False)
        except Exception:
            pass
        self._stage("reading", "识别当前视频任务")
        self._status("超星视频任务（实验室项目）：正在识别当前视频和任务点…", "info")
        self._find_contexts()
        if self.stop.is_set():
            return "stopped", "已停止刷视频"
        if self.video_cid is None:
            msg = "当前页没有找到超星视频播放器。请进入带视频的章节页面，等待视频加载后再点刷视频。"
            self._status("超星视频任务（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        if self.course_cid is None:
            msg = "找到了视频，但没有找到章节任务点状态，无法确认完成情况。"
            self._status("超星视频任务（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        try:
            cs = self._course_state()
        except Exception as exc:
            msg = f"读取章节任务点失败：{exc}"
            self._status("超星视频任务（实验室项目）：" + msg, "err")
            return "needs_human", msg
        if cs.get("finished"):
            msg = "当前视频任务点已经标记完成，不需要再刷。"
            self._status("超星视频任务（实验室项目）：" + msg, "ok")
            self._notify(msg, blocked=False)
            return "done", msg
        state = self._video_state()
        duration = float(state.get("duration") or 0.0)
        current = float(state.get("currentTime") or 0.0)
        self._status(
            f"超星视频任务（实验室项目）：找到当前视频，时长 {_fmt_time(duration) if duration else '加载中'}，"
            f"已看 {_fmt_time(current)}；只播放当前视频，不提交测验。",
            "info",
        )
        blocker = self._find_blocker(state)
        if blocker:
            msg = f"{blocker}，视频没有开始。请人工处理后重新点刷视频。"
            self._status("超星视频任务（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg
        if not self._start_playback():
            msg = "视频没有开始播放（可能被浏览器自动播放限制、弹题或验证拦住）。请人工点一次播放或处理后重试。"
            self._status("超星视频任务（实验室项目）：" + msg, "warn")
            self._notify(msg, blocked=True)
            return "needs_human", msg

        wall_start = time.monotonic()
        last_progress_wall = wall_start
        last_time = float(self._video_state().get("currentTime") or 0.0)
        last_log = wall_start
        last_press = 0.0
        paused_retries = 0
        while not self.stop.is_set():
            now = time.monotonic()
            state = self._video_state()
            duration = float(state.get("duration") or 0.0)
            current = float(state.get("currentTime") or 0.0)
            if state.get("hasPopup"):
                msg = "检测到视频弹题/弹窗，已暂停视频并停下。请人工完成弹题后重新点刷视频。"
                self._status("超星视频任务（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            blocker = self._find_blocker(state)
            if blocker:
                msg = f"检测到{blocker}，已停下。请人工处理后重新点刷视频。"
                self._status("超星视频任务（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            try:
                cs = self._course_state()
                if cs.get("finished"):
                    msg = f"当前视频任务点已标记完成（看到 {_fmt_time(current)} / {_fmt_time(duration) or '时长未知'}），每节只处理当前视频，不会自动提交测验或翻页。"
                    self._status("超星视频任务（实验室项目）：" + msg, "ok")
                    self._notify(msg, blocked=False)
                    return "done", msg
            except Exception as exc:
                msg = f"读取任务点状态失败：{exc}"
                self._status("超星视频任务（实验室项目）：" + msg, "err")
                return "needs_human", msg
            if state.get("ended") or (duration > 0 and current >= duration - 0.6):
                if self._wait_completion():
                    msg = f"视频已播放结束（{_fmt_time(duration)}），当前任务点已标记完成。只处理了当前视频，没有提交测验或翻页。"
                    self._status("超星视频任务（实验室项目）：" + msg, "ok")
                    self._notify(msg, blocked=False)
                    return "done", msg
                msg = "视频已经到结尾，但页面任务点还没有显示完成。请人工查看页面状态。"
                self._status("超星视频任务（实验室项目）：" + msg, "warn")
                self._notify(msg, blocked=True)
                return "needs_human", msg
            if current > last_time + 0.05:
                last_time = current
                last_progress_wall = now
                paused_retries = 0
            if state.get("paused"):
                if now - last_press > 3.5 and paused_retries < 2:
                    self._stage("reading", f"恢复播放 {paused_retries + 1}/2")
                    self._start_playback()
                    last_press = time.monotonic()
                    paused_retries += 1
                elif now - last_press > 8.0 and paused_retries >= 2:
                    msg = "视频被页面暂停且两次恢复播放都无效，可能遇到弹题、验证、切屏检测或人工暂停。已停下，请人工查看。"
                    self._status("超星视频任务（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
            else:
                last_press = now
                if now - last_progress_wall > 30.0:
                    msg = "视频超过 30 秒没有进度，可能在缓冲、网络异常或遇到页面限制。已停下，请人工查看。"
                    self._status("超星视频任务（实验室项目）：" + msg, "warn")
                    self._notify(msg, blocked=True)
                    return "needs_human", msg
                if duration <= 0 and now - wall_start > 45.0:
                    msg = "视频元数据超过 45 秒仍未加载，已停下，请检查网络或页面。"
                    self._status("超星视频任务（实验室项目）：" + msg, "warn")
                    return "needs_human", msg
            if now - last_log >= 15.0:
                last_log = now
                self._stage("reading", f"视频 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}")
                self._status(
                    f"超星视频任务（实验室项目）：正在播放 {_fmt_time(current)} / {_fmt_time(duration) if duration else '加载中'}。",
                    "info",
                )
            if duration > 0 and now - wall_start > duration * 1.5 + 180.0:
                msg = "视频耗时超过安全上限，已停下，请检查页面是否卡住。"
                self._status("超星视频任务（实验室项目）：" + msg, "err")
                return "needs_human", msg
            if self.stop.wait(1.0):
                break
        return "stopped", "已停止刷视频"
