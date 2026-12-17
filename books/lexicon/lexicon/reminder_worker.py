"""无界面的单词簿复习提醒 worker。

由符卡 Codex 在启动时托管：只走单词簿自己的配置、词库与提醒规则。
单词簿界面运行时 worker 不发通知（由界面原有的提醒 tick 负责），所以
两册书的基础接入不需要改动单词簿界面的提醒逻辑；Codex 退出后 worker
会因为收不到 Codex 心跳而自行退出。
"""
from __future__ import annotations

import datetime as dt
import os
import time
from pathlib import Path

from . import notifications, sound
from .config import LEXICON_DB, load_config, progress_path, save_config
from .database import Repository
from .instance import SingleInstance, is_ui_running, worker_mutex_name

DEFAULT_INTERVAL_SECONDS = 60.0
INITIAL_DELAY_SECONDS = 5.0
HEARTBEAT_MAX_AGE = 10.0


def parse_runtime_dir(argv: list[str]) -> str:
    args = list(argv or [])
    for index, arg in enumerate(args):
        if arg == "--codex-ipc" and index + 1 < len(args):
            value = str(args[index + 1] or "")
            if value and not value.startswith("--"):
                return os.path.abspath(os.path.expanduser(value))
        if str(arg).startswith("--codex-ipc="):
            value = str(arg).split("=", 1)[1]
            if value:
                return os.path.abspath(os.path.expanduser(value))
    return ""


def _codex_alive(runtime_dir: Path, now: float | None = None) -> bool:
    try:
        stamp = float((runtime_dir / "codex_alive.ts").read_text(encoding="utf-8").strip())
    except Exception:
        return False
    current = time.time() if now is None else float(now)
    return (current - stamp) <= HEARTBEAT_MAX_AGE


def maybe_send_reminder(
    repo: Repository,
    cfg: dict,
    now: dt.datetime | None = None,
    *,
    launch: str = "spellcard-lexicon:review",
    toast=notifications.show_toast,
    play_sound: bool = True,
) -> bool:
    """按单词簿现有规则检查并发送一次提醒；返回是否真的发送。"""
    book_id = int(cfg.get("selected_book_id") or 0)
    if not book_id:
        return False
    book = next((b for b in repo.books() if int(b.get("id") or 0) == book_id), None)
    if not book:
        return False
    current = now or dt.datetime.now()
    summary = repo.book_summary(book_id)
    status = notifications.reminder_status(current, summary["due"], cfg)
    if not status.allowed:
        return False
    plan = repo.book_plan(
        book_id,
        group_size=int(cfg.get("group_size", 15)),
        daily_new=int(cfg.get("daily_new", cfg.get("group_size", 15))),
    )
    title, message = notifications.toast_message(book, plan, summary["due"])
    cue = sound.pick_cue(cfg) if play_sound else ""
    if not toast(title, message, launch=launch, sound=cue):
        return False
    if play_sound:
        sound.advance_cue(cfg)
    notifications.mark_reminder_sent(cfg, current)
    save_config(cfg)
    return True


def _sleep_with_heartbeat(
    runtime_dir: Path,
    seconds: float,
    *,
    heartbeat_grace: float = 10.0,
) -> bool:
    """分段等待；Codex 心跳失联超过 10 秒时返回 False。"""
    deadline = time.monotonic() + max(0.0, seconds)
    codex_lost_since: float | None = None
    while True:
        now = time.monotonic()
        if _codex_alive(runtime_dir, time.time()):
            codex_lost_since = None
        else:
            if codex_lost_since is None:
                codex_lost_since = now
            elif now - codex_lost_since >= heartbeat_grace:
                return False
        if now >= deadline:
            return True
        time.sleep(min(1.0, max(0.05, deadline - now)))


def run_worker(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else [])
    runtime_text = parse_runtime_dir(args)
    if not runtime_text:
        return 2
    runtime_dir = Path(runtime_text)
    instance = SingleInstance(worker_mutex_name())
    if instance.already_running:
        instance.close()
        return 0
    try:
        repo = Repository(LEXICON_DB, progress_path())
    except Exception:
        instance.close()
        return 1
    try:
        interval = DEFAULT_INTERVAL_SECONDS
        try:
            interval = max(5.0, float(os.environ.get(
                "SPELLCARD_LEXICON_WORKER_INTERVAL", str(interval)
            )))
        except Exception:
            interval = DEFAULT_INTERVAL_SECONDS
        if not _sleep_with_heartbeat(runtime_dir, INITIAL_DELAY_SECONDS):
            return 0
        while True:
            if not is_ui_running():
                try:
                    cfg = load_config()
                    maybe_send_reminder(repo, cfg)
                except Exception:
                    pass
            if not _sleep_with_heartbeat(runtime_dir, interval):
                return 0
    finally:
        try:
            repo.close()
        except Exception:
            pass
        instance.close()
