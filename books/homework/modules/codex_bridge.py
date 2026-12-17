"""符卡 Codex ↔ 作业簿 的本机文件桥。

只在同时带有 ``--from-codex`` 与 ``--codex-ipc <dir>`` 启动时启用；
独立启动（或只有 ``--from-codex`` 而没有运行时目录）时不创建任何文件、
定时器或界面。本模块导入时不会碰 Tk，也不会有任何副作用。

运行时文件（UTF-8 JSON，临时文件 + ``os.replace`` 原子写）::

    book_<id>.status.json   作业簿 → Codex   每 ~2.5 秒重写一次
    book_<id>.return.json   作业簿 → Codex   点击“返回符卡 Codex”时写一次
    book_<id>.show.json     Codex → 作业簿   轮询 ~300ms，取走后调用 on_show
    book_<id>.quit.json     Codex → 作业簿   可选；取走后调用 on_quit
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from typing import Callable, Optional

SCHEMA = 1
HEARTBEAT_INTERVAL_MS = 2500
POLL_INTERVAL_MS = 300
_FLAG_FROM_CODEX = "--from-codex"
_FLAG_IPC = "--codex-ipc"


def parse_bridge_argv(argv=None) -> tuple[bool, str]:
    """从 argv 里取出 (是否 --from-codex, 规范化后的运行时目录)。

    ``--codex-ipc`` 既可以后接独立参数（``--codex-ipc <dir>``），也接受
    ``--codex-ipc=<dir>``。缺少取值、取值为空或仅为下一个开关时，
    视为没有传运行时目录。
    """
    args = list(sys.argv if argv is None else argv)
    from_codex = False
    runtime_dir = ""
    i = 0
    while i < len(args):
        arg = str(args[i] or "")
        if arg == _FLAG_FROM_CODEX:
            from_codex = True
        elif arg == _FLAG_IPC:
            if i + 1 < len(args):
                nxt = str(args[i + 1] or "")
                if nxt and not nxt.startswith("--"):
                    runtime_dir = nxt
                    i += 1
        elif arg.startswith(_FLAG_IPC + "="):
            runtime_dir = arg[len(_FLAG_IPC) + 1:]
        i += 1
    if runtime_dir:
        runtime_dir = os.path.abspath(os.path.expanduser(runtime_dir))
    return from_codex, runtime_dir


class CodexBridge:
    """作业簿主窗口与 Codex 之间的文件桥（仅在 bridge 模式下落盘）。"""

    def __init__(self, root, book_id: str = "homework", *, on_show: Callable,
                 on_quit: Optional[Callable] = None,
                 on_codex_lost: Optional[Callable] = None, argv=None) -> None:
        self.root = root
        self.book_id = str(book_id or "homework")
        self.on_show = on_show
        self.on_quit = on_quit
        self.on_codex_lost = on_codex_lost
        from_codex, runtime_dir = parse_bridge_argv(argv)
        self.enabled = bool(from_codex and runtime_dir)
        self.runtime_dir = runtime_dir if self.enabled else None
        self.pid = os.getpid()
        self.started_at = time.time()
        self.status_path: Optional[str] = None
        self.return_path: Optional[str] = None
        self.show_path: Optional[str] = None
        self.quit_path: Optional[str] = None
        self._closed = False
        self._heartbeat_job = None
        self._poll_job = None
        self._show_seen = None
        self._quit_seen = None
        self._destroy_bind_id = None
        self._codex_heartbeat_path = None
        self._codex_watch = False
        self._codex_last_seen: Optional[float] = None
        self._codex_lost_reported = False
        if not self.enabled:
            return

        prefix = f"book_{self.book_id}"
        self.status_path = os.path.join(self.runtime_dir, prefix + ".status.json")
        self.return_path = os.path.join(self.runtime_dir, prefix + ".return.json")
        self.show_path = os.path.join(self.runtime_dir, prefix + ".show.json")
        self.quit_path = os.path.join(self.runtime_dir, prefix + ".quit.json")
        self._codex_heartbeat_path = os.path.join(self.runtime_dir, "codex_alive.ts")
        try:
            self._codex_watch = os.path.exists(self._codex_heartbeat_path)
        except Exception:
            self._codex_watch = False
        if self._codex_watch:
            self._codex_last_seen = time.time()
        try:
            self._destroy_bind_id = self.root.bind(
                "<Destroy>", self._on_root_destroy, add="+")
        except Exception:
            self._destroy_bind_id = None
        # 目录缺失/无权限都不抛：内部写失败会被吞掉，不影响主程序。
        self._write_status()
        self._schedule_heartbeat()
        self._schedule_poll()

    # ------------------------------------------------------------------ 公开 API
    def request_return(self) -> bool:
        """写入「返回符卡 Codex」请求；成功返回 True，未启用/失败返回 False。"""
        if not self.enabled:
            return False
        payload = {
            "schema": SCHEMA,
            "id": self.book_id,
            "pid": self.pid,
            "time": time.time(),
        }
        return self._atomic_write_json(self.return_path, payload)

    def refresh_status(self) -> bool:
        """立刻重写一次状态文件（例如刚隐藏/显示窗口之后）。"""
        return self._write_status()

    def shutdown(self) -> None:
        """取消定时器并删除自己的状态文件；可重复调用。"""
        if self._closed:
            return
        self._closed = True
        for attr in ("_heartbeat_job", "_poll_job"):
            job = getattr(self, attr, None)
            setattr(self, attr, None)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        if self.enabled and self.status_path:
            try:
                os.remove(self.status_path)
            except Exception:
                pass
        try:
            if self._destroy_bind_id:
                self.root.unbind("<Destroy>", self._destroy_bind_id)
        except Exception:
            pass
        self._destroy_bind_id = None

    # ------------------------------------------------------------------ 定时器
    def _schedule_heartbeat(self) -> None:
        if not self.enabled or self._closed:
            return
        try:
            self._heartbeat_job = self.root.after(
                HEARTBEAT_INTERVAL_MS, self._heartbeat_tick)
        except Exception:
            self._heartbeat_job = None

    def _schedule_poll(self) -> None:
        if not self.enabled or self._closed:
            return
        try:
            self._poll_job = self.root.after(POLL_INTERVAL_MS, self._poll_tick)
        except Exception:
            self._poll_job = None

    def _heartbeat_tick(self) -> None:
        self._heartbeat_job = None
        if not self.enabled or self._closed:
            return
        try:
            self._write_status()
        except Exception:
            pass
        self._schedule_heartbeat()

    def _poll_tick(self) -> None:
        self._poll_job = None
        if not self.enabled or self._closed:
            return
        try:
            self._consume_signal(self.show_path, self.on_show, "_show_seen")
            if self.on_quit is not None:
                self._consume_signal(self.quit_path, self.on_quit, "_quit_seen")
            self._check_codex_heartbeat()
        except Exception:
            pass
        self._schedule_poll()

    def _check_codex_heartbeat(self) -> None:
        """Codex 心跳失联时只通知一次，让书降级到自己的窗口/托盘行为。"""
        path = getattr(self, "_codex_heartbeat_path", None)
        if not path or self._closed:
            return
        now = time.time()
        try:
            with open(path, "r", encoding="utf-8") as fh:
                raw = fh.read().strip()
            stamp = float(raw)
        except Exception:
            stamp = 0.0
        if stamp > 0:
            self._codex_watch = True
        if not self._codex_watch:
            # 从未见过 Codex 心跳（例如独立测试/非托管启动）：不擅自改变书的行为。
            return
        fresh = stamp > 0 and (now - stamp) <= 4.0
        if fresh:
            self._codex_last_seen = now
            self._codex_lost_reported = False
            return
        if self._codex_last_seen is None:
            self._codex_last_seen = now
        if now - self._codex_last_seen <= 4.0:
            return
        if self._codex_lost_reported:
            return
        self._codex_lost_reported = True
        if self.on_codex_lost is not None:
            self._safe_call(self.on_codex_lost)

    def _consume_signal(self, path, callback, seen_attr: str) -> bool:
        """取走一个信号文件并调用回调；回调异常不会冒泡到 Tk。"""
        if not path or callback is None:
            return False
        try:
            st = os.stat(path)
        except FileNotFoundError:
            setattr(self, seen_attr, None)
            return False
        except Exception:
            return False
        sig = (getattr(st, "st_mtime_ns", 0), getattr(st, "st_size", 0))
        if getattr(self, seen_attr) == sig:
            # 上一次没能删掉（例如被占用）：已经回调过，这里只继续尝试删除，
            # 不重复触发回调。
            try:
                os.remove(path)
            except FileNotFoundError:
                setattr(self, seen_attr, None)
            except Exception:
                pass
            return False
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        except Exception:
            # 删不掉也先回调一次并记住这个文件，等它被删/内容变化再处理下一个。
            setattr(self, seen_attr, sig)
        else:
            setattr(self, seen_attr, None)
        self._safe_call(callback)
        return True

    # ------------------------------------------------------------------ 状态
    def _window_state(self) -> str:
        try:
            state = str(self.root.state())
        except Exception:
            return "unknown"
        if state == "zoomed":
            return "normal"
        if state in ("normal", "iconic", "withdrawn"):
            return state
        return "unknown"

    def _write_status(self) -> bool:
        if not self.enabled or self._closed:
            return False
        payload = {
            "schema": SCHEMA,
            "id": self.book_id,
            "pid": self.pid,
            "started_at": self.started_at,
            "heartbeat_at": time.time(),
            "window": self._window_state(),
        }
        return self._atomic_write_json(self.status_path, payload)

    # ------------------------------------------------------------------ 落盘
    def _atomic_write_json(self, path: Optional[str], payload: dict) -> bool:
        if not path:
            return False
        tmp = None
        try:
            directory = os.path.dirname(path) or "."
            os.makedirs(directory, exist_ok=True)
            tmp = f"{path}.{self.pid}.{threading.get_ident()}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False)
                fh.flush()
                try:
                    os.fsync(fh.fileno())
                except OSError:
                    pass
            os.replace(tmp, path)
            tmp = None
            return True
        except Exception:
            return False
        finally:
            if tmp:
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    def _safe_call(self, callback) -> bool:
        try:
            callback()
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------ 销毁
    def _on_root_destroy(self, event=None) -> None:
        try:
            widget = getattr(event, "widget", None)
            if widget is not None and widget is not self.root:
                return
        except Exception:
            return
        try:
            self.shutdown()
        except Exception:
            pass
