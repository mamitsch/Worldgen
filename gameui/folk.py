"""People painted by hand for the ink look: the figures of the party, and all monsters that stand on two legs.

``person`` paints one from its parts: build, clothes, head, what the hands hold. ``PEOPLES`` says how each people
looks and ``TRADES`` what each profession wears, ``figure`` puts the two together.
"""
from __future__ import annotations

import math

import numpy as np

from .beasts import BONE, Beast
from .brush import OCHRE, SUMI

IVORY = (248, 242, 228)
INKY = (62, 58, 68)                 # black hair, as a wash
STEEL = (196, 202, 212)


def _dark(colour: tuple, k: float = 0.8) -> tuple:
    return tuple(int(v * k) for v in colour)


def _ball(b: Beast, x: float, y: float, r: float, colour: tuple) -> None:
    b.top.append(([(x, y)], r + 0.016, r + 0.016, SUMI, 255)), b.top.append(([(x, y)], r, r, colour, 255))


def _inlay(b: Beast, points: list, wide: float, thin: float, colour: tuple) -> None:
    """A stroke of colour with ink around it: blades, bones, ribbons."""
    b.line(points, wide + 0.030, thin + 0.026), b.line(points, wide, thin, colour, 255)


# ---------------------------------------------------------------- weapons ----
def _weapon(b: Beast, kind: str | None, x: float, y: float) -> None:
    """In the hand at (x, y), before the body."""
    if kind == "spear":
        b.line([(x + 0.01, y - 0.78), (x - 0.01, 0.99)], 0.036, 0.032), _inlay(b, [(x + 0.01, y - 0.74), (x + 0.012, y - 0.94)], 0.055, 0.008, STEEL), b.line([(x - 0.02, y - 0.70), (x + 0.05, y - 0.62)], 0.05, 0.02, (176, 112, 96))
    elif kind == "glaive":
        b.line([(x + 0.01, y - 0.60), (x - 0.01, 0.99)], 0.040, 0.034), _inlay(b, [(x + 0.01, y - 0.58), (x - 0.05, y - 0.78), (x - 0.16, y - 0.95)], 0.085, 0.012, STEEL)
    elif kind == "trident":
        b.line([(x, y - 0.62), (x, 0.99)], 0.040, 0.034), b.line([(x - 0.12, y - 0.86), (x - 0.11, y - 0.64), (x, y - 0.60), (x + 0.11, y - 0.64), (x + 0.12, y - 0.86)], 0.036, 0.030), b.line([(x, y - 0.60), (x, y - 0.94)], 0.040, 0.012)
    elif kind in ("sword", "katana"):
        bend = -0.05 if kind == "katana" else 0.0
        _inlay(b, [(x - 0.03, y - 0.05), (x - 0.14 + bend * 0.4, y - 0.34), (x - 0.27 - bend, y - 0.62)], 0.045, 0.014, (236, 240, 244))
        b.line([(x + 0.03, y + 0.09), (x - 0.02, y - 0.05)], 0.050, 0.045), b.line([(x - 0.09, y - 0.03), (x + 0.05, y - 0.08)], 0.040, 0.034, OCHRE)
    elif kind == "jian":                                   # long, straight and two-edged, with a tassel
        _inlay(b, [(x - 0.03, y - 0.05), (x - 0.17, y - 0.42), (x - 0.29, y - 0.78)], 0.040, 0.012, (240, 244, 246)), b.line([(x - 0.07, y - 0.14), (x - 0.25, y - 0.66)], 0.010, 0.006, alpha=120)
        b.line([(x + 0.04, y + 0.12), (x - 0.02, y - 0.05)], 0.044, 0.040), b.line([(x - 0.10, y - 0.02), (x + 0.05, y - 0.08)], 0.036, 0.030, OCHRE)
        b.line([(x + 0.04, y + 0.13), (x + 0.09, y + 0.24), (x + 0.06, y + 0.38)], 0.014, 0.034, (176, 112, 96))
    elif kind == "dagger":
        _inlay(b, [(x - 0.03, y - 0.02), (x - 0.18, y - 0.16)], 0.045, 0.012, (236, 240, 244)), b.line([(x + 0.04, y + 0.05), (x - 0.02, y - 0.02)], 0.05, 0.045)
    elif kind == "club":
        b.line([(x + 0.03, y + 0.16), (x - 0.03, y - 0.10)], 0.055, 0.060), _inlay(b, [(x - 0.03, y - 0.10), (x - 0.13, y - 0.58)], 0.11, 0.15, (112, 108, 116))
        for k in range(4):
            q = (x - 0.05 - 0.022 * k, y - 0.20 - 0.105 * k)
            for s in (-1, 1):
                b.line([(q[0] + 0.05 * s, q[1]), (q[0] + 0.115 * s, q[1] - 0.02)], 0.040, 0.010)
    elif kind == "banner":                                 # a foot soldier's spear with the flag of his master
        b.line([(x + 0.01, y - 0.78), (x - 0.01, 0.99)], 0.036, 0.032), _inlay(b, [(x + 0.01, y - 0.76), (x + 0.012, y - 0.92)], 0.055, 0.008, STEEL)
        for k in range(4):
            b.top.append(([(x + 0.03, y - 0.68 + 0.075 * k), (x + 0.36 - 0.055 * k, y - 0.70 + 0.090 * k)], 0.115, 0.085, SUMI, 255))
        for k in range(4):
            b.top.append(([(x + 0.03, y - 0.68 + 0.075 * k), (x + 0.35 - 0.055 * k, y - 0.70 + 0.090 * k)], 0.085, 0.050, (196, 124, 104), 255))
        b.line([(x + 0.10, y - 0.62), (x + 0.20, y - 0.58)], 0.030, 0.014), b.line([(x + 0.15, y - 0.68), (x + 0.14, y - 0.50)], 0.030, 0.014)
    elif kind == "lantern":
        b.line([(x + 0.06, y + 0.02), (x - 0.10, y - 0.10), (x - 0.22, y - 0.08)], 0.032, 0.022), b.line([(x - 0.22, y - 0.08), (x - 0.22, y + 0.04)], 0.014, 0.014)
        for r, colour in ((0.118, SUMI), (0.100, (240, 208, 142))):
            b.top.append(([(x - 0.22, y + 0.13), (x - 0.22, y + 0.19)], r * 2, r * 2, colour, 255))
        for q in (-0.04, 0.04):
            b.line([(x - 0.22 + q, y + 0.05), (x - 0.22 + q * 1.4, y + 0.16), (x - 0.22 + q, y + 0.27)], 0.012, 0.010, (176, 122, 84))
        b.line([(x - 0.22, y + 0.29), (x - 0.22, y + 0.40)], 0.030, 0.010, (176, 112, 96))
    elif kind == "rod":
        b.line([(x + 0.14, y + 0.34), (x - 0.04, y - 0.24), (x - 0.30, y - 0.72)], 0.044, 0.014), b.line([(x - 0.30, y - 0.72), (x - 0.33, y - 0.20), (x - 0.30, y + 0.24)], 0.011, 0.009)
        _inlay(b, [(x - 0.30, y + 0.24), (x - 0.31, y + 0.40)], 0.090, 0.030, (170, 192, 204)), b.line([(x - 0.35, y + 0.46), (x - 0.31, y + 0.40), (x - 0.27, y + 0.46)], 0.030, 0.020)
    elif kind == "axe":
        b.line([(x + 0.03, y + 0.42), (x - 0.03, y - 0.52)], 0.045, 0.040)
        for more, colour in ((0.036, SUMI), (0.0, STEEL)):              # a blade that widens to its edge
            for dx, dy in ((-0.19, -0.60), (-0.19, -0.30), (-0.20, -0.52), (-0.20, -0.38), (-0.21, -0.45)):
                b.top.append(([(x - 0.04, y - 0.45), (x + dx, y + dy)], 0.07 + more, 0.10 + more, colour, 255))
    elif kind == "staff":
        b.line([(x + 0.01, y - 0.70), (x - 0.01, 0.99)], 0.042, 0.036, (120, 92, 72))
    elif kind == "rings":                                 # the ringed staff of a monk or a high priest
        b.line([(x, y - 0.56), (x - 0.01, 0.99)], 0.036, 0.032)
        b.line([(x + 0.10 * math.sin(a), y - 0.68 - 0.12 * math.cos(a)) for a in np.linspace(0, 6.3, 11)], 0.032, 0.032, OCHRE)
        b.line([(x - 0.12, y - 0.62), (x - 0.12, y - 0.52)], 0.022, 0.020), b.line([(x + 0.12, y - 0.62), (x + 0.12, y - 0.52)], 0.022, 0.020)
    elif kind == "talisman":
        for dx, dy in ((-0.10, -0.16), (-0.02, -0.21), (0.06, -0.17)):
            _inlay(b, [(x, y - 0.02), (x + dx, y + dy), (x + dx * 1.5, y + dy * 1.5)], 0.055, 0.055, (240, 218, 150)), b.line([(x + dx * 0.8, y + dy * 0.8), (x + dx * 1.3, y + dy * 1.3)], 0.014, 0.010, (168, 96, 84))
    elif kind == "whisk":
        b.line([(x + 0.03, y + 0.10), (x - 0.06, y - 0.20)], 0.034, 0.030, (120, 92, 72))
        for k in range(5):
            b.line([(x - 0.06, y - 0.20), (x - 0.16 - 0.02 * k, y - 0.26 + 0.04 * k), (x - 0.20 + 0.025 * k, y + 0.08 + 0.02 * k)], 0.018, 0.010, (150, 148, 156) if k % 2 else SUMI, 210)
    elif kind == "bow":
        b.line([(x + 0.10, y - 0.56), (x - 0.08, y - 0.34), (x - 0.05, y), (x - 0.08, y + 0.34), (x + 0.10, y + 0.56)], 0.030, 0.026), b.line([(x + 0.10, y - 0.55), (x + 0.10, y + 0.55)], 0.012, 0.012)
    elif kind == "flute":
        _inlay(b, [(x - 0.10, y - 0.10), (x + 0.36, y - 0.20)], 0.032, 0.032, (206, 214, 160))
    elif kind == "gourd":
        b.line([(x, y - 0.05), (x, y + 0.02)], 0.02, 0.02), _ball(b, x, y + 0.08, 0.046, OCHRE), _ball(b, x, y + 0.19, 0.078, OCHRE)
    elif kind == "brush":
        b.line([(x + 0.06, y - 0.26), (x - 0.02, y + 0.02)], 0.030, 0.030, (150, 116, 84)), b.line([(x - 0.02, y + 0.01), (x - 0.06, y + 0.12)], 0.055, 0.010)
    elif kind == "sickles":
        b.line([(x + 0.04, y - 0.02), (x - 0.16, y - 0.18), (x - 0.24, y + 0.04)], 0.055, 0.010)
    elif kind == "orb":
        _ball(b, x - 0.06, y - 0.17, 0.095, (206, 196, 226)), b.line([(x - 0.11, y - 0.20), (x - 0.06, y - 0.24)], 0.026, 0.012, (255, 255, 255))


# ------------------------------------------------------------------ heads ----
def _face(b: Beast, x: float, y: float, r: float, eyes: str, tusks: bool, grin: bool, beard: tuple | None, long_nose: tuple | None, paint: tuple | None, fierce: bool, skin: tuple) -> None:
    left, right = x - r * 0.52, x + r * 0.16
    if paint is not None:                                  # the bright stripes of a shanxiao: along the nose and on the cheeks
        b.mark([(x - r * 0.20, y - r * 0.4), (x - r * 0.24, y + r * 0.42)], r * 0.26, r * 0.32, paint, 240)
        for s in (-1, 1):
            b.mark([(x - r * 0.20 + s * r * 0.38, y + r * 0.12), (x - r * 0.24 + s * r * 0.55, y + r * 0.45)], r * 0.18, r * 0.12, (130, 158, 190), 235)
    white = IVORY if sum(skin) < 480 or fierce else None
    if eyes == "two":
        b.eye(left, y - r * 0.02, r * 0.095, white), b.eye(right, y - r * 0.02, r * 0.095, white)
        tilt = r * 0.16 if fierce else -r * 0.03
        b.line([(left - r * 0.22, y - r * 0.26 - tilt * 0.5), (left + r * 0.22, y - r * 0.26 + tilt * 0.7)], r * 0.14, r * 0.09), b.line([(right + r * 0.24, y - r * 0.26 - tilt * 0.5), (right - r * 0.20, y - r * 0.26 + tilt * 0.7)], r * 0.14, r * 0.09)
    elif eyes == "one":
        b.eye(x - r * 0.20, y - r * 0.08, r * 0.17, IVORY), b.line([(x - r * 0.62, y - r * 0.44), (x - r * 0.2, y - r * 0.40), (x + r * 0.24, y - r * 0.46)], r * 0.15, r * 0.10)
    elif eyes == "three":
        _face(b, x, y, r, "two", False, False, None, None, None, fierce, skin), b.eye(x - r * 0.18, y - r * 0.48, r * 0.085, IVORY)
    elif eyes == "holes":
        for q in (left, right):
            b.top.append(([(q, y + r * 0.08)], r * 0.13, r * 0.13, SUMI, 255))
        b.top.append(([(x - r * 0.20, y + r * 0.46)], r * 0.07, r * 0.07, SUMI, 255))
        return
    elif eyes == "many":
        for dx, dy, q in ((-0.52, 0.0, 0.12), (0.16, 0.0, 0.12), (-0.62, -0.34, 0.075), (-0.32, -0.42, 0.075), (0.0, -0.42, 0.075), (0.28, -0.32, 0.075)):
            b.eye(x + r * dx, y + r * dy, r * q, (240, 214, 150))
    elif eyes == "none":
        return
    if long_nose is not None:
        _inlay(b, [(x - r * 0.30, y + r * 0.14), (x - r * 1.35, y + r * 0.02)], r * 0.24, r * 0.12, long_nose)
    elif eyes != "many":
        b.line([(x - r * 0.24, y + r * 0.06), (x - r * 0.33, y + r * 0.24), (x - r * 0.20, y + r * 0.27)], r * 0.06, r * 0.05, alpha=190)
    low = y + r * 0.52
    if grin or tusks:
        b.line([(x - r * 0.58, low - r * 0.04), (x - r * 0.2, low + r * (0.10 if grin else -0.02)), (x + r * 0.20, low - r * 0.04)], r * 0.10, r * 0.08)
    else:
        b.line([(x - r * 0.38, low), (x - r * 0.04, low - r * 0.01)], r * 0.08, r * 0.05, (150, 84, 84) if sum(skin) > 560 else SUMI)
    if tusks:
        for q in (-0.50, 0.12):
            _inlay(b, [(x + r * q, low + r * 0.02), (x + r * (q - 0.02), low - r * 0.26)], r * 0.11, r * 0.03, IVORY)
    if beard is not None:
        for k in range(5):
            b.line([(x - r * 0.52 + r * 0.20 * k, y + r * 0.68), (x - r * 0.46 + r * 0.16 * k, y + r * 1.15), (x - r * 0.34 + r * 0.08 * k, y + r * (1.75 - abs(k - 2) * 0.14))], r * 0.20, r * 0.05, beard, 245)
        b.line([(x - r * 0.52, y + r * 0.40), (x - r * 0.72, y + r * 0.72)], r * 0.12, r * 0.04, beard), b.line([(x + r * 0.06, y + r * 0.40), (x + r * 0.26, y + r * 0.72)], r * 0.12, r * 0.04, beard)


def _head(b: Beast, x: float, y: float, r: float, skin: tuple, kind="human", ears=None, hair=None, style="bun", horns=None, eyes="two", tusks=False, grin=False, beard=None,
          long_nose=None, paint=None, fierce=False, muzzle=None, snout=0.10, nose=0.07, mask=None, stripes=0, bill=(226, 190, 120), dish=False, fur=0.0, cheek=None, mane=None, antennae=False) -> None:
    b.face = (x, y, r)
    if mane is not None:
        b.part(mane, None, 0.10), b.limb([(x + r * 0.4, y - r * 0.1), (x + r * 0.35, y + r * 0.7)], r * 1.35, r * 1.25)
    if hair is not None:
        b.part(hair, None, 0.05 if style in ("wild", "flame") else 0.015)
        if style == "bun":
            b.limb([(x + r * 0.12, y - r * 1.10), (x + r * 0.12, y - r * 1.22)], r * 0.34, r * 0.30)
        elif style == "long":
            b.limb([(x + r * 0.5, y - r * 0.1), (x + r * 0.85, y + r * 1.0), (x + r * 0.95, y + r * 2.5)], r * 0.75, r * 0.62, r * 0.30), b.limb([(x - r * 0.62, y), (x - r * 0.86, y + r * 1.2)], r * 0.42, r * 0.16)
        elif style == "tail":
            b.limb([(x + r * 0.55, y - r * 0.75), (x + r * 1.35, y - r * 0.75), (x + r * 1.65, y + r * 0.5)], r * 0.26, r * 0.32, r * 0.08)
        elif style in ("wild", "flame"):
            b.limb([(x + r * 0.3, y - r * 0.2), (x + r * 0.55, y + r * 0.9)], r * 1.12, r * 0.75)
            for q, h in ((-0.6, 0.55), (-0.1, 0.85), (0.45, 0.80), (0.95, 0.5)):
                b.limb([(x + r * q, y - r * 0.6), (x + r * (q * 1.35 + 0.1), y - r * (0.9 + h))], r * 0.36, r * 0.03)
        b.limb([(x + r * 0.16, y - r * 0.30), (x + r * 0.20, y)], r * 1.04, r * 0.98)
    if muzzle is None:
        if ears == "long":                                 # those of elves
            b.part(skin), b.limb([(x + r * 0.75, y), (x + r * 1.55, y - r * 0.55)], r * 0.24, r * 0.03), b.limb([(x - r * 0.75, y), (x - r * 1.35, y - r * 0.45)], r * 0.20, r * 0.03)
        elif ears == "huge":
            b.part(skin), b.limb([(x + r * 0.7, y), (x + r * 1.9, y - r * 0.35)], r * 0.40, r * 0.04), b.limb([(x - r * 0.7, y), (x - r * 1.7, y - r * 0.25)], r * 0.34, r * 0.04)
        elif ears == "ox":
            b.part(skin), b.limb([(x + r * 0.7, y - r * 0.1), (x + r * 1.55, y + r * 0.15)], r * 0.20, r * 0.16), b.limb([(x - r * 0.7, y - r * 0.1), (x - r * 1.45, y + r * 0.15)], r * 0.18, r * 0.14)
        elif ears in ("point", "round"):                   # of a half-Yao, high in the hair
            b.part(hair or skin)
            for s in (0.72, -0.62):
                b.limb([(x + r * s * 0.8, y - r * 0.72), (x + r * s * 1.12, y - r * (1.75 if ears == "point" else 1.18))], r * (0.36 if ears == "point" else 0.34), r * (0.05 if ears == "point" else 0.28))
        b.part(skin, None, fur)
        b.limb([(x, y - r * 0.08), (x - r * 0.04, y + r * 0.36)], r * 0.92, r * 0.66)
        if cheek is not None:
            b.spot(x - r * 0.55, y + r * 0.30, r * 0.16, cheek, 150), b.spot(x + r * 0.28, y + r * 0.30, r * 0.16, cheek, 150)
        if hair is not None and style != "back":
            b.mark([(x - r * 0.95, y - r * 0.18), (x - r * 0.45, y - r * 0.66), (x + r * 0.2, y - r * 0.80), (x + r * 0.95, y - r * 0.2)], r * 0.40, r * 0.46, _dark(hair, 0.78), 250)
        _face(b, x, y, r, eyes, tusks, grin, beard, long_nose, paint, fierce, skin)
        top = y - r * 0.8
    else:
        b.part(skin, None, 0.02 + fur)
        b.limb([(x, y + r * 1.0), (x, y)], r * 0.72, r), b.limb([(x, y), (x - r * 0.62 - snout, y + r * 0.40)], r * 0.9, nose)
        if ears == "point":
            b.limb([(x + r * 0.58, y - r * 0.65), (x + r * 0.84, y - r * 1.95)], r * 0.42, r * 0.08), b.limb([(x - r * 0.32, y - r * 0.72), (x - r * 0.26, y - r * 1.80)], r * 0.36, r * 0.08)
        elif ears == "round":
            b.limb([(x + r * 0.65, y - r * 0.90), (x + r * 0.78, y - r * 1.16)], r * 0.42, r * 0.36), b.limb([(x - r * 0.52, y - r * 0.96), (x - r * 0.52, y - r * 1.16)], r * 0.33, r * 0.30)
        elif ears == "ox":
            b.limb([(x + r * 0.7, y - r * 0.45), (x + r * 1.65, y - r * 0.35)], r * 0.24, r * 0.12)
        elif ears == "tall":
            b.limb([(x + r * 0.4, y - r * 0.6), (x + r * 0.55, y - r * 1.7)], r * 0.26, r * 0.06), b.limb([(x - r * 0.15, y - r * 0.7), (x - r * 0.08, y - r * 1.7)], r * 0.22, r * 0.06)
        tip = (x - r * 0.62 - snout, y + r * 0.40)
        for k in range(stripes):
            b.mark([(x + r * (0.5 - 0.4 * k), y - r), (x + r * (0.4 - 0.33 * k), y - r * 0.35)], 0.026, 0.012)
        if mask is not None:
            b.mark([(x + r * 0.5, y - r * 0.05), (x - r * 0.9, y + r * 0.05)], r * 0.62, r * 0.45, mask, 215)
        if muzzle == "beak":
            root = (x - r * 0.75, y + r * 0.12)
            _inlay(b, [root, (root[0] - snout * 0.8, root[1]), (root[0] - snout * 1.1, root[1] + 0.09)], 0.10, 0.014, bill)
        else:
            b.top.append(([(tip[0] - nose * 0.7, tip[1] - nose * 0.4)], nose * 0.36, nose * 0.36, SUMI, 245)), b.line([(tip[0] - nose * 0.7, tip[1] + nose * 0.4), (x - r * 0.35, y + r * 0.72)], 0.018, 0.010)
            if tusks:
                for q in (0.25, 0.55):
                    _inlay(b, [(tip[0] + (x - tip[0]) * q, tip[1] + nose * 0.5), (tip[0] + (x - tip[0]) * q - 0.015, tip[1] - nose * 0.6)], 0.030, 0.010, IVORY)
            if muzzle == "teeth":
                for k in range(4):
                    q = 0.12 + 0.2 * k
                    b.line([(tip[0] + (x - tip[0]) * q, tip[1] + nose * 0.35), (tip[0] + (x - tip[0]) * q, tip[1] + nose * 0.35 + 0.045)], 0.024, 0.008, (252, 250, 240))
        ey = y - r * 0.18
        if eyes == "one":
            b.eye(x - r * 0.45, ey, r * 0.24, IVORY)
        elif eyes == "many":
            for dx, dy in ((-0.55, 0.0), (-0.2, -0.35), (0.12, -0.15), (-0.75, -0.3)):
                b.eye(x + r * dx, ey + r * dy, r * 0.10, (240, 214, 150))
        else:
            b.eye(x - r * 0.50, ey, r * 0.14, BONE if mask or sum(skin) < 360 or fierce else None)
            if eyes == "three":
                b.eye(x - r * 0.35, ey - r * 0.48, r * 0.11, BONE)
        b.line([(x - r * 0.88, ey - r * (0.12 if fierce else 0.28)), (x - r * 0.12, ey - r * 0.36)], 0.024, 0.014)
        top = y - r * 0.85
    if dish:
        for k in range(9):
            b.line([(x - r * 1.0 + r * 0.25 * k, y - r * 0.62), (x - r * 1.18 + r * 0.29 * k, y - r * 0.12)], r * 0.22, r * 0.06, INKY)
        _inlay(b, [(x - r * 0.62, y - r * 0.86), (x + r * 0.62, y - r * 0.86)], r * 0.30, r * 0.30, (186, 212, 226))
    if antennae:
        for s in (0.0, 0.12):
            b.line([(x - r * 0.5 + s, y - r * 0.5), (x - r * 1.2 + s, y - r * 2.6), (x + r * 1.4 + s, y - r * 3.3)], 0.030, 0.010, (170, 104, 88))
    k = r / 0.16
    if horns == "one":
        _inlay(b, [(x - r * 0.05, top), (x - 0.01, top - 0.17 * k)], 0.075 * k, 0.012, (236, 216, 176))
    elif horns == "two":
        for s in (-0.60, 0.72):
            _inlay(b, [(x + r * s, top + 0.02), (x + r * s * 1.35, top - 0.10 * k), (x + r * s * 1.15, top - 0.22 * k)], 0.075 * k, 0.012, (236, 216, 176))
    elif horns == "ox":
        for s in (-1, 1):
            _inlay(b, [(x + r * 0.5 * s, top + 0.04 * k), (x + r * 1.35 * s, top - 0.03 * k), (x + r * 1.40 * s, top - 0.25 * k)], 0.085 * k, 0.014, (222, 208, 184))
    elif horns == "antlers":
        for s in (-1, 1):
            b.line([(x + r * 0.35 * s, top), (x + r * 0.75 * s, top - 0.16 * k), (x + r * 0.70 * s, top - 0.33 * k)], 0.042 * k, 0.018 * k), b.line([(x + r * 0.70 * s, top - 0.14 * k), (x + r * 1.30 * s, top - 0.24 * k)], 0.034 * k, 0.014)
    elif horns == "nubs":
        for s in (-0.5, 0.6):
            _inlay(b, [(x + r * s, top + 0.02), (x + r * s * 1.1, top - 0.08 * k)], 0.055 * k, 0.014, (236, 216, 176))


def _hat(b: Beast, kind: str | None, x: float, y: float, r: float, colour: tuple) -> None:
    top = y - r * 0.80
    if kind == "straw":
        b.part((230, 206, 150), None, 0.01, 0.01), b.limb([(x - r * 1.9, top + r * 0.42), (x, top - r * 0.75), (x + r * 2.0, top + r * 0.42)], 0.02, r * 0.30, 0.02)
        b.limb([(x - r * 1.4, top + r * 0.30), (x + r * 1.5, top + r * 0.30)], r * 0.16, r * 0.16), b.limb([(x - r * 0.7, top), (x + r * 0.7, top)], r * 0.34, r * 0.34)
        for q in (-1.1, -0.5, 0.1, 0.7, 1.3):
            b.mark([(x, top - r * 0.9), (x + r * q, top + r * 0.42)], 0.014, 0.010, alpha=150)
    elif kind == "daoist":
        b.part(INKY), b.limb([(x - r * 0.55, top - r * 0.15), (x + r * 0.70, top - r * 0.15)], r * 0.36, r * 0.36), b.limb([(x + r * 0.08, top - r * 0.5), (x + r * 0.08, top - r * 0.8)], r * 0.36, r * 0.30)
        b.mark([(x - r * 0.9, top), (x + r, top)], 0.03, 0.03, OCHRE)
    elif kind == "tall":
        b.part(colour), b.limb([(x, top), (x + r * 0.05, top - r * 0.8), (x + r * 0.05, top - r * 1.6)], r * 0.80, r * 0.66, r * 0.36)
        b.mark([(x - r * 0.9, top + r * 0.12), (x + r, top + r * 0.12)], 0.05, 0.05, OCHRE), b.mark([(x, top - r * 0.2), (x, top - r * 1.6)], 0.03, 0.02, OCHRE)
    elif kind == "official":                               # with two stiff wings
        b.part(INKY), b.limb([(x - r * 0.5, top - r * 0.1), (x + r * 0.6, top - r * 0.1)], r * 0.44, r * 0.44), b.limb([(x + r * 0.2, top - r * 0.6), (x + r * 0.5, top - r * 0.75)], r * 0.40, r * 0.36)
        for s in (-1, 1):
            b.line([(x + r * 0.9 * s, top - r * 0.05), (x + r * 2.2 * s, top - r * 0.12)], 0.050, 0.060)
    elif kind == "kabuto":
        b.part(colour), b.limb([(x - r * 0.35, top + r * 0.02), (x + r * 0.45, top + r * 0.02)], r * 0.62, r * 0.64), b.limb([(x + r * 0.7, top + r * 0.5), (x + r * 1.15, top + r * 1.05)], r * 0.36, r * 0.20)
        _inlay(b, [(x - r * 1.05, top - r * 1.15), (x - r * 0.55, top - r * 0.35), (x - r * 0.10, top - r * 0.30), (x + r * 0.45, top - r * 1.20)], 0.040, 0.014, OCHRE)
    elif kind == "helm":
        b.part(STEEL), b.limb([(x - r * 0.3, top + r * 0.05), (x + r * 0.4, top + r * 0.05)], r * 0.62, r * 0.64), b.limb([(x + r * 0.8, top + r * 0.5), (x + r * 0.95, top + r * 1.0)], r * 0.26, r * 0.20)
        b.line([(x + r * 0.05, top - r * 0.5), (x + r * 0.10, top - r * 1.1)], 0.030, 0.026), b.line([(x + r * 0.10, top - r * 1.05), (x + r * 0.9, top - r * 1.0), (x + r * 1.15, top - r * 0.4)], 0.075, 0.014, (176, 112, 96))
    elif kind == "winged":
        b.line([(x - r * 0.95, y - r * 0.42), (x, y - r * 0.62), (x + r * 1.0, y - r * 0.40)], 0.052, 0.052, OCHRE)
        for k in range(3):
            _inlay(b, [(x + r * 0.95, y - r * 0.45), (x + r * (1.55 + 0.15 * k), y - r * (1.5 - 0.42 * k))], 0.040, 0.012, IVORY)
    elif kind == "guan":                                   # the small crown of a cultivator around the topknot, held by a pin
        _inlay(b, [(x - r * 0.10, y - r * 1.02), (x + r * 0.34, y - r * 1.02)], r * 0.20, r * 0.20, OCHRE), b.line([(x - r * 0.62, y - r * 1.42), (x + r * 0.92, y - r * 1.18)], r * 0.10, r * 0.07)
        for q in (0.0, 0.35):
            b.line([(x + r * 0.35, y - r * 1.0), (x + r * (1.25 + q), y - r * (0.85 - q)), (x + r * (1.55 + q), y + r * (0.1 + q))], r * 0.24, r * 0.06, _dark(colour, 0.62))
    elif kind == "veil":                                   # a wide dark hat, cloth hangs from its brim
        b.part(_dark(colour, 0.9)), b.limb([(x + r * 0.92, y - r * 0.2), (x + r * 1.05, y + r * 1.1)], r * 0.36, r * 0.42), b.mark([(x + r * 0.75, y - r * 0.1), (x + r * 0.95, y + r * 1.1)], 0.014, 0.008, alpha=150)
        b.part(colour), b.limb([(x - r * 0.58, y + r * 0.62), (x + r * 0.45, y + r * 0.66)], r * 0.24, r * 0.28)
        b.part(_dark(colour, 0.75), None, 0.01, 0.01), b.limb([(x - r * 1.9, top + r * 0.18), (x, top - r * 0.85), (x + r * 2.0, top + r * 0.18)], 0.02, r * 0.28, 0.02)
        b.limb([(x - r * 1.3, top + r * 0.02), (x + r * 1.4, top + r * 0.02)], r * 0.15, r * 0.15)
    elif kind == "hood":
        b.part(colour), b.limb([(x + r * 0.12, y - r * 0.55), (x + r * 0.35, y + r * 0.2)], r * 0.86, r * 0.74), b.part(colour), b.limb([(x - r * 0.62, y + r * 0.50), (x + r * 0.45, y + r * 0.52)], r * 0.36, r * 0.40)
    elif kind == "band":
        b.line([(x - r * 0.95, y - r * 0.38), (x, y - r * 0.55), (x + r * 1.0, y - r * 0.36)], 0.055, 0.055, colour), b.line([(x + r, y - r * 0.36), (x + r * 1.6, y - r * 0.05)], 0.040, 0.014, colour)
    elif kind == "crown":
        _inlay(b, [(x - r * 0.75, top + r * 0.05), (x + r * 0.85, top + r * 0.05)], 0.055, 0.055, OCHRE)
        for q in (-0.65, -0.05, 0.55):
            _inlay(b, [(x + r * q, top), (x + r * q * 1.15, top - r * 0.75)], 0.055, 0.010, OCHRE)
    elif kind == "flower":
        for a in np.linspace(0, 2 * math.pi, 6)[:-1]:
            b.top.append(([(x + r * 0.75 + 0.045 * math.cos(a), top + 0.045 * math.sin(a))], 0.036, 0.036, (238, 196, 204), 255))
        b.top.append(([(x + r * 0.75, top)], 0.022, 0.022, OCHRE, 255))
    elif kind == "petals":
        for q in (-1.0, -0.5, 0.05, 0.6, 1.1):
            _inlay(b, [(x + r * q * 0.6, top + r * 0.25), (x + r * q * 1.25, top - r * (0.85 - abs(q) * 0.35))], 0.12, 0.03, (240, 200, 210))
    elif kind == "sun":                                    # the disc a golden crow carries through the sky
        b.top.append(([(x + r * 0.15, top - r * 0.75)], r * 0.62, r * 0.62, SUMI, 255)), b.top.append(([(x + r * 0.15, top - r * 0.75)], r * 0.52, r * 0.52, (240, 196, 112), 255))
    elif kind == "spot":                                   # the red crown of a crane
        b.top.append(([(x - r * 0.25, y - r * 0.82), (x + r * 0.45, y - r * 0.80)], r * 0.34, r * 0.30, (196, 84, 72), 255))
    elif kind == "leaf":
        b.line([(x, top), (x + 0.01, top - r * 0.6)], 0.022, 0.018), _inlay(b, [(x + 0.01, top - r * 0.55), (x + r * 0.7, top - r * 0.95)], 0.10, 0.014, (176, 204, 150))
    elif kind == "charm":                                  # the talisman that holds a jiangshi
        _inlay(b, [(x - r * 0.18, top + r * 0.10), (x - r * 0.24, y + r * 0.55)], r * 0.46, r * 0.46, (242, 222, 150))
        for q in (0.0, 0.3, 0.6):
            b.line([(x - r * 0.30, y - r * (0.5 - q)), (x - r * 0.10, y - r * (0.42 - q))], 0.018, 0.012, (160, 84, 76))
    elif kind == "qing":
        b.part(INKY), b.limb([(x - r * 0.5, top + r * 0.02), (x + r * 0.6, top + r * 0.02)], r * 0.46, r * 0.46), b.limb([(x + r * 0.05, top - r * 0.4), (x + r * 0.05, top - r * 0.5)], r * 0.40, r * 0.36)
        b.mark([(x - r, top + r * 0.32), (x + r * 1.1, top + r * 0.32)], 0.055, 0.055, (170, 108, 92)), b.top.append(([(x + r * 0.05, top - r * 0.95)], 0.038, 0.038, (190, 120, 100), 250))


# ----------------------------------------------------------------- bodies ----
def _wings(b: Beast, kind: str, colour: tuple, sh: float) -> None:
    for s in (1, -1):
        if kind == "feather":
            b.part(colour)
            b.limb([(0.08 * s, sh + 0.05), (0.42 * s, sh - 0.34), (0.70 * s, sh - 0.42)], 0.09, 0.09, 0.05)
            for x, y in ((0.80, sh - 0.16), (0.72, sh + 0.10), (0.58, sh + 0.30), (0.42, sh + 0.42)):
                b.limb([(x * 0.70 * s, sh - 0.28), (x * s, y)], 0.10, 0.035)
            for x, y in ((0.78, sh - 0.18), (0.70, sh + 0.08), (0.56, sh + 0.28)):
                b.mark([(x * 0.62 * s, sh - 0.20), (x * 0.97 * s, y)], 0.020, 0.012)
        elif kind == "petal":
            b.part(colour), b.limb([(0.05 * s, sh + 0.08), (0.42 * s, sh - 0.34)], 0.05, 0.19), b.part(colour), b.limb([(0.05 * s, sh + 0.14), (0.38 * s, sh + 0.34)], 0.04, 0.13)
            b.mark([(0.08 * s, sh + 0.04), (0.44 * s, sh - 0.38)], 0.014, 0.010, alpha=140)
        elif kind == "bat":
            b.part(colour), b.limb([(0.08 * s, sh + 0.05), (0.38 * s, sh - 0.42), (0.80 * s, sh - 0.30)], 0.06, 0.05, 0.015)
            for x, y in ((0.80, sh + 0.02), (0.62, sh + 0.22), (0.40, sh + 0.34)):
                b.limb([(0.38 * s * (0.6 + x * 0.6), sh - 0.24), (x * s, y)], 0.15, 0.012)
                b.mark([(0.38 * s, sh - 0.40), (x * s, y)], 0.022, 0.012)


def _dress(b: Beast, dress: str, coat: tuple, trim: tuple, skin: tuple, sh: float, hip: float, g: float, stance: float, stripes: bool) -> None:
    """From the shoulders at ``sh`` to the feet at 1; ``g`` is the girth."""
    foot = lambda x: b.limb([(x + 0.02, 0.955), (x - 0.10, 0.965)], 0.052, 0.038)
    if dress in ("robe", "ghost", "sleeves"):
        if dress != "ghost":
            b.part(INKY), foot(-0.10), foot(0.12)
        b.part(coat, None, 0.0 if dress != "ghost" else 0.03)
        if dress == "ghost":
            b.limb([(0.02, sh + 0.06), (0.03, hip), (0.10, 0.80), (0.26, 0.97)], 0.19 * g, 0.19 * g, 0.16 * g, 0.012)
        else:
            b.limb([(0.02, sh + 0.06), (0.02, hip - 0.05), (0.03, 0.80)], 0.19 * g, 0.185 * g, 0.235 * g), b.limb([(-0.17 * g, 0.87), (0.23 * g, 0.87)], 0.065, 0.065)
        for x0, x1 in ((-0.02, -0.08), (0.10, 0.15), (0.03, 0.05)):
            b.mark([(x0, hip + 0.08), (x1, 0.90)], 0.018, 0.008, alpha=170)
    else:
        leg = skin if dress == "bare" else _dark(coat, 0.86)
        if dress == "armour":
            leg = (116, 110, 118)
        b.part(leg)
        for x, bend in ((0.11 * stance, 0.03), (-0.09 * stance, -0.03)):
            b.limb([(x * 0.8, hip), (x + bend, (hip + 0.95) / 2), (x, 0.93)], 0.115 * g, 0.092 * g, 0.066 * g), foot(x) if dress == "bare" else None
        if dress != "bare":
            b.part(INKY)
            for x in (0.11 * stance, -0.09 * stance):
                b.limb([(x, 0.90), (x, 0.94)], 0.066 * g, 0.066 * g), foot(x)
        if dress == "bare":
            b.part(skin), b.limb([(0.02, sh + 0.05), (0.02, (sh + hip) / 2), (0.02, hip)], 0.225 * g, 0.19 * g, 0.18 * g)
            b.mark([(-0.17 * g, sh + 0.16), (-0.04, sh + 0.20), (0.0, sh + 0.12)], 0.020, 0.012, alpha=190), b.mark([(0.0, sh + 0.12), (0.06, sh + 0.20), (0.19 * g, sh + 0.15)], 0.020, 0.012, alpha=190)
            b.mark([(0.0, sh + 0.22), (0.0, hip - 0.08)], 0.016, 0.008, alpha=150)
            b.part(coat, None, 0.03, 0.02), b.limb([(-0.13 * g, hip + 0.04), (0.17 * g, hip + 0.04)], 0.095, 0.095), b.limb([(-0.04, hip + 0.10), (-0.05, hip + 0.22)], 0.10 * g, 0.05), b.limb([(0.10, hip + 0.10), (0.12, hip + 0.20)], 0.09 * g, 0.05)
            for k in range(6 if stripes else 0):
                b.mark([(-0.18 * g + 0.07 * k * g, hip - 0.05), (-0.16 * g + 0.07 * k * g, hip + 0.16)], 0.026, 0.012)
            return
        b.part(coat)
        low = min(0.88, hip + (0.20 if dress != "short" else 0.10))
        b.limb([(0.02, sh + 0.06), (0.02, (sh + hip) / 2), (0.03, low - 0.05)], 0.195 * g, 0.18 * g, 0.205 * g), b.limb([(-0.14 * g, low), (0.19 * g, low)], 0.075, 0.075)
        if dress == "armour":
            for k in range(5):
                y = sh + 0.10 + (low - sh - 0.06) * k / 5
                b.mark([(-0.24 * g, y), (0.02, y + 0.02), (0.28 * g, y)], 0.018, 0.014)
                for q in range(6):
                    x = -0.19 * g + 0.075 * g * (q + 0.5 * (k % 2))
                    b.mark([(x, y + 0.01), (x, y + (low - sh) / 6)], 0.012, 0.010, alpha=150)
        else:
            b.mark([(0.06, hip + 0.06), (0.08, low + 0.05)], 0.018, 0.008, alpha=170)
    if dress != "armour" or True:
        b.mark([(-0.15 * g, sh - 0.10), (0.0, sh + 0.14), (0.08, sh + 0.28)] if dress != "armour" else [(-0.10, sh - 0.06), (0.02, sh + 0.02), (0.14, sh - 0.06)], 0.040, 0.026, trim, 245)
        b.mark([(0.17 * g, sh - 0.10), (0.02, sh + 0.13)], 0.040, 0.026, trim, 245) if dress != "armour" else None
    b.mark([(-0.25 * g, hip - 0.06), (0.29 * g, hip - 0.06)], 0.090, 0.085, _dark(trim, 0.72), 250)
    if dress in ("robe", "sleeves"):
        b.mark([(-0.05, hip - 0.04), (-0.07, hip + 0.20)], 0.040, 0.026, _dark(trim, 0.72), 240)


def person(b: Beast, skin=(238, 212, 186), coat=(120, 132, 156), trim=(226, 214, 190), dress="coat", legs=0.52, trunk=0.52, big=1.0, skull=0.16, weapon=None, other=None, pose="hold", hat=None,
           wings=None, wing=(92, 88, 100), tails=0, tail=(0.05, 0.09, 0.03), tail_colour=None, arms=1, stripes=True, shell=None, shield=None, cape=None, tall=1.75, hands=None, headless=False,
           claws=False, pauldrons=None, spider=False, faces=1, stance=1.0, chest_face=False, smoke=None, beads=None, sleeves=None, **head) -> None:
    """Somebody on two legs, turned to the left; the feet at 1."""
    b.tall = tall
    hip, sh = 1 - legs, 1 - legs - trunk + 0.10
    g, hands = big, hands or skin
    r = skull
    hx, hy = -0.02, sh - 0.13 - r * 0.72
    sleeve = sleeves or (skin if dress == "bare" else coat)
    if spider:
        for s in (1, -1):
            for k in range(3):
                b.under.append(([(0.10 * s, sh + 0.22 + 0.06 * k), ((0.46 + 0.05 * k) * s, sh - 0.16 + 0.17 * k), ((0.62 + 0.06 * k) * s, sh + 0.30 + 0.20 * k)], 0.055, 0.016, SUMI, 240))
    if smoke is not None:
        for k, (x, y) in enumerate(((0.34, 0.9), (-0.30, 0.86), (0.44, 0.5), (0.30, 0.1))):
            b.under.append(([(x + 0.09 * math.cos(a) * (1 - a / 12), y + 0.09 * math.sin(a) * (1 - a / 12)) for a in np.linspace(k, 7 + k, 12)], 0.030, 0.012, smoke, 200))
    if wings:
        _wings(b, wings, wing, sh)
    for k in range(tails):
        lean = k - (tails - 1) / 2
        b.part(tail_colour or skin, None, 0.02)
        b.limb([(0.10, hip + 0.06), (0.34 + 0.05 * lean, hip + 0.12 - 0.05 * lean), (0.50 + 0.06 * abs(lean), hip - 0.10 - 0.20 * lean)] if tails > 1 else [(0.10, hip + 0.04), (0.36, hip + 0.24), (0.56, hip + 0.10)], *tail)
    if cape is not None:
        b.part(cape), b.limb([(0.08, sh), (0.22, hip), (0.34, 0.86)], 0.22 * g, 0.22 * g, 0.20 * g), b.mark([(0.30, hip), (0.42, 0.95)], 0.02, 0.01)
    if shell is not None:
        b.part(shell, None, 0.0), b.limb([(0.18, sh + 0.06), (0.22, hip - 0.06)], 0.25 * g, 0.26 * g)
        b.mark([(0.36, sh), (0.40, hip)], 0.018, 0.014)
    left = {"hold": (-0.37, sh + 0.22), "raise": (-0.40, sh - 0.12), "forward": (-0.56, sh + 0.04), "claws": (-0.42, sh - 0.06), "low": (-0.30, sh + 0.42), "sleeves": (-0.20, sh + 0.26), "pray": (-0.20, sh + 0.12)}[pose]
    right = {"hold": (0.25 * g, sh + 0.42), "raise": (0.30 * g, sh + 0.38), "forward": (-0.50, sh + 0.12), "claws": (0.48, sh - 0.04), "low": (0.30 * g, sh + 0.42), "sleeves": (-0.12, sh + 0.28), "pray": (-0.14, sh + 0.13)}[pose]
    left, wide = (left[0] * (0.7 + 0.3 * g), left[1]), 0.090 * g
    for k in range(1, arms):                               # more arms, behind the others
        for s, w in ((-1, "sword" if k == 1 else None), (1, None)):
            b.part(_dark(sleeve, 0.9)), b.limb([(0.12 * s * g, sh + 0.02), (0.40 * s * g, sh + 0.04 - 0.18 * k), (0.50 * s * g, sh - 0.12 - 0.20 * k)], wide, wide * 0.8, wide * 0.66)
            b.part(hands), b.limb([(0.50 * s * g, sh - 0.16 - 0.20 * k), (0.50 * s * g, sh - 0.18 - 0.20 * k)], 0.056 * g, 0.05 * g)
    if pose in ("forward", "sleeves", "pray"):
        b.part(_dark(sleeve, 0.9)), b.limb([(0.10, sh), (right[0] * 0.5, (sh + right[1]) / 2 + 0.03), right], wide * 1.05, wide, wide * (1.3 if pose == "sleeves" else 0.9)), b.part(hands), b.limb([(right[0] - 0.05, right[1]), (right[0] - 0.09, right[1])], 0.052 * g, 0.045 * g)
    behind = len(b.top)
    _weapon(b, weapon, *left)
    b.under += b.top[behind:]
    del b.top[behind:]
    _dress(b, dress, coat, trim, skin, sh, hip, g, stance, stripes)
    if beads is not None:
        for a in np.linspace(0.2, math.pi - 0.2, 8):
            b.spot(0.0 + 0.14 * g * math.cos(a), sh - 0.02 + 0.20 * math.sin(a), 0.026, beads, 250)
    if chest_face:                                         # Xingtian: his breasts are his eyes, his navel is his mouth
        for x in (-0.10 * g, 0.10 * g):
            b.eye(x, sh + 0.14, 0.040, IVORY), b.line([(x - 0.07, sh + 0.06), (x + 0.07, sh + 0.06 + (0.03 if x < 0 else -0.03))], 0.034, 0.022)
        b.line([(-0.12 * g, sh + 0.35), (0.0, sh + 0.31), (0.12 * g, sh + 0.35)], 0.045, 0.030)
    if pose not in ("forward", "sleeves", "pray"):
        b.part(sleeve), b.limb([(0.17 * g, sh), (0.32 * g, (sh + right[1]) / 2 + 0.02), right], wide * 1.15, wide, wide * 0.8)
        b.part(hands), b.limb([(right[0], right[1] + 0.05), (right[0] - 0.01, right[1] + 0.08)], 0.058 * g, 0.052 * g)
        if claws:
            for k in (-1, 0, 1):
                b.line([(right[0] + 0.035 * k, right[1] + (0.12 if right[1] > sh else -0.02)), (right[0] + 0.05 * k, right[1] + (0.20 if right[1] > sh else -0.12))], 0.030, 0.008)
    b.part(sleeve), b.limb([(-0.13 * g, sh), (left[0] * 0.72 - 0.02, (sh + left[1]) / 2 + 0.07), (left[0] + 0.05, left[1])], wide * 1.15, wide, wide * (1.25 if pose == "sleeves" else 0.85))
    b.part(hands), b.limb([(left[0] + 0.01, left[1]), (left[0] - 0.01, left[1] - 0.01)], 0.060 * g, 0.056 * g)
    if claws:
        for k in (-1, 0, 1):
            b.line([(left[0] - 0.03, left[1] + 0.035 * k), (left[0] - 0.13, left[1] + 0.05 * k - 0.02)], 0.032, 0.008)
    if pauldrons is not None:
        b.part(pauldrons)
        b.limb([(-0.19 * g, sh - 0.02), (-0.24 * g, sh + 0.09)], 0.11 * g, 0.10 * g), b.mark([(-0.32 * g, sh + 0.04), (-0.12 * g, sh + 0.04)], 0.018, 0.014)
        b.part(pauldrons), b.limb([(0.22 * g, sh - 0.02), (0.27 * g, sh + 0.09)], 0.11 * g, 0.10 * g), b.mark([(0.16 * g, sh + 0.04), (0.36 * g, sh + 0.04)], 0.018, 0.014)
    if shield is not None:
        b.part(shield, None, 0.0), b.limb([(0.30 * g, sh + 0.38), (0.30 * g, sh + 0.40)], 0.20, 0.20)
        b.mark([(0.30 * g + 0.13 * math.cos(a), sh + 0.39 + 0.13 * math.sin(a)) for a in np.linspace(0, 6.3, 12)], 0.020, 0.018), b.mark([(0.30 * g, sh + 0.385), (0.30 * g, sh + 0.39)], 0.07, 0.07, SUMI)
    if other == "ledger":
        _inlay(b, [(right[0] - 0.05, right[1] - 0.06), (right[0] - 0.02, right[1] + 0.12)], 0.15, 0.15, IVORY), b.line([(right[0] - 0.09, right[1]), (right[0] + 0.02, right[1] + 0.02)], 0.012, 0.010)
    elif other == "sword":
        _inlay(b, [(0.24 * g, hip - 0.12), (0.50 * g, hip + 0.22)], 0.034, 0.030, (120, 92, 76))
    elif other == "dagger":
        _inlay(b, [(right[0] + 0.02, right[1] + 0.02), (right[0] + 0.15, right[1] + 0.17)], 0.045, 0.012, (236, 240, 244)), b.line([(right[0] - 0.05, right[1] - 0.05), (right[0] + 0.01, right[1] + 0.01)], 0.05, 0.045)
    elif other == "qin":
        _inlay(b, [(0.42, sh - 0.28), (0.24, sh + 0.52)], 0.11, 0.13, (176, 136, 100)), b.line([(0.40, sh - 0.24), (0.23, sh + 0.46)], 0.010, 0.010)
    elif other == "gourd":
        _weapon(b, "gourd", 0.26 * g, hip - 0.04)
    if headless:
        return
    if skin != coat and dress != "ghost":
        b.part(_dark(skin, 0.95)), b.limb([(0.01, sh - 0.02), (hx + 0.01, hy + r * 0.6)], 0.075 * g, 0.075 * g)
    for k in range(1, faces):                              # the other faces look to both sides
        for s in (-1, 1):
            b.part(_dark(skin, 0.9)), b.limb([(hx + s * r * 0.80, hy), (hx + s * r * 0.84, hy + r * 0.25)], r * 0.70, r * 0.56), b.eye(hx + s * r * 1.22, hy, r * 0.09, IVORY)
            b.line([(hx + s * r * 1.05, hy + r * 0.42), (hx + s * r * 1.35, hy + r * 0.40)], 0.018, 0.012)
    _head(b, hx, hy, r, skin, **head)
    _hat(b, hat, hx, hy, r, coat)


# ------------------------------------------------------- peoples and trades ----
_FUR = dict(muzzle="fur")
PEOPLES: dict[str, dict] = {
    "human": dict(hair=INKY), "dwarf": dict(legs=0.34, trunk=0.50, big=1.15, skull=0.18, skin=(232, 192, 164), hair=(170, 108, 70), men=dict(beard=(172, 112, 76)), tall=1.75),
    "elf": dict(skin=(246, 228, 204), hair=(226, 208, 160), ears="long", style="long", big=0.92, legs=0.56, tall=1.78), "goblin": dict(legs=0.36, trunk=0.44, skull=0.17, skin=(160, 184, 128), ears="huge", hair=INKY, style="tail", fierce=True, grin=True),
    "kobold": dict(legs=0.34, trunk=0.42, skull=0.14, big=0.92, skin=(196, 140, 112), muzzle="teeth", snout=0.12, nose=0.05, horns="nubs", tails=1, tail=(0.06, 0.04, 0.012), ears="ox"),
    "gnome": dict(legs=0.36, trunk=0.44, skull=0.18, skin=(226, 176, 150), hair=(120, 84, 72), style="wild", horns="one", grin=True, cheek=(206, 130, 112)),                          # Dokkaebi
    "hobbit": dict(legs=0.34, trunk=0.48, skull=0.17, big=1.12, skin=(178, 150, 120), **_FUR, ears="round", mask=(84, 70, 66), snout=0.05, nose=0.055, tails=1, tail=(0.07, 0.13, 0.08)),   # Tanuki
    "faerie": dict(legs=0.38, trunk=0.40, skull=0.15, big=0.80, skin=(250, 226, 216), hair=(226, 168, 180), style="long", wings="petal", wing=(246, 218, 226), hat="petals", crowned=True),       # Flower Spirits
    "lizardman": dict(legs=0.42, trunk=0.50, skin=(158, 186, 134), muzzle="beak", snout=0.10, bill=(224, 200, 130), dish=True, shell=(140, 132, 96), crowned=True),                              # Kappa
    "dracon": dict(skin=(156, 190, 188), hair=(96, 120, 136), style="long", horns="antlers", tails=1, tail=(0.09, 0.06, 0.012), big=1.05, fierce=True),                                          # Longren
    "felpurr": dict(skin=(226, 190, 140), **_FUR, ears="point", snout=0.02, nose=0.06, stripes=2, tails=2, tail=(0.035, 0.035, 0.03), big=0.92),                                                 # Nekomata
    "rawulf": dict(skin=(214, 212, 210), **_FUR, ears="point", snout=0.14, nose=0.055, tails=1, tail=(0.05, 0.11, 0.03), fur=0.03),                                                              # Okami
    "mook": dict(skin=(244, 240, 230), legs=0.50, trunk=0.60, big=1.30, skull=0.20, **_FUR, ears="ox", snout=0.06, nose=0.09, horns="ox", eyes="three", fur=0.09, tall=1.9),                       # Bai Ze
    "trang": dict(skin=(168, 150, 132), eyes="many", arms=2, spider=True, horns="nubs", fierce=True, tusks=True, big=0.95),                                                                       # Tsuchigumo
    "umpani": dict(skin=(150, 118, 98), legs=0.50, trunk=0.58, big=1.32, skull=0.19, **_FUR, ears="ox", snout=0.10, nose=0.10, horns="ox", tall=1.9),                                              # Niumo
    "rattkin": dict(legs=0.42, trunk=0.46, skull=0.14, big=0.90, skin=(158, 144, 136), **_FUR, ears="round", snout=0.14, nose=0.04, tails=1, tail=(0.035, 0.025, 0.010), tail_colour=(222, 180, 168)),   # Nezumi
    "munk": dict(skin=(214, 142, 118), hair=(236, 234, 230), style="long", long_nose=(214, 142, 118), wings="feather", wing=(92, 88, 102), fierce=True),                                          # Tengu
    "gorn": dict(skin=(146, 176, 166), hair=(176, 104, 72), style="flame", tusks=True, fierce=True, big=1.2, skull=0.17, legs=0.50, trunk=0.56),                                                   # Yaksha
    "dane": dict(skin=(226, 158, 104), **_FUR, ears="point", snout=0.12, nose=0.045, tails=5, tail=(0.04, 0.085, 0.03), big=0.92),                                                                 # Huli
    "helazoid": dict(skin=(244, 222, 196), hair=(150, 172, 192), style="tail", wings="feather", wing=(244, 242, 236), big=0.95),                                                                   # Yumin
    "trynnie": dict(legs=0.30, trunk=0.36, skull=0.22, big=0.85, skin=(204, 226, 178), cheek=(236, 184, 170), eyes="holes", hat="leaf", crowned=True),                                                                    # Kodama
    "rapax": dict(skin=(198, 118, 100), hair=INKY, style="wild", horns="two", tusks=True, fierce=True, big=1.28, skull=0.18, legs=0.50, trunk=0.58, tall=1.85),                                   # Oni
}

# the Yao of each bloodline: five live on in the courts of older peoples, the others are their own
_RED, _GOLD = (206, 120, 92), (232, 196, 120)
PEOPLES |= {
    "yao:dragon": PEOPLES["dracon"], "yao:fox": PEOPLES["dane"], "yao:wolf": PEOPLES["rawulf"], "yao:peng": PEOPLES["helazoid"],
    "yao:tiger": dict(skin=(228, 164, 98), **_FUR, ears="round", snout=0.04, nose=0.075, stripes=5, tails=1, tail=(0.045, 0.05, 0.035), big=1.12, skull=0.18, fierce=True),
    "yao:phoenix": dict(skin=(250, 226, 196), hair=_RED, style="flame", wings="feather", wing=(226, 140, 104), tails=3, tail=(0.03, 0.05, 0.012), tail_colour=_GOLD, big=0.92),
    "yao:tortoise": dict(legs=0.38, trunk=0.52, big=1.18, skull=0.17, skin=(172, 192, 158), hair=(232, 232, 224), beard=(236, 236, 228), shell=(128, 126, 98)),
    "yao:qilin": dict(skin=(214, 206, 158), hair=(120, 158, 150), style="wild", ears="ox", horns="one", tails=1, tail=(0.035, 0.03, 0.05), tail_colour=(120, 158, 150), big=1.08),
    "yao:crow": dict(skin=(92, 88, 100), muzzle="beak", snout=0.15, bill=_GOLD, wings="feather", wing=(84, 80, 94), crowned=True, hat="sun"),
    "yao:serpent": dict(skin=(196, 214, 186), hair=(74, 98, 88), style="long", tails=1, tail=(0.11, 0.075, 0.010), tail_colour=(134, 168, 130), big=0.88, legs=0.54, fierce=True),
    "yao:ape": dict(legs=0.42, trunk=0.54, skin=(168, 124, 88), **_FUR, ears="round", snout=0.02, nose=0.05, mask=(240, 208, 178), tails=1, tail=(0.03, 0.03, 0.025), fur=0.05, big=1.12, skull=0.17),
    "yao:crane": dict(skin=(248, 246, 240), muzzle="beak", snout=0.22, bill=(120, 118, 124), wings="feather", wing=(250, 248, 242), legs=0.58, big=0.86, skull=0.135, crowned=True, hat="spot"),
}
PEOPLES |= {"half_dwarf": dict(legs=0.42, trunk=0.51, big=1.08, skull=0.17, skin=(236, 202, 174), hair=(136, 88, 64), men=dict(beard=(140, 92, 68)), tall=1.75),
            "half_elf": dict(skin=(242, 220, 196), hair=(160, 122, 86), ears="long", style="tail", big=0.96, legs=0.54, tall=1.77)}
# a human with a trace of the beast
PEOPLES |= {f"half_yao:{k}": {**dict(hair=INKY), **look} for k, look in {
    "dragon": dict(hair=(96, 120, 136), horns="nubs", tails=1, tail=(0.06, 0.04, 0.012), tail_colour=(156, 190, 188)),
    "phoenix": dict(hair=_RED, style="wild"), "tiger": dict(hair=(214, 146, 84), ears="round", tails=1, tail=(0.035, 0.04, 0.03), tail_colour=(228, 164, 98)),
    "tortoise": dict(hair=(96, 116, 92), shell=(128, 126, 98)), "qilin": dict(hair=(120, 158, 150), horns="one"),
    "peng": dict(hair=(150, 172, 192), style="flame"),
    "fox": dict(hair=(206, 128, 78), ears="point", tails=1, tail=(0.04, 0.10, 0.03), tail_colour=(226, 158, 104)),
    "crow": dict(hair=(70, 66, 80), style="wild", crowned=True, hat="sun"), "wolf": dict(hair=(168, 166, 170), ears="point", tails=1, tail=(0.04, 0.09, 0.03), tail_colour=(206, 204, 202)),
    "serpent": dict(skin=(214, 220, 196), hair=(74, 98, 88), style="long", tails=1, tail=(0.07, 0.05, 0.010), tail_colour=(134, 168, 130)),
    "ape": dict(hair=(150, 104, 70), style="wild", tails=1, tail=(0.03, 0.03, 0.025), tail_colour=(168, 124, 88)),
    "crane": dict(hair=(240, 238, 232), style="tail", crowned=True, hat="spot")}.items()}
PEOPLES["yao"], PEOPLES["half_yao"] = PEOPLES["yao:dragon"], PEOPLES["half_yao:fox"]

TRADES: dict[str, dict] = {
    "fighter": dict(dress="armour", coat=(168, 174, 184), trim=(150, 100, 84), pauldrons=(178, 184, 194), weapon="sword", shield=(196, 160, 116)), "mage": dict(dress="robe", coat=(128, 146, 182), trim=(236, 220, 170), weapon="talisman", hat="tall"),
    "priest": dict(dress="robe", coat=(226, 222, 208), trim=(110, 122, 142), weapon="whisk", hat="daoist"), "thief": dict(dress="short", coat=(112, 104, 108), trim=(160, 146, 126), weapon="dagger", hat="band"),
    "ranger": dict(dress="coat", coat=(146, 166, 124), trim=(206, 190, 150), weapon="bow", hat="straw"), "alchemist": dict(dress="robe", coat=(214, 180, 124), trim=(120, 96, 84), weapon="gourd"),
    "bard": dict(dress="robe", coat=(178, 196, 176), trim=(236, 228, 206), weapon="flute", other="qin"), "psionic": dict(dress="robe", coat=(186, 170, 204), trim=(236, 226, 240), weapon="orb"),
    "valkyrie": dict(dress="armour", coat=(222, 206, 160), trim=(236, 236, 236), pauldrons=(230, 214, 168), weapon="spear", hat="winged"), "bishop": dict(dress="robe", coat=(238, 232, 214), trim=(214, 172, 96), weapon="rings", hat="tall", cape=(206, 176, 128)),
    "lord": dict(dress="armour", coat=(198, 178, 140), trim=(110, 104, 122), pauldrons=(206, 184, 142), weapon="sword", cape=(110, 124, 156), hat="crown"), "samurai": dict(dress="robe", coat=(206, 220, 230), trim=(92, 112, 140), weapon="jian", hat="guan", style="bun"),
    "monk": dict(dress="coat", coat=(226, 178, 116), trim=(176, 124, 84), weapon="staff", beads=(112, 82, 70)), "ninja": dict(dress="short", coat=(92, 94, 112), trim=(150, 84, 80), weapon="dagger", hat="veil", other="dagger"),
}


def figure(race: str, female: bool, trade: str, size: int, bust: bool = False):
    """A member of the party, ``size`` pixels wide and high, or None for a people without a look.

    ``bust`` shows head and shoulders only, for places too small for a whole figure."""
    if race not in PEOPLES or trade not in TRADES:
        return None
    look, wears = dict(PEOPLES[race]), dict(TRADES[trade])
    crowned = look.pop("crowned", False)
    men = look.pop("men", {})
    if female:
        look["big"] = look.get("big", 1.0) * 0.90
        if look.get("hair") and look.get("style", "bun") == "bun":
            look["style"] = "tail" if trade in ("fighter", "monk", "thief") else "long"
    else:
        look.update(men)
    tops = crowned or look.get("horns") or look.get("muzzle") or look.get("ears") == "huge"
    if tops and wears.get("hat") not in (None, "band"):
        wears.pop("hat")                                   # no hat fits over horns, ears or petals
    if female and "hat" not in wears and "hat" not in look:
        wears["hat"] = "flower"
    if look.get("muzzle") and wears.get("hat") == "band":
        wears.pop("hat")
    b = Beast((sum(map(ord, race + trade)) + female) % 97)
    person(b, **{**wears, **look})
    if bust:
        x, y, r = b.face
        b.window = (x + r * 0.1, y + r * 0.25, r * 4.6)
    return b.paint(size)
