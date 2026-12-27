"""Trajectory writer for Cinderlight: one directory per recorded run.

The writer is the only component that writes a trajectory directory.  It
writes the command rows that were actually applied, the full state after each
tick, the simulation events, the CSV alignment table, lossless RGB video and
periodic keyframe PNGs.  Every video frame is produced by ``render_frame`` from
the recorded state and inputs, so a verifier can recompute and compare every
frame hash without re-reading the video.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .render import RENDERER, canvas_size, render_frame
from .sim import (
    RECORD_EVENT_TYPES,
    SIM_EVENT_TYPES,
    commands_text,
    result_summary,
    sha256_json,
    state_hash,
)

SCHEMA = "clawhunt.playtrajectory/1"
MATERIAL_TYPE = "singleplayer_playthrough_trajectory"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_HEADER = [
    "tick", "time_ms", "video_frame", "keyframe", "commands_text",
    "gold", "lives", "wave", "phase", "score", "kills", "state_hash",
]


def utc_now() -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (now.microsecond // 1000)


def git_provenance(project_root=None) -> dict:
    root = Path(project_root) if project_root else PROJECT_ROOT

    def run(*args):
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.stdout.strip() if proc.returncode == 0 else ""

    return {
        "commit": run("rev-parse", "HEAD") or None,
        "tag": run("describe", "--tags", "--exact-match", "HEAD") or None,
        "branch": run("rev-parse", "--abbrev-ref", "HEAD") or None,
        "dirty": bool(run("status", "--porcelain", "--untracked-files=no")),
    }


def find_ffmpeg() -> str:
    candidate = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not candidate:
        raise RuntimeError(
            "ffmpeg was not found. Install ffmpeg or set the FFMPEG environment "
            "variable; recording lossless video requires it."
        )
    return candidate


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TrajectoryWriter:
    def __init__(
        self,
        outdir,
        rules,
        run_id: str,
        seed: int,
        map_id: str,
        difficulty: str,
        *,
        scenario: str | None = None,
        player_name: str = "CinderBot/1",
        strategy: str = "greedy-cover",
        project_root=None,
        record_video: bool = True,
        keyframe_every: int = 50,
        realtime: bool = True,
    ):
        self.outdir = Path(outdir)
        if self.outdir.exists():
            raise FileExistsError("trajectory directory already exists: %s" % (self.outdir,))
        self.outdir.mkdir(parents=True)
        (self.outdir / "keyframes").mkdir()
        self.rules = rules
        self.rules_hash = sha256_json(rules)
        self.run_id = run_id
        self.seed = int(seed)
        self.map_id = map_id
        self.difficulty = difficulty
        self.scenario = scenario or "%s:%s:seed%d" % (map_id, difficulty, int(seed))
        self.player_name = player_name
        self.strategy = strategy
        self.project_root = project_root
        self.keyframe_every = int(keyframe_every)
        self.realtime = bool(realtime)
        self.rate = int(rules["tick_rate_hz"])
        self.frame_every = int(rules["frame_every_n_ticks"])
        if self.frame_every != 1:
            raise ValueError("Cinderlight trajectories use one frame per tick")
        self.fps = self.rate / float(self.frame_every)
        width, height = canvas_size(rules)
        self.width, self.height = width, height
        self.meta = {
            "run_id": run_id,
            "version": rules["version"],
            "rules_hash": self.rules_hash,
            "renderer": RENDERER,
            "seed": self.seed,
            "map_id": map_id,
            "map_title": rules["maps"][map_id]["title"],
            "difficulty": difficulty,
            "player": {"name": player_name, "strategy": strategy},
        }
        self.created_utc = utc_now()
        self.started = time.monotonic()
        self.inputs_rows = []
        self.states_rows = []
        self.events = []
        self.frames_rows = []
        self.csv_rows = []
        self.keyframes = []
        self.video_frames = 0
        self.video_path = self.outdir / "video.mp4"
        self.video_proc = None
        self.record_video = bool(record_video)
        if self.record_video:
            ffmpeg = find_ffmpeg()
            self.video_proc = subprocess.Popen(
                [
                    ffmpeg, "-y", "-loglevel", "error",
                    "-f", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", "%dx%d" % (self.width, self.height),
                    "-r", ("%g" % self.fps), "-i", "-", "-an",
                    "-c:v", "libx264rgb", "-preset", "veryfast", "-qp", "0",
                    "-pix_fmt", "rgb24", "-r", ("%g" % self.fps),
                    str(self.video_path),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

    # ------------------------------------------------------------------ rows
    def add_event(self, event):
        self.events.append(dict(event))

    def _append_input_row(self, tick, inputs, arrival_ms):
        commands = list((inputs or {}).get("commands") or [])
        self.inputs_rows.append(
            {
                "tick": tick,
                "time_ms": round(tick * 1000.0 / self.rate, 3),
                "commands": commands,
                "commands_text": commands_text(commands),
                "arrival_ms": None if arrival_ms is None else round(float(arrival_ms), 3),
            }
        )

    def _write_frame(self, state, inputs, hash_hex):
        tick = state["tick"]
        img = render_frame(state, inputs, self.meta, self.rules)
        rgb = img.convert("RGB")
        raw = rgb.tobytes()
        pixels_sha = _sha256_bytes(raw)
        row = {
            "tick": tick,
            "time_ms": round(tick * 1000.0 / self.rate, 3),
            "video_frame": tick,
            "pixels_sha256": pixels_sha,
            "state_hash": hash_hex,
        }
        if self.record_video:
            if self.video_proc is None:
                raise RuntimeError("video encoder is not running")
            self.video_proc.stdin.write(raw)
            self.video_frames += 1
        if tick == 0 or tick % self.keyframe_every == 0 or state.get("finished"):
            rel = "keyframes/frame_%06d.png" % tick
            path = self.outdir / rel
            rgb.save(path, format="PNG")
            row["keyframe"] = rel
            row["keyframe_sha256"] = _sha256_file(path)
            self.keyframes.append(rel)
        else:
            row["keyframe"] = None
        self.frames_rows.append(row)
        return row

    def _append_csv(self, state, inputs, hash_hex, frame_row):
        tick = state["tick"]
        self.csv_rows.append(
            [
                str(tick),
                "%.1f" % (tick * 1000.0 / self.rate),
                str(frame_row["video_frame"]),
                frame_row.get("keyframe") or "",
                commands_text((inputs or {}).get("commands") or []),
                str(state["gold"]),
                str(state["lives"]),
                str(state["wave"]),
                str(state["phase"]),
                str(state["score"]),
                str(state["kills"]),
                hash_hex,
            ]
        )

    def add_initial(self, state, events=()):
        for event in events:
            self.add_event(event)
        empty = {"commands": []}
        self._append_input_row(0, empty, None)
        hash_hex = state_hash(state)
        self.states_rows.append({"tick": 0, "hash": hash_hex, "wall_ms": 0.0, "state": state})
        frame_row = self._write_frame(state, empty, hash_hex)
        self._append_csv(state, empty, hash_hex, frame_row)

    def add_tick(self, state, inputs, events=(), arrival_ms=None, wall_ms=None):
        tick = state["tick"]
        self._append_input_row(tick, inputs, arrival_ms)
        for event in events:
            self.add_event(event)
        hash_hex = state_hash(state)
        self.states_rows.append(
            {
                "tick": tick,
                "hash": hash_hex,
                "wall_ms": None if wall_ms is None else round(float(wall_ms), 3),
                "state": state,
            }
        )
        frame_row = self._write_frame(state, inputs, hash_hex)
        self._append_csv(state, inputs, hash_hex, frame_row)

    # --------------------------------------------------------------- finalise
    def finalize(self, wall_duration_ms: float):
        if self.record_video and self.video_proc is not None:
            self.video_proc.stdin.close()
            code = self.video_proc.wait()
            if code != 0:
                raise RuntimeError("ffmpeg exited with code %s" % (code,))
            self.video_proc = None

        events = sorted(self.events, key=lambda e: e["tick"])

        def write_jsonl(name, rows):
            path = self.outdir / name
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                for row in rows:
                    handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                                            sort_keys=True))
                    handle.write("\n")

        write_jsonl("inputs.jsonl", self.inputs_rows)
        write_jsonl("states.jsonl", self.states_rows)
        write_jsonl("events.jsonl", events)
        write_jsonl("frames.jsonl", self.frames_rows)

        csv_path = self.outdir / "trajectory.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(CSV_HEADER)
            writer.writerows(self.csv_rows)

        final_state = self.states_rows[-1]["state"]
        last_tick = final_state["tick"]
        result = result_summary(final_state, self.rules)
        result.update({
            "ticks": last_tick,
            "duration_ms": round(last_tick * 1000.0 / self.rate, 1),
            "wall_duration_ms": round(float(wall_duration_ms), 1),
            "final_state_hash": self.states_rows[-1]["hash"],
        })
        sim_events = [e for e in events if e["type"] in SIM_EVENT_TYPES]
        record_events = [e for e in events if e["type"] in RECORD_EVENT_TYPES]

        def count(kind):
            return sum(1 for e in events if e["type"] == kind)

        video_block = None
        if self.record_video:
            video_block = {
                "file": "video.mp4",
                "container": "mp4",
                "codec": "libx264rgb",
                "pix_fmt": "rgb24",
                "lossless": True,
                "fps": self.fps,
                "frame_count": self.video_frames,
                "width": self.width,
                "height": self.height,
                "duration_ms": round(self.video_frames * 1000.0 / self.fps, 3),
                "bytes": self.video_path.stat().st_size,
                "sha256": _sha256_file(self.video_path),
            }

        manifest = {
            "schema": SCHEMA,
            "material_type": MATERIAL_TYPE,
            "run_id": self.run_id,
            "scenario": self.scenario,
            "created_utc": self.created_utc,
            "ended_utc": utc_now(),
            "game": {
                "id": self.rules["game"]["id"],
                "title": self.rules["game"]["title"],
                "genre": self.rules["game"]["genre"],
                "mode": self.rules["game"]["mode"],
                "difficulty": self.difficulty,
                "version": self.rules["version"],
                "git_commit": None,
                "git_tag": None,
                "git_branch": None,
                "git_dirty": None,
                "renderer": RENDERER,
                "rules": self.rules,
                "rules_hash": self.rules_hash,
                "seed": self.seed,
                "map_id": self.map_id,
                "map_title": self.rules["maps"][self.map_id]["title"],
                "tick_rate_hz": self.rate,
                "frame_rate_hz": self.fps,
                "frame_every_n_ticks": self.frame_every,
                "canvas": {"width": self.width, "height": self.height},
                "video": video_block,
            },
            "player": {
                "name": self.player_name,
                "strategy": self.strategy,
                "kind": "deterministic automated player (same rules engine and command interface as the human front-end)",
            },
            "recording": {
                "realtime": self.realtime,
                "keyframe_every_n_ticks": self.keyframe_every,
                "wall_duration_ms": round(float(wall_duration_ms), 1),
            },
            "result": result,
            "alignment": {
                "tick_rate_hz": self.rate,
                "frame_rate_hz": self.fps,
                "frame_every_n_ticks": self.frame_every,
                "tick0": "initial_state(rules); inputs[0] has no commands; frame 0 is rendered from it",
                "input_semantics": "inputs.jsonl tick t (t>=1) is the command list applied by step() to produce state[t], chosen from state[t-1]",
                "state_hash": "sha256 of canonical JSON (sorted keys, no extra whitespace, UTF-8)",
                "pixels_sha256": "sha256 of the RGB bytes of the 1024x576 frame",
                "frame_rule": "frame t = render_frame(state[t], inputs[t], meta, rules); one frame per tick at 10 fps",
                "video_rule": "video frame t decodes to exactly the RGB bytes whose sha256 is frames.jsonl[t].pixels_sha256 (lossless libx264rgb)",
                "replay": "state[0] + inputs[1..N] -> state[N]; every state, event, frame hash and CSV row must agree",
                "sim_event_types": sorted(SIM_EVENT_TYPES),
            },
            "counts": {
                "ticks": last_tick,
                "states": len(self.states_rows),
                "input_rows": len(self.inputs_rows),
                "frames": len(self.frames_rows),
                "video_frames": self.video_frames,
                "keyframes": len(self.keyframes),
                "events": len(events),
                "sim_events": len(sim_events),
                "record_events": len(record_events),
                "builds": count("build"),
                "upgrades": count("upgrade"),
                "sells": count("sell"),
                "strikes": count("strike"),
                "spawns": count("spawn"),
                "kills": count("kill"),
                "leaks": count("leak"),
                "splashes": count("splash"),
                "slow_events": count("slow"),
                "boss_enrage_events": count("boss_enrage"),
                "wave_clear_events": count("wave_clear"),
                "next_wave_events": count("next_wave"),
                "rejected_commands": count("command_rejected"),
                "victories": count("victory"),
                "defeats": count("defeat"),
            },
            "files": {
                "inputs": "inputs.jsonl",
                "states": "states.jsonl",
                "events": "events.jsonl",
                "frames_index": "frames.jsonl",
                "trajectory_csv": "trajectory.csv",
                "video": "video.mp4",
                "keyframes_dir": "keyframes",
                "manifest": "manifest.json",
            },
            "file_hashes": {
                "inputs.jsonl": _sha256_file(self.outdir / "inputs.jsonl"),
                "states.jsonl": _sha256_file(self.outdir / "states.jsonl"),
                "events.jsonl": _sha256_file(self.outdir / "events.jsonl"),
                "frames.jsonl": _sha256_file(self.outdir / "frames.jsonl"),
                "trajectory.csv": _sha256_file(csv_path),
            },
        }
        if self.record_video:
            manifest["file_hashes"]["video.mp4"] = _sha256_file(self.video_path)

        provenance = git_provenance(self.project_root)
        manifest["game"]["git_commit"] = provenance["commit"]
        manifest["game"]["git_tag"] = provenance["tag"]
        manifest["game"]["git_branch"] = provenance["branch"]
        manifest["game"]["git_dirty"] = provenance["dirty"]

        with open(self.outdir / "manifest.json", "w", encoding="utf-8", newline="\n") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, sort_keys=False)
            handle.write("\n")
        return manifest
