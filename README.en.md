# SpellCardHomework · 符卡作业簿

> ~ Draw · Exterminate · Collect ~

<p align="center">
  <a href="https://github.com/Jerry9335/SpellCardHomework"><img src="https://img.shields.io/badge/github-12100E.svg?&amp;logo=github&amp;logoColor=white" alt="GitHub" /></a>
  <img src="https://img.shields.io/badge/windows-0078D6?logo=windows&amp;logoColor=white" alt="Windows 10 / 11" />
  <img src="https://img.shields.io/badge/Python-14354C.svg?logo=python&amp;logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/License-MIT-e8c46a.svg" alt="MIT License" />
  <img src="https://img.shields.io/badge/version-1.2.3-c8323c.svg" alt="v1.2.3" />
  <img src="https://img.shields.io/badge/Touhou-Project%20Fan%20Work-c8323c.svg" alt="Touhou Project fan work" />
  <img src="https://img.shields.io/badge/QQ-EB1923?logo=tencent-qq&amp;logoColor=white" alt="QQ" />
  <img src="https://img.shields.io/badge/Gmail-D14836?logo=gmail&amp;logoColor=white" alt="Gmail" />
  <br />
  <img src="https://count.getloli.com/@SpellCardHomework?theme=booru-lewd&amp;padding=7&amp;offset=0&amp;align=top&amp;scale=1&amp;pixelated=1&amp;darkmode=auto" alt="访问计数 / visitor counter" />
</p>

A small Windows desktop tool: **screenshot → OCR → translate → AI answer → fully automatic web answering**.

[中文](./README.md) · [Build guide](./installer/README.md) · [Licensing guide](./docs/author_licensing.md)

![Main window](docs/main.png?v=1.2.3-4)

![Chenwuxiao main window](docs/theme_main.png?v=1.2.3-4)

## Features

- 🖼 **Screenshot OCR (F8)**: full screen / window / region, Windows OCR or vision model
- 🧮 **Formula rendering**: LaTeX → √, x², ≤, ∑, matrices
- 🌐 **English translation**: English questions are translated to Chinese automatically
- 🤖 **AI answering**: DeepSeek / OpenAI / Zhipu / Qwen / OpenRouter / local Ollama; separate models for answering and vision
- ⚡ **Fully automatic web answering**: drives Edge/Chrome via CDP
  - radio / multi-select / checkbox
  - fill-in-the-blank (fractions, roots, infinity)
  - dropdowns (including Pearson's xlFillinItem)
  - multi-part questions (Part 1 of N)
  - retries with feedback on wrong answers (up to 2)
- 💰 **Usage ledger**: tokens, duration and estimated cost per call, 30-day chart, CSV export
- 🔍 **Balance check**: DeepSeek / OpenRouter / SiliconFlow account balance
- 🪟 **Chenwuxiao true glass**: 0–60% real panel transparency; text stays opaque; preview is transient until saved
- ✿ **Thanks to companions**: developers, code contributor and shrine visitors in a circular avatar wall
- 🏯 **Two-row dashboard**: 8 × 2 default wall, 2×2 gallery, Sakuya on the balance tile, no empty cells
- 🔐 **One machine, one code**: Ed25519 signatures, 3-day trial on first launch
- 🌸 **Touhou Project fan-art UI** (AI-generated)
- 🧿 **Tray + floating window**: when hidden, the main window becomes an 88×88 tile; hover for live status, answer summary and six quick actions; the tray restores it any time
- 🎬 **Dynamic splash**: a gold-line progress bar and real stage text under both the classic and Chenwuxiao splash; license/first-run handoff and a 1.5 s minimum before fading out
- ❄️ **Snow View**: automatic snow from Dec 1 to late Feb, 1–100 amount, saver/time-sync protection, separate classic and Chenwuxiao canvases
- ⏰ **Run at login**: HKCU Run entry, goes straight to the floating window, no admin rights needed
- 🔔 **Custom notification sounds**: 12 original wa-ei / shrine-bell cues; Toasts are silent and play our WAV instead
- 📰 **Update notice**: checks once per launch and only shows a prompt; open the download page or copy the link, never auto-installs

## Screenshots

| Splash | Download window |
| --- | --- |
| ![Splash](docs/splash_123.png?v=1.2.3-6) | ![Download](docs/download_window_123.png?v=1.2.3-6) |

| Update found | Settings |
| --- | --- |
| ![Update](docs/update_dialog_123.png?v=1.2.3-6) | ![Settings](docs/settings_123.png?v=1.2.3-6) |

| Floating capsule | Notification sounds |
| --- | --- |
| ![Floating capsule](docs/float_capsule.png?v=1.2.3-4) | ![Notification sounds](docs/settings_sounds.png?v=1.2.3-4) |

| Snow View | Dashboard |
| --- | --- |
| ![Snow View](docs/snow_123.png?v=1.2.3-6) | ![Dashboard](docs/dashboard.png?v=1.2.3-4) |

| 1.2.3 release notes (2 pages) | Usage ledger |
| --- | --- |
| ![Release notes](docs/update_notes_123.png?v=1.2.3-6) | ![Usage](docs/usage.png?v=1.2.3-4) |

> More screenshots on the [features page](https://jerry9335.github.io/SpellCardHomework/features.html).

## Requirements

- Windows 10 / 11 (x64)
- Installer build: no Python needed
- From source: Python 3.10+, `Pillow`
- Web automation: Edge or Chrome (Edge recommended)

## Install

### Option 1: Installer (recommended)

Download from [Releases](../../releases):

| File | Description |
| --- | --- |
| `SpellCardHomework-Setup-1.2.3.exe` | Standard installer (Inno Setup) |

> SHA256 (1.2.3 installer): `852C329277C66DADF72F278A32C4FF6782F6AEEFB648B258FD1D3E924CCD3164`

### Option 2: Run from source

```bash
git clone https://github.com/<your-name>/SpellCardHomework.git
cd SpellCardHomework
pip install pillow
python app.pyw
```

## First launch & licensing

1. On first launch the activation window appears
2. Click **"先试用 3 天进入"** to start a 3-day trial
3. After the trial you must activate:
   - copy the **machine code** shown in the window
   - **click either email in the window to copy it**, then email that author
   - paste the **activation code** you receive and click activate
4. Codes are bound to the machine; a new PC or a Windows reinstall needs a new code

> Code format: `XXXX-XXXX-XXXX-XXXX-XXXXXXXX-<signature>`, about 130 characters — paste the whole string.

## Settings glossary (Touhou terms → real meaning)

| In the UI | Meaning |
| --- | --- |
| 结界来源 | Model provider |
| 术式坐标 | Base URL |
| 通行密钥 | API Key (DPAPI-encrypted locally) |
| 退治式神 | Answering model |
| 读图式神 / 读图坐标 / 读图密钥 | Vision model / endpoint / key |
| 灵力强度 | Reasoning effort |
| 读符方式 | OCR mode (auto / vision / local) |
| 附加咒文 | Extra JSON body |
| 香火钱 | API balance |
| 抽符方式 | Capture method |
| 结界遮蔽 | Hide this window while capturing |
| 自动监视 | Auto-watch interval / settle / threshold |
| 剪贴符纸 | Clipboard OCR (Win+Shift+S) |
| 结界范围 | Auto-watch browser foreground only |
| 结界入口 | DevTools port / launcher |
| 入口坐标 | URL opened by "open browser" |
| 神社登记 | License status and machine code |

## Usage ledger

- Every API call records: model, prompt/completion tokens, duration, estimated cost
- Stored in `%APPDATA%\SpellCardHomework\usage.jsonl`
- The ledger shows today/total, a 30-day chart, per-model usage and recent calls
- CSV export supported
- Costs are **estimates**; prices live in `PRICES` in `modules/usage.py`

## Build from source

```bat
:: 1. Bundle the app (icon + version info)
python -m PyInstaller --noconfirm --clean --windowed --name "SpellCardHomework" ^
  --icon "assets/icon.ico" --version-file "installer/version_info.txt" ^
  --add-data "assets;assets" --add-data "tools/ocr_ps.ps1;tools" ^
  --add-data "启动答题浏览器.bat;." app.pyw

:: 2. Installer (Inno Setup 7)
"D:\Program Files\Inno Setup 7\ISCC.exe" installer\SpellCardHomework.iss

:: 3. MSIX (optional, local build only, not published with releases)
powershell -ExecutionPolicy Bypass -File installer\build_msix.ps1
```

## Project layout

```
app.pyw                main GUI and pipelines
modules/               capture, OCR, LLM, CDP web, licensing, usage, prompts
assets/                UI images, character art, icons
tools/                 dev and test scripts
installer/             Inno Setup script, MSIX manifest, version info
docs/                  screenshots and docs
```

## Changelog

> Versions published on GitHub / Gitee Releases are listed here; the 1.2.3 installer is built and its Release will follow.

### v1.2.3 (2026-12-13, Golden-line Departure)

- **Dynamic splash**: the classic and Chenwuxiao splash screens now carry a gold-line progress bar and real stage text: waking the spellbook, loading config, checking the license, unrolling the scroll, and building the shrine UI.
- **Real stages**: while the main UI is built the bar holds at the current stage and the text stays visible; it never fakes 100%. Minimum 1.5 s, then a 220 ms fade.
- **License / first-run handoff**: activation or first-run setup fades the splash into the license window; it is not counted as completed. Clicking or pressing a key only starts the real stages earlier.
- **Two update-note pages**: only the current 1.2.3 — “Golden-line Departure” and “Snow View”; the three 1.2.2 pages no longer enter the in-app wizard and remain only in README / `docs/release_notes_*.md`. The onboarding stays at six stops and only gained copy in existing stops.
- **Snow View**: snow from Dec 1 to late Feb; off-season is sealed; 1–100 amount; 60 fps foreground / 25 fps background; 12 rotation phases; Snow View saver and Windows power-saver integration.
- **Upgrade settings preserved**: the 1.2.3 installer backs up `%APPDATA%\SpellCardHomework` and `%LOCALAPPDATA%\SpellCardHomework` before the old uninstaller runs, then restores them after installation. The new uninstaller keeps user data by default.
- **Version and copyright**: app, installer, classic splash and file versions are 1.2.3; copyright years are 2025-2026.
- **Installer**: `SpellCardHomework-Setup-1.2.3.exe`; SHA256 in the Install section.
- **Full notes**: [docs/release_notes_v1.2.3.en.md](docs/release_notes_v1.2.3.en.md).

### v1.2.2 (2026-12-07, desktop hotfix / true glass)

- **Real panel transparency**: the three Chenwuxiao theme panels now use layered glass. 0% is solid; 60% reveals the full background art while text stays opaque and readable.
- **Preview only**: transparency and other settings persist only after clicking Save; closing without saving restores the previous values.
- **Balance in the stats row**: the remaining API balance is now the fifth stat card in the usage ledger, next to today/picked/total/calls.
- **Refresh button**: the balance refresh button moved to the filter row and updates the balance card directly.
- **Circular Aya avatar**: the update-note portrait for Aya Shameimaru is now circular, matching the other character avatars. Only her portrait changed.
- **GitHub first**: automatic update checks ask GitHub first. Only if GitHub does not answer within 10 seconds (or fails) does the app fall back to Gitee. A successful GitHub response is used directly; versions are not compared across sources.
- **Three pages for 1.2.2**: that release's update-note wizard showed only 1.2.2, split into glass/ledger/rules pages; older notes live in `docs/release_notes_*.md`.
- **Thanks to companions**: developers, code contributor and shrine visitors in a circular avatar wall.
- **Two-row dashboard**: 8 × 2 default wall, 2×2 gallery, Sakuya on the balance tile, no empty cells.
- **Clipboard off by default**: fresh installs and upgrades start with clipboard monitoring unchecked. The migration runs once; later manual choices are preserved.
- **Mutually exclusive retreat rules**: choose “return to unfinished questions” or “respect manual navigation”; the default is “respect manual navigation”. Unfinished questions are still recorded but no longer force the user back.
- **Shrine offering balance**: the usage ledger and dashboard now show API account balance for DeepSeek / OpenRouter / SiliconFlow; local models report “local shikigami spend no offerings”.
- **Markdown release dialog**: headings, lists, bold, inline code, code blocks, and clickable links are rendered.
- **Rendering fix**: the Chenwuxiao theme no longer sets WS_EX_LAYERED on every child control.
- **Check marks**: settings and the main window now use a gold “√” instead of a misleading “×”.
- **Version**: app, installer, classic splash, file/MSIX versions, and docs are 1.2.2. Auto-answer logic is unchanged.

### v1.2.1 (2026-12-06, license hotfix)

- **Fixed license loss after reboot/upgrade**: the old fingerprint included a single network-adapter MAC (`uuid.getnode()`). After a reboot the adapter order could change, and virtual or randomized MACs made the same PC compute a different machine code, so an existing activation was rejected as “not this machine”.
- **Stable fingerprint**: new licenses bind only to the Windows MachineGuid + C: volume serial number, independent of network adapters.
- **Automatic recovery of old licenses**: verification now tries every local adapter MAC candidate; a matching old code is restored as licensed without reissuing.
- **DPAPI-encrypted migration**: on the first successful legacy match the app stores a Windows DPAPI-encrypted local record. It survives adapter removal or later MAC changes, and cannot be decrypted on another PC.
- **Version**: app, installer, classic splash, file/MSIX versions are now 1.2.1. Auto-answer logic is unchanged.
- **Overwrite upgrade**: installing 1.2.1 over the old version preserves the activated license and old settings.

### v1.2.0 (2026-12-06, stable)

- **Tray + floating window**: X/minimize collapses the main window into an 88×88 spell-card tile; click/double-click restores, drag position is saved; hover opens a live capsule with today's draws/cost/pending, web progress, current model and a concise answer.
- **Six floating actions**: open/close the barrier, start/stop auto-answering, stop, settings, dashboard, restore. The first five work while the main window is hidden.
- **Tray**: click/double-click restores; right-click menu restores, opens the dashboard or exits; re-adds itself after Explorer restarts.
- **Run at login**: HKCU Run value, default on; login goes straight to the floating window; can be disabled in Settings → Appearance.
- **Custom Toast sounds**: 12 original wa-ei / shrine-bell cues; the Toast XML is silent and plays our WAV; only missing files/playback failures fall back to the system notification sound; toggle and preview in Settings.
- **Panels and dashboard**: hide source/translation panels independently, renumber visible panels; square spell-card tiles auto-fit 4–8 columns with resize/span, drag-reorder and saved layout.
- **Update channel**: defaults to Auto (Gitee first); one-time migration from the old GitHub-only setting; overwrite upgrades keep the completed state; release notes show once per version.
- **Version marker**: app, installer, classic splash, file/MSIX versions and docs are unified at 1.2.0; auto-answer logic is unchanged and old settings are preserved.
- **License survives overwrite upgrades**: the installer no longer inherits the “clear license” task, silent updates pass `/TASKS=""`, and the manual installer starts the app as the original user. Uninstall-reinstall still clears the license by design.

### v1.1.7-hotfix (2026-11-28, hotfix)

- **Upgrade no longer resets onboarding**: the installer writes a one-shot `onboarding_request.json` only when the old exe is absent; overwrite upgrades preserve `done`.
- **Trial anti-reset**: After the trial expires, uninstalling and reinstalling will no longer grant a new trial.
- **Persistence fix**: `onboarding_reinstall`, `onboarding_tour_skipped` and `whats_new_seen_version` are now in the settings whitelist.
- **Update UI**: direct download, release page, later and snooze entries are restored; startup check plus hourly runtime check are back.
- **Q4/Q5 fix**: image questions now fall back to a question-region screenshot for the vision model when the text answer is empty; choice-then-fill questions refresh the part, re-pick options lost to a redraw, and explicitly commit field input/change/blur events.

### v1.1.7 (2026-11-28, stable)

- **Auto-answer fixes**: finish every sub-question before leaving a question; stay on the current question after a failure; include the full question context from Part 2; keep the original fraction when simplification is forbidden; insert the real ∞ via the math palette; fall back to a single non-stream request when multi-stream sampling is truncated; B6-Chapter 11.1 verified at 20/20 and 100% homework score
- **Settings center**: redesigned as “Hakurei Shrine · Boundary Settings” with six sections, Eastern names + plain subtitles, save feedback and validation
- **Main window / ledger**: wider main window; usage ledger with filters, sorting, details, export, bar/line chart and growth animation; Aya avatar fix for the newspaper status line
- **First install / single instance**: full-screen contract and onboarding, single-instance focus, 3-day trial; “return to the human world” no longer exits by accident
- **What's new**: new and reinstalled users see the current release notes after the contract and onboarding; reinstall clears the old seen marker
- **Update check**: skipped on the first launch, runs on the next launch; both new-version and no-new-version results show a Toast
- **License and key safety**: the contract page never echoes the old API key and offers “clear saved key”; uninstall removes local config, keys, ledger and logs

### v1.0.6-rc.04 (2026-11-24, preview)

- **Update flow**: no check on the very first install/launch; one check per later launch
- **Notice only**: new versions open a prompt with “Go to download page”, “Copy link” and “Later”
- **Later means next launch**: closing the prompt does not suppress the next startup notice
- **Simpler settings**: removed interval, auto-check toggle, snooze and download-thread controls
- **First-run fixes**: setup is no longer hidden behind the main window; the provider list scrolls and keeps footer buttons visible
- **Assets/font fixes**: avatars load from Start-menu launches and non-install directories; title font is consistent; the third author avatar now matches the circular gold-ring style
- **Reinstall fix**: an install-directory anchor resets the first-run flow after uninstall/reinstall while keeping API keys, models and ledger
- **Version marker**: app, installer, splash and docs unified at v1.0.6-rc.04

### v1.0.6-Beta (2026-11-23, preview)

- **Safer full auto**: field-level snapshots, Dojo player state, unique Check validation, banked skips and precise “leave unchecked” warnings
- **Multi-candidate solving**: 3 independent samples, voting, escalation, cross-review, local substitution checks and R1 re-check
- **Choice matching**: `B`, `B. 90%`, exact option text; ambiguous or duplicate options are rejected instead of guessed
- **Formula palette and matrices**: More page support, matrix/vector/piecewise insertion with verification
- **Manual start**: no auto-start on launch; barrier and auto-answer toasts
- **Fixes**: Incorrect counted as correct, skipped questions pulled back, false “session finished” after manual stop, submitting with too few blanks, `CHOICE B` parsing, prerelease version comparison, trial reset loophole, ledger font crash, minimised-window monitor shutdown
- **Version marker**: this is the Beta preview of v1.0.6; the next stable release is v1.1.7

### v1.0.5 (2026-11-22, stable)

- **True translucent UI**: full-window artwork with semi-transparent panels; no large black title plate
- **Extra download**: multi-thread installer download with 1–32 threads, pause/resume and resume support
- **SHA256 verification**; auto-install is disabled if the checksum is missing or wrong
- **Silent overwrite install** with a restart prompt
- **Download-complete window** with drag-to-folder support and a directory picker fallback
- **Version bump**: app, installer, splash and file metadata are now v1.0.5

### v1.0.1 (2026-11-20, stable)

- **Licensing upgraded** to Ed25519 asymmetric signatures; only the public key ships, so publishing the source cannot forge codes
- **First launch** shows the activation window first, with “start 5-day trial” or an activation code
- **Boot log**: every launch writes `access=licensed/trial/fresh/expired` to `%APPDATA%\SpellCardHomework\boot.log`
- **Second check**: access is re-verified right before the main window is shown
- **Uninstall cleanup**: removes `license.json`, `trial.json`, the local trial backup and the registry entry (settings and API key are kept)
- **Installer**: adds the End User License Agreement page and an optional “clear local license” task
- **UI fixes**: settings window is scrollable with a fixed footer; About / Authors dialogs size themselves to their content
- **Identity**: the installed exe now has the “符卡作业簿” file description and the Reimu icon; splash version is v1.0.1

## FAQ

**Q: Do settings and the license survive upgrades/reinstalls?**
Since 1.2.3 the installer backs up `%APPDATA%\SpellCardHomework` and `%LOCALAPPDATA%\SpellCardHomework` before upgrading and restores them afterwards; overwrite upgrades keep settings and the license. The 1.2.3 uninstaller keeps user data by default. To clear everything, use the installer’s “clear local license and trial” task or delete the data manually:

```powershell
Remove-Item "$env:APPDATA\SpellCardHomework\license.json","$env:APPDATA\SpellCardHomework\trial.json" -Force -ErrorAction SilentlyContinue
Remove-Item "$env:LOCALAPPDATA\SpellCardHomework\.spellcard_trial" -Force -ErrorAction SilentlyContinue
Remove-ItemProperty "HKCU:\Software\Shinichi\SpellCardHomework" -Name trial -ErrorAction SilentlyContinue
```

**Q: The first launch went straight to the main window.**
Check that About shows **v1.2.3**, then look at the `access=` lines in `%APPDATA%\SpellCardHomework\boot.log`.

**Q: The activation code is very long.**
v1.2.3 codes are about 130 characters — paste the whole string.

## License and assets

- **Code**: MIT, see [LICENSE](./LICENSE)
- **Images**: not covered by MIT
  - Character art, splash, banner and icon are **AI-generated Touhou Project fan works**
  - Touhou Project characters © ZUN / Team Shanghai Alice
  - This is a **non-commercial fan project**, not affiliated with the official team
  - Do not use the art commercially; credit the source when sharing

## Disclaimer

For learning and personal use only. Users are responsible for complying with their school's rules, platform terms of service and local laws. The authors are not liable for any consequences of using this tool.

## Contact

- **Shinichi** — core app / OCR / automation · 1651452812@qq.com
- **Fastrof** — UI art / testing / assets · 3530209532@qq.com
- **会哈气の祥** — formula palette / matrix input / bug fixes · https://github.com/lic402514-gif

## Star History

> **退治辛苦了！往赛钱箱里投一枚 ⭐，灵梦下次退治会更快。**
>
> [Put a ⭐ into the donation box on GitHub](https://github.com/Jerry9335/SpellCardHomework/stargazers)

<a href="https://www.star-history.com/?repos=jerry9335%2Fspellcardhomework&type=date&legend=top-left">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=jerry9335/spellcardhomework&type=date&legend=top-left" />
 </picture>
</a>
