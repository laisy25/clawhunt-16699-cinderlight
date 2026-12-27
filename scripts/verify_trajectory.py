#!/usr/bin/env python
"""Verify one Cinderlight trajectory against the rules snapshot in its manifest.

Checks: manifest and file hashes, initial state, full deterministic replay of
every tick, exact simulation-event stream, per-frame re-render pixel hashes,
lossless video frame hashes, keyframe hashes, CSV alignment, result and count
consistency, and the two historical defect audits.  Under v0.2.0 rules the
audit findings must be zero; under the v0.1.0 rules snapshot they are expected
defect evidence and are counted rather than treated as failures.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from PIL import Image  # noqa: E402

from cinderlight.recorder import CSV_HEADER, MATERIAL_TYPE, SCHEMA  # noqa: E402
from cinderlight.render import RENDERER, canvas_size, render_frame  # noqa: E402
from cinderlight.sim import (  # noqa: E402
    RECORD_EVENT_TYPES,
    SIM_EVENT_TYPES,
    commands_text,
    initial_state,
    rules_hash,
    sha256_json,
    state_hash,
    step,
    waves_total,
)

PASS_POLICY = (
    "Each trajectory is verified against the rules snapshot embedded in its own "
    "manifest. v0.2.0 sets slow_stacks_additive=false and splash_ignores_armor=false: "
    "any stacked-slow event or armor-ignoring splash hit is an error. v0.1.0 sets both "
    "flags true: those findings are expected defect evidence and are counted, not errors."
)


def _read_jsonl(path: Path):
    rows = []
    with open(path, "r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError as exc:
                raise ValueError("%s line %d is not valid JSON: %s" % (path.name, line_no, exc))
    return rows


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(project_root: Path, *args) -> str:
    proc = subprocess.run(
        ["git", "-C", str(project_root), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace",
    )
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _meta(manifest):
    game = manifest["game"]
    return {
        "run_id": manifest["run_id"],
        "version": game["version"],
        "rules_hash": game["rules_hash"],
        "renderer": game["renderer"],
        "seed": game["seed"],
        "map_id": game["map_id"],
        "map_title": game["map_title"],
        "difficulty": game["difficulty"],
        "player": {
            "name": manifest["player"]["name"],
            "strategy": manifest["player"]["strategy"],
        },
    }


def _verify_video(path, width, height, frame_rows, errors):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        errors.append("ffmpeg not found; use --no-video to skip lossless video decoding")
        return 0
    proc = subprocess.Popen(
        [ffmpeg, "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    frame_bytes = width * height * 3
    checked = 0
    try:
        for index, row in enumerate(frame_rows):
            data = proc.stdout.read(frame_bytes)
            if len(data) != frame_bytes:
                errors.append("video ended early at frame %d (%d bytes)" % (index, len(data)))
                break
            actual = _sha256_bytes(data)
            if actual != row.get("pixels_sha256"):
                errors.append("video frame %d pixel hash mismatch" % (index,))
            checked += 1
        extra = proc.stdout.read(1)
        if extra:
            errors.append("video contains more frames than frames.jsonl")
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        code = proc.wait()
    if code != 0:
        errors.append("ffmpeg decode exited with code %s" % (code,))
    return checked


def verify_trajectory(
    outdir,
    check_render: bool = True,
    check_video: bool = True,
    require_clean_git: bool = False,
    project_root=None,
) -> dict:
    outdir = Path(outdir)
    project_root = Path(project_root) if project_root else ROOT
    errors = []
    warnings = []
    audit = {}

    def fail(message):
        errors.append(message)

    manifest_path = outdir / "manifest.json"
    if not manifest_path.is_file():
        return {
            "trajectory": str(outdir), "run_id": None, "ok": False,
            "errors": ["manifest.json missing"], "warnings": [], "audit": {},
        }
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    game = manifest.get("game", {})
    rules = game.get("rules", {})
    version = game.get("version")
    run_id = manifest.get("run_id")
    report = {
        "trajectory": str(outdir),
        "run_id": run_id,
        "ok": False,
        "version": version,
        "map_id": game.get("map_id"),
        "difficulty": game.get("difficulty"),
        "seed": game.get("seed"),
        "scenario": manifest.get("scenario"),
        "errors": errors,
        "warnings": warnings,
        "audit": audit,
        "checks": {},
    }

    if manifest.get("schema") != SCHEMA:
        fail("manifest.schema is %r" % (manifest.get("schema"),))
    if manifest.get("material_type") != MATERIAL_TYPE:
        fail("manifest.material_type is %r" % (manifest.get("material_type"),))
    if manifest.get("run_id") != outdir.name:
        fail("run_id %r does not equal the trajectory directory name %r" % (run_id, outdir.name))
    if game.get("renderer") != RENDERER:
        fail("renderer mismatch: %r" % (game.get("renderer"),))
    if game.get("id") != "cinderlight":
        fail("game.id is %r" % (game.get("id"),))
    if sha256_json(rules) != game.get("rules_hash"):
        fail("rules_hash does not match the embedded rules snapshot")
    if rules.get("version") != version:
        fail("game.version %r != rules.version %r" % (version, rules.get("version")))
    rate = rules.get("tick_rate_hz")
    frame_every = rules.get("frame_every_n_ticks")
    if rate != 10:
        fail("expected tick_rate_hz 10, got %r" % (rate,))
    if frame_every != 1:
        fail("expected frame_every_n_ticks 1, got %r" % (frame_every,))
    if game.get("tick_rate_hz") != rate or game.get("frame_every_n_ticks") != frame_every:
        fail("game tick/frame fields disagree with the rules snapshot")
    if game.get("frame_rate_hz") != 10:
        fail("game.frame_rate_hz is %r" % (game.get("frame_rate_hz"),))
    width_height = canvas_size(rules)
    if (game.get("canvas") or {}).get("width") != width_height[0] or (
        game.get("canvas") or {}
    ).get("height") != width_height[1]:
        fail("game.canvas disagrees with the rules canvas")
    map_id = game.get("map_id")
    if map_id not in rules.get("maps", {}):
        fail("map_id %r is not in the rules snapshot" % (map_id,))
    difficulty = game.get("difficulty")
    if difficulty not in rules.get("difficulty", {}):
        fail("difficulty %r is not in the rules snapshot" % (difficulty,))
    seed = game.get("seed")
    bugs = rules.get("bugs") or {}
    bug_slow = bool(bugs.get("slow_stacks_additive"))
    bug_splash = bool(bugs.get("splash_ignores_armor"))
    audit["rules_flags"] = {
        "slow_stacks_additive": bug_slow,
        "splash_ignores_armor": bug_splash,
    }

    # ------------------------------------------------------------- file hashes
    for name, expected in (manifest.get("file_hashes") or {}).items():
        path = outdir / name
        if not path.is_file():
            fail("missing file: %s" % (name,))
            continue
        actual = _sha256_file(path)
        if actual != expected:
            fail("file hash mismatch for %s" % (name,))

    try:
        inputs_rows = _read_jsonl(outdir / "inputs.jsonl")
        states_rows = _read_jsonl(outdir / "states.jsonl")
        events_rows = _read_jsonl(outdir / "events.jsonl")
        frames_rows = _read_jsonl(outdir / "frames.jsonl")
    except (OSError, ValueError) as exc:
        fail(str(exc))
        return report

    if not states_rows:
        fail("states.jsonl is empty")
        return report
    last_tick = states_rows[-1]["tick"]
    ticks = list(range(0, last_tick + 1))
    for name, rows in (("states", states_rows), ("inputs", inputs_rows),
                       ("frames", frames_rows)):
        if [row.get("tick") for row in rows] != ticks:
            fail("%s.jsonl ticks are not contiguous 0..%d" % (name, last_tick))
    if [row["tick"] for row in events_rows] != sorted(row.get("tick", -1) for row in events_rows):
        fail("events.jsonl is not sorted by tick")

    # ------------------------------------------------- hashes and initial state
    for row in states_rows:
        if row.get("hash") != state_hash(row.get("state")):
            fail("state hash mismatch at tick %r" % (row.get("tick"),))
    expected_initial = initial_state(rules, map_id, difficulty, seed)
    if states_rows[0].get("state") != expected_initial:
        fail("states[0] does not equal initial_state(rules, map_id, difficulty, seed)")
    if inputs_rows[0].get("commands") != []:
        fail("inputs[0].commands is not empty")

    record_events = [e for e in events_rows if e.get("type") in RECORD_EVENT_TYPES]
    sim_events = [e for e in events_rows if e.get("type") in SIM_EVENT_TYPES]
    other_events = [e for e in events_rows
                    if e.get("type") not in RECORD_EVENT_TYPES
                    and e.get("type") not in SIM_EVENT_TYPES]
    if other_events:
        fail("unknown event types: %r" % (sorted({e.get("type") for e in other_events}),))
    run_starts = [e for e in record_events if e.get("type") == "run_start"]
    if len(run_starts) != 1:
        fail("expected exactly one run_start event, got %d" % (len(run_starts),))
    else:
        rs = run_starts[0]
        expected_run = {
            "tick": 0, "run_id": run_id, "seed": seed, "map_id": map_id,
            "difficulty": difficulty, "version": version,
            "rules_hash": game.get("rules_hash"), "tick_rate_hz": rate,
            "frame_rate_hz": game.get("frame_rate_hz"),
            "player": manifest["player"]["name"],
            "strategy": manifest["player"]["strategy"],
        }
        for key, expected in expected_run.items():
            if rs.get(key) != expected:
                fail("run_start.%s is %r, expected %r" % (key, rs.get(key), expected))

    # ------------------------------------------------------------- full replay
    meta = _meta(manifest)
    state = states_rows[0]["state"]
    replayed_events = []
    replayed_ticks = 0
    max_slow_seen = 0.0
    max_slow_allowed = max(
        (float(v) for tdef in rules["towers"].values() for v in tdef.get("slow", [])),
        default=0.0,
    )
    for row in states_rows[1:]:
        tick = row["tick"]
        inputs = {"commands": inputs_rows[tick].get("commands") or []}
        if inputs_rows[tick].get("commands_text") != commands_text(inputs["commands"]):
            fail("commands_text mismatch at tick %d" % (tick,))
        state, sim_events_tick = step(state, inputs, rules)
        if state != row["state"]:
            fail("replay state mismatch at tick %d" % (tick,))
            break
        replayed_events.extend(sim_events_tick)
        replayed_ticks += 1
        if state["phase"] == "wave":
            for enemy in state["enemies"]:
                if enemy.get("slow_until", 0) > state["tick"]:
                    max_slow_seen = max(max_slow_seen, float(enemy.get("slow_pct", 0.0)))
    if replayed_ticks != last_tick:
        fail("replayed %d of %d ticks" % (replayed_ticks, last_tick))
    else:
        if replayed_events != sim_events:
            fail("replayed simulation events do not match events.jsonl")
    report["checks"]["ticks_replayed"] = replayed_ticks
    if manifest.get("player", {}).get("strategy") == "greedy-cover":
        from cinderlight import bots  # local import keeps the verifier usable without the bot

        matched = 0
        for t in range(1, last_tick + 1):
            expected_cmds = bots.commands(states_rows[t - 1]["state"], rules)
            if inputs_rows[t].get("commands") != expected_cmds:
                fail("bot command stream does not regenerate at tick %d" % (t,))
                break
            matched += 1
        report["checks"]["bot_commands_matched"] = matched

    # ------------------------------------------------------------- result/counts
    final_state = states_rows[-1]["state"]
    result = manifest.get("result") or {}
    expected_result = {
        "outcome": final_state.get("end_reason"),
        "finished": bool(final_state.get("finished")),
        "map_id": map_id,
        "map_title": rules["maps"][map_id]["title"],
        "difficulty": difficulty,
        "wave": final_state.get("wave"),
        "waves_total": waves_total(rules, map_id),
        "lives": final_state.get("lives"),
        "gold": final_state.get("gold"),
        "score": final_state.get("score"),
        "kills": final_state.get("kills"),
        "ticks": last_tick,
        "duration_ms": round(last_tick * 1000.0 / rate, 1),
        "final_state_hash": states_rows[-1]["hash"],
    }
    for key, expected in expected_result.items():
        if result.get(key) != expected:
            fail("result.%s is %r, expected %r" % (key, result.get(key), expected))
    if not final_state.get("finished") or final_state.get("end_reason") not in ("victory", "defeat"):
        fail("final state is not a finished victory/defeat")
    recording = manifest.get("recording") or {}
    wall_ms = result.get("wall_duration_ms")
    if wall_ms is None or wall_ms < 0:
        fail("result.wall_duration_ms is missing or negative")
    elif recording.get("realtime") and wall_ms < expected_result["duration_ms"] - 1000:
        fail("realtime recording wall_duration_ms %.1f is far below nominal %.1f" % (
            wall_ms, expected_result["duration_ms"]))
    if recording.get("wall_duration_ms") != wall_ms:
        fail("recording.wall_duration_ms and result.wall_duration_ms disagree")

    counts = manifest.get("counts") or {}
    expected_counts = {
        "ticks": last_tick, "states": len(states_rows), "input_rows": len(inputs_rows),
        "frames": len(frames_rows), "events": len(events_rows),
        "sim_events": len(sim_events), "record_events": len(record_events),
        "builds": sum(1 for e in events_rows if e["type"] == "build"),
        "upgrades": sum(1 for e in events_rows if e["type"] == "upgrade"),
        "sells": sum(1 for e in events_rows if e["type"] == "sell"),
        "strikes": sum(1 for e in events_rows if e["type"] == "strike"),
        "spawns": sum(1 for e in events_rows if e["type"] == "spawn"),
        "kills": sum(1 for e in events_rows if e["type"] == "kill"),
        "leaks": sum(1 for e in events_rows if e["type"] == "leak"),
        "splashes": sum(1 for e in events_rows if e["type"] == "splash"),
        "slow_events": sum(1 for e in events_rows if e["type"] == "slow"),
        "boss_enrage_events": sum(1 for e in events_rows if e["type"] == "boss_enrage"),
        "wave_clear_events": sum(1 for e in events_rows if e["type"] == "wave_clear"),
        "next_wave_events": sum(1 for e in events_rows if e["type"] == "next_wave"),
        "rejected_commands": sum(1 for e in events_rows if e["type"] == "command_rejected"),
        "victories": sum(1 for e in events_rows if e["type"] == "victory"),
        "defeats": sum(1 for e in events_rows if e["type"] == "defeat"),
    }
    for key, expected in expected_counts.items():
        if counts.get(key) != expected:
            fail("counts.%s is %r, expected %r" % (key, counts.get(key), expected))

    # -------------------------------------------------------- frame/render check
    video_block = game.get("video")
    keyframes = [row for row in frames_rows if row.get("keyframe")]
    if counts.get("keyframes") != len(keyframes):
        fail("counts.keyframes is %r, frames.jsonl has %d keyframes" % (
            counts.get("keyframes"), len(keyframes)))
    keyframe_files = sorted((outdir / "keyframes").glob("*.png")) if (outdir / "keyframes").is_dir() else []
    if len(keyframe_files) != len(keyframes):
        fail("keyframes directory has %d PNGs, frames.jsonl lists %d" % (
            len(keyframe_files), len(keyframes)))
    frames_rendered = 0
    for index, row in enumerate(frames_rows):
        tick = row["tick"]
        if row.get("state_hash") != states_rows[tick]["hash"]:
            fail("frames[%d].state_hash disagrees with states.jsonl" % (index,))
        if row.get("video_frame") != tick:
            fail("frames[%d].video_frame is not the tick index" % (index,))
        if row.get("time_ms") != round(tick * 1000.0 / rate, 3):
            fail("frames[%d].time_ms mismatch" % (index,))
        if row.get("keyframe"):
            path = outdir / row["keyframe"]
            if not path.is_file():
                fail("keyframe missing: %s" % (row["keyframe"],))
            else:
                if row.get("keyframe_sha256") != _sha256_file(path):
                    fail("keyframe file hash mismatch: %s" % (row["keyframe"],))
                try:
                    with Image.open(path) as kimg:
                        krgb = kimg.convert("RGB")
                        if _sha256_bytes(krgb.tobytes()) != row.get("pixels_sha256"):
                            fail("keyframe pixel hash mismatch: %s" % (row["keyframe"],))
                        if krgb.size != width_height:
                            fail("keyframe size mismatch: %s" % (row["keyframe"],))
                except OSError as exc:
                    fail("keyframe unreadable: %s (%s)" % (row["keyframe"], exc))
        if check_render:
            inputs = {"commands": inputs_rows[tick].get("commands") or []}
            img = render_frame(states_rows[tick]["state"], inputs, meta, rules)
            rgb = img.convert("RGB")
            if _sha256_bytes(rgb.tobytes()) != row.get("pixels_sha256"):
                fail("re-rendered frame pixel hash mismatch at tick %d" % (tick,))
            else:
                frames_rendered += 1
    report["checks"]["frames_rendered_and_matched"] = frames_rendered
    if check_render and frames_rendered != len(frames_rows):
        fail("only %d of %d frames re-rendered and matched" % (frames_rendered, len(frames_rows)))

    # ------------------------------------------------------------- video check
    video_frames_checked = 0
    if video_block:
        video_path = outdir / video_block.get("file", "video.mp4")
        if not video_path.is_file():
            fail("video file is missing")
        else:
            if video_block.get("frame_count") != len(frames_rows):
                fail("video.frame_count is %r, frames.jsonl has %d rows" % (
                    video_block.get("frame_count"), len(frames_rows)))
            if counts.get("video_frames") != len(frames_rows):
                fail("counts.video_frames is %r, expected %d" % (
                    counts.get("video_frames"), len(frames_rows)))
            if video_block.get("bytes") != video_path.stat().st_size:
                fail("video.bytes mismatch")
            if (manifest.get("file_hashes") or {}).get("video.mp4") != _sha256_file(video_path):
                fail("video.mp4 file hash mismatch")
            if video_block.get("fps") != game.get("frame_rate_hz"):
                fail("video.fps disagrees with game.frame_rate_hz")
            if abs(video_block.get("duration_ms", 0) - len(frames_rows) * 1000.0 /
                   float(game.get("frame_rate_hz", 1))) > 1.0:
                fail("video.duration_ms disagrees with frame_count / fps")
            if check_video:
                video_frames_checked = _verify_video(
                    video_path, width_height[0], width_height[1], frames_rows, errors)
                report["checks"]["video_frames_checked"] = video_frames_checked
    else:
        if counts.get("video_frames") not in (0, None):
            fail("counts.video_frames is %r but game.video is null" % (counts.get("video_frames"),))
        if "video.mp4" in (manifest.get("file_hashes") or {}):
            fail("file_hashes includes video.mp4 but game.video is null")

    # --------------------------------------------------------------- CSV check
    csv_path = outdir / "trajectory.csv"
    try:
        with open(csv_path, "r", encoding="utf-8", newline="") as handle:
            reader = list(csv.reader(handle))
        if not reader or reader[0] != CSV_HEADER:
            fail("trajectory.csv header is wrong")
        data_rows = reader[1:]
        if len(data_rows) != len(states_rows):
            fail("trajectory.csv has %d rows, expected %d" % (len(data_rows), len(states_rows)))
        for tick, row in enumerate(data_rows[: len(states_rows)]):
            st = states_rows[tick]["state"]
            fr = frames_rows[tick]
            expected = [
                str(tick), "%.1f" % (tick * 1000.0 / rate), str(tick),
                fr.get("keyframe") or "", commands_text(inputs_rows[tick].get("commands") or []),
                str(st["gold"]), str(st["lives"]), str(st["wave"]), str(st["phase"]),
                str(st["score"]), str(st["kills"]), states_rows[tick]["hash"],
            ]
            if row != expected:
                fail("trajectory.csv row %d does not match JSONL" % (tick,))
                break
    except OSError as exc:
        fail("trajectory.csv unreadable: %s" % (exc,))

    # ------------------------------------------------------------ defect audits
    stacked_slow = 0
    slow_events = 0
    for event in events_rows:
        if event["type"] != "slow":
            continue
        slow_events += 1
        if event["after"] > max(event["before"], event["applied"]) + 1e-9:
            stacked_slow += 1
    armor_ignoring_hits = 0
    armor_hits = 0
    splash_events = 0
    for event in events_rows:
        if event["type"] != "splash":
            continue
        splash_events += 1
        for hit in event["hits"]:
            if hit["armor"] > 0:
                armor_hits += 1
                if not hit["armored"]:
                    armor_ignoring_hits += 1
    audit.update({
        "slow_events": slow_events,
        "stacked_slow_events": stacked_slow,
        "max_slow_pct_seen": round(max_slow_seen, 4),
        "max_single_slow_rule": round(max_slow_allowed, 4),
        "splash_events": splash_events,
        "splash_armor_hits": armor_hits,
        "splash_armor_ignoring_hits": armor_ignoring_hits,
        "expected_defect_evidence": bool(bug_slow or bug_splash) and bool(
            (bug_slow and stacked_slow > 0) or (bug_splash and armor_ignoring_hits > 0)),
    })
    if bug_slow:
        if slow_events == 0:
            warnings.append("legacy rules but no slow events were observed")
    else:
        if stacked_slow > 0:
            fail("slow stacking audit: %d stacked slow events under non-stacking rules" % (stacked_slow,))
        if max_slow_seen > max_slow_allowed + 1e-9:
            fail("slow audit: state slow_pct %.4f exceeds the strongest single slow %.4f" % (
                max_slow_seen, max_slow_allowed))
    if bug_splash:
        if armor_hits == 0:
            warnings.append("legacy rules but no armored enemy was hit by splash")
    else:
        if armor_ignoring_hits > 0:
            fail("splash armor audit: %d armor-ignoring splash hits" % (armor_ignoring_hits,))
    if (bug_slow or bug_splash) and not audit["expected_defect_evidence"]:
        warnings.append("legacy-rules trajectory did not exercise either historical defect")
    if audit["expected_defect_evidence"]:
        report["checks"]["defect_audit_expected"] = True

    # ------------------------------------------------------------- git checks
    commit = game.get("git_commit")
    tag = game.get("git_tag")
    if require_clean_git:
        if game.get("git_dirty") is not False:
            fail("git_dirty is not false")
        if not (isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit)):
            fail("git_commit is not a 40-hex commit id: %r" % (commit,))
        if not tag:
            fail("git_tag is missing")
        else:
            resolved = _git(project_root, "rev-parse", "%s^{commit}" % tag)
            if resolved != commit:
                fail("tag %r resolves to %r, manifest records %r" % (tag, resolved, commit))
    report["git"] = {"commit": commit, "tag": tag, "dirty": game.get("git_dirty")}

    report["audit"] = audit
    report["ok"] = not errors
    report["pass_policy"] = PASS_POLICY
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", help="path to one trajectory directory")
    parser.add_argument("--no-render", action="store_true", help="skip re-rendering frames")
    parser.add_argument("--no-video", action="store_true", help="skip decoding the MP4")
    parser.add_argument("--require-clean-git", action="store_true")
    parser.add_argument("--report", default=None, help="write the JSON report here")
    args = parser.parse_args(argv)
    report = verify_trajectory(
        args.trajectory, check_render=not args.no_render,
        check_video=not args.no_video, require_clean_git=args.require_clean_git,
    )
    text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    if report["ok"]:
        print("OK run=%s ticks=%s frames_rendered=%s video_frames=%s" % (
            report.get("run_id"), report.get("checks", {}).get("ticks_replayed"),
            report.get("checks", {}).get("frames_rendered_and_matched"),
            report.get("checks", {}).get("video_frames_checked")))
        return 0
    print("FAIL run=%s errors=%d" % (report.get("run_id"), len(report["errors"])))
    return 1


if __name__ == "__main__":
    sys.exit(main())
