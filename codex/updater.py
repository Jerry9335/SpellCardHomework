"""Codex 统一更新：检查整套安装包、下载、校验并启动安装助手。

一个更新包同时包含 Codex 与两册书；两册书自己的更新器在 Codex 分发版中
不再使用。这里只接受 HTTPS 的发布信息，下载必须带 SHA256，校验失败绝不执行。
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import datetime as dt
from pathlib import Path
from typing import Any, Callable

from .paths import ROOT, local_root
from .version import APP_VERSION
from .download import UpdateDownloadJob

USER_AGENT = f"SpellCardCodex/{APP_VERSION}"
DEFAULT_GITHUB_REPO = "Jerry9335/SpellCardHomework"
DEFAULT_GITEE_REPO = "jerry6663/SpellCardHomework"
_MANIFEST_ASSET_NAMES = {
    "codex-update.json",
    "spellcardcodex-update.json",
    "update.json",
}
_SHA_ASSET_SUFFIXES = (".sha256", ".sha256sum", ".sha256.txt")


class UpdateError(RuntimeError):
    pass


def _parse_version(tag: str) -> tuple[int, ...]:
    match = re.search(r"(\d+(?:\.\d+)*)", str(tag or ""))
    if not match:
        return ()
    return tuple(int(part) for part in match.group(1).split("."))


_PRERELEASE_RANK = {
    "dev": 0, "alpha": 1, "a": 1, "beta": 2, "b": 2,
    "pre": 3, "preview": 3, "rc": 4,
}


def version_key(tag: str) -> tuple[int, ...]:
    """比较版本键；预发布版排在同号正式版之前。"""
    text = str(tag or "").strip().lower()
    match = re.search(
        r"(\d+(?:\.\d+)*)(?:[-._ ]?(dev|alpha|a|beta|b|pre|preview|rc)\.?\s*(\d+)?)?",
        text,
    )
    if not match:
        return ()
    nums = [int(part) for part in match.group(1).split(".")]
    pre = match.group(2)
    if pre:
        return tuple(nums + [0, _PRERELEASE_RANK.get(pre, 1), int(match.group(3) or 0)])
    return tuple(nums + [1])


def is_newer(latest: str, current: str = APP_VERSION) -> bool:
    left, right = version_key(latest), version_key(current)
    if not left or not right:
        return False
    length = max(len(left), len(right))
    return (
        left + (0,) * (length - len(left))
        > right + (0,) * (length - len(right))
    )


def _get_bytes(url: str, timeout: float, limit: int = 1_048_576) -> bytes:
    if not str(url).lower().startswith(("https://", "http://")):
        raise UpdateError("更新地址必须是 HTTP(S)")
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, */*"}, method="GET"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(limit)


def _get_json(url: str, timeout: float) -> dict:
    try:
        data = json.loads(_get_bytes(url, timeout).decode("utf-8", "replace"))
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError(f"返回不是 JSON：{exc}") from exc
    if not isinstance(data, dict):
        raise UpdateError("返回格式不对")
    return data


def _get_text(url: str, timeout: float) -> str:
    return _get_bytes(url, timeout).decode("utf-8", "replace").strip()


def _asset_name(asset: dict) -> str:
    return str(asset.get("name") or "")


def _asset_url(asset: dict, fallback: str = "") -> str:
    return str(
        asset.get("browser_download_url")
        or asset.get("download_url")
        or asset.get("url")
        or fallback
    )


def _assets(release: dict) -> list[dict]:
    raw = release.get("assets") or []
    return [asset for asset in raw if isinstance(asset, dict)]


def _setup_asset(assets: list[dict]) -> dict | None:
    candidates = [
        asset for asset in assets
        if _asset_name(asset).lower().endswith(".exe")
        and "codex" in _asset_name(asset).lower()
    ]
    if not candidates:
        candidates = [
            asset for asset in assets if _asset_name(asset).lower().endswith(".exe")
        ]
    if not candidates:
        return None
    preferred = [
        asset for asset in candidates
        if "setup" in _asset_name(asset).lower()
    ]
    return (preferred or candidates)[0]


def _manifest_asset(assets: list[dict]) -> dict | None:
    for asset in assets:
        name = _asset_name(asset).lower()
        if name in _MANIFEST_ASSET_NAMES:
            return asset
    for asset in assets:
        name = _asset_name(asset).lower()
        if name.endswith(".json") and "update" in name:
            return asset
    return None


def _sha_asset(assets: list[dict]) -> dict | None:
    for asset in assets:
        name = _asset_name(asset).lower()
        if name.endswith(_SHA_ASSET_SUFFIXES) or name in (
            "sha256sums", "sha256sums.txt", "checksums.txt"
        ):
            return asset
    return None


def _parse_sha_text(text: str, filename: str = "") -> str:
    for line in str(text or "").splitlines():
        match = re.search(r"\b([A-Fa-f0-9]{64})\b", line)
        if not match:
            continue
        if not filename or filename.lower() in line.lower() or line.lstrip().startswith(match.group(1)):
            return match.group(1).lower()
    match = re.search(r"\b([A-Fa-f0-9]{64})\b", str(text or ""))
    return match.group(1).lower() if match else ""


def _valid_sha(value: Any) -> str:
    text = str(value or "").strip().lower()
    return text if re.fullmatch(r"[a-f0-9]{64}", text) else ""


def _normalize_manifest(data: dict, source: str, release: dict | None = None) -> dict:
    release = release or {}
    version = str(data.get("version") or data.get("tag") or "").strip()
    if not version:
        version = str(release.get("tag_name") or release.get("name") or "").strip()
    if not version:
        raise UpdateError("更新清单没有版本号")
    installer_url = str(
        data.get("installer_url")
        or data.get("download")
        or data.get("url")
        or ""
    ).strip()
    assets = _assets(release)
    asset = _setup_asset(assets)
    if not installer_url and asset is not None:
        installer_url = _asset_url(asset, str(release.get("html_url") or ""))
    installer_name = str(
        data.get("installer_name")
        or (asset.get("name") if asset else "")
        or os.path.basename(urllib.parse.urlparse(installer_url).path)
    )
    size = data.get("size") or (asset.get("size") if asset else 0) or 0
    app_url = str(release.get("html_url") or data.get("url") or "")
    return {
        "version": version.lstrip("vV"),
        "tag": str(data.get("tag") or release.get("tag_name") or version),
        "notes": str(
            data.get("notes")
            or data.get("changelog")
            or release.get("body")
            or ""
        ).strip(),
        "url": app_url,
        "installer_url": installer_url,
        "installer_name": installer_name,
        "size": int(size or 0),
        "sha256": _valid_sha(
            data.get("sha256")
            or (
                str(asset.get("digest") or "").split(":", 1)[-1]
                if asset and "digest" in asset else ""
            )
            or _parse_sha_text(str(release.get("body") or ""), installer_name)
        ),
        "source": source,
        "date": str(
            data.get("date")
            or data.get("published_at")
            or release.get("published_at")
            or release.get("created_at")
            or ""
        )[:10],
        "min_codex": str(data.get("min_codex") or ""),
        "min_bridge": data.get("min_bridge"),
        "installable": False,
        "release": release,
    }


def _read_release_manifest(assets: list[dict], timeout: float) -> dict | None:
    asset = _manifest_asset(assets)
    if asset is None:
        return None
    url = _asset_url(asset)
    if not url:
        return None
    try:
        return _get_json(url, timeout)
    except Exception as exc:
        raise UpdateError(f"更新清单下载失败：{exc}") from exc


def _release_url(source: str, repo: str, gitee_repo: str, tag: str = "") -> str:
    if source == "github":
        base = f"https://github.com/{repo}/releases"
    else:
        base = f"https://gitee.com/{gitee_repo}/releases"
    return f"{base}/tag/{tag}" if tag else f"{base}/latest"


def _from_release(data: dict, source: str, repo: str, gitee_repo: str, timeout: float) -> dict:
    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    if not tag:
        raise UpdateError(("GitHub" if source == "github" else "Gitee") + " 没有版本号")
    fallback = str(data.get("html_url") or _release_url(source, repo, gitee_repo, tag))
    assets = _assets(data)
    asset = _setup_asset(assets)
    manifest = _read_release_manifest(assets, timeout)
    if manifest is not None:
        info = _normalize_manifest(manifest, source, data)
    else:
        installer_url = _asset_url(asset, fallback) if asset is not None else ""
        installer_name = _asset_name(asset) if asset is not None else ""
        digest = str(asset.get("digest") or "") if asset is not None else ""
        sha256 = ""
        if digest.lower().startswith("sha256:"):
            sha256 = _valid_sha(digest.split(":", 1)[1])
        if not sha256:
            sha_asset = _sha_asset(assets)
            if sha_asset is not None:
                try:
                    sha256 = _parse_sha_text(_get_text(_asset_url(sha_asset), timeout), installer_name)
                except Exception:
                    sha256 = ""
        if not sha256:
            sha256 = _parse_sha_text(str(data.get("body") or ""), installer_name)
        info = {
            "version": ".".join(str(part) for part in _parse_version(tag)) or tag.lstrip("vV"),
            "tag": tag,
            "notes": str(data.get("body") or "").strip(),
            "url": fallback,
            "installer_url": installer_url,
            "installer_name": installer_name,
            "size": int(asset.get("size") or 0) if asset is not None else 0,
            "sha256": _valid_sha(sha256),
            "source": source,
            "date": str(data.get("published_at") or data.get("created_at") or "")[:10],
            "min_codex": "",
            "min_bridge": None,
            "installable": False,
            "release": data,
        }
    info["installer_url"] = str(info.get("installer_url") or "").strip() or (
        _asset_url(asset, fallback) if asset is not None else ""
    )
    info["installer_name"] = str(
        info.get("installer_name") or (_asset_name(asset) if asset is not None else "")
        or "SpellCardCodex-Setup-" + str(info.get("version") or "new") + ".exe"
    )
    if not info.get("url"):
        info["url"] = fallback
    info["installable"] = bool(info.get("installer_url") and info.get("sha256"))
    return info


def check(config: dict | None = None, timeout: float = 10.0) -> dict:
    """查询最新版本；只返回发布信息，不下载、不安装、不写配置。"""
    section = dict((config or {}).get("update") or {})
    try:
        timeout = max(1.0, float(timeout))
    except Exception:
        timeout = 10.0
    manifest_url = str(section.get("manifest_url") or "").strip()
    if manifest_url:
        try:
            manifest = _get_json(manifest_url, timeout)
        except Exception as exc:
            raise UpdateError(f"更新清单：{exc}") from exc
        info = _normalize_manifest(manifest, "manifest")
        info["installable"] = bool(info.get("installer_url") and info.get("sha256"))
        return info

    channel = str(section.get("channel") or "auto").strip().lower()
    if channel not in ("auto", "github", "gitee"):
        channel = "auto"
    repo = str(section.get("repo") or DEFAULT_GITHUB_REPO).strip()
    gitee_repo = str(section.get("gitee_repo") or DEFAULT_GITEE_REPO).strip()
    errors: list[str] = []

    def fetch(source: str) -> dict:
        if source == "github":
            url = f"https://api.github.com/repos/{repo}/releases/latest"
        else:
            url = f"https://gitee.com/api/v5/repos/{gitee_repo}/releases/latest"
        try:
            data = _get_json(url, timeout)
            return _from_release(data, source, repo, gitee_repo, timeout)
        except Exception as exc:
            raise UpdateError(f"{source}: {exc}") from exc

    if channel in ("github", "auto"):
        try:
            return fetch("github")
        except Exception as exc:
            errors.append(str(exc))
            if channel == "github":
                raise UpdateError("; ".join(errors)) from exc
    if channel in ("gitee", "auto"):
        try:
            return fetch("gitee")
        except Exception as exc:
            errors.append(str(exc))
            if channel == "gitee":
                raise UpdateError("; ".join(errors)) from exc
    raise UpdateError("; ".join(errors) or "没有可用的更新渠道")


def due(config: dict | None = None, now: float | None = None) -> bool:
    section = dict((config or {}).get("update") or {})
    if not section.get("enabled", True):
        return False
    current = time.time() if now is None else float(now)
    try:
        snooze = float(section.get("snooze_until") or 0)
        if snooze and current < snooze:
            return False
        interval = float(section.get("interval_hours") or 1)
        last = float(section.get("last_check") or 0)
    except Exception:
        interval, last = 1.0, 0.0
    if last <= 0:
        return True
    if interval <= 0:
        return True
    return current - last >= interval * 3600


def snooze_until(day) -> int:
    """End of the selected local calendar day as a Unix timestamp."""
    if isinstance(day, (int, float)):
        selected = dt.date.today() + dt.timedelta(days=int(day))
    elif isinstance(day, dt.date):
        selected = day
    else:
        selected = dt.date.fromisoformat(str(day))
    end = dt.datetime.combine(selected, dt.time(23, 59, 59))
    return int(end.timestamp())


def notes_path(version: str = APP_VERSION) -> Path:
    return ROOT / "assets" / "codex" / "update_notes" / f"{version}.md"


def current_notes(config: dict | None = None) -> str:
    """Markdown release notes for the running version.

    Prefer notes bundled with this build; fall back to notes cached by the updater
    before a silent install, which is useful for releases built without a notes file.
    """
    try:
        bundled = notes_path(APP_VERSION).read_text(encoding="utf-8-sig").strip()
        if bundled:
            return bundled
    except Exception:
        pass
    section = dict(((config or {}).get("update") or {}))
    if str(section.get("pending_notes_version") or "") == APP_VERSION:
        return str(section.get("pending_notes") or "").strip()
    return ""


def updates_dir() -> Path:
    directory = local_root() / "updates"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def installer_path(info: dict) -> Path:
    name = str(info.get("installer_name") or "").strip()
    if not name:
        parsed = urllib.parse.urlparse(str(info.get("installer_url") or ""))
        name = os.path.basename(parsed.path)
    if not name.lower().endswith(".exe"):
        name = f"SpellCardCodex-Setup-{info.get('version', 'new')}.exe"
    safe = "".join(ch if ch not in '\\/:*?"<>|' else "_" for ch in name)
    return updates_dir() / safe


class _LegacySingleThreadUpdateDownloadJob:
    """旧版顺序下载实现；UpdateDownloadJob 现由 codex.download 提供。"""

    def __init__(self, url: str, dest: Path, sha256: str = "", timeout: float = 30.0) -> None:
        self.url = str(url)
        self.dest = Path(dest)
        self.expected_sha256 = _valid_sha(sha256)
        self.timeout = max(5.0, float(timeout))
        self.events: "queue.Queue[dict]" = queue.Queue()
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._total = 0
        self._done = 0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._cancel.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._cancel.set()

    def _emit(self, kind: str, **payload: Any) -> None:
        payload["type"] = kind
        self.events.put(payload)

    def _run(self) -> None:
        part = self.dest.with_name(self.dest.name + ".part")
        try:
            self.dest.parent.mkdir(parents=True, exist_ok=True)
            request = urllib.request.Request(self.url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                try:
                    self._total = int(response.headers.get("Content-Length") or 0)
                except Exception:
                    self._total = 0
                self._emit("progress", done=0, total=self._total)
                digest = hashlib.sha256()
                with open(part, "wb") as output:
                    while True:
                        if self._cancel.is_set():
                            raise InterruptedError("canceled")
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                        digest.update(chunk)
                        self._done += len(chunk)
                        self._emit("progress", done=self._done, total=self._total)
            if self._cancel.is_set():
                raise InterruptedError("canceled")
            actual = digest.hexdigest().lower()
            if self.expected_sha256 and actual != self.expected_sha256:
                try:
                    part.unlink()
                except OSError:
                    pass
                self._emit("error", code="sha256", message="SHA256 校验失败，安装包已丢弃")
                return
            os.replace(part, self.dest)
            self._emit(
                "done", path=str(self.dest), sha256=actual,
                verified=bool(self.expected_sha256), total=self._done,
            )
        except InterruptedError:
            try:
                part.unlink()
            except OSError:
                pass
            self._emit("canceled")
        except Exception as exc:
            try:
                part.unlink()
            except OSError:
                pass
            self._emit("error", code="download", message=str(exc))


_INSTALL_PS = r'''param(
    [Parameter(Mandatory=$true)][string]$Installer,
    [Parameter(Mandatory=$true)][string]$AppDir,
    [Parameter(Mandatory=$true)][string]$AppExe
)
$ErrorActionPreference = 'Stop'
Start-Sleep -Milliseconds 1800
Add-Type -AssemblyName System.Windows.Forms

function Show-Error($message) {
    [System.Windows.Forms.MessageBox]::Show(
        $message, '文文的号外房 · 符卡 Codex 更新',
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Error) | Out-Null
}

try {
    $dirArg = '/DIR="' + $AppDir + '"'
    $instArgs = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART',
                  '/CLOSEAPPLICATIONS', '/TASKS=""', $dirArg)
    $p = Start-Process -FilePath $Installer -ArgumentList $instArgs `
         -Verb RunAs -Wait -PassThru
    if ($p.ExitCode -ne 0) {
        Show-Error ("文文跌了一跤：符卡 Codex 更新失败，安装程序退出码：" + $p.ExitCode)
        exit 1
    }
    if (Test-Path -LiteralPath $AppExe) {
        Start-Process -FilePath $AppExe
    } else {
        Show-Error ("文文把新刊搬完了，却没找到符卡 Codex：" + $AppExe)
        exit 1
    }
} catch {
        Show-Error ("文文跌了一跤：符卡 Codex 更新失败：" + $_.Exception.Message)
    exit 1
}
'''


def start_install(installer: str, app_exe: str, app_dir: str) -> str:
    """生成并启动更新助手：等待 Codex 退出，静默安装，然后重启 Codex。"""
    script = updates_dir() / "install_update.ps1"
    script.write_text(_INSTALL_PS, encoding="utf-8-sig")
    subprocess.Popen(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-WindowStyle", "Hidden", "-File", str(script),
            str(installer), str(app_dir), str(app_exe),
        ],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return str(script)


def build_manifest(
    installer: str,
    *,
    version: str = APP_VERSION,
    installer_url: str = "",
    notes: str = "",
    date: str = "",
    min_codex: str = "2.0",
    min_bridge: int = 1,
) -> dict:
    """发布脚本使用：根据安装包生成 Codex 更新清单。"""
    path = Path(installer)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "schema": 1,
        "version": version,
        "tag": f"v{version}" if not str(version).lower().startswith("v") else version,
        "installer_name": path.name,
        "installer_url": installer_url,
        "size": path.stat().st_size,
        "sha256": digest,
        "notes": notes,
        "date": date,
        "min_codex": min_codex,
        "min_bridge": min_bridge,
    }
