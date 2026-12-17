# SpellCard Codex · 符卡 Codex

> Two grimoires, one page at a time.

[![GitHub](https://img.shields.io/badge/GitHub-SpellCardHomework-12100E?logo=github&logoColor=white)](https://github.com/Jerry9335/SpellCardHomework)
[![Gitee](https://img.shields.io/badge/Gitee-SpellCardHomework-C71D23?logo=gitee&logoColor=white)](https://gitee.com/jerry6663/SpellCardHomework)
![Windows](https://img.shields.io/badge/Windows%2010%20%2F%2011-x64-0078D6?logo=windows&logoColor=white)
![Version](https://img.shields.io/badge/Codex-v2.0-e8c37c)
[![License](https://img.shields.io/badge/Code-MIT-e8c46a)](./LICENSE)

[中文说明](./README.md) · [Website / Download](https://jerry9335.github.io/SpellCardHomework/) · [Releases](https://github.com/Jerry9335/SpellCardHomework/releases) · [Privacy Policy](./PRIVACY.md)

![SpellCard Codex splash](docs/assets/img/codex-splash.jpg)

**SpellCard Codex is a non-commercial Touhou Project fan-made desktop suite for Windows 10 / 11.** It is not one oversized window. It is a library that keeps two books together: **SpellCard Homework** remains Volume I, and **SpellCard Lexicon** is Volume II. The Codex shell is the shared entrance, tray, mini capsule, settings center and updater.

> **Upgrading from SpellCard Homework?** Your existing install location, settings, API key, licence/trial state and study progress are preserved. You do not need to buy another licence. SpellCard Homework has not gone away — it simply lives inside a larger library now.

## The two books

| Volume I · SpellCard Homework | Volume II · SpellCard Lexicon |
| --- | --- |
| Screenshot OCR, formulas and translation, model answers, Pearson / Chaoxing web assistance, usage ledger and balance checks. | 10 main word books, 398 original lists, 100 IELTS story vocabulary sets; unsealing, memory corridor, inscription and Spell Card trials. |
| Book version **1.2.3**; licensing and study data remain independent. | Book version **0.2.0**; progress stays on this computer and the book is free to use. |

See the [website features page](https://jerry9335.github.io/SpellCardHomework/features.html) for details and the boundaries of each feature.

## What is new in SpellCard Codex 2.0

- **One entrance**: a new splash opens the Codex hall. Both books can be opened from their hall cards, the tray or the floating capsule.
- **Unified tray and mini capsule**: one tray icon for the suite. The 88×88 capsule is draggable and expands a six-action menu on hover. Left click returns to the last view; right click jumps to Hall, Homework, Lexicon, Settings, About or Exit. Multi-monitor changes are kept inside a visible work area.
- **Unified settings center**: switch the target between **Codex / Homework / Lexicon** at the top; each book's native settings panel is embedded in the same container. Codex settings are a draft until **Save**: closing with unsaved edits asks first.
- **Books return to the shelf**: going back to the hall lets the books quit normally and flush state; each book can instead be allowed to stay in the background. Exiting Codex asks managed books to save and quit before any forced cleanup.
- **Unified updates**: Codex checks the release channel for the complete suite. It checks hourly by default, tries GitHub first and falls back to Gitee. A newer release opens the update window and raises a notification.
- **A letter after upgrading**: on the first launch after an update, the bundled release notes for that version are shown in a window pinned above all other windows. They do not steal keyboard focus and can be dismissed normally.
- **About and thanks**: the About Program / About Authors / Thanks pages were rewritten for Codex, including users, contributors and companions of both books.

### How updates work

1. **Automatic check** — enabled by default on first launch and at the configured interval. It reads release metadata from GitHub Releases, Gitee Releases or a user-supplied HTTPS manifest. Metadata only: nothing is installed automatically.
2. **You choose to fetch** — the update window shows version, date, notes and estimated size. Click **Fetch the new issue and update** to download.
3. **Parallel Range download** — 8 threads by default, configurable 1–32; servers without Range support fall back to a single stream. Incomplete part files may resume when the target and configuration are unchanged.
4. **SHA256 required** — the manifest must provide a valid SHA256; the downloaded installer is verified before it can run. The release page also ships `SpellCardCodex-Setup-2.0.0.exe.sha256` for manual verification.
5. **You confirm installation** — after verification the button becomes **Seal the luggage, exit and install**. Updates are deliberately semi-automatic: download and installation each require your click, never a silent forced install. The helper waits for Codex to exit, runs the unified Inno Setup installer, then relaunches Codex. The first launch of the new version displays its release notes on top.

> Download official builds only from this repository's GitHub or Gitee Releases. Every installer must carry a matching SHA256.

## SpellCard Homework · Volume I

- **Screenshot OCR**: F8 full screen / window / region with local Windows OCR or your configured vision model.
- **Model answers**: DeepSeek, OpenAI, SiliconFlow, OpenRouter, Alibaba Cloud Bailian, Zhipu, Kimi, Volcano Ark, Tencent Hunyuan and local Ollama / LM Studio / compatible endpoints. Answer and vision models are configured separately.
- **Reading aids**: formula layout, automatic translation of English questions, optional auto watch, clipboard image watch (off by default), answer history and follow-up questions.
- **Web modes**: an isolated browser profile and local debugging port drive Edge / Chrome. Pearson keeps its existing auto-answer workflow.
- **Chaoxing / 学习通 (laboratory feature)**: dedicated profile, default port 9223, manual login; the app does not save platform passwords or read cookies from your personal browser. In the main **Start Extermination** entry, an ordinary chapter runs in combined mode: play the current video at normal 1.0×, fill and read back ordinary knowledge tests with the configured model, submit only when the whole page passes checks, then advance to the next section when all task points are complete. Existing answers are preserved and never auto-submitted. Unexpected dialogs, unknown task types, explicit exams or timed pages stop the run. The page is labelled experimental because platforms change; use it only where you are permitted to do so.
- **Usage ledger and balance**: local tokens, duration and estimated cost per call; optional balance checks for supported providers; CSV export.
- **Per-machine licence**: offline Ed25519 signatures, 3-day first-run trial. Codes bind to a machine; moving computers or reinstalling Windows requires a new code. Codex itself is free and never issues or edits licence files.
- **Art and atmosphere**: morning/noon/night themes, true glass, Snow View, seasonal touches, ringing tones and the shrine offering box live inside the book. The standalone book no longer plays the old splash or old full-screen onboarding; Codex provides the new shell.

## SpellCard Lexicon · Volume II

- **Vocabulary**: read-only SQLite dictionary covering 10 main books, 398 original lists and 100 IELTS story sets — about 55.7k headwords and 1.7M book associations.
- **Spell Card trials**: move with WASD / arrow keys, cast with X; danmaku pauses during questions. Unsealing asks English → Chinese recognition; the corridor offers three confidence choices; inscription checks spelling. Correct answers build combo and spirit power. Shields are a safety net rather than a punishment; ranks are S/A/B/C.
- **Scheduling**: SM-2-style spaced repetition. Consecutive successes and intervals decide Sealed / Resonant / Familiar / True Name. Retention and seven-day forecasts are estimates and never alter scheduled due dates. Legacy `mastered` entries migrate to long-interval reviews.
- **Coins and shop**: ancient coins buy cosmetic card frames only — never answers, skips or shortcuts.
- **Windows reminders**: review toasts are checked after 20:00 while the app is running, with quiet hours, interval and daily cap. Twelve original wa-ei cues are available. The optional Codex background reminder worker is off unless explicitly enabled; it stops itself when Codex exits or its heartbeat disappears.

## Install and upgrade

### Installer (recommended)

Download from [GitHub Releases](https://github.com/Jerry9335/SpellCardHomework/releases) or [Gitee Releases](https://gitee.com/jerry6663/SpellCardHomework/releases):

- `SpellCardCodex-Setup-2.0.0.exe` — unified installer (Inno Setup);
- `SpellCardCodex-Setup-2.0.0.exe.sha256` — checksum in `SHA256  filename` format.

Windows 10/11 x64 is required. The installer installs for the current user by default and does not require administrator rights. Codex, Homework and Lexicon are all bundled; no Python installation is needed.

**Upgrading from Homework 1.2.3 or older:** the installer detects and reuses the old install directory where possible; backs up Codex / Homework / Lexicon data and old licence registry before replacing files, then restores them. Existing settings, API keys, Ed25519 licences, trial and progress stay intact. Old shortcuts are replaced by **SpellCard Codex** and update preferences are migrated. Uninstall keeps user data unless you explicitly opt in to cleaning it; that cleanup cannot be undone.

Please fully exit any running old copy from the tray / capsule first; closing only the window may merely hide it. The installer checks all three processes and asks you to exit them before continuing.

### Run from source

Windows 10/11 x64 and Python 3.10+ (built and tested here on Python 3.12).

```powershell
git clone https://github.com/Jerry9335/SpellCardHomework.git
# or: git clone https://gitee.com/jerry6663/SpellCardHomework.git
cd SpellCardHomework
python -m pip install pillow winotify
python codex.pyw
```

You can also run one book directly: `python books\homework\app.pyw` (with its own runtime dependencies and licence) or `python books\lexicon\app.pyw`. Source mode does not modify your real login autostart. Registry and settings tests should use temporary directories as described in `tests/` and `PRIVACY.md`.

## Data and privacy

- Codex has no account system, ads, analytics or crash-reporting SDK and does not upload your settings, ledger or progress to an author-operated server.
- API keys are encrypted locally with Windows DPAPI bound to the current Windows user. Model requests send question text or screenshots only to the provider you configure.
- Update checks contact only the configured release channel (GitHub / Gitee). The website is static with no third-party analytics; background-music state lives only in this tab's `sessionStorage`.
- Read **[PRIVACY.md](./PRIVACY.md)** (Chinese and English) for the complete data inventory, network scenarios, retention/deletion instructions, minors notice and contact details.

## Build from source

Build requirements: Windows PowerShell, [PyInstaller](https://pyinstaller.org/) and [Inno Setup 7](https://jrsoftware.org/isinfo.php) (6 compatible). Verified with Python 3.12.9, Pillow 13.0.0 and PyInstaller 6.22.3; use an environment with the books' runtime dependencies installed.

```powershell
python -m pip install pillow winotify pyinstaller
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_codex.ps1 -Clean
```

The script builds `SpellCardHomework.exe`, `SpellCardLexicon.exe`, the unified `dist\SpellCardCodex\SpellCardCodex.exe` and a light root launcher, then calls `ISCC.exe` to generate `installer\Output\SpellCardCodex-Setup-<version>.exe` and its `.sha256`. `-SkipBookBuild`, `-SkipInstaller` and `-RequireInstaller` control individual stages. See [installer/README.md](./installer/README.md).

Run tests:

```powershell
python -m unittest discover -s tests -v
Push-Location books\lexicon; python -m unittest discover -s tests -v; Pop-Location
```

For read-only / non-disruptive tests, point `APPDATA` and `LOCALAPPDATA` at a temporary directory and use isolation variables such as `SPELLCARD_CODEX_HOME` and `SPELLCARD_CODEX_LOCAL_HOME`.

## Repository layout

```text
SpellCardHomework/                 ← existing repository name, now SpellCard Codex 2.0
├─ codex.pyw                      Codex entry point
├─ codex/                         hall, splash, tray, capsule, settings, updater, read-only licence bridge
├─ assets/codex/                  new brand icon, splash, about art and bundled release notes
├─ books/
│  ├─ homework.json / lexicon.json  book manifests
│  ├─ homework/                   SpellCard Homework source, runtime assets and build spec
│  └─ lexicon/                    SpellCard Lexicon source, assets, dictionary and tests
├─ tests/                         Codex shell, updater, lifecycle and Chaoxing regressions
├─ tools/                         build scripts, launcher source and update-manifest generator
├─ installer/                     unified Inno Setup script, EULA and version metadata
├─ docs/                          static website (ready for GitHub Pages / Gitee Pages)
├─ README.md / README.en.md       Chinese and English documentation
├─ PRIVACY.md                     bilingual privacy policy
└─ LICENSE                        MIT for code; art assets are excluded
```

## Licence, assets and thanks

- Code is released under the [MIT License](./LICENSE). Touhou character art, avatars, splash art, screenshots and sounds under `assets/` are **not** MIT-licensed; they are for this non-commercial fan work only and must not be resold or repackaged as an asset bundle.
- Touhou Project and its characters belong to ZUN / Team Shanghai Alice. This project is unofficial and not endorsed by them. Many illustrations are AI-generated fan art.
- The Chaoxing obfuscated-font reference table and approach are based on OCSJS (MIT, Copyright © 2022 enncy); its licence is kept with the bundle. Other dependencies follow their own licences.
- Above all, thank **every user**: those who stayed since the earliest SpellCard Homework builds, those who joined through SpellCard Lexicon, and everyone who asked a question, reported a bug, suggested an improvement or quietly opened and closed a page. You are the reason this library has a light on.

## Contact

- GitHub Issues: <https://github.com/Jerry9335/SpellCardHomework/issues>
- Gitee Issues: <https://gitee.com/jerry6663/SpellCardHomework/issues>
- Author email: see [PRIVACY.md](./PRIVACY.md) and the installer EULA.

**Two grimoires, one page at a time. Welcome back to SpellCard Codex.**
