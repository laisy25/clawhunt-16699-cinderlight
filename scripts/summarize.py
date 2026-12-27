#!/usr/bin/env python
"""Summarise delivered trajectories from manifests + verification.json."""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _utc_now() -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (now.microsecond // 1000)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=str(ROOT / "data" / "trajectories"))
    parser.add_argument("--verification", default=str(ROOT / "evidence" / "verification.json"))
    parser.add_argument("--out", default=str(ROOT / "evidence" / "summary.json"))
    args = parser.parse_args(argv)

    verification = {}
    vpath = Path(args.verification)
    if vpath.is_file():
        verification = json.loads(vpath.read_text(encoding="utf-8"))
    reports = {r.get("run_id"): r for r in verification.get("reports", [])}

    rows = []
    for directory in sorted(Path(args.data_root).iterdir()):
        manifest_path = directory / "manifest.json"
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        game = manifest["game"]
        result = manifest["result"]
        report = reports.get(manifest["run_id"], {})
        audit = report.get("audit", {})
        rows.append({
            "run_id": manifest["run_id"],
            "material_role": "defect_reproduction" if game["version"] == "0.1.0" else "full_playthrough",
            "version": game["version"],
            "git_tag": game.get("git_tag"),
            "git_commit": game.get("git_commit"),
            "map_id": game["map_id"],
            "map_title": game["map_title"],
            "difficulty": game["difficulty"],
            "seed": game["seed"],
            "outcome": result["outcome"],
            "wave": result["wave"],
            "ticks": result["ticks"],
            "duration_ms": result["duration_ms"],
            "wall_duration_ms": result["wall_duration_ms"],
            "frames": manifest["counts"]["frames"],
            "video_frames": manifest["counts"].get("video_frames"),
            "video_bytes": (game.get("video") or {}).get("bytes"),
            "keyframes": manifest["counts"]["keyframes"],
            "states": manifest["counts"]["states"],
            "lives": result["lives"],
            "gold": result["gold"],
            "score": result["score"],
            "kills": result["kills"],
            "builds": manifest["counts"]["builds"],
            "upgrades": manifest["counts"]["upgrades"],
            "strikes": manifest["counts"]["strikes"],
            "leaks": manifest["counts"]["leaks"],
            "stacked_slow_events": audit.get("stacked_slow_events"),
            "splash_armor_ignoring_hits": audit.get("splash_armor_ignoring_hits"),
            "expected_defect_evidence": audit.get("expected_defect_evidence"),
            "verified": report.get("ok"),
        })

    totals = {
        "run_count": len(rows),
        "full_playthroughs": sum(1 for r in rows if r["material_role"] == "full_playthrough"),
        "defect_reproductions": sum(1 for r in rows if r["material_role"] == "defect_reproduction"),
        "ticks": sum(r["ticks"] for r in rows),
        "frames": sum(r["frames"] for r in rows),
        "video_frames": sum(r["video_frames"] or 0 for r in rows),
        "video_bytes": sum(r["video_bytes"] or 0 for r in rows),
        "keyframes": sum(r["keyframes"] for r in rows),
        "states": sum(r["states"] for r in rows),
        "walls_ms": round(sum(r["wall_duration_ms"] for r in rows), 1),
    }
    summary = {
        "generated_utc": _utc_now(),
        "note": "full_playthrough = v0.2.0 hard-mode playthrough; defect_reproduction = v0.1.0 baseline that exhibits BUG-001/BUG-002",
        "totals": totals,
        "runs": rows,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8", newline="\n")

    print("%-34s %-4s %-7s %-8s %-5s %-5s %-4s %-6s %-8s %-8s %s" % (
        "run_id", "ver", "role", "map", "out", "wave", "lives", "ticks", "frames", "slowStack", "splashIgnore"))
    for row in rows:
        print("%-34s %-4s %-7s %-8s %-5s %-5s %-4s %-6s %-8s %-8s %s" % (
            row["run_id"], row["version"], "defect" if row["material_role"] == "defect_reproduction" else "full",
            row["map_id"], row["outcome"], row["wave"], row["lives"], row["ticks"], row["frames"],
            row["stacked_slow_events"], row["splash_armor_ignoring_hits"]))
    print("TOTALS %s" % (json.dumps(totals, ensure_ascii=False, sort_keys=True),))
    try:
        shown = out_path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = out_path.name
    print("wrote %s" % (shown,))
    return 0


if __name__ == "__main__":
    sys.exit(main())
