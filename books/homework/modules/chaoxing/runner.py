"""超星学习通（实验室项目）的工作线程。

一次「开始退治」只处理当前答题页：
读取题目 -> 现有模型作答 -> 填写 -> 回读校验 -> 收工。
默认只填写，不点击保存/提交/交卷，也不自动翻页。
"""
from __future__ import annotations

import time
from typing import Any

from . import dom, fonts, solver
from .session import ChaoxingSession, is_chaoxing_url


_PAGE_LABELS = {
    "chapter_quiz": "章节测验",
    "work": "独立作业",
    "exam": "考试辅助",
}

_SUPPORTED = ("single", "multiple", "judgement", "fill", "text")


class ChaoxingRunner:
    def __init__(
        self, app, gen: int = 0, manage_output: bool = True,
        *, submission_mode: bool = False,
    ) -> None:
        self.app = app
        self.gen = gen
        self.manage_output = bool(manage_output)
        # submission_mode=True 表示本引擎正被章节联合模式调用：本引擎仍只负责
        # 读题/填写/回读，提交由外层在核对后完成。此时提示语不能再宣称“不提交”。
        self.submission_mode = bool(submission_mode)
        self.stop = app.web_stop
        self.ctx = dict(getattr(app, "_web_ctx", {}) or {})
        self.port = int(getattr(app, "_web_port", 0) or 0)
        self.cfg = dict(getattr(app, "cfg", {}) or {})
        self.session: ChaoxingSession | None = None
        try:
            self.max_retries = max(0, min(5, int(self.cfg.get("chaoxing_max_retries") or 0)))
        except Exception:
            self.max_retries = 2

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

    def _reason(self, reason: str, detail: str = "") -> None:
        try:
            self.app._web_stop_reason = reason
            self.app._web_stop_detail = detail
            if reason == "error":
                self.app._web_round_failed = True
        except Exception:
            pass

    def _observe(
        self, qno: int, total: int, filled: int, failed: int, blocked: list[int],
        already: int = 0,
    ) -> None:
        try:
            self.app._prog.observe(
                qno=max(0, int(qno)), total=total, blocked=blocked,
                kind="chaoxing", ok=int(filled), fail=int(failed),
                already=max(0, int(already or 0)),
            )
        except Exception:
            pass

    def run(self) -> None:
        attempts = 0
        try:
            while not self.stop.is_set():
                if self.gen and self.gen != getattr(self.app, "_web_gen", 0):
                    break
                if self.session is None:
                    try:
                        self._stage("connecting", "连接超星学习通答题浏览器")
                        self._status("超星学习通（实验室项目）：正在连接答题浏览器…", "info")
                        self.session = ChaoxingSession(
                            self.port,
                            log=lambda m: self._status("超星学习通：" + str(m), "info"),
                        ).connect()
                        self._status("超星学习通（实验室项目）：浏览器已连接，正在识别当前页…", "ok")
                        attempts = 0
                    except Exception as exc:
                        self.session = None
                        attempts += 1
                        if attempts >= 8:
                            self._reason("disconnected", f"超星浏览器连续 {attempts} 次连不上")
                            self._status("紫：超星答题浏览器连续 8 次连不上，实验室模式先停了。检查浏览器和端口后再开。", "err")
                            break
                        self._status(
                            f"超星学习通（实验室项目）：还没连上浏览器（{exc}）——"
                            f"请先点「张开结界」并进入学习通答题页，稍后重试（{attempts}/8）…",
                            "warn",
                        )
                        if self.stop.wait(2.5):
                            break
                        continue
                try:
                    self._process_current_page()
                except Exception as exc:
                    if self.stop.is_set():
                        self._reason("stopped", "用户停止")
                    else:
                        detail = str(exc)[:240] or exc.__class__.__name__
                        self._reason("error", detail)
                        self._status(f"超星学习通（实验室项目）出错：{detail}", "err")
                break
        finally:
            if self.session is not None:
                try:
                    self.session.close()
                except Exception:
                    pass
            if self.stop.is_set() and not getattr(self.app, "_web_stop_reason", ""):
                self._reason("stopped", "用户停止")
            if self.manage_output:
                try:
                    self.app._finish_progress(self.gen)
                except Exception:
                    pass
                try:
                    self.app.q.put(("web_off", self.gen if self.gen else getattr(self.app, "_web_gen", 0)))
                except Exception:
                    pass

    def _notify(self, summary: str, blocked: bool = False) -> None:
        try:
            self.app._notify(
                "auto", "符卡作业簿 · 超星学习通", summary,
                force=True, avatar="reimu",
                sound="youkai_warning" if blocked else "seal_complete",
            )
        except Exception:
            pass

    def _process_current_page(self) -> None:
        session = self.session
        if session is None:
            return
        top_url = session.top_url()
        if ("passport2.chaoxing.com/login" in top_url
                or ("/login" in top_url and is_chaoxing_url(top_url))):
            msg = "还没有登录学习通。请先在答题浏览器里手动登录，并打开到章节测验/作业/考试页面，再点开始。"
            self._reason("needs_human", msg)
            self._status("超星学习通（实验室项目）：" + msg, "warn")
            return

        self._stage("reading", "识别超星当前页面")
        font_maps: dict[int, dict[str, str]] = {}
        results = dom.extract_all(session)
        if not results:
            time.sleep(0.35)
            results = dom.extract_all(session)
        encrypted_ids = [
            int(r["context_id"]) for r in results
            if isinstance(r.get("value"), dict) and r["value"].get("encrypted_font")
        ]
        if encrypted_ids:
            self._stage("reading", "本地还原超星混淆字体")
            self._status("超星学习通（实验室项目）：检测到 font-cxsecret 混淆字体，正在本地还原字形（不额外联网）…", "info")
            for cid in encrypted_ids:
                mapping, error = fonts.decrypt_context(session, cid)
                if not mapping:
                    msg = f"超星混淆字体还原失败：{error or '未知原因'}。请手动完成这一页或换一页重试。"
                    self._reason("needs_human", msg)
                    self._status("超星学习通（实验室项目）：" + msg, "warn")
                    return
                font_maps[cid] = mapping
            results = dom.extract_all(session, font_maps)
            self._status(
                "超星学习通（实验室项目）：已还原当前页混淆字形，继续读取题目。",
                "ok",
            )
        best = dom.best_result(results)
        if best is None:
            msg = "当前页没有识别到可作答的超星题目。请先手动打开章节测验、独立作业或考试预览答题页，再点开始。"
            self._reason("needs_human", msg)
            self._status("超星学习通（实验室项目）：" + msg, "warn")
            return
        ctx_id = int(best["context_id"])
        data = best["value"]
        questions = list(data.get("questions") or [])
        page_label = _PAGE_LABELS.get(str(data.get("page") or ""), "超星页面")
        if data.get("page") == "chapter_quiz" and "/work/" in str(data.get("url") or "").lower():
            page_label = "作业/知识测试"
        if not questions:
            msg = "当前页没有可作答的题目。"
            self._reason("needs_human", msg)
            self._status("超星学习通（实验室项目）：" + msg, "warn")
            return

        total = len(questions)
        try:
            self.app._web_question = total
            self.app._web_ok = 0
            self.app._web_fail = 0
            self.app._web_blocked = []
            self.app._web_skipped = 0
            self.app._web_all_done = False
            self.app._prog.start(total=total, resume=False)
        except Exception:
            pass
        filled = 0
        already = 0
        if self.submission_mode:
            self._status(
                f"超星学习通（实验室项目）：当前页为{page_label}，共 {total} 题；"
                "正在读取、填写并回读，提交由章节联合模式在整页核对通过后处理。",
                "info",
            )
        else:
            self._status(f"超星学习通（实验室项目）：当前页为{page_label}，共 {total} 题；只填写，不提交。", "info")
        blocked: list[int] = []
        for idx, original_q in enumerate(questions, start=1):
            if self.stop.is_set():
                self._reason("stopped", "用户停止")
                return
            q = dict(original_q)
            qid = str(q.get("id") or idx)
            kind = str(q.get("kind") or "")
            self._observe(idx, total, filled, len(blocked), blocked, already=already)
            if kind not in _SUPPORTED:
                blocked.append(idx)
                self._status(
                    f"超星学习通（实验室项目）：第 {qid} 题是暂不支持的题型"
                    f"（{q.get('type_code')}），已留给人工。",
                    "warn",
                )
                continue
            if dom.is_answered(q):
                already += 1
                self._status(f"超星学习通（实验室项目）：第 {qid} 题已有作答，保留不覆盖。", "info")
                continue
            self._stage("thinking", f"第 {qid} 题：向式神求证")
            self._observe(idx, total, filled, len(blocked), blocked, already=already)
            answer, err = solver.solve_with_model(
                self.app, self.ctx, q, max_retries=self.max_retries,
                on_status=lambda attempt, qid=qid, already=already: self._observe(
                    idx, total, filled, len(blocked), blocked, already=already
                ),
            )
            if self.stop.is_set():
                self._reason("stopped", "用户停止")
                return
            if not answer:
                blocked.append(idx)
                self._status(f"超星学习通（实验室项目）：第 {qid} 题没有拿到可用答案——{err}", "warn")
                self._observe(idx, total, filled, len(blocked), blocked, already=already)
                continue

            ok_fill = False
            last_reason = ""
            current_q = q
            for attempt in range(2):
                if self.stop.is_set():
                    break
                actions = dom.build_actions(current_q, answer)
                self._stage("filling", f"第 {qid} 题：填写并回读（{attempt + 1}/2）")
                if actions:
                    dom.apply_actions(session, ctx_id, actions)
                if self.stop.wait(0.35):
                    break
                fresh = dom.extract_context(session, ctx_id, font_maps.get(ctx_id))
                if not fresh or (fresh.get("encrypted_font") and not font_maps.get(ctx_id)):
                    last_reason = "回读页面失败或字体发生变化"
                    break
                fresh_questions = fresh.get("questions") or []
                q2 = next(
                    (x for x in fresh_questions if x.get("root_id") == q.get("root_id")),
                    None,
                )
                if q2 is None and idx - 1 < len(fresh_questions):
                    q2 = fresh_questions[idx - 1]
                if q2 is None:
                    last_reason = "回读时找不到这道题"
                    break
                current_q = q2
                verified, reason = dom.verify_question(q2, answer)
                if verified:
                    ok_fill = True
                    break
                last_reason = reason
            if self.stop.is_set():
                self._reason("stopped", "用户停止")
                return
            if ok_fill:
                filled += 1
                try:
                    self.app._web_ok = filled
                except Exception:
                    pass
                self._status(f"超星学习通（实验室项目）：第 {qid} 题已填写并回读核对。", "ok")
            else:
                blocked.append(idx)
                try:
                    self.app._web_fail = len(blocked)
                except Exception:
                    pass
                self._status(
                    f"超星学习通（实验室项目）：第 {qid} 题填写后回读不一致（{last_reason}），请人工检查。",
                    "warn",
                )
            self._observe(idx, total, filled, len(blocked), blocked, already=already)

        if self.stop.is_set():
            self._reason("stopped", "用户停止")
            return
        # 把“已有作答而跳过”的题也计入已处理，否则最后一题恰好是跳过时
        # 联合进度条会永远停在 N-1/N。already 与 filled 分列，外层可据此
        # 判断是否允许自动提交。
        self._observe(total, total, filled, len(blocked), blocked, already=already)
        blocked_text = "、".join(str(n) for n in blocked)
        if blocked:
            summary = (
                f"已填写 {filled} 题，原有作答跳过 {already} 题，{len(blocked)} 题需人工处理"
                f"（第 {blocked_text} 题）。"
            )
            if not self.submission_mode:
                summary += "本模式只填写、不保存、不提交；请自己核对后操作。"
            self._reason("", summary)
            self._status("超星学习通（实验室项目）：" + summary, "warn")
            if self.manage_output:
                self._notify(summary, blocked=True)
        else:
            if filled:
                summary = (
                    f"已填写 {filled} 题，原有作答跳过 {already} 题，"
                    "本轮填写的答案全部回读通过。"
                )
            else:
                summary = f"本轮未填写新答案，原有作答跳过 {already} 题，均保持原样。"
            if not self.submission_mode:
                summary += "本模式只填写、不保存、不提交；请自己核对后保存或交卷。"
            self._reason("", summary)
            self._status("超星学习通（实验室项目）：" + summary, "ok")
            if self.manage_output:
                self._notify(summary, blocked=False)
        try:
            self.app._web_ok = filled
            self.app._web_fail = len(blocked)
            self.app._web_blocked = list(blocked)
            self.app._web_skipped = already
            self.app._web_all_done = True
            self.app._web_stop_detail = summary
        except Exception:
            pass
