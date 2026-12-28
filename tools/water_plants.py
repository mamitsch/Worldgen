"""What grows in and beside creeks, ponds, lakes and rivers in the Godot game: lilies, reeds, cress and others, and their pictures.

Painted with the same hand as the other plants. ``build_godot.py`` puts the pictures on the sheet and writes ``data/water_plants.json``,
``build_strokes.py`` writes their strokes. Where each stands is up to ``gen/waterside.gd``.
"""
from __future__ import annotations

import math

from gameui.brush import CLAY, MOSS, OCHRE, PINE, SAGE, SUMI, Sketch

WHITE, ROSE, GOLD, VIOLET, BLUE = (255, 255, 255), (226, 140, 158), (232, 188, 74), (154, 128, 198), (108, 126, 190)
PAD, REED = (150, 186, 140), (170, 188, 128)
STILL, FLOWING = ("pond", "lake"), ("river", "creek")

# key, picture, columns across, (coldest, warmest), where: float, stand (in shallow water) or bank, in or by which waters, weight, what it gives, food
PLANTS = [
    ("water_lily", "lily_white", 1.6, (2, 40), "float", STILL, 5, "", False),
    ("rose_lily", "lily_rose", 1.6, (8, 40), "float", STILL, 3, "", False),
    ("yellow_pond_lily", "lily_gold", 1.5, (-2, 24), "float", STILL + ("river",), 3, "", False),
    ("giant_lily", "lily_giant", 2.3, (19, 60), "float", STILL, 5, "", False),
    ("water_hyacinth", "hyacinth", 1.5, (15, 60), "float", STILL + ("river",), 3, "", False),
    ("duckweed", "duckweed", 1.5, (0, 32), "float", STILL, 2, "", False),
    ("water_crowfoot", "crowfoot", 1.4, (-4, 22), "float", ("river",), 3, "", False),
    ("common_reed", "reeds", 1.9, (-6, 34), "stand", STILL + ("river",), 7, "", False),
    ("bulrush", "bulrush", 1.8, (-4, 32), "stand", STILL + ("river",), 5, "", False),
    ("papyrus", "papyrus", 2.0, (18, 60), "stand", STILL + ("river",), 6, "", False),
    ("lotus", "lotus", 1.8, (11, 60), "stand", STILL, 4, "", True),
    ("arrowhead", "arrowhead", 1.4, (4, 34), "stand", STILL + ("river",), 2, "", True),
    ("watercress", "cress", 1.3, (-2, 26), "stand", ("creek",), 5, "", True),
    ("water_crowfoot", "crowfoot", 1.4, (-4, 22), "stand", ("creek",), 4, "", False),
    ("jade_lotus", "lotus_jade", 1.7, (6, 60), "stand", STILL, 0.6, "mana_root", False),
    ("common_reed", "reeds", 1.9, (-6, 34), "bank", STILL + ("river",), 4, "", False),
    ("rushes", "rushes", 1.5, (-10, 34), "bank", STILL + FLOWING, 4, "fibre", False),
    ("yellow_iris", "iris_gold", 1.5, (2, 26), "bank", STILL + FLOWING, 3, "", False),
    ("blue_iris", "iris_blue", 1.5, (4, 30), "bank", STILL + FLOWING, 2, "", False),
    ("marsh_marigold", "marigold", 1.3, (-6, 18), "bank", STILL + ("creek",), 4, "", False),
    ("horsetail", "horsetail", 1.4, (-12, 24), "bank", STILL + FLOWING, 3, "", False),
    ("butterbur", "butterbur", 1.7, (-2, 22), "bank", FLOWING, 3, "", False),
    ("water_mint", "mint", 1.3, (0, 30), "bank", STILL + FLOWING, 2, "healing_herb", False),
    ("sweet_flag", "sweet_flag", 1.5, (2, 34), "bank", STILL, 2, "healing_herb", False),
    ("cotton_grass", "cotton_grass", 1.4, (-20, 5), "bank", STILL + FLOWING, 5, "", False),
]


def rows() -> list[dict]:
    """The table for the game, by the fields of ``flora.json``."""
    return [{"key": key, "kind": "water", "tree": False, "habitats": [], "temp": list(temp), "picture": picture, "size": size, "gives": gives, "food": food,
             "where": where, "waters": list(waters), "weight": weight} for key, picture, size, temp, where, waters, weight, gives, food in PLANTS]


def _pad(s: Sketch, x: float, y: float, r: float, colour: tuple = PAD, turn: float = 0.6) -> None:
    """A round leaf that lies on the water, with its notch."""
    s.dab(x, y, r + 0.014, SUMI, 200, 0.5), s.dab(x, y - 0.004, r, colour, 255, 0.5)
    s.line([(x, y), (x + math.cos(turn) * r, y + math.sin(turn) * r * 0.5)], 0.022, 0.034, (208, 226, 238), 255)
    for k in (1.9, 3.2, 4.4):
        s.line([(x, y), (x + math.cos(turn + k) * r * 0.75, y + math.sin(turn + k) * r * 0.37)], 0.009, 0.005, PINE, 170)


def _bloom(s: Sketch, x: float, y: float, r: float, colour: tuple, heart: tuple = GOLD) -> None:
    """A cup of pointed petals, seen from the side."""
    for a in (-1.25, 1.25, -0.8, 0.8, -0.38, 0.38, 0.0):
        tip = (x + math.sin(a) * r, y - math.cos(a) * r * 0.95)
        mid = (x + math.sin(a) * r * 0.6, y - math.cos(a) * r * 0.45)
        s.line([(x, y), mid, tip], r * 0.52, r * 0.16, SUMI, 225)
        s.line([(x, y), mid, (x + (tip[0] - x) * 0.93, y + (tip[1] - y) * 0.93)], r * 0.40, r * 0.09, colour, 255)
    s.dab(x, y - r * 0.18, r * 0.22, heart, 255, 0.8)


def _lily(s: Sketch, colour: tuple) -> None:
    turn = s.seed * 1.3
    for k, (x, y, r) in enumerate(((0.27, 0.80, 0.16), (0.72, 0.77, 0.15), (0.50, 0.90, 0.17), (0.50, 0.68, 0.11))):
        _pad(s, x + s.rng.uniform(-0.03, 0.03), y + s.rng.uniform(-0.015, 0.015), r, PAD if (k + s.seed) % 2 else SAGE, turn + k * 1.7)
    _bloom(s, 0.42 + 0.05 * (s.seed % 3), 0.80, 0.15, colour)
    if s.seed % 2:
        _bloom(s, 0.74, 0.75, 0.10, colour)


def _lily_gold(s: Sketch) -> None:
    for k, (x, y, r) in enumerate(((0.28, 0.80, 0.17), (0.71, 0.80, 0.18), (0.48, 0.91, 0.14))):
        _pad(s, x, y, r, MOSS if k % 2 else PAD, s.seed + k * 2.0)
    for x, y in ((0.44, 0.66), (0.62, 0.62))[: 1 + s.seed % 2]:
        s.line([(x + 0.02, 0.82), (x, y)], 0.020, 0.014, MOSS), s.dab(x, y, 0.072, SUMI, 230, 0.85), s.dab(x, y, 0.058, GOLD, 255, 0.85)
        s.dab(x, y - 0.012, 0.022, OCHRE, 255, 0.7)


def _lily_giant(s: Sketch) -> None:
    """Trays with a rim, large enough to carry a child."""
    for x, y, r in ((0.31, 0.74, 0.24), (0.70, 0.84, 0.25)):
        s.dab(x, y + 0.026, r + 0.012, (150, 98, 96), 250, 0.45), s.dab(x, y, r + 0.012, SUMI, 220, 0.45), s.dab(x, y - 0.002, r, PAD, 255, 0.45)
        for k in range(7):
            a = k * 0.9 + s.seed
            s.line([(x, y), (x + math.cos(a) * r * 0.85, y + math.sin(a) * r * 0.38)], 0.010, 0.005, PINE, 185)
    if s.seed % 2 == 0:
        _bloom(s, 0.55, 0.70, 0.13, ROSE if s.seed else WHITE)


def _hyacinth(s: Sketch) -> None:
    for k in range(6):
        x = 0.20 + 0.12 * k
        s.line([(x, 0.90), (x + (k - 2.5) * 0.02, 0.76)], 0.040, 0.030, SAGE)
        s.dab(x + (k - 2.5) * 0.025, 0.72 + 0.03 * (k % 2), 0.075, SUMI, 210, 0.85), s.dab(x + (k - 2.5) * 0.025, 0.72 + 0.03 * (k % 2), 0.062, MOSS if k % 2 else PAD, 255, 0.85)
    for x in (0.38, 0.62)[: 1 + s.seed % 2]:
        s.line([(x, 0.76), (x, 0.44)], 0.018, 0.010, MOSS)
        for k in range(9):
            s.dab(x + (0.045 if k % 2 else -0.045) * (1 - k / 14), 0.68 - 0.030 * k, 0.042 - 0.0016 * k, VIOLET if k % 3 else (190, 170, 222), 250)


def _duckweed(s: Sketch) -> None:
    for _ in range(34):
        a, d = s.rng.uniform(0, 2 * math.pi), math.sqrt(s.rng.uniform(0, 1))
        x, y = 0.5 + math.cos(a) * d * 0.40, 0.80 + math.sin(a) * d * 0.14
        s.dab(x, y + 0.005, 0.028, PINE, 220, 0.6), s.dab(x, y, 0.023, (166, 200, 122), 255, 0.6)


def _crowfoot(s: Sketch) -> None:
    """Green threads that the current combs, with white flowers on them."""
    for k in range(7):
        y = 0.68 + 0.036 * k
        s.line([(0.14 + s.rng.uniform(0, 0.12), y), (0.42, y + 0.022), (0.66, y - 0.014), (0.88 - s.rng.uniform(0, 0.12), y + 0.012)], 0.028, 0.010, MOSS if k % 2 else SAGE, 225)
    for k in range(8):
        x, y = 0.20 + 0.085 * k, 0.70 + 0.17 * ((k * 5 + s.seed) % 4) / 3
        s.dab(x, y, 0.042, SUMI, 190, 0.8), s.dab(x, y, 0.034, WHITE, 255, 0.8), s.dab(x, y, 0.013, GOLD, 255)


def _blades(s: Sketch, many: int, low: float, high: float, colour: tuple, wide: float = 0.034, spread: float = 0.6) -> list:
    """Upright leaves from the water; returns their tips."""
    tips = []
    for k in range(many):
        t = k / (many - 1) - 0.5
        x, top = 0.5 + t * spread, s.rng.uniform(high, low)
        tip = (x + t * 0.16 + s.rng.uniform(-0.02, 0.02), top)
        s.line([(x, 0.92), (x + t * 0.03, (0.92 + top) / 2), tip], wide, 0.012, colour, 230)
        s.line([(x + 0.010, 0.92), (x + 0.010 + t * 0.03, (0.92 + top) / 2), tip], 0.014, 0.006, alpha=200)
        tips.append(tip)
    return tips


def _reeds(s: Sketch) -> None:
    """Tall stalks with brown plumes that all nod with the wind."""
    side = 1 if s.seed % 2 else -1
    for k, (x, y) in enumerate(_blades(s, 7, 0.32, 0.14, REED)):
        for j in (0.40, 0.62):
            at = 0.92 + (y - 0.92) * j
            s.line([(x, at), (x + side * 0.07, at - 0.07), (x + side * 0.14, at - 0.03)], 0.026, 0.008, REED if k % 2 else SAGE, 225)
        if k % 2 == 0 or k == 3:
            s.line([(x, y + 0.05), (x + side * 0.03, y - 0.03), (x + side * 0.09, y + 0.01)], 0.056, 0.020, (170, 132, 104), 235)
            s.line([(x, y + 0.04), (x + side * 0.03, y - 0.03), (x + side * 0.09, y + 0.01)], 0.014, 0.007, alpha=190, dry=0.2)


def _bulrush(s: Sketch) -> None:
    """Brown clubs on straight stems."""
    _blades(s, 7, 0.50, 0.30, SAGE, 0.040)
    for k in range(3):
        x, top = 0.34 + 0.16 * k + s.rng.uniform(-0.02, 0.02), 0.16 + 0.09 * ((k + s.seed) % 3)
        s.line([(x, 0.92), (x, top)], 0.018, 0.010)
        s.line([(x, top + 0.21), (x, top + 0.06)], 0.078, 0.074, SUMI), s.line([(x, top + 0.20), (x, top + 0.07)], 0.056, 0.052, (150, 98, 64), 255)


def _papyrus(s: Sketch) -> None:
    """Bare stems with a mop of threads."""
    for k in range(5):
        t = k / 4 - 0.5
        x, y = 0.5 + t * 0.62, 0.24 + 0.10 * ((k * 2 + s.seed) % 3)
        s.line([(0.5 + t * 0.36, 0.93), (0.5 + t * 0.44, 0.6), (x, y)], 0.030, 0.018, MOSS), s.line([(0.51 + t * 0.36, 0.93), (0.51 + t * 0.44, 0.6), (x, y)], 0.012, 0.007, alpha=200)
        for j in range(9):
            a = -1.7 + 3.4 * j / 8
            s.line([(x, y), (x + math.sin(a) * 0.08, y - math.cos(a) * 0.10), (x + math.sin(a) * 0.15, y - math.cos(a) * 0.09 + 0.02)], 0.016, 0.007, REED if j % 2 else MOSS, 235)


def _lotus(s: Sketch, colour: tuple, leaf: tuple) -> None:
    """Round leaves and flowers that stand above the water."""
    for k, (x, y, r) in enumerate(((0.24, 0.62, 0.16), (0.74, 0.66, 0.17), (0.50, 0.78, 0.15))):
        x += s.rng.uniform(-0.03, 0.03)
        s.line([(0.5 + (x - 0.5) * 0.7, 0.93), (x, y)], 0.022, 0.014, MOSS)
        s.dab(x, y, r + 0.014, SUMI, 215, 0.52), s.dab(x, y - 0.003, r, leaf, 255, 0.52), s.dab(x, y - 0.010, r * 0.2, SAGE, 230, 0.5)
        for j in range(6):
            a = j * 1.05 + s.seed
            s.line([(x, y - 0.01), (x + math.cos(a) * r * 0.85, y + math.sin(a) * r * 0.43)], 0.008, 0.005, PINE, 175)
    x, y = 0.46 + 0.04 * (s.seed % 3), 0.42
    s.line([(0.5, 0.92), (x, y)], 0.024, 0.016, MOSS), _bloom(s, x, y, 0.19, colour)
    if s.seed % 2:                                          # a bud
        s.line([(0.62, 0.90), (0.70, 0.46)], 0.018, 0.012, MOSS), s.dab(0.70, 0.43, 0.055, SUMI, 225, 1.35), s.dab(0.70, 0.43, 0.043, colour, 255, 1.4)


def _arrowhead(s: Sketch) -> None:
    for k in range(5):
        t = k / 4 - 0.5
        x, y = 0.5 + t * 0.62, 0.52 + abs(t) * 0.22 + s.rng.uniform(-0.03, 0.03)
        s.line([(0.5 + t * 0.2, 0.92), (x, y)], 0.020, 0.012, MOSS)
        for part in ([(x, y - 0.17), (x - 0.075, y + 0.02), (x - 0.085, y + 0.11), (x, y + 0.02)], [(x, y - 0.17), (x + 0.075, y + 0.02), (x + 0.085, y + 0.11), (x, y + 0.02)]):
            s.patch(part, MOSS if k % 2 else SAGE), s.line(part[:3], 0.013, 0.009)
    s.line([(0.5, 0.90), (0.52, 0.24)], 0.018, 0.010, MOSS)
    for k in range(5):
        x, y = 0.52 + (0.055 if k % 2 else -0.055), 0.50 - 0.055 * k
        s.dab(x, y, 0.044, SUMI, 200), s.dab(x, y, 0.035, WHITE, 255), s.dab(x, y, 0.012, (150, 90, 120), 255)


def _cress(s: Sketch) -> None:
    """A thick cushion of small round leaves with white flowers on top, fresh green, so that one sees it can be eaten."""
    s.dab(0.5, 0.84, 0.36, PINE, 190, 0.36)
    for k in range(30):
        a, d = k * 2.4, math.sqrt((k + 0.5) / 30)
        x, y = 0.5 + math.cos(a) * d * 0.36, 0.78 + math.sin(a) * d * 0.15 - 0.05 * (1 - d)
        s.dab(x, y + 0.008, 0.052, SUMI, 200, 0.8), s.dab(x, y, 0.045, (140, 190, 106) if k % 3 else (176, 212, 134), 255, 0.8)
    for k in range(5 + s.seed):
        x, y = 0.26 + 0.075 * k, 0.62 + 0.05 * ((k + s.seed) % 3)
        for j in range(3):
            s.dab(x + 0.022 * (j - 1), y - 0.018 * (j % 2), 0.020, WHITE, 255)


def _rushes(s: Sketch) -> None:
    """A dark tuft, round and stiff as needles."""
    for k in range(13):
        t = k / 12 - 0.5
        tip = (0.5 + t * 0.78, 0.24 + abs(t) * 0.34 + s.rng.uniform(-0.05, 0.05))
        s.line([(0.5 + t * 0.20, 0.93), (0.5 + t * 0.42, 0.6), tip], 0.026, 0.008, PINE if k % 2 else MOSS, 235)
        if k % 3 == s.seed % 3:
            at = 0.5 + t * 0.62, 0.42 + abs(t) * 0.2
            s.dab(*at, 0.030, CLAY, 245), s.dab(at[0] + 0.01, at[1] + 0.008, 0.014, SUMI, 200)


def _iris(s: Sketch, colour: tuple) -> None:
    _blades(s, 7, 0.52, 0.36, MOSS, 0.052, 0.44)
    for k in range(2 + s.seed % 2):
        x, y = 0.34 + 0.17 * k, 0.26 + 0.07 * ((k + s.seed) % 2)
        s.line([(0.42 + 0.08 * k, 0.9), (x, y)], 0.020, 0.012, MOSS)
        for a in (-1.9, 1.9, 0.0, -0.75, 0.75):
            tip = (x + math.sin(a) * 0.105, y - math.cos(a) * 0.085)
            s.line([(x, y), tip], 0.058, 0.030, SUMI, 220), s.line([(x, y), tip], 0.044, 0.020, colour, 255)
        s.dab(x, y + 0.008, 0.018, OCHRE if colour == GOLD else GOLD, 255)


def _marigold(s: Sketch) -> None:
    for k in range(8):
        x, y = 0.22 + 0.08 * k, 0.80 + 0.05 * (k % 2)
        s.dab(x, y, 0.088, SUMI, 200, 0.75), s.dab(x, y, 0.076, PINE if k % 3 == 0 else MOSS, 255, 0.75)
    for k in range(6):
        x, y = 0.24 + 0.105 * k, 0.62 + 0.08 * ((k * 2 + s.seed) % 3) / 2
        s.line([(x, 0.80), (x, y)], 0.014, 0.010, MOSS), s.dab(x, y, 0.062, SUMI, 225, 0.8), s.dab(x, y, 0.051, (244, 200, 62), 255, 0.8), s.dab(x, y, 0.018, OCHRE, 255)


def _horsetail(s: Sketch) -> None:
    """Little firs of whorled needles."""
    for k in range(5):
        x, top = 0.22 + 0.14 * k, 0.26 + 0.11 * ((k * 2 + s.seed) % 3)
        s.line([(x, 0.93), (x, top)], 0.020, 0.010, PINE)
        for j in range(6):
            y = top + 0.05 + j * (0.86 - top) / 6
            w = 0.028 + 0.012 * j
            s.line([(x - w, y - w * 0.7), (x, y), (x + w, y - w * 0.7)], 0.016, 0.008, MOSS if j % 2 else SAGE, 240)


def _butterbur(s: Sketch) -> None:
    """Leaves like parasols close above the ground."""
    for k, (x, y, r) in enumerate(((0.26, 0.60, 0.19), (0.75, 0.62, 0.18), (0.50, 0.48, 0.18), (0.48, 0.76, 0.20))):
        x += s.rng.uniform(-0.03, 0.03)
        s.line([(0.5, 0.94), (x, y)], 0.032, 0.022, (188, 128, 128))
        s.dab(x, y, r + 0.014, SUMI, 215, 0.62), s.dab(x, y - 0.003, r, SAGE if k % 2 else MOSS, 255, 0.62)
        for a in (0.5, 1.5, 2.6, 3.7, 4.7, 5.7):
            s.line([(x, y + r * 0.2), (x + math.cos(a) * r * 0.85, y + math.sin(a) * r * 0.5)], 0.010, 0.005, PINE, 180)


def _mint(s: Sketch) -> None:
    for k in range(5):
        x, top = 0.24 + 0.13 * k, 0.40 + 0.07 * ((k + s.seed) % 3)
        s.line([(0.5 + (x - 0.5) * 0.7, 0.93), (x, top)], 0.018, 0.010, (150, 98, 110))
        for j in range(3):
            y = top + 0.12 + 0.12 * j
            for side in (-1, 1):
                s.line([(x, y), (x + side * 0.075, y - 0.02)], 0.050, 0.014, MOSS if j % 2 else SAGE, 250), s.line([(x, y), (x + side * 0.075, y - 0.02)], 0.009, 0.005, alpha=190)
        s.dab(x, top, 0.052, VIOLET, 250, 0.9), s.dab(x - 0.014, top - 0.014, 0.018, (206, 188, 230), 250)


def _sweet_flag(s: Sketch) -> None:
    _blades(s, 9, 0.44, 0.18, SAGE, 0.044, 0.5)
    for x, side in ((0.42, -1), (0.60, 1)):
        s.line([(x, 0.60), (x + side * 0.12, 0.46)], 0.052, 0.026, SUMI), s.line([(x, 0.60), (x + side * 0.115, 0.465)], 0.036, 0.016, (212, 190, 96), 255)


def _cotton_grass(s: Sketch) -> None:
    for k in range(8):
        t = k / 7 - 0.5
        x, y = 0.5 + t * 0.74, 0.32 + 0.12 * ((k * 3 + s.seed) % 4) / 3
        s.line([(0.5 + t * 0.4, 0.93), (x - t * 0.06, 0.6), (x, y)], 0.016, 0.009, MOSS)
        s.dab(x, y + 0.012, 0.062, (150, 154, 160), 210), s.dab(x, y, 0.054, WHITE, 255), s.dab(x, y + 0.045, 0.018, CLAY, 230)


PAINTERS = {
    "lily_white": lambda s: _lily(s, WHITE), "lily_rose": lambda s: _lily(s, ROSE), "lily_gold": _lily_gold, "lily_giant": _lily_giant, "hyacinth": _hyacinth,
    "duckweed": _duckweed, "crowfoot": _crowfoot, "reeds": _reeds, "bulrush": _bulrush, "papyrus": _papyrus, "lotus": lambda s: _lotus(s, ROSE, PAD),
    "lotus_jade": lambda s: _lotus(s, (150, 214, 190), (160, 196, 178)), "arrowhead": _arrowhead, "cress": _cress, "rushes": _rushes, "iris_gold": lambda s: _iris(s, GOLD),
    "iris_blue": lambda s: _iris(s, BLUE), "marigold": _marigold, "horsetail": _horsetail, "butterbur": _butterbur, "mint": _mint, "sweet_flag": _sweet_flag,
    "cotton_grass": _cotton_grass,
}


def plant(shape: str, size: int, seed: int):
    s = Sketch(size, seed)
    PAINTERS[shape](s)
    return s.done()
