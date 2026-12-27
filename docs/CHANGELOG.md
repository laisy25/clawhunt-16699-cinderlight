# Changelog

## v0.2.0 — 2026-12-28

- Rule snapshot `0.2.0`:
  - BUG-001 fix: slow effects no longer stack (the strongest single slow wins);
    repeat hits refresh the duration.
  - BUG-002 fix: Mortar splash damage is reduced by enemy armor like other
    non-piercing damage.
- Added `scripts/verify_trajectory.py`, `scripts/verify_all.py`,
  `scripts/summarize.py` and `scripts/play.py`.
- Added the 33-test suite (`tests/test_engine.py`, `tests/test_pipeline.py`):
  replay, re-render, lossless-video decode, bot-command regeneration,
  tamper rejection, legacy-rules recording and a Tk front-end self-test.
- Added the Tkinter human front-end (map/difficulty/seed menu, mouse build,
  select tower, U upgrade, X sell, F Cinderfall, Space next wave, P pause).
- Added delivery documentation, playtest review, rights/sources notes,
  recorded trajectories and evidence.
- `v0.1.0` remains tagged as the defect baseline.

## v0.1.0 — 2026-12-28

First playable baseline:

- 3 maps × 12 waves, 5 towers × 3 levels, 7 enemy types including the
  Colossus boss, 3 difficulty settings.
- Deterministic 10 Hz engine (`step`), deterministic bot, Pillow renderer,
  lossless-video trajectory recorder.
- Known defects in the `0.1.0` rules snapshot:
  - BUG-001: Frost Spire slows stack additively (up to 85%).
  - BUG-002: Mortar splash damage ignores enemy armor.
