"""Release guardrails for update channels and the post-upgrade letter."""
from __future__ import annotations

import json
import re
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

    def test_readmes_restore_visitor_counter_github_badges_screenshots_and_star_chart(self):
        # In the source checkout the published docs are generated from website/;
        # in the repository checkout they live directly under docs/.
        published = ROOT / "docs"
        if not (published / "assets" / "img").is_dir():
            published = ROOT / "website"
        self.assertTrue((published / "assets" / "img" / "icon.png").is_file())
        for name in ("README.md", "README.en.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("count.getloli.com/@SpellCardHomework", text, name)
            self.assertIn("GitHub-SpellCardHomework", text, name)
            self.assertIn("img.shields.io/github/stars/Jerry9335/SpellCardHomework", text, name)
            self.assertIn("## 截图" if name == "README.md" else "## Screenshots", text, name)
            self.assertIn("api.star-history.com/chart?repos=jerry9335/spellcardhomework", text, name)
            self.assertIn("jerry9335/spellcardhomework&type=date&theme=dark&legend=top-left", text, name)
            refs = sorted(set(re.findall(r"docs/assets/img/([A-Za-z0-9_.-]+)", text)))
            self.assertGreaterEqual(len(refs), 15, f"{name} should show the real shell and both books")
            for ref in refs:
                self.assertTrue((published / "assets" / "img" / ref).is_file(), f"{name}: missing docs/assets/img/{ref}")
            # Counter/star chart must stay at the top and bottom respectively.
            self.assertLess(text.index("count.getloli.com/@SpellCardHomework"), text.index("## 截图" if name == "README.md" else "## Screenshots"))
            self.assertGreater(text.index("api.star-history.com/chart"), text.index("## Star History"))

    def test_gitee_archive_notice_is_in_both_readmes_and_every_website_page(self):
        published = ROOT / "docs"
        if not (published / "assets" / "img").is_dir():
            published = ROOT / "website"
        zh = (ROOT / "README.md").read_text(encoding="utf-8")
        en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        for needle in ("Gitee 停更说明", "1.2.3", "348.6 MB", "100 MB", "深表歉意", "唯一持续更新"):
            self.assertIn(needle, zh)
        for needle in ("Gitee archive notice", "1.2.3", "348.6 MB", "100 MB", "sincerely apologise", "only continuously updated"):
            self.assertIn(needle, en)
        for page in sorted(published.glob("*.html")):
            html = page.read_text(encoding="utf-8")
            self.assertIn('class="archive-notice"', html, f"{page.name}: top Gitee notice missing")
            self.assertIn("Gitee 仓库停更于旧的符卡作业簿 1.2.3", html, page.name)
            self.assertIn("深表歉意", html, page.name)
            self.assertIn("348.6 MB", html, page.name)
            self.assertIn("100 MB", html, page.name)
            self.assertNotIn("失败回退 Gitee", html, page.name)
        dl = (published / "download.html").read_text(encoding="utf-8")
        self.assertNotIn("从 Gitee Releases 下载", dl)
        self.assertIn("Gitee：仅旧版 1.2.3 归档", dl)


if __name__ == "__main__":
    unittest.main()
