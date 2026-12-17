"""Release guardrails for update channels and the post-upgrade letter."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from codex import config, updater
from codex.version import APP_VERSION

ROOT = Path(__file__).resolve().parents[1]


class UpdateReleaseReadinessTests(unittest.TestCase):
    def test_default_release_channels_use_existing_repository_names(self):
        # The existing repositories must not be renamed for Codex 2.0.
        self.assertEqual(updater.DEFAULT_GITHUB_REPO, "Jerry9335/SpellCardHomework")
        self.assertEqual(updater.DEFAULT_GITEE_REPO, "jerry6663/SpellCardHomework")
        self.assertEqual(config.DEFAULTS["update"]["repo"], updater.DEFAULT_GITHUB_REPO)
        self.assertEqual(config.DEFAULTS["update"]["gitee_repo"], updater.DEFAULT_GITEE_REPO)
        self.assertEqual(
            updater._release_url("github", updater.DEFAULT_GITHUB_REPO, updater.DEFAULT_GITEE_REPO),
            "https://github.com/Jerry9335/SpellCardHomework/releases/latest",
        )
        self.assertEqual(
            updater._release_url("gitee", updater.DEFAULT_GITHUB_REPO, updater.DEFAULT_GITEE_REPO),
            "https://gitee.com/jerry6663/SpellCardHomework/releases/latest",
        )

    def test_legacy_broken_defaults_are_migrated_but_custom_repo_is_kept(self):
        with tempfile.TemporaryDirectory(prefix="sc-codex-config-") as td:
            path = Path(td) / "codex.json"
            path.write_text(json.dumps({"update": {
                "repo": "Jerry9335/SpellCardCodex",
                "gitee_repo": "jerry6663/SpellCardCodex",
                "last_error": "github: 返回不是 JSON：HTTP Error 404: Not Found",
                "channel": "auto",
            }}), encoding="utf-8")
            with mock.patch.object(config, "config_path", return_value=path):
                loaded = config.load_config()["update"]
            self.assertEqual(loaded["repo"], "Jerry9335/SpellCardHomework")
            self.assertEqual(loaded["gitee_repo"], "jerry6663/SpellCardHomework")
            self.assertEqual(loaded["last_error"], "")
            self.assertEqual(loaded["channel"], "auto")
            # Explicit third-party mirrors are a supported choice, never overwritten.
            path.write_text(json.dumps({"update": {
                "repo": "SomeUser/MyMirror", "gitee_repo": "SomeUser/GiteeMirror",
                "last_error": "offline",
            }}), encoding="utf-8")
            with mock.patch.object(config, "config_path", return_value=path):
                custom = config.load_config()["update"]
            self.assertEqual(custom["repo"], "SomeUser/MyMirror")
            self.assertEqual(custom["gitee_repo"], "SomeUser/GiteeMirror")
            self.assertEqual(custom["last_error"], "offline")

    def test_bundled_letter_is_the_chosen_letter_edition_and_thanks_everyone(self):
        notes = (ROOT / "assets" / "codex" / "update_notes" / f"{APP_VERSION}.md").read_text(encoding="utf-8")
        self.assertIn("写给每一位翻开书库的人", notes)
        self.assertIn("从一张作业纸，到一座亮着灯的书库", notes)
        self.assertIn("谢谢每一位使用者", notes)
        self.assertIn("符卡作业簿", notes)
        self.assertIn("符卡 Codex", notes)
        self.assertIn("符卡单词簿", notes)
        self.assertGreater(len(notes), 600)


if __name__ == "__main__":
    unittest.main()
