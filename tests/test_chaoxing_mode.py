"""Homework Chaoxing mode (lab) settings, solver and DOM-plan regressions."""
from __future__ import annotations

import gc
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
HOMEWORK_ROOT = ROOT / "books" / "homework"
if str(HOMEWORK_ROOT) not in sys.path:
    sys.path.insert(0, str(HOMEWORK_ROOT))

from modules import settings as hw_settings  # noqa: E402
from modules.chaoxing import dom, fonts, solver, video  # noqa: E402


def _q(kind: str, **kwargs):
    base = {
        "id": "1", "root_id": "q1", "kind": kind, "type_code": 0,
        "title": "测试题目", "options": [], "fields": [],
    }
    base.update(kwargs)
    return base


class ChaoxingSettingsTests(unittest.TestCase):
    def test_defaults_keep_pearson_mode(self):
        self.assertEqual(hw_settings.DEFAULTS["answer_mode"], "pearson")
        self.assertEqual(hw_settings.DEFAULTS["chaoxing_port"], 9223)
        self.assertEqual(hw_settings.DEFAULTS["chaoxing_start_url"], "https://i.chaoxing.com/base")
        self.assertEqual(hw_settings.DEFAULTS["chaoxing_max_retries"], 2)
        self.assertTrue(hw_settings.DEFAULTS["chaoxing_auto_next"])
        self.assertEqual(hw_settings._sanitize_value("answer_mode", "bogus"), "pearson")
        self.assertEqual(hw_settings._sanitize_value("answer_mode", "chaoxing"), "chaoxing")

    def test_settings_roundtrip_and_invalid_old_config(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "config.json")
            with mock.patch.object(hw_settings, "CONFIG_PATH", path):
                cfg = hw_settings.load()
                self.assertEqual(cfg["answer_mode"], "pearson")
                cfg.update(answer_mode="chaoxing", chaoxing_port=9333,
                           chaoxing_start_url="https://i.chaoxing.com/base",
                           chaoxing_max_retries=4)
                self.assertTrue(hw_settings.save(cfg))
                loaded = hw_settings.load()
                self.assertEqual(loaded["answer_mode"], "chaoxing")
                self.assertEqual(loaded["chaoxing_port"], 9333)
                self.assertEqual(loaded["chaoxing_max_retries"], 4)
                # 旧/坏值必须安全回落，不能启动坏模式。
                Path(path).write_text(json.dumps({"answer_mode": "bad", "chaoxing_port": "oops"}), encoding="utf-8")
                loaded2 = hw_settings.load()
                self.assertEqual(loaded2["answer_mode"], "pearson")
                self.assertEqual(loaded2["chaoxing_port"], 9223)

    def test_module_settings_context_persists_chaoxing_values(self):
        import tkinter as tk
        from modules.settings_panel import ModuleSettingsContext

        with tempfile.TemporaryDirectory() as temp:
            root = tk.Tk()
            root.withdraw()
            ctx = None
            try:
                with mock.patch.object(hw_settings, "CONFIG_PATH", str(Path(temp) / "config.json")):
                    ctx = ModuleSettingsContext(root)
                    values = dict(ctx.load_values())
                    values.update(
                        answer_mode="chaoxing",
                        chaoxing_start_url="https://i.chaoxing.com/base",
                        chaoxing_port=9333,
                        chaoxing_max_retries=3,
                    )
                    self.assertTrue(ctx.save_values(values))
                    saved = hw_settings.load()
                    self.assertEqual(saved["answer_mode"], "chaoxing")
                    self.assertEqual(saved["chaoxing_port"], 9333)
                    self.assertEqual(saved["chaoxing_max_retries"], 3)
            finally:
                try:
                    root.destroy()
                except Exception:
                    pass
                ctx = None
                gc.collect()

    def test_ui_mode_cards_and_lab_badge(self):
        import tkinter as tk
        from modules.settings_panel import ModuleSettingsContext, SettingsPanel

        root = tk.Tk()
        root.withdraw()
        panel = None
        with tempfile.TemporaryDirectory() as temp:
            try:
                with mock.patch.object(hw_settings, "CONFIG_PATH", str(Path(temp) / "config.json")):
                    ctx = ModuleSettingsContext(root)
                    panel = SettingsPanel(
                        root, ctx, show_nav=False, show_header=False,
                        show_footer=False, auto_fetch_models=False,
                    )
                    root.update()
                    texts = []

                    def walk(widget):
                        for child in widget.winfo_children():
                            try:
                                text = child.cget("text")
                                if text:
                                    texts.append(str(text))
                            except Exception:
                                pass
                            walk(child)

                    walk(panel)
                    self.assertTrue(any("实验室项目" in text for text in texts))
                    self.assertTrue(any("超星学习通" in text for text in texts))
                    self.assertEqual(panel.v_answer_mode.get(), "pearson")
                    self.assertEqual(panel._pearson_frame.winfo_manager(), "pack")
                    self.assertEqual(panel._chaoxing_frame.winfo_manager(), "")
                    panel.v_answer_mode.set("chaoxing")
                    root.update()
                    self.assertEqual(panel._pearson_frame.winfo_manager(), "")
                    self.assertEqual(panel._chaoxing_frame.winfo_manager(), "pack")
            finally:
                if panel is not None:
                    try:
                        panel.destroy()
                    except Exception:
                        pass
                try:
                    root.destroy()
                except Exception:
                    pass
                panel = None
                gc.collect()


class ChaoxingSolverTests(unittest.TestCase):
    def test_prompt_lists_letters_and_output_schema(self):
        q = _q("multiple", options=[{"id": "o1", "text": "甲"}, {"id": "o2", "text": "乙"}, {"id": "o3", "text": "丙"}])
        msgs = solver.build_messages(q)
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn('"answers"', msgs[0]["content"])
        payload = json.loads(msgs[1]["content"].split("\n", 1)[1])
        self.assertEqual([o["letter"] for o in payload["options"]], ["A", "B", "C"])
        self.assertIn("字母连写", payload["format"])

    def test_parse_fenced_json_and_matching_id(self):
        q = _q("single")
        raw = '```json\n{"answers":[{"id":"1","content":"B"}]}\n```'
        self.assertEqual(solver.parse_response(raw, q), "B")
        with self.assertRaises(solver.AnswerFormatError):
            solver.parse_response("not json", q)

    def test_single_and_judgement_resolution(self):
        q = _q("single", options=[{"id": "o1", "text": "甲"}, {"id": "o2", "text": "乙"}])
        self.assertEqual(solver.validate_answer(q, "B")["choice_letters"], ["B"])
        self.assertEqual(solver.validate_answer(q, "B. 乙")["choice_letters"], ["B"])
        self.assertEqual(solver.validate_answer(q, "乙")["choice_letters"], ["B"])
        jq = _q("judgement", options=[{"id": "o1", "text": "正确"}, {"id": "o2", "text": "错误"}])
        self.assertEqual(solver.validate_answer(jq, "正确")["choice_letters"], ["A"])
        self.assertEqual(solver.validate_answer(jq, "错")["choice_letters"], ["B"])
        with self.assertRaises(solver.AnswerFormatError):
            solver.validate_answer(q, "Z")

    def test_multiple_choice_formats(self):
        q = _q("multiple", options=[{"id": "o1", "text": "甲"}, {"id": "o2", "text": "乙"}, {"id": "o3", "text": "丙"}])
        for raw in ("AC", "A,C", "A、C", ["A", "C"], "A. 甲；C. 丙"):
            with self.subTest(raw=raw):
                self.assertEqual(solver.validate_answer(q, raw)["choice_letters"], ["A", "C"])
        with self.assertRaises(solver.AnswerFormatError):
            solver.validate_answer(q, "")

    def test_fill_and_text_validation(self):
        q = _q("fill", fields=[{"id": "f1", "value": ""}, {"id": "f2", "value": ""}])
        self.assertEqual(solver.validate_answer(q, ["甲", "乙"])["field_values"], ["甲", "乙"])
        self.assertEqual(solver.validate_answer(q, "甲 ||| 乙")["field_values"], ["甲", "乙"])
        with self.assertRaises(solver.AnswerFormatError):
            solver.validate_answer(q, "只有一项")
        with self.assertRaises(solver.AnswerFormatError):
            solver.validate_answer(q, ["甲", ""])
        tq = _q("text", fields=[{"id": "f1", "value": ""}])
        self.assertEqual(solver.validate_answer(tq, "这是简答")["field_values"], ["这是简答"])

    def test_solve_with_model_retries_only_bad_format(self):
        class FakeApp:
            def __init__(self):
                self.outputs = ["bad json", '{"answers":[{"id":"1","content":"B"}]}']
                self.calls = 0

            def _ask_cancellable(self, *args, **kwargs):
                self.calls += 1
                return self.outputs.pop(0)

        q = _q("single", options=[{"id": "o1", "text": "甲"}, {"id": "o2", "text": "乙"}])
        fake = FakeApp()
        ans, err = solver.solve_with_model(fake, {"base": "x", "key": "k", "model": "m"}, q, max_retries=2)
        self.assertEqual(ans["choice_letters"], ["B"])
        self.assertEqual(err, "")
        self.assertEqual(fake.calls, 2)


class ChaoxingDomPlanTests(unittest.TestCase):
    def _single(self, selected=False):
        return _q("single", options=[
            {"id": "o1", "text": "甲", "selected": False},
            {"id": "o2", "text": "乙", "selected": selected},
        ])

    def test_click_actions_for_choice_and_multi(self):
        q = self._single()
        self.assertEqual(dom.build_actions(q, {"choice_letters": ["B"]}), [{"type": "click", "id": "o2"}])
        self.assertEqual(dom.build_actions(self._single(True), {"choice_letters": ["B"]}), [])
        mq = _q("multiple", options=[
            {"id": "o1", "text": "甲", "selected": True},
            {"id": "o2", "text": "乙", "selected": False},
            {"id": "o3", "text": "丙", "selected": False},
        ])
        self.assertEqual(dom.build_actions(mq, {"choice_letters": ["B", "C"]}), [
            {"type": "click", "id": "o1"},
            {"type": "click", "id": "o2"},
            {"type": "click", "id": "o3"},
        ])

    def test_fill_actions_and_verification(self):
        q = _q("fill", fields=[{"id": "f1", "value": ""}, {"id": "f2", "value": ""}])
        ans = {"field_values": ["甲", "乙"]}
        self.assertEqual(dom.build_actions(q, ans), [
            {"type": "fill", "id": "f1", "value": "甲"},
            {"type": "fill", "id": "f2", "value": "乙"},
        ])
        ok, _ = dom.verify_question(q, ans)
        self.assertFalse(ok)
        q2 = _q("fill", fields=[{"id": "f1", "value": "甲"}, {"id": "f2", "value": "乙"}])
        self.assertTrue(dom.verify_question(q2, ans)[0])
        self.assertFalse(dom.verify_question(q2, {"field_values": ["甲", "丙"]})[0])

    def test_existing_answers_are_not_overwritten(self):
        self.assertFalse(dom.is_answered(self._single()))
        self.assertTrue(dom.is_answered(self._single(True)))
        self.assertFalse(dom.is_answered(_q("fill", fields=[{"id": "f1", "value": ""}])))
        self.assertTrue(dom.is_answered(_q("fill", fields=[{"id": "f1", "value": "已有"}])))

    def test_bundled_launcher_and_runner_exist(self):
        self.assertTrue((HOMEWORK_ROOT / "启动超星答题浏览器.bat").is_file())
        bat = (HOMEWORK_ROOT / "启动超星答题浏览器.bat").read_text(encoding="utf-8")
        self.assertIn("browser-profile-chaoxing", bat)
        self.assertIn("9223", bat)
        raw_bat = (HOMEWORK_ROOT / "启动超星答题浏览器.bat").read_bytes()
        # cmd.exe 对 UTF-8 中文批处理的换行很敏感：必须是 CRLF，不能混入裸 LF。
        self.assertIn(b"\r\n", raw_bat)
        self.assertNotIn(b"\n", raw_bat.replace(b"\r\n", b""))
        self.assertFalse(raw_bat.startswith(b"\xef\xbb\xbf"))
        spec = (HOMEWORK_ROOT / "SpellCardHomework.spec").read_text(encoding="utf-8")
        self.assertIn("启动超星答题浏览器.bat", spec)
        self.assertIn("modules.chaoxing.runner", spec)
        self.assertIn("modules.chaoxing.fonts", spec)
        self.assertIn("modules.chaoxing.video", spec)
        self.assertTrue((HOMEWORK_ROOT / "assets" / "font_ref_cx.bin").is_file())
        self.assertTrue((HOMEWORK_ROOT / "assets" / "font_ref_cx.LICENSE.txt").is_file())
        app = (ROOT / "books" / "homework" / "app.pyw").read_text(encoding="utf-8")
        self.assertIn('if getattr(self, "_web_mode", "pearson") == "chaoxing":', app)
        self.assertIn("def _chaoxing_loop", app)
        self.assertIn('VideoRunner(self, gen, off_event="web_off")', app)
        self.assertIn("def _toggle_video", app)
        self.assertIn("▶  刷视频", app)
        self.assertIn('kind == "video_off"', app)


class ChaoxingRunnerFlowTests(unittest.TestCase):
    class _Stop:
        def is_set(self):
            return False

        def wait(self, timeout=None):
            return False

    class _Prog:
        def __init__(self):
            self.stages = []
            self.observes = []

        def start(self, total=0, resume=False):
            self.total = total

        def set_stage(self, name, detail=""):
            self.stages.append((name, detail))

        def observe(self, **kwargs):
            self.observes.append(kwargs)

    class _App:
        def __init__(self):
            import queue
            self.web_stop = ChaoxingRunnerFlowTests._Stop()
            self._web_ctx = {"base": "http://example", "key": "k", "model": "m"}
            self._web_port = 9223
            self.cfg = {"chaoxing_max_retries": 0}
            self._web_gen = 1
            self._web_stop_reason = ""
            self._web_stop_detail = ""
            self._web_round_failed = False
            self._web_ok = 0
            self._web_fail = 0
            self._web_blocked = []
            self._web_all_done = False
            self._web_question = 0
            self._prog = ChaoxingRunnerFlowTests._Prog()
            self.q = queue.Queue()
            self.statuses = []
            self.notifications = []
            self.finished = []

        def _web_status(self, text, level="info"):
            self.statuses.append((level, text))

        def _notify(self, *args, **kwargs):
            self.notifications.append((args, kwargs))

        def _finish_progress(self, gen):
            self.finished.append(gen)

    class _Session:
        closed = False

        def __init__(self, port, log=None):
            self.port = port
            self.log = log

        def connect(self):
            return self

        def top_url(self):
            return "https://mooc1.chaoxing.com/mooc-ans/mooc2/work/dowork"

        def close(self):
            type(self).closed = True

    def _single_question(self, selected=False):
        return _q("single", options=[
            {"id": "o2", "text": "甲", "selected": selected},
            {"id": "o3", "text": "乙", "selected": False},
        ])

    def test_single_page_fill_roundtrip_does_not_submit(self):
        from modules.chaoxing import runner
        import queue

        app = self._App()
        initial = {"page": "work", "encrypted_font": False, "questions": [self._single_question()]}
        fresh = {"page": "work", "encrypted_font": False, "questions": [self._single_question()]}
        fresh["questions"][0]["options"][0]["selected"] = True
        calls = {"apply": 0, "solve": 0}

        def apply_actions(session, context_id, actions):
            calls["apply"] += 1
            return [{"ok": True}]

        def solve(app_, ctx, q, max_retries=2, on_status=None):
            calls["solve"] += 1
            return {"id": "1", "kind": "single", "choice_letters": ["A"]}, ""

        self._Session.closed = False
        with mock.patch.object(runner, "ChaoxingSession", self._Session), \
                mock.patch.object(dom, "extract_all", return_value=[{"context_id": 7, "value": initial}]), \
                mock.patch.object(dom, "extract_context", return_value=fresh), \
                mock.patch.object(dom, "apply_actions", side_effect=apply_actions), \
                mock.patch.object(solver, "solve_with_model", side_effect=solve):
            runner.ChaoxingRunner(app, 1).run()

        self.assertEqual(calls, {"apply": 1, "solve": 1})
        self.assertEqual(app._web_ok, 1)
        self.assertEqual(app._web_fail, 0)
        self.assertTrue(app._web_all_done)
        self.assertTrue(self._Session.closed)
        self.assertEqual(app.q.get_nowait(), ("web_off", 1))
        self.assertEqual(app.finished, [1])
        self.assertTrue(any("只填写" in text and "不提交" in text for _level, text in app.statuses))
        self.assertTrue(app.notifications)

    def test_encrypted_font_stops_without_calling_model(self):
        from modules.chaoxing import runner
        app = self._App()
        encrypted = {"page": "encrypted", "encrypted_font": True, "questions": []}
        with mock.patch.object(runner, "ChaoxingSession", self._Session), \
                mock.patch.object(dom, "extract_all", return_value=[{"context_id": 1, "value": encrypted}]), \
                mock.patch.object(fonts, "decrypt_context", return_value=({}, "no-font-style")), \
                mock.patch.object(solver, "solve_with_model") as solve:
            runner.ChaoxingRunner(app, 1).run()
        solve.assert_not_called()
        self.assertEqual(app._web_stop_reason, "needs_human")
        self.assertEqual(app.q.get_nowait(), ("web_off", 1))

    def test_encrypted_font_is_decoded_then_questions_are_read(self):
        from modules.chaoxing import runner
        app = self._App()
        encrypted = {"page": "encrypted", "encrypted_font": True, "questions": []}
        decoded = {"page": "work", "encrypted_font": True,
                   "questions": [self._single_question(selected=True)]}
        calls = {"extract": 0}

        def extract_all(session, font_maps=None):
            calls["extract"] += 1
            if calls["extract"] == 1:
                return [{"context_id": 7, "value": encrypted}]
            self.assertEqual(font_maps, {7: {"峚": "法"}})
            return [{"context_id": 7, "value": decoded}]

        with mock.patch.object(runner, "ChaoxingSession", self._Session), \
                mock.patch.object(dom, "extract_all", side_effect=extract_all), \
                mock.patch.object(fonts, "decrypt_context", return_value=({"峚": "法"}, "")), \
                mock.patch.object(solver, "solve_with_model") as solve:
            runner.ChaoxingRunner(app, 1).run()
        self.assertEqual(calls["extract"], 2)
        solve.assert_not_called()
        self.assertTrue(app._web_all_done)

    def test_existing_answer_is_skipped_without_model_call(self):
        from modules.chaoxing import runner
        app = self._App()
        answered = {"page": "work", "encrypted_font": False, "questions": [self._single_question(selected=True)]}
        with mock.patch.object(runner, "ChaoxingSession", self._Session), \
                mock.patch.object(dom, "extract_all", return_value=[{"context_id": 1, "value": answered}]), \
                mock.patch.object(solver, "solve_with_model") as solve:
            runner.ChaoxingRunner(app, 1).run()
        solve.assert_not_called()
        self.assertTrue(app._web_all_done)
        self.assertTrue(any("保留不覆盖" in text for _level, text in app.statuses))
        self.assertTrue(any("原有作答跳过 1 题" in text for _level, text in app.statuses))


class ChaoxingVideoFlowTests(unittest.TestCase):
    def _runner(self, app):
        r = video.VideoRunner(app, 1)
        r.session = SimpleNamespace(top_url=lambda: "https://mooc1-2.chaoxing.com/mooc-ans/mycourse/studentstudy?chapterId=1")
        r.video_cid = 11
        r.course_cid = 22
        r.top_cid = 33
        return r

    def test_popup_stops_video_before_playback(self):
        app = ChaoxingRunnerFlowTests._App()
        r = self._runner(app)
        state = {"ok": True, "hasVideo": True, "duration": 100.0, "currentTime": 0.0,
                 "paused": True, "ended": False, "hasPopup": False}
        with mock.patch.object(r, "_connect", return_value=True), \
                mock.patch.object(r, "_find_contexts"), \
                mock.patch.object(r, "_chapter_state", return_value={"allFinished": False, "tasks": [{"kind": "video", "finished": False}, {"kind": "work", "finished": True}]}), \
                mock.patch.object(r, "_video_state", return_value=state), \
                mock.patch.object(r, "_find_blocker", return_value="检测到视频弹题/弹窗"), \
                mock.patch.object(r, "_start_playback") as start:
            kind, detail = r._run_inner()
        self.assertEqual(kind, "needs_human")
        self.assertIn("弹题", detail)
        start.assert_not_called()

    def test_completed_task_is_reported_without_replaying(self):
        app = ChaoxingRunnerFlowTests._App()
        r = self._runner(app)
        with mock.patch.object(r, "_connect", return_value=True), \
                mock.patch.object(r, "_find_contexts"), \
                mock.patch.object(r, "_chapter_state", return_value={"allFinished": True, "tasks": [{"kind": "video", "finished": True}, {"kind": "work", "finished": True}]}), \
                mock.patch.object(r, "_video_state") as state, \
                mock.patch.object(r, "_pause_video"), \
                mock.patch.object(r, "_start_playback") as start:
            kind, detail = r._run_inner()
        self.assertEqual(kind, "done")
        self.assertIn("都已完成", detail)
        state.assert_not_called()
        start.assert_not_called()

    def test_video_done_triggers_work_task_then_chapter_done(self):
        app = ChaoxingRunnerFlowTests._App()
        r = self._runner(app)
        states = [
            {"allFinished": False, "tasks": [{"kind": "video", "finished": True}, {"kind": "work", "finished": False}]},
            {"allFinished": False, "tasks": [{"kind": "video", "finished": True}, {"kind": "work", "finished": False}]},
            {"allFinished": True, "tasks": [{"kind": "video", "finished": True}, {"kind": "work", "finished": True}]},
        ]
        with mock.patch.object(r, "_connect", return_value=True), \
                mock.patch.object(r, "_find_contexts"), \
                mock.patch.object(r, "_chapter_state", side_effect=states), \
                mock.patch.object(r, "_work_can_answer", return_value=(51, {"ready": True})), \
                mock.patch.object(r, "_handle_work_task", return_value=(True, "知识测试任务点已完成")) as handle, \
                mock.patch.object(r, "_pause_video"), \
                mock.patch.object(r, "_video_state") as state:
            kind, detail = r._run_inner()
        self.assertEqual(kind, "done")
        self.assertIn("全部任务点", detail)
        handle.assert_called_once()
        state.assert_not_called()

    def test_auto_next_loop_moves_after_done(self):
        app = ChaoxingRunnerFlowTests._App()
        r = video.VideoRunner(app, 1)
        r.auto_next = True
        with mock.patch.object(r, "_run_inner", side_effect=[("done", "c1"), ("done", "c2")]) as run_inner, \
                mock.patch.object(r, "_go_next_section", side_effect=[(True, "已进入下一节 chapterId=2"), (False, "找不到下一节按钮")]) as go_next:
            r.run()
        self.assertEqual(run_inner.call_count, 2)
        self.assertEqual(go_next.call_count, 2)
        self.assertEqual(r.chapters_completed, 2)
        self.assertEqual(app._video_stop_reason, "needs_human")
        self.assertIn("自动进入下一节停止", app._video_stop_detail)
        self.assertEqual(app.q.get_nowait(), ("video_off", 1))

    def test_auto_next_off_stops_after_chapter(self):
        app = ChaoxingRunnerFlowTests._App()
        r = video.VideoRunner(app, 1)
        r.auto_next = False
        with mock.patch.object(r, "_run_inner", return_value=("done", "chapter done")) as run_inner, \
                mock.patch.object(r, "_go_next_section") as go_next:
            r.run()
        run_inner.assert_called_once()
        go_next.assert_not_called()
        self.assertEqual(app._video_stop_reason, "done")
        self.assertIn("自动下一节已关闭", app._video_stop_detail)

    def test_embedded_progress_adapter_resets_outer_question_progress(self):
        app = ChaoxingRunnerFlowTests._App()
        r = video.VideoRunner(app, 1)
        adapter = video._EmbeddedProgress(r)
        adapter.start(total=7)
        self.assertEqual(r._q_total, 7)
        self.assertEqual(r._q_current, 1)
        adapter.observe(qno=3, total=7, ok=2, fail=0, blocked=[])
        self.assertEqual(r._q_done, 2)
        self.assertEqual(r._q_current, 3)


class ChaoxingProgressTests(unittest.TestCase):
    def test_auto_progress_chaoxing_snapshot_tracks_tasks_video_and_questions(self):
        from modules import auto_progress

        p = auto_progress.AutoProgress()
        p.start(total=1, mode="chaoxing")
        p.update_chaoxing(
            task_total=2, task_done=0, task_current_name="视频+题目",
            video_task_total=1, video_task_done=0,
            work_task_total=1, work_task_done=0,
            video_current=50.0, video_duration=200.0, video_state="播放中",
            question_total=7, question_done=3, question_current=4,
            chapters_done=1, chapter_id="123",
        )
        snap = p.snapshot()
        self.assertEqual(snap["mode"], "chaoxing")
        self.assertEqual(snap["q_total"], 2)
        self.assertEqual(snap["processed"], 0)
        # 连续总进度：视频占 85% * (50/200)，答题占 15% * (3/7)。
        expected = 0.85 * 0.25 + 0.15 * (3 / 7)
        self.assertAlmostEqual(snap["overall_fraction"], expected)
        self.assertEqual(snap["overall_pct_text"], "27.7%")
        self.assertAlmostEqual(snap["segments"]["current"], expected)
        self.assertEqual(snap["segments"]["correct"], 0.0)
        self.assertEqual(snap["cx"]["video_current"], 50.0)
        self.assertEqual(snap["cx"]["video_duration"], 200.0)
        self.assertEqual(snap["part_done"], 3)
        self.assertEqual(snap["part_total"], 7)
        self.assertEqual(snap["stuck"], 0)

    def test_progress_strip_shows_chaoxing_video_bar(self):
        import tkinter as tk
        from modules import auto_progress
        from modules.progress_strip import ProgressStrip

        p = auto_progress.AutoProgress()
        p.start(total=1, mode="chaoxing")
        p.update_chaoxing(
            task_total=2, task_done=1, task_current_name="题目",
            video_current=100.0, video_duration=400.0, video_state="播放中",
            question_total=7, question_done=3, question_current=4,
            chapters_done=1, chapter_id="123",
        )
        root = tk.Tk()
        root.withdraw()
        strip = None
        try:
            colors = {"bg": "#000000", "panel": "#111111", "panel2": "#222222",
                      "border": "#333333", "muted": "#aaaaaa", "gold": "#e8c37c",
                      "accent_dark": "#8f3038"}
            strip = ProgressStrip(root, colors=colors, font_ui="Microsoft YaHei")
            strip.pack(fill="x")
            root.update()
            strip.update_snapshot(p.snapshot())
            root.update()
            self.assertTrue(strip._video_visible)
            self.assertEqual(strip.video_cv.winfo_manager(), "pack")
            self.assertIn("超星章节", strip.total_lbl.cget("text"))
            self.assertEqual(strip.total_pct.cget("text"), "总进度 27.7%")
            self.assertIn("题目进度", strip.sub_lbl.cget("text"))
            self.assertIn("视频进度", strip.video_lbl.cget("text"))
        finally:
            if strip is not None:
                try:
                    strip.destroy()
                except Exception:
                    pass
            try:
                root.destroy()
            except Exception:
                pass
            gc.collect()


if __name__ == "__main__":
    unittest.main()
