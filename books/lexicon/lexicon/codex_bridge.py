# -*- coding: utf-8 -*-
"""符卡单词簿与 Codex 之间的轻量文件 IPC 桥。

只有同时带 `--from-codex` 与 `--codex-ipc <runtime_dir>` 启动时才会启用。
启用后：

- 约每 2.5 秒写一次 `book_<id>.status.json`（心跳与窗口状态）；
- 约每 300 毫秒轮询 `book_<id>.show.json` / `book_<id>.quit.json`，
  删除文件并调用对应回调；
- 提供 `request_return()` 写 `book_<id>.return.json`，用于请求 Codex 把
  本窗口切回 Codex。

未启用时不创建文件、不挂定时器，也不影响独立运行。模块导入时没有任何
界面或文件副作用。
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

SCHEMA = 1
STATUS_INTERVAL_MS = 2500
POLL_INTERVAL_MS = 300
DEFAULT_BOOK_ID = "lexicon"
_WINDOW_STATES = ("normal", "iconic", "withdrawn")


def parse_codex_bridge_argv(argv=None) -> tuple[bool, Path | None]:
    """解析启动参数，返回 ``(enabled, runtime_dir)``。

    支持 ``--codex-ipc <dir>`` 与 ``--codex-ipc=<dir>`` 两种写法；只有
    ``--from-codex`` 和有效的目录同时存在时才启用。不访问文件系统。
    """
    args = list(sys.argv[1:] if argv is None else argv)
    has_flag = "--from-codex" in args
    runtime: str | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--codex-ipc":
            if index + 1 < len(args):
                value = args[index + 1]
                if value and not value.startswith("--"):
                    runtime = value
                index += 2
                continue
        elif arg.startswith("--codex-ipc="):
            value = arg.split("=", 1)[1]
            if value:
                runtime = value
        index += 1
    if not has_flag or not runtime:
        return False, None
    try:
        path = Path(runtime).expanduser()
        try:
            path = path.resolve()
        except OSError:
            pass
    except (OSError, ValueError):
        return False, None
    return True, path


class CodexBridge:
    """独立于界面的 Codex IPC 桥；可在测试中直接驱动。"""

    def __init__(
        self,
        root,
        book_id: str = DEFAULT_BOOK_ID,
        *,
        on_show,
        on_quit=None,
        on_codex_lost=None,
        argv=None,
    ):
        self.root = root
        self.book_id = book_id or DEFAULT_BOOK_ID
        self._on_show = on_show
        self._on_quit = on_quit
        self._on_codex_lost = on_codex_lost
        self.enabled, self.runtime_dir = parse_codex_bridge_argv(argv)
        self.pid = os.getpid()
        self.started_at = time.time()
        self._closed = False
        self._heartbeat_job = None
        self._poll_job = None
        self._destroy_bind_id = None
        self._codex_heartbeat_path: Path | None = None
        self._codex_watch = False
        self._codex_last_seen: float | None = None
        self._codex_lost_reported = False
        self.status_path: Path | None = None
        self.return_path: Path | None = None
        self.show_path: Path | None = None
        self.quit_path: Path | None = None
        if not self.enabled or self.runtime_dir is None:
            return

        prefix = f"book_{self.book_id}"
        self.status_path = self.runtime_dir / f"{prefix}.status.json"
        self.return_path = self.runtime_dir / f"{prefix}.return.json"
        self.show_path = self.runtime_dir / f"{prefix}.show.json"
        self.quit_path = self.runtime_dir / f"{prefix}.quit.json"
        self._codex_heartbeat_path = self.runtime_dir / "codex_alive.ts"
        self._codex_watch = self._codex_heartbeat_path.exists()
        if self._codex_watch:
            self._codex_last_seen = time.time()
        try:
            self.runtime_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self._bind_destroy()
        self.refresh_status()
        self._schedule_heartbeat()
        self._schedule_poll()

    # ------------------------------------------------------------ 文件读写
    def _atomic_write_json(self, path: Path, payload: dict) -> bool:
        tmp: Path | None = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            tmp = path.with_name(
                f".{path.name}.{self.pid}.{time.time_ns()}.tmp"
            )
            with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
                handle.flush()
                try:
                    os.fsync(handle.fileno())
                except OSError:
                    pass
            os.replace(tmp, path)
            tmp = None
            return True
        except (OSError, TypeError, ValueError):
            return False
        finally:
            if tmp is not None:
                try:
                    tmp.unlink()
                except OSError:
                    pass

    def _window_state(self) -> str:
        try:
            state = self.root.state()
        except Exception:
            return "unknown"
        if state in _WINDOW_STATES:
            return state
        if state == "zoomed":
            return "normal"
        return "unknown"

    def refresh_status(self) -> bool:
        """立即重写状态文件；未启用或已关闭时不做任何事。"""
        if not self.enabled or self._closed or self.status_path is None:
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

    def request_return(self) -> bool:
        """写返回请求；由调用方负责随后隐藏自己的窗口。"""
        if not self.enabled or self._closed or self.return_path is None:
            return False
        payload = {
            "schema": SCHEMA,
            "id": self.book_id,
            "pid": self.pid,
            "time": time.time(),
        }
        return self._atomic_write_json(self.return_path, payload)

    # ------------------------------------------------------------ 定时器
    def _bind_destroy(self) -> None:
        try:
            self._destroy_bind_id = self.root.bind(
                "<Destroy>", self._on_root_destroy, add="+"
            )
        except Exception:
            self._destroy_bind_id = None

    def _on_root_destroy(self, event=None) -> None:
        try:
            widget = getattr(event, "widget", None)
            if widget is None or widget is self.root or str(widget) == str(self.root):
                self.shutdown()
        except Exception:
            pass

    def _schedule_heartbeat(self) -> None:
        if self._closed or not self.enabled:
            return
        try:
            self._heartbeat_job = self.root.after(
                STATUS_INTERVAL_MS, self._heartbeat_tick
            )
        except Exception:
            self._heartbeat_job = None

    def _schedule_poll(self) -> None:
        if self._closed or not self.enabled:
            return
        try:
            self._poll_job = self.root.after(POLL_INTERVAL_MS, self._poll_tick)
        except Exception:
            self._poll_job = None

    def _heartbeat_tick(self) -> None:
        self._heartbeat_job = None
        if self._closed:
            return
        try:
            self.refresh_status()
        except Exception:
            pass
        finally:
            self._schedule_heartbeat()

    def _poll_tick(self) -> None:
        self._poll_job = None
        if self._closed:
            return
        try:
            self.poll_once()
        except Exception:
            pass
        finally:
            self._schedule_poll()

    def poll_once(self) -> None:
        """立即检查一次 show/quit 文件（测试与 timer 共用）。"""
        if self._closed or not self.enabled:
            return
        self._consume(self.show_path, self._on_show)
        if not self._closed:
            self._consume(self.quit_path, self._on_quit)
        if not self._closed:
            self._check_codex_heartbeat()

    def _check_codex_heartbeat(self) -> None:
        """Codex 心跳失联时通知一次，让单词簿降级到独立行为。"""
        path = self._codex_heartbeat_path
        if path is None:
            return
        now = time.time()
        try:
            stamp = float(path.read_text(encoding="utf-8").strip())
        except Exception:
            stamp = 0.0
        if stamp > 0:
            self._codex_watch = True
        if not self._codex_watch:
            return
        if stamp > 0 and (now - stamp) <= 4.0:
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
        if self._on_codex_lost is not None:
            try:
                self._on_codex_lost()
            except Exception:
                pass

    def _consume(self, path: Path | None, callback) -> None:
        if path is None:
            return
        try:
            if not path.exists():
                return
            path.unlink()
        except FileNotFoundError:
            return
        except OSError:
            return
        if callback is None:
            return
        try:
            callback()
        except Exception:
            pass

    def shutdown(self) -> None:
        """取消定时器并删除桥文件；可重复调用。"""
        if getattr(self, "_closed", True):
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
        for path in (
            self.status_path,
            self.show_path,
            self.quit_path,
            self.return_path,
        ):
            if path is None:
                continue
            try:
                path.unlink()
            except OSError:
                pass
