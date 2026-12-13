"""退治进度纯逻辑测试：两条进度条、百分比、高水位、卡住与终止态。"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from modules import auto_progress  # noqa: E402


class FakeClock:
    def __init__(self, t: float = 1000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t

    def advance(self, sec: float) -> None:
        self.t += sec


def main() -> None:
    clk = FakeClock()
    p = auto_progress.AutoProgress(clock=clk)
    p.start()
    p.set_stage("reading")
    base = {1: "correct", 2: "correct", 3: "correct", 4: "incorrect", 5: "partial"}
    p.observe(qno=7, total=20, marks=base, part=[1, 5], part_judged=False)
    snap = p.snapshot()
    assert snap["processed"] == 5 and snap["total_pct"] == 25
    assert snap["total_pct_text"] == "25%"
    assert snap["part_done"] == 0 and snap["part_pct"] == 0
    assert snap["segments"]["current"] == 0
    print("  OK  总进度 5/20 = 25%，Part 1/5 起始 0%")

    # 当前题判过一部分、但还有后续小问：不能计入总进度
    p.observe(qno=7, total=20, marks={**base, 7: "correct"}, part=[2, 5], part_judged=True)
    snap = p.snapshot()
    assert snap["processed"] == 5, snap["processed"]
    assert snap["part_done"] == 2
    print("  OK  多小问未做完不计入总进度")

    # 回翻/重绘：高水位不倒退
    p.observe(qno=7, total=20, marks={**base, 7: "correct"}, part=[1, 5], part_judged=False)
    assert p.snapshot()["part_done"] == 2
    print("  OK  子进度高水位不倒退")

    # 全部小问判完 → 计入总进度
    p.observe(qno=7, total=20, marks={**base, 7: "correct"}, part=[5, 5], part_judged=True)
    snap = p.snapshot()
    assert snap["processed"] == 6 and snap["total_pct"] == 30
    print("  OK  整题完成才推进总进度")

    # 待人工计入“已处理”
    p.observe(qno=8, total=20, marks={**base, 7: "correct"}, blocked=[9], part=[0, 1])
    snap = p.snapshot()
    assert snap["processed"] == 7 and snap["blocked"] == 1
    assert snap["remaining"] == 13
    print("  OK  待人工计入已处理")

    # 总题数未知
    p2 = auto_progress.AutoProgress(clock=clk)
    p2.start()
    p2.observe(qno=3, total=0, marks={}, part=[0, 1])
    snap2 = p2.snapshot()
    assert snap2["unknown_total"] and snap2["total_pct"] is None
    assert snap2["total_pct_text"] == "—%"
    print("  OK  总题数未知显示 —%")

    # 卡住阈值
    p.set_stage("thinking")
    clk.advance(21)
    assert p.snapshot()["stuck"] == 1
    clk.advance(41)
    assert p.snapshot()["stuck"] == 2
    print("  OK  卡住 20s 黄 / 60s 红")

    # 终止态
    p.finish("stuck", "停在 Q8 · Part 2/3")
    snap = p.snapshot()
    assert snap["finished"] and snap["status_key"] == "stuck"
    assert snap["state_role"] == "stuck" and "卡住" in snap["status_label"]
    assert snap["status_detail"].startswith("停在")
    print("  OK  终止态与原因")

    # 百分比取整：<10% 保留一位小数，且不提前 100%
    p3 = auto_progress.AutoProgress(clock=clk)
    p3.start()
    p3.observe(qno=1, total=23, marks={1: "correct"}, part=[0, 1])
    assert p3.snapshot()["total_pct_text"] == "4.3%"
    p4 = auto_progress.AutoProgress(clock=clk)
    p4.start()
    p4.observe(qno=19, total=20, marks={n: "correct" for n in range(1, 20)}, part=[0, 1])
    snap4 = p4.snapshot()
    assert snap4["total_pct"] == 95 and snap4["total_pct_text"] != "100%"
    print("  OK  百分比取整不虚报")

    # 重新开始：先用上一轮完成度垫底，页面快照到了再校正
    p5 = auto_progress.AutoProgress(clock=clk)
    p5.start()
    p5.observe(qno=5, total=20,
               marks={1: "correct", 2: "correct", 3: "correct"}, part=[0, 1])
    p5.finish("stopped")
    p5.start(resume=True)
    s5 = p5.snapshot()
    assert s5["resumed"] and s5["processed"] == 3 and s5["q_total"] == 20
    assert s5["total_pct_text"] == "15%"
    p5.observe(qno=5, total=20, marks={1: "correct"}, part=[0, 1])
    s5 = p5.snapshot()
    assert not s5["resumed"] and s5["processed"] == 1
    print("  OK  重新开始沿用上一轮完成度，再按页面校正")

    p6 = auto_progress.AutoProgress(clock=clk)
    p6.start()
    p6.observe(qno=1, total=6, marks={}, part=[1, 5], part_judged=False)
    p6.set_stage("stopping")
    s6 = p6.snapshot()
    assert s6["status_key"] == "stopping" and s6["status_label"] == "… 正在停止"
    p6.finish("stopped")
    assert p6.snapshot()["status_key"] == "stopped"
    print("  OK  停止中的中间态")

    print("RESULT: PASS")


if __name__ == "__main__":
    main()
