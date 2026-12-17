"""Codex 托管的后台 worker 进程（目前为单词簿复习提醒）。"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from .books import BookSpec
from .paths import runtime_dir


class ReminderWorkerSupervisor:
    """启动并监督 ``--reminder-worker``；不做任何复习规则本身。

    真实业务规则仍在单词簿的 ``lexicon.reminder_worker`` 中。Supervisor 只负责
    进程生命周期、失败退避和 Codex 退出时收尾。
    """

    def __init__(
        self,
        spec: BookSpec | None,
        *,
        runtime: Path | None = None,
        spawn: Callable[..., subprocess.Popen] | None = None,
    ) -> None:
        self._spec = spec
        self._runtime = Path(runtime) if runtime is not None else runtime_dir()
        self._spawn = spawn or subprocess.Popen
        self._proc: subprocess.Popen | None = None
        self._failures: list[float] = []
        self._next_retry = 0.0

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def command(self) -> list[str] | None:
        spec = self._spec
        if spec is None:
            return None
        if spec.exe is not None and spec.exe.is_file():
            return [
                str(spec.exe), "--reminder-worker",
                "--codex-ipc", str(self._runtime),
            ]
        if spec.dev_app is not None and spec.dev_app.is_file():
            return [
                sys.executable or "python", str(spec.dev_app),
                "--reminder-worker", "--codex-ipc", str(self._runtime),
            ]
        return None

    def ensure_running(self, enabled: bool) -> bool:
        """按开关和退避策略启动/重启；返回当前是否有一个在跑。"""
        if not enabled:
            self.stop()
            return False
        self._reap()
        if self.running:
            return True
        now = time.monotonic()
        if now < self._next_retry:
            return False
        cmd = self.command()
        if not cmd:
            return False
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            self._proc = self._spawn(
                cmd, cwd=str(self._spec.working_dir), stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            return True
        except Exception:
            self._proc = None
            self._note_failure(now)
            return False

    def _reap(self) -> None:
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is None:
            return
        self._proc = None
        self._note_failure(time.monotonic())

    def _note_failure(self, now: float) -> None:
        # 五分钟内连续失败五次后先冷处理五分钟，避免狂刷进程。
        self._failures = [t for t in self._failures if now - t <= 300.0]
        self._failures.append(now)
        if len(self._failures) >= 5:
            delay = 300.0
        else:
            delay = (2.0, 5.0, 15.0, 60.0)[min(len(self._failures) - 1, 3)]
        self._next_retry = now + delay

    def stop(self) -> None:
        proc = self._proc
        self._proc = None
        self._next_retry = 0.0
        self._failures.clear()
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.terminate()
            proc.wait(timeout=2.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def poll(self) -> None:
        """让 App 的定时器周期性调用，回收已经退出的 worker。"""
        self._reap()
