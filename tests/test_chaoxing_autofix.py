"""Regression tests for the Chaoxing automated chapter flow.

These tests deliberately drive the real embedded ChaoxingRunner through the
real _EmbeddedAppProxy/_EmbeddedProgress adapter. The earlier bug
"'_EmbeddedProgress' object has no attribute '_question_reset'" happened
exactly at that boundary, so testing the pieces separately was not enough.
No browser, network, account, or model call is used.
"""
from __future__ import annotations

import os
import queue
import sys
import tempfile
import threading
import unittest
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
HOMEWORK_ROOT = ROOT / "books" / "homework"
if str(HOMEWORK_ROOT) not in sys.path:
    sys.path.insert(0, str(HOMEWORK_ROOT))

from modules import auto_progress  # noqa: E402
from modules.chaoxing import dom, runner, solver, video  # noqa: E402


def _page(*, selected=(False,), two=False):
    """Build an extracted work-page snapshot without touching any real site."""
    qs = []
    for i, chosen in enumerate(selected, start=1):
        qs.append({
            "root_id": f"q{i}", "index": i, "id": str(i),
            "kind": "single", "type_code": 0, "title": f"测试题 {i}",
            "options": [
                {"id": f"o{i}a", "text": "甲", "selected": False},
                {"id": f"o{i}b", "text": "乙", "selected": bool(chosen)},
            ],
            "fields": [],
        })
    if two and not qs:
        return _page(selected=(False, False), two=True)
    return {"page": "work", "encrypted_font": False, "questions": qs}


class _Stop:
    def is_set(self):
        return False

    def wait(self, timeout=None):
        return False


class _App:
    """Minimal parent app; uses the real AutoProgress and real thread Event."""

    def __init__(self):
        self.web_stop = threading.Event()
        self._web_gen = 1
        self.cfg = {"chaoxing_max_retries": 0}
        self._prog = auto_progress.AutoProgress()
        self._prog.start(total=1, resume=False, mode="chaoxing")
        self.q = queue.Queue()
        self.statuses = []
        self._web_ctx = {"base": "http://unused.invalid", "key": "unused", "model": "unused"}
        self._web_port = 9223
        self._web_all_done = False
        self._web_blocked = []
        self._web_ok = 0
        self._web_fail = 0
        self._web_skipped = 0
        self._web_stop_reason = ""
        self._web_stop_detail = ""
        self._web_round_failed = False

    def _web_status(self, text, level="info"):
        self.statuses.append((level, text))

    def _notify(self, *args, **kwargs):
        pass


class _FakeSession:
    def __init__(self, port, log=None):
        self.port = port

    def connect(self):
        return self

    def close(self):
        pass

    def top_url(self):
        return "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=1"


class ChaoxingEmbeddedFlowTests(unittest.TestCase):
    def _run_real_embedded(self, initial, fresh, *, answers=None):
        app = _App()
        outer = video.VideoRunner(app, 1)
        submitted = []
        answers = list(answers or [{"id": "1", "kind": "single", "choice_letters": ["B"]}])

        def fake_submit(cid):
            # Mirror the real boundary: _submit_work marks the attempt before clicking.
            outer._submission_started = True
            submitted.append(cid)
            return True, "ok"

        with tempfile.TemporaryDirectory(prefix="sc-cx-progress-store-") as store, \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": store}, clear=False):
            with mock.patch.object(runner, "ChaoxingSession", _FakeSession), \
                    mock.patch.object(dom, "extract_all", return_value=[{"context_id": 7, "value": initial}]), \
                    mock.patch.object(dom, "extract_context", return_value=fresh), \
                    mock.patch.object(dom, "apply_actions", return_value=[{"ok": True}]), \
                    mock.patch.object(solver, "solve_with_model", side_effect=lambda *a, **k: (answers.pop(0), "")), \
                    mock.patch.object(outer, "_work_can_answer", return_value=(51, {"ready": True})), \
                    mock.patch.object(outer, "_submit_work", side_effect=fake_submit):
                result = outer._handle_work_task()
        return result, outer, app, submitted

    def test_clean_page_real_adapter_fills_updates_progress_and_submits_once(self):
        result, outer, app, submitted = self._run_real_embedded(_page(selected=(False,)), _page(selected=(True,)))
        self.assertEqual(result, (True, "ok"))
        self.assertEqual(submitted, [51])
        self.assertEqual((app._web_ok, app._web_skipped), (1, 0))
        snap = app._prog.snapshot()
        self.assertEqual((snap["part_done"], snap["part_total"]), (1, 1))
        self.assertEqual(snap["cx"]["question_done"], 1)
        self.assertEqual(snap["cx"]["question_skipped"], 0)
        self.assertIn("_submission_started", outer.__dict__)
        self.assertTrue(outer._submission_started)
        self.assertFalse(outer._work_retry_allowed(1))
        joined = "\n".join(text for _level, text in app.statuses)
        self.assertNotIn("_EmbeddedProgress", joined)
        self.assertNotIn("只填写、不保存、不提交", joined)
        self.assertNotIn("只填写，不提交", joined)

    def test_all_answers_already_present_are_counted_but_never_auto_submitted(self):
        result, outer, app, submitted = self._run_real_embedded(_page(selected=(True,)), _page(selected=(True,)))
        self.assertFalse(result[0])
        self.assertIn("已有作答", result[1])
        self.assertEqual(submitted, [])
        self.assertTrue(outer._work_no_retry)
        self.assertFalse(outer._work_retry_allowed(1))
        snap = app._prog.snapshot()
        self.assertEqual((snap["part_done"], snap["part_total"]), (1, 1))
        self.assertEqual((app._web_ok, app._web_skipped), (0, 1))
        self.assertNotIn("全部回读通过", app._web_stop_detail)

    def test_partial_preexisting_answer_still_fills_rest_but_blocks_submit_and_reaches_2_of_2(self):
        initial = _page(selected=(True, False))
        fresh = _page(selected=(True, True))
        result, outer, app, submitted = self._run_real_embedded(initial, fresh)
        self.assertFalse(result[0])
        self.assertIn("已有作答", result[1])
        self.assertEqual(submitted, [])
        self.assertTrue(outer._work_no_retry)
        self.assertEqual((app._web_ok, app._web_skipped), (1, 1))
        snap = app._prog.snapshot()
        self.assertEqual((snap["part_done"], snap["part_total"]), (2, 2))
        self.assertEqual(snap["cx"]["question_skipped"], 1)


class ChaoxingSubmissionBoundaryTests(unittest.TestCase):
    def test_uncertain_submit_is_one_way_and_never_allowed_to_retry(self):
        app = _App()
        outer = video.VideoRunner(app, 1)
        outer.stop = _Stop()
        outer.session = SimpleNamespace(ws=None)

        def eval_checked(cid, expr, timeout=8.0):
            if expr is video.SUBMIT_CLICK_JS:
                return {"ok": True}
            if expr is video.CONFIRM_STATE_JS:
                return {"visible": True, "text": "确定提交吗"}
            if expr is video.CONFIRM_CLICK_JS:
                return {"ok": True}
            raise AssertionError("unexpected script")

        unfinished = {"tasks": [{"kind": "work", "finished": False}], "allFinished": False}
        with mock.patch.object(outer, "_eval_checked", side_effect=eval_checked), \
                mock.patch.object(outer, "_chapter_state", return_value=unfinished):
            ok, detail = outer._submit_work(51)
        self.assertFalse(ok)
        self.assertIn("20 秒", detail)
        self.assertTrue(outer._submission_started)
        self.assertFalse(outer._work_retry_allowed(1))
        # A deterministic no-button result happens before any click and may retry.
        fresh = video.VideoRunner(_App(), 1)
        fresh.session = SimpleNamespace(ws=None)
        with mock.patch.object(fresh, "_eval_checked", return_value={"ok": False, "error": "找不到提交按钮"}):
            ok2, _ = fresh._submit_work(51)
        self.assertFalse(ok2)
        self.assertFalse(fresh._submission_started)
        self.assertTrue(fresh._work_retry_allowed(1))
        self.assertFalse(fresh._work_retry_allowed(2))

    def test_unexpected_javascript_dialog_is_dismissed_not_accepted(self):
        outer = video.VideoRunner(_App(), 1)
        ws = SimpleNamespace(
            events=[{"method": "Page.javascriptDialogOpening", "params": {"message": "离开页面？有未保存修改"}}],
            calls=[],
        )
        ws.call = lambda method, params=None, timeout=None: ws.calls.append((method, params)) or {}
        outer.session = SimpleNamespace(ws=ws)
        detail = outer._drain_dialogs()
        self.assertIn("对话框", detail)
        self.assertIn("已取消", detail)
        self.assertEqual(ws.calls, [("Page.handleJavaScriptDialog", {"accept": False})])
        self.assertEqual(ws.events, [])
        # Already-consumed event must not keep blocking / firing again.
        self.assertEqual(outer._drain_dialogs(), "")

    def test_playback_rate_is_normalized_down_to_one_x(self):
        app = _App()
        outer = video.VideoRunner(app, 1)
        outer.video_cid = 88
        seen = {}

        def eval_checked(cid, expr, timeout=8.0):
            seen["cid"] = cid
            self.assertIs(expr, video.NORMAL_PLAYBACK_RATE_JS)
            return {"ok": True, "rate": 1.0}

        with mock.patch.object(outer, "_eval_checked", side_effect=eval_checked):
            self.assertEqual(outer._normalize_playback_rate(), 1.0)
        self.assertEqual(seen["cid"], 88)
        self.assertIn("v.playbackRate = 1.0", video.NORMAL_PLAYBACK_RATE_JS)
        self.assertNotIn("currentTime =", video.NORMAL_PLAYBACK_RATE_JS)


class ChaoxingNextSectionTests(unittest.TestCase):
    def _runner(self, session):
        app = _App()
        outer = video.VideoRunner(app, 1)
        outer.stop = _Stop()
        outer.session = session
        outer.top_cid = 33
        return outer

    def _setup(self, outer):
        patches = [
            mock.patch.object(outer, "_chapter_state", return_value={"tasks": [{"kind": "video", "finished": True}], "allFinished": True}),
            mock.patch.object(outer, "_chapter_identity", return_value={"url": "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=1", "cur": "1"}),
            mock.patch.object(outer, "_eval_checked", return_value={"ok": True, "onclick": "PCount.next();"}),
        ]
        return patches

    def test_another_tab_changing_cannot_fake_next_section(self):
        old_url = "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=1"
        selected_session = SimpleNamespace(eval_all=lambda *a, **k: [{"value": old_url}])
        outer = self._runner(selected_session)
        patches = self._setup(outer)
        # Simulate the old implementation's misleading global list; it must not be consulted.
        other_tab = {"type": "page", "url": "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=999"}
        with patches[0], patches[1], patches[2], mock.patch.object(video.web, "cdp_pages", return_value=[other_tab]) as pages:
            ok, detail = outer._go_next_section()
        self.assertFalse(ok)
        self.assertIn("20 秒", detail)
        pages.assert_not_called()

    def test_same_selected_page_new_chapter_is_accepted(self):
        old_url = "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=1"
        new_url = "https://mooc1.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=2"
        selected_session = SimpleNamespace(eval_all=lambda *a, **k: [{"value": old_url}, {"value": new_url}])
        outer = self._runner(selected_session)
        patches = self._setup(outer)
        with patches[0], patches[1], patches[2]:
            ok, detail = outer._go_next_section()
        self.assertTrue(ok)
        self.assertIn("chapterId=2", detail)


class ChaoxingProgressAndCopyTests(unittest.TestCase):
    def _cx(self, cur, dur=663.0, qdone=0, qtot=11, **kw):
        data = dict(
            task_total=2, task_done=0, task_current_name="视频+题目",
            video_task_total=1, video_task_done=0,
            work_task_total=1, work_task_done=0,
            video_current=cur, video_duration=dur, video_state="播放中",
            question_total=qtot, question_done=qdone, question_current=qdone + 1,
        )
        data.update(kw)
        return data

    def test_overall_progress_follows_video_continuously_not_task_completion_rate(self):
        # 11题刚全部完成时视频才播几秒：总进度约16%，绝不是旧的50%。
        early = auto_progress.chaoxing_continuous_progress(self._cx(0.0, qdone=11))
        self.assertAlmostEqual(early["fraction"], 0.15, places=6)
        self.assertEqual(early["percent_text"], "15.0%")
        # 视频时间轴增加，即使题目数不再变化，总进度也连续增加。
        values = []
        for cur in (0, 1, 12.11, 60, 120, 331.5, 600, 663):
            p = auto_progress.chaoxing_continuous_progress(self._cx(cur, qdone=11))
            values.append(p["fraction"])
        self.assertEqual(values, sorted(values))
        self.assertEqual(len(set(values)), len(values))
        self.assertAlmostEqual(values[0], 0.15, places=6)
        self.assertAlmostEqual(values[5], 0.85 * 0.5 + 0.15, places=6)  # 57.5%
        self.assertAlmostEqual(values[-1], 1.0, places=6)
        self.assertEqual(auto_progress.chaoxing_continuous_progress(self._cx(12.11, qdone=11))["percent_text"], "16.6%")
        self.assertEqual(auto_progress.chaoxing_continuous_progress(self._cx(331.5, qdone=11))["percent_text"], "57.5%")

    def test_each_answered_question_advances_overall_by_small_increment(self):
        fractions = []
        for qdone in range(12):
            p = auto_progress.chaoxing_continuous_progress(self._cx(120.0, qdone=qdone))
            fractions.append(p["fraction"])
        self.assertEqual(fractions, sorted(fractions))
        self.assertEqual(len(set(fractions)), 12)
        for i in range(11):
            self.assertAlmostEqual(fractions[i + 1] - fractions[i], 0.15 / 11, places=8)
        self.assertAlmostEqual(fractions[11] - fractions[0], 0.15, places=8)

    def test_single_component_chapters_and_multi_task_fractions(self):
        video_only = dict(video_task_total=1, work_task_total=0, video_current=100.0, video_duration=400.0)
        self.assertAlmostEqual(auto_progress.chaoxing_continuous_progress(video_only)["fraction"], 0.25)
        work_only = dict(video_task_total=0, work_task_total=1, question_total=10, question_done=4)
        self.assertAlmostEqual(auto_progress.chaoxing_continuous_progress(work_only)["fraction"], 0.4)
        both_multi = dict(
            video_task_total=2, video_task_done=1, video_current=100.0, video_duration=200.0,
            work_task_total=2, work_task_done=1, question_total=10, question_done=5,
        )
        p = auto_progress.chaoxing_continuous_progress(both_multi)
        self.assertAlmostEqual(p["video_fraction"], (1 + 0.5) / 2)
        self.assertAlmostEqual(p["question_fraction"], (1 + 0.5) / 2)
        self.assertAlmostEqual(p["fraction"], 0.75)
        complete = dict(
            video_task_total=1, video_task_done=1, work_task_total=1, work_task_done=1,
            video_current=663.0, video_duration=663.0, question_total=11, question_done=11,
        )
        self.assertEqual(auto_progress.chaoxing_continuous_progress(complete)["percent_text"], "100.0%")

    def test_live_snapshot_total_percent_is_continuous_and_task_counts_stay_auxiliary(self):
        p = auto_progress.AutoProgress()
        p.start(total=1, mode="chaoxing")
        seen = []
        for cur in (0, 50, 100, 200, 331.5, 500, 663):
            p.update_chaoxing(**self._cx(cur, qdone=11, task_done=1, task_current_name="视频"))
            s = p.snapshot()
            seen.append(s["overall_fraction"])
            self.assertEqual(s["processed"], 1)          # 任务点仍如实显示 1/2
            self.assertEqual(s["remaining"], 1)          # 不会变成“全部完成”
            self.assertEqual(s["segments"]["correct"], 0.0)
            self.assertEqual(s["segments"]["current"], s["overall_fraction"])
            self.assertEqual(s["total_pct_text"], s["overall_pct_text"])
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(len(set(seen)), len(seen))
        self.assertEqual(p.snapshot()["overall_pct_text"], "100.0%")

    def test_completed_previous_round_question_subprogress_is_full_not_waiting(self):
        # 复现实机重启后：题库任务点已完成（上一轮），本轮没开新答题(qtot=0)。
        p = auto_progress.AutoProgress()
        p.start(total=1, mode="chaoxing")
        p.update_chaoxing(
            task_total=2, task_done=1, task_current_name="视频",
            video_task_total=1, video_task_done=0,
            work_task_total=1, work_task_done=1,
            video_current=100.0, video_duration=674.0, video_state="播放中",
            question_total=0, question_done=0, question_current=0,
            blocked=0, task_failed=0,
        )
        s = p.snapshot()
        self.assertTrue(s["question_archived"])
        self.assertTrue(s["cx"]["question_archived"])
        self.assertEqual((s["part_done"], s["part_total"]), (1, 1))
        self.assertEqual(s["part_pct"], 100)
        self.assertEqual(s["part_label"], "题目已完成（上一轮）")
        # 总进度仍连续：视频贡献85%分量+上一轮已完成的题目占15%。
        self.assertEqual(s["overall_pct_text"], "27.6%")
        self.assertEqual(s["processed"], 1)
        self.assertEqual(s["remaining"], 1)

    def test_completed_question_summary_persists_and_restores_exact_counts(self):
        with tempfile.TemporaryDirectory(prefix="sc-cx-summary-") as store, \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": store}, clear=False):
            first = object.__new__(video.VideoRunner)
            first._chapter_id = "chapter-777"
            first._q_total = 11
            first._q_done = 11
            first._remember_question_summary(filled=11, skipped=0)
            path = first._summary_store_path()
            self.assertTrue(path.is_file())
            # Only counts/chapter id; never question text or answers.
            self.assertNotIn("title", path.read_text(encoding="utf-8"))
            second = object.__new__(video.VideoRunner)
            second._chapter_id = "chapter-777"
            second._q_total = second._q_done = second._q_current = second._q_ok = 0
            second._q_failed = second._q_blocked = second._q_skipped = 0
            second._q_blocked_ids = []
            second._q_detail = ""
            done_tasks = {"tasks": [{"kind": "work", "finished": True}, {"kind": "video", "finished": False}]}
            second._restore_question_summary(done_tasks)
            self.assertEqual((second._q_total, second._q_done, second._q_ok), (11, 11, 11))
            self.assertEqual(second._q_detail, "上一轮已完成并提交")
            # Another chapter / unfinished work task must not inherit old counts.
            other = object.__new__(video.VideoRunner)
            other._chapter_id = "chapter-888"
            other._q_total = other._q_done = other._q_current = other._q_ok = 0
            other._q_failed = other._q_blocked = other._q_skipped = 0
            other._q_blocked_ids = []
            other._q_detail = ""
            other._restore_question_summary(done_tasks)
            self.assertEqual(other._q_total, 0)
            second._chapter_id = "chapter-777"
            second._q_total = 0
            second._restore_question_summary({"tasks": [{"kind": "work", "finished": False}]})
            self.assertEqual(second._q_total, 0)

    def test_chaoxing_loop_is_real_app_method_and_worker_uses_guarded_entry(self):
        """Live regression: nested def left self._chaoxing_loop undefined.

        The worker thread died with AttributeError before its own try/except,
        while the UI stayed on an endless '读题中' animation. A textual check
        for 'def _chaoxing_loop' passed even in that broken layout, so inspect
        the actual AST and ensure the thread uses the exception-logging entry.
        """
        source = (HOMEWORK_ROOT / "app.pyw").read_text(encoding="utf-8")
        tree = ast.parse(source)
        app_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "App")
        methods = {n.name: n for n in app_cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        self.assertIn("_chaoxing_loop", methods)
        self.assertIn("_web_thread_entry", methods)
        web_loop = methods["_web_loop"]
        nested = [n.name for n in ast.walk(web_loop) if isinstance(n, ast.FunctionDef) and n is not web_loop]
        self.assertNotIn("_chaoxing_loop", nested)
        self.assertIn("self._chaoxing_loop(gen)", ast.get_source_segment(source, web_loop))
        self.assertIn("target=self._web_thread_entry", source)
        self.assertNotIn("target=self._web_loop", source)

    def test_blocked_question_does_not_make_unfinished_task_bar_complete(self):
        progress = auto_progress.AutoProgress()
        progress.start(total=1, mode="chaoxing")
        progress.update_chaoxing(
            task_total=2, task_done=1, task_current_name="题目",
            video_task_total=1, video_task_done=1,
            work_task_total=1, work_task_done=0,
            question_total=3, question_done=1, question_current=2,
            blocked=1, blocked_ids=[2], task_failed=0,
            video_state="任务已完成", video_pct=100.0,
        )
        snap = progress.snapshot()
        self.assertEqual(snap["processed"], 1)
        self.assertEqual(snap["remaining"], 1)
        # 视频已完成（85%）+ 题目处理了 1/3（0.15 * 1/3），总进度90.0%；
        # 但离散任务点仍为 1/2、剩余1，绝不会被说成全部完成。
        self.assertEqual(snap["overall_pct"], 90.0)
        self.assertEqual(snap["total_pct"], 90.0)
        self.assertEqual(snap["total_pct_text"], "90.0%")
        self.assertEqual(snap["segments"]["correct"], 0.0)
        self.assertAlmostEqual(snap["segments"]["current"], 0.9)
        self.assertEqual(snap["segments"]["blocked"], 0.0)
        self.assertAlmostEqual(snap["segments"]["remaining"], 0.1)
        # Question-level blocked detail is still available for the UI.
        self.assertEqual(snap["cx"]["blocked"], 1)
        self.assertEqual(snap["cx"]["blocked_ids"], [2])
        self.assertEqual((snap["part_done"], snap["part_total"]), (1, 3))

    def test_no_misleading_not_submit_copy_remains_on_main_joint_entry(self):
        app_text = (HOMEWORK_ROOT / "app.pyw").read_text(encoding="utf-8")
        panel_text = (HOMEWORK_ROOT / "modules" / "settings_panel.py").read_text(encoding="utf-8")
        self.assertNotIn("只处理当前答题页，只填写、不保存、不提交", app_text)
        self.assertNotIn("当前页只填写，不提交", app_text)
        self.assertNotIn("当前页只填写不提交", panel_text)
        self.assertIn("自动填写并提交本页普通知识测试", app_text)
        self.assertIn("自动填写并提交本页普通知识测试", panel_text)


if __name__ == "__main__":
    unittest.main()
