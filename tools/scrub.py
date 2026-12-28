"""The scrub of the Godot game: plain bushes, brush and tufts of grass that fill the land between what is of use, and pictures for what can be eaten.

Painted with the same hand as the other plants, see ``gameui/brush.py``. ``build_godot.py`` puts the pictures on the sheet and writes ``data/scrub.json``,
``build_strokes.py`` writes their strokes.
"""
from __future__ import annotations

import math

from gameui.brush import CLAY, MOSS, OCHRE, PINE, PLUM, SAGE, STRAW, SUMI, Sketch, _cloud

GREY = (198, 206, 190)
RED, BLUE, GOLD = (190, 74, 66), (84, 98, 158), (222, 178, 74)

# key, picture, columns across, (coldest, warmest), {habitat: weight}
SCRUB = [
    ("elder_brush", "bush", 1.7, (0, 24), {"forest_broadleaf": 3, "hills": 2, "grassland": 1, "shrubland": 1}),
    ("willow_scrub", "bush_grey", 1.7, (-12, 20), {"marsh": 3, "taiga": 2, "swamp": 1, "tundra": 1}),
    ("saltbush", "bush_grey", 1.4, (4, 60), {"desert_rock": 3, "desert_sand": 2, "badlands": 3}),
    ("vine_thicket", "bush", 1.9, (16, 60), {"jungle": 3, "swamp": 2, "mangrove": 3}),
    ("briar", "briar", 1.7, (0, 28), {"forest_broadleaf": 2, "forest_conifer": 2, "hills": 2, "shrubland": 2}),
    ("saplings", "sapling", 1.7, (-4, 30), {"forest_broadleaf": 2, "hills": 1, "jungle": 1, "swamp": 1}),
    ("bracken", "bracken", 1.5, (-4, 60), {"forest_broadleaf": 3, "forest_conifer": 4, "taiga": 2, "jungle": 3, "hills": 1}),
    ("tall_grass", "tussock", 1.4, (-4, 60), {"grassland": 9, "hills": 4, "forest_broadleaf": 1, "marsh": 3, "swamp": 2, "mangrove": 1, "savanna": 2}),
    ("dry_grass", "tussock_dry", 1.4, (-10, 60), {"savanna": 7, "shrubland": 4, "badlands": 3, "desert_sand": 3, "desert_rock": 2, "mountain": 3, "tundra": 3, "grassland": 2}),
    ("gorse", "gorse", 1.6, (2, 26), {"shrubland": 4, "hills": 3, "grassland": 1, "mountain": 1}),
    ("dwarf_pine", "dwarf_pine", 1.7, (-20, 14), {"taiga": 3, "forest_conifer": 3, "mountain": 4, "tundra": 1}),
    ("moor_heath", "heath", 1.5, (-20, 14), {"tundra": 5, "mountain": 2, "hills": 2, "taiga": 2, "marsh": 1}),
    ("dead_brush", "twigs", 1.5, (6, 60), {"desert_rock": 3, "desert_sand": 2, "badlands": 3, "savanna": 1, "shrubland": 1}),
    ("camel_thorn", "twigs", 1.7, (14, 60), {"savanna": 3, "shrubland": 2}),
    ("giant_leaf", "leaves", 1.8, (16, 60), {"jungle": 4, "swamp": 2, "mangrove": 2}),
]
# what can be eaten shows it
EDIBLE = {"hazel": "berry_brown", "juniper": "berry_blue", "blueberry": "berry_blue", "fisher_berry": "berry_blue", "cranberry": "berry_red", "prickle_berry": "berry_red",
          "wild_strawberry": "berry_red", "sun_berry": "berry_gold", "prickly_pear": "pear", "muck_root": "tuber", "bloated_tuber": "tuber", "whip_vine": "tuber"}


def rows() -> list[dict]:
    """The table for the game, by the fields of ``flora.json``."""
    return [{"key": key, "kind": "shrub", "tree": False, "habitats": where, "temp": list(temp), "picture": picture, "size": size, "gives": "", "food": False}
            for key, picture, size, temp, where in SCRUB]


def _bush(s: Sketch, colour: tuple, second: tuple) -> None:
    """Low and wide, three or four pads of leaves on short stems."""
    for x in (0.34, 0.5, 0.68):
        s.line([(0.5 + (x - 0.5) * 0.5, 0.92), (x, 0.74)], 0.022, 0.010)
    many = 3 + s.seed % 2
    for k in range(many):
        x = 0.5 + (k - (many - 1) / 2) * 0.5 / many + s.rng.uniform(-0.03, 0.03)
        _cloud(s, x, 0.76 - 0.12 * (1 - abs(x - 0.5) * 3) + s.rng.uniform(-0.03, 0.03), s.rng.uniform(0.15, 0.20), second if k % 2 else colour, 7)


def _briar(s: Sketch) -> None:
    """Canes that arch over each other."""
    s.dab(0.5, 0.80, 0.34, SAGE, 150, 0.42)
    for k in range(6):
        side = 1 if k % 2 else -1
        x, far, high = 0.20 + 0.12 * k, s.rng.uniform(0.24, 0.36), s.rng.uniform(0.50, 0.68)
        x = x if side > 0 or k > 2 else x + 0.22
        cane = [(x, 0.92), (x + side * far * 0.12, high + 0.10), (x + side * far * 0.45, high), (x + side * far * 0.85, high + 0.07), (x + side * far * 1.05, 0.86)]
        s.line(cane, 0.024, 0.009, alpha=220, dry=0.1)
        for t in (0.3, 0.5, 0.7):
            at = 1 + 2 * t
            i = min(3, int(at))
            px, py = (cane[i][a] + (cane[i + 1][a] - cane[i][a]) * (at - i) for a in (0, 1))
            s.dab(px, py - 0.02, 0.045, MOSS, 230, 0.7)
            s.line([(px, py), (px + 0.012 * side, py - 0.05)], 0.010, 0.006, alpha=190)


def _sapling(s: Sketch) -> None:
    """Two or three young trees, thin as a finger."""
    for k in range(2 + s.seed % 2):
        x = 0.32 + 0.19 * k + s.rng.uniform(-0.04, 0.04)
        top = s.rng.uniform(0.20, 0.42)
        lean = s.rng.uniform(-0.05, 0.05)
        s.line([(x, 0.93), (x + lean * 0.4, 0.66), (x + lean, top)], 0.024, 0.009)
        for j in range(4):
            y = top + 0.03 + 0.10 * j
            side = 1 if (j + k) % 2 else -1
            s.dab(x + lean * (1 - j / 5) + side * 0.055, y, 0.062, SAGE if j % 2 else MOSS, 215, 0.75)
            s.dab(x + lean * (1 - j / 5) + side * 0.085, y + 0.02, 0.016, SUMI, 190, 0.8)


def _bracken(s: Sketch) -> None:
    """Fronds that bow outwards, with their leaflets."""
    for k in range(5):
        a = -1.05 + 0.52 * k + s.rng.uniform(-0.08, 0.08)
        far = s.rng.uniform(0.38, 0.46)
        tip = (0.5 + math.sin(a) * far, 0.90 - math.cos(a) * far * 1.15 + abs(a) * 0.08)
        mid = (0.5 + math.sin(a) * far * 0.45, 0.90 - math.cos(a) * far * 0.80 - 0.04)
        s.line([(0.5, 0.92), mid, tip], 0.085, 0.022, MOSS if k % 2 else SAGE, 190)
        s.line([(0.5, 0.92), mid, tip], 0.018, 0.007, alpha=215)
        for t in (0.35, 0.55, 0.75, 0.9):
            x = (1 - t) ** 2 * 0.5 + 2 * t * (1 - t) * mid[0] + t * t * tip[0]
            y = (1 - t) ** 2 * 0.92 + 2 * t * (1 - t) * mid[1] + t * t * tip[1]
            w = 0.075 * (1.15 - t)
            s.line([(x - w, y - w * 0.2), (x, y), (x + w, y - w * 0.2)], 0.013, 0.006, alpha=180)


def _tussock(s: Sketch, colour: tuple) -> None:
    """A tuft of grass."""
    s.dab(0.5, 0.88, 0.22, colour, 150, 0.35)
    for k in range(9):
        x = 0.5 + (k - 4) * 0.035
        lean = (k - 4) * 0.075 + s.rng.uniform(-0.04, 0.04)
        top = 0.90 - s.rng.uniform(0.30, 0.52) * (1 - abs(k - 4) * 0.07)
        blade = [(x, 0.92), (x + lean * 0.3, (0.9 + top) / 2), (x + lean, top)]
        s.line(blade, 0.040, 0.012, colour, 200)
        if k % 2 == s.seed % 2:
            s.line(blade, 0.019, 0.006, alpha=205, dry=0.1)


def _gorse(s: Sketch) -> None:
    _bush(s, MOSS, SAGE)
    for _ in range(12):
        s.dab(s.rng.uniform(0.24, 0.76), s.rng.uniform(0.52, 0.84), 0.028, GOLD, 245, 0.8)


def _dwarf_pine(s: Sketch) -> None:
    """A pine that the wind keeps down: boughs that lie one over the other."""
    lean = 1 if s.seed % 2 else -1
    s.line([(0.5 - 0.05 * lean, 0.93), (0.5 + 0.06 * lean, 0.74), (0.5 + 0.20 * lean, 0.60)], 0.050, 0.018, dry=0.1)
    s.line([(0.5, 0.82), (0.5 - 0.24 * lean, 0.70)], 0.028, 0.012)
    for x, y, r in ((0.22, 0.58, 0.17), (-0.24, 0.68, 0.16), (0.0, 0.54, 0.16), (0.14, 0.76, 0.14)):
        x = 0.5 + x * lean
        s.dab(x, y, r, PINE, 215, 0.5)
        for k in range(6):
            at = x + r * (k / 2.5 - 1) * 0.85
            s.line([(at, y + 0.035), (at + (k - 2.5) * 0.008, y - 0.045)], 0.018, 0.007, alpha=215)


def _heath(s: Sketch) -> None:
    """Two or three low cushions, dark green below and purple with flowers above. No row of stalks: small as it is shown, that looks like writing."""
    many = 2 + s.seed % 2
    for k in range(many):
        x, r = 0.5 + (k - (many - 1) / 2) * 0.56 / many + s.rng.uniform(-0.03, 0.03), s.rng.uniform(0.17, 0.21)
        y = 0.78 + 0.05 * (k % 2)
        s.dab(x, y + 0.05, r, PINE, 235, 0.55)
        s.dab(x, y - 0.03, r * 0.9, (196, 164, 196), 235, 0.6)
        for _ in range(9):
            s.dab(x + s.rng.uniform(-0.85, 0.85) * r, y - 0.03 + s.rng.uniform(-0.5, 0.3) * r, 0.022, (146, 84, 136), 245, 0.9)
        for _ in range(4):
            s.dab(x + s.rng.uniform(-0.8, 0.8) * r, y + 0.10 + s.rng.uniform(-0.03, 0.02), 0.030, SUMI, 200, 0.7)


def _twigs(s: Sketch) -> None:
    """Brush without leaves."""
    s.dab(0.5, 0.86, 0.28, CLAY, 110, 0.3)
    for k in range(6):
        lean = (k - 2.5) * 0.13 + s.rng.uniform(-0.03, 0.03)
        top = 0.40 + abs(k - 2.5) * 0.07 + s.rng.uniform(-0.05, 0.05)
        knee = (0.5 + lean * 0.5, 0.70)
        s.line([(0.5 + lean * 0.1, 0.92), knee, (0.5 + lean, top)], 0.024, 0.007, alpha=225, dry=0.12)
        for side in (-1, 1):
            s.line([knee, (0.5 + lean * 0.8 + side * 0.08, (0.70 + top) / 2 - 0.02)], 0.013, 0.006, alpha=195)
        if (k + s.seed) % 3 == 0:
            s.dab(0.5 + lean, top + 0.03, 0.04, OCHRE, 215, 0.7)


def _leaves(s: Sketch) -> None:
    """Leaves as large as a shield."""
    for k, a in enumerate((-1.15, 1.15, -0.6, 0.6, 0.0)):
        a += s.rng.uniform(-0.12, 0.12)
        far = s.rng.uniform(0.34, 0.44)
        x, y = 0.5 + math.sin(a) * far * 0.8, 0.88 - math.cos(a) * far - 0.06
        s.line([(0.5, 0.93), (0.5 + math.sin(a) * far * 0.3, y + 0.18), (x, y)], 0.020, 0.012, alpha=215)
        nx, ny = math.sin(a) * 0.16, -math.cos(a) * 0.10 + 0.06
        s.line([(x - nx * 0.7, y - ny * 0.7), (x, y), (x + nx, y + ny)], 0.17, 0.05, MOSS if k % 2 else SAGE, 240)
        s.line([(x - nx * 0.7, y - ny * 0.7), (x, y), (x + nx, y + ny)], 0.014, 0.007, alpha=205)


def _berry(s: Sketch, colour: tuple) -> None:
    """A bush whose fruit shows from afar."""
    _bush(s, SAGE, SAGE)
    for k in range(8):
        x, y = 0.24 + 0.075 * k + s.rng.uniform(-0.02, 0.02), 0.65 + 0.14 * ((k * 5 + s.seed) % 3) / 2 + s.rng.uniform(-0.02, 0.02)
        s.dab(x, y, 0.050, SUMI, 235), s.dab(x - 0.004, y - 0.005, 0.038, colour, 255), s.dab(x - 0.014, y - 0.016, 0.010, (255, 255, 255), 235)


def _pear(s: Sketch) -> None:
    """Cactus pads with red fruit on their rims."""
    for x, y, r in ((0.5, 0.74, 0.17), (0.33, 0.52, 0.14), (0.67, 0.50, 0.15)):
        s.dab(x, y, r + 0.018, SUMI, 235, 1.1), s.dab(x, y, r - 0.004, SAGE, 255, 1.1)
        for k in range(5):
            s.dab(x + r * 0.5 * math.cos(k * 1.3 + s.seed), y + r * 0.55 * math.sin(k * 1.3 + s.seed), 0.011, SUMI, 200)
    for x, y in ((0.27, 0.36), (0.38, 0.35), (0.62, 0.33), (0.73, 0.34), (0.80, 0.42)):
        s.dab(x, y, 0.042, SUMI, 235), s.dab(x, y - 0.003, 0.032, RED, 255)


def _tuber(s: Sketch) -> None:
    """Leaves over a root that shows out of the ground."""
    for k in range(5):
        a = -0.9 + 0.45 * k + s.rng.uniform(-0.1, 0.1)
        tip = (0.5 + math.sin(a) * 0.32, 0.66 - math.cos(a) * 0.36)
        s.line([(0.5, 0.70), (0.5 + math.sin(a) * 0.13, 0.66 - math.cos(a) * 0.22), tip], 0.085, 0.03, MOSS if k % 2 else SAGE, 225)
        s.line([(0.5, 0.70), (0.5 + math.sin(a) * 0.13, 0.66 - math.cos(a) * 0.22), tip], 0.016, 0.007, alpha=205)
    for x, r in ((0.40, 0.095), (0.61, 0.085), (0.50, 0.125)):
        s.dab(x, 0.82, r + 0.016, SUMI, 235, 0.85), s.dab(x, 0.815, r, (226, 184, 140), 255, 0.85)
        s.line([(x - r * 0.5, 0.80), (x + r * 0.3, 0.79)], 0.010, 0.006, alpha=150)


PAINTERS = {
    "bush": lambda s: _bush(s, SAGE, MOSS), "bush_grey": lambda s: _bush(s, GREY, (212, 214, 196)), "briar": _briar, "sapling": _sapling, "bracken": _bracken,
    "tussock": lambda s: _tussock(s, SAGE), "tussock_dry": lambda s: _tussock(s, STRAW), "gorse": _gorse, "dwarf_pine": _dwarf_pine, "heath": _heath, "twigs": _twigs,
    "leaves": _leaves, "berry_red": lambda s: _berry(s, RED), "berry_blue": lambda s: _berry(s, BLUE), "berry_gold": lambda s: _berry(s, GOLD),
    "berry_brown": lambda s: _berry(s, (176, 124, 78)), "pear": _pear, "tuber": _tuber,
}


def plant(shape: str, size: int, seed: int):
    s = Sketch(size, seed)
    PAINTERS[shape](s)
    return s.done()
