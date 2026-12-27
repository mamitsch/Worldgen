"""The elements as pictures of their own, painted once and laid between the paper and any creature that is steeped in one.

Recipes as ``build_strokes.py`` writes them. Points are parts of the picture, y down; creatures stand at y 0.955 and most fill the lower two thirds.
"""
from __future__ import annotations

import math

SUMI = (34, 32, 40)


def _flat(points) -> list:
    return [round(v, 3) for p in points for v in p]


def _line(points, wide: float, thin: float, colour: tuple, alpha: int = 255) -> list:
    return [_flat(points), wide, thin, *colour, alpha]


def _dot(x: float, y: float, r: float, colour: tuple) -> list:
    return _line([(x, y)], r, r, colour)


def _part(back: tuple, belly: tuple, limbs: list, melt: float = 0.03, fur: float = 0.0, wash: float = 0.95, rim: float = 0.85, marks: tuple = ()) -> dict:
    return {"back": list(back), "belly": list(belly), "fur": fur, "melt": melt, "wash": wash, "rim": rim, "limbs": [[_flat(p), list(r)] for p, r in limbs], "marks": list(marks)}


def _breath(back: tuple, belly: tuple, wash: float = 0.32) -> dict:
    """A faint cloud of the colour, without a contour."""
    return _part(back, belly, [([(0.40, 0.60)], [0.34]), ([(0.62, 0.55)], [0.32])], melt=0.10, wash=wash, rim=0)


def _picture(seed: int, parts: list, over: list = (), under: list = ()) -> dict:
    return {"seed": seed, "frame": [0.91, 0.045, 0.06], "parts": parts, "under": list(under), "over": list(over)}


def _curl(x: float, y: float, r: float, turns: float, start: float, shrink: float) -> list:
    return [(x + r * (1 - shrink * i / 8) * math.cos(start + i / 8 * turns * math.tau), y + r * (1 - shrink * i / 8) * math.sin(start + i / 8 * turns * math.tau)) for i in range(9)]


def flame() -> dict:
    """Tongues of fire that rise behind it, tallest in the middle."""
    tongues = []
    for i, (x, tip, lean) in enumerate([(0.10, 0.50, -0.05), (0.24, 0.30, 0.04), (0.40, 0.14, -0.04), (0.56, 0.08, 0.05), (0.72, 0.20, -0.05), (0.88, 0.40, 0.05)]):
        mid = (0.89 + tip) / 2
        tongues.append(([(x, 0.89), (x + lean, mid + 0.08), (x - lean * 0.8, mid - 0.10), (x + lean * 1.6, tip)], [0.085, 0.080, 0.050, 0.008]))
        if i % 2 == 0:
            tongues.append(([(x + 0.07, 0.90), (x + 0.09, mid + 0.14), (x + 0.06, mid + 0.02)], [0.05, 0.035, 0.003]))
    ember = (200, 120, 90)
    return _picture(5, [_breath((240, 196, 150), (248, 226, 176)), _part((226, 146, 104), (246, 214, 150), tongues, 0.035, 0.0, 0.92, rim=0.55)],
                    [_dot(0.07, 0.30, 0.008, ember), _dot(0.93, 0.22, 0.007, ember), _dot(0.30, 0.10, 0.006, ember), _dot(0.80, 0.06, 0.006, SUMI), _dot(0.16, 0.16, 0.005, SUMI)])


def frost() -> dict:
    """Shards of ice like a fan, and stars of snow."""
    shards = []
    for i in range(11):
        a, far = math.pi * (1.02 + 0.96 * i / 10), 0.40 + 0.09 * (i * 7 % 3) / 2
        shards.append(([(0.5 + 0.10 * math.cos(a), 0.74 + 0.10 * math.sin(a)), (0.5 + far * math.cos(a), 0.74 + far * 1.25 * math.sin(a))], [0.050, 0.003]))
    stars = [_line([(x - r * math.cos(a), y - r * math.sin(a)), (x + r * math.cos(a), y + r * math.sin(a))], 0.009, 0.009, (112, 146, 180), 240)
             for x, y, r in ((0.08, 0.16, 0.035), (0.92, 0.12, 0.03), (0.95, 0.62, 0.026), (0.05, 0.60, 0.028)) for a in (0, 1.05, 2.1)]
    return _picture(11, [_breath((214, 228, 240), (226, 236, 244)), _part((176, 204, 226), (232, 243, 250), shards, 0.012, rim=0.8)], stars)


def thunder() -> dict:
    """A bank of cloud above and bolts down both sides."""
    cloud = [([(x, y)], [r]) for x, y, r in ((0.14, 0.16, 0.085), (0.27, 0.11, 0.10), (0.42, 0.09, 0.105), (0.58, 0.10, 0.10), (0.73, 0.12, 0.10), (0.87, 0.17, 0.08))]
    bolts = []
    for way in ([(0.13, 0.22), (0.05, 0.42), (0.12, 0.44), (0.03, 0.70)], [(0.86, 0.22), (0.95, 0.40), (0.88, 0.43), (0.97, 0.66)], [(0.50, 0.18), (0.46, 0.27), (0.52, 0.28), (0.48, 0.36)]):
        bolts += [_line(way, 0.034, 0.014, SUMI, 250), _line(way, 0.018, 0.005, (246, 222, 130))]
    curls = [_line(_curl(0.30, 0.13, 0.05, 0.8, 2.6, 0.5), 0.012, 0.005, SUMI, 200), _line(_curl(0.62, 0.13, 0.055, 0.8, 2.4, 0.5), 0.012, 0.005, SUMI, 200)]
    return _picture(23, [_breath((210, 200, 222), (226, 220, 234), 0.30), _part((176, 168, 198), (222, 216, 232), cloud, 0.05, 0.015, rim=0.9, marks=curls)], bolts)


def venom() -> dict:
    """A pool below, vapour that curls up the sides, and drops."""
    green = (112, 146, 78)
    pool = [([(0.04, 0.955), (0.30, 0.93), (0.62, 0.95), (0.96, 0.94)], [0.03, 0.055, 0.045, 0.03]), ([(0.10, 0.90), (0.07, 0.78), (0.11, 0.66)], [0.045, 0.03, 0.004]),
            ([(0.90, 0.90), (0.94, 0.74), (0.89, 0.58)], [0.045, 0.03, 0.004])]
    curls = [_line(_curl(x, y, r, 1.15, s, 0.75), 0.020, 0.006, (104, 136, 76), 235)
             for x, y, r, s in ((0.09, 0.46, 0.06, 2.2), (0.92, 0.38, 0.07, 0.6), (0.14, 0.20, 0.05, 1.0), (0.84, 0.14, 0.05, 2.8), (0.50, 0.10, 0.045, 1.6))]
    drops = [_dot(x, y, 0.012, green) for x, y in ((0.20, 0.34), (0.78, 0.28), (0.06, 0.70), (0.95, 0.62), (0.36, 0.08), (0.66, 0.06))]
    return _picture(37, [_breath((196, 214, 164), (214, 226, 184)), _part((158, 186, 124), (200, 216, 160), pool, 0.05)], curls + drops)


def iron() -> dict:
    """Blades that stand up behind it, with the shine of whetted steel."""
    blades, shine = [], []
    for i in range(7):
        a, far = math.pi * (1.06 + 0.88 * i / 6), 0.50 + 0.07 * (i % 2)
        way = [(0.5 + s * math.cos(a), 0.80 + s * 1.2 * math.sin(a)) for s in (0.12, far * 0.8, far)]
        blades.append((way, [0.030, 0.034, 0.002]))
        shine.append(_line([(x + 0.006, y) for x, y in way[:2]], 0.007, 0.005, (250, 251, 252), 235))
    sparks = [_line([(x - dx, y - dy), (x + dx, y + dy)], 0.010, 0.004, (196, 164, 96)) for x, y in ((0.06, 0.30), (0.95, 0.26), (0.50, 0.05)) for dx, dy in ((0.022, 0.0), (0.0, 0.028))]
    return _picture(41, [_breath((206, 208, 216), (224, 226, 230)), _part((138, 146, 160), (206, 210, 218), blades, 0.004, rim=0.8, marks=shine)], sparks)


def yin() -> dict:
    """A pale moon in mist, and ghost fires."""
    fires = [([(x, y), (x + 0.012, y - 0.06), (x - 0.006, y - 0.13)], [0.046, 0.036, 0.004]) for x, y in ((0.09, 0.42), (0.92, 0.34), (0.94, 0.80), (0.06, 0.82))]
    hearts = [_line([(x, y + 0.004), (x + 0.004, y - 0.05)], 0.030, 0.006, (240, 250, 246)) for x, y in ((0.09, 0.42), (0.92, 0.34), (0.94, 0.80), (0.06, 0.82))]
    mist = [_line([(x, y), (x + w * 0.35, y - 0.018), (x + w * 0.7, y + 0.012), (x + w, y - 0.006)], 0.016, 0.005, (120, 128, 146), 150)
            for x, y, w in ((0.04, 0.60, 0.40), (0.52, 0.52, 0.44), (0.18, 0.28, 0.30), (0.58, 0.70, 0.36))]
    return _picture(53, [_breath((176, 180, 198), (206, 210, 222), 0.42), _part((214, 216, 226), (240, 240, 238), [([(0.56, 0.27)], [0.215])], wash=0.8, rim=0.55),
                         _part((130, 182, 180), (190, 224, 220), fires, 0.01, marks=hearts)], under=mist)


def blood() -> dict:
    """A red moon that runs, and splashes on the ground."""
    red, deep = (188, 92, 86), (142, 44, 48)
    runs = [([(x, 0.40), (x + 0.004, y - 0.05), (x, y)], [0.016, 0.009, 0.015]) for x, y in ((0.36, 0.66), (0.47, 0.80), (0.58, 0.72), (0.68, 0.60))]
    splashes = [_dot(x, y, r, deep) for x, y, r in ((0.08, 0.90, 0.020), (0.13, 0.94, 0.012), (0.04, 0.83, 0.008), (0.92, 0.88, 0.022), (0.87, 0.94, 0.011), (0.96, 0.80, 0.009), (0.09, 0.30, 0.010), (0.90, 0.22, 0.012))]
    return _picture(61, [_breath((222, 176, 166), (234, 204, 194), 0.36), _part(red, (214, 140, 126), [([(0.52, 0.32)], [0.25]), *runs], 0.02, rim=0.7)], splashes)


def ancient() -> dict:
    """An old sun in one pull of the brush, and hills in the haze."""
    sun = [(0.5 + 0.37 * math.cos(0.3 + 6.1 * k / 19), 0.44 + 0.37 * math.sin(0.3 + 6.1 * k / 19)) for k in range(20)]
    hills = [([(0.15, 0.77), (0.15, 0.86)], [0.05, 0.10]), ([(0.05, 0.89), (0.28, 0.89)], [0.05, 0.05]), ([(0.86, 0.71), (0.86, 0.85)], [0.05, 0.11]), ([(0.72, 0.89), (0.95, 0.89)], [0.05, 0.05])]
    moss = [_dot(x, y, 0.011, (118, 140, 84)) for x, y in ((0.12, 0.80), (0.19, 0.84), (0.83, 0.76), (0.90, 0.82), (0.79, 0.86))]
    return _picture(71, [_part((240, 218, 168), (248, 234, 200), [([(0.5, 0.44)], [0.35])], wash=0.62, rim=0), _part((164, 180, 142), (214, 220, 196), hills, 0.05, 0.02, rim=0.55)],
                    moss, [_line(sun, 0.040, 0.012, (196, 154, 84), 240)])


LAYERS = {"flame": flame, "frost": frost, "thunder": thunder, "venom": venom, "iron": iron, "yin": yin, "blood": blood, "ancient": ancient}
