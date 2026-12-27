"""Deterministic single-player simulation for Cinderlight.

Cinderlight is an original single-player grid tower-defense game.  The whole
game state is plain JSON data.  ``step(state, inputs, rules)`` is the only
state transition and is a pure function of its three arguments: wall-clock
time, random module state and process state never enter the simulation.

The rules snapshot is data (maps, waves, towers, enemies, difficulty,
economy).  A trajectory embeds the complete snapshot in its manifest, so old
trajectories remain self-describing and can be replayed under the rules they
were recorded with.  The two rule flags in ``rules["bugs"]`` are audit hooks
for the fixed defects of v0.1.0 (see docs/PLAYTEST.md).
"""

from __future__ import annotations

import copy
import hashlib
import json

MASK64 = (1 << 64) - 1
DEFAULT_VERSION = "0.1.0"
RENDERER = "renderer-1"

SIM_EVENT_TYPES = frozenset({
    "wave_start", "spawn", "build", "upgrade", "sell", "strike", "next_wave",
    "command_rejected", "slow", "splash", "kill", "split", "leak",
    "boss_enrage", "wave_clear", "victory", "defeat",
})
RECORD_EVENT_TYPES = frozenset({"run_start"})

# ---------------------------------------------------------------------------
# canonical serialisation and hashing
# ---------------------------------------------------------------------------


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_json(obj) -> str:
    return sha256_text(canonical_json(obj))


def rules_hash(rules) -> str:
    return sha256_json(rules)


def state_hash(state) -> str:
    return sha256_json(state)


# ---------------------------------------------------------------------------
# deterministic PRNG (SplitMix64) kept inside the state
# ---------------------------------------------------------------------------


def rng_next(state) -> int:
    state["rng_state"] = (state["rng_state"] + 0x9E3779B97F4A7C15) & MASK64
    z = state["rng_state"]
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    return (z ^ (z >> 31)) & MASK64


def rng_unit(state) -> float:
    return (rng_next(state) % 1_000_000) / 1_000_000.0


# ---------------------------------------------------------------------------
# rule construction
# ---------------------------------------------------------------------------

MAP_PATHS = {
    "ashgate": [
        (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2), (5, 3), (5, 4), (5, 5),
        (6, 5), (7, 5), (8, 5), (8, 4), (8, 3), (8, 2), (9, 2), (10, 2), (11, 2),
        (11, 3), (11, 4), (11, 5), (11, 6), (12, 6), (13, 6), (14, 6), (15, 6),
    ],
    "causeway": [
        (0, 7), (1, 7), (2, 7), (3, 7), (3, 6), (3, 5), (3, 4), (3, 3), (3, 2),
        (4, 2), (5, 2), (6, 2), (6, 3), (6, 4), (6, 5), (6, 6), (7, 6), (8, 6),
        (9, 6), (9, 5), (9, 4), (9, 3), (9, 2), (9, 1), (10, 1), (11, 1), (12, 1),
        (13, 1), (14, 1), (15, 1),
    ],
    "longnight": [
        (0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 1), (4, 2), (4, 3), (4, 4),
        (3, 4), (2, 4), (1, 4), (0, 4), (0, 5), (0, 6), (1, 6), (2, 6), (3, 6),
        (4, 6), (5, 6), (6, 6), (7, 6), (8, 6), (8, 5), (8, 4), (8, 3), (8, 2),
        (8, 1), (8, 0), (9, 0), (10, 0), (11, 0), (12, 0), (12, 1), (12, 2),
        (12, 3), (12, 4), (12, 5), (12, 6), (13, 6), (14, 6), (15, 6),
    ],
}

# A wave is a list of (enemy type, count, spawn interval in ticks, delay ticks).
WAVE_GROUPS = {
    "ashgate": [
        [("crawler", 5, 8, 0)],
        [("crawler", 6, 7, 0), ("runner", 2, 6, 20)],
        [("runner", 5, 6, 0), ("crawler", 4, 8, 18)],
        [("crawler", 5, 7, 0), ("wisp", 3, 9, 25)],
        [("brute", 2, 12, 0), ("crawler", 5, 7, 20)],
        [("runner", 6, 5, 0), ("wisp", 4, 8, 22)],
        [("splitter", 3, 10, 0), ("crawler", 6, 6, 28)],
        [("brute", 3, 10, 0), ("wisp", 4, 8, 20), ("runner", 4, 6, 40)],
        [("splitter", 4, 9, 0), ("runner", 6, 5, 30)],
        [("brute", 4, 9, 0), ("wisp", 5, 7, 24), ("crawler", 6, 6, 46)],
        [("splitter", 5, 8, 0), ("brute", 3, 10, 26), ("runner", 6, 5, 48)],
        [("colossus", 1, 1, 0), ("crawler", 6, 7, 20), ("wisp", 4, 8, 50)],
    ],
    "causeway": [
        [("crawler", 6, 7, 0), ("runner", 2, 6, 22)],
        [("crawler", 7, 7, 0), ("runner", 3, 6, 24)],
        [("runner", 6, 4, 0), ("crawler", 5, 7, 20)],
        [("crawler", 6, 6, 0), ("wisp", 4, 8, 24)],
        [("brute", 3, 10, 0), ("crawler", 6, 6, 22)],
        [("runner", 7, 4, 0), ("wisp", 5, 7, 22)],
        [("splitter", 4, 9, 0), ("crawler", 7, 5, 26)],
        [("brute", 4, 9, 0), ("wisp", 5, 7, 20), ("runner", 5, 5, 42)],
        [("splitter", 5, 8, 0), ("runner", 7, 4, 28)],
        [("brute", 5, 8, 0), ("wisp", 6, 6, 22), ("crawler", 7, 5, 44)],
        [("splitter", 6, 7, 0), ("brute", 4, 9, 24), ("runner", 7, 4, 46)],
        [("colossus", 1, 1, 0), ("crawler", 8, 6, 18), ("wisp", 5, 7, 46)],
    ],
    "longnight": [
        [("crawler", 6, 7, 0), ("runner", 2, 6, 22)],
        [("crawler", 8, 6, 0), ("runner", 4, 5, 22)],
        [("runner", 7, 4, 0), ("crawler", 6, 7, 18)],
        [("crawler", 7, 6, 0), ("wisp", 5, 7, 22)],
        [("brute", 3, 10, 0), ("crawler", 7, 5, 20)],
        [("runner", 8, 4, 0), ("wisp", 6, 6, 22)],
        [("splitter", 5, 8, 0), ("crawler", 8, 5, 24)],
        [("brute", 5, 8, 0), ("wisp", 6, 6, 18), ("runner", 6, 5, 40)],
        [("splitter", 6, 7, 0), ("runner", 8, 4, 26)],
        [("brute", 6, 7, 0), ("wisp", 7, 5, 20), ("crawler", 8, 5, 42)],
        [("splitter", 7, 6, 0), ("brute", 5, 8, 22), ("runner", 8, 4, 44)],
        [("colossus", 1, 1, 0), ("crawler", 10, 5, 16), ("wisp", 6, 6, 44), ("brute", 2, 10, 60)],
    ],
}

TOWERS = {
    "arc": {
        "name": "Arc Coil", "tag": "A", "color": [92, 214, 255],
        "blurb": "Fast single-target lightning. Hits ground and air.",
        "cost": 55, "upgrade_costs": [50, 85],
        "damage": [7, 12, 19], "interval_ticks": [5, 4, 3],
        "range": [2.6, 2.9, 3.2], "targets": "both",
        "armor_pierce": False, "splash": [0.0, 0.0, 0.0],
        "slow": [0.0, 0.0, 0.0], "aura": False,
    },
    "frost": {
        "name": "Frost Spire", "tag": "F", "color": [132, 196, 255],
        "blurb": "Low damage, slows the target. Hits ground and air.",
        "cost": 75, "upgrade_costs": [65, 105],
        "damage": [3, 5, 8], "interval_ticks": [8, 7, 6],
        "range": [2.2, 2.4, 2.6], "targets": "both",
        "armor_pierce": False, "splash": [0.0, 0.0, 0.0],
        "slow": [0.25, 0.35, 0.45], "aura": False,
        "slow_duration_ticks": 15,
    },
    "mortar": {
        "name": "Mortar", "tag": "M", "color": [255, 168, 92],
        "blurb": "Slow splash shells. Ground only.",
        "cost": 105, "upgrade_costs": [95, 155],
        "damage": [28, 46, 74], "interval_ticks": [16, 15, 14],
        "range": [4.2, 4.5, 4.8], "targets": "ground",
        "armor_pierce": False, "splash": [1.1, 1.25, 1.4],
        "slow": [0.0, 0.0, 0.0], "aura": False,
    },
    "rail": {
        "name": "Rail Lance", "tag": "R", "color": [196, 140, 255],
        "blurb": "Long range, high damage, ignores armor. Hits ground and air.",
        "cost": 130, "upgrade_costs": [120, 195],
        "damage": [45, 78, 130], "interval_ticks": [20, 18, 16],
        "range": [5.0, 5.4, 5.8], "targets": "both",
        "armor_pierce": True, "splash": [0.0, 0.0, 0.0],
        "slow": [0.0, 0.0, 0.0], "aura": False,
    },
    "vent": {
        "name": "Cinder Vent", "tag": "V", "color": [255, 104, 96],
        "blurb": "Short aura that burns every ground enemy in range.",
        "cost": 85, "upgrade_costs": [75, 125],
        "damage": [2, 3, 5], "interval_ticks": [1, 1, 1],
        "range": [1.9, 2.1, 2.3], "targets": "ground",
        "armor_pierce": False, "splash": [0.0, 0.0, 0.0],
        "slow": [0.0, 0.0, 0.0], "aura": True,
    },
}

ENEMIES = {
    "crawler": {
        "name": "Crawler", "hp": 32, "speed": 1.45, "armor": 0, "air": False,
        "leak": 1, "gold": 3, "score": 1, "slow_resist": 0.0, "color": [138, 222, 126],
    },
    "runner": {
        "name": "Runner", "hp": 22, "speed": 2.35, "armor": 0, "air": False,
        "leak": 1, "gold": 3, "score": 1, "slow_resist": 0.0, "color": [255, 226, 104],
    },
    "brute": {
        "name": "Brute", "hp": 145, "speed": 0.95, "armor": 3, "air": False,
        "leak": 2, "gold": 8, "score": 3, "slow_resist": 0.0, "color": [242, 118, 118],
    },
    "wisp": {
        "name": "Wisp", "hp": 42, "speed": 1.70, "armor": 0, "air": True,
        "leak": 1, "gold": 5, "score": 2, "slow_resist": 0.0, "color": [132, 240, 232],
    },
    "splitter": {
        "name": "Splitter", "hp": 78, "speed": 1.15, "armor": 1, "air": False,
        "leak": 1, "gold": 6, "score": 2, "slow_resist": 0.0, "color": [206, 148, 255],
        "split_into": "shard", "split_count": 2,
    },
    "shard": {
        "name": "Shard", "hp": 18, "speed": 2.00, "armor": 0, "air": False,
        "leak": 1, "gold": 2, "score": 1, "slow_resist": 0.0, "color": [255, 168, 220],
    },
    "colossus": {
        "name": "Colossus", "hp": 1100, "speed": 0.52, "armor": 4, "air": False,
        "leak": 10, "gold": 80, "score": 20, "slow_resist": 0.5,
        "color": [255, 146, 64], "enrage_at": 0.5, "enrage_speed": 1.3,
    },
}

DIFFICULTIES = {
    "normal": {"hp_mult": 1.00, "speed_mult": 1.00, "start_gold": 240, "lives": 20},
    "hard": {"hp_mult": 1.35, "speed_mult": 1.10, "start_gold": 200, "lives": 12},
    "nightmare": {"hp_mult": 1.75, "speed_mult": 1.20, "start_gold": 160, "lives": 8},
}

MAP_META = {
    "ashgate": {"title": "Ashgate Pass", "hp_mult": 1.00, "speed_mult": 1.00,
                "blurb": "A short S-bend; the classic first stand."},
    "causeway": {"title": "Drowned Causeway", "hp_mult": 1.12, "speed_mult": 1.02,
                 "blurb": "Switchbacks over black water; tighter build space."},
    "longnight": {"title": "The Long Night", "hp_mult": 1.25, "speed_mult": 1.05,
                  "blurb": "A long serpentine road and the hardest final wave."},
}


def _expand_wave(groups):
    items = []
    for (etype, count, interval, delay) in groups:
        for i in range(count):
            items.append((delay + i * interval, etype))
    items.sort(key=lambda pair: pair[0])  # stable: equal ticks keep group order
    return [{"tick": pair[0], "type": pair[1]} for pair in items]


def _make_rules(version: str, bugs: bool):
    maps = {}
    for map_id, path in MAP_PATHS.items():
        meta = MAP_META[map_id]
        waves = [_expand_wave(groups) for groups in WAVE_GROUPS[map_id]]
        maps[map_id] = {
            "title": meta["title"],
            "blurb": meta["blurb"],
            "hp_mult": meta["hp_mult"],
            "speed_mult": meta["speed_mult"],
            "path": [list(cell) for cell in path],
            "waves": waves,
        }
    return {
        "schema": "cinderlight.rules/1",
        "version": version,
        "game": {
            "id": "cinderlight",
            "title": "Cinderlight",
            "genre": "singleplayer_tower_defense",
            "mode": "single_player",
            "difficulty_label": "hard",
        },
        "tick_rate_hz": 10,
        "frame_every_n_ticks": 1,
        "canvas": {"width": 1024, "height": 576},
        "grid": {"width": 16, "height": 9, "cell": 48, "origin_x": 20, "origin_y": 78},
        "difficulty": copy.deepcopy(DIFFICULTIES),
        "economy": {
            "first_prep_ticks": 30,
            "prep_ticks": 30,
            "early_bonus_divisor": 4,
            "wave_hp_growth": 0.045,
            "wave_speed_growth": 0.012,
            "wave_clear_base": 30,
            "wave_clear_per_wave": 6,
            "max_towers": 40,
            "sell_refund_pct": 60,
            "jitter": {"hp": 0.08, "speed": 0.04},
            "strike": {"damage": 130, "radius": 1.6, "cooldown_ticks": 200},
        },
        "towers": copy.deepcopy(TOWERS),
        "enemies": copy.deepcopy(ENEMIES),
        "maps": maps,
        "bugs": {
            "slow_stacks_additive": bool(bugs),
            "splash_ignores_armor": bool(bugs),
        },
    }


# v0.1.0 baseline: two known defects are active in this rule snapshot
# (slow effects stack additively; mortar splash ignores armor).  They are kept
# as rules data so a later version can replay and audit this baseline.
RULESETS = {
    "0.1.0": _make_rules("0.1.0", True),
}
LEGACY_RULES = {}


def rules_for(version: str):
    if version in RULESETS:
        return RULESETS[version]
    if version in LEGACY_RULES:
        return LEGACY_RULES[version]
    raise KeyError("unknown rules version: %s" % (version,))


# ---------------------------------------------------------------------------
# maps and geometry
# ---------------------------------------------------------------------------


def path_cells(rules, map_id):
    return [tuple(cell) for cell in rules["maps"][map_id]["path"]]


def path_total_cells(rules, map_id) -> float:
    return float(len(rules["maps"][map_id]["path"]) - 1)


def path_cell_set(rules, map_id):
    return {tuple(cell) for cell in rules["maps"][map_id]["path"]}


def buildable_cells(rules, map_id):
    path = path_cell_set(rules, map_id)
    grid = rules["grid"]
    out = []
    for y in range(grid["height"]):
        for x in range(grid["width"]):
            if (x, y) not in path:
                out.append((x, y))
    return out


def sample_path(rules, map_id, step=0.25):
    """Centres of the path sampled every ``step`` cells, in cell units."""
    path = path_cells(rules, map_id)
    total = float(len(path) - 1)
    points = []
    n = int(round(total / step))
    for i in range(n + 1):
        progress = min(total, i * step)
        px, py = enemy_position(rules, map_id, progress)
        points.append((px, py))
    return points


def enemy_position(rules, map_id, progress):
    """Enemy centre in cell units (x+0.5, y+0.5 interpolated along the path)."""
    path = path_cells(rules, map_id)
    total = len(path) - 1
    if progress <= 0:
        return (path[0][0] + 0.5, path[0][1] + 0.5)
    if progress >= total:
        return (path[-1][0] + 0.5, path[-1][1] + 0.5)
    i = int(progress)
    frac = progress - i
    ax, ay = path[i]
    bx, by = path[i + 1]
    return (ax + 0.5 + (bx - ax) * frac, ay + 0.5 + (by - ay) * frac)


def tile_center(x, y):
    return (x + 0.5, y + 0.5)


def distance(a, b) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return (dx * dx + dy * dy) ** 0.5


# ---------------------------------------------------------------------------
# state lifecycle
# ---------------------------------------------------------------------------


def initial_state(rules, map_id, difficulty, seed):
    if map_id not in rules["maps"]:
        raise KeyError("unknown map: %s" % (map_id,))
    if difficulty not in rules["difficulty"]:
        raise KeyError("unknown difficulty: %s" % (difficulty,))
    diff = rules["difficulty"][difficulty]
    return {
        "tick": 0,
        "map_id": map_id,
        "difficulty": difficulty,
        "seed": int(seed),
        "rng_state": int(seed) & MASK64,
        "phase": "prep",
        "wave": 0,
        "wave_tick": 0,
        "prep_remaining_ticks": int(rules["economy"]["first_prep_ticks"]),
        "spawn_index": 0,
        "gold": int(diff["start_gold"]),
        "lives": int(diff["lives"]),
        "score": 0,
        "kills": 0,
        "towers": [],
        "enemies": [],
        "next_tower_id": 1,
        "next_enemy_id": 1,
        "strike_ready_tick": 0,
        "finished": False,
        "end_reason": None,
    }


def waves_total(rules, map_id) -> int:
    return len(rules["maps"][map_id]["waves"])


def tower_at(state, x, y):
    for tower in state["towers"]:
        if tower["x"] == x and tower["y"] == y:
            return tower
    return None


def tower_stats(rules, tower):
    return rules["towers"][tower["type"]]


def max_level(rules, ttype) -> int:
    return len(rules["towers"][ttype]["damage"])


def effective_slow(enemy, tick) -> float:
    if enemy["slow_until"] > tick:
        return enemy["slow_pct"]
    return 0.0


# ---------------------------------------------------------------------------
# events and small helpers
# ---------------------------------------------------------------------------


def _event(events, tick, kind, **fields):
    row = {"tick": tick, "type": kind}
    row.update(fields)
    events.append(row)
    return row


def _reject(events, tick, cmd, reason):
    _event(events, tick, "command_rejected", cmd=str(cmd), reason=reason)


def _enemy_target_priority(enemy):
    return enemy["progress"]


def _select_target(state, rules, tower, tstats, level):
    rng_cells = tstats["range"][level]
    origin = tile_center(tower["x"], tower["y"])
    best = None
    best_progress = -1.0
    for enemy in state["enemies"]:
        if enemy["hp"] <= 0:
            continue
        edef = rules["enemies"][enemy["type"]]
        if tstats["targets"] == "ground" and edef["air"]:
            continue
        pos = enemy_position(rules, state["map_id"], enemy["progress"])
        if distance(origin, pos) > rng_cells + 1e-9:
            continue
        progress = _enemy_target_priority(enemy)
        if progress > best_progress + 1e-12:
            best = enemy
            best_progress = progress
        elif abs(progress - best_progress) <= 1e-12 and best is not None and enemy["id"] < best["id"]:
            best = enemy
    return best


def _apply_damage(rules, enemy, raw_damage, *, armor_pierce=False, splash_mode=False):
    edef = rules["enemies"][enemy["type"]]
    armor = edef["armor"]
    if armor_pierce:
        damage = raw_damage
        armored = False
    elif splash_mode and rules["bugs"]["splash_ignores_armor"]:
        damage = raw_damage
        armored = False
    else:
        damage = max(1, raw_damage - armor)
        armored = armor > 0
    enemy["hp"] = max(0, enemy["hp"] - damage)
    return damage, armored


def _spawn(state, rules, etype, events, progress=0.0):
    edef = rules["enemies"][etype]
    diff = rules["difficulty"][state["difficulty"]]
    mapdef = rules["maps"][state["map_id"]]
    econ = rules["economy"]
    wave = max(1, state["wave"])
    jitter = econ["jitter"]
    hp_roll = (rng_unit(state) * 2.0 - 1.0) * jitter["hp"]
    sp_roll = (rng_unit(state) * 2.0 - 1.0) * jitter["speed"]
    hp = int(round(
        edef["hp"] * diff["hp_mult"] * mapdef["hp_mult"]
        * (1.0 + econ["wave_hp_growth"] * (wave - 1)) * (1.0 + hp_roll)
    ))
    hp = max(1, hp)
    speed = round(
        edef["speed"] * diff["speed_mult"] * mapdef["speed_mult"]
        * (1.0 + econ["wave_speed_growth"] * (wave - 1)) * (1.0 + sp_roll),
        6,
    )
    enemy = {
        "id": state["next_enemy_id"],
        "type": etype,
        "hp": hp,
        "max_hp": hp,
        "progress": round(float(progress), 6),
        "speed": speed,
        "slow_pct": 0.0,
        "slow_until": 0,
        "enraged": False,
    }
    state["next_enemy_id"] += 1
    state["enemies"].append(enemy)
    _event(events, state["tick"], "spawn", enemy=enemy["id"], etype=etype,
           wave=wave, hp=hp, speed=speed)
    return enemy


def _reap(state, rules, events, source):
    """Remove dead enemies, pay rewards and split splitter corpses."""
    tick = state["tick"]
    changed = True
    while changed:
        changed = False
        for enemy in list(state["enemies"]):
            if enemy["hp"] > 0:
                continue
            state["enemies"].remove(enemy)
            edef = rules["enemies"][enemy["type"]]
            state["gold"] += int(edef["gold"])
            state["score"] += int(edef["score"])
            state["kills"] += 1
            _event(events, tick, "kill", enemy=enemy["id"], etype=enemy["type"],
                   wave=state["wave"], progress=round(enemy["progress"], 4),
                   gold=int(edef["gold"]), score=int(edef["score"]), source=source)
            if edef.get("split_into"):
                child_type = edef["split_into"]
                child_ids = []
                for _ in range(int(edef.get("split_count", 2))):
                    child = _spawn(state, rules, child_type, events,
                                   progress=enemy["progress"])
                    child_ids.append(child["id"])
                _event(events, tick, "split", parent=enemy["id"],
                       etype=child_type, children=child_ids)
            changed = True


def _start_wave(state, rules, events):
    state["wave"] += 1
    state["phase"] = "wave"
    state["wave_tick"] = 0
    state["spawn_index"] = 0
    state["prep_remaining_ticks"] = 0
    plan = rules["maps"][state["map_id"]]["waves"][state["wave"] - 1]
    _event(events, state["tick"], "wave_start", wave=state["wave"],
           planned=len(plan))


def _finish(state, rules, events, outcome):
    state["phase"] = outcome
    state["finished"] = True
    state["end_reason"] = outcome
    _event(events, state["tick"], outcome, wave=state["wave"],
           lives=state["lives"], gold=state["gold"], score=state["score"],
           kills=state["kills"])


def _wave_clear(state, rules, events):
    econ = rules["economy"]
    bonus = int(econ["wave_clear_base"] + econ["wave_clear_per_wave"] * state["wave"])
    state["gold"] += bonus
    total = waves_total(rules, state["map_id"])
    _event(events, state["tick"], "wave_clear", wave=state["wave"], bonus=bonus,
           gold=state["gold"], score=state["score"], kills=state["kills"])
    if state["wave"] >= total:
        _finish(state, rules, events, "victory")
    else:
        state["phase"] = "prep"
        state["prep_remaining_ticks"] = int(econ["prep_ticks"])


def _apply_strike(state, rules, events, cmd, tick):
    x, y = cmd.get("x"), cmd.get("y")
    grid = rules["grid"]
    if not isinstance(x, int) or not isinstance(y, int):
        _reject(events, tick, "strike", "bad_coordinates")
        return
    if not (0 <= x < grid["width"] and 0 <= y < grid["height"]):
        _reject(events, tick, "strike", "out_of_bounds")
        return
    if tick < state["strike_ready_tick"]:
        _reject(events, tick, "strike", "cooldown")
        return
    strike = rules["economy"]["strike"]
    state["strike_ready_tick"] = tick + int(strike["cooldown_ticks"])
    center = tile_center(x, y)
    hits = []
    for enemy in state["enemies"]:
        pos = enemy_position(rules, state["map_id"], enemy["progress"])
        if distance(center, pos) <= strike["radius"] + 1e-9:
            enemy["hp"] = max(0, enemy["hp"] - int(strike["damage"]))
            hits.append({"enemy": enemy["id"], "damage": int(strike["damage"])})
    _event(events, tick, "strike", x=x, y=y, hits=hits, ready_at=state["strike_ready_tick"])
    _reap(state, rules, events, "strike")


def _apply_command(state, rules, cmd, events):
    tick = state["tick"]
    if state["finished"]:
        _reject(events, tick, "command", "finished")
        return
    if not isinstance(cmd, dict) or not isinstance(cmd.get("cmd"), str):
        _reject(events, tick, "command", "malformed")
        return
    kind = cmd["cmd"]
    if kind == "build":
        ttype = cmd.get("tower")
        x, y = cmd.get("x"), cmd.get("y")
        grid = rules["grid"]
        if ttype not in rules["towers"]:
            _reject(events, tick, kind, "unknown_tower")
            return
        if not isinstance(x, int) or not isinstance(y, int):
            _reject(events, tick, kind, "bad_coordinates")
            return
        if not (0 <= x < grid["width"] and 0 <= y < grid["height"]):
            _reject(events, tick, kind, "out_of_bounds")
            return
        if (x, y) in path_cell_set(rules, state["map_id"]):
            _reject(events, tick, kind, "on_path")
            return
        if tower_at(state, x, y) is not None:
            _reject(events, tick, kind, "occupied")
            return
        if len(state["towers"]) >= int(rules["economy"]["max_towers"]):
            _reject(events, tick, kind, "tower_limit")
            return
        cost = int(rules["towers"][ttype]["cost"])
        if state["gold"] < cost:
            _reject(events, tick, kind, "insufficient_gold")
            return
        state["gold"] -= cost
        tower = {
            "id": state["next_tower_id"],
            "type": ttype,
            "x": x,
            "y": y,
            "level": 0,
            "cooldown": 0,
            "invested": cost,
            "last_shot_tick": -1000,
            "last_target_id": None,
        }
        state["next_tower_id"] += 1
        state["towers"].append(tower)
        _event(events, tick, "build", tower=tower["id"], ttype=ttype, x=x, y=y,
               cost=cost, gold=state["gold"])
        return
    if kind == "upgrade":
        x, y = cmd.get("x"), cmd.get("y")
        tower = tower_at(state, x, y) if isinstance(x, int) and isinstance(y, int) else None
        if tower is None:
            _reject(events, tick, kind, "no_tower")
            return
        tdef = rules["towers"][tower["type"]]
        if tower["level"] + 1 >= len(tdef["damage"]):
            _reject(events, tick, kind, "max_level")
            return
        cost = int(tdef["upgrade_costs"][tower["level"]])
        if state["gold"] < cost:
            _reject(events, tick, kind, "insufficient_gold")
            return
        state["gold"] -= cost
        tower["level"] += 1
        tower["invested"] += cost
        _event(events, tick, "upgrade", tower=tower["id"], ttype=tower["type"],
               x=x, y=y, level=tower["level"] + 1, cost=cost, gold=state["gold"])
        return
    if kind == "sell":
        x, y = cmd.get("x"), cmd.get("y")
        tower = tower_at(state, x, y) if isinstance(x, int) and isinstance(y, int) else None
        if tower is None:
            _reject(events, tick, kind, "no_tower")
            return
        state["towers"].remove(tower)
        refund = int(tower["invested"] * int(rules["economy"]["sell_refund_pct"]) / 100)
        state["gold"] += refund
        _event(events, tick, "sell", tower=tower["id"], ttype=tower["type"],
               x=x, y=y, refund=refund, gold=state["gold"])
        return
    if kind == "strike":
        _apply_strike(state, rules, events, cmd, tick)
        return
    if kind == "next":
        if state["phase"] != "prep":
            _reject(events, tick, kind, "not_in_prep")
            return
        divisor = int(rules["economy"]["early_bonus_divisor"])
        bonus = int(state["prep_remaining_ticks"] // divisor)
        state["gold"] += bonus
        _event(events, tick, "next_wave", wave=state["wave"] + 1, bonus=bonus,
               gold=state["gold"])
        _start_wave(state, rules, events)
        return
    _reject(events, tick, kind, "unknown_command")


# ---------------------------------------------------------------------------
# the single state transition
# ---------------------------------------------------------------------------


def _advance_wave(state, rules, events):
    tick = state["tick"]
    map_id = state["map_id"]
    state["wave_tick"] += 1
    wave_tick = state["wave_tick"]
    plan = rules["maps"][map_id]["waves"][state["wave"] - 1]
    while state["spawn_index"] < len(plan) and plan[state["spawn_index"]]["tick"] < wave_tick:
        _spawn(state, rules, plan[state["spawn_index"]]["type"], events)
        state["spawn_index"] += 1

    dt = 1.0 / float(rules["tick_rate_hz"])
    total = path_total_cells(rules, map_id)

    # Move enemies, clear expired slows and resolve leaks.
    for enemy in state["enemies"]:
        if enemy["slow_until"] <= tick:
            enemy["slow_pct"] = 0.0
        edef = rules["enemies"][enemy["type"]]
        slow = enemy["slow_pct"] if enemy["slow_until"] > tick else 0.0
        factor = 1.0 - slow * (1.0 - float(edef.get("slow_resist", 0.0)))
        factor = max(0.05, factor)
        enemy["progress"] = round(enemy["progress"] + enemy["speed"] * factor * dt, 6)

    leaked = [e for e in state["enemies"] if e["progress"] >= total]
    for enemy in leaked:
        state["enemies"].remove(enemy)
        edef = rules["enemies"][enemy["type"]]
        damage = int(edef["leak"])
        state["lives"] = max(0, state["lives"] - damage)
        _event(events, tick, "leak", enemy=enemy["id"], etype=enemy["type"],
               wave=state["wave"], damage=damage, lives=state["lives"])
    if state["lives"] <= 0:
        _finish(state, rules, events, "defeat")
        return

    # Tower attacks.
    for tower in state["towers"]:
        tdef = rules["towers"][tower["type"]]
        level = tower["level"]
        if tower["cooldown"] > 0:
            tower["cooldown"] -= 1
        if tower["cooldown"] > 0:
            continue
        if tdef.get("aura"):
            origin = tile_center(tower["x"], tower["y"])
            rng_cells = tdef["range"][level]
            hit_any = False
            for enemy in list(state["enemies"]):
                edef = rules["enemies"][enemy["type"]]
                if tdef["targets"] == "ground" and edef["air"]:
                    continue
                pos = enemy_position(rules, map_id, enemy["progress"])
                if distance(origin, pos) <= rng_cells + 1e-9:
                    _apply_damage(rules, enemy, int(tdef["damage"][level]),
                                  armor_pierce=bool(tdef["armor_pierce"]))
                    hit_any = True
            if hit_any:
                tower["cooldown"] = int(tdef["interval_ticks"][level])
                tower["last_shot_tick"] = tick
                _reap(state, rules, events, "tower:%d" % (tower["id"],))
            continue

        target = _select_target(state, rules, tower, tdef, level)
        if target is None:
            continue
        tower["cooldown"] = int(tdef["interval_ticks"][level])
        tower["last_shot_tick"] = tick
        tower["last_target_id"] = target["id"]
        splash_radius = float(tdef["splash"][level])
        if splash_radius > 0:
            target_pos = enemy_position(rules, map_id, target["progress"])
            hits = []
            for enemy in list(state["enemies"]):
                edef = rules["enemies"][enemy["type"]]
                if tdef["targets"] == "ground" and edef["air"]:
                    continue
                if edef["air"]:
                    continue
                pos = enemy_position(rules, map_id, enemy["progress"])
                if distance(target_pos, pos) > splash_radius + 1e-9:
                    continue
                damage, armored = _apply_damage(
                    rules, enemy, int(tdef["damage"][level]),
                    armor_pierce=bool(tdef["armor_pierce"]), splash_mode=True)
                hits.append({
                    "enemy": enemy["id"],
                    "armor": int(edef["armor"]),
                    "damage": int(damage),
                    "armored": bool(armored),
                })
            _event(events, tick, "splash", tower=tower["id"], target=target["id"],
                   x=round(target_pos[0], 3), y=round(target_pos[1], 3),
                   hits=hits)
            _reap(state, rules, events, "tower:%d" % (tower["id"],))
        else:
            _apply_damage(rules, target, int(tdef["damage"][level]),
                          armor_pierce=bool(tdef["armor_pierce"]))
            slow_base = float(tdef["slow"][level])
            if slow_base > 0 and target["hp"] > 0:
                edef = rules["enemies"][target["type"]]
                tick_now = tick
                before = target["slow_pct"] if target["slow_until"] > tick_now else 0.0
                applied = round(slow_base * (1.0 - float(edef.get("slow_resist", 0.0))), 4)
                if rules["bugs"]["slow_stacks_additive"]:
                    after = round(min(0.85, before + applied), 4)
                else:
                    after = round(max(before, applied), 4)
                target["slow_pct"] = after
                target["slow_until"] = tick_now + int(tdef.get("slow_duration_ticks", 15))
                _event(events, tick, "slow", enemy=target["id"], tower=tower["id"],
                       applied=applied, before=round(before, 4), after=after,
                       until=target["slow_until"])
            _reap(state, rules, events, "tower:%d" % (tower["id"],))

    # Enrage checks happen after all damage of this tick.
    for enemy in state["enemies"]:
        edef = rules["enemies"][enemy["type"]]
        if "enrage_at" not in edef or enemy["enraged"]:
            continue
        if enemy["hp"] <= enemy["max_hp"] * float(edef["enrage_at"]):
            enemy["enraged"] = True
            enemy["speed"] = round(enemy["speed"] * float(edef["enrage_speed"]), 6)
            _event(events, tick, "boss_enrage", enemy=enemy["id"], etype=enemy["type"],
                   speed=enemy["speed"])

    # Wave clear?
    if state["spawn_index"] >= len(plan) and not state["enemies"]:
        _wave_clear(state, rules, events)


def step(state, inputs, rules):
    """Advance exactly one tick.  Returns (new_state, events); never mutates input."""
    if state.get("finished"):
        return copy.deepcopy(state), []
    s = copy.deepcopy(state)
    events = []
    s["tick"] += 1
    tick = s["tick"]

    cmds = (inputs or {}).get("commands") or []
    if not isinstance(cmds, list):
        _reject(events, tick, "inputs", "commands_not_list")
        cmds = []
    for cmd in cmds:
        _apply_command(s, rules, cmd, events)

    if s.get("finished"):
        return s, events

    if s["phase"] == "prep":
        if s["prep_remaining_ticks"] > 0:
            s["prep_remaining_ticks"] -= 1
        if s["prep_remaining_ticks"] <= 0:
            _start_wave(s, rules, events)

    if s["phase"] == "wave":
        _advance_wave(s, rules, events)

    return s, events


# ---------------------------------------------------------------------------
# summaries
# ---------------------------------------------------------------------------


def result_summary(state, rules):
    return {
        "outcome": state.get("end_reason"),
        "finished": bool(state.get("finished")),
        "map_id": state.get("map_id"),
        "map_title": rules["maps"][state["map_id"]]["title"],
        "difficulty": state.get("difficulty"),
        "wave": state.get("wave"),
        "waves_total": waves_total(rules, state["map_id"]),
        "lives": state.get("lives"),
        "gold": state.get("gold"),
        "score": state.get("score"),
        "kills": state.get("kills"),
    }


def commands_text(commands) -> str:
    parts = []
    for cmd in commands or []:
        kind = cmd.get("cmd") if isinstance(cmd, dict) else None
        if kind == "build":
            parts.append("B:%s@%s,%s" % (cmd.get("tower"), cmd.get("x"), cmd.get("y")))
        elif kind == "upgrade":
            parts.append("U@%s,%s" % (cmd.get("x"), cmd.get("y")))
        elif kind == "sell":
            parts.append("S@%s,%s" % (cmd.get("x"), cmd.get("y")))
        elif kind == "strike":
            parts.append("K@%s,%s" % (cmd.get("x"), cmd.get("y")))
        elif kind == "next":
            parts.append("N")
        else:
            parts.append("?%s" % (kind,))
    return ";".join(parts) if parts else "-"
