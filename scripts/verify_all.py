#!/usr/bin/env python
"""Verify every trajectory under data/trajectories and write evidence."""

from __future__ import annotations

import argparse
import datetime
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
SRC = ROOT / "src"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import PIL  # noqa: E402

from verify_trajectory import PASS_POLICY, verify_trajectory  # noqa: E402


def _utc_now() -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (now.microsecond // 1000)


def _run_text(*args) -> str:
    try:
        out = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace", timeout=30)
        return (out.stdout or "").strip()
    except Exception as exc:  # noqa: BLE001
        return "unavailable: %r" % (exc,)


def environment() -> dict:
    git_head = _run_text("git", "-C", str(ROOT), "rev-parse", "HEAD")
    git_tags = _run_text("git", "-C", str(ROOT), "tag", "--points-at", "HEAD")
    git_log = _run_text("git", "-C", str(ROOT), "log", "--oneline", "-n", "6", "--decorate")
    ffmpeg = shutil.which("ffmpeg")
    ffmpeg_version = _run_text(ffmpeg, "-version").splitlines()[0] if ffmpeg else None
    return {
        "platform": platform.platform(),
        "python": sys.version,
        "pillow": PIL.__version__,
        "ffmpeg": ffmpeg_version,
        "git_version": _run_text("git", "--version"),
        "git_head": git_head,
        "git_head_tags": [t for t in git_tags.splitlines() if t.strip()],
        "git_log": git_log.splitlines(),
        "cwd": str(ROOT),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=str(ROOT / "data" / "trajectories"))
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--no-video", action="store_true")
    parser.add_argument("--no-git", action="store_true",
                        help="do not require manifest git_dirty=false and a resolvable tag")
    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--evidence-dir", default=str(ROOT / "evidence"))
    args = parser.parse_args(argv)

    data_root = Path(args.data_root)
    dirs = sorted(p for p in data_root.iterdir() if p.is_dir() and (p / "manifest.json").is_file()) \
        if data_root.is_dir() else []
    if not dirs:
        print("ERROR: no trajectories found under %s" % (data_root,), file=sys.stderr)
        return 2

    reports = []
    for directory in dirs:
        report = verify_trajectory(
            directory,
            check_render=not args.no_render,
            check_video=not args.no_video,
            require_clean_git=not args.no_git,
        )
        try:
            report["trajectory"] = str(directory.relative_to(ROOT)).replace("\\", "/")
        except ValueError:
            pass
        reports.append(report)

    totals = {
        "trajectory_count": len(reports),
        "ok_count": sum(1 for r in reports if r["ok"]),
        "ticks": sum((r.get("checks", {}).get("ticks_replayed", 0) or 0) for r in reports),
        "frames": sum((r.get("checks", {}).get("frames_rendered_and_matched", 0) or 0) for r in reports),
        "video_frames_checked": sum(
            (r.get("checks", {}).get("video_frames_checked", 0) or 0) for r in reports),
        "bot_commands_matched": sum(
            (r.get("checks", {}).get("bot_commands_matched", 0) or 0) for r in reports),
    }
    for key in ("slow_events", "stacked_slow_events", "splash_events",
                "splash_armor_hits", "splash_armor_ignoring_hits"):
        totals[key] = sum((r.get("audit", {}).get(key, 0) or 0) for r in reports)
    all_ok = all(r["ok"] for r in reports)

    verification = {
        "generated_utc": _utc_now(),
        "all_ok": all_ok,
        "pass_policy": PASS_POLICY,
        "totals": totals,
        "environment": environment(),
        "reports": reports,
    }
    for report in reports:
        print("%-38s %-4s ticks=%-5s frames=%-5s video=%-5s errors=%d" % (
            report.get("run_id"), "OK" if report["ok"] else "FAIL",
            report.get("checks", {}).get("ticks_replayed"),
            report.get("checks", {}).get("frames_rendered_and_matched"),
            report.get("checks", {}).get("video_frames_checked"),
            len(report.get("errors", []))))
        for warning in report.get("warnings", []):
            print("  warning: %s" % (warning,))
        for error in report.get("errors", [])[:8]:
            print("  error: %s" % (error,))
    print("TOTALS %s" % (json.dumps(totals, ensure_ascii=False, sort_keys=True),))
    print("ALL OK" if all_ok else "FAIL")

    if not args.no_write:
        evidence_dir = Path(args.evidence_dir)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        (evidence_dir / "verification.json").write_text(
            json.dumps(verification, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")
        for report in reports:
            run_id = report.get("run_id") or "unknown"
            (evidence_dir / ("verify-%s.json" % (run_id,))).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8", newline="\n")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
