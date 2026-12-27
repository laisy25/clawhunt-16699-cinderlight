"""End-to-end tests: record a run, verify it, and reject tampering."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for path in (SRC, SCRIPTS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from PIL import Image  # noqa: E402

import record_run  # noqa: E402
from cinderlight import bots  # noqa: E402
from cinderlight.render import render_frame  # noqa: E402
from cinderlight.sim import initial_state, rules_for, step  # noqa: E402
from verify_trajectory import verify_trajectory  # noqa: E402


def _read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


class RecordedRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = Path(tempfile.mkdtemp(prefix="cinderlight-test-"))
        cls.out_root = cls.temp / "trajectories"
        rc = record_run.main([
            "--run-id", "unit-fast-1",
            "--map", "ashgate", "--difficulty", "hard", "--seed", "101",
            "--out-root", str(cls.out_root),
            "--test-max-waves", "1", "--fast", "--keyframe-every", "5",
        ])
        if rc != 0:
            raise RuntimeError("record_run failed in test setup")
        cls.run_dir = cls.out_root / "unit-fast-1"
        cls.manifest = json.loads((cls.run_dir / "manifest.json").read_text(encoding="utf-8"))
        cls.states = _read_jsonl(cls.run_dir / "states.jsonl")
        cls.inputs = _read_jsonl(cls.run_dir / "inputs.jsonl")
        cls.frames = _read_jsonl(cls.run_dir / "frames.jsonl")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.temp, ignore_errors=True)

    def _copy(self, name):
        target = self.temp / name
        shutil.copytree(self.run_dir, target)
        return target

    def test_recorded_trajectory_verifies(self):
        report = verify_trajectory(self.run_dir, check_render=True, check_video=True,
                                   require_clean_git=False)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["version"], "0.2.0")
        self.assertEqual(report["checks"]["frames_rendered_and_matched"], len(self.frames))
        self.assertEqual(report["checks"]["video_frames_checked"], len(self.frames))
        self.assertEqual(report["checks"]["ticks_replayed"], len(self.states) - 1)
        self.assertEqual(report["audit"]["rules_flags"],
                         {"slow_stacks_additive": False, "splash_ignores_armor": False})
        self.assertFalse(report["audit"]["expected_defect_evidence"])

    def test_recording_has_video_and_keyframes(self):
        video = self.run_dir / "video.mp4"
        self.assertTrue(video.is_file())
        self.assertGreater(video.stat().st_size, 1000)
        video_block = self.manifest["game"]["video"]
        self.assertTrue(video_block["lossless"])
        self.assertEqual(video_block["codec"], "libx264rgb")
        self.assertEqual(video_block["frame_count"], len(self.frames))
        self.assertEqual(self.manifest["counts"]["keyframes"],
                         len(list((self.run_dir / "keyframes").glob("*.png"))))
        self.assertEqual(self.manifest["recording"]["realtime"], False)
        self.assertEqual(self.manifest["result"]["outcome"], "victory")

    def test_bot_commands_regenerate_from_states(self):
        rules = self.manifest["game"]["rules"]
        self.assertEqual(self.inputs[0]["commands"], [])
        for tick in range(1, len(self.states)):
            self.assertEqual(
                self.inputs[tick]["commands"],
                bots.commands(self.states[tick - 1]["state"], rules),
                "bot commands diverged at tick %d" % (tick,),
            )

    def test_replay_produces_the_recorded_states(self):
        rules = self.manifest["game"]["rules"]
        state = self.states[0]["state"]
        for tick in range(1, len(self.states)):
            state, _ = step(state, {"commands": self.inputs[tick]["commands"]}, rules)
            self.assertEqual(state, self.states[tick]["state"])
        self.assertTrue(state["finished"])

    def test_frame_render_is_deterministic(self):
        rules = self.manifest["game"]["rules"]
        game = self.manifest["game"]
        meta = {
            "run_id": self.manifest["run_id"], "version": game["version"],
            "rules_hash": game["rules_hash"], "renderer": game["renderer"],
            "seed": game["seed"], "map_id": game["map_id"], "map_title": game["map_title"],
            "difficulty": game["difficulty"],
            "player": {"name": self.manifest["player"]["name"],
                       "strategy": self.manifest["player"]["strategy"]},
        }
        image_a = render_frame(self.states[0]["state"], {"commands": []}, meta, rules)
        image_b = render_frame(self.states[0]["state"], {"commands": []}, meta, rules)
        self.assertEqual(image_a.size, (1024, 576))
        self.assertEqual(image_a.tobytes(), image_b.tobytes())
        image_c = render_frame(self.states[5]["state"], {"commands": self.inputs[5]["commands"]},
                               meta, rules)
        self.assertNotEqual(image_a.tobytes(), image_c.tobytes())

    def test_tampered_state_is_rejected(self):
        target = self._copy("tamper-state")
        rows = _read_jsonl(target / "states.jsonl")
        rows[1]["state"]["gold"] += 1
        with open(target / "states.jsonl", "w", encoding="utf-8", newline="\n") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                                        sort_keys=True) + "\n")
        report = verify_trajectory(target, check_render=False, check_video=False)
        self.assertFalse(report["ok"])
        self.assertTrue(any("hash" in e or "mismatch" in e for e in report["errors"]),
                        report["errors"])

    def test_tampered_input_is_rejected(self):
        target = self._copy("tamper-input")
        rows = _read_jsonl(target / "inputs.jsonl")
        changed = False
        for row in rows:
            if row["commands"]:
                row["commands"][0] = dict(row["commands"][0])
                row["commands"][0]["x"] = int(row["commands"][0].get("x", 0)) + 1
                changed = True
                break
        self.assertTrue(changed)
        with open(target / "inputs.jsonl", "w", encoding="utf-8", newline="\n") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                                        sort_keys=True) + "\n")
        report = verify_trajectory(target, check_render=False, check_video=False)
        self.assertFalse(report["ok"])

    def test_tampered_keyframe_is_rejected(self):
        target = self._copy("tamper-keyframe")
        keyframe = sorted((target / "keyframes").glob("*.png"))[-1]
        image = Image.open(keyframe).convert("RGB")
        image.putpixel((10, 10), (1, 2, 3))
        image.save(keyframe)
        report = verify_trajectory(target, check_render=False, check_video=False)
        self.assertFalse(report["ok"])

    def test_tampered_video_is_rejected(self):
        target = self._copy("tamper-video")
        video = target / "video.mp4"
        data = bytearray(video.read_bytes())
        data[len(data) // 2] ^= 0xFF
        video.write_bytes(bytes(data))
        report = verify_trajectory(target, check_render=False, check_video=True)
        self.assertFalse(report["ok"])
        self.assertTrue(any("video" in e or "hash" in e for e in report["errors"]),
                        report["errors"])

    def test_legacy_rules_snapshot_records_and_verifies(self):
        rc = record_run.main([
            "--run-id", "unit-fast-legacy", "--game-version", "0.1.0",
            "--map", "ashgate", "--difficulty", "hard", "--seed", "101",
            "--out-root", str(self.out_root), "--test-max-waves", "1",
            "--fast", "--no-video", "--keyframe-every", "10",
        ])
        self.assertEqual(rc, 0)
        report = verify_trajectory(self.out_root / "unit-fast-legacy",
                                   check_render=True, check_video=False)
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["version"], "0.1.0")
        self.assertEqual(report["audit"]["rules_flags"],
                         {"slow_stacks_additive": True, "splash_ignores_armor": True})


class InterfaceTests(unittest.TestCase):
    @unittest.skipIf(sys.platform.startswith("linux") and not os.environ.get("DISPLAY"),
                     "no display for Tk")
    def test_tk_frontend_selftest(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "play.py"), "--selftest"],
            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            timeout=60, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("SELFTEST OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
