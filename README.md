# Cinderlight v0.1.0 (baseline)

Original single-player grid tower-defense project.  This tag is the baseline
that still contains the two rule defects later fixed by v0.2.0:

- BUG-001: Frost Spire slow effects stack additively (up to 85%).
- BUG-002: Mortar splash damage ignores enemy armor.

The deterministic engine, bot, Pillow renderer and lossless-video recorder are
included so that the baseline can be recorded and compared with v0.2.0.  The
v0.2.0 tag adds the fixes, verifier, 33-test suite, human Tk front-end and
the full delivery documentation, trajectories and evidence.

Quick smoke test:

```powershell
python -m pip install -r requirements.txt
python scripts/record_run.py --run-id baseline-smoke --seed 101 --fast --no-video --test-max-waves 1
```

Gameplay/recording requires `ffmpeg` on PATH (the example above skips video).
See the v0.2.0 tag / main branch for the complete package.
