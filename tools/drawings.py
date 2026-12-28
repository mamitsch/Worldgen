"""Things that are drawn for the Godot game alone: the boards over the doors of a town, a stair, and what lies in dungeons and mines.

Recipes as ``build_strokes.py`` writes them, in parts of the picture, y down.
"""
from __future__ import annotations

import math

from element_layers import SUMI, _curl, _line, _part, _picture

PAPER = (252, 250, 243)
SHADE = (150, 150, 162)
STONE, PALE_STONE = (188, 188, 200), (232, 232, 236)
GOLD, PALE_GOLD = (212, 170, 92), (240, 214, 150)
RED, WOOD, STEEL = (176, 62, 56), (176, 138, 100), (150, 160, 178)


def _patch(points, colour: tuple, alpha: int = 255) -> list:
    return [*_line(points, 0, 0, colour, alpha), "patch"]


def _dab(x: float, y: float, r: float, colour: tuple, alpha: int = 200, flat: float = 1.0) -> list:
    return [*_line([(x, y)], r, r, colour, alpha), "dab", flat]


def _dry(points, wide: float, thin: float, colour: tuple = SUMI, alpha: int = 235, dry: float = 0.15) -> list:
    return [*_line(points, wide, thin, colour, alpha), "dry", dry]


def _loop(x: float, y: float, rx: float, ry: float, start: float = 0.0, turn: float = math.tau, count: int = 13) -> list:
    return [(x + rx * math.cos(start + turn * k / (count - 1)), y + ry * math.sin(start + turn * k / (count - 1))) for k in range(count)]


# ------------------------------------------------------------- in the ground ----
def ore() -> dict:
    """A boulder with veins of metal in it."""
    rock = [([(0.27, 0.70), (0.42, 0.56), (0.62, 0.52)], [0.17, 0.22, 0.20]), ([(0.70, 0.70), (0.76, 0.76)], [0.18, 0.13]), ([(0.24, 0.80), (0.74, 0.82)], [0.10, 0.10])]
    veins = [_line([(0.18, 0.62), (0.34, 0.60), (0.44, 0.72), (0.60, 0.68)], 0.055, 0.030, GOLD), _line([(0.44, 0.42), (0.55, 0.52), (0.72, 0.54), (0.84, 0.68)], 0.060, 0.028, GOLD),
             _line([(0.20, 0.60), (0.33, 0.585)], 0.014, 0.008, (252, 236, 190)), _line([(0.57, 0.51), (0.70, 0.525)], 0.014, 0.008, (252, 236, 190))]
    cracks = [_dry([(0.40, 0.36), (0.36, 0.48), (0.43, 0.56)], 0.022, 0.010), _dry([(0.66, 0.60), (0.62, 0.76), (0.68, 0.88)], 0.024, 0.010), _dry([(0.30, 0.74), (0.26, 0.86)], 0.018, 0.008)]
    crumbs = [_part(STONE, PALE_STONE, [([(0.10, 0.90)], [0.035]), ([(0.93, 0.90)], [0.028])], 0.005)]
    return _picture(5, [_part((172, 166, 170), (224, 218, 214), rock, 0.03, 0.02, rim=1, marks=(*veins, *cracks)), *crumbs], under=[_dab(0.52, 0.92, 0.46, SHADE, 120, 0.16)])


def crystal() -> dict:
    """A cluster of crystals that leans apart."""
    back, front = [], []
    for x, y, tip_x, tip_y, r in ((0.40, 0.84, 0.24, 0.36, 0.068), (0.62, 0.84, 0.78, 0.40, 0.064)):
        back.append(([(x, y), (x + (tip_x - x) * 0.78, y + (tip_y - y) * 0.78), (tip_x, tip_y)], [r * 0.8, r, 0.004]))
    for x, y, tip_x, tip_y, r in ((0.51, 0.86, 0.50, 0.12, 0.095), (0.31, 0.88, 0.12, 0.62, 0.052), (0.70, 0.88, 0.90, 0.64, 0.052)):
        front.append(([(x, y), (x + (tip_x - x) * 0.80, y + (tip_y - y) * 0.80), (tip_x, tip_y)], [r * 0.8, r, 0.004]))
    faces = [_line([(0.475, 0.84), (0.465, 0.30), (0.50, 0.14)], 0.014, 0.008, alpha=150, colour=SUMI), _line([(0.545, 0.80), (0.550, 0.34)], 0.045, 0.030, (250, 252, 255), 200),
             _line([(0.27, 0.84), (0.16, 0.68)], 0.020, 0.012, (250, 252, 255), 190), _line([(0.74, 0.84), (0.85, 0.70)], 0.020, 0.012, (250, 252, 255), 190)]
    shine = [_line([(x - dx, y - dy), (x + dx, y + dy)], 0.010, 0.004, (150, 130, 190)) for x, y in ((0.14, 0.24), (0.88, 0.22)) for dx, dy in ((0.03, 0), (0, 0.04))]
    foot = _part(STONE, PALE_STONE, [([(0.24, 0.90), (0.50, 0.88), (0.78, 0.90)], [0.045, 0.065, 0.045])], 0.02, 0.02)
    return _picture(7, [_part((164, 150, 204), (206, 214, 238), back, 0.004), _part((186, 160, 220), (200, 226, 244), front, 0.004, marks=faces), foot], shine,
                    [_dab(0.52, 0.94, 0.42, SHADE, 120, 0.14)])


def fungus() -> dict:
    """Three mushrooms of a rare kind."""
    parts = []
    for x, y, r, foot in ((0.70, 0.52, 0.17, 0.90), (0.26, 0.62, 0.14, 0.91), (0.46, 0.38, 0.23, 0.93)):
        parts.append(_part((222, 214, 206), (246, 242, 234), [([(x, y), (x + 0.012, (y + foot) / 2), (x, foot - 0.02)], [r * 0.24, r * 0.20, r * 0.30])], 0.01))
        cap = [([(x - r * 0.80, y + r * 0.10), (x - r * 0.45, y - r * 0.42), (x, y - r * 0.62), (x + r * 0.45, y - r * 0.42), (x + r * 0.80, y + r * 0.10)], [r * 0.20, r * 0.36, r * 0.42, r * 0.36, r * 0.20]),
               ([(x - r * 0.6, y), (x + r * 0.6, y)], [r * 0.22, r * 0.22])]
        dots = [_line([(x + dx * r, y + dy * r)], s * r, s * r, (252, 248, 244)) for dx, dy, s in ((-0.42, -0.34, 0.12), (0.10, -0.66, 0.14), (0.52, -0.20, 0.10), (0.02, -0.20, 0.09))]
        parts.append(_part((196, 126, 150), (232, 190, 198), cap, 0.03, marks=[*dots, _line([(x - r * 0.75, y + r * 0.13), (x, y + r * 0.20), (x + r * 0.75, y + r * 0.13)], 0.016, 0.012, alpha=170, colour=SUMI)]))
    grass = [_dry([(x, 0.95), (x + lean, 0.95 - high)], 0.022, 0.008, (108, 130, 98)) for x, lean, high in ((0.13, -0.03, 0.10), (0.17, 0.02, 0.13), (0.60, 0.03, 0.10), (0.85, 0.03, 0.12), (0.89, 0.06, 0.08))]
    return _picture(9, parts, grass, [_dab(0.50, 0.94, 0.42, SHADE, 120, 0.14)])


def portal() -> dict:
    """A ring of old stone, and in it the way to somewhere else, turning."""
    ring = [(_loop(0.5, 0.5, 0.375, 0.425), [0.062])]
    seams = [_line([(0.5 + 0.30 * math.cos(a), 0.5 + 0.35 * math.sin(a)), (0.5 + 0.45 * math.cos(a), 0.5 + 0.50 * math.sin(a))], 0.018, 0.012, alpha=200, colour=SUMI) for a in (k * math.tau / 10 + 0.2 for k in range(10))]
    turns = []
    for start, colour, wide in ((0.4, (92, 132, 186), 0.040), (2.5, (128, 112, 186), 0.034), (4.6, (92, 150, 180), 0.036)):
        way = [(0.5 + (0.30 - 0.27 * k / 10) * math.cos(start + 0.42 * k), 0.5 + (0.35 - 0.31 * k / 10) * math.sin(start + 0.42 * k)) for k in range(11)]
        turns.append([*_line(way, wide, 0.008, colour, 220), "dry", 0.25])
    gems = [_line([(0.5 + 0.375 * math.cos(a), 0.5 + 0.425 * math.sin(a))], 0.022, 0.022, c) for a, c in ((-math.pi / 2, GOLD), (0, (96, 160, 176)), (math.pi / 2, GOLD), (math.pi, (96, 160, 176)))]
    return _picture(13, [_part((150, 186, 222), (206, 226, 240), [([(0.5, 0.42), (0.5, 0.58)], [0.32, 0.32])], 0.02, rim=0, marks=[*turns, _dab(0.5, 0.5, 0.07, (250, 252, 255), 235)]),
                         _part((168, 168, 182), (226, 226, 232), ring, 0.01, 0.01, marks=seams)],
                    [*(_line([(g[0][0], g[0][1])], 0.032, 0.032, SUMI) for g in gems), *gems])


def stair() -> dict:
    """Steps seen from above, down into the light of lamps."""
    under = []
    for k in range(5):
        tone, lamp = (52, 108, 160, 204, 238)[k], (240, 200, 130)
        colour = tuple(round(v * k / 4 + c * (1 - k / 4)) if k else c for v, c in zip((tone, tone, tone + 6), lamp))
        under.append(_patch([(0.03, 0.03 + 0.188 * k), (0.97, 0.03 + 0.188 * k), (0.97, 0.22 + 0.188 * k), (0.03, 0.22 + 0.188 * k)], colour))
    lines = [_dry([(0.03, 0.03 + 0.188 * k), (0.5, 0.034 + 0.188 * k), (0.97, 0.03 + 0.188 * k)], 0.042, 0.034, dry=0.08) for k in range(1, 5)]
    edge = [_line([a, b], 0.065, 0.050, SUMI, 245) for a, b in (((0.04, 0.04), (0.96, 0.04)), ((0.96, 0.04), (0.96, 0.96)), ((0.96, 0.96), (0.04, 0.96)), ((0.04, 0.96), (0.04, 0.04)))]
    return _picture(3, [], lines + edge, under)


def shadow() -> dict:
    return _picture(1, [], [[*_line([(0.5, 0.5)], 0.49, 0.49, (70, 74, 96), 58), "mist", 1]])


# ------------------------------------------------------------ over the doors ----
def _board(seed: int, parts: list, over: list = ()) -> dict:
    """What is sold here, on a board of paper in a frame of four strokes."""
    frame = [_line([a, b], 0.070, 0.050, SUMI, 240) for a, b in (((0.03, 0.06), (0.97, 0.055)), ((0.945, 0.03), (0.94, 0.97)), ((0.97, 0.945), (0.03, 0.94)), ((0.06, 0.97), (0.055, 0.03)))]
    return _picture(seed, parts, over, [_patch([(0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95)], PAPER), *frame])


def inn() -> dict:
    """A steaming bowl with chopsticks across it."""
    bowl = [([(0.27, 0.56), (0.36, 0.68), (0.50, 0.72), (0.64, 0.68), (0.73, 0.56)], [0.035, 0.085, 0.10, 0.085, 0.035]), ([(0.32, 0.58), (0.68, 0.58)], [0.05, 0.05]), ([(0.42, 0.82), (0.58, 0.82)], [0.028, 0.028])]
    band = _line([(0.28, 0.66), (0.50, 0.72), (0.72, 0.66)], 0.030, 0.026, (96, 124, 164))
    steam = [_line([(x, 0.44), (x + 0.035, 0.36), (x - 0.025, 0.27), (x + 0.02, 0.18)], 0.026, 0.008, (120, 124, 140), 190) for x in (0.38, 0.52, 0.65)]
    sticks = [_line([(0.20, 0.545 + d), (0.84, 0.475 + d)], 0.026, 0.018, SUMI) for d in (0.0, 0.035)]
    return _board(15, [_part((214, 222, 232), (246, 247, 246), bowl, 0.03, marks=[band])], [*steam, *sticks])


def general() -> dict:
    """Two old coins on a red string."""
    parts = []
    for x, y in ((0.40, 0.44), (0.61, 0.64)):
        hole = [(x - 0.055, y - 0.055), (x + 0.055, y - 0.055), (x + 0.055, y + 0.055), (x - 0.055, y + 0.055)]
        marks = [_line(_loop(x, y, 0.165, 0.165), 0.014, 0.012, SUMI, 170), _patch(hole, PAPER), *(_line([a, b], 0.024, 0.020, SUMI) for a, b in zip(hole, hole[1:] + hole[:1])),
                 *(_line([(x + dx, y + dy), (x + dx * 1.35, y + dy * 1.35)], 0.020, 0.012, SUMI, 190) for dx, dy in ((0, -0.10), (0, 0.10), (-0.10, 0), (0.10, 0)))]
        parts.append(_part(GOLD, PALE_GOLD, [([(x, y)], [0.20])], 0.01, marks=marks))
    return _board(17, parts, [_line([(0.20, 0.20), (0.32, 0.30), (0.40, 0.44)], 0.026, 0.020, RED), _line([(0.61, 0.64), (0.72, 0.76), (0.70, 0.86)], 0.026, 0.010, RED), _line([(0.72, 0.76), (0.80, 0.84)], 0.022, 0.010, RED)])


def weapons() -> dict:
    """A jian, point upwards, with a tassel."""
    blade = _part((176, 184, 198), (232, 236, 240), [([(0.37, 0.63), (0.70, 0.27), (0.82, 0.14)], [0.042, 0.036, 0.004])], 0.004, marks=[_line([(0.38, 0.62), (0.80, 0.165)], 0.012, 0.006, SUMI, 170)])
    guard = _part(GOLD, PALE_GOLD, [([(0.27, 0.54), (0.36, 0.64), (0.46, 0.73)], [0.030, 0.045, 0.030])], 0.01)
    grip = _part((120, 84, 66), (164, 122, 96), [([(0.33, 0.67), (0.22, 0.79)], [0.032, 0.030])], 0.005, marks=[_line([(0.27 + d, 0.68 + d * -0.9), (0.32 + d, 0.75 - d * 0.9)], 0.012, 0.010, SUMI, 200) for d in (-0.04, 0.0)])
    knob = _part(GOLD, PALE_GOLD, [([(0.195, 0.815)], [0.040])], 0.005)
    return _board(19, [blade, grip, guard, knob], [_line([(0.22, 0.83), (0.34, 0.86), (0.42, 0.82)], 0.018, 0.014, RED), *(_line([(0.42, 0.82), (0.46 + 0.02 * k, 0.88 - 0.025 * k)], 0.018, 0.008, RED) for k in range(3))])


def armor() -> dict:
    """A coat of plates."""
    coat = [([(0.36, 0.34), (0.38, 0.56), (0.35, 0.80)], [0.10, 0.11, 0.09]), ([(0.64, 0.34), (0.62, 0.56), (0.65, 0.80)], [0.10, 0.11, 0.09]), ([(0.5, 0.42), (0.5, 0.80)], [0.10, 0.10])]
    rows = [_line([(0.24, y), (0.5, y + 0.02), (0.76, y)], 0.018, 0.014, SUMI, 210) for y in (0.46, 0.68, 0.78)]
    plates = [_line([(x, y), (x, y + 0.09)], 0.012, 0.010, SUMI, 180) for y in (0.69, 0.79) for x in (0.32, 0.40, 0.48, 0.56, 0.64, 0.71)]
    belt = _line([(0.24, 0.60), (0.5, 0.62), (0.76, 0.60)], 0.055, 0.050, RED)
    shoulders = _part((150, 160, 178), (214, 220, 230), [([(0.27, 0.27), (0.19, 0.38)], [0.085, 0.060]), ([(0.73, 0.27), (0.81, 0.38)], [0.085, 0.060])], 0.005)
    neck = [_line([(0.40, 0.24), (0.50, 0.34), (0.60, 0.24)], 0.030, 0.026, SUMI)]
    return _board(21, [_part((158, 168, 186), (220, 226, 234), coat, 0.04, marks=[*rows, *plates, belt]), shoulders], neck)


def alchemist() -> dict:
    """A pill furnace on three legs, and a pill above it."""
    legs = _part((120, 104, 92), (170, 150, 130), [([(0.33, 0.72), (0.27, 0.87)], [0.040, 0.026]), ([(0.67, 0.72), (0.73, 0.87)], [0.040, 0.026]), ([(0.50, 0.76), (0.50, 0.88)], [0.038, 0.026])], 0.01)
    ears = _part((150, 124, 96), (196, 170, 136), [([(0.28, 0.52), (0.21, 0.46), (0.24, 0.38)], [0.022]), ([(0.72, 0.52), (0.79, 0.46), (0.76, 0.38)], [0.022])], 0.005)
    belly = [([(0.40, 0.62), (0.60, 0.62)], [0.17, 0.17]), ([(0.32, 0.47), (0.68, 0.47)], [0.034, 0.034])]
    glow = [_line(_curl(0.50, 0.64, 0.085, 1.1, 2.4, 0.7), 0.024, 0.008, (206, 112, 66)), _line([(0.27, 0.53), (0.5, 0.55), (0.73, 0.53)], 0.014, 0.012, SUMI, 180)]
    pill = _part((206, 112, 78), (240, 190, 150), [([(0.50, 0.27)], [0.062])], 0.005)
    air = [_line([(0.36, 0.40), (0.33, 0.32), (0.38, 0.24)], 0.020, 0.008, (120, 124, 140), 180), _line([(0.64, 0.40), (0.67, 0.32), (0.62, 0.24)], 0.020, 0.008, (120, 124, 140), 180), *(
        _line([(0.50 + 0.10 * math.cos(a), 0.27 + 0.10 * math.sin(a)), (0.50 + 0.135 * math.cos(a), 0.27 + 0.135 * math.sin(a))], 0.014, 0.008, GOLD) for a in (-2.6, -1.57, -0.54))]
    return _board(23, [legs, ears, _part((164, 134, 104), (214, 188, 152), belly, 0.03, marks=glow), pill], air)


def fletcher() -> dict:
    """A bow and an arrow across it."""
    bow = _part((160, 112, 76), (208, 166, 124), [([(0.70, 0.14), (0.60, 0.20), (0.37, 0.36), (0.30, 0.58), (0.36, 0.74), (0.30, 0.86)], [0.012, 0.024, 0.032, 0.034, 0.026, 0.012])], 0.005)
    string = _line([(0.70, 0.14), (0.30, 0.86)], 0.012, 0.012, SUMI, 220)
    shaft = _line([(0.80, 0.70), (0.18, 0.34)], 0.022, 0.018, SUMI)
    head = _patch([(0.125, 0.305), (0.235, 0.315), (0.19, 0.395)], STEEL)
    rim = [_line([a, b], 0.018, 0.014, SUMI) for a, b in (((0.125, 0.305), (0.235, 0.315)), ((0.235, 0.315), (0.19, 0.395)), ((0.19, 0.395), (0.125, 0.305)))]
    feathers = [_line([(0.80 - 0.05 * k, 0.70 - 0.029 * k), (0.86 - 0.05 * k + dx, 0.70 - 0.029 * k + dy)], 0.026, 0.010, RED) for k in range(3) for dx, dy in ((0.0, -0.04), (-0.05, 0.07))]
    return _board(25, [bow], [string, shaft, head, *rim, *feathers])


def magic() -> dict:
    """A talisman: a strip of yellow paper with a word of power in red."""
    word = [_line([(0.40, 0.26), (0.60, 0.25)], 0.030, 0.022, RED), _line([(0.50, 0.20), (0.50, 0.40)], 0.030, 0.022, RED), _line([(0.39, 0.40), (0.61, 0.39), (0.58, 0.50), (0.41, 0.50)], 0.028, 0.018, RED),
            _line([(0.50, 0.44), (0.42, 0.60), (0.58, 0.64), (0.42, 0.72), (0.57, 0.78)], 0.030, 0.010, RED)]
    strip = [(0.33, 0.13), (0.67, 0.12), (0.68, 0.87), (0.32, 0.88)]
    edge = [_line([a, b], 0.026, 0.020, SUMI) for a, b in zip(strip, strip[1:] + strip[:1])]
    shine = [_line(_curl(x, y, 0.055, 0.9, s, 0.6), 0.018, 0.006, (108, 124, 170)) for x, y, s in ((0.20, 0.32, 0.5), (0.80, 0.44, 2.6), (0.20, 0.68, 4.0), (0.81, 0.74, 1.2))]
    return _board(27, [], [_patch(strip, (244, 216, 140)), _dab(0.44, 0.62, 0.14, (232, 192, 104), 130), *edge, *word, *shine])


def temple() -> dict:
    """A pagoda of three roofs."""
    walls = [_patch([(0.5 - w, a), (0.5 + w, a), (0.5 + w, b), (0.5 - w, b)], (244, 236, 222)) for w, a, b in ((0.12, 0.28, 0.40), (0.16, 0.44, 0.60), (0.20, 0.64, 0.84))]
    posts = [_line([(0.5 + s * w, a), (0.5 + s * w, b)], 0.030, 0.026, RED) for w, a, b in ((0.12, 0.30, 0.41), (0.16, 0.48, 0.61), (0.20, 0.68, 0.84)) for s in (-1, 1)]
    roofs = _part((92, 116, 140), (150, 172, 188), [limb for w, y in ((0.17, 0.27), (0.24, 0.44), (0.31, 0.64)) for limb in (
        ([(0.5 - w - 0.03, y - 0.030), (0.5 - w * 0.6, y + 0.012), (0.5, y + 0.016), (0.5 + w * 0.6, y + 0.012), (0.5 + w + 0.03, y - 0.030)], [0.006, 0.026, 0.032, 0.026, 0.006]), ([(0.5 - w * 0.4, y - 0.02), (0.5 + w * 0.4, y - 0.02)], [0.034, 0.034]))], 0.012)
    door = [_patch([(0.44, 0.84), (0.44, 0.73), (0.56, 0.73), (0.56, 0.84)], (92, 70, 62)), _line([(0.22, 0.855), (0.78, 0.855)], 0.040, 0.036, SUMI), _line([(0.5, 0.23), (0.5, 0.12)], 0.030, 0.012, GOLD)]
    recipe = _board(29, [roofs], door)
    recipe["under"] += [*walls, *posts]
    return recipe


def quarter() -> dict:
    """A red lantern."""
    body = _part((204, 84, 70), (236, 150, 116), [([(0.42, 0.50), (0.58, 0.50)], [0.21, 0.21])], 0.02, marks=[
        *(_line([(0.5 + d * 0.5, 0.30), (0.5 + d, 0.50), (0.5 + d * 0.5, 0.70)], 0.014, 0.012, SUMI, 170) for d in (-0.19, -0.07, 0.07, 0.19)), _dab(0.46, 0.46, 0.08, (252, 214, 150), 150)])
    caps = [_patch([(0.38, y), (0.62, y), (0.62, y + 0.055), (0.38, y + 0.055)], GOLD) for y in (0.265, 0.68)]
    rims = [_line([(0.37, y), (0.63, y)], 0.022, 0.018, SUMI) for y in (0.265, 0.32, 0.68, 0.735)]
    fringe = [_line([(x, 0.74), (x + (x - 0.5) * 0.15, 0.86)], 0.022, 0.008, RED) for x in (0.42, 0.46, 0.50, 0.54, 0.58)]
    return _board(31, [body], [*caps, *rims, *fringe, _line([(0.50, 0.26), (0.50, 0.13)], 0.022, 0.018, SUMI)])


DRAWINGS = {"shadow": shadow, "stair": stair, "thing/portal": portal, "thing/ore": ore, "thing/crystal": crystal, "thing/fungus": fungus, "sign/inn": inn, "sign/shop_general": general,
            "sign/shop_weapons": weapons, "sign/shop_armor": armor, "sign/shop_alchemist": alchemist, "sign/shop_fletcher": fletcher, "sign/shop_magic": magic, "sign/temple": temple, "sign/shop_quarter": quarter}
