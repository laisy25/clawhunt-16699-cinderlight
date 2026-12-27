#!/usr/bin/env python
"""Record one Cinderlight run: real-time 10 Hz simulation + lossless video.

The bot's commands for tick t are chosen from state[t-1], applied by step(), and
the resulting state[t] is rendered and written as video frame t.  Tick 0 is the
initial state (no commands).  The full rules snapshot is embedded in the
manifest, so the trajectory can be replayed later under exactly these rules.
"""

from __future__ import annotations

import argparse
import copy
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cinderlight import bots  # noqa: E402
from cinderlight.recorder import TrajectoryWriter, utc_now  # noqa: E402
from cinderlight.sim import initial_state, rules_for, rules_hash, step  # noqa: E402


def build_parser():
    parser = argparse.ArgumentParser(description="Record one Cinderlight trajectory")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--map", default="ashgate")
    parser.add_argument("--difficulty", default="hard")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--game-version", default="0.2.0")
    parser.add_argument("--scenario", default=None)
    parser.add_argument("--out-root", default=str(ROOT / "data" / "trajectories"))
    parser.add_argument("--project-root", default=str(ROOT))
    parser.add_argument("--player-name", default=bots.BOT_NAME)
    parser.add_argument("--strategy", default=bots.STRATEGY, choices=("greedy-cover",))
    parser.add_argument("--keyframe-every", type=int, default=50)
    parser.add_argument("--max-ticks", type=int, default=6000)
    parser.add_argument("--fast", action="store_true",
                        help="do not pace to the 10 Hz wall clock (development/testing)")
    parser.add_argument("--no-video", action="store_true",
                        help="skip the lossless MP4 (development/testing only)")
    parser.add_argument("--test-max-waves", type=int, default=None,
                        help="TEST ONLY: truncate every map's wave list in the rules snapshot")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    rules = copy.deepcopy(rules_for(args.game_version))
    if args.test_max_waves is not None:
        for map_id in rules["maps"]:
            rules["maps"][map_id]["waves"] = rules["maps"][map_id]["waves"][: args.test_max_waves]
    if args.map not in rules["maps"]:
        print("ERROR: unknown map %r" % (args.map,), file=sys.stderr)
        return 2
    if args.difficulty not in rules["difficulty"]:
        print("ERROR: unknown difficulty %r" % (args.difficulty,), file=sys.stderr)
        return 2

    outdir = Path(args.out_root) / args.run_id
    if outdir.exists():
        print("ERROR: output directory already exists: %s" % (outdir,), file=sys.stderr)
        return 2

    rate = int(rules["tick_rate_hz"])
    period = 1.0 / float(rate)
    state = initial_state(rules, args.map, args.difficulty, args.seed)
    writer = TrajectoryWriter(
        outdir, rules, args.run_id, args.seed, args.map, args.difficulty,
        scenario=args.scenario, player_name=args.player_name, strategy=args.strategy,
        project_root=args.project_root, record_video=not args.no_video,
        keyframe_every=args.keyframe_every, realtime=not args.fast,
    )
    writer.add_initial(state, events=[{
        "tick": 0,
        "type": "run_start",
        "run_id": args.run_id,
        "seed": args.seed,
        "map_id": args.map,
        "difficulty": args.difficulty,
        "version": rules["version"],
        "rules_hash": rules_hash(rules),
        "tick_rate_hz": rate,
        "frame_rate_hz": writer.fps,
        "player": args.player_name,
        "strategy": args.strategy,
        "started_utc": utc_now(),
    }])

    started = time.monotonic()
    tick = 0
    last_wall_ms = 0.0
    while not state["finished"] and tick < args.max_ticks:
        tick += 1
        if not args.fast:
            target = started + (tick - 1) * period
            delay = target - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        arrival_ms = (time.monotonic() - started) * 1000.0
        cmds = bots.commands(state, rules)
        inputs = {"commands": cmds}
        state, events = step(state, inputs, rules)
        wall_ms = (time.monotonic() - started) * 1000.0
        writer.add_tick(state, inputs, events, arrival_ms=arrival_ms, wall_ms=wall_ms)
        last_wall_ms = wall_ms
        if tick % 200 == 0:
            print("  tick=%d wave=%d phase=%s lives=%d gold=%d enemies=%d" % (
                tick, state["wave"], state["phase"], state["lives"], state["gold"],
                len(state["enemies"])), flush=True)

    if not state["finished"]:
        print("ERROR: run did not finish within %d ticks (tick=%d phase=%s wave=%s)" % (
            args.max_ticks, state["tick"], state["phase"], state["wave"]), file=sys.stderr)
        return 3

    wall_ms = (time.monotonic() - started) * 1000.0
    manifest = writer.finalize(wall_ms)
    result = manifest["result"]
    print(
        "RECORDED run=%s ticks=%d frames=%d wall_ms=%.1f outcome=%s wave=%d lives=%d "
        "gold=%d score=%d kills=%d towers=%d keyframes=%d video=%s" % (
            args.run_id, result["ticks"], manifest["counts"]["frames"],
            result["wall_duration_ms"], result["outcome"], result["wave"],
            result["lives"], result["gold"], result["score"], result["kills"],
            manifest["counts"]["builds"], manifest["counts"]["keyframes"],
            "yes" if manifest["game"]["video"] else "no"),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
