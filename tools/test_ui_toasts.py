# -*- coding: utf-8 -*-
"""UI 行为回归：手动启动、结界开/关 Toast、退治开始/停止 Toast。"""
import os
import queue
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("SHINICHI_CONFIG_DIR", os.path.join(HERE, ".test_config_toast"))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402

from app import App  # noqa: E402

root = tk.Tk()
root.withdraw()
app = App(root)

events = []
app._notify = lambda *args, **kwargs: events.append((args, kwargs))


def drain(timeout: float = 2.0) -> None:
    """把工作线程丢进队列的结果交给 _handle。"""
    end = time.time() + timeout
    while time.time() < end:
        try:
            app._handle(app.q.get(timeout=0.05))
        except queue.Empty:
            continue


# 1) 启动时绝不能自动进入退治：_autostart_web 已被删除。
assert not hasattr(app, "_autostart_web"), "不应再存在自动启动入口"
assert app.web_on is False
print("no autostart OK")

# 2) 点「张开结界」：端口起来后弹“已张开”。
state = {"open": False}
app.web_port_var.set(65530)
app._web_port_open = lambda port: bool(state["open"])
app._launch_answer_browser = lambda: True
def _fake_close(port):
    state["open"] = False
    return "ok"


app._close_answer_browser = _fake_close
app._barrier_last = False
app.browser_var.set(True)
app._toggle_browser()
assert app._barrier_launching is True

state["open"] = True
# 轮询本身必须立刻返回：端口探测在工作线程里（以前会冻 0.4 秒）。
t0 = time.perf_counter()
app._watch_barrier()
cost_ms = (time.perf_counter() - t0) * 1000
assert cost_ms < 50, f"轮询阻塞了主线程 {cost_ms:.0f}ms"

drain()
assert app.browser_var.get() is True
assert any("结界已张开" in a[2] for a, _ in events), events
print("open barrier toast OK")

# 3) 手动关浏览器 / 点关闭结界：弹“已关闭”。
events.clear()
app.browser_var.set(False)
app._toggle_browser()
drain()                      # 工作线程关浏览器 + barrier_closed
app._watch_barrier()         # 再探一次，观察到 True → False
drain()
assert app.browser_var.get() is False
assert any("结界已关闭" in a[2] for a, _ in events), events
print("close barrier toast OK")

# 4) 开始退治 / 停止退治：各弹一条。
events.clear()
app.key_var.set("test-key")
app._ctx = lambda: {"base": "http://example.invalid", "key": "k", "model": "m",
                    "vision": "", "vision_base": "", "vision_key": ""}
app._web_port_open = lambda port: True
app._web_loop = lambda *a, **k: None
app.web_var.set(True)
app._toggle_web()
assert any("退治开始" in a[2] for a, _ in events), events
events.clear()
app.web_var.set(False)
app._toggle_web()
assert any("退治已停止" in a[2] for a, _ in events), events
print("auto start/stop toast OK")

app.web_stop.set()
app.web_on = False
try:
    app.hotkeys.stop()
    app.clip_watcher.stop()
except Exception:
    pass
root.destroy()
print("RESULT: PASS")
