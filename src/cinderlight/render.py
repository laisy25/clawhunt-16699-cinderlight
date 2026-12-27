"""Deterministic frame renderer for Cinderlight (renderer-1).

The renderer is a pure function of (state, inputs, meta, rules).  It uses only
Pillow drawing primitives and Pillow's bundled Aileron default font: no image
files, external fonts, audio or random numbers.  Every HUD value shown in a
frame is copied from the state and every visible command from the inputs, so
screen, operation and result can be read from the same tick.
"""

from __future__ import annotations

from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .sim import commands_text, enemy_position, path_cells, waves_total

RENDERER = "renderer-1"

BG = (7, 10, 17)
HEADER = (11, 16, 27)
PANEL = (14, 21, 35)
CARD = (21, 30, 48)
CARD_EDGE = (38, 55, 82)
FLOOR_A = (17, 27, 41)
FLOOR_B = (19, 30, 45)
FLOOR_EDGE = (28, 43, 62)
PLATFORM = (21, 33, 50)
PATH_A = (62, 51, 39)
PATH_B = (78, 64, 47)
PATH_LINE = (132, 108, 74)
TEXT = (232, 239, 252)
MUTED = (122, 140, 168)
DIM = (76, 92, 116)
GOLD = (255, 208, 96)
LIFE = (255, 104, 110)
CYAN = (94, 220, 255)
GREEN = (124, 230, 160)
WARN = (255, 190, 90)
DARK = (6, 9, 14)
STRIKE = (255, 138, 76)


@lru_cache(maxsize=None)
def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def canvas_size(rules):
    canvas = rules["canvas"]
    return (canvas["width"], canvas["height"])


def _fit(draw, text, font, max_width):
    if draw.textlength(text, font=font) <= max_width:
        return text
    cut = text
    while cut and draw.textlength(cut + "...", font=font) > max_width:
        cut = cut[:-1]
    return cut + "..."


def _fmt_time(tick, rate):
    return "%.1fs" % (tick / float(rate),)


def _tower_center(rules, tower):
    grid = rules["grid"]
    return (
        grid["origin_x"] + (tower["x"] + 0.5) * grid["cell"],
        grid["origin_y"] + (tower["y"] + 0.5) * grid["cell"],
    )


def _enemy_pixel(rules, map_id, enemy):
    grid = rules["grid"]
    pos = enemy_position(rules, map_id, enemy["progress"])
    return (
        grid["origin_x"] + pos[0] * grid["cell"],
        grid["origin_y"] + pos[1] * grid["cell"],
    )


def _draw_header(draw, state, meta, rules):
    w = rules["canvas"]["width"]
    draw.rectangle([0, 0, w, 62], fill=HEADER)
    draw.rectangle([0, 62, w, 64], fill=(28, 38, 56))
    draw.text((20, 6), "CINDERLIGHT", font=_font(27), fill=TEXT)
    draw.text((21, 40), "SINGLE-PLAYER TOWER DEFENSE  ·  RENDERER-1", font=_font(11),
              fill=MUTED)
    draw.rectangle([20, 58, 106, 61], fill=STRIKE)
    run_id = str(meta.get("run_id", "unrecorded"))
    line1 = "v%s  ·  %s  ·  SEED %d" % (
        meta.get("version", "?"), str(state["difficulty"]).upper(), state["seed"])
    line2 = "%s  ·  %s" % (meta.get("map_title", state["map_id"]), run_id)
    draw.text((w - 20, 10), _fit(draw, line1, _font(15), 420), font=_font(15),
              fill=TEXT, anchor="ra")
    draw.text((w - 20, 34), _fit(draw, line2, _font(11), 520), font=_font(11),
              fill=MUTED, anchor="ra")


def _draw_map(draw, state, meta, rules):
    grid = rules["grid"]
    ox, oy, cell = grid["origin_x"], grid["origin_y"], grid["cell"]
    mw, mh = grid["width"] * cell, grid["height"] * cell
    map_id = state["map_id"]
    path = path_cells(rules, map_id)
    path_set = set(path)
    tick = state["tick"]

    draw.rounded_rectangle([ox - 8, oy - 8, ox + mw + 8, oy + mh + 8], radius=12,
                           fill=PANEL, outline=(29, 43, 64), width=2)
    for y in range(grid["height"]):
        for x in range(grid["width"]):
            x0, y0 = ox + x * cell, oy + y * cell
            if (x, y) in path_set:
                color = PATH_A if (x + y) % 2 == 0 else PATH_B
            else:
                color = FLOOR_A if (x + y) % 2 == 0 else FLOOR_B
            draw.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], fill=color)
            if (x, y) not in path_set:
                draw.rounded_rectangle([x0 + 5, y0 + 5, x0 + cell - 6, y0 + cell - 6],
                                       radius=4, fill=PLATFORM, outline=FLOOR_EDGE)
                draw.ellipse([x0 + cell // 2 - 1, y0 + cell // 2 - 1,
                              x0 + cell // 2 + 1, y0 + cell // 2 + 1],
                             fill=(40, 58, 82))

    centers = [(ox + (cx + 0.5) * cell, oy + (cy + 0.5) * cell) for cx, cy in path]
    draw.line(centers, fill=(58, 47, 36), width=28, joint="curve")
    draw.line(centers, fill=PATH_LINE, width=18, joint="curve")
    draw.line(centers, fill=(92, 73, 51), width=10, joint="curve")
    for idx in range(0, len(centers), 2):
        px, py = centers[idx]
        draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(176, 150, 108))

    sx, sy = centers[0]
    ex, ey = centers[-1]
    draw.ellipse([sx - 17, sy - 17, sx + 17, sy + 17], fill=DARK, outline=(255, 138, 76),
                 width=3)
    draw.text((sx, sy - 1), "S", font=_font(16), fill=(255, 174, 118), anchor="mm")
    draw.ellipse([ex - 17, ey - 17, ex + 17, ey + 17], fill=DARK, outline=CYAN, width=3)
    draw.text((ex, ey - 1), "X", font=_font(16), fill=CYAN, anchor="mm")

    # attack tracers, drawn under the units
    by_id = {enemy["id"]: enemy for enemy in state["enemies"]}
    for tower in state["towers"]:
        tdef = rules["towers"][tower["type"]]
        if tdef.get("aura"):
            continue
        if tick - tower["last_shot_tick"] > 1:
            continue
        target = by_id.get(tower["last_target_id"])
        if target is None:
            continue
        tx, ty = _tower_center(rules, tower)
        px, py = _enemy_pixel(rules, map_id, target)
        color = tuple(tdef["color"])
        draw.line([tx, ty, px, py], fill=color, width=2)

    # towers
    for tower in state["towers"]:
        tdef = rules["towers"][tower["type"]]
        tx, ty = _tower_center(rules, tower)
        color = tuple(tdef["color"])
        draw.ellipse([tx - 18 + 2, ty - 18 + 3, tx + 18 + 2, ty + 18 + 3], fill=DARK)
        draw.ellipse([tx - 18, ty - 18, tx + 18, ty + 18], fill=(15, 22, 34),
                     outline=color, width=3)
        draw.ellipse([tx - 12, ty - 12, tx + 12, ty + 12], fill=(24, 34, 52))
        draw.text((tx, ty - 1), tdef["tag"], font=_font(16), fill=color, anchor="mm")
        for pip in range(3):
            px = tx - 7 + pip * 7
            py = ty + 22
            if pip <= tower["level"]:
                draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=color)
            else:
                draw.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(42, 56, 78))
        if state["tick"] - tower["last_shot_tick"] <= 1 and not tdef.get("aura"):
            draw.ellipse([tx - 23, ty - 23, tx + 23, ty + 23], outline=color, width=1)
        if tdef.get("aura") and state["tick"] - tower["last_shot_tick"] <= 1:
            rng = tdef["range"][tower["level"]] * cell
            draw.ellipse([tx - rng, ty - rng, tx + rng, ty + rng],
                         outline=(120, 50, 44), width=1)

    # enemies, back-to-front along the path
    for enemy in sorted(state["enemies"], key=lambda e: (e["progress"], e["id"])):
        edef = rules["enemies"][enemy["type"]]
        px, py = _enemy_pixel(rules, map_id, enemy)
        color = tuple(edef["color"])
        radius = {
            "crawler": 8, "runner": 7, "brute": 10, "wisp": 8,
            "splitter": 9, "shard": 5, "colossus": 17,
        }.get(enemy["type"], 8)
        if edef["air"]:
            draw.ellipse([px - 8 + 3, py - 6 + 8, px + 8 + 3, py + 8 + 10],
                         fill=(5, 7, 12))
        else:
            draw.ellipse([px - radius + 2, py + 4, px + radius + 2, py + radius + 5],
                         fill=(5, 7, 12))
        if edef["air"]:
            draw.polygon([(px, py - radius), (px - radius, py + radius - 2),
                          (px + radius, py + radius - 2)], fill=color, outline=DARK)
        elif enemy["type"] in ("brute", "splitter"):
            draw.rounded_rectangle([px - radius, py - radius, px + radius, py + radius],
                                   radius=4, fill=color, outline=DARK, width=2)
        elif enemy["type"] == "runner":
            draw.polygon([(px, py - radius), (px + radius, py), (px, py + radius),
                          (px - radius, py)], fill=color, outline=DARK)
        elif enemy["type"] == "colossus":
            draw.ellipse([px - radius, py - radius, px + radius, py + radius],
                         fill=color, outline=(255, 232, 190), width=3)
            draw.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(120, 46, 24))
        else:
            draw.ellipse([px - radius, py - radius, px + radius, py + radius],
                         fill=color, outline=DARK)
        if enemy["slow_until"] > tick and enemy["slow_pct"] > 0:
            rr = radius + 4
            draw.ellipse([px - rr, py - rr, px + rr, py + rr],
                         outline=(126, 196, 255), width=2)
        if enemy["enraged"]:
            rr = radius + 7
            draw.ellipse([px - rr, py - rr, px + rr, py + rr],
                         outline=(255, 72, 60), width=2)
        if enemy["hp"] < enemy["max_hp"] or enemy["type"] in ("brute", "colossus"):
            bar_w = 40 if enemy["type"] == "colossus" else (28 if enemy["type"] == "brute" else 20)
            ratio = max(0.0, min(1.0, enemy["hp"] / float(enemy["max_hp"])))
            bx, by = px - bar_w / 2, py - radius - 10
            draw.rectangle([bx - 1, by - 1, bx + bar_w + 1, by + 5], fill=DARK)
            fill = GREEN if ratio > 0.5 else (WARN if ratio > 0.25 else LIFE)
            draw.rectangle([bx, by, bx + bar_w * ratio, by + 4], fill=fill)


def _draw_sidebar(draw, state, inputs, meta, rules):
    w = rules["canvas"]["width"]
    h = rules["canvas"]["height"]
    x0 = 808
    x1 = w - 20
    total = waves_total(rules, state["map_id"])
    tick = state["tick"]
    rate = rules["tick_rate_hz"]

    # wave / phase card
    draw.rounded_rectangle([x0, 72, x1, 156], radius=10, fill=CARD, outline=CARD_EDGE,
                           width=2)
    draw.text((x0 + 12, 80), "WAVE", font=_font(11), fill=MUTED)
    draw.text((x0 + 12, 92), "%d / %d" % (state["wave"], total), font=_font(25), fill=TEXT)
    if state["phase"] == "prep" and not state["finished"]:
        phase_text = "PREP  %.1fs" % (state["prep_remaining_ticks"] / float(rate))
        phase_color = GOLD
    else:
        phase_text = str(state["phase"]).upper()
        phase_color = GREEN if state["phase"] == "victory" else (
            LIFE if state["phase"] == "defeat" else CYAN)
    draw.text((x1 - 12, 86), phase_text, font=_font(14), fill=phase_color, anchor="ra")
    draw.text((x1 - 12, 112), "wave tick %d  ·  tick %d" % (state["wave_tick"], tick),
              font=_font(10), fill=MUTED, anchor="ra")

    # resources card
    draw.rounded_rectangle([x0, 164, x1, 250], radius=10, fill=CARD, outline=CARD_EDGE,
                           width=2)
    cells = [
        ("GOLD", str(state["gold"]), GOLD, x0 + 14, 174),
        ("LIVES", str(state["lives"]), LIFE, x0 + 104, 174),
        ("SCORE", str(state["score"]), TEXT, x0 + 14, 212),
        ("KILLS", str(state["kills"]), TEXT, x0 + 104, 212),
    ]
    for label, value, color, px, py in cells:
        draw.text((px, py), label, font=_font(10), fill=MUTED)
        draw.text((px, py + 12), value, font=_font(20), fill=color)

    # tower roster
    y = 258
    for ttype in ("arc", "frost", "mortar", "rail", "vent"):
        tdef = rules["towers"][ttype]
        count = sum(1 for t in state["towers"] if t["type"] == ttype)
        draw.rounded_rectangle([x0, y, x1, y + 38], radius=8, fill=CARD, outline=CARD_EDGE,
                               width=1)
        color = tuple(tdef["color"])
        draw.ellipse([x0 + 8, y + 8, x0 + 30, y + 30], fill=(18, 26, 40), outline=color,
                     width=2)
        draw.text((x0 + 19, y + 18), tdef["tag"], font=_font(13), fill=color, anchor="mm")
        draw.text((x0 + 38, y + 5), tdef["name"], font=_font(12), fill=TEXT)
        draw.text((x0 + 38, y + 21), "%d gold" % (tdef["cost"],), font=_font(10),
                  fill=MUTED)
        draw.text((x1 - 12, y + 9), "x%d" % (count,), font=_font(16),
                  fill=TEXT, anchor="ra")
        y += 44

    # Cinderfall card
    ready = tick >= state["strike_ready_tick"]
    draw.rounded_rectangle([x0, 484, x1, 532], radius=10, fill=CARD, outline=CARD_EDGE,
                           width=2)
    draw.text((x0 + 12, 492), "CINDERFALL", font=_font(11), fill=MUTED)
    if ready:
        draw.text((x0 + 12, 506), "READY", font=_font(15), fill=STRIKE)
    else:
        remain = (state["strike_ready_tick"] - tick) / float(rate)
        draw.text((x0 + 12, 506), "%.1fs" % (remain,), font=_font(15), fill=MUTED)
    draw.text((x1 - 12, 506), "dmg %d" % (rules["economy"]["strike"]["damage"],),
              font=_font(10), fill=MUTED, anchor="ra")

    draw.text((x0 + 2, h - 26), "10 Hz tick  ·  frame == tick", font=_font(10), fill=DIM)


def _draw_footer(draw, state, inputs, meta, rules):
    grid = rules["grid"]
    x = grid["origin_x"]
    y = grid["origin_y"] + grid["height"] * grid["cell"] + 10
    rate = rules["tick_rate_hz"]
    cmd_text = commands_text((inputs or {}).get("commands") or [])
    draw.text((x, y), "CMD", font=_font(11), fill=MUTED)
    draw.text((x + 36, y - 2), _fit(draw, cmd_text, _font(15), 640), font=_font(15),
              fill=(214, 226, 244))
    draw.text((x + 768, y), "%s  ·  tick %d" % (_fmt_time(state["tick"], rate), state["tick"]),
              font=_font(11), fill=MUTED, anchor="ra")
    player = meta.get("player", {})
    line = "PLAYER %s  ·  %s  ·  deterministic bot  ·  %s" % (
        player.get("name", "?"), player.get("strategy", "?"),
        meta.get("map_title", state["map_id"]))
    draw.text((x, y + 22), _fit(draw, line, _font(11), 768), font=_font(11), fill=DIM)


def render_frame(state, inputs, meta, rules):
    width, height = canvas_size(rules)
    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)
    _draw_header(draw, state, meta, rules)
    _draw_map(draw, state, meta, rules)
    _draw_sidebar(draw, state, inputs, meta, rules)
    _draw_footer(draw, state, inputs, meta, rules)
    return img
