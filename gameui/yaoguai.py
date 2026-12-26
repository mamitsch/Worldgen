"""The monsters of the ink look: spirits, demons, dragons and mixed beasts, and all that crawls in caverns.

They are built like the animals in ``beasts`` and the people in ``folk``, by the key of the species, whatever name the
game shows for it. Importing this module adds them to ``beasts.KINDS``.
"""
from __future__ import annotations

import math

import numpy as np

from . import beasts
from .beasts import KINDS, Beast, _beetle, _bird, _cat, _fish, _four, _lizard, _snake, _squid, _toad, _turtle
from .brush import OCHRE, SUMI
from .folk import INKY, IVORY, PEOPLES, STEEL, _ball, _dark, _head, _inlay, person

JADE, CINNABAR, FLAME, FROST = (160, 194, 166), (188, 112, 94), (236, 178, 112), (208, 224, 236)


def _curl(x: float, y: float, r: float, turn: float = 1.0, start: float = 0.0) -> list:
    """A curl of smoke or cloud, from outside in."""
    return [(x + r * math.cos(start + turn * a) * (1 - a / 9), y + r * math.sin(start + turn * a) * (1 - a / 9)) for a in np.linspace(0, 7, 13)]


def _flames(b: Beast, spots: list, size: float, colour: tuple = FLAME) -> None:
    """Tongues of fire: one outline around three tips, pale at the heart."""
    for x, y in spots:
        tips = [([(x + dx * size * 0.5, y), (x + dx * size * 1.2, y - h * size * 0.55), (x + dx * size * 0.8 + size * 0.10, y - h * size)], w * size) for dx, h, w in ((-0.42, 0.95, 0.50), (0.42, 1.05, 0.50), (0.0, 1.65, 0.66))]
        for way, wide in tips:
            b.top.append((way, wide + 0.036, 0.022, SUMI, 255))
        for way, wide in tips:
            b.top.append((way, wide, 0.006, colour, 255))
        b.top.append(([(x, y + 0.01), (x + 0.02 * size, y - 0.55 * size)], 0.34 * size, 0.006, (252, 232, 184), 255))


def _bolts(b: Beast, spots: list, size: float) -> None:
    for x, y in spots:
        b.line([(x, y), (x - 0.35 * size, y + 0.5 * size), (x + 0.15 * size, y + 0.45 * size), (x - 0.25 * size, y + size)], 0.045, 0.012, (214, 180, 96))


def _clouds(b: Beast, spots: list, r: float) -> None:
    for k, (x, y) in enumerate(spots):
        b.under.append((_curl(x, y, r, 1 if k % 2 else -1, k), 0.026, 0.014, (120, 128, 146), 210))


def _back_wings(b: Beast, colour: tuple, x: float, y: float, size: float = 1.0, feather: bool = True) -> None:
    """A wing that rises from the back, added as the piece in front."""
    b.part(colour)
    b.limb([(x, y), (x + 0.10 * size, y - 0.42 * size), (x + 0.42 * size, y - 0.66 * size)], 0.10 * size, 0.10 * size, 0.04 * size)
    tips = ((0.74, -0.52), (0.80, -0.30), (0.70, -0.10), (0.50, 0.02))
    for tx, ty in tips:
        b.limb([(x + tx * 0.35 * size, y + (ty - 0.42) * 0.5 * size), (x + tx * size, y + ty * size)], 0.13 * size, 0.035 * size if feather else 0.012)
    for tx, ty in tips:
        b.mark([(x + tx * 0.35 * size, y + (ty - 0.42) * 0.45 * size), (x + tx * 0.95 * size, y + ty * size)], 0.022, 0.012)


# ---------------------------------------------------------------- dragons ----
def _dragon_head(b: Beast, x: float, y: float, k: float, colour: tuple, mane: tuple, antlers: bool, whiskers: bool) -> None:
    b.part(mane, None, 0.08), b.limb([(x + 0.10 * k, y - 0.06 * k), (x + 0.26 * k, y + 0.04 * k)], 0.17 * k, 0.12 * k)
    for dx, dy in ((0.44, -0.14), (0.46, 0.06), (0.36, 0.22)):
        b.limb([(x + 0.18 * k, y), (x + dx * k, y + dy * k)], 0.09 * k, 0.012)
    if antlers:
        for s in (0.0, 0.11):
            b.line([(x + (0.06 + s) * k, y - 0.10 * k), (x + (0.20 + s) * k, y - 0.30 * k), (x + (0.36 + s) * k, y - 0.44 * k)], 0.050 * k, 0.018), b.line([(x + (0.17 + s) * k, y - 0.26 * k), (x + (0.14 + s) * k, y - 0.42 * k)], 0.036 * k, 0.014)
    b.part(colour, (244, 234, 206))
    b.limb([(x + 0.04 * k, y), (x - 0.12 * k, y - 0.02 * k), (x - 0.36 * k, y + 0.02 * k)], 0.14 * k, 0.12 * k, 0.075 * k), b.limb([(x - 0.33 * k, y - 0.05 * k), (x - 0.38 * k, y - 0.06 * k)], 0.06 * k, 0.05 * k)
    b.limb([(x + 0.02 * k, y + 0.10 * k), (x - 0.24 * k, y + 0.19 * k)], 0.075 * k, 0.040 * k)
    b.line([(x - 0.42 * k, y + 0.08 * k), (x - 0.22 * k, y + 0.10 * k), (x - 0.02 * k, y + 0.07 * k)], 0.040 * k, 0.024 * k)
    for q in (-0.38, -0.29, -0.20, -0.11):
        b.line([(x + q * k, y + 0.075 * k), (x + (q - 0.005) * k, y + 0.135 * k)], 0.032 * k, 0.008, (252, 250, 240))
    b.eye(x - 0.10 * k, y - 0.06 * k, 0.026 * k, (244, 214, 140)), b.line([(x - 0.20 * k, y - 0.08 * k), (x - 0.10 * k, y - 0.13 * k), (x + 0.02 * k, y - 0.12 * k)], 0.040 * k, 0.022 * k)
    b.top.append(([(x - 0.40 * k, y - 0.08 * k)], 0.017 * k, 0.017 * k, SUMI, 255))
    if whiskers:
        b.line([(x - 0.38 * k, y - 0.01 * k), (x - 0.62 * k, y - 0.10 * k), (x - 0.72 * k, y + 0.12 * k), (x - 0.60 * k, y + 0.26 * k)], 0.022, 0.008), b.line([(x - 0.34 * k, y + 0.0 * k), (x - 0.50 * k, y + 0.16 * k), (x - 0.46 * k, y + 0.34 * k)], 0.020, 0.008)
        for q in (0.0, 0.05, 0.10):
            b.line([(x + (-0.20 + q) * k, y + 0.20 * k), (x + (-0.24 + q) * k, y + 0.34 * k)], 0.026, 0.008, mane)


def _dragon(b: Beast, colour, mane=(112, 128, 120), belly=(246, 236, 208), antlers=True, whiskers=True, thick=0.13, head=1.0, legs=True, wings=None, pearl=False, fire=None, clouds=False, small=False, crown=False, coil=False) -> None:
    """The eastern dragon: a long body in loops, a head with a mane, claws, and no wings but for Yinglong."""
    way = [(-0.36, -0.34), (-0.08, -0.50), (0.22, -0.30), (0.10, 0.02), (-0.30, 0.16), (-0.34, 0.46), (0.06, 0.52), (0.42, 0.34), (0.70, 0.10), (0.92, -0.14)]
    if small:
        way = [(-0.30, -0.26), (0.02, -0.36), (0.16, -0.06), (-0.16, 0.18), (-0.02, 0.44), (0.36, 0.42), (0.62, 0.20), (0.66, -0.02)]
    if coil:                                               # rising from its own coils, head high
        way = [(-0.34, -0.62), (-0.02, -0.74), (0.18, -0.44), (-0.06, -0.12), (-0.34, 0.18), (-0.10, 0.50), (0.36, 0.44), (0.52, 0.10), (0.36, -0.14), (0.62, -0.42)]
    girth = np.interp(np.linspace(0, 1, len(way)), [0, 0.15, 0.6, 0.85, 1], [0.8, 1.0, 1.05, 0.6, 0.10]) * thick
    if clouds:
        _clouds(b, [(-0.62, 0.34), (0.62, 0.52), (0.50, -0.44), (-0.60, -0.02)], 0.13)
    if wings:
        _back_wings(b, _dark(wings, 0.85), 0.05, -0.30, 0.7)

    def claw(x, y, s):
        b.part(_dark(colour, 0.9)), b.limb([(x, y), (x + 0.16 * s, y + 0.10), (x + 0.22 * s, y + 0.24)], thick * 0.62, thick * 0.48, thick * 0.32)
        for k in (-1, 0, 1):
            b.line([(x + 0.22 * s + 0.02 * k, y + 0.25), (x + 0.22 * s + 0.055 * k - 0.02, y + 0.34)], 0.036, 0.010)
    half = len(way) // 2 + 1
    for a, z in ((half - 1, len(way)), (0, half)):         # the far loop first, the near one over it
        if legs:
            claw(*((way[a + 1][0], way[a + 1][1]) if a else (way[2][0], way[2][1])), 1)
        b.part(colour, belly, 0.0, 0.02)
        b.limb(way[a:z], *girth[a:z])
        smooth, r = beasts._spline(way[a:z], list(girth[a:z]))
        for i in range(2, len(smooth) - 2, 2):             # scales inside, spikes along the back
            (x, y), (tx, ty) = smooth[i], smooth[i + 1] - smooth[i - 1]
            q = max(1e-6, math.hypot(tx, ty))
            nx, ny = ty / q, -tx / q
            b.mark([(x + nx * r[i] * 0.45 - tx * 0.3, y + ny * r[i] * 0.45 - ty * 0.3), (x + tx * 0.25, y + ty * 0.25), (x - nx * r[i] * 0.45 - tx * 0.3, y - ny * r[i] * 0.45 - ty * 0.3)], 0.012, 0.009, alpha=140)
            if r[i] > thick * 0.35:
                b.under.append(([(x + nx * r[i] * 0.8, y + ny * r[i] * 0.8), (x + nx * r[i] * 1.55 + tx * 0.3, y + ny * r[i] * 1.55 + ty * 0.3)], 0.055, 0.010, mane, 255))
                b.under.append(([(x + nx * r[i] * 0.8 + tx * 0.2, y + ny * r[i] * 0.8 + ty * 0.2), (x + nx * r[i] * 1.6 + tx * 0.35, y + ny * r[i] * 1.6 + ty * 0.35)], 0.020, 0.010, SUMI, 235))
    x, y = way[-1]
    for dx, dy in ((0.10, -0.16), (0.16, -0.06), (0.02, -0.18)):
        b.line([(x, y), (x + dx, y + dy)], 0.055, 0.010, mane)
        b.line([(x, y), (x + dx, y + dy)], 0.018, 0.010)
    if legs:
        claw(-0.24, 0.24, -1)
    if wings:
        _back_wings(b, wings, 0.16, -0.20, 0.8)
    k = head * (0.86 if small else 1.0)
    _dragon_head(b, way[0][0] - 0.10, way[0][1] + 0.02, k, colour, mane, antlers, whiskers)
    if pearl:
        px, py = (-0.78, -0.30) if coil else (-0.80, -0.62)
        _ball(b, px, py, 0.085, IVORY), b.line([(px - 0.04, py - 0.03), (px, py - 0.06)], 0.02, 0.01, (190, 196, 210))
    if crown:
        for q in (-0.10, 0.0, 0.10):
            _inlay(b, [(way[0][0] - 0.08 + q, way[0][1] - 0.11), (way[0][0] - 0.08 + q * 1.3, way[0][1] - 0.27)], 0.055, 0.010, OCHRE)
    if fire:
        _flames(b, [(-0.70, 0.30), (0.82, 0.40), (0.50, -0.62)], 0.16, fire)


def _hydra(b: Beast, colour) -> None:
    b.part(colour, (238, 228, 196)), b.limb([(0.10, 0.36), (0.46, 0.44), (0.80, 0.34), (0.98, 0.10)], 0.26, 0.20, 0.11, 0.015), b.limb([(0.0, 0.50), (0.42, 0.54)], 0.12, 0.11)
    for k, (x, y) in enumerate(((0.62, -0.34), (0.34, -0.54), (0.02, -0.60), (-0.62, 0.20), (-0.30, -0.48), (-0.68, -0.10), (-0.52, -0.34), (0.16, -0.22), (-0.24, -0.08))):
        b.part(colour, (238, 228, 196), 0.0, 0.02)
        b.limb([(0.06, 0.34), (x * 0.45 + 0.10, y * 0.35 + 0.16), (x, y)], 0.12, 0.070, 0.065), b.limb([(x, y), (x - 0.15, y + 0.03)], 0.080, 0.050)
        b.eye(x - 0.03, y - 0.025, 0.018, (244, 214, 140)), b.line([(x - 0.19, y + 0.035), (x - 0.05, y + 0.05)], 0.018, 0.010)


# --------------------------------------------------------- mixed creatures ----
def _made(b: Beast, make, args: tuple, more: dict, after=None) -> None:
    make(b, *args, **more)
    if after is not None:
        after(b)


def _qilin(b: Beast) -> None:
    _four(b, (170, 196, 176), (246, 236, 208), long=1.0, leg=0.70, thick=0.062, deep=0.27, loin=0.25, neck=(-0.30, -0.40), throat=0.14, skull=0.10, nose=(-0.10, 0.04), snout=0.05, ears="none", tail="horse", hoof=True, fur=0.0)
    for k in range(16):
        x, y = -0.05 + 0.15 * (k % 8), -0.12 + 0.13 * (k // 8)
        b.layers[1]["marks"].append(([(x - 0.04, y), (x, y + 0.05), (x + 0.04, y)], 0.014, 0.010, SUMI, 150))
    b.top.clear()
    for fx, fy in ((0.03, 0.84), (1.08, 0.84), (-0.22, 0.81), (0.81, 0.84)):
        b.line([(fx - 0.035, fy), (fx + 0.035, fy)], 0.07, 0.07)
    _dragon_head(b, -0.34, -0.46, 0.92, (170, 196, 176), (214, 164, 112), True, True)
    _flames(b, [(0.36, -0.30), (1.24, -0.18)], 0.13)


def _suanni(b: Beast) -> None:
    _cat(b, (216, 180, 130), (246, 234, 206), mane=(150, 122, 96), deep=0.32, thick=0.12, teeth=True, tail="bush", skull=0.22)
    for x, y in ((-0.10, -0.32), (-0.02, -0.10), (-0.12, 0.10), (-0.30, 0.18), (-0.26, -0.48)):
        b.line(_curl(x, y, 0.085), 0.022, 0.014)
    for x, y in ((-0.74, -0.34), (-0.86, -0.06), (-0.70, 0.22)):
        b.line(_curl(x, y, 0.12, -1), 0.022, 0.012, (128, 132, 146), 200)


def _snake_tail(b: Beast, colour, x: float, y: float) -> None:
    b.part(colour), b.limb([(x, y), (x + 0.30, y + 0.10), (x + 0.42, y - 0.22), (x + 0.24, y - 0.48)], 0.065, 0.06, 0.055, 0.05), b.limb([(x + 0.24, y - 0.48), (x + 0.12, y - 0.50)], 0.065, 0.04)
    b.eye(x + 0.17, y - 0.53, 0.016, (244, 214, 140)), b.line([(x + 0.09, y - 0.49), (x - 0.02, y - 0.52)], 0.014, 0.008, (176, 92, 92))


def _nue(b: Beast) -> None:
    _cat(b, (190, 150, 112), (232, 208, 170), stripes=6, tail="none", ears="none", skull=0.12, nose=(-0.05, 0.03), snout=0.06, whiskers=False, deep=0.30, thick=0.12, fur=0.05)
    b.top.clear(), _snake_tail(b, (150, 168, 120), 1.18, -0.06)
    b.part((126, 90, 72), None, 0.09), b.limb([(-0.34, -0.28), (-0.30, -0.16)], 0.27, 0.24)
    _head(b, -0.42, -0.24, 0.17, (228, 170, 150), fierce=True, tusks=True)


def _fei(b: Beast) -> None:
    _four(b, (116, 104, 110), None, **{**beasts._OX, "tail": "none", "fur": 0.07, "eye": None})
    b.top = [t for t in b.top if len(t[0]) > 1]
    _snake_tail(b, (150, 168, 120), 1.40, -0.04)
    b.part((244, 240, 230)), b.limb([(-0.46, -0.03), (-0.64, 0.14)], 0.20, 0.13), _ball(b, -0.54, 0.0, 0.075, IVORY), b.eye(-0.55, 0.0, 0.036)
    for x in (-0.72, -0.64):
        b.top.append(([(x, 0.18)], 0.018, 0.018, SUMI, 255))
    b.line([(-0.74, 0.25), (-0.60, 0.26)], 0.018, 0.012)


def _kui(b: Beast) -> None:
    c = (128, 136, 150)
    b.part(c, None, 0.02), b.limb([(0.24, 0.12), (0.20, 0.52), (0.30, 0.84)], 0.26, 0.15, 0.12)
    b.limb([(-0.06, -0.02), (0.30, -0.06), (0.62, 0.06)], 0.32, 0.32, 0.24), b.limb([(0.80, 0.0), (0.98, 0.22), (0.96, 0.44)], 0.04, 0.03, 0.05)
    b.mark([(0.02, 0.22), (0.10, 0.40)], 0.02, 0.01), b.line([(0.19, 0.93), (0.41, 0.93)], 0.09, 0.09)
    b.part(c), b.limb([(-0.22, -0.18), (-0.38, -0.12)], 0.22, 0.20), b.limb([(-0.40, -0.10), (-0.56, 0.04)], 0.18, 0.115)
    b.eye(-0.44, -0.18, 0.028, IVORY), b.top.append(([(-0.62, 0.0)], 0.022, 0.022, SUMI, 255)), b.line([(-0.64, 0.09), (-0.46, 0.12)], 0.02, 0.012), b.line([(-0.54, -0.24), (-0.36, -0.28)], 0.03, 0.02)
    _bolts(b, [(-0.72, -0.55), (0.62, -0.62), (0.86, -0.34)], 0.26)


def _chiwen(b: Beast) -> None:
    b.part((150, 178, 184), (240, 232, 204), 0.0)
    b.limb([(-0.20, 0.34), (0.18, 0.44), (0.42, 0.20), (0.34, -0.16), (0.10, -0.44)], 0.20, 0.25, 0.22, 0.15, 0.07)
    b.limb([(0.10, -0.42), (-0.12, -0.58), (-0.30, -0.54)], 0.07, 0.09, 0.015), b.limb([(0.10, -0.44), (0.20, -0.68), (0.10, -0.86)], 0.07, 0.09, 0.015)
    for k in range(12):
        x, y = ((0.10, 0.44), (0.24, 0.42), (0.36, 0.34), (0.42, 0.22), (0.43, 0.08), (0.38, -0.08), (0.16, 0.30), (0.28, 0.26), (0.32, 0.12), (0.32, -0.02), (0.28, -0.18), (0.20, -0.30))[k]
        b.mark([(x - 0.05, y - 0.02), (x, y + 0.03), (x + 0.05, y - 0.02)], 0.014, 0.010, alpha=160)
    for x, y, dx, dy in ((0.44, 0.44, 0.12, 0.10), (0.62, 0.24, 0.15, 0.0), (0.56, -0.02, 0.14, -0.08), (0.44, -0.24, 0.12, -0.10)):
        b.line([(x - 0.04, y), (x + dx, y + dy)], 0.06, 0.012)
    _dragon_head(b, -0.26, 0.28, 1.15, (150, 178, 184), (112, 128, 140), False, True)


def _bixi(b: Beast) -> None:
    b.part((204, 202, 200), None, 0.0, 0.01), b.limb([(0.06, -0.92), (0.12, -0.26)], 0.17, 0.17), b.limb([(0.24, -0.92), (0.22, -0.26)], 0.17, 0.17), b.limb([(0.0, -1.04), (0.30, -1.04)], 0.13, 0.13)
    for k in range(5):
        for q in (0.06, 0.24):
            b.mark([(q - 0.05, -0.86 + 0.12 * k), (q + 0.04, -0.85 + 0.12 * k)], 0.024, 0.018), b.mark([(q, -0.90 + 0.12 * k), (q - 0.01, -0.82 + 0.12 * k)], 0.018, 0.014)
    _turtle(b, (140, 150, 134), None or (170, 176, 152)), b.top.clear()
    _dragon_head(b, -0.62, -0.08, 0.95, (170, 176, 152), (120, 128, 116), False, True)


def _bifang(b: Beast) -> None:
    _bird(b, (120, 146, 178), (206, 218, 228), neck=0.52, legs=0.62, beak="long", head=0.085, plump=0.22, tail=0.34, crest=True, wing=(96, 122, 158), bill=IVORY)
    b.top = [t for t in b.top if not (t[0][0][0] > 0.10 and t[0][-1][1] > 0.6)]       # it has but one leg
    for x, y in ((-0.05, 0.10), (0.05, 0.02), (0.20, 0.17), (-0.02, -0.05)):
        b.layers[1]["marks"].append(([(x, y)], 0.045, 0.045, (208, 138, 110), 240))
    _flames(b, [(-0.52, 0.80), (0.50, 0.82), (0.62, -0.20)], 0.17)


def _nuppeppo(b: Beast) -> None:
    c = (238, 206, 190)
    b.part(_dark(c, 0.9)), b.limb([(0.18, 0.50), (0.20, 0.80), (0.08, 0.84)], 0.13, 0.10, 0.06), b.limb([(-0.18, 0.50), (-0.18, 0.80), (-0.30, 0.84)], 0.13, 0.10, 0.06)
    b.part(c, None, 0.0, 0.08), b.limb([(0.0, -0.20), (0.02, 0.14), (0.0, 0.44)], 0.34, 0.42, 0.40), b.limb([(-0.36, 0.20), (-0.56, 0.36), (-0.60, 0.48)], 0.13, 0.09, 0.07), b.limb([(0.38, 0.20), (0.58, 0.36), (0.60, 0.48)], 0.13, 0.09, 0.07)
    for y, w in ((0.36, 0.30), (0.52, 0.34), (0.66, 0.26)):
        b.mark([(-w, y - 0.04), (0.0, y + 0.05), (w, y - 0.04)], 0.026, 0.014)
    for x in (-0.20, 0.08):
        b.mark([(x - 0.09, -0.14), (x, -0.09), (x + 0.09, -0.13)], 0.034, 0.016), b.mark([(x - 0.08, -0.24), (x + 0.08, -0.25)], 0.024, 0.012)
    b.mark([(-0.07, -0.06), (-0.10, 0.06), (0.0, 0.08)], 0.024, 0.014), b.mark([(-0.22, 0.20), (-0.05, 0.16), (0.12, 0.20)], 0.036, 0.018)


def _hundun(b: Beast) -> None:
    c = (212, 160, 134)
    for s in (1, -1):
        for y, z in ((-0.20, -0.52), (0.02, -0.14)):
            b.part((228, 206, 178)), b.limb([(0.20 * s, y), (0.56 * s, z), (0.86 * s, z + 0.02)], 0.09, 0.11, 0.03)
            for q in (0.55, 0.70, 0.84):
                b.limb([(q * 0.8 * s, z + 0.04), (q * s, z + 0.24)], 0.09, 0.02)
    for x in (-0.34, -0.20, -0.06, 0.08, 0.22, 0.36):
        b.part(_dark(c, 0.88)), b.limb([(x * 0.8, 0.40), (x, 0.78), (x - 0.05, 0.80)], 0.10, 0.065, 0.055)
    b.part(c, None, 0.03, 0.08), b.limb([(-0.06, -0.08), (0.0, 0.20), (0.04, 0.34)], 0.36, 0.46, 0.38)
    for p in ([(-0.26, -0.20), (-0.05, -0.12), (0.18, -0.22)], [(-0.34, 0.10), (0.0, 0.22), (0.34, 0.08)], [(-0.24, 0.46), (0.04, 0.54), (0.28, 0.44)]):
        b.mark(p, 0.030, 0.012)


def _centipede(b: Beast, colour) -> None:
    way, _ = beasts._spline([(-0.50, -0.36), (-0.20, -0.56), (0.20, -0.42), (0.16, -0.08), (-0.24, 0.10), (-0.36, 0.40), (0.04, 0.56), (0.50, 0.40), (0.72, 0.10)], [0.1], 4)
    for i in range(1, len(way) - 1):
        (x, y), (tx, ty) = way[i], way[i + 1] - way[i - 1]
        q = max(1e-6, math.hypot(tx, ty))
        for s in (1, -1):
            nx, ny = -ty / q * s, tx / q * s
            b.under.append(([(x, y), (x + nx * 0.17, y + ny * 0.17), (x + nx * 0.25 + tx * 0.3, y + ny * 0.25 + ty * 0.3)], 0.040, 0.012, (170, 104, 80), 255)), b.under.append(([(x + nx * 0.1, y + ny * 0.1), (x + nx * 0.18, y + ny * 0.18), (x + nx * 0.26 + tx * 0.3, y + ny * 0.26 + ty * 0.3)], 0.018, 0.010, SUMI, 240))
    b.part(colour, None, 0.0, 0.004)
    for i in range(len(way) - 1, 0, -1):
        r = 0.105 if i < len(way) - 6 else 0.105 - 0.013 * (i - len(way) + 6)
        b.limb([tuple(way[i]), tuple(way[i] + 0.001)], r, r)
        (x, y), (tx, ty) = way[i], way[i] - way[i - 1]
        q = max(1e-6, math.hypot(tx, ty))
        b.mark([(x - ty / q * r, y + tx / q * r), (x + tx * 0.2, y + ty * 0.2), (x + ty / q * r, y - tx / q * r)], 0.022, 0.018)
    b.part((206, 134, 104)), b.limb([(-0.50, -0.36), (-0.60, -0.28)], 0.13, 0.12)
    b.eye(-0.62, -0.34, 0.024, (244, 214, 140)), b.eye(-0.52, -0.26, 0.022, (244, 214, 140))
    for p in ([(-0.68, -0.24), (-0.80, -0.14), (-0.70, -0.06)], [(-0.60, -0.17), (-0.62, -0.04), (-0.54, 0.0)]):
        b.line(p, 0.050, 0.012)
    b.line([(-0.62, -0.42), (-0.76, -0.62), (-0.96, -0.62)], 0.022, 0.010), b.line([(-0.68, -0.34), (-0.90, -0.42), (-1.02, -0.32)], 0.022, 0.010)


def _spider_woman(b: Beast) -> None:
    for s in (1, -1):
        for kx, ky, fx, fy in ((0.44, 0.10, 0.66, 0.62), (0.58, 0.14, 0.90, 0.70), (0.52, 0.26, 0.78, 0.92), (0.38, 0.40, 0.46, 0.96)):
            b.under.append(([(0.14 * s, 0.48), (kx * s, ky), (kx * s, ky + 0.01), (fx * s, fy)], 0.058, 0.016, SUMI, 240))
    b.part((86, 78, 92), None, 0.03), b.limb([(0.16, 0.56), (0.24, 0.62)], 0.30, 0.31)
    b.mark([(0.16, 0.44), (0.32, 0.44), (0.18, 0.68), (0.34, 0.68), (0.16, 0.44)], 0.05, 0.045, (206, 160, 96), 245)
    skin, coat = (248, 232, 220), (186, 142, 156)
    b.part(coat), b.limb([(0.0, -0.14), (0.0, 0.16), (0.02, 0.48)], 0.17, 0.15, 0.20)
    b.mark([(-0.14, -0.28), (0.0, -0.05), (0.06, 0.08)], 0.036, 0.024, (240, 230, 214), 245), b.mark([(0.16, -0.28), (0.01, -0.06)], 0.036, 0.024, (240, 230, 214), 245), b.mark([(-0.20, 0.16), (0.22, 0.16)], 0.09, 0.08, (112, 90, 112), 250)
    for s in (1, -1):
        b.part(coat), b.limb([(0.13 * s, -0.18), (0.32 * s, 0.02), (0.36 * s, -0.10)], 0.085, 0.08, 0.10), b.part(skin), b.limb([(0.37 * s, -0.18), (0.38 * s, -0.22)], 0.048, 0.044)
    b.part(skin), b.limb([(0, -0.24), (0, -0.38)], 0.06, 0.06), _head(b, -0.02, -0.50, 0.15, skin, hair=INKY, style="long")
    _inlay(b, [(-0.10, -0.68), (0.20, -0.72)], 0.024, 0.014, OCHRE)


def _sea_giant(b: Beast) -> None:
    b.part((88, 92, 112), None, 0.0), b.limb([(0, -0.30), (0, 0.10), (0, 0.50)], 0.34, 0.38, 0.52)
    for x in (-0.15, 0.13):
        _ball(b, x, -0.24, 0.072, IVORY), b.eye(x, -0.24, 0.030)
    for y, w, c in ((0.62, 0.86, (170, 196, 214)), (0.78, 0.98, (150, 182, 204))):
        b.part(c)
        b.limb([(-w, y), (-w * 0.5, y - 0.05), (0, y + 0.02), (w * 0.5, y - 0.05), (w, y)], 0.06, 0.11, 0.10, 0.11, 0.06)
        for k in range(5):
            x = -w * 0.8 + w * 0.4 * k
            b.line(_curl(x, y - 0.06, 0.08, 1, 2.4), 0.024, 0.012)


def _spirit(b: Beast, colour, kind="flame", face=True, core=None) -> None:
    """An element that took shape: a flame, a cloud, a wave or a storm."""
    if kind == "flame":
        b.part(colour, None, 0.02, 0.06), b.limb([(0.0, 0.62), (0.0, 0.30)], 0.30, 0.36)
        for x, y, r in ((-0.34, -0.12, 0.12), (-0.12, -0.50, 0.14), (0.14, -0.34, 0.13), (0.36, -0.02, 0.11)):
            b.limb([(x * 0.6, 0.24), (x * 1.05, (y + 0.2) / 2), (x * 0.8 + 0.06, y)], r + 0.08, r, 0.012)
        b.part(core or IVORY, None, 0.0), b.limb([(0.0, 0.68), (0.0, 0.46), (0.03, 0.16)], 0.18, 0.20, 0.02)
        eyes = 0.44
    else:
        b.part(colour, None, 0.0, 0.05)
        for x, y, r in ((-0.38, 0.12, 0.20), (-0.12, -0.10, 0.28), (0.24, -0.02, 0.26), (0.44, 0.20, 0.17), (0.0, 0.26, 0.30)):
            b.limb([(x, y), (x, y + 0.02)], r, r)
        b.limb([(0.04, 0.40), (0.18, 0.66), (0.06, 0.88)], 0.18, 0.09, 0.012)
        for x, y, t in ((-0.34, 0.12, 1), (0.30, 0.02, -1), (0.0, 0.40, 1)):
            b.mark(_curl(x, y, 0.13, t), 0.026, 0.014)
        eyes = 0.06
    if face:
        for x in (-0.12, 0.10):
            b.eye(x, eyes, 0.034, None if kind == "flame" else IVORY), b.line([(x - 0.07 * (1 if x < 0 else -1), eyes - 0.09), (x + 0.06 * (1 if x < 0 else -1), eyes - 0.05)], 0.030, 0.018)
        b.line([(-0.09, eyes + 0.12), (0.0, eyes + 0.10), (0.09, eyes + 0.12)], 0.028, 0.014)


def _wisp(b: Beast, colour, sparks=False) -> None:
    b.part(colour, None, 0.0, 0.04), b.limb([(0.0, 0.10), (0.10, -0.24), (-0.02, -0.52), (0.10, -0.72)], 0.27, 0.17, 0.08, 0.012)
    b.part(IVORY), b.limb([(0.0, 0.12), (0.02, 0.0)], 0.14, 0.10)
    b.line(_curl(-0.46, 0.0, 0.10), 0.022, 0.010, _dark(colour, 0.7)), b.line(_curl(0.48, -0.20, 0.11, -1), 0.022, 0.010, _dark(colour, 0.7)), b.line([(-0.3, 0.52), (0.3, 0.52)], 0.012, 0.010, (150, 150, 162), 160)
    if sparks:
        _bolts(b, [(-0.40, -0.52), (0.44, 0.14)], 0.24)


def _worm(b: Beast, colour, leech=False) -> None:
    b.part(colour, None, 0.0, 0.01)
    way = [(0.92, 0.50), (0.60, 0.40), (0.30, 0.52), (0.02, 0.36), (-0.06, 0.0), (-0.30, -0.16)]
    b.limb(way, 0.05, 0.14, 0.18, 0.20, 0.19, 0.16)
    smooth, r = beasts._spline(way, [0.05, 0.14, 0.18, 0.20, 0.19, 0.16])
    for i in range(3, len(smooth) - 1, 2):
        (x, y), (tx, ty) = smooth[i], smooth[i] - smooth[i - 1]
        q = max(1e-6, math.hypot(tx, ty))
        b.mark([(x - ty / q * r[i], y + tx / q * r[i]), (x + tx * 0.8, y + ty * 0.8), (x + ty / q * r[i], y - tx / q * r[i])], 0.020, 0.014, alpha=180)
    b.part(_dark(colour, 0.9)), b.limb([(-0.32, -0.16), (-0.40, -0.18)], 0.18, 0.17), _ball(b, -0.44, -0.18, 0.105, (92, 70, 78))
    for a in np.linspace(0, 2 * math.pi, 9)[:-1]:
        b.line([(-0.44 + 0.105 * math.cos(a), -0.18 + 0.105 * math.sin(a)), (-0.44 + 0.05 * math.cos(a), -0.18 + 0.05 * math.sin(a))], 0.036, 0.008, IVORY, 255)
    if not leech:
        for s in (-1, 1):
            b.line([(-0.34, -0.18 + 0.17 * s), (-0.54, -0.18 + 0.30 * s), (-0.68, -0.18 + 0.12 * s)], 0.055, 0.012)


def _eye_beast(b: Beast, colour, floating=False) -> None:
    for k in range(7):
        x = -0.42 + 0.14 * k
        b.part(_dark(colour, 0.9), None, 0.0, 0.01), b.limb([(x * 0.6, 0.20), (x * 1.1, 0.46), (x * 1.25 + (0.08 if k % 2 else -0.08), 0.68)], 0.09, 0.06, 0.012)
    b.part(colour, None, 0.02), b.limb([(0, -0.06), (0, 0.04)], 0.42, 0.42)
    if floating:
        for x, y in ((-0.16, -0.24), (0.10, -0.32), (0.20, -0.06), (-0.10, 0.02), (0.02, 0.22)):
            b.mark([(x, y)], 0.045, 0.045, _dark(colour, 0.75), 190)
        return
    _ball(b, -0.10, -0.02, 0.24, IVORY), _ball(b, -0.15, -0.01, 0.115, OCHRE), b.top.append(([(-0.16, -0.01)], 0.060, 0.060, SUMI, 255)), b.top.append(([(-0.19, -0.05)], 0.022, 0.022, (255, 255, 255), 255))
    b.line([(-0.40, -0.14), (-0.14, -0.31), (0.16, -0.16)], 0.050, 0.030)


def _lost_head(b: Beast, colour, hair=INKY, round_body=False) -> None:
    b.part(hair, None, 0.10), b.limb([(0.10, -0.20), (0.26, 0.20), (0.30, 0.62)], 0.42, 0.34, 0.10), b.part(colour, None, 0.03 if round_body else 0.0), b.limb([(0, -0.10), (-0.02, 0.16)], 0.40, 0.34)
    if round_body:
        for x in (-0.18, 0.16):
            b.line([(x, 0.44), (x, 0.66), (x - 0.12, 0.68)], 0.07, 0.05)
    for x in (-0.20, 0.10):
        b.eye(x, -0.08, 0.050, IVORY), b.line([(x - 0.12, -0.20 + (0.0 if x < 0 else 0.05)), (x + 0.12, -0.15 - (0.0 if x < 0 else 0.05))], 0.045, 0.028)
    b.line([(-0.28, 0.22), (-0.04, 0.15), (0.20, 0.21), (0.0, 0.33), (-0.28, 0.22)], 0.036, 0.036)
    for x in (-0.20, -0.10, 0.0, 0.10):
        b.line([(x, 0.20), (x + 0.005, 0.27)], 0.042, 0.010, IVORY)


def _coins(b: Beast) -> None:
    for k, (x, y) in enumerate(((-0.36, 0.50), (0.0, 0.54), (0.36, 0.48), (-0.18, 0.22), (0.20, 0.20), (0.02, -0.10))):
        _ball(b, x, y, 0.185, (220, 190, 126)), b.line([(x + 0.135 * math.cos(a), y + 0.135 * math.sin(a)) for a in np.linspace(0, 6.3, 12)], 0.012, 0.012, alpha=170)
        q = 0.045
        b.line([(x - q, y - q), (x + q, y - q), (x + q, y + q), (x - q, y + q), (x - q, y - q)], 0.030, 0.030)
        if k in (3, 5):
            b.eye(x - 0.09, y - 0.05, 0.020, IVORY), b.eye(x + 0.09, y - 0.05, 0.020, IVORY)
    b.part(IVORY), b.limb([(0, 0.5), (0, 0.51)], 0.01, 0.01)


def _crab(b: Beast, colour, hot=None) -> None:
    for s in (1, -1):
        for k in range(3):
            b.under.append(([(0.24 * s, 0.16 + 0.06 * k), ((0.60 + 0.02 * k) * s, 0.04 + 0.12 * k), ((0.72 - 0.04 * k) * s, 0.42 + 0.06 * k)], 0.062, 0.020, SUMI, 240))
        b.part(_dark(colour, 0.92)), b.limb([(0.32 * s, 0.02), (0.60 * s, -0.12), (0.58 * s, -0.30)], 0.07, 0.07, 0.08), b.limb([(0.58 * s, -0.36), (0.66 * s, -0.56)], 0.12, 0.03), b.limb([(0.50 * s, -0.38), (0.42 * s, -0.56)], 0.09, 0.02)
        b.line([(0.12 * s, -0.10), (0.15 * s, -0.26)], 0.032, 0.028), _ball(b, 0.15 * s, -0.29, 0.034, IVORY), b.eye(0.15 * s, -0.29, 0.016)
    b.part(colour, None, 0.02), b.limb([(-0.24, 0.12), (0.24, 0.12)], 0.22, 0.22), b.limb([(0, 0.04), (0, 0.10)], 0.26, 0.26)
    b.mark([(-0.24, 0.02), (0.0, 0.10), (0.24, 0.02)], 0.028, 0.018), b.mark([(-0.12, 0.24), (0.0, 0.28), (0.12, 0.24)], 0.024, 0.014)
    for x, y in ((-0.22, 0.14), (0.0, 0.0), (0.20, 0.16)) if hot else ():
        b.spot(x, y, 0.06, hot, 245)


def _ant(b: Beast, colour, wings=False, crown=False, big=1.0) -> None:
    for k, x in enumerate((-0.10, 0.04, 0.18)):
        for s in (0.0, 0.10):
            b.under.append(([(x + s, 0.06), (x - 0.22 + 0.22 * k + s, -0.12), (x - 0.34 + 0.34 * k + s, 0.46)], 0.050, 0.016, SUMI, 240))
    b.part(colour, None, 0.0, 0.01), b.limb([(0.38, 0.04), (0.62, 0.10), (0.86, 0.20)], 0.12, 0.22 * big, 0.06), b.limb([(0.24, 0.02), (0.34, 0.03)], 0.05, 0.05)
    for x in (0.52, 0.64, 0.76):
        b.mark([(x, -0.16), (x + 0.05, 0.10), (x, 0.32)], 0.022, 0.016)
    b.part(colour, None, 0.0), b.limb([(-0.12, 0.02), (0.14, 0.0)], 0.13, 0.14)
    if wings:
        for y in (0.0, 0.10):
            b.part(IVORY), b.limb([(0.06, -0.08 - y), (0.46, -0.36 - y), (0.82, -0.36 - y * 2)], 0.03, 0.11, 0.05), b.mark([(0.08, -0.10 - y), (0.80, -0.38 - y * 2)], 0.014, 0.010, alpha=150)
    b.part(colour, None, 0.0), b.limb([(-0.30, -0.04), (-0.38, 0.02)], 0.16, 0.13)
    b.line([(-0.46, 0.08), (-0.62, 0.12), (-0.60, 0.24)], 0.050, 0.012), b.line([(-0.40, 0.12), (-0.50, 0.24), (-0.42, 0.30)], 0.045, 0.012), b.line([(-0.36, -0.18), (-0.48, -0.42), (-0.68, -0.40)], 0.024, 0.014), b.line([(-0.28, -0.18), (-0.32, -0.46), (-0.48, -0.54)], 0.024, 0.014)
    b.eye(-0.38, -0.06, 0.032, (240, 214, 150))
    if crown:
        for q in (-0.34, -0.25, -0.16):
            _inlay(b, [(q, -0.16), (q + 0.02, -0.34)], 0.055, 0.010, OCHRE)


def _mantis(b: Beast, colour) -> None:
    for x, fx in ((0.20, 0.02), (0.26, 0.40), (0.34, 0.66), (0.14, -0.14)):
        b.under.append(([(x, 0.18), ((x + fx) / 2 + 0.06, -0.02), (fx, 0.62)], 0.045, 0.016, SUMI, 240))
    b.part(colour, (232, 232, 190), 0.0), b.limb([(0.10, 0.06), (0.46, 0.18), (0.86, 0.30)], 0.09, 0.14, 0.03), b.limb([(0.12, 0.08), (-0.06, -0.20), (-0.18, -0.44)], 0.08, 0.06, 0.06)
    b.part(_dark(colour, 0.9)), b.limb([(0.10, -0.02), (0.48, 0.06), (0.92, 0.22)], 0.06, 0.09, 0.02)
    for dx in (0.10, 0.0):
        b.part(colour, None, 0.0, 0.01), b.limb([(-0.14 + dx, -0.30), (-0.34 + dx, -0.06), (-0.50 + dx, -0.36)], 0.045, 0.06, 0.05), b.limb([(-0.50 + dx, -0.36), (-0.52 + dx, -0.02)], 0.045, 0.010)
        for k in range(3):
            b.line([(-0.505 + dx, -0.26 + 0.07 * k), (-0.45 + dx, -0.24 + 0.07 * k)], 0.022, 0.008)
    b.part(colour), b.limb([(-0.16, -0.52), (-0.30, -0.42)], 0.10, 0.045), b.eye(-0.20, -0.58, 0.036, (240, 214, 150)), b.line([(-0.14, -0.60), (-0.26, -0.84), (-0.44, -0.86)], 0.020, 0.010), b.line([(-0.10, -0.60), (-0.10, -0.86), (-0.24, -0.96)], 0.020, 0.010)


def _dragonfly(b: Beast) -> None:
    for (x, y), w in (((-0.10, -0.70), 0.12), ((0.34, -0.66), 0.12), ((-0.26, 0.40), 0.10), ((0.20, 0.46), 0.10)):
        b.part((224, 234, 240)), b.limb([(-0.14, -0.10), ((x - 0.14) / 2, (y - 0.1) / 2), (x, y)], 0.035, w * 0.9, w), b.mark([(-0.14, -0.10), (x, y)], 0.016, 0.010, alpha=170)
    b.part((140, 176, 178), None, 0.0, 0.01), b.limb([(-0.10, -0.08), (0.30, 0.02), (0.84, 0.20)], 0.12, 0.06, 0.035)
    for k in range(6):
        b.mark([(0.18 + 0.11 * k, -0.08), (0.17 + 0.11 * k, 0.22)], 0.018, 0.016)
    b.part((140, 176, 178)), b.limb([(-0.28, -0.12), (-0.34, -0.10)], 0.12, 0.11), _ball(b, -0.36, -0.15, 0.062, (206, 150, 120)), b.line([(-0.42, 0.0), (-0.48, 0.10)], 0.040, 0.010)
    for x in (-0.16, -0.06, 0.04):
        b.line([(x, 0.02), (x - 0.10, 0.14), (x - 0.06, 0.24)], 0.026, 0.012)


def _mer(b: Beast) -> None:
    b.part((150, 184, 188), (236, 234, 212), 0.0), b.limb([(0.0, 0.10), (0.14, 0.42), (0.42, 0.62), (0.66, 0.46)], 0.17, 0.17, 0.10, 0.05), b.limb([(0.66, 0.46), (0.76, 0.24), (0.70, 0.08)], 0.05, 0.09, 0.012), b.limb([(0.66, 0.46), (0.90, 0.44), (1.0, 0.32)], 0.05, 0.08, 0.012)
    for k in range(9):
        x, y = -0.06 + 0.10 * (k % 3) + 0.06 * (k // 3), 0.22 + 0.11 * (k // 3)
        b.mark([(x - 0.04, y), (x, y + 0.04), (x + 0.04, y)], 0.013, 0.010, alpha=150)
    skin = (240, 222, 204)
    b.part(skin), b.limb([(0.0, -0.22), (0.0, 0.06)], 0.16, 0.13), b.limb([(0.13, -0.24), (0.26, -0.02), (0.20, 0.14)], 0.075, 0.06, 0.05), b.limb([(-0.13, -0.24), (-0.28, -0.08), (-0.36, -0.20)], 0.075, 0.06, 0.05)
    b.mark([(-0.18, -0.18), (0.0, -0.12), (0.18, -0.18)], 0.09, 0.09, (178, 150, 176), 245), b.line([(-0.38, -0.66), (-0.36, 0.56)], 0.034, 0.030), b.line([(-0.46, -0.78), (-0.44, -0.62), (-0.38, -0.60), (-0.31, -0.62), (-0.30, -0.78)], 0.030, 0.024), b.line([(-0.38, -0.60), (-0.38, -0.84)], 0.034, 0.010)
    _head(b, -0.02, -0.50, 0.15, skin, hair=(110, 140, 150), style="long"), _ball(b, 0.04, 0.0, 0.03, IVORY)


def _long_neck(b: Beast) -> None:
    _four(b, (178, 164, 130), (226, 214, 180), long=1.0, deep=0.36, loin=0.30, leg=0.66, thick=0.12, neck=(-0.44, -0.92), throat=0.13, skull=0.12, nose=(-0.18, 0.05), snout=0.075, ears="none", tail="long", fur=0.0)


def _rider(b: Beast) -> None:
    _four(b, (110, 108, 118), (188, 180, 172), **{**beasts._WOLF, "deep": 0.30, "teeth": True, "fur": 0.07, "eye": (228, 190, 96)})
    skin, coat = (160, 184, 128), (150, 112, 88)
    b.part(coat), b.limb([(0.46, -0.58), (0.48, -0.34)], 0.15, 0.17), b.limb([(0.46, -0.24), (0.34, -0.06), (0.36, 0.18)], 0.10, 0.075, 0.055), b.mark([(0.30, -0.36), (0.64, -0.36)], 0.06, 0.06, (84, 72, 74), 250)
    b.line([(0.62, -0.10), (-0.42, -0.96)], 0.034, 0.030), _inlay(b, [(-0.38, -0.93), (-0.54, -1.06)], 0.055, 0.008, STEEL)
    b.part(coat), b.limb([(0.36, -0.60), (0.22, -0.46)], 0.085, 0.07), b.part(skin), b.limb([(0.16, -0.47), (0.15, -0.48)], 0.055, 0.05)
    _head(b, 0.42, -0.86, 0.15, skin, hair=INKY, style="tail", ears="huge", fierce=True, grin=True)


def _on_clouds(b: Beast) -> None:
    _clouds(b, [(-0.52, 0.70), (0.0, 0.92), (0.60, 0.92), (1.02, 0.60), (-0.50, 0.20)], 0.17)


def _engine(b: Beast) -> None:
    for x in (-0.44, 0.0, 0.44):
        _ball(b, x, 0.62, 0.17, (190, 156, 116)), _ball(b, x, 0.62, 0.05, (120, 98, 84))
        for a in np.linspace(0, math.pi, 5)[:-1]:
            b.line([(x + 0.15 * math.cos(a), 0.62 + 0.15 * math.sin(a)), (x - 0.15 * math.cos(a), 0.62 - 0.15 * math.sin(a))], 0.022, 0.022)
    b.part((176, 150, 116), None, 0.0, 0.01), b.limb([(-0.52, 0.34), (0.56, 0.34)], 0.17, 0.17), b.limb([(-0.20, 0.0), (0.34, 0.0)], 0.22, 0.22)
    for x in (-0.44, -0.20, 0.04, 0.28, 0.52):
        b.mark([(x, 0.18), (x, 0.50)], 0.022, 0.020), b.mark([(x + 0.05, 0.22)], 0.018, 0.018)
    b.part((206, 176, 124)), b.limb([(-0.24, -0.06), (-0.86, -0.22)], 0.13, 0.11), _ball(b, -0.90, -0.23, 0.075, (74, 66, 74)), b.mark([(-0.50, -0.30), (-0.46, 0.0)], 0.04, 0.04)
    b.limb([(0.30, -0.18), (0.32, -0.44)], 0.09, 0.075), b.line(_curl(0.38, -0.64, 0.12), 0.026, 0.012, (120, 124, 138))
    b.eye(0.0, -0.06, 0.050, (236, 184, 110)), b.eye(0.22, -0.06, 0.050, (236, 184, 110))


def _blob(b: Beast, colour) -> None:
    b.part(colour, None, 0.03, 0.08), b.limb([(0, 0.10), (0, 0.24)], 0.42, 0.42), b.limb([(-0.30, -0.06), (0.26, -0.10)], 0.20, 0.22)
    for x, y, r in ((-0.22, 0.0, 0.05), (0.12, -0.08, 0.065), (0.24, 0.24, 0.045)):
        b.eye(x, y, r * 0.6, IVORY), b.mark([(x - r * 1.7, y - r), (x, y - r * 1.8), (x + r * 1.7, y - r)], 0.024, 0.014)
    b.mark([(-0.24, 0.32), (-0.02, 0.40), (0.18, 0.44)], 0.050, 0.020), b.mark([(-0.34, 0.16), (-0.18, 0.20)], 0.02, 0.01)
    for x in (-0.16, -0.06, 0.05):
        b.line([(x, 0.345), (x, 0.40)], 0.036, 0.010, IVORY)


def _extra(make, args: tuple, more: dict, after) -> tuple:
    return (lambda b: _made(b, make, args, more, after), None, None, {})


def _who(**look) -> tuple:
    return (lambda b: person(b, **look), None, None, {})


def _of(race: str, **look) -> tuple:
    """One of a people, dressed for the fight."""
    base = {k: v for k, v in PEOPLES[race].items() if k not in ("crowned", "men")}
    return _who(**{**base, **look})


_ONI = dict(hair=INKY, style="wild", tusks=True, fierce=True, dress="bare", coat=(228, 188, 110), trim=(180, 140, 80), big=1.35, skull=0.18, legs=0.46, trunk=0.58, weapon="club", stance=1.3, tall=1.7)
_SHAN = dict(skin=(150, 122, 100), paint=CINNABAR, fierce=True, tusks=True, dress="bare", coat=(136, 110, 92), trim=(110, 88, 76), stripes=False, big=1.30, skull=0.19, legs=0.42, trunk=0.60, pose="claws", claws=True, fur=0.06, hair=(120, 92, 78), style="wild", stance=1.3, tall=1.7)
_JIANG = dict(skin=(186, 204, 190), dress="robe", coat=(110, 122, 152), trim=(206, 172, 104), pose="forward", claws=True, hat="qing", fierce=True, hair=INKY, style="tail", tusks=True)
_GHOST = dict(dress="ghost", hair=INKY, style="long", skin=(236, 238, 240), coat=(232, 236, 242), trim=(196, 202, 216), pose="claws", tall=1.7)
_RAKSHA = dict(tusks=True, fierce=True, hair=(168, 100, 72), style="flame", big=1.32, skull=0.18, legs=0.48, trunk=0.60, dress="bare", trim=(150, 110, 80), stripes=False, weapon="sword", horns="nubs", stance=1.25, tall=1.75)
_PUPPET = dict(skin=(214, 184, 140), eyes="holes", dress="armour", coat=(196, 164, 118), trim=(134, 110, 90), hands=(176, 146, 108), pauldrons=(206, 176, 130), hair=(120, 96, 80), style="bun", big=1.05)
_GIANT = dict(dress="bare", big=1.5, skull=0.17, legs=0.48, trunk=0.66, stripes=False, stance=1.35, tall=1.75, fierce=True, hair=INKY, style="wild")
_STONE = dict(dress="bare", big=1.4, skull=0.16, legs=0.46, trunk=0.62, stripes=False, stance=1.35, eyes="two", fierce=True, tall=1.7)
_YAO = dict(dress="coat", big=1.22, legs=0.46, trunk=0.56, muzzle="teeth", fierce=True, claws=True, pose="claws", fur=0.04, tall=1.75)
_SCALY = dict(PEOPLES["dracon"], dress="armour", coat=(150, 168, 170), trim=(206, 176, 110), pauldrons=(166, 184, 184), weapon="glaive", big=1.2)
_GOB = {k: v for k, v in PEOPLES["goblin"].items()}
_KOB = {k: v for k, v in PEOPLES["kobold"].items()}

MYTHS: dict[str, tuple] = {
    # demons and oni
    "orc": _who(**{**_ONI, "skin": (206, 142, 118), "horns": "one", "big": 1.15, "tall": 1.85}), "ogre": _who(**{**_ONI, "skin": (142, 166, 190), "horns": "two"}), "ogre_lord": _who(**{**_ONI, "skin": (200, 112, 94), "horns": "two", "big": 1.5, "beads": (120, 90, 76)}),
    "bugbear": _who(skin=(196, 128, 110), hair=INKY, style="wild", horns="nubs", grin=True, fierce=True, dress="bare", coat=(228, 188, 110), legs=0.34, trunk=0.44, skull=0.20, pose="claws", claws=True), "blind_cave_ogre": _who(**{**_ONI, "skin": (222, 212, 206), "eyes": "none", "hair": None, "horns": "nubs", "coat": (150, 136, 124), "stripes": False}),
    "lesser_demon": _who(**_RAKSHA, skin=(178, 120, 112), coat=(120, 96, 100)), "frost_giant": _who(**{**_RAKSHA, "hair": (206, 222, 236), "weapon": "axe"}, skin=(176, 202, 220), coat=(232, 238, 242)), "poison_giant": _who(**{**_RAKSHA, "weapon": "club", "smoke": (130, 150, 96)}, skin=(168, 182, 128), coat=(116, 112, 88)),
    "pit_fiend": _who(**{**_RAKSHA, "dress": "armour", "hat": "crown", "weapon": "glaive", "horns": None, "cape": (112, 72, 78)}, skin=(170, 98, 92), coat=(110, 100, 112), pauldrons=(130, 116, 124)), "greater_demon": _who(**{**_RAKSHA, "dress": "armour", "horns": "two", "wings": "bat", "wing": (96, 88, 106)}, skin=(150, 146, 176), coat=(206, 182, 124), pauldrons=(216, 192, 134)),
    "demon_prince": _who(**{**_RAKSHA, "dress": "armour", "horns": "antlers", "arms": 2, "cape": (96, 78, 104), "eyes": "three"}, skin=(166, 122, 150), coat=(92, 86, 104), pauldrons=(112, 104, 122)), "horned_fiend": _who(**{**_ONI, "skin": (172, 128, 116), "horns": "ox", "dress": "armour", "coat": (128, 118, 122), "weapon": "trident"}),
    "ash_fiend": _who(skin=(150, 140, 144), horns="nubs", grin=True, fierce=True, dress="bare", coat=(200, 140, 110), stripes=False, legs=0.36, trunk=0.42, skull=0.19, wings="bat", wing=(120, 110, 116), pose="claws", claws=True, tails=1, tail=(0.03, 0.025, 0.03)), "fire_imp": _who(skin=(218, 148, 112), horns="nubs", grin=True, fierce=True, dress="bare", coat=(120, 96, 96), stripes=False, legs=0.36, trunk=0.42, skull=0.19, pose="claws", claws=True, hair=FLAME, style="flame", tails=1, tail=(0.03, 0.025, 0.03)),
    "crundle": _who(skin=(170, 150, 160), horns="two", grin=True, dress="bare", coat=(140, 120, 130), stripes=False, legs=0.32, trunk=0.36, skull=0.19, pose="claws", claws=True), "grimeling": _who(skin=(110, 104, 122), horns="two", fierce=True, grin=True, dress="bare", coat=(80, 74, 90), stripes=False, legs=0.42, trunk=0.50, pose="claws", claws=True, tails=1, tail=(0.04, 0.03, 0.01)),
    "minotaur": _of("umpani", coat=(128, 116, 120), dress="armour", weapon="trident", trim=(180, 120, 96), pauldrons=(146, 132, 134), fierce=True), "lesser_devil": _who(skin=(150, 118, 102), muzzle="fur", ears="tall", snout=0.24, nose=0.075, skull=0.15, mane=(84, 70, 72), dress="armour", coat=(140, 142, 156), trim=(180, 120, 96), pauldrons=(156, 158, 170), weapon="glaive", big=1.2, fierce=True),
    # apes of the mountains
    "satyr": _extra(beasts._ape, ((176, 142, 112), (236, 204, 180)), {}, lambda b: (b.eye(-0.34, -0.50, 0.020, IVORY), _clouds(b, [(-0.72, -0.52), (-0.86, -0.20)], 0.11))), "troll": _who(**_SHAN), "cave_troll": _who(**{**_SHAN, "skin": (176, 172, 176), "hair": (150, 144, 152), "coat": (130, 124, 134)}), "war_troll": _who(**{**_SHAN, "dress": "armour", "coat": (150, 146, 150), "pauldrons": (166, 160, 162), "weapon": "axe", "pose": "hold", "claws": False}),
    "stone_troll": _who(**{**_SHAN, "skin": (172, 170, 166), "hair": (132, 134, 126), "coat": (146, 144, 140), "fur": 0.0, "weapon": "club", "pose": "hold", "claws": False}), "troll_berserker": _who(**{**_SHAN, "skin": (170, 104, 86), "hair": (132, 70, 60), "arms": 2, "coat": (112, 84, 78)}), "troll_king": _who(**{**_SHAN, "skin": (128, 110, 112), "hat": "crown", "cape": (156, 100, 92), "weapon": "club", "pose": "hold", "claws": False, "beads": (222, 206, 172), "big": 1.45}),
    "sasquatch": _who(skin=(150, 112, 84), dress="bare", coat=(140, 104, 78), stripes=False, big=1.45, legs=0.42, trunk=0.62, fur=0.09, pose="claws", hair=(140, 104, 78), style="wild", tall=1.7), "yeti": _who(skin=(236, 238, 238), dress="bare", coat=(226, 230, 234), stripes=False, big=1.45, legs=0.42, trunk=0.62, fur=0.09, pose="claws", claws=True, hair=(226, 230, 234), style="wild", tusks=True, fierce=True, tall=1.7), "blizzard_man": _who(skin=FROST, dress="bare", coat=(188, 208, 226), stripes=False, big=1.3, fur=0.08, pose="claws", claws=True, hair=(236, 242, 248), style="flame", fierce=True),
    "foul_blendec": _extra(beasts._ape, ((140, 116, 150), (196, 170, 190)), {}, None), "strangler": _who(skin=(150, 112, 140), dress="bare", coat=(130, 96, 124), stripes=False, legs=0.36, trunk=0.52, big=1.0, pose="forward", claws=True, fierce=True, fur=0.04, hair=(110, 80, 108), style="wild"), "troglodyte": _who(skin=(168, 158, 140), dress="bare", coat=(134, 118, 98), stripes=False, big=1.15, legs=0.40, trunk=0.54, weapon="club", hair=(110, 100, 92), style="wild", tusks=True), "manera": _extra(beasts._ape, ((140, 160, 116), (206, 208, 160)), {"tail": True}, None), "reacher": _who(skin=(176, 160, 172), dress="bare", coat=(150, 134, 148), stripes=False, big=0.85, legs=0.36, trunk=0.44, pose="forward", arms=2, fur=0.07, skull=0.19, eyes="one"),
    # the dead
    "zombie": _who(**{**_JIANG, "tusks": False}, ), "tomb_mummy": _who(**{**_JIANG, "dress": "armour", "coat": (160, 142, 110), "pauldrons": (176, 156, 120), "hat": "charm", "big": 1.15}), "vampire": _who(**{**_JIANG, "coat": (104, 92, 112), "cape": (150, 90, 92), "wings": "bat", "wing": (108, 98, 116), "skin": (212, 220, 214)}), "vampire_lord": _who(**{**_JIANG, "coat": (150, 120, 88), "skin": (206, 170, 132), "hair": (190, 110, 76), "style": "flame", "hat": None, "tusks": True, "smoke": (206, 150, 100), "eyes": "two"}), "ancient_lich": _who(skin=(206, 204, 178), hair=(226, 226, 222), style="long", beard=(230, 230, 226), dress="robe", coat=(136, 156, 146), trim=(214, 184, 116), weapon="whisk", hat="daoist", fierce=True, smoke=(130, 160, 140), other="gourd"),
    "ghoul": _who(skin=(168, 112, 104), hair=INKY, style="long", ears="huge", fierce=True, grin=True, dress="bare", coat=(130, 116, 104), stripes=False, legs=0.36, trunk=0.44, skull=0.17, pose="claws", claws=True), "grave_mist": _who(**{**_GHOST, "skin": (190, 194, 206), "coat": (170, 176, 192), "smoke": (120, 126, 144), "hair": (130, 134, 150), "fierce": True}), "murphys_ghost": _who(skin=(250, 236, 222), eyes="none", hair=INKY, style="long", dress="robe", coat=(166, 180, 200), trim=(236, 228, 214), pose="sleeves", hat="flower"), "nightstalker": _who(skin=(160, 186, 150), fierce=True, tusks=True, hair=INKY, style="long", dress="robe", coat=(196, 154, 164), trim=(236, 226, 210), pose="claws", claws=True),
    "lifestealer": _who(skin=(244, 244, 240), hair=INKY, style="long", dress="robe", coat=(238, 238, 234), trim=(92, 90, 100), hat="tall", weapon="staff", eyes="two"), "death_lord": _who(skin=(196, 140, 120), beard=INKY, dress="robe", coat=(152, 96, 88), trim=(214, 180, 110), hat="official", weapon="brush", other="ledger", fierce=True, big=1.2, hair=INKY, style="bun"), "frost_wraith": _who(**{**_GHOST, "pose": "sleeves", "coat": (240, 244, 248), "trim": (180, 204, 224), "skin": (246, 246, 248), "smoke": (164, 188, 210)}),
    "shade": _who(**{**_GHOST, "coat": (150, 152, 166), "skin": (206, 208, 216), "hair": None}), "spirit": _who(**{**_GHOST, "skin": (206, 214, 196), "coat": (196, 204, 184), "eyes": "holes", "hair": (150, 150, 146), "claws": True}), "crypt_wraith": _who(**{**_GHOST, "fierce": True, "claws": True, "coat": (232, 230, 226), "smoke": (120, 110, 130)}), "bogeyman": _who(skin=(104, 98, 116), eyes="holes", dress="ghost", coat=(92, 88, 104), trim=(70, 66, 80), pose="claws", claws=True, hair=(70, 66, 80), style="wild"), "maelific": _who(**{**_GHOST, "hat": "crown", "coat": (150, 170, 164), "skin": (206, 220, 210), "fierce": True, "claws": True, "smoke": (110, 140, 130), "big": 1.2, "beard": (200, 206, 204)}),
    "dark_crusader": _who(skin=(180, 196, 196), eyes="holes", dress="armour", coat=(116, 122, 136), pauldrons=(132, 138, 150), trim=(156, 104, 90), hat="helm", weapon="glaive", smoke=(120, 136, 150)), "skeleton": _who(skin=(240, 234, 216), eyes="holes", dress="armour", coat=(168, 150, 128), pauldrons=(180, 162, 138), trim=(130, 108, 90), weapon="sword", shield=(156, 132, 108), big=0.85), "undead_kobold": _who(**{**_KOB, "skin": (186, 192, 176), "eyes": "two"}, dress="coat", coat=(140, 132, 124), weapon="spear"), "rotting_corpse": _who(skin=(170, 180, 142), dress="coat", coat=(150, 134, 112), trim=(120, 108, 94), pose="forward", hair=(110, 104, 92), style="wild", grin=True),
    # guards and puppets
    "savant_guard": _who(**_PUPPET, weapon="spear"), "savant_trooper": _who(**{**_PUPPET, "coat": (176, 150, 120)}, weapon="sword", shield=(190, 156, 112), hat="helm"), "savant_henchman": _who(**{**_PUPPET, "coat": (190, 140, 112), "arms": 2, "big": 1.2}, weapon="glaive", hat="kabuto"), "golem": _who(skin=(206, 160, 130), hair=(176, 132, 108), dress="armour", coat=(200, 154, 124), pauldrons=(208, 162, 132), trim=(170, 126, 104), weapon="spear", big=1.15), "ice_golem": _who(skin=FROST, hair=(186, 208, 226), dress="armour", coat=(196, 216, 232), pauldrons=(210, 226, 238), trim=(160, 190, 212), weapon="spear", big=1.2), "crystal_golem": _who(skin=(176, 206, 180), hair=(140, 178, 150), dress="armour", coat=(166, 200, 172), pauldrons=(182, 212, 186), trim=(128, 164, 138), weapon="glaive", big=1.25),
    "defender": _who(skin=(196, 164, 110), hair=(150, 122, 84), dress="armour", coat=(190, 156, 102), pauldrons=(204, 170, 114), trim=(140, 110, 76), weapon="sword", shield=(204, 170, 114), hat="helm", big=1.15), "juggernaut": _who(**{**_PUPPET, "big": 1.6, "arms": 2, "tall": 1.7}, weapon="club"), "brass_sentinel": _who(skin=(216, 182, 116), eyes="one", dress="armour", coat=(210, 174, 108), pauldrons=(222, 188, 122), trim=(150, 118, 78), weapon="glaive", big=1.4, hat="helm"), "bronze_colossus": _who(**_STONE, skin=(200, 164, 110), coat=(168, 134, 92), weapon="sword", hat="helm"), "clay_man": _who(**_STONE, skin=(206, 164, 136), coat=(180, 138, 114)), "war_engine": (_engine, None, None, {}), "brass_hound": (_four, (214, 180, 116), None, {**beasts._WOLF, "fur": 0.0, "stripes": 4, "teeth": True, "eye": (236, 150, 100)}), "clockwork_beetle": (_beetle, (206, 170, 110), None, dict(glow=(160, 200, 206))),
    "gabbro_man": _who(**_STONE, skin=(120, 120, 122), coat=(104, 104, 108)), "amethyst_man": _who(**_STONE, skin=(188, 164, 208), coat=(164, 138, 190)), "iron_man": _who(**_STONE, skin=(156, 160, 170), coat=(134, 138, 150)), "stone_colossus": _who(**{**_STONE, "big": 1.6}, skin=(176, 172, 160), coat=(150, 146, 134), beard=(150, 160, 120)), "earth_elemental": _who(**_STONE, skin=(170, 142, 108), coat=(146, 164, 112), hair=(146, 164, 112), style="wild"), "glacier_colossus": _who(**{**_STONE, "big": 1.6}, skin=FROST, coat=(180, 204, 224), hair=(240, 246, 250), style="flame"), "magma_colossus": _who(**{**_STONE, "big": 1.6}, skin=(150, 100, 90), coat=(236, 170, 104), hair=FLAME, style="flame"),
    "fire_man": _who(**_STONE, skin=(236, 176, 116), coat=(206, 130, 96), hair=FLAME, style="flame"), "magma_man": _who(**_STONE, skin=(166, 108, 94), coat=(232, 164, 100), hair=(110, 84, 84), style="wild"), "blood_man": _who(**_STONE, skin=(184, 122, 118), coat=(160, 98, 98)), "lava_lord": _who(**{**_STONE, "dress": "armour"}, skin=(190, 120, 92), coat=(132, 100, 96), pauldrons=(150, 112, 104), trim=FLAME, hair=FLAME, style="flame", hat="crown", weapon="glaive"),
    # spirits of the elements
    "fire_elemental": (_spirit, FLAME, None, {}), "magma_elemental": (_spirit, (206, 134, 102), None, dict(core=(246, 204, 136))), "frost_elemental": (_spirit, FROST, None, dict(core=(246, 250, 252))), "wind_elemental": (_spirit, (222, 230, 226), None, dict(kind="cloud")), "gas_cloud": (_spirit, (186, 196, 134), None, dict(kind="cloud")), "storm_elemental": _extra(_spirit, ((158, 166, 188),), dict(kind="cloud"), lambda b: _bolts(b, [(-0.36, 0.42), (0.40, 0.48)], 0.36)), "tempest_lord": _extra(_spirit, ((128, 132, 164),), dict(kind="cloud"), lambda b: (_bolts(b, [(-0.40, 0.40), (0.42, 0.46), (0.0, 0.70)], 0.36), [_inlay(b, [(q, -0.32), (q * 1.2, -0.54)], 0.07, 0.012, OCHRE) for q in (-0.22, -0.06, 0.10)])),
    "will_o_wisp": (_wisp, (170, 200, 226), None, {}), "spark_wisp": (_wisp, (238, 214, 140), None, dict(sparks=True)), "frost_sprite": _of("faerie", skin=(228, 240, 246), hair=(176, 204, 224), wing=(214, 230, 242), dress="coat", coat=(196, 216, 232), pose="claws", hat=None), "pixie": _of("faerie", dress="coat", coat=(190, 208, 170), pose="claws"), "phoenix": (_bifang, None, None, {}),
    "storm_giant": _who(**{**_GIANT, "dress": "armour", "skin": (150, 164, 190), "coat": (206, 178, 120), "pauldrons": (216, 188, 130), "trim": (110, 104, 122), "weapon": "club", "beard": INKY, "style": "flame"}),
    # giants
    "giant": _who(**{**_GIANT, "ears": "ox", "eyes": "one", "skin": (222, 186, 156), "coat": (140, 116, 92), "weapon": "club"}), "cyclops": _who(**{**_GIANT, "skin": (204, 158, 130), "coat": (120, 100, 90), "headless": True, "chest_face": True, "weapon": "axe", "shield": (180, 140, 104), "tall": 1.35}), "ettin": _who(**{**_GIANT, "skin": (176, 118, 104), "coat": (206, 176, 120), "faces": 2, "arms": 3, "weapon": "sword", "hat": "crown", "style": "bun", "big": 1.2, "tusks": True}), "fire_giant": _extra(lambda b: person(b, **{**_GIANT, "skin": (216, 164, 124), "coat": (156, 112, 84), "weapon": "staff", "beard": (120, 78, 62), "fierce": False}), (), {}, lambda b: b.under.insert(0, ([(0.52, -0.52)], 0.24, 0.24, (240, 200, 130), 255))), "earth_giant": _who(**{**_GIANT, "skin": (126, 130, 132), "coat": (110, 126, 104), "eyes": "holes", "hair": (124, 146, 110), "fur": 0.03, "big": 1.75}), "sea_monster": (_sea_giant, None, None, {}),
    # the Dragon King and his kin
    "depth_dweller": _who(skin=(226, 158, 132), muzzle="fur", snout=0.16, nose=0.03, antennae=True, dress="armour", coat=(222, 160, 134), pauldrons=(230, 172, 146), trim=(150, 112, 100), weapon="spear", tails=1, tail=(0.10, 0.08, 0.05)), "rynjin": _extra(lambda b: person(b, skin=(208, 132, 108), dress="armour", coat=(204, 134, 110), pauldrons=(214, 146, 120), trim=(214, 184, 120), weapon="glaive", big=1.4, skull=0.13, horns="nubs", fierce=True, hat="crown", shell=(196, 120, 98)), (), {}, lambda b: (b.part((214, 140, 114)), b.limb([(0.36, 0.42), (0.46, 0.56)], 0.13, 0.11), b.limb([(0.42, 0.62), (0.36, 0.80)], 0.07, 0.015), b.limb([(0.52, 0.60), (0.56, 0.80)], 0.08, 0.015))),
    "drake_hatchling": (_dragon, (176, 200, 178), None, dict(small=True, antlers=False, legs=False, thick=0.15, head=1.25, whiskers=False)), "dragon_puppy": (_dragon, (156, 188, 184), None, dict(small=True, antlers=False, thick=0.14, head=1.1)), "gas_dragon": (_dragon, (176, 184, 128), None, dict(antlers=False, clouds=True, mane=(120, 122, 92))), "fire_dragon": (_dragon, (204, 128, 104), None, dict(coil=True, mane=(222, 166, 104), fire=FLAME)), "frost_wyrm": (_dragon, (206, 224, 236), None, dict(mane=(150, 180, 206), clouds=True)), "cave_dragon": (_dragon, (182, 152, 116), None, dict(coil=True, mane=(126, 100, 82), whiskers=True, thick=0.15)), "dragon": (_dragon, (150, 186, 162), None, dict(mane=(196, 144, 98), pearl=True, clouds=True)), "storm_dragon": (_dragon, (222, 192, 132), None, dict(coil=True, mane=(140, 116, 92), wings=(240, 226, 194), clouds=True)), "elder_wyrm": (_dragon, (214, 178, 112), None, dict(coil=True, mane=(150, 92, 80), crown=True, pearl=True, clouds=True, thick=0.15, head=1.15)), "sea_serpent": (_dragon, (134, 168, 186), None, dict(antlers=False, legs=False, mane=(98, 128, 150), clouds=True)), "dragon_zombie": (_dragon, (228, 222, 204), None, dict(coil=True, mane=(170, 164, 152), belly=(206, 200, 184), whiskers=False)),
    "draconian": _who(**_SCALY), "draconian_champion": _who(**{**_SCALY, "coat": (176, 150, 118), "pauldrons": (190, 164, 128), "weapon": "sword", "shield": (190, 164, 128)}), "draconian_overlord": _who(**{**_SCALY, "coat": (206, 176, 112), "pauldrons": (218, 188, 124), "cape": (150, 96, 90), "big": 1.35}), "hydra": (_hydra, (150, 170, 126), None, {}), "forgotten_beast": _extra(_dragon, ((150, 128, 150),), dict(mane=(96, 82, 104), antlers=False, thick=0.17), lambda b: _back_wings(b, (170, 150, 172), 0.16, -0.20, 0.9, False)),
    "merperson": (_mer, None, None, {}), "psi_shark": _extra(_fish, ((160, 150, 190), (244, 240, 246)), dict(long=1.3, deep=0.22, shark=True, tail=0.32), lambda b: _clouds(b, [(0.2, -0.60), (0.9, -0.62), (0.1, 0.52)], 0.12)), "noxious_slime": (_nuppeppo, None, None, {}),
    # beasts of the old books
    "picus": (_bird, (132, 118, 150), (150, 170, 140), dict(neck=0.30, beak="strong", bill=(206, 130, 110), wing=(116, 146, 122), crest=True, tail=0.55, legs=0.26, head=0.12)), "harpy": _extra(_bird, ((116, 108, 122), (176, 164, 168)), dict(owl=True, upright=0.6, head=0.19, tail=0.40, legs=0.14, face=(244, 232, 220), wing=(92, 86, 102), crest=False), lambda b: _back_wings(b, (106, 98, 114), 0.04, -0.10, 0.75)), "storm_hawk": _extra(_bird, ((132, 142, 166), (232, 232, 230)), dict(beak="hook", upright=0.5, wing=(104, 112, 138)), lambda b: _bolts(b, [(-0.50, 0.05), (0.62, -0.50)], 0.30)), "roc": _extra(_bird, ((190, 160, 122), (240, 226, 198)), dict(beak="hook", upright=0.4, plump=0.30, crown=(244, 234, 214)), lambda b: (_back_wings(b, (166, 134, 100), 0.05, -0.12, 1.15), _clouds(b, [(-0.6, 0.5), (0.8, 0.5)], 0.14))),
    "seeker": _extra(_four, ((196, 156, 112), (246, 236, 214)), dict(long=1.0, deep=0.18, loin=0.19, leg=0.36, thick=0.065, neck=(-0.30, -0.16), throat=0.13, skull=0.13, nose=(-0.17, 0.05), snout=0.05, ears="round", tail="brush", fur=0.03, whiskers=True), lambda b: ([_inlay(b, [(x, 0.36), (x - 0.22, 0.20), (x - 0.42, 0.38)], 0.070, 0.010, STEEL) for x in (-0.18, 0.04)], _clouds(b, [(0.5, -0.42), (1.3, -0.24)], 0.13))),
    "fire_salamander": _extra(_four, ((226, 150, 110), (250, 232, 206)), {**beasts._RODENT, "long": 0.75, "tail": "rat", "nose": (-0.24, 0.09), "snout": 0.05, "fur": 0.05}, lambda b: _flames(b, [(0.10, -0.24), (0.42, -0.28), (0.74, -0.22), (1.30, 0.20)], 0.16)), "medusalizard": _extra(_snake, ((176, 150, 176),), dict(pattern=(120, 90, 118), thick=0.10), lambda b: _back_wings(b, (222, 206, 178), 0.22, 0.24, 0.85)), "swallower": _extra(_snake, ((140, 156, 120),), dict(pattern=(92, 104, 84), thick=0.13), lambda b: (b.part((140, 156, 120), (232, 226, 190)), b.limb([(0.26, 0.76), (0.56, 0.74), (0.84, 0.82)], 0.15, 0.30, 0.10), b.mark([(0.40, 0.56), (0.50, 0.70), (0.42, 0.92)], 0.02, 0.01), b.mark([(0.62, 0.52), (0.72, 0.70), (0.66, 0.94)], 0.02, 0.01))), "wyvern": _extra(_snake, ((166, 190, 190),), dict(pattern=(116, 146, 152), thick=0.10), _on_clouds),
    "apus": (_cat, (196, 122, 92), (240, 218, 190), dict(horns="prong", teeth=True, deep=0.32, thick=0.12, skull=0.22, mane=(110, 72, 66), stripes=5, tail="brush")), "gaze_hound": _extra(_four, ((84, 80, 92), (150, 146, 152)), {**beasts._WOLF, "deep": 0.30, "skull": 0.18, "fur": 0.06, "teeth": True, "mask": (250, 248, 242), "eye": (228, 190, 96)}, lambda b: b.under.extend([([(-0.46, -0.78)], 0.24, 0.24, (240, 226, 180), 255), ([(-0.36, -0.84)], 0.20, 0.20, (255, 255, 255), 255)])), "unicorn": (_qilin, None, None, {}), "magma_basilisk": (_suanni, None, None, {}), "gargoyle": (_chiwen, None, None, {}),
    "griffon": _extra(_cat, ((214, 158, 100), (250, 240, 218)), dict(stripes=8, deep=0.32, thick=0.12, skull=0.22, teeth=True, horns="prong"), lambda b: _back_wings(b, (236, 222, 192), 0.24, -0.14, 0.9)), "ice_basilisk": _extra(_toad, ((186, 208, 224), (242, 246, 248)), {}, lambda b: [_inlay(b, [(x, y), (x + dx, y - 0.24)], 0.10, 0.010, (226, 238, 246)) for x, y, dx in ((0.10, -0.14, -0.02), (0.28, -0.02, 0.06), (0.44, 0.14, 0.12))]), "lightning_lizard": _extra(_four, ((206, 212, 232), (246, 246, 250)), {**beasts._WOLF, "deep": 0.25, "fur": 0.09, "teeth": True, "tail": "bush", "eye": (226, 186, 96)}, lambda b: _bolts(b, [(-0.60, -0.66), (0.40, -0.70), (1.0, -0.80)], 0.30)), "bleeb": _of("lizardman", stripes=True, dress="bare", coat=(120, 140, 110), fierce=True, claws=True, pose="claws", skin=(140, 168, 158)),
    "stone_basilisk": (_bixi, None, None, {}), "chimera": (_nue, None, None, {}), "gorgon": (_fei, None, None, {}), "thunder_basilisk": (_kui, None, None, {}), "flack": (_hundun, None, None, {}), "phase_spider": (_centipede, (130, 112, 128), None, {}), "dread_widow": (_spider_woman, None, None, {}), "storm_harpy": _who(skin=(84, 82, 98), muzzle="beak", snout=0.18, bill=(120, 112, 112), wings="feather", wing=(76, 74, 90), dress="coat", coat=(222, 206, 170), trim=(170, 110, 90), weapon="rings", fierce=True, beads=(214, 140, 104)),
    # animals in human shape
    "wererat": _who(**_YAO, skin=(150, 134, 126), ears="round", snout=0.16, nose=0.045, coat=(130, 126, 110), tails=1, tail=(0.04, 0.03, 0.012), tail_colour=(222, 180, 168)), "hogar": _who(**_YAO, skin=(150, 118, 106), ears="point", snout=0.16, nose=0.085, tusks=True, coat=(134, 112, 128)), "werewolf": _who(**_YAO, skin=(120, 118, 130), ears="point", snout=0.17, nose=0.055, coat=(150, 118, 98), tails=1, tail=(0.05, 0.12, 0.03)), "were_bear": _who(**{**_YAO, "big": 1.45}, skin=(126, 94, 74), ears="round", snout=0.09, nose=0.09, coat=(136, 144, 122)), "weretiger": _who(**{**_YAO, "big": 1.35}, skin=(222, 150, 88), ears="round", snout=0.05, nose=0.10, stripes=4, coat=(100, 96, 114), tails=1, tail=(0.045, 0.045, 0.04)),
    "nightwing": _who(skin=(110, 100, 118), muzzle="teeth", ears="point", snout=0.06, nose=0.05, wings="bat", wing=(96, 88, 106), dress="bare", coat=(84, 76, 92), stripes=False, pose="claws", claws=True, fierce=True), "serpent_man": _who(skin=(150, 170, 120), muzzle="teeth", snout=0.14, nose=0.05, dress="coat", coat=(170, 146, 112), weapon="spear", tails=1, tail=(0.12, 0.08, 0.012)), "amphibian_man": _who(skin=(158, 184, 140), eyes="two", grin=True, dress="bare", coat=(134, 126, 100), stripes=False, weapon="trident", skull=0.19, legs=0.42, trunk=0.48), "rodent_man": _who(skin=(170, 150, 134), muzzle="fur", ears="round", snout=0.13, nose=0.045, dress="coat", coat=(140, 130, 112), weapon="spear", tails=1, tail=(0.035, 0.025, 0.010), legs=0.42, trunk=0.46), "molemarian": _who(skin=(112, 100, 108), muzzle="fur", snout=0.14, nose=0.05, dress="bare", coat=(120, 104, 92), stripes=False, pose="claws", claws=True, big=1.2, legs=0.36, trunk=0.50, fur=0.03),
    "plump_helmet_man": _extra(lambda b: person(b, skin=(236, 222, 210), dress="ghost", coat=(230, 214, 204), trim=(190, 160, 180), legs=0.34, trunk=0.40, skull=0.15, pose="low"), (), {}, lambda b: (b.part((176, 136, 172), (232, 214, 220)), b.limb([(-0.34, -0.02), (-0.02, -0.16), (0.32, -0.02)], 0.06, 0.20, 0.06), b.mark([(-0.10, -0.22)], 0.05, 0.05, IVORY, 235), b.mark([(0.14, -0.16)], 0.04, 0.04, IVORY, 235))),
    # goblins, kobolds, outlaws
    "goblin": _who(**_GOB, dress="short", coat=(150, 116, 92), trim=(110, 90, 80), weapon="dagger"), "hobgoblin": _who(**{**_GOB, "legs": 0.46, "trunk": 0.52, "skin": (196, 150, 112), "big": 1.1}, dress="armour", coat=(150, 142, 138), pauldrons=(162, 154, 148), weapon="spear"), "hobgoblin_captain": _who(**{**_GOB, "legs": 0.48, "trunk": 0.54, "skin": (190, 140, 106), "big": 1.2}, dress="armour", coat=(168, 130, 110), pauldrons=(182, 142, 120), weapon="glaive", cape=(120, 104, 124)), "goblin_warlord": _who(**{**_GOB, "legs": 0.46, "trunk": 0.54, "skin": (146, 172, 116), "big": 1.35}, dress="armour", coat=(116, 112, 122), pauldrons=(134, 128, 136), weapon="axe", cape=(150, 96, 88), hat="crown"), "goblin_wolf_rider": (_rider, None, None, {}),
    "kobold": _who(**_KOB, dress="short", coat=(150, 138, 110), weapon="dagger"), "kobold_trapper": _who(**_KOB, dress="coat", coat=(134, 146, 112), weapon="bow"), "kobold_dragonguard": _who(**{**_KOB, "big": 1.1}, dress="armour", coat=(196, 146, 112), pauldrons=(206, 158, 122), weapon="spear", shield=(206, 158, 122)),
    "bushwacker": _who(hair=(110, 84, 70), style="wild", dress="short", coat=(140, 156, 116), trim=(110, 96, 82), weapon="club"), "rogue": _who(hair=INKY, style="tail", dress="short", coat=(126, 118, 124), weapon="dagger", hat="band"), "highwayman": _who(hair=INKY, dress="coat", coat=(120, 128, 146), weapon="sword", hat="straw", cape=(140, 120, 104)), "cutthroat": _who(hair=INKY, style="wild", dress="short", coat=(156, 116, 104), weapon="axe", fierce=True, beard=INKY), "renegade_soldier": _who(hair=INKY, dress="armour", coat=(150, 148, 140), pauldrons=(162, 160, 150), weapon="spear", hat="helm", fierce=True), "master_thief": _who(hair=INKY, dress="short", coat=(92, 96, 116), trim=(70, 70, 86), weapon="dagger", hat="hood", cape=(84, 84, 104)), "blackguard": _who(hair=INKY, style="long", dress="robe", coat=(100, 92, 112), trim=(170, 112, 96), weapon="sword", fierce=True, smoke=(130, 110, 136)), "assassin_adept": _who(hair=INKY, dress="short", coat=(72, 72, 88), trim=(54, 54, 68), weapon="katana", hat="hood", fierce=True), "fallen_knight": _who(hair=(150, 150, 156), style="long", dress="coat", coat=(180, 180, 186), trim=(120, 112, 124), weapon="sword", cape=(120, 116, 130), beard=(160, 160, 166)), "outlaw_marshal": _who(hair=INKY, dress="armour", coat=(156, 124, 104), pauldrons=(170, 138, 114), weapon="glaive", hat="kabuto", beard=INKY, fierce=True, big=1.2), "bandit_lord": _who(hair=(206, 206, 210), style="long", dress="robe", coat=(132, 92, 104), trim=(214, 178, 110), weapon="orb", hat="crown", beard=(214, 214, 216), fierce=True, big=1.2, cape=(92, 82, 100)),
    # what lives in caverns, and insects
    "gorlak": (_lost_head, (206, 170, 140), None, dict(hair=(170, 136, 112), round_body=True)), "hungry_head": (_lost_head, (206, 200, 182), None, {}), "pond_grabber": (_squid, (166, 150, 190), None, {}), "cave_floater": (_eye_beast, (196, 180, 208), None, dict(floating=True)), "creeping_eye": (_eye_beast, (206, 156, 146), None, {}), "flesh_ball": (_blob, (226, 176, 164), None, {}), "draltha": (_long_neck, None, None, {}), "green_devourer": (_lizard, (140, 172, 120), None, dict(thick=0.24, jaw=0.40, spikes=8)), "jabberer": (_bird, (156, 146, 172), (222, 212, 220), dict(beak="strong", neck=0.35, legs=0.50, plump=0.32, head=0.15, crest=True)), "rutherer": (_four, (150, 124, 104), None, {**beasts._OX, "horns": None, "fur": 0.12, "nose": (-0.34, 0.26), "snout": 0.06, "tail": "stub", "teeth": True}), "voracious_cave_crawler": (_worm, (186, 164, 142), None, {}), "hell_leech": (_worm, (176, 112, 104), None, dict(leech=True)), "magma_crab": (_crab, (156, 116, 106), None, dict(hot=(240, 184, 110))), "creeping_coin": (_coins, None, None, {}), "cap_hopper": _extra(_toad, ((206, 164, 170), (242, 230, 220)), {}, lambda b: (b.part((190, 128, 128)), b.limb([(-0.42, -0.36), (-0.14, -0.52), (0.14, -0.36)], 0.05, 0.17, 0.05), b.mark([(-0.22, -0.54)], 0.04, 0.04, IVORY, 240), b.mark([(0.0, -0.46)], 0.035, 0.035, IVORY, 240))),
    "magma_lizard": (_lizard, (196, 126, 96), None, dict(jaw=0.22, bands=6, spikes=0, teeth=False)), "ice_lizard": (_lizard, (196, 216, 230), None, dict(jaw=0.22, spikes=8, teeth=False)), "stone_lizard": (_lizard, (166, 162, 152), None, dict(jaw=0.24, spikes=6, thick=0.20, teeth=False)), "dragon_fly": (_dragonfly, None, None, {}), "hive_drone": (_ant, (190, 156, 112), None, {}), "hive_soldier": (_ant, (156, 108, 88), None, dict(big=1.1)), "hive_guardian": (_ant, (110, 104, 122), None, dict(big=1.15, wings=True)), "hive_champion": (_ant, (178, 124, 96), None, dict(big=1.25, wings=True)), "hive_tyrant": (_ant, (140, 110, 134), None, dict(big=1.5, crown=True, wings=True)), "mantis_stalker": (_mantis, (164, 190, 130), None, {}), "bone_rat": (_four, (232, 226, 208), None, {**beasts._RODENT, "tail": "rat", "deep": 0.20, "loin": 0.24, "nose": (-0.22, 0.09), "snout": 0.05, "stripes": 6, "teeth": True}),
}
KINDS.update(MYTHS)
