"""填写后的读回校验（纯离线，不需要浏览器）。

覆盖：
- 普通公式写进去并读回一致 → 通过；
- 读回为空 → 失败，不交卷；
- 区间答案被编辑器从 ``)`` 改成 ``]`` → 失败，不交卷；
- 区间读回正确（朗读文本）→ 通过。
"""
from __future__ import annotations

import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("SHINICHI_CONFIG_DIR", tempfile.mkdtemp(prefix="sch_fill_test_"))

import tkinter as tk  # noqa: E402
import app as appmod  # noqa: E402


class Driver:
    def __init__(self, readback: str):
        self.readback = readback
        self.calls: list[str] = []
        self.cleared = False

    def focus_field(self, fid):
        self.calls.append("focus")

    def wait_js(self, *args, **kwargs):
        return True

    def clear_field(self):
        self.calls.append("clear")
        self.cleared = True
        return True

    def key(self, *args, **kwargs):
        self.calls.append("key")

    def insert_math(self, text):
        self.calls.append("insert")
        self.cleared = False

    def paste_math(self, text):
        self.calls.append("paste")
        self.cleared = False
        return True

    def commit_field(self, fid):
        self.calls.append("commit")

    def palette_infinity(self, fid):
        self.calls.append("infinity")
        return "ok"

    def field_text(self, fid):
        return "" if self.cleared else self.readback


def main() -> int:
    fails: list[str] = []

    def check(ok: bool, label: str, detail: str = "") -> None:
        if not ok:
            fails.append(label)
        print(f"  {'OK ' if ok else 'BAD'} {label}{('  ' + detail) if detail else ''}")

    root = tk.Tk()
    root.withdraw()
    app = appmod.App(root)
    app._web_status = lambda text, level="info": None
    fields = [{"id": "S1", "in_opt": "checked", "label": ""}]
    try:
        ok = Driver("2")
        check(app._fill_fields(ok, fields, ["2"]) == "", "普通填写 + 读回一致通过")

        empty = Driver("")
        err = app._fill_fields(empty, fields, ["2"])
        check(bool(err) and "没有真正写进去" in err, "读回为空则停下", err)

        good = Driver("left bracket nine fifths,infinity right parenthesis")
        err = app._fill_fields(good, fields, ["[9/5, ∞)"])
        check(err == "", "区间读回括号正确通过", err)

        bad = Driver("left bracket nine fifths,infinity right bracket")
        err = app._fill_fields(bad, fields, ["[9/5, ∞)"])
        check(bool(err) and "括号" in err, "区间右括号被改成 ] 则停下", err)

        sqrt_ok = Driver("StartRoot left parenthesis 7 x right parenthesis EndRoot")
        err = app._fill_fields(sqrt_ok, fields, ["sqrt(7x)"])
        check(err == "", "根号渲染成 StartRoot 则通过", err)

        sqrt_bad = Driver("sqrt left parenthesis 7 x right parenthesis")
        err = app._fill_fields(sqrt_bad, fields, ["sqrt(7x)"])
        check(bool(err) and "根号" in err, "根号仍是字面 sqrt 则停下", err)

        neg = Driver("4 x Superscript negative 1 divided by 2 Baseline plus "
                     "left parenthesis 54 divided by 7 right parenthesis "
                     "x Superscript negative 1 divided by 7")
        err = app._fill_fields(neg, fields, ["4x^(-1/2)+(54/7)x^(-1/7)"])
        check(err == "", "负分数指数走粘贴并通过", err)
        check("paste" in neg.calls, "负分数指数确实用了粘贴", repr(neg.calls))

        pair_field = [{"id": "S1", "in_opt": "",
                       "label": "enter your response here",
                       "hint": "Type an ordered pair, using integers or fractions."}]
        pair = Driver("left parenthesis 1.5, negative 2.25 right parenthesis")
        err = app._fill_fields(pair, pair_field, ["(1.5,-2.25)"])
        check(err == "", "有序对走粘贴并通过", err)
        check("paste" in pair.calls, "有序对确实用了粘贴", repr(pair.calls))
        check("commit" not in pair.calls, "有序对不再 commit（commit 会弄脏字段）", repr(pair.calls))

        point_field = [{"id": "S1", "in_opt": "",
                        "label": "enter your response here",
                        "hint": "Find the point at which the slope is -4."}]
        point = Driver("left parenthesis negative 4 divided by 7, negative 9 right parenthesis")
        err = app._fill_fields(point, point_field, ["(-4/7,-9)"])
        check(err == "", "point 语境下的有序对走粘贴", err)
        check("paste" in point.calls, "point 有序对确实用了粘贴", repr(point.calls))
        check("commit" not in point.calls, "point 有序对不再 commit", repr(point.calls))

        multi = Driver("left parenthesis 4 minus sqrt left parenthesis 34 right parenthesis "
                       "right parenthesis divided by 3, left parenthesis 4 plus "
                       "sqrt left parenthesis 34 right parenthesis right parenthesis "
                       "divided by 3")
        err = app._fill_fields(multi, fields, ["(4 - sqrt(34))/3, (4 + sqrt(34))/3"])
        check(err == "", "顶级逗号双解走粘贴并通过", err)
        check("paste" in multi.calls, "双解确实用了粘贴", repr(multi.calls))

        dirty = Driver("left parenthesis 1.5, negative 2.25 right parenthesis")
        err = app._fill_fields(
            dirty, pair_field,
            ["(1.5,-2.25) select: (1.5,-2.25)"])
        check(err == "", "答案里混入 select 时先剥掉再填", err)
        check("paste" in dirty.calls, "剥掉 select 后有序对仍用粘贴", repr(dirty.calls))
    finally:
        try:
            app.hotkeys.stop()
            if app.clip_watcher:
                app.clip_watcher.stop()
        except Exception:
            pass
        root.destroy()

    if fails:
        print(f"RESULT: FAIL（{len(fails)} 项）")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
