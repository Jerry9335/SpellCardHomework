"""只读查询符卡作业簿的授权状态，供 Codex 卡片/关于页展示。

Codex 不签发、不验签、不写许可文件；真正激活/试用仍由作业簿自己完成。
"""
from __future__ import annotations

import json
import os
import sys
import time
import traceback
from dataclasses import dataclass

from .paths import BOOKS_DIR


def _log_probe_error(stage: str, detail: str = "") -> None:
    """Best-effort diagnostic only when the read-only probe hits an exception."""
    try:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "SpellCardCodex")
        os.makedirs(folder, exist_ok=True)
        if not detail:
            detail = traceback.format_exc()
        line = (
            f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {stage} "
            f"frozen={getattr(sys, 'frozen', False)} exe={sys.executable}\n{detail}\n"
        )
        with open(os.path.join(folder, "license_probe.log"), "a", encoding="utf-8") as handle:
            handle.write(line)
    except Exception:
        pass


@dataclass(frozen=True)
class HomeworkLicenseInfo:
    access: str
    message: str
    days: int
    machine: str

    @property
    def is_locked(self) -> bool:
        return self.access in ("fresh", "expired", "tampered")

    @property
    def is_trial(self) -> bool:
        return self.access == "trial"


def _license_record_from(path: str, lic) -> dict:
    """Read only: decrypt the exact same record Homework writes, never rewrite it."""
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            raw = json.load(handle)
    except Exception:
        return {}
    if not isinstance(raw, dict):
        return {}
    if raw.get("v") == 2 and raw.get("payload"):
        payload = str(raw.get("payload") or "")
        if not payload.startswith("dpapi:"):
            return {}
        try:
            text = lic.settings._unprotect(payload)
            rec = json.loads(text)
        except Exception:
            return {}
        return rec if isinstance(rec, dict) else {}
    code = str(raw.get("code") or "").strip()
    return {"code": code} if code else {}


def _read_license_readonly(lic, book_root) -> tuple[str, str, int]:
    """Prefer a pure read of %APPDATA%\\SpellCardHomework\\license.json.

    ``license.status()`` may rewrite the record while refreshing its anti-clock
    stamp. Doing that from Codex can fail (or race the real Homework process),
    which previously surfaced as the misleading "读取不到授权状态" card. Licenses
    live in Homework's real AppData; an explicit test config is only a fallback.
    """
    paths: list[str] = []
    appdata = os.environ.get("APPDATA") or os.path.expanduser("~")
    paths.append(os.path.join(appdata, "SpellCardHomework", "license.json"))
    try:
        configured = str(lic.license_path())
        if configured not in paths:
            paths.append(configured)
    except Exception:
        pass
    if book_root:
        paths.append(os.path.join(str(book_root), "license.json"))
    record: dict = {}
    for path in paths:
        record = _license_record_from(path, lic)
        if record.get("code"):
            break
    code = str(record.get("code") or "").strip()
    if code:
        ok, message, expiry, _hit = lic._verify_detail(code)
        if ok:
            now = int(time.time())
            seen = int(lic._safe_int(record.get("seen")) or 0)
            tolerance = int(getattr(lic, "LICENSE_CLOCK_TOLERANCE", 6 * 3600))
            if not (expiry and seen and now < seen - tolerance):
                return "licensed", str(message), 0
    state, days, message = lic.trial_status(update=False)
    return str(state), str(message), int(days)


def read_homework_license() -> HomeworkLicenseInfo:
    book_root = BOOKS_DIR / "homework"
    added = False
    if book_root.is_dir() and str(book_root) not in sys.path:
        sys.path.insert(0, str(book_root))
        added = True
    try:
        from modules import license as lic

        try:
            access, message, days = _read_license_readonly(lic, book_root)
        except Exception:
            # Last-resort compatibility with older Homework modules; never let a
            # display probe fail just because one helper is missing.
            _log_probe_error("readonly")
            access, message, days = lic.check_access(update=False)
        try:
            machine = lic.machine_code()
        except Exception:
            machine = "-"
        return HomeworkLicenseInfo(
            access=str(access), message=str(message), days=int(days or 0), machine=str(machine)
        )
    except Exception:
        _log_probe_error("outer")
        # 读不到不等于一定没有授权：交给作业簿自己的门禁处理，保持卡片可翻开。
        return HomeworkLicenseInfo(
            access="unknown",
            message="由作业簿自行校验授权状态",
            days=0,
            machine="-",
        )
    finally:
        if added:
            try:
                sys.path.remove(str(book_root))
            except ValueError:
                pass
