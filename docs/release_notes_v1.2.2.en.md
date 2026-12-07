# SpellCardHomework 1.2.2 (2026-12-07 — True Glass & Thanks to Companions)

> ~ Draw · Retreat · Collect ~

1.2.2 folds tonight's desktop fixes into one release: clipboard off by default, mutually exclusive retreat rules, shrine-offering balance, Markdown release dialogs, real Chenwuxiao glass, the remaining-balance stat card, the Thanks to Companions window, a two-row dashboard, and GitHub-first update checks. Auto-answer logic is unchanged.

## What's new

### Clipboard and retreat rules

- Fresh installs and upgrades start with clipboard monitoring unchecked. The migration runs once; later manual choices are saved normally.
- “Return to unfinished questions” and “respect manual navigation” are now mutually exclusive. The default is “respect manual navigation”; unfinished questions are still recorded but no longer force a jump back.

### Shrine offering balance

- The usage ledger and dashboard can check DeepSeek / OpenRouter / SiliconFlow balances; local models spend no shrine offerings.
- The ledger now has five stat cards in one row: today / selected range / total / calls / remaining balance.
- “Check shrine box” sits on the right side of the filter row and updates the balance card directly.

### True glass and panel fixes

- The three Chenwuxiao panel bodies use layered glass: 0% solid, 60% reveals the background art.
- Text stays opaque. The slider only previews; settings are written only after clicking Save.
- All settings now follow the same rule: closing without saving restores the previous values.
- The top bar, toolbar and buttons no longer tint with panel transparency; Box select / Refresh / Other arts keep their fixed dark backgrounds.
- The answer panel's title, body and follow-up bar are one continuous surface; the follow-up bar is flush with the bottom with no black seam.

### Thanks to Companions

- New `✿ Thanks to Companions` entry in the top bar.
- The “Proof of Bonds” window shows:
  - Boundary Construction (development): Shinichi / Fastrof / 会哈气の祥
  - Spell Card Patching (code contribution): the code contributor's avatar, left aligned
  - Shrine Visitors (usage support): a circular avatar wall, shuffled with no ranking
- All avatars are dedicated circular copies; the About Authors page is untouched.

### Dashboard

- The default dashboard is now a horizontal **8 columns × 2 rows**.
- “Gallery / Today's Shrine Keeper” is **2×2**, filling all 16 cells with no gaps.
- The “Shrine Box Balance” avatar changed from Yukari to **Sakuya**.

### Release notes

- Release dialogs support Markdown headings, lists, bold, code blocks and clickable links.
- The update-note wizard shows only the current 1.2.2, split into **3 pages**:
  1. True Glass & Thanks
  2. Offerings & Updates
  3. Rules & Release Dialog
- The old “circular Aya avatar” card was replaced by “Thanks to Companions”.
- Older notes remain only in `docs/release_notes_*.md`.

### Automatic updates

- The default auto channel is now **GitHub first**.
- If GitHub answers within **10 seconds**, its result is used directly; Gitee is not queried.
- If GitHub times out, errors, or returns invalid data, the app falls back to Gitee.
- Manual “Only GitHub” and “Only Gitee” options remain.

### Other

- Checkboxes now use a gold “√”.
- App, installer, classic splash, file/MSIX versions, README and website are all 1.2.2.

## Upgrade

1. Fully quit the running app (tray → Quit).
2. Run `SpellCardHomework-Setup-1.2.2.exe` over the old version.
3. Activation and old settings are preserved. The clipboard migration runs once.

**Do not uninstall the old version first**: uninstalling intentionally removes the local license and trial record.

## Installer

- File: `SpellCardHomework-Setup-1.2.2.exe`
- Size: 63,602,241 bytes (~60.6 MiB)
- SHA256: `A97E83AB74576DDD11E60C5A4B1A7D8210826AA23BE1DC52769DB043B799D477`

Only download from the official GitHub / Gitee Releases and verify the SHA256.
