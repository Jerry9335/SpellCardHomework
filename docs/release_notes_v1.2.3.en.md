# SpellCardHomework 1.2.3 (2026-12-13 — Golden-line Departure)

1.2.3 focuses on the startup experience: the classic and Chenwuxiao splash screens now carry a gold-line progress bar and real stage text. While the main UI is built, the bar holds at the current stage and the text stays visible; it never fakes 100%.

## Dynamic splash

- Stages: wake the spellbook, load the shrine config, check the license, unroll the Chenwuxiao scroll, build the shrine main UI, light the tray and snow.
- The bar follows real checkpoints. While Tk builds the main UI, the bar holds at the current stage and the status text remains visible.
- Activation / first-run setup fades the splash into the license window; it is not counted as completed.
- Normal startup has a 1.5 s minimum; the completed state sits at 100% and fades over 220 ms.
- Clicking or pressing a key only starts the real stages earlier; there is no fake skip.
- The classic splash keeps its baked v1.2.3 / © 2025-2026 text, with the bar above it; the Chenwuxiao splash still follows the time of day.

## Update notes and onboarding

- The update notes are now **2 pages**: only the current 1.2.3 — “Golden-line Departure” and “Snow View”. The three 1.2.2 pages no longer enter the in-app wizard and remain only in README / `docs/release_notes_*.md`.
- The onboarding stays at **6 stops**; stop order, spotlight and completion logic are unchanged. Stop 1 gains the golden-line startup, stop 4 the background progress and preserved scored answers, stop 5 the dashboard, and stop 6 the thanks window and update-note replay.

## Snow View

- Snow falls automatically from Dec 1 to late Feb; off-season is sealed; amount 1–100.
- Separate classic and Chenwuxiao snow canvases; snow does not cover panels or buttons.
- 60 fps foreground / 25 fps background, 12 rotation phases; Snow View saver and Windows power-saver integration.
- Snow pauses when time sync cannot be trusted instead of using a wrong date.

## Version and installer

- App, installer, classic splash, file / MSIX versions are **1.2.3**; copyright years are **2025-2026**.
- Installer: `SpellCardHomework-Setup-1.2.3.exe`.
- SHA256: `852C329277C66DADF72F278A32C4FF6782F6AEEFB648B258FD1D3E924CCD3164`.
- Auto-answer logic is unchanged.

## Notes

- The 1.2.2 record remains in `release_notes_v1.2.2.en.md`.
