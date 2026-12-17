"""Range-based multi-thread downloader for the unified installer.

The configured thread count is the real number of concurrent HTTP Range workers
(clamped 1..32). Servers without Range support fall back to one stream.
"""
from __future__ import annotations

import hashlib
import json
import os
import queue
import re
import shutil
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from .version import APP_VERSION

USER_AGENT = f"SpellCardCodex/{APP_VERSION}"
MIN_MULTI_BYTES = 4 * 1024 * 1024
CHUNK_UNIT = 1024 * 1024


class UpdateDownloadJob:
    def __init__(
        self,
        url: str,
        dest: Path | str,
        sha256: str = "",
        timeout: float = 30.0,
        max_threads: int = 8,
    ) -> None:
        self.url = str(url)
        self.dest = Path(dest)
        self.expected_sha256 = self._valid_sha(sha256)
        self.timeout = max(5.0, float(timeout or 30.0))
        self.max_threads = max(1, min(32, int(max_threads or 8)))
        self.events: "queue.Queue[dict]" = queue.Queue()
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.RLock()
        self._part = self.dest.with_name(self.dest.name + ".part")
        self._manifest = self._part.with_name(self._part.name + ".json")
        self._url = self.url
        self._etag = ""
        self._ranges = False
        self._total = 0
        self._threads = 1
        self._segments: list[dict] = []
        self._workers: list[threading.Thread] = []
        self._done = 0
        self._error = ""
        self._last_emit = 0.0
        self._last_manifest = 0.0
        self._completed = False

    @staticmethod
    def _valid_sha(value: Any) -> str:
        text = str(value or "").strip().lower()
        return text if re.fullmatch(r"[a-f0-9]{64}", text) else ""

    @property
    def threads(self) -> int:
        return self._threads

    @property
    def max_workers(self) -> int:
        return self.max_threads

    @property
    def total(self) -> int:
        return self._total

    @property
    def downloaded(self) -> int:
        with self._lock:
            return sum(int(seg.get("done") or 0) for seg in self._segments)

    @property
    def segments(self) -> list[dict]:
        with self._lock:
            return [dict(seg) for seg in self._segments]

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        if self._completed:
            return
        self._cancel.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._cancel.set()
        if self._thread is None or not self._thread.is_alive():
            self._cleanup()

    def _emit(self, kind: str, **payload: Any) -> None:
        payload["type"] = kind
        self.events.put(payload)

    def _emit_progress(self, force: bool = False) -> None:
        now = time.time()
        if not force and now - self._last_emit < 0.15:
            return
        self._last_emit = now
        with self._lock:
            done = sum(int(seg.get("done") or 0) for seg in self._segments)
            self._done = done
            total = self._total
            threads = self._threads
        self._emit("progress", done=done, total=total, threads=threads)
        if force or now - self._last_manifest >= 1.0:
            self._save_manifest()

    # ------------------------------------------------------------ metadata
    def _set_response_meta(self, response, status: int) -> int:
        self._url = response.geturl() or self.url
        self._etag = str(
            response.headers.get("ETag") or response.headers.get("Last-Modified") or ""
        )
        if status == 206:
            match = re.search(r"/(\d+)$", str(response.headers.get("Content-Range") or ""))
            total = int(match.group(1)) if match else 0
            self._ranges = bool(total)
            return total
        self._ranges = "bytes" in str(response.headers.get("Accept-Ranges") or "").lower()
        self._total = 0
        try:
            return int(response.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            return 0

    def _probe(self) -> int:
        self._emit("status", text="文文：提着灯笼去问印刷铺，先量一量新刊有多厚……（查询安装包大小与分片支持）")
        headers = {"User-Agent": USER_AGENT, "Range": "bytes=0-0"}
        # Probe with a one-byte GET so we know both total size and real Range support.
        # A HEAD response's Accept-Ranges header is not always truthful on CDNs.
        try:
            request = urllib.request.Request(self.url, headers=headers, method="GET")
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                total = self._set_response_meta(response, int(getattr(response, "status", 200) or 200))
                if total > 0:
                    return total
                raise RuntimeError("印刷铺没有回话，量不出新刊厚度（服务器没有返回文件大小）")
        except Exception as first_exc:
            # Some endpoints reject GET Range but accept a plain HEAD.
            try:
                request = urllib.request.Request(
                    self.url, headers={"User-Agent": USER_AGENT}, method="HEAD"
                )
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    total = self._set_response_meta(response, int(getattr(response, "status", 200) or 200))
                    if total > 0:
                        return total
            except Exception:
                pass
            raise RuntimeError(f"文文：连新刊的厚度都问不到（无法读取安装包大小）：{first_exc}") from first_exc

    # --------------------------------------------------------------- run
    def _run(self) -> None:
        try:
            self.dest.parent.mkdir(parents=True, exist_ok=True)
            self._total = self._probe()
            try:
                free = shutil.disk_usage(self.dest.parent).free
                if free < self._total + 5 * 1024 * 1024:
                    raise RuntimeError("文文：书库的抽屉放不下新刊（磁盘空间不足）")
            except OSError:
                pass
            if self._cancel.is_set():
                self._finish_canceled()
                return

            if self._ranges and self._total >= MIN_MULTI_BYTES:
                chunks = max(1, self._total // CHUNK_UNIT)
                self._threads = max(1, min(self.max_threads, chunks, 32))
            else:
                self._threads = 1
            self._load_or_make_segments()
            self._total = int(self._total)
            self._segments = [
                {
                    "start": int(seg["start"]),
                    "end": int(seg["end"]),
                    "done": max(0, int(seg.get("done") or 0)),
                }
                for seg in self._segments
            ]
            with self._lock:
                self._threads = max(1, len(self._segments))
            self._save_manifest()
            self._emit(
                "meta",
                total=self._total,
                threads=self._threads,
                max_threads=self.max_threads,
                ranges=self._ranges,
                segments=self.segments,
            )
            self._emit_progress(force=True)
            if self._cancel.is_set():
                self._finish_canceled()
                return
            self._spawn_workers()
            self._join_workers()
            if self._cancel.is_set():
                self._finish_canceled()
                return
            if self._error:
                self._finish_error("download", self._error)
                return
            if any(
                int(seg.get("done") or 0) < int(seg["end"]) - int(seg["start"]) + 1
                for seg in self._segments
            ):
                self._finish_error("incomplete", "文文：有几卷新刊只搬了一半（分片没有下载完整）")
                return
            self._finish()
        except Exception as exc:
            if self._cancel.is_set():
                self._finish_canceled()
            else:
                self._finish_error("download", str(exc))

    def _load_or_make_segments(self) -> None:
        old = None
        try:
            old = json.loads(self._manifest.read_text(encoding="utf-8"))
        except Exception:
            old = None
        try:
            part_ok = self._part.is_file() and self._part.stat().st_size == self._total
        except OSError:
            part_ok = False
        valid = (
            part_ok
            and isinstance(old, dict)
            and int(old.get("total") or 0) == self._total
            and str(old.get("etag") or "") == self._etag
            and str(old.get("url") or "") == self._url
            and int(old.get("max_threads") or 0) == self.max_threads
            and int(old.get("threads") or 0) == self._threads
            and isinstance(old.get("segments"), list)
            and len(old.get("segments") or []) == self._threads
        )
        if valid:
            segs: list[dict] = []
            for raw in old["segments"]:
                try:
                    start, end = int(raw["start"]), int(raw["end"])
                    done = max(0, int(raw.get("done") or 0))
                except Exception:
                    valid = False
                    break
                if start < 0 or end < start or end >= self._total:
                    valid = False
                    break
                done = min(done, end - start + 1)
                segs.append({"start": start, "end": end, "done": done})
            if valid and segs and segs[0]["start"] == 0 and segs[-1]["end"] == self._total - 1:
                # Must be contiguous; gaps would silently corrupt a resumed file.
                for left, right in zip(segs, segs[1:]):
                    if left["end"] + 1 != right["start"]:
                        valid = False
                        break
                if valid:
                    self._segments = segs
                    self._done = sum(int(seg["done"]) for seg in segs)
                    return
        # New download, or the user changed thread count: start with the newly
        # configured segment layout rather than silently keeping an old 8-thread plan.
        try:
            if self._part.exists():
                self._part.unlink()
            if self._manifest.exists():
                self._manifest.unlink()
        except OSError:
            pass
        self._segments = self._make_segments(self._threads)
        self._done = 0
        with open(self._part, "wb") as output:
            output.truncate(self._total)

    def _make_segments(self, count: int) -> list[dict]:
        count = max(1, min(int(count), 32))
        base = self._total // count
        segments: list[dict] = []
        start = 0
        for index in range(count):
            end = self._total - 1 if index == count - 1 else start + base - 1
            if end >= start:
                segments.append({"start": start, "end": end, "done": 0})
            start = end + 1
        return segments

    def _spawn_workers(self) -> None:
        self._workers = []
        for index in range(len(self._segments)):
            worker = threading.Thread(
                target=self._worker, args=(index,), daemon=True,
                name=f"codex-update-range-{index + 1}",
            )
            self._workers.append(worker)
            worker.start()

    def _join_workers(self) -> None:
        for worker in self._workers:
            worker.join()
        self._workers = []

    def _worker(self, index: int) -> None:
        attempts = 0
        while not self._cancel.is_set():
            segment = self._segments[index]
            start = int(segment["start"]) + int(segment["done"])
            end = int(segment["end"])
            if start > end:
                return
            try:
                self._download_part(index, start, end)
                return
            except Exception as exc:
                if self._cancel.is_set():
                    return
                attempts += 1
                if attempts >= 3:
                    with self._lock:
                        self._error = f"负责第 {index + 1} 卷的式神跌了一跤（分片下载失败）：{exc}"
                    return
                time.sleep((1.0, 3.0)[min(attempts - 1, 1)])

    def _download_part(self, index: int, start: int, end: int) -> None:
        segment = self._segments[index]
        headers = {"User-Agent": USER_AGENT}
        if self._ranges:
            headers["Range"] = f"bytes={start}-{end}"
        request = urllib.request.Request(self._url, headers=headers)
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            code = int(getattr(response, "status", 200) or 200)
            if self._ranges and code != 206:
                raise RuntimeError("印刷铺不按约定分卷（服务器没有按 Range 返回分片）")
            with open(self._part, "r+b") as output:
                output.seek(start)
                left = end - start + 1
                while left > 0:
                    if self._cancel.is_set():
                        return
                    chunk = response.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    output.write(chunk)
                    with self._lock:
                        segment["done"] = int(segment["done"]) + len(chunk)
                    left -= len(chunk)
                    self._emit_progress()
                if left > 0 and not self._cancel.is_set():
                    raise RuntimeError("这一卷新刊还没有搬完（分片未下载完整）")

    def _save_manifest(self) -> None:
        try:
            with self._lock:
                payload = {
                    "url": self._url,
                    "total": self._total,
                    "etag": self._etag,
                    "max_threads": self.max_threads,
                    "threads": self._threads,
                    "segments": [dict(seg) for seg in self._segments],
                }
                self._last_manifest = time.time()
                self._manifest.parent.mkdir(parents=True, exist_ok=True)
                temp = self._manifest.with_suffix(".json.tmp")
                temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                os.replace(temp, self._manifest)
        except Exception:
            pass

    # -------------------------------------------------------------- finish
    def _sha256(self, path: Path) -> str:
        digest = hashlib.sha256()
        with open(path, "rb") as source:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
        return digest.hexdigest().lower()

    def _finish(self) -> None:
        self._emit("status", text="文文：新刊到手，正在验明正身、检查封缄……（校验 SHA256）")
        actual = self._sha256(self._part)
        if self.expected_sha256 and actual != self.expected_sha256:
            self._cleanup()
            self._emit("error", code="sha256", message="文文：封缄不对！SHA256 校验失败，这卷新刊已被退回丢弃")
            self._completed = True
            return
        os.replace(self._part, self.dest)
        try:
            self._manifest.unlink()
        except OSError:
            pass
        self._completed = True
        self._done = self._total
        self._emit(
            "done", path=str(self.dest), sha256=actual,
            verified=bool(self.expected_sha256), total=self._total,
            threads=self._threads,
        )

    def _finish_canceled(self) -> None:
        self._cleanup()
        self._emit("canceled")

    def _finish_error(self, code: str, message: str) -> None:
        self._cleanup()
        self._emit("error", code=code, message=message)

    def _cleanup(self) -> None:
        with self._lock:
            self._segments = []
            self._done = 0
        for path in (self._part, self._manifest):
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass
