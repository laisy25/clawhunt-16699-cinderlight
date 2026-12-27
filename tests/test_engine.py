"""Unit tests for Cinderlight rules, state transition, defects and audits."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from cinderlight import bots  # noqa: E402
from cinderlight.sim import (  # noqa: E402
    LEGACY_RULES,
    SIM_EVENT_TYPES,
    _apply_damage,
    buildable_cells,
    commands_text,
    initial_state,
    path_cells,
    rules_for,
    step,
    tower_at,
    waves_total,
)


def current_rules():
    return rules_for("0.2.0")


def legacy_rules():
    return LEGACY_RULES["0.1.0"]


def make_enemy(eid, etype, hp, progress, speed=0.0, max_hp=None, slow_pct=0.0,
               slow_until=0):
    return {
        "id": eid, "type": etype, "hp": hp, "max_hp": max_hp if max_hp is not None else hp,
        "progress": progress, "speed": speed, "slow_pct": slow_pct,
        "slow_until": slow_until, "enraged": False,
    }


def make_tower(tid, ttype, x, y, level=0):
    return {
        "id": tid, "type": ttype, "x": x, "y": y, "level": level, "cooldown": 0,
        "invested": 55, "last_shot_tick": -1000, "last_target_id": None,
    }


def wave_state(rules, towers=(), enemies=(), map_id="ashgate", difficulty="hard", seed=1):
    state = initial_state(rules, map_id, difficulty, seed)
    state["phase"] = "wave"
    state["wave"] = 1
    state["wave_tick"] = 1000
    state["spawn_index"] = len(rules["maps"][map_id]["waves"][0])
    state["prep_remaining_ticks"] = 0
    state["towers"] = [copy.deepcopy(t) for t in towers]
    state["enemies"] = [copy.deepcopy(e) for e in enemies]
    state["next_tower_id"] = max([t["id"] for t in towers], default=0) + 1
    state["next_enemy_id"] = max([e["id"] for e in enemies], default=0) + 1
    return state


def event_types(events):
    return [event["type"] for event in events]


class RulesTests(unittest.TestCase):
    def test_rule_snapshot_is_complete_and_consistent(self):
        for rules in (current_rules(), legacy_rules()):
            self.assertEqual(rules["tick_rate_hz"], 10)
            self.assertEqual(rules["frame_every_n_ticks"], 1)
            self.assertEqual(rules["canvas"], {"width": 1024, "height": 576})
            self.assertEqual(len(rules["maps"]), 3)
            self.assertEqual(set(rules["difficulty"]), {"normal", "hard", "nightmare"})
            for map_id, mapdef in rules["maps"].items():
                self.assertEqual(len(mapdef["waves"]), 12, map_id)
                path = [tuple(cell) for cell in mapdef["path"]]
                self.assertGreater(len(path), 20)
                self.assertEqual(len(path), len(set(path)), "duplicate path cell in " + map_id)
                for (ax, ay), (bx, by) in zip(path, path[1:]):
                    self.assertEqual(abs(ax - bx) + abs(ay - by), 1,
                                     "non-adjacent path step in " + map_id)
                for x, y in path:
                    self.assertTrue(0 <= x < 16 and 0 <= y < 9)
                for wave in mapdef["waves"]:
                    self.assertTrue(wave)
                    ticks = [spawn["tick"] for spawn in wave]
                    self.assertEqual(ticks, sorted(ticks))
                    for spawn in wave:
                        self.assertIn(spawn["type"], rules["enemies"])
                self.assertGreater(len(buildable_cells(rules, map_id)), 60)
            for ttype, tdef in rules["towers"].items():
                levels = len(tdef["damage"])
                self.assertEqual(levels, 3)
                self.assertEqual(len(tdef["range"]), levels)
                self.assertEqual(len(tdef["interval_ticks"]), levels)
                self.assertEqual(len(tdef["upgrade_costs"]), levels - 1)
                self.assertGreater(tdef["cost"], 0)
                self.assertGreater(tdef["range"][0], 0)
            tags = [tdef["tag"] for tdef in rules["towers"].values()]
            self.assertEqual(len(tags), len(set(tags)))
            for splitter in ("splitter",):
                self.assertIn(rules["enemies"][splitter]["split_into"], rules["enemies"])
            self.assertIn("colossus", rules["enemies"])
            self.assertTrue(rules["bugs"]["slow_stacks_additive"] == (rules["version"] == "0.1.0"))
            self.assertTrue(rules["bugs"]["splash_ignores_armor"] == (rules["version"] == "0.1.0"))

    def test_event_type_catalogue(self):
        for kind in ("build", "upgrade", "sell", "strike", "next_wave", "slow", "splash",
                     "kill", "leak", "split", "wave_clear", "victory", "defeat"):
            self.assertIn(kind, SIM_EVENT_TYPES)

    def test_initial_state_depends_on_difficulty_map_and_seed(self):
        rules = current_rules()
        hard = initial_state(rules, "ashgate", "hard", 101)
        self.assertEqual(hard["gold"], 200)
        self.assertEqual(hard["lives"], 12)
        self.assertEqual(hard["phase"], "prep")
        self.assertEqual(hard["wave"], 0)
        self.assertEqual(hard["prep_remaining_ticks"], 30)
        self.assertFalse(hard["finished"])
        self.assertEqual(hard["rng_state"], 101)
        self.assertNotEqual(initial_state(rules, "ashgate", "hard", 102)["rng_state"], 101)
        self.assertNotEqual(initial_state(rules, "causeway", "hard", 101)["map_id"], "ashgate")
        self.assertEqual(initial_state(rules, "ashgate", "normal", 1)["lives"], 20)
        self.assertEqual(initial_state(rules, "ashgate", "nightmare", 1)["gold"], 160)
        with self.assertRaises(KeyError):
            initial_state(rules, "nope", "hard", 1)
        with self.assertRaises(KeyError):
            initial_state(rules, "ashgate", "nope", 1)


class CommandTests(unittest.TestCase):
    def test_build_deducts_gold_and_emits_event(self):
        rules = current_rules()
        state = initial_state(rules, "ashgate", "hard", 1)
        state["gold"] = 500
        cell = buildable_cells(rules, "ashgate")[0]
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]}]}, rules)
        tower = tower_at(state, *cell)
        self.assertIsNotNone(tower)
        self.assertEqual(tower["type"], "arc")
        self.assertEqual(state["gold"], 445)
        self.assertEqual(state["next_tower_id"], 2)
        build_events = [e for e in events if e["type"] == "build"]
        self.assertEqual(len(build_events), 1)
        self.assertEqual(build_events[0]["tower"], 1)
        self.assertEqual(build_events[0]["cost"], 55)

    def test_build_command_rejections(self):
        rules = current_rules()
        path_cell = path_cells(rules, "ashgate")[0]
        cell = buildable_cells(rules, "ashgate")[0]

        state = initial_state(rules, "ashgate", "hard", 1)
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": path_cell[0], "y": path_cell[1]}]}, rules)
        self.assertEqual(events[-1]["reason"], "on_path")
        self.assertEqual(len([t for t in state["towers"]]), 0)

        state, _ = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]}]}, rules)
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]}]}, rules)
        self.assertEqual(events[-1]["reason"], "occupied")
        self.assertEqual(len(state["towers"]), 1)

        zero = initial_state(rules, "ashgate", "hard", 1)
        zero["gold"] = 0
        zero, events = step(zero, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]}]}, rules)
        self.assertEqual(events[-1]["reason"], "insufficient_gold")

        for command, expected in (
            ({"cmd": "build", "tower": "nope", "x": cell[0], "y": cell[1]}, "unknown_tower"),
            ({"cmd": "build", "tower": "arc", "x": -1, "y": 0}, "out_of_bounds"),
            ({"cmd": "build", "tower": "arc", "x": "0", "y": 0}, "bad_coordinates"),
            ({"cmd": "fly"}, "unknown_command"),
            (42, "malformed"),
        ):
            probe = initial_state(rules, "ashgate", "hard", 1)
            probe["gold"] = 500
            probe, events = step(probe, {"commands": [command]}, rules)
            self.assertEqual(events[-1]["type"], "command_rejected")
            self.assertEqual(events[-1]["reason"], expected, command)

        probe = initial_state(rules, "ashgate", "hard", 1)
        probe, events = step(probe, {"commands": "not-a-list"}, rules)
        self.assertEqual(events[-1]["reason"], "commands_not_list")

    def test_tower_limit(self):
        rules = copy.deepcopy(current_rules())
        rules["economy"]["max_towers"] = 1
        cells = buildable_cells(rules, "ashgate")
        state = initial_state(rules, "ashgate", "hard", 1)
        state["gold"] = 1000
        state, _ = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cells[0][0], "y": cells[0][1]}]}, rules)
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cells[1][0], "y": cells[1][1]}]}, rules)
        self.assertEqual(events[-1]["reason"], "tower_limit")
        self.assertEqual(len(state["towers"]), 1)

    def test_upgrade_sell_and_refund(self):
        rules = current_rules()
        cell = buildable_cells(rules, "ashgate")[0]
        state = initial_state(rules, "ashgate", "hard", 1)
        state["gold"] = 500
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]},
            {"cmd": "upgrade", "x": cell[0], "y": cell[1]},
        ]}, rules)
        tower = tower_at(state, *cell)
        self.assertEqual(tower["level"], 1)
        self.assertEqual(tower["invested"], 105)
        self.assertEqual(state["gold"], 500 - 55 - 50)
        self.assertIn("upgrade", event_types(events))
        state, events = step(state, {"commands": [
            {"cmd": "sell", "x": cell[0], "y": cell[1]}]}, rules)
        self.assertIsNone(tower_at(state, *cell))
        self.assertEqual(state["gold"], 500 - 55 - 50 + int(105 * 0.6))
        self.assertEqual([e for e in events if e["type"] == "sell"][0]["refund"], 63)

        state["gold"] = 500
        state, events = step(state, {"commands": [
            {"cmd": "build", "tower": "arc", "x": cell[0], "y": cell[1]},
            {"cmd": "upgrade", "x": cell[0], "y": cell[1]},
            {"cmd": "upgrade", "x": cell[0], "y": cell[1]},
            {"cmd": "upgrade", "x": cell[0], "y": cell[1]},
        ]}, rules)
        self.assertEqual(tower_at(state, *cell)["level"], 2)
        rejected = [e for e in events if e["type"] == "command_rejected"]
        self.assertEqual(rejected[-1]["reason"], "max_level")

    def test_sell_and_upgrade_missing_tower(self):
        rules = current_rules()
        state = initial_state(rules, "ashgate", "hard", 1)
        state, events = step(state, {"commands": [
            {"cmd": "upgrade", "x": 0, "y": 0}, {"cmd": "sell", "x": 0, "y": 0}]}, rules)
        self.assertEqual([e["reason"] for e in events if e["type"] == "command_rejected"],
                         ["no_tower", "no_tower"])

    def test_next_command_and_auto_start(self):
        rules = current_rules()
        state = initial_state(rules, "ashgate", "hard", 1)
        state, events = step(state, {"commands": [{"cmd": "next"}]}, rules)
        self.assertEqual(state["phase"], "wave")
        self.assertEqual(state["wave"], 1)
        self.assertEqual(state["wave_tick"], 1)
        self.assertEqual(state["gold"], 200 + 7)
        self.assertEqual(event_types(events)[:2], ["next_wave", "wave_start"])
        self.assertEqual(events[0]["bonus"], 7)

        state = initial_state(rules, "ashgate", "hard", 1)
        for _ in range(29):
            state, _ = step(state, {"commands": []}, rules)
        self.assertEqual(state["phase"], "prep")
        self.assertEqual(state["prep_remaining_ticks"], 1)
        state, events = step(state, {"commands": []}, rules)
        self.assertEqual(state["phase"], "wave")
        self.assertEqual(state["wave"], 1)
        self.assertIn("wave_start", event_types(events))

    def test_next_rejected_outside_prep(self):
        rules = current_rules()
        state = initial_state(rules, "ashgate", "hard", 1)
        state, _ = step(state, {"commands": [{"cmd": "next"}]}, rules)
        state, events = step(state, {"commands": [{"cmd": "next"}]}, rules)
        self.assertEqual(events[-1]["reason"], "not_in_prep")


class CombatTests(unittest.TestCase):
    def test_armor_formula_and_flags(self):
        current = current_rules()
        legacy = legacy_rules()
        brute = make_enemy(1, "brute", 500, 4.0)
        brute["hp"] = 500
        self.assertEqual(_apply_damage(current, brute, 10)[0], 7)
        self.assertEqual(_apply_damage(current, brute, 2)[0], 1)
        self.assertEqual(_apply_damage(current, brute, 10, armor_pierce=True)[0], 10)
        brute2 = make_enemy(2, "brute", 500, 4.0)
        dmg, armored = _apply_damage(current, brute2, 28, splash_mode=True)
        self.assertEqual((dmg, armored), (25, True))
        brute3 = make_enemy(3, "brute", 500, 4.0)
        dmg, armored = _apply_damage(legacy, brute3, 28, splash_mode=True)
        self.assertEqual((dmg, armored), (28, False))

    def test_splash_event_current_vs_legacy(self):
        observations = {}
        for name, rules in (("current", current_rules()), ("legacy", legacy_rules())):
            state = wave_state(
                rules,
                towers=[make_tower(1, "mortar", 4, 1)],
                enemies=[make_enemy(1, "brute", 500, 4.0)],
            )
            state, events = step(state, {"commands": []}, rules)
            splash = [e for e in events if e["type"] == "splash"]
            self.assertEqual(len(splash), 1, name)
            hit = splash[0]["hits"][0]
            observations[name] = hit
            if name == "current":
                self.assertEqual(hit["armor"], 3)
                self.assertEqual(hit["damage"], 25)
                self.assertTrue(hit["armored"])
            else:
                self.assertEqual(hit["armor"], 3)
                self.assertEqual(hit["damage"], 28)
                self.assertFalse(hit["armored"])

    def test_frost_slow_stacks_in_legacy_but_not_current(self):
        for name, rules in (("current", current_rules()), ("legacy", legacy_rules())):
            state = wave_state(
                rules,
                towers=[make_tower(1, "frost", 4, 1)],
                enemies=[make_enemy(1, "crawler", 10000, 4.0)],
            )
            slow_events = []
            for _ in range(32):
                state, events = step(state, {"commands": []}, rules)
                slow_events.extend(e for e in events if e["type"] == "slow")
            self.assertGreaterEqual(len(slow_events), 3, name)
            stacked = [e for e in slow_events
                       if e["after"] > max(e["before"], e["applied"]) + 1e-9]
            if name == "current":
                self.assertEqual(stacked, [])
                self.assertTrue(all(abs(e["after"] - 0.25) < 1e-9 for e in slow_events))
            else:
                self.assertGreater(len(stacked), 0)
                self.assertGreater(max(e["after"] for e in slow_events), 0.25)
            self.assertEqual(state["enemies"][0]["type"], "crawler")
            self.assertGreater(state["enemies"][0]["hp"], 0)

    def test_slow_expires(self):
        rules = current_rules()
        state = wave_state(
            rules,
            towers=[make_tower(1, "frost", 4, 1)],
            enemies=[make_enemy(1, "crawler", 10000, 4.0)],
        )
        state, events = step(state, {"commands": []}, rules)
        self.assertEqual([e for e in events if e["type"] == "slow"][0]["after"], 0.25)
        enemy = state["enemies"][0]
        enemy["slow_until"] = 0
        enemy["slow_pct"] = 0.25
        enemy["progress"] = 10.0
        state, events = step(state, {"commands": []}, rules)
        self.assertEqual(state["enemies"][0]["slow_pct"], 0.0)

    def test_strike_damage_cooldown_and_event(self):
        rules = current_rules()
        state = wave_state(
            rules,
            towers=[],
            enemies=[make_enemy(1, "crawler", 200, 4.0)],
        )
        state, events = step(state, {"commands": [{"cmd": "strike", "x": 4, "y": 2}]}, rules)
        strike = [e for e in events if e["type"] == "strike"][0]
        self.assertEqual(strike["hits"][0]["damage"], 130)
        self.assertEqual(state["enemies"][0]["hp"], 70)
        self.assertEqual(state["strike_ready_tick"], 201)
        state, events = step(state, {"commands": [{"cmd": "strike", "x": 4, "y": 2}]}, rules)
        self.assertEqual(events[-1]["reason"], "cooldown")
        self.assertEqual(state["enemies"][0]["hp"], 70)

    def test_strike_kills_splitter_and_spawns_children(self):
        rules = current_rules()
        state = wave_state(
            rules,
            towers=[],
            enemies=[make_enemy(1, "splitter", 100, 4.0)],
        )
        gold_before = state["gold"]
        state, events = step(state, {"commands": [{"cmd": "strike", "x": 4, "y": 2}]}, rules)
        kinds = event_types(events)
        self.assertIn("kill", kinds)
        self.assertIn("split", kinds)
        split_event = [e for e in events if e["type"] == "split"][0]
        self.assertEqual(len(split_event["children"]), 2)
        self.assertEqual(len(state["enemies"]), 2)
        self.assertTrue(all(e["type"] == "shard" for e in state["enemies"]))
        self.assertEqual(state["kills"], 1)
        self.assertEqual(state["gold"], gold_before + rules["enemies"]["splitter"]["gold"])

    def test_boss_enrage(self):
        rules = current_rules()
        state = wave_state(
            rules,
            towers=[],
            enemies=[make_enemy(1, "colossus", 400, 4.0, speed=0.5, max_hp=1000)],
        )
        state, events = step(state, {"commands": []}, rules)
        boss = state["enemies"][0]
        self.assertTrue(boss["enraged"])
        self.assertGreater(boss["speed"], 0.5)
        self.assertIn("boss_enrage", event_types(events))


class WaveAndOutcomeTests(unittest.TestCase):
    def test_single_wave_victory_with_leaks(self):
        rules = copy.deepcopy(current_rules())
        mapdef = rules["maps"]["ashgate"]
        mapdef["waves"] = [mapdef["waves"][0]]
        state = initial_state(rules, "ashgate", "hard", 1)
        events = []
        for _ in range(700):
            state, ev = step(state, {"commands": []}, rules)
            events.extend(ev)
            if state["finished"]:
                break
        self.assertTrue(state["finished"])
        self.assertEqual(state["end_reason"], "victory")
        self.assertEqual(state["wave"], 1)
        self.assertEqual(state["lives"], 12 - 5)
        self.assertEqual(sum(1 for e in events if e["type"] == "leak"), 5)
        self.assertIn("wave_clear", event_types(events))
        self.assertIn("victory", event_types(events))
        self.assertEqual(rules["maps"]["ashgate"]["waves"][0][0]["type"], "crawler")

    def test_defeat_when_lives_reach_zero(self):
        rules = copy.deepcopy(current_rules())
        rmap = rules["maps"]["ashgate"]
        rmap["waves"] = [rmap["waves"][0]]
        rules["difficulty"]["hard"]["lives"] = 3
        state = initial_state(rules, "ashgate", "hard", 1)
        events = []
        for _ in range(700):
            state, ev = step(state, {"commands": []}, rules)
            events.extend(ev)
            if state["finished"]:
                break
        self.assertEqual(state["end_reason"], "defeat")
        self.assertEqual(state["lives"], 0)
        self.assertIn("defeat", event_types(events))
        self.assertGreaterEqual(sum(1 for e in events if e["type"] == "leak"), 3)

    def test_wave_clear_bonus_and_prep_countdown(self):
        rules = copy.deepcopy(current_rules())
        rules["economy"]["first_prep_ticks"] = 5
        rules["economy"]["prep_ticks"] = 5
        rules["enemies"]["crawler"]["speed"] = 10.0
        rmap = rules["maps"]["ashgate"]
        rmap["waves"] = [[{"tick": 0, "type": "crawler"}],
                         [{"tick": 0, "type": "crawler"}]]
        state = initial_state(rules, "ashgate", "hard", 1)
        events = []
        for _ in range(400):
            state, ev = step(state, {"commands": []}, rules)
            events.extend(ev)
            if state["finished"]:
                break
        self.assertEqual(state["end_reason"], "victory")
        self.assertEqual(state["lives"], 10)
        clears = [e for e in events if e["type"] == "wave_clear"]
        self.assertEqual([e["wave"] for e in clears], [1, 2])
        self.assertEqual([e["bonus"] for e in clears], [36, 42])
        self.assertEqual(state["gold"], 200 + 36 + 42)
        self.assertEqual(state["wave"], 2)

    def test_bot_run_is_deterministic(self):
        rules = current_rules()
        runs = []
        for _ in range(2):
            state = initial_state(rules, "ashgate", "hard", 7)
            events = []
            for _ in range(80):
                commands = bots.commands(state, rules)
                state, ev = step(state, {"commands": commands}, rules)
                events.extend(ev)
            runs.append((state, events))
        self.assertEqual(runs[0], runs[1])
        other = initial_state(rules, "ashgate", "hard", 8)
        for _ in range(80):
            other, _ = step(other, {"commands": bots.commands(other, rules)}, rules)
        self.assertNotEqual(runs[0][0], other)

    def test_commands_text(self):
        self.assertEqual(commands_text([]), "-")
        self.assertEqual(commands_text([
            {"cmd": "build", "tower": "arc", "x": 3, "y": 4},
            {"cmd": "upgrade", "x": 3, "y": 4},
            {"cmd": "sell", "x": 3, "y": 4},
            {"cmd": "strike", "x": 5, "y": 6},
            {"cmd": "next"},
        ]), "B:arc@3,4;U@3,4;S@3,4;K@5,6;N")


if __name__ == "__main__":
    unittest.main()
