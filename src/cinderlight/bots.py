"""Deterministic automated player for Cinderlight.

The bot is a pure, deterministic decision function of (state, rules).  It is
not a search of future states and it does not call the renderer: it spends gold
on a marginal-coverage build order, upgrades the cheapest available tower, uses
the Cinderfall strike on the boss or on dense enemy clusters, and calls the
next wave immediately after the build phase.  The same function is used for
every delivered trajectory, so an audit can regenerate the command stream from
the recorded state tick by tick.
"""

from __future__ import annotations

from .sim import (
    buildable_cells,
    distance,
    enemy_position,
    sample_path,
    tile_center,
)

BOT_NAME = "CinderBot/1"
STRATEGY = "greedy-cover"
BUILD_ORDER = ("arc", "frost", "mortar", "rail", "vent")
EXTRA_CAPS = {"arc": 10, "frost": 5, "vent": 4, "mortar": 6, "rail": 5}
MAX_ACTIONS_PER_TICK = 4

_COVERAGE_CACHE = {}


def desired_counts(rules, wave: int):
    wave = max(1, wave)
    return {
        "arc": 3 + wave // 3,
        "frost": 1 + wave // 5,
        "mortar": wave // 3,
        "rail": wave // 6,
        "vent": wave // 5,
    }


def _coverage(rules, map_id, ttype, level):
    """Map cell -> tuple of path-sample indices inside the tower's range."""
    key = (rules["version"], map_id, ttype, level)
    cached = _COVERAGE_CACHE.get(key)
    if cached is not None:
        return cached
    points = sample_path(rules, map_id, 0.25)
    reach = float(rules["towers"][ttype]["range"][level])
    table = {}
    for (x, y) in buildable_cells(rules, map_id):
        center = tile_center(x, y)
        table[(x, y)] = tuple(
            index for index, point in enumerate(points)
            if distance(center, point) <= reach + 1e-9
        )
    _COVERAGE_CACHE[key] = table
    return table


def _covered_indices(rules, state):
    covered = set()
    for tower in state["towers"]:
        table = _coverage(rules, state["map_id"], tower["type"], tower["level"])
        covered.update(table.get((tower["x"], tower["y"]), ()))
    return covered


def _choose_cell(rules, state, ttype, occupied, covered):
    table = _coverage(rules, state["map_id"], ttype, 0)
    best = None
    best_key = None
    for cell, indices in table.items():
        if cell in occupied:
            continue
        marginal = len(set(indices) - covered)
        # Marginal coverage first, then absolute coverage; fixed tie-break.
        key = (marginal, len(indices), -cell[1], -cell[0])
        if best_key is None or key > best_key:
            best_key = key
            best = cell
    return best


def _strike_target(state, rules):
    if state["tick"] < state["strike_ready_tick"]:
        return None
    enemies = [e for e in state["enemies"] if e["hp"] > 0]
    if not enemies:
        return None
    strike = rules["economy"]["strike"]
    radius = float(strike["radius"])
    for enemy in enemies:
        if enemy["type"] == "colossus":
            pos = enemy_position(rules, state["map_id"], enemy["progress"])
            return (int(pos[0]), int(pos[1]))
    grid = rules["grid"]
    positions = [
        (enemy, enemy_position(rules, state["map_id"], enemy["progress"]))
        for enemy in enemies
    ]
    best = None
    best_count = 0
    for y in range(grid["height"]):
        for x in range(grid["width"]):
            center = tile_center(x, y)
            count = 0
            for _enemy, pos in positions:
                if distance(center, pos) <= radius + 1e-9:
                    count += 1
            if count > best_count:
                best_count = count
                best = (x, y)
    if best_count >= 6:
        return best
    return None


def commands(state, rules):
    """Return the command list the bot applies on the next tick."""
    if state["finished"]:
        return []
    out = []
    actions = 0
    gold = int(state["gold"])
    phase = state["phase"]
    wave = state["wave"] if phase == "wave" else state["wave"] + 1
    need = desired_counts(rules, wave)
    counts = {}
    levels = {}
    occupied = set()
    for tower in state["towers"]:
        counts[tower["type"]] = counts.get(tower["type"], 0) + 1
        levels[tower["id"]] = tower["level"]
        occupied.add((tower["x"], tower["y"]))
    covered = _covered_indices(rules, state)

    # 1) Build toward the per-wave composition.
    for ttype in BUILD_ORDER:
        cost = int(rules["towers"][ttype]["cost"])
        while actions < MAX_ACTIONS_PER_TICK and counts.get(ttype, 0) < need[ttype] and gold >= cost:
            cell = _choose_cell(rules, state, ttype, occupied, covered)
            if cell is None:
                break
            out.append({"cmd": "build", "tower": ttype, "x": cell[0], "y": cell[1]})
            gold -= cost
            counts[ttype] = counts.get(ttype, 0) + 1
            occupied.add(cell)
            covered.update(_coverage(rules, state["map_id"], ttype, 0).get(cell, ()))
            actions += 1

    # 2) Spend surplus on the cheapest upgrades once the composition is met.
    if all(counts.get(ttype, 0) >= need[ttype] for ttype in need):
        while actions < MAX_ACTIONS_PER_TICK:
            choice = None
            for tower in state["towers"]:
                tdef = rules["towers"][tower["type"]]
                level = levels[tower["id"]]
                if level + 1 >= len(tdef["damage"]):
                    continue
                cost = int(tdef["upgrade_costs"][level])
                if cost > gold:
                    continue
                key = (cost, BUILD_ORDER.index(tower["type"]), tower["id"])
                if choice is None or key < choice[0]:
                    choice = (key, tower, cost)
            if choice is None:
                break
            _key, tower, cost = choice
            out.append({"cmd": "upgrade", "x": tower["x"], "y": tower["y"]})
            gold -= cost
            levels[tower["id"]] += 1
            actions += 1

        # 3) A late-game surplus builds extra towers up to a small cap.
        if gold >= 300:
            for ttype in BUILD_ORDER:
                if actions >= MAX_ACTIONS_PER_TICK:
                    break
                cost = int(rules["towers"][ttype]["cost"])
                if counts.get(ttype, 0) >= EXTRA_CAPS[ttype] or gold < cost:
                    continue
                cell = _choose_cell(rules, state, ttype, occupied, covered)
                if cell is None:
                    continue
                out.append({"cmd": "build", "tower": ttype, "x": cell[0], "y": cell[1]})
                gold -= cost
                counts[ttype] = counts.get(ttype, 0) + 1
                occupied.add(cell)
                covered.update(_coverage(rules, state["map_id"], ttype, 0).get(cell, ()))
                actions += 1

    # 4) Cinderfall: boss first, otherwise a dense cluster.
    target = _strike_target(state, rules)
    if target is not None:
        out.append({"cmd": "strike", "x": target[0], "y": target[1]})

    # 5) Do not sit in the prep countdown; the early-call bonus is free gold.
    if phase == "prep":
        out.append({"cmd": "next"})

    return out
