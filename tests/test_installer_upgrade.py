"""Static checks for the upgrade-aware Inno Setup script."""
from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ISS = (ROOT / "installer" / "SpellCardCodex.iss").read_text(encoding="utf-8-sig")
EULA = ROOT / "installer" / "EULA.txt"
BUILD = (ROOT / "tools" / "build_codex.ps1").read_text(encoding="utf-8-sig")


class InstallerUpgradeTests(unittest.TestCase):
    def test_detects_old_homework_from_registry_and_exe(self) -> None:
        self.assertIn("8F3A9C21-5B7D-4E6A-9C2F-1D4B7E8A6C10", ISS)
        self.assertIn("InstallLocation", ISS)
        self.assertIn("SpellCardHomework.exe", ISS)
        self.assertIn("GetDefaultCodexDir", ISS)
        self.assertIn("DefaultDirName={code:GetDefaultCodexDir}", ISS)

    def test_backups_cover_homework_data_and_license_registry(self) -> None:
        self.assertIn("{userappdata}\\SpellCardHomework", ISS)
        self.assertIn("{localappdata}\\SpellCardHomework", ISS)
        self.assertIn("HKCU\\Software\\Shinichi\\SpellCardHomework", ISS)
        self.assertIn("if not BackupData then", ISS)

    def test_desktop_and_start_menu_shortcuts_are_replaced(self) -> None:
        self.assertIn("{userdesktop}\\符卡作业簿.lnk", ISS)
        self.assertIn("{commondesktop}\\符卡作业簿.lnk", ISS)
        self.assertIn("{userprograms}\\符卡作业簿", ISS)
        self.assertIn("{commonprograms}\\符卡作业簿", ISS)
        self.assertIn("Check: ShouldCreateDesktopShortcut", ISS)
        self.assertIn("LegacyDesktopFound or ExistingCodexDesktop", ISS)

    def test_build_generates_sha256_sidecar(self) -> None:
        self.assertIn("Get-FileHash", BUILD)
        self.assertIn('$shaFile = "$setup.sha256"', BUILD)

    def test_installer_marker_marks_setup_source(self) -> None:
        self.assertIn('"source":"installer"', ISS)

    def test_license_page_is_chinese_eula(self) -> None:
        self.assertIn("LicenseFile=EULA.txt", ISS)
        self.assertNotIn("LicenseFile=..\\LICENSE", ISS)
        raw = EULA.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "Inno needs UTF-8 BOM for Chinese EULA")
        text = raw.decode("utf-8-sig")
        self.assertIn("符卡 Codex · 最终用户许可协议", text)
        self.assertIn("一、软件性质", text)
        self.assertIn("升级会保留原有配置、API Key、授权与试用记录", text)
        self.assertIn("English summary", text)

    def test_running_apps_block_install_with_retry_prompt(self) -> None:
        for text in (
            "function IsProcessRunning", "function RunningApplicationList",
            "function EnsureAppsClosed", "function PrepareToInstall",
            "tasklist /FI", "MB_RETRYCANCEL", "WizardSilent",
            "SpellCardHomework.exe", "SpellCardCodex.exe", "SpellCardLexicon.exe",
            "检测到以下程序仍在运行", "右键屏幕右下角托盘", "不会修改任何数据",
            "Result := EnsureAppsClosed;",
        ):
            self.assertIn(text, ISS)


if __name__ == "__main__":
    unittest.main()
