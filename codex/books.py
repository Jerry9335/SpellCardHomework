"""两册书的清单读取、启动、进程跟踪与窗口切换。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .paths import BOOKS_DIR, ROOT
from . import book_bridge
from .paths import runtime_dir
from .win32 import find_process_main_window, focus_window, is_window_iconic


class BookError(RuntimeError):
    pass


@dataclass(frozen=True)
class BookSpec:
    id: str
    title: str
    subtitle: str
    working_dir: Path
    exe: Path | None
    dev_app: Path | None
    args: tuple[str, ...]
    window_title: str = ""
    version: str = ""
    order: int = 0


def _resolve_inside(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as exc:
        raise BookError(f"路径越出 Codex 目录：{relative}") from exc
    return path


def load_specs(books_dir: Path | None = None) -> list[BookSpec]:
    """读取 books/*.json，目录本身（books/homework 等）不是清单。"""
    directory = books_dir or BOOKS_DIR
    specs: list[BookSpec] = []
    if not directory.is_dir():
        return specs
    for manifest in sorted(directory.glob("*.json")):
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or not data.get("id") or not data.get("working_dir"):
            continue
        book_id = str(data["id"])
        working_dir = _resolve_inside(ROOT, str(data["working_dir"]))
        exe_rel = str(data.get("exe") or "").strip()
        dev_rel = str(data.get("dev_app") or "").strip()
        exe = (working_dir / exe_rel) if exe_rel else None
        dev_app = (working_dir / dev_rel) if dev_rel else None
        raw_args = data.get("args") or []
        args = tuple(str(item) for item in raw_args) if isinstance(raw_args, list) else ()
        specs.append(
            BookSpec(
                id=book_id,
                title=str(data.get("title") or book_id),
                subtitle=str(data.get("subtitle") or ""),
                working_dir=working_dir,
                exe=exe,
                dev_app=dev_app,
                args=args,
                window_title=str(data.get("window_title") or ""),
                version=str(data.get("version") or ""),
                order=int(data.get("order") or 0),
            )
        )
    specs.sort(key=lambda item: (item.order, item.id))
    return specs


class BookManager:
    def __init__(self, specs: list[BookSpec] | None = None) -> None:
        self._specs = list(specs) if specs is not None else load_specs()
        self._by_id = {spec.id: spec for spec in self._specs}
        self._procs: dict[str, subprocess.Popen] = {}

    @property
    def specs(self) -> list[BookSpec]:
        return list(self._specs)

    def get(self, book_id: str) -> BookSpec | None:
        return self._by_id.get(book_id)

    def is_running(self, book_id: str) -> bool:
        proc = self._procs.get(book_id)
        if proc is None:
            return False
        if proc.poll() is None:
            return True
        self._procs.pop(book_id, None)
        return False

    def running_ids(self) -> list[str]:
        self.poll()
        return list(self._procs)

    def poll(self) -> list[tuple[str, int | None]]:
        exited: list[tuple[str, int | None]] = []
        for book_id, proc in list(self._procs.items()):
            code = proc.poll()
            if code is not None:
                self._procs.pop(book_id, None)
                exited.append((book_id, code))
        return exited

    def _command(self, spec: BookSpec) -> tuple[list[str], Path]:
        if not spec.working_dir.is_dir():
            raise BookError(f"书目录不存在：{spec.working_dir}")
        args = list(spec.args)
        if "--from-codex" in args and "--codex-ipc" not in args:
            args.extend(["--codex-ipc", str(runtime_dir())])
        if spec.exe is not None and spec.exe.is_file():
            return [str(spec.exe), *args], spec.working_dir
        if spec.dev_app is not None and spec.dev_app.is_file():
            interpreter = Path(sys.executable)
            pythonw = interpreter.with_name("pythonw.exe")
            if os.name == "nt" and pythonw.is_file():
                interpreter = pythonw
            return [str(interpreter), str(spec.dev_app), *args], spec.working_dir
        raise BookError(f"找不到「{spec.title}」的运行程序或开发入口。")

    def launch(self, book_id: str) -> subprocess.Popen:
        spec = self.get(book_id)
        if spec is None:
            raise BookError(f"没有这册书：{book_id}")
        if self.is_running(book_id):
            raise BookError(f"「{spec.title}」已经在运行。")
        book_bridge.prepare_launch(book_id)
        command, cwd = self._command(spec)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        env = dict(os.environ)
        env["SPELLCARD_CODEX_CHILD"] = "1"
        # 开发态直接跑源码时，可能与本机已安装的旧作业簿同时存在；给副本一条并行入口。
        if spec.exe is None or not spec.exe.is_file():
            env["SHINICHI_ALLOW_MULTI"] = "1"
        try:
            proc = subprocess.Popen(
                command,
                cwd=str(cwd),
                env=env,
                creationflags=creationflags,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise BookError(f"启动「{spec.title}」失败：{exc}") from exc
        self._procs[book_id] = proc
        return proc

    def focus(self, book_id: str) -> bool:
        spec = self.get(book_id)
        proc = self._procs.get(book_id)
        if spec is None or proc is None or proc.poll() is not None:
            return False
        # 用户明确要把书叫回来时，取消同一次“返回 Codex”里还没被消费的请求。
        book_bridge.consume_return_request(book_id)
        hwnd = find_process_main_window(proc.pid, spec.window_title or None)
        if hwnd:
            return focus_window(hwnd)
        if book_bridge.bridge_alive(book_id, proc.pid):
            return book_bridge.request_show(book_id, proc.pid)
        return False

    def request_quit(self, book_id: str) -> bool:
        """请书进程真正退出；优先走文件桥，桥不可用时终止进程。"""
        spec = self.get(book_id)
        proc = self._procs.get(book_id)
        if spec is None or proc is None or proc.poll() is not None:
            return False
        if book_bridge.bridge_alive(book_id, proc.pid):
            if book_bridge.request_quit(book_id, proc.pid):
                return True
        try:
            proc.terminate()
            return True
        except Exception:
            return False

    def wait_exit(self, timeout: float = 3.0) -> list[str]:
        """等待当前跟踪的书退出；用于更新/卸载前收尾。返回仍未退出的书。"""
        deadline = time.monotonic() + max(0.0, float(timeout))
        while True:
            self.poll()
            if not self._procs or time.monotonic() >= deadline:
                break
            time.sleep(0.05)
        return list(self._procs)

    def force_quit(self, book_id: str) -> bool:
        """等待超时后的最后手段；只用于更新前收尾，不用于普通返回大厅。"""
        proc = self._procs.get(book_id)
        if proc is None or proc.poll() is not None:
            return False
        try:
            proc.terminate()
            return True
        except Exception:
            return False

    def window_visible(self, book_id: str) -> bool:
        """书的可见主窗口是否正显示（最小化不算）。"""
        spec = self.get(book_id)
        proc = self._procs.get(book_id)
        if spec is None or proc is None or proc.poll() is not None:
            return False
        hwnd = find_process_main_window(proc.pid, spec.window_title or None)
        return bool(hwnd and not is_window_iconic(hwnd))

    def consume_return_requests(self) -> list[str]:
        """消费书的“返回符卡 Codex”请求；返回对应书 id 列表。"""
        returned: list[str] = []
        for book_id in list(self._procs):
            if not self.is_running(book_id):
                continue
            if book_bridge.consume_return_request(book_id):
                returned.append(book_id)
        return returned

    def reveal_running_books(self) -> None:
        """Codex 正常退出时让隐藏的书重新出现，避免失去宿主后找不到窗口。"""
        for book_id in list(self._procs):
            if not self.is_running(book_id):
                continue
            spec = self.get(book_id)
            proc = self._procs.get(book_id)
            if spec is None or proc is None:
                continue
            if find_process_main_window(proc.pid, spec.window_title or None):
                continue
            if book_bridge.bridge_alive(book_id, proc.pid):
                book_bridge.request_show(book_id, proc.pid)
