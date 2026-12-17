"""Unified updater, manifest and downloader tests (no real network)."""
from __future__ import annotations

import hashlib
import http.server
import json
import os
import queue
import re
import socketserver
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from codex import updater


SHA = "a" * 64


class VersionTests(unittest.TestCase):
    def test_versions_and_prerelease_ordering(self) -> None:
        self.assertEqual(updater.version_key("v2.0.0"), (2, 0, 0, 1))
        self.assertLess(
            updater.version_key("2.0.0-beta1"),
            updater.version_key("2.0.0"),
        )
        self.assertTrue(updater.is_newer("2.0.1", "2.0.0"))
        self.assertFalse(updater.is_newer("2.0.0", "2.0.0"))
        self.assertFalse(updater.is_newer("1.9.9", "2.0.0"))

    def test_due(self) -> None:
        cfg = {"update": {"enabled": True, "interval_hours": 24, "last_check": 0}}
        self.assertTrue(updater.due(cfg, now=100))
        cfg["update"]["last_check"] = 1000
        self.assertFalse(updater.due(cfg, now=24 * 3600 - 1))
        self.assertTrue(updater.due(cfg, now=1000 + 24 * 3600 + 1))
        self.assertFalse(updater.due({"update": {"enabled": False}}, now=10**9))


class UpdateManifestTests(unittest.TestCase):
    def test_manifest_url(self) -> None:
        manifest = {
            "schema": 1,
            "version": "2.1.0",
            "tag": "v2.1.0",
            "installer_url": "https://example.test/SpellCardCodex-Setup-2.1.0.exe",
            "installer_name": "SpellCardCodex-Setup-2.1.0.exe",
            "size": 12345,
            "sha256": SHA,
            "notes": "新版本",
            "date": "2026-12-20",
        }
        with mock.patch("codex.updater._get_json", return_value=manifest):
            info = updater.check(
                {"update": {"manifest_url": "https://example.test/codex-update.json"}}
            )
        self.assertEqual(info["version"], "2.1.0")
        self.assertEqual(info["sha256"], SHA)
        self.assertTrue(info["installable"])
        self.assertEqual(info["source"], "manifest")

    def test_release_uses_codex_manifest_asset(self) -> None:
        manifest = {
            "version": "2.1.0",
            "sha256": SHA,
            "installer_url": "https://example.test/SpellCardCodex-Setup-2.1.0.exe",
            "notes": "清单说明",
        }
        release = {
            "tag_name": "v2.1.0",
            "html_url": "https://github.com/Jerry9335/SpellCardCodex/releases/tag/v2.1.0",
            "body": "release body",
            "published_at": "2026-12-20T10:00:00Z",
            "assets": [
                {
                    "name": "codex-update.json",
                    "browser_download_url": "https://example.test/codex-update.json",
                    "size": 200,
                },
                {
                    "name": "SpellCardCodex-Setup-2.1.0.exe",
                    "browser_download_url": "https://example.test/SpellCardCodex-Setup-2.1.0.exe",
                    "size": 12345,
                },
            ],
        }

        def fake(url: str, timeout: float) -> dict:
            if url.endswith("codex-update.json"):
                return manifest
            if "api.github.com" in url:
                return release
            raise AssertionError(url)

        with mock.patch("codex.updater._get_json", side_effect=fake):
            info = updater.check(
                {"update": {"channel": "github", "repo": "Jerry9335/SpellCardCodex"}}
            )
        self.assertEqual(info["version"], "2.1.0")
        self.assertEqual(info["sha256"], SHA)
        self.assertEqual(info["installer_name"], "SpellCardCodex-Setup-2.1.0.exe")
        self.assertTrue(info["installable"])
        self.assertEqual(info["notes"], "清单说明")

    def test_release_without_sha_is_not_installable(self) -> None:
        release = {
            "tag_name": "v2.1.0",
            "html_url": "https://example.test/release",
            "assets": [
                {
                    "name": "SpellCardCodex-Setup-2.1.0.exe",
                    "browser_download_url": "https://example.test/setup.exe",
                }
            ],
        }
        with mock.patch("codex.updater._get_json", return_value=release):
            info = updater.check({"update": {"channel": "github"}})
        self.assertEqual(info["version"], "2.1.0")
        self.assertFalse(info["installable"])

    def test_build_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "SpellCardCodex-Setup-2.0.1.exe"
            path.write_bytes(b"installer-bytes")
            manifest = updater.build_manifest(
                str(path), version="2.0.1", installer_url="https://example.test/setup.exe",
                notes="notes", date="2026-12-20",
            )
        self.assertEqual(manifest["version"], "2.0.1")
        self.assertEqual(manifest["tag"], "v2.0.1")
        self.assertEqual(manifest["installer_name"], "SpellCardCodex-Setup-2.0.1.exe")
        self.assertEqual(manifest["size"], len(b"installer-bytes"))
        self.assertEqual(
            manifest["sha256"], hashlib.sha256(b"installer-bytes").hexdigest()
        )
        self.assertEqual(manifest["min_codex"], "2.0")


class DownloadJobTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        payload = b"SpellCardCodex installer payload" * 2048
        cls.payload = payload

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.sha = hashlib.sha256(payload).hexdigest()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _wait(self, job: updater.UpdateDownloadJob) -> list[dict]:
        events: list[dict] = []
        deadline = time.time() + 8
        while time.time() < deadline:
            try:
                event = job.events.get(timeout=0.2)
            except queue.Empty:
                continue
            events.append(event)
            if event.get("type") in ("done", "error", "canceled"):
                return events
        self.fail("download did not finish")

    def test_download_verifies_sha(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "setup.exe"
            job = updater.UpdateDownloadJob(
                f"http://127.0.0.1:{self.port}/setup.exe", dest, self.sha
            )
            job.start()
            events = self._wait(job)
            self.assertEqual(events[-1]["type"], "done", events)
            self.assertEqual(dest.read_bytes(), self.payload)
            self.assertTrue(events[-1]["verified"])
            self.assertFalse(dest.with_name(dest.name + ".part").exists())

    def test_download_sha_mismatch_discards_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "setup.exe"
            job = updater.UpdateDownloadJob(
                f"http://127.0.0.1:{self.port}/setup.exe", dest, "b" * 64
            )
            job.start()
            events = self._wait(job)
            self.assertEqual(events[-1]["type"], "error")
            self.assertEqual(events[-1]["code"], "sha256")
            self.assertFalse(dest.exists())


class MultiThreadRangeDownloadTests(unittest.TestCase):
    """The configured thread count must produce real concurrent Range workers."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.payload = (b"SpellCardCodex-32-thread-range-payload-" * 1024 * 1024)[:34 * 1024 * 1024]
        cls.max_active = 0
        cls.active = 0
        cls.lock = threading.Lock()
        payload = cls.payload
        outer = cls

        class RangeHandler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                header = self.headers.get("Range") or ""
                match = re.match(r"bytes=(\d+)-(\d+)", header)
                if not match:
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Accept-Ranges", "bytes")
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                start, end = int(match.group(1)), int(match.group(2))
                end = min(end, len(payload) - 1)
                chunk = payload[start:end + 1]
                self.send_response(206)
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Content-Range", f"bytes {start}-{end}/{len(payload)}")
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                # A small per-chunk pause makes simultaneous Range requests observable.
                with outer.lock:
                    outer.active += 1
                    outer.max_active = max(outer.max_active, outer.active)
                try:
                    for offset in range(0, len(chunk), 128 * 1024):
                        self.wfile.write(chunk[offset:offset + 128 * 1024])
                        self.wfile.flush()
                        if len(chunk) > 4096:
                            time.sleep(0.012)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                finally:
                    with outer.lock:
                        outer.active -= 1

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        cls.httpd = Server(("127.0.0.1", 0), RangeHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.sha = hashlib.sha256(payload).hexdigest()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_configured_32_threads_are_real_workers(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "setup.exe"
            job = updater.UpdateDownloadJob(
                f"http://127.0.0.1:{self.port}/setup.exe", dest, self.sha,
                max_threads=32, timeout=20.0,
            )
            events: list[dict] = []
            deadline = time.time() + 40
            job.start()
            while time.time() < deadline:
                try:
                    event = job.events.get(timeout=0.2)
                except queue.Empty:
                    continue
                events.append(event)
                if event.get("type") in ("done", "error", "canceled"):
                    break
            self.assertTrue(events and events[-1]["type"] == "done", events[-3:])
            meta = next(event for event in events if event["type"] == "meta")
            self.assertEqual(meta["threads"], 32)
            self.assertEqual(meta["max_threads"], 32)
            self.assertTrue(meta["ranges"])
            self.assertEqual(job.threads, 32)
            self.assertGreaterEqual(self.max_active, 16)
            self.assertEqual(dest.read_bytes(), self.payload)
            self.assertFalse(dest.with_name(dest.name + ".part").exists())

    def test_lower_thread_count_is_also_honored(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "setup.exe"
            job = updater.UpdateDownloadJob(
                f"http://127.0.0.1:{self.port}/setup.exe", dest, self.sha,
                max_threads=4, timeout=20.0,
            )
            job.start()
            self.assertIsNotNone(job._thread)
            job._thread.join(timeout=40)
            self.assertEqual(job.threads, 4)
            self.assertTrue(dest.is_file())


class InstallerScriptTests(unittest.TestCase):
    def test_install_script_waits_and_restarts(self) -> None:
        self.assertIn("/VERYSILENT", updater._INSTALL_PS)
        self.assertIn("/CLOSEAPPLICATIONS", updater._INSTALL_PS)
        self.assertIn("Start-Process -FilePath $AppExe", updater._INSTALL_PS)
        self.assertIn("Start-Sleep -Milliseconds 1800", updater._INSTALL_PS)


if __name__ == "__main__":
    unittest.main()
