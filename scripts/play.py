#!/usr/bin/env python
"""Playable Tkinter front-end for Cinderlight (same rules, same renderer).

Run ``python scripts/play.py`` for the map/difficulty menu, or start directly
with ``--map ashgate --difficulty hard --seed 101``.  This is the human input
path: it queues the same command dictionaries that the automated player emits,
and the same ``step()`` / ``render_frame()`` functions consume them.  The bot
and recorded trajectories are therefore not a separate game implementation.
"""

from __future__ import annotations

import argparse
import sys
import tkinter as tk
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from PIL import ImageDraw, ImageTk  # noqa: E402

from cinderlight.render import render_frame  # noqa: E402
from cinderlight.sim import initial_state, rules_for, step, tower_at  # noqa: E402

TOWER_KEYS = {"1": "arc", "2": "frost", "3": "mortar", "4": "rail", "5": "vent"}
DIFFICULTIES = ("normal", "hard", "nightmare")
BG = "#0b0f17"
FG = "#e7edf8"
MUTED = "#7b8ca6"
ACCENT = "#ff8a4c"


class GameSession:
    def __init__(self, rules, map_id, difficulty, seed):
        self.rules = rules
        self.state = initial_state(rules, map_id, difficulty, seed)
        self.meta = {
            "run_id": "interactive-%s-%s-%d" % (map_id, difficulty, seed),
            "version": rules["version"],
            "rules_hash": "",
            "renderer": "renderer-1",
            "seed": seed,
            "map_id": map_id,
            "map_title": rules["maps"][map_id]["title"],
            "difficulty": difficulty,
            "player": {"name": "Human player", "strategy": "manual"},
        }

    def advance(self, commands):
        self.state, events = step(self.state, {"commands": list(commands)}, self.rules)
        image = render_frame(self.state, {"commands": list(commands)}, self.meta, self.rules)
        return image, events

    def image(self, commands=()):
        return render_frame(self.state, {"commands": list(commands)}, self.meta, self.rules)


class CinderlightApp:
    def __init__(self, root, args):
        self.root = root
        self.args = args
        self.root.title("Cinderlight")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.session = None
        self.photo = None
        self.pending = []
        self.selected_tower = None
        self.selected_type = "arc"
        self.strike_mode = False
        self.paused = False
        self.game_frame = None
        self.menu_frame = None
        self.image_label = None
        self.info_var = tk.StringVar(value="")
        self.tool_var = tk.StringVar(value="")
        self._loop_running = False
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if args.selftest:
            self.root.withdraw()
            self.start_game(args.map or "ashgate", args.difficulty or "hard",
                            args.seed if args.seed is not None else 101)
            self._selftest()
            return
        if args.map or args.difficulty or args.seed is not None:
            self.start_game(args.map or "ashgate", args.difficulty or "hard",
                            args.seed if args.seed is not None else 101)
        else:
            self.show_menu()

    # ---------------------------------------------------------------- menu
    def show_menu(self):
        self.stop_loop()
        try:
            self.root.unbind_all("<Key>")
        except tk.TclError:
            pass
        if self.game_frame is not None:
            self.game_frame.destroy()
            self.game_frame = None
        if self.menu_frame is not None:
            self.menu_frame.destroy()
        self.menu_frame = tk.Frame(self.root, bg=BG)
        self.menu_frame.pack(fill="both", expand=True)
        tk.Label(self.menu_frame, text="CINDERLIGHT", bg=BG, fg=FG,
                 font=("Segoe UI", 38, "bold")).pack(pady=(64, 4))
        tk.Label(self.menu_frame, text="SINGLE-PLAYER TOWER DEFENSE  ·  v0.2.0",
                 bg=BG, fg=MUTED, font=("Segoe UI", 12)).pack()
        tk.Label(self.menu_frame, text="Hold the last light against the long night.",
                 bg=BG, fg=ACCENT, font=("Segoe UI", 14)).pack(pady=(18, 26))

        row = tk.Frame(self.menu_frame, bg=BG)
        row.pack()
        map_var = tk.StringVar(value="ashgate")
        diff_var = tk.StringVar(value="hard")
        seed_var = tk.StringVar(value="101")
        for title, var, values in (
            ("MAP", map_var, ("ashgate", "causeway", "longnight")),
            ("DIFFICULTY", diff_var, DIFFICULTIES),
        ):
            box = tk.Frame(row, bg=BG)
            box.pack(side="left", padx=26)
            tk.Label(box, text=title, bg=BG, fg=MUTED,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w")
            for value in values:
                tk.Radiobutton(box, text=value, variable=var, value=value, bg=BG,
                               fg=FG, selectcolor="#1d2a41", activebackground=BG,
                               activeforeground=FG, highlightthickness=0,
                               font=("Segoe UI", 13), anchor="w").pack(anchor="w")
        seed_box = tk.Frame(row, bg=BG)
        seed_box.pack(side="left", padx=26)
        tk.Label(seed_box, text="SEED", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Entry(seed_box, textvariable=seed_var, width=10, bg="#1d2a41", fg=FG,
                 insertbackground=FG, relief="flat", font=("Consolas", 14)).pack(pady=8)

        def begin():
            try:
                seed = int(seed_var.get().strip())
            except ValueError:
                seed = 101
            self.start_game(map_var.get(), diff_var.get(), seed)

        tk.Button(self.menu_frame, text="START", command=begin, bg=ACCENT, fg="#160d07",
                  activebackground="#ffb07a", relief="flat", font=("Segoe UI", 16, "bold"),
                  padx=34, pady=10, cursor="hand2").pack(pady=24)
        tk.Label(self.menu_frame,
                 text="1-5 select tower   ·   click a platform to build   ·   click a tower, then U upgrade / X sell   ·   "
                      "F + click for Cinderfall   ·   Space next wave   ·   P pause",
                 bg=BG, fg=MUTED, justify="center", wraplength=900,
                 font=("Segoe UI", 10)).pack(pady=(4, 38))

    # ---------------------------------------------------------------- game
    def start_game(self, map_id, difficulty, seed):
        if self.menu_frame is not None:
            self.menu_frame.destroy()
            self.menu_frame = None
        if self.game_frame is not None:
            self.game_frame.destroy()
        self.rules = rules_for("0.2.0")
        self.session = GameSession(self.rules, map_id, difficulty, seed)
        self.pending = []
        self.selected_tower = None
        self.selected_type = "arc"
        self.strike_mode = False
        self.paused = False
        self.game_frame = tk.Frame(self.root, bg=BG)
        self.game_frame.pack()
        self.image_label = tk.Label(self.game_frame, bg=BG, bd=0)
        self.image_label.pack()
        self.image_label.bind("<Button-1>", self.on_map_click)
        bar = tk.Frame(self.game_frame, bg=BG)
        bar.pack(fill="x")
        tk.Label(bar, textvariable=self.tool_var, bg=BG, fg=ACCENT,
                 font=("Segoe UI", 10, "bold"), anchor="w").pack(side="left", padx=12, pady=6)
        tk.Label(bar, textvariable=self.info_var, bg=BG, fg=MUTED,
                 font=("Segoe UI", 10), anchor="e").pack(side="right", padx=12, pady=6)
        self.root.bind_all("<Key>", self.on_key)
        self.update_tool_text()
        self._show_image(self.session.image(()))
        self.info_var.set("wave 0/%d · prep" % (len(self.rules["maps"][map_id]["waves"]),))
        self.start_loop()

    def _show_image(self, image):
        if self.selected_tower is not None:
            x, y = self.selected_tower
            grid = self.rules["grid"]
            x0 = grid["origin_x"] + x * grid["cell"]
            y0 = grid["origin_y"] + y * grid["cell"]
            draw = ImageDraw.Draw(image)
            draw.rectangle([x0 + 2, y0 + 2, x0 + grid["cell"] - 3, y0 + grid["cell"] - 3],
                           outline=(255, 214, 96), width=3)
        self.photo = ImageTk.PhotoImage(image)
        self.image_label.configure(image=self.photo)

    def tick(self, commands):
        if self.session is None or self.session.state["finished"]:
            return
        image, _events = self.session.advance(commands)
        self._show_image(image)
        state = self.session.state
        if state["finished"]:
            self.info_var.set("RESULT: %s  ·  R restart  ·  M menu" % (state["end_reason"],))
        elif self.paused:
            self.info_var.set("PAUSED  ·  P resume  ·  M menu")
        else:
            self.info_var.set("wave %d/%d · %s" % (
                state["wave"], len(self.rules["maps"][state["map_id"]]["waves"]),
                state["phase"]))

    def update_tool_text(self):
        label = "STRIKE target" if self.strike_mode else "build %s" % (
            self.rules["towers"][self.selected_type]["name"],)
        if self.selected_tower is not None and not self.strike_mode:
            label += "  ·  selected tower (%d,%d)" % self.selected_tower
        self.tool_var.set("TOOL: %s   |   1-5 tower  ·  U upgrade  ·  X sell  ·  F strike  ·  "
                          "Space next wave  ·  P pause  ·  R restart  ·  M menu" % (label,))

    def on_map_click(self, event):
        if self.session is None or self.session.state["finished"]:
            return
        grid = self.rules["grid"]
        col = int((event.x - grid["origin_x"]) // grid["cell"])
        row = int((event.y - grid["origin_y"]) // grid["cell"])
        if not (0 <= col < grid["width"] and 0 <= row < grid["height"]):
            return
        if self.strike_mode:
            self.pending.append({"cmd": "strike", "x": col, "y": row})
            self.strike_mode = False
            self.update_tool_text()
            return
        tower = tower_at(self.session.state, col, row)
        if tower is not None:
            self.selected_tower = (col, row)
        elif self.selected_type is not None:
            self.pending.append({"cmd": "build", "tower": self.selected_type,
                                 "x": col, "y": row})
            self.selected_tower = None
        self.update_tool_text()

    def on_key(self, event):
        key = event.keysym.lower()
        if self.session is None:
            return
        if key in TOWER_KEYS:
            self.selected_type = TOWER_KEYS[key]
            self.strike_mode = False
            self.selected_tower = None
        elif key == "u":
            if self.selected_tower is not None:
                self.pending.append({"cmd": "upgrade", "x": self.selected_tower[0],
                                     "y": self.selected_tower[1]})
        elif key == "x":
            if self.selected_tower is not None:
                self.pending.append({"cmd": "sell", "x": self.selected_tower[0],
                                     "y": self.selected_tower[1]})
                self.selected_tower = None
        elif key == "f":
            self.strike_mode = True
        elif key == "escape":
            self.strike_mode = False
            self.selected_tower = None
        elif key == "space":
            self.pending.append({"cmd": "next"})
        elif key == "p":
            self.paused = not self.paused
        elif key == "r":
            state = self.session.state
            self.start_game(state["map_id"], state["difficulty"], state["seed"])
            return
        elif key == "m":
            self.show_menu()
            return
        self.update_tool_text()

    # ---------------------------------------------------------------- loop
    def start_loop(self):
        if self._loop_running:
            return
        self._loop_running = True
        self.root.after(100, self.tick_loop)

    def stop_loop(self):
        self._loop_running = False

    def tick_loop(self):
        if not self._loop_running:
            return
        if self.session is not None and not self.paused and not self.session.state["finished"]:
            commands = self.pending
            self.pending = []
            self.tick(commands)
        self.root.after(100, self.tick_loop)

    def close(self):
        self.stop_loop()
        self.root.destroy()

    def _selftest(self):
        self.pending.append({"cmd": "build", "tower": "arc", "x": 6, "y": 3})
        self.pending.append({"cmd": "next"})
        for _ in range(6):
            commands = self.pending
            self.pending = []
            self.tick(commands)
        assert self.session.state["tick"] >= 5
        assert self.photo is not None
        self.root.update_idletasks()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", default=None, choices=("ashgate", "causeway", "longnight"))
    parser.add_argument("--difficulty", default=None, choices=DIFFICULTIES)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    root = tk.Tk()
    app = CinderlightApp(root, args)
    if args.selftest:
        tick = app.session.state["tick"]
        app.close()
        print("SELFTEST OK tick=%d" % (tick,))
        return 0
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
