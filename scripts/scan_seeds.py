#!/usr/bin/env python
"""In-process seed scan (no rendering, no video): run the deterministic bot
against a range of seeds and report results plus the two defect audits."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cinderlight import bots  # noqa: E402
from cinderlight.sim import initial_state, rules_for, step, waves_total  # noqa: E402


def audit_events(events):
    stacked = 0
    splash_armor_ignored = 0
    splash_hits = 0
    for event in events:
        if event["type"] == "slow":
            if event["after"] > max(event["before"], event["applied"]) + 1e-9:
                stacked += 1
        elif event["type"] == "splash":
            for hit in event["hits"]:
                splash_hits += 1
                if hit["armor"] > 0 and not hit["armored"]:
                    splash_armor_ignored += 1
    return stacked, splash_armor_ignored, splash_hits


def run_one(rules, map_id, difficulty, seed, max_ticks=6000):
    state = initial_state(rules, map_id, difficulty, seed)
    all_events = []
    while not state["finished"] and state["tick"] < max_ticks:
        cmds = bots.commands(state, rules)
        state, events = step(state, {"commands": cmds}, rules)
        all_events.extend(events)
    stacked, splash_ignored, splash_hits = audit_events(all_events)
    counts = Counter(e["type"] for e in all_events)
    result = {
        "map": map_id,
        "difficulty": difficulty,
        "seed": seed,
        "version": rules["version"],
        "outcome": state.get("end_reason"),
        "finished": state["finished"],
        "ticks": state["tick"],
        "seconds": round(state["tick"] / float(rules["tick_rate_hz"]), 2),
        "wave": state["wave"],
        "waves_total": waves_total(rules, map_id),
        "lives": state["lives"],
        "gold": state["gold"],
        "score": state["score"],
        "kills": state["kills"],
        "towers": len(state["towers"]),
        "builds": counts["build"],
        "upgrades": counts["upgrade"],
        "sells": counts["sell"],
        "strikes": counts["strike"],
        "spawns": counts["spawn"],
        "leaks": counts["leak"],
        "kills_events": counts["kill"],
        "slow_events": counts["slow"],
        "slow_stacked_events": stacked,
        "splash_hits": splash_hits,
        "splash_armor_ignored": splash_ignored,
        "rejected_commands": counts["command_rejected"],
    }
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", default="ashgate")
    parser.add_argument("--difficulty", default="hard")
    parser.add_argument("--game-version", default="0.2.0")
    parser.add_argument("--seed-start", type=int, default=1)
    parser.add_argument("--seed-end", type=int, default=5)
    parser.add_argument("--max-ticks", type=int, default=6000)
    parser.add_argument("--jsonl", default=None)
    args = parser.parse_args(argv)

    rules = rules_for(args.game_version)
    if args.map not in rules["maps"]:
        parser.error("unknown map: %s" % (args.map,))
    out = []
    for seed in range(args.seed_start, args.seed_end + 1):
        result = run_one(rules, args.map, args.difficulty, seed, args.max_ticks)
        out.append(result)
        print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
    if args.jsonl:
        path = Path(args.jsonl)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            for row in out:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
