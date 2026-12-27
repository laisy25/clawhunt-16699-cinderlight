# Cinderlight v0.2.0

**Original single-player grid tower-defense project + deterministic playthrough
trajectory pipeline** (ClawHunt order 16699, "independent medium project ·
hard").

Cinderlight is a 3-map × 12-wave tower defense: five tower types with three
levels each, seven enemy types including the Colossus boss, three difficulty
settings, an active Cinderfall strike, early-wave bonuses, selling, and a
Tkinter human front-end.  The engine runs at 10 Hz with a pure `step()`
transition and a SplitMix64 PRNG inside the state.  Each delivered trajectory
contains per-tick commands, the full state, simulation events, a per-tick CSV
alignment table, a lossless 10 fps RGB MP4 and periodic PNG keyframes; every
video frame is the deterministic `render_frame(state[t], inputs[t])` image.

## Quick start

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/verify_all.py          # full replay + re-render + video decode
python scripts/summarize.py
python scripts/play.py                # human-playable Tk front-end
```

- Python 3.10+ (recorded with 3.14.0), Pillow 12.1.1, FFmpeg 8.0.1.
- `ffmpeg` is required for recording and for decoding the lossless MP4 during
  verification; `--no-video` / `--no-render` skip those checks.
- The human front-end uses only the standard-library `tkinter` plus Pillow.
- No network, account, database, GPU, or paid assets are needed.

## Delivered material

- 3 full hard-mode plays on the three maps under rules `0.2.0`:
  `cl-v020-ashgate-hard-seed101`, `cl-v020-causeway-hard-seed202`,
  `cl-v020-longnight-hard-seed303`.
- 1 defect reproduction under the legacy `0.1.0` rules:
  `cl-v010-ashgate-bug-seed101` (BUG-001 slow stacking; BUG-002 splash
  ignoring armor).
- Source, version history (`v0.1.0`, `v0.2.0`), design draft, delivery/format
  spec, internal playtest review, 33-test suite, verifier, scanner, summary and
  evidence.  See `docs/DELIVERY.md` for formats and `docs/PLAYTEST.md` for the
  review.

## Rights

- Code: MIT (`LICENSE`).
- Docs, frames, video, state/input/event data and manifests: CC BY 4.0
  (`CONTENT-LICENSE.md`, full text in `LICENSES/CC-BY-4.0.txt`).
- Original content only; no third-party game assets, fonts, audio, datasets,
  personal data, credentials or production data.  Runtime uses Pillow and its
  bundled Aileron font; see `THIRD_PARTY_NOTICES.md`.

## Repository layout

```
src/cinderlight/   sim, bots, render, recorder
scripts/           record_run, verify_trajectory, verify_all, summarize, scan_seeds, play
tests/             test_engine, test_pipeline
data/trajectories/ delivered trajectories (4)
docs/              DESIGN, DELIVERY, SOURCES, PLAYTEST, CHANGELOG
evidence/          verification.json, summary.json, logs, per-run reports
```
