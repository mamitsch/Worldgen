"""Animals and simple monsters painted by hand for the ink look, each from the build of its body.

A ``Beast`` collects limbs: lines with a thickness, given in any unit. They flow into one shape, are fitted to the
picture, get a pale wash and one contour that swells on the side away from the light. ``KINDS`` says which species has
which build; whoever is missing there is painted from the old sprite (``brush.brushed``). All look to the left.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from .brush import OCHRE, SUMI, dab, over, pale, picture, resized, step, stroke

BONE = (232, 222, 200)


def _tone(colour: tuple) -> np.ndarray:
    """The wash for a fur or a scale: pale, but dark animals stay darker than light ones."""
    return np.array(pale(colour, 0.62, 0.62), np.float32) * 0.70 + np.array(colour, np.float32) * 0.30


def _spline(points: list, radii: list, steps: int = 7) -> tuple[np.ndarray, np.ndarray]:
    """A soft curve through the points, and the thickness on its way."""
    p = np.array(points, np.float32)
    r = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, len(radii)), radii)
    if len(p) < 3:
        return p, r
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out, thick = [], []
    for i in range(len(p) - 1):
        a, b, c, d = q[i:i + 4]
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
            thick.append(r[i] + (r[i + 1] - r[i]) * t)
    return np.array([*out, p[-1]], np.float32), np.array([*thick, r[-1]], np.float32)


class Beast:
    """The parts of an animal, from back to front."""

    def __init__(self, seed: int = 0):
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.layers: list[dict] = []
        self.top: list[tuple] = []
        self.window: tuple | None = None                   # (x, y, side): paint only this square
        self.under: list[tuple] = []
        self.tall = 0.0                                     # how high a full picture is, for those who are smaller than others

    def part(self, colour: tuple, belly: tuple | None = None, fur: float = 0.0, melt: float = 0.05) -> None:
        """What follows is one piece with a contour of its own, before all that came so far."""
        self.layers.append({"colour": _tone(colour), "belly": _tone(belly or colour), "fur": fur, "melt": melt, "limbs": [], "marks": []})

    def limb(self, points: list, *radii: float) -> None:
        self.layers[-1]["limbs"].append(_spline(points, list(radii)))

    def mark(self, points: list, wide: float, thin: float, colour: tuple = SUMI, alpha: int = 215) -> None:
        """A stroke on the piece, cut off at its contour."""
        self.layers[-1]["marks"].append((points, wide, thin, colour, alpha))

    def spot(self, x: float, y: float, r: float, colour: tuple = SUMI, alpha: int = 200) -> None:
        self.layers[-1]["marks"].append(([(x, y)], r, r, colour, alpha))

    def line(self, points: list, wide: float, thin: float | None = None, colour: tuple = SUMI, alpha: int = 240) -> None:
        """A stroke over everything: horns, whiskers, legs of birds."""
        self.top.append((points, wide, wide if thin is None else thin, colour, alpha))

    def eye(self, x: float, y: float, r: float, colour: tuple | None = None) -> None:
        if colour is not None:
            self.top.append(([(x, y)], r * 1.9, r * 1.9, colour, 255))
        self.top.append(([(x, y)], r, r, SUMI, 255))

    # -------------------------------------------------------- the painting ----
    def _frame(self) -> tuple[float, float, float]:
        if self.window:
            x, y, side = self.window
            return 1 / side, 0.5 - x / side, 0.5 - y / side
        lo, hi = np.full(2, 9e9), np.full(2, -9e9)
        for layer in self.layers:
            for p, r in layer["limbs"]:
                lo, hi = np.minimum(lo, (p - r[:, None]).min(0)), np.maximum(hi, (p + r[:, None]).max(0))
        for points, wide, _t, _c, _a in self.top + self.under:
            p = np.array(points, np.float32)
            lo, hi = np.minimum(lo, p.min(0) - wide / 2), np.maximum(hi, p.max(0) + wide / 2)
        scale = min(0.92 / (hi[0] - lo[0]), 0.90 / (hi[1] - lo[1]))
        if self.tall:
            scale = min(scale, 0.90 / self.tall)
        return scale, 0.5 - scale * (lo[0] + hi[0]) / 2, 0.955 - scale * hi[1]

    def _strokes(self, n: int, marks: list, at, scale: float, thinnest: float) -> pygame.Surface:
        layer = pygame.Surface((n, n), pygame.SRCALPHA)
        for points, wide, thin, colour, alpha in marks:
            q = [at(p) for p in points]
            if len(q) == 1:
                r = max(thinnest * 0.55, wide * scale * n)
                pygame.draw.circle(layer, (*colour, alpha), q[0], r) if r < 4 or alpha == 255 else dab(layer, *q[0], r, colour, alpha, 1.0, int(self.rng.integers(99)))
                continue
            soft, _ = _spline(q, [1])
            stroke(layer, soft.tolist(), max(thinnest, wide * scale * n), max(thinnest * 0.7, thin * scale * n), self.rng, 0.02, colour, alpha)
        return layer

    def paint(self, size: int) -> pygame.Surface:
        n = max(120, min(384, size * (3 if size < 64 else 2)))
        scale, dx, dy = self._frame()
        at = lambda p: ((p[0] * scale + dx) * n, (p[1] * scale + dy) * n)
        thinnest = max(1.4, 0.95 * n / size)
        rim_width = max(0.90 * n / size, 0.0145 * n)
        rgb, cover = np.full((n, n, 3), 255, np.float32), np.zeros((n, n), np.float32)
        slow, tooth, bristle = over(2, n, n, self.seed * 53), over(40, n, n, self.seed * 31), over(13, n, n, self.seed * 17)
        dry_paper = step(over(1, n, n, self.seed * 71 + 90) * 0.75 + over(4, n, n, self.seed * 41) * 0.25, 0.44, 0.74)[..., None] * 0.55
        grid = np.arange(n, dtype=np.float32) + 0.5

        def put(colour, alpha, part=(slice(None), slice(None))):
            a, below = alpha[..., None], cover[part][..., None]
            whole = a + below * (1 - a)
            rgb[part] = np.where(whole > 1e-4, (colour * a + rgb[part] * below * (1 - a)) / np.maximum(whole, 1e-4), rgb[part])
            cover[part] = whole[..., 0]

        def lay(surface, inside=None, part=(slice(None), slice(None))):
            alpha = pygame.surfarray.array_alpha(surface)[part].astype(np.float32) / 255 * np.clip(0.6 + 0.8 * tooth[part], 0.6, 1)
            put(pygame.surfarray.array3d(surface)[part].astype(np.float32), alpha if inside is None else alpha * inside, part)

        if self.under:
            lay(self._strokes(n, self.under, at, scale, thinnest))
        for layer in self.layers:
            melt = max(1.0, layer["melt"] * scale * n)
            limbs = [(p * scale * n + (dx * n, dy * n), r * scale * n) for p, r in layer["limbs"]]
            reach = melt + layer["fur"] * scale * n * 0.5 + rim_width * 2 + 0.01 * n + 3
            lo = np.min([(q - r[:, None]).min(0) for q, r in limbs], 0) - reach
            hi = np.max([(q + r[:, None]).max(0) for q, r in limbs], 0) + reach
            left, top = (int(v) for v in np.clip(lo, 0, n - 8))
            w, h = max(8, min(n, int(hi[0]) + 1) - left), max(8, min(n, int(hi[1]) + 1) - top)
            part = slice(left, left + w), slice(top, top + h)              # only this piece of the sheet is worked on
            d = np.full((w, h), 1e4, np.float32)
            for q, r in limbs:
                pad = r.max() + melt * 3 + 6
                x0, y0 = np.clip((q.min(0) - pad).astype(int) - (left, top), 0, (w - 1, h - 1))
                x1, y1 = np.clip((q.max(0) + pad).astype(int) + 1 - (left, top), 1, (w, h))
                gx, gy = grid[left + x0:left + x1, None], grid[None, top + y0:top + y1]
                one = np.full((x1 - x0, y1 - y0), 1e4, np.float32)
                for a, b, ra, rb in zip(q, q[1:], r, r[1:]) if len(q) > 1 else ((q[0], q[0], r[0], r[0]),):
                    ex, ey = b - a
                    t = np.clip(((gx - a[0]) * ex + (gy - a[1]) * ey) / max(1e-6, ex * ex + ey * ey), 0, 1)
                    one = np.minimum(one, np.hypot(gx - a[0] - ex * t, gy - a[1] - ey * t) - ra - (rb - ra) * t)
                old = d[x0:x1, y0:y1]
                k = np.clip(0.5 + 0.5 * (old - one) / melt, 0, 1)
                d[x0:x1, y0:y1] = old * (1 - k) + one * k - melt * k * (1 - k) * (old < 9e3)
            d += (slow[part] - 0.5) * 0.016 * n + (bristle[part] - 0.5) * layer["fur"] * 0.8 * scale * n
            sx, sy = np.gradient(resized(np.clip(0.5 + d / (0.6 * n), 0, 1), (max(2, w // 3), max(2, h // 3))))
            steep = np.maximum(np.hypot(sx, sy), 1e-4)
            soft = max(2, w * 20 // n), max(2, h * 20 // n)
            up, side = resized(resized(0.5 - 0.5 * sy / steep, soft), (w, h)), resized(0.5 + 0.5 * (sx + sy) / steep / 1.42, (w, h))
            body = step(-d, -0.8, 0.8)
            back = step(up, 0.15, 0.75)[..., None]                         # 1 on the back, 0 below: soft where they meet
            wash = layer["belly"] * (1 - back) + layer["colour"] * back
            pool = np.exp(np.minimum(d, 0) / (0.035 * n))[..., None] * 0.14 + 0.16 * side[..., None] ** 2        # pigment gathers at the rim and in the shade
            wash = wash * (1 - pool) + 14 * pool
            bare = dry_paper[part] * (1 - 0.5 * side[..., None])
            put(wash * (1 - bare) + 255 * bare, body, part)
            if layer["marks"]:
                lay(self._strokes(n, layer["marks"], at, scale, thinnest), body, part)
            width = rim_width * (0.55 + 0.75 * side + 0.9 * (slow[part] - 0.5))
            ink = step(width - np.abs(d + width * 0.35), -0.7, 0.8) * np.clip(0.62 + 0.8 * tooth[part], 0.62, 1) * 0.95
            put(np.array(SUMI, np.float32), ink, part)
        if self.top:
            lay(self._strokes(n, self.top, at, scale, thinnest))
        return picture(rgb, cover, (size, size))


# ------------------------------------------------------------ on four legs ----
def _four(b: Beast, colour, belly=None, long=1.0, deep=0.30, loin=0.24, leg=0.75, thick=0.085, neck=(-0.28, -0.30), throat=0.17, skull=0.17,
          nose=(-0.27, 0.10), snout=0.085, ears="point", tail="brush", horns=None, mane=None, hump=0.0, fur=0.03, hoof=False, stripes=0, spots=0,
          mask=None, teeth=False, slope=0.0, whiskers=False, socks=None, tip=None, eye=None, tusks=False) -> None:
    """Shoulder at (0, 0), hip at (long, slope); every length is a share of the back."""
    ground, hip = leg + deep * 0.55, (long, slope)
    head = (neck[0], neck[1])
    face = (head[0] + nose[0], head[1] + nose[1])
    far = tuple(int(v * 0.80) for v in colour)

    def fore(x, lift=0.0):
        b.limb([(0.03, 0.05), (x * 0.45 + 0.03, ground * 0.52), (x + 0.02, ground - 0.10 - lift), (x - 0.02, ground - thick * 0.5 - lift)], thick * 1.9, thick * 1.05, thick * 0.78, thick * 0.85)
        if not hoof:
            b.limb([(x, ground - thick * 0.6 - lift), (x - thick * 1.1, ground - thick * 0.5 - lift)], thick * 0.9, thick * 0.65)

    def hind(x, lift=0.0):
        hx, hy = hip
        b.limb([(hx - 0.02, hy + 0.04), (hx - 0.07 + x * 0.4, hy + (ground - hy) * 0.42), (hx + 0.12 + x * 0.8, ground * 0.70), (hx + 0.05 + x, ground - thick * 0.5 - lift)],
               loin * 0.85, thick * 1.7, thick * 0.85, thick * 0.85)
        if not hoof:
            b.limb([(hx + 0.06 + x, ground - thick * 0.6 - lift), (hx + 0.04 + x - thick * 1.4, ground - thick * 0.5 - lift)], thick * 0.9, thick * 0.65)

    b.part(far, belly and tuple(int(v * 0.85) for v in belly), fur * 0.5)
    fore(-0.20, 0.03), hind(-0.24)
    if mane is not None and hoof:                           # a crest along the neck stands up behind it
        b.part(mane, None, 0.10)
        b.limb([(0.22, -deep * 0.80 - hump), (head[0] * 0.5 + 0.12, head[1] * 0.5 - throat * 0.80 - hump * 0.5), (head[0] + 0.10, head[1] - skull * 0.95)], 0.07, 0.11, 0.07)
    b.part(colour, belly, fur)
    tails = {"brush": ([(0.10, -0.04), (0.38, 0.10), (0.62, 0.28)], (0.05, 0.12, 0.02)), "bush": ([(0.10, -0.08), (0.42, -0.30), (0.58, -0.70), (0.40, -0.98)], (0.07, 0.16, 0.20, 0.06)),
             "long": ([(0.12, -0.08), (0.42, 0.12), (0.62, 0.36), (0.88, 0.22)], (0.055, 0.045, 0.045, 0.04)), "rat": ([(0.12, 0.05), (0.50, 0.30), (0.90, 0.26), (1.15, 0.40)], (0.05, 0.035, 0.025, 0.012)),
             "stub": ([(0.14, -0.10), (0.25, -0.14)], (0.07, 0.04)), "tuft": ([(0.14, -0.06), (0.30, 0.22), (0.30, 0.52)], (0.035, 0.022, 0.022)),
             "horse": ([(0.12, -0.10), (0.34, 0.10), (0.36, 0.62)], (0.06, 0.10, 0.03)), "flat": ([(0.12, 0.06), (0.42, 0.20), (0.62, 0.30)], (0.06, 0.13, 0.12)),
             "ring": ([(0.10, -0.04), (0.42, 0.02), (0.74, 0.16)], (0.06, 0.12, 0.07)), "none": ([(0.05, 0), (0.06, 0.02)], (0.05, 0.05))}
    way, girth = tails[tail]
    way = [(hip[0] + x, hip[1] + y) for x, y in way]
    b.limb(way, *girth)
    b.limb([(0, 0), (long * 0.5, slope * 0.5 + (deep - loin) * 0.1 - hump * 0.2), hip], deep, (deep + loin) / 2 * 0.98, loin)
    if hump:
        b.limb([(0.02, -hump), (long * 0.35, -hump * 0.35)], deep * 0.85, deep * 0.6)
    fore(0.05), hind(0.03)

    def heads(throat_too=True):
        if throat_too:
            b.limb([(0.04, -0.02), (head[0] * 0.55, head[1] * 0.45 - 0.01), head], max(throat, deep * 0.72), throat, skull * 0.88)
        b.limb([head, ((head[0] + face[0]) / 2, (head[1] + face[1]) / 2 - 0.01), face], skull, (skull + snout) * 0.47, snout)
        x, y = head
        k = skull / 0.17
        if ears == "point":
            b.limb([(x + 0.05 * k, y - 0.10 * k), (x + 0.10 * k, y - 0.30 * k)], 0.075 * k, 0.012), b.limb([(x - 0.04 * k, y - 0.10 * k), (x - 0.03 * k, y - 0.27 * k)], 0.06 * k, 0.012)
        elif ears == "round":
            b.limb([(x + 0.08 * k, y - 0.13 * k), (x + 0.10 * k, y - 0.18 * k)], 0.075 * k, 0.06 * k), b.limb([(x - 0.07 * k, y - 0.15 * k), (x - 0.07 * k, y - 0.18 * k)], 0.05 * k, 0.045 * k)
        elif ears == "long":
            b.limb([(x + 0.04, y - 0.10), (x + 0.16, y - 0.34), (x + 0.24, y - 0.60)], 0.05, 0.07, 0.02), b.limb([(x - 0.02, y - 0.12), (x + 0.02, y - 0.38), (x + 0.07, y - 0.62)], 0.045, 0.06, 0.02)
        elif ears == "side":
            b.limb([(x + 0.08 * k, y - 0.09 * k), (x + 0.27 * k, y - 0.17 * k)], 0.055 * k, 0.015)
        elif ears == "tall":
            b.limb([(x + 0.06 * k, y - 0.08 * k), (x + 0.12 * k, y - 0.30 * k)], 0.05 * k, 0.02)

    def shoulders():
        """The lines inside: where the leg joins, and what the coat is marked with."""
        b.mark([(-0.10, -deep * 0.35), (0.14, 0.0), (0.12, deep * 0.75)], 0.022, 0.008, alpha=150)
        b.mark([(hip[0] - loin * 0.9, hip[1] + 0.02), (hip[0] - loin * 0.85, hip[1] + loin * 0.7), (hip[0] - 0.02, hip[1] + loin * 1.45)], 0.022, 0.008, alpha=150)
        for i in range(stripes):
            t = (i + 0.5) / stripes
            x, y, r = -0.05 + (long + 0.25) * t, slope * t, deep + (loin - deep) * t
            lean = 0.05 * (1 if i % 2 else 0.4)
            b.mark([(x + 0.03, y - r * 1.1), (x - lean, y - r * 0.3), (x + 0.02, y + r * (0.15 if i % 2 else 0.6))], 0.050, 0.012)
        if stripes:
            for y in (0.42, 0.55, 0.68):
                b.mark([(-0.1, ground * y), (0.16, ground * y - 0.02)], 0.026, 0.014), b.mark([(hip[0] - 0.14, ground * y), (hip[0] + 0.24, ground * y - 0.03)], 0.028, 0.014)
        for _ in range(spots):
            x = b.rng.uniform(-0.15, long + 0.16)
            r = deep + (loin - deep) * x / long
            b.spot(x, slope * x / long + b.rng.uniform(-0.85, 0.75) * r, b.rng.uniform(0.024, 0.038), alpha=225)
        if socks is not None:
            for x in (0.05, hip[0] + 0.08):
                b.mark([(x - 0.02, ground * 0.62), (x, ground)], thick * 2.1, thick * 2.1, socks, 170)
        if tip is not None:
            b.spot(*way[-1], max(0.09, girth[-1] * 1.5), tip, 230)
        if tail == "ring":
            for t in (0.35, 0.55, 0.75, 0.95):
                p = (way[0][0] + (way[-1][0] - way[0][0]) * t, way[0][1] + (way[-1][1] - way[0][1]) * t)
                b.mark([(p[0] + 0.03, p[1] - 0.14), (p[0] - 0.02, p[1] + 0.13)], 0.055, 0.045)

    if mane is None or hoof:
        heads(), shoulders()
    else:
        b.limb([(0.04, -0.02), (head[0] * 0.55, head[1] * 0.45), head], max(throat, deep * 0.72), throat, skull * 0.8)
        shoulders()
        b.part(mane, None, 0.12)
        b.limb([(head[0] + 0.14, head[1] - 0.12), (head[0] + 0.20, head[1] + 0.12), (head[0] + 0.10, head[1] + 0.34)], 0.20, 0.24, 0.13)
        b.part(colour, belly, fur * 0.7)
        heads(False)
    x, y = head
    if stripes:
        for k in range(3):
            b.mark([(x + 0.02 + 0.05 * k, y - skull), (x + 0.0 + 0.05 * k, y - skull * 0.3)], 0.022, 0.012)
    if mask is not None:                                   # a dark or a white band over the eyes
        b.mark([(x + skull * 0.7, y - 0.02), (x - 0.10, y - 0.01), (face[0] + 0.05, face[1] - 0.02)], 0.10, 0.06, mask, 225)
    ex, ey = x + nose[0] * 0.30, y + nose[1] * 0.25 - skull * 0.22
    b.eye(ex, ey, 0.020 + skull * 0.045, eye or (BONE if mask or sum(colour) < 260 else None))
    b.line([(ex - 0.05, ey - 0.035), (ex + 0.04, ey - 0.045)], 0.018, 0.012)
    b.top.append(([(face[0] - snout * 0.72, face[1] - snout * 0.35)], snout * 0.36, snout * 0.36, SUMI, 245))
    mouth = [(face[0] - snout * 0.7, face[1] + snout * 0.35), (face[0] + 0.05, face[1] + snout * 0.55), (face[0] + abs(nose[0]) * 0.62, face[1] + snout * 0.25)]
    b.line(mouth, 0.016, 0.010)
    if teeth:
        for t in (0.03, 0.08, 0.12):
            b.line([(face[0] - snout * 0.5 + t, face[1] + snout * 0.45), (face[0] - snout * 0.5 + t + 0.004, face[1] + snout * 1.05)], 0.030, 0.012, (246, 240, 226))
    if tusks:
        b.line([(face[0] + 0.03, face[1] + 0.05), (face[0] - 0.05, face[1] + 0.02), (face[0] - 0.05, face[1] - 0.10)], 0.040, 0.014, (246, 240, 226)), b.line([(face[0] + 0.05, face[1] + 0.05), (face[0] - 0.03, face[1] + 0.03)], 0.014)
    if whiskers:
        for k in (-1, 0, 1):
            b.line([(face[0] - 0.01, face[1] + 0.02), (face[0] + 0.12, face[1] + 0.05 + 0.05 * k)], 0.007, 0.005, alpha=170)
    if hoof:
        for fx, fy in ((0.03, ground), (hip[0] + 0.08, ground), (-0.22, ground - 0.03), (hip[0] - 0.19, ground)):
            b.line([(fx - 0.035, fy - thick * 0.4), (fx + 0.035, fy - thick * 0.4)], thick * 1.1, thick * 1.0)
    if tail == "tuft":
        b.line([way[-1], (way[-1][0] + 0.02, way[-1][1] + 0.12)], 0.09, 0.03)
    _horns(b, horns, x, y - skull * 0.8, skull / 0.17)


def _horns(b: Beast, kind: str | None, x: float, y: float, k: float) -> None:
    if kind == "stag":
        for side, lean in ((0.10, 0.9), (-0.04, 1.0)):
            stem = [(x + side * 0.4, y), (x + side + 0.12 * lean, y - 0.22), (x + side + 0.10 * lean, y - 0.44), (x + side - 0.04, y - 0.64)]
            b.line(stem, 0.066, 0.030)
            for at, to in (((0.05, -0.10), (-0.10, -0.24)), ((0.12, -0.26), (-0.03, -0.42)), ((0.12, -0.38), (0.26, -0.56))):
                b.line([(x + side + at[0], y + at[1]), (x + side + to[0], y + to[1])], 0.050, 0.020)
    elif kind == "moose":
        for side in (0.02, 0.16):
            b.line([(x + side * 0.5, y + 0.02), (x + side + 0.10, y - 0.10), (x + side + 0.24, y - 0.24)], 0.05, 0.14)
            for q in ((-0.02, -0.26), (0.10, -0.36), (0.24, -0.42), (0.36, -0.36)):
                b.line([(x + side + 0.18, y - 0.20), (x + side + q[0], y + q[1])], 0.06, 0.016)
    elif kind == "prong":
        for side in (0.0, 0.08):
            b.line([(x + side, y + 0.02), (x + side + 0.06, y - 0.16), (x + side + 0.02, y - 0.36)], 0.050, 0.018)
    elif kind == "sabre":
        for side in (0.0, 0.08):
            b.line([(x + side - 0.02, y + 0.02), (x + side + 0.04, y - 0.26), (x + side + 0.24, y - 0.42), (x + side + 0.44, y - 0.36)], 0.075, 0.022)
    elif kind == "bull":
        b.line([(x + 0.05, y + 0.07), (x + 0.22, y - 0.02), (x + 0.14, y - 0.22)], 0.085, 0.020), b.line([(x - 0.06, y + 0.06), (x - 0.18, y - 0.04), (x - 0.12, y - 0.20)], 0.075, 0.020)
    elif kind == "giraffe":
        for side in (-0.02, 0.07):
            b.line([(x + side, y + 0.02), (x + side + 0.02, y - 0.13)], 0.026, 0.045)
    elif kind == "rhino":
        b.line([(x - 0.33, y + 0.30), (x - 0.42, y + 0.14), (x - 0.40, y - 0.06)], 0.12, 0.016), b.line([(x - 0.19, y + 0.17), (x - 0.22, y + 0.02)], 0.08, 0.016)


def _bear(b: Beast, colour, belly=None, **more) -> None:
    _four(b, colour, belly, **{**dict(deep=0.36, loin=0.36, leg=0.52, thick=0.13, neck=(-0.36, -0.12), throat=0.25, skull=0.20, nose=(-0.24, 0.08), snout=0.095, ears="round",
                                    tail="stub", fur=0.05, hump=0.06), **more})


def _cat(b: Beast, colour, belly=(244, 236, 220), **more) -> None:
    _four(b, colour, belly, **{**dict(long=1.15, deep=0.27, loin=0.23, leg=0.58, thick=0.10, neck=(-0.34, -0.20), throat=0.17, skull=0.19, nose=(-0.15, 0.07), snout=0.10, ears="round",
                                    tail="long", fur=0.02, whiskers=True), **more})


def _elephant(b: Beast, colour) -> None:
    b.part(tuple(int(v * 0.8) for v in colour))
    for x in (-0.16, 0.72):
        b.limb([(x + 0.1, 0.1), (x, 0.95)], 0.20, 0.14)
    b.part(colour)
    b.limb([(0, 0), (0.5, -0.10), (0.95, 0.06)], 0.44, 0.46, 0.38), b.limb([(1.26, -0.05), (1.38, 0.25), (1.36, 0.48)], 0.03, 0.025, 0.035)
    b.limb([(0.10, 0.2), (0.08, 0.95)], 0.22, 0.155), b.limb([(1.02, 0.2), (1.00, 0.95)], 0.26, 0.155)
    b.part(colour)
    b.limb([(-0.42, -0.28), (-0.50, -0.16)], 0.30, 0.26)
    b.limb([(-0.68, -0.10), (-0.84, 0.24), (-0.84, 0.62), (-1.0, 0.80), (-1.12, 0.70)], 0.18, 0.12, 0.085, 0.065, 0.055)
    for k in range(5):
        b.mark([(-0.98 + 0.01 * k, 0.12 + 0.12 * k), (-0.72, 0.10 + 0.12 * k)], 0.016, 0.010, alpha=140)
    b.part(tuple(int(v * 0.92) for v in colour))
    b.limb([(-0.24, -0.30), (-0.10, -0.10), (-0.16, 0.22)], 0.20, 0.24, 0.07)
    b.line([(-0.66, 0.10), (-0.86, 0.38), (-1.14, 0.36)], 0.085, 0.025, (246, 240, 226)), b.line([(-0.64, 0.15), (-0.86, 0.43), (-1.14, 0.38)], 0.018, 0.012)
    b.eye(-0.60, -0.26, 0.028)
    for x in (0.0, 0.08, 0.16, 0.92, 1.00, 1.08):
        b.line([(x - 0.02, 1.05), (x + 0.02, 1.05)], 0.03, 0.03, alpha=170)


def _kangaroo(b: Beast, colour, belly) -> None:
    b.part(tuple(int(v * 0.8) for v in colour)), b.limb([(0.12, 0.45), (-0.06, 0.62), (0.10, 0.90), (-0.22, 0.95)], 0.15, 0.10, 0.045, 0.035)
    b.part(colour, belly, 0.02)
    b.limb([(0.24, 0.42), (0.62, 0.80), (1.05, 0.93), (1.35, 0.90)], 0.17, 0.09, 0.055, 0.03)
    b.limb([(0.18, 0.38), (0.02, 0.06), (-0.12, -0.26), (-0.22, -0.50)], 0.27, 0.19, 0.10, 0.09)
    b.limb([(-0.22, -0.50), (-0.42, -0.42)], 0.10, 0.05), b.limb([(-0.16, -0.58), (-0.08, -0.84)], 0.045, 0.02), b.limb([(-0.22, -0.60), (-0.20, -0.86)], 0.04, 0.02)
    b.limb([(0.22, 0.46), (0.04, 0.66), (0.24, 0.92), (-0.10, 0.96)], 0.19, 0.11, 0.05, 0.04), b.limb([(-0.04, -0.08), (-0.20, 0.10), (-0.32, 0.04)], 0.055, 0.035, 0.03)
    b.eye(-0.27, -0.53, 0.022), b.line([(-0.46, -0.44), (-0.46, -0.41)], 0.03)


def _ape(b: Beast, colour, face, tail=False) -> None:
    b.part(tuple(int(v * 0.8) for v in colour), None, 0.03), b.limb([(0.10, -0.10), (0.34, 0.30), (0.26, 0.86)], 0.12, 0.10, 0.08)
    b.part(colour, None, 0.05)
    if tail:
        b.limb([(0.36, 0.60), (0.70, 0.62), (0.86, 0.26), (0.68, 0.04), (0.60, 0.22)], 0.05, 0.05, 0.045, 0.04, 0.03)
    b.limb([(0.18, 0.58), (0.08, 0.20), (-0.08, -0.10)], 0.30, 0.27, 0.25)
    b.limb([(0.20, 0.62), (-0.08, 0.58), (-0.02, 0.88), (-0.18, 0.92)], 0.20, 0.13, 0.085, 0.06)
    b.limb([(-0.14, -0.12), (-0.38, 0.28), (-0.44, 0.86), (-0.54, 0.90)], 0.17, 0.12, 0.085, 0.07)
    b.mark([(0.10, 0.36), (-0.10, 0.44), (-0.16, 0.60)], 0.02, 0.01), b.mark([(-0.10, 0.06), (-0.22, 0.28)], 0.02, 0.01)
    b.part(colour, None, 0.04), b.limb([(-0.22, -0.42), (-0.26, -0.36)], 0.22, 0.20)
    b.part(face), b.limb([(-0.32, -0.40), (-0.36, -0.27)], 0.12, 0.115)
    b.line([(-0.44, -0.46), (-0.26, -0.46)], 0.030, 0.022), b.eye(-0.39, -0.40, 0.018), b.eye(-0.29, -0.40, 0.018)
    b.line([(-0.39, -0.30), (-0.36, -0.30)], 0.02), b.line([(-0.43, -0.22), (-0.35, -0.20), (-0.29, -0.23)], 0.014)


# ----------------------------------------------------- birds and bats ----
def _bird(b: Beast, colour, belly=None, wing=None, beak="short", bill=(226, 190, 120), neck=0.0, legs=0.22, face=None, crest=False, owl=False, tail=0.42, head=0.15, plump=0.25,
          crown=None, bars=0, upright=0.0) -> None:
    """Perched and seen from the side: the breast at (0, 0)."""
    wing = wing or tuple(int(v * 0.86) for v in colour)
    lift = 0.30 + upright * 0.15
    top = (-0.20 - neck * 0.15, -lift - neck)
    foot = plump + legs
    for x in (0.02, 0.14):
        b.line([(x + 0.02, plump * 0.75), (x + 0.03, foot * 0.75), (x, foot)], 0.030, 0.022, bill if legs < 0.4 else SUMI)
        for t in (-0.10, -0.03, 0.07):
            b.line([(x, foot - 0.01), (x + t, foot + 0.02)], 0.022, 0.012, bill if legs < 0.4 else SUMI)
    b.part(tuple(int(v * 0.85) for v in wing)), b.limb([(0.30, 0.10 + upright * 0.15), (0.36 + tail * 0.6, 0.18 + upright * 0.35), (0.36 + tail, 0.22 + upright * 0.5)], 0.10, 0.065, 0.05)
    b.part(colour, belly or colour, 0.015)
    b.limb([(-0.04, -0.02), (0.18, 0.05 + upright * 0.10), (0.36, 0.12 + upright * 0.24)], plump, plump * 0.92, 0.08)
    if neck > 0.1:
        b.limb([(-0.08, -0.04), (-0.20, -0.16 - neck * 0.25), (-0.08 - neck * 0.1, -0.24 - neck * 0.55), top], plump * 0.6, 0.075, 0.055, head * 0.7)
    else:
        b.limb([(-0.04, -0.06), top], plump * 0.8, head)
    b.limb([top, (top[0] - 0.03, top[1])], head, head * 0.9)
    if bars:
        for k in range(bars):
            b.mark([(-0.24 + 0.03 * (k % 3), -0.16 + 0.10 * k), (-0.12 + 0.05 * k, -0.12 + 0.10 * k)], 0.022, 0.012, alpha=170)
    if crown is not None:
        b.mark([(top[0] + head, top[1] - head * 0.25), (top[0] - head * 0.2, top[1] - head * 0.75), (top[0] - head, top[1] - head * 0.2)], head * 0.75, head * 0.5, crown, 235)
    if face is not None:
        b.spot(top[0] - head * 0.35, top[1] + head * 0.1, head * 0.85, face, 245)
    b.part(wing)
    b.limb([(-0.02, -0.08), (0.20, 0.0 + upright * 0.1), (0.52, 0.14 + upright * 0.3)], 0.13, 0.15, 0.03)
    for k in range(4):
        b.mark([(0.06 + 0.06 * k, 0.12 - 0.055 * k), (0.30 + 0.05 * k, 0.16 - 0.03 * k + upright * 0.15), (0.50 + 0.03 * k, 0.17 - 0.01 * k + upright * 0.3)], 0.020, 0.010, alpha=190)
    x, y = top
    if owl:
        for s in (-0.58, 0.30):
            b.top.append(([(x + head * s, y - head * 0.05)], head * 0.44, head * 0.44, (252, 246, 232), 255))
            b.eye(x + head * s, y - head * 0.05, head * 0.20, OCHRE)
            b.line([(x + head * (s - 0.40), y - head * (0.42 if s > 0 else 0.62)), (x + head * (s + 0.40), y - head * (0.62 if s > 0 else 0.42))], 0.018, 0.012)
        b.line([(x - head * 0.15, y + head * 0.1), (x - head * 0.2, y + head * 0.5)], 0.05, 0.015)
        return
    reach = {"short": 0.14, "hook": 0.17, "long": 0.42, "strong": 0.21, "flat": 0.24, "parrot": 0.12}[beak]
    root = (x - head * 0.85, y + 0.01)
    if beak in ("hook", "parrot", "flat"):
        tip = [(root[0], root[1] - 0.02), (root[0] - reach * 0.75, root[1] - 0.01), (root[0] - reach, root[1] + (0.10 if beak != "flat" else 0.04))]
        b.line(tip, 0.11 if beak == "parrot" else 0.085, 0.02), b.line(tip[:2], 0.05, 0.03, bill)
    else:
        b.line([root, (root[0] - reach, root[1] + 0.03)], 0.075, 0.012), b.line([root, (root[0] - reach * 0.7, root[1] + 0.015)], 0.035, 0.012, bill)
    b.eye(x - head * 0.30, y - head * 0.12, 0.022, BONE if sum(colour) < 300 or crown else None)
    if beak == "hook":
        b.line([(x - head * 0.65, y - head * 0.35), (x + head * 0.1, y - head * 0.28)], 0.024, 0.012)
    if crest:
        for k in range(3):
            b.line([(x + head * 0.2, y - head * 0.8), (x + head * (1.2 + 0.5 * k), y - head * (1.5 - 0.55 * k))], 0.024, 0.008)


def _penguin(b: Beast) -> None:
    b.part((60, 62, 74), (60, 62, 74)), b.limb([(0.10, 0), (0.14, 0.30), (0.20, 0.66)], 0.25, 0.30, 0.18), b.limb([(0.02, -0.34), (0.06, -0.1)], 0.16, 0.2), b.limb([(0.30, 0.72), (0.44, 0.84)], 0.08, 0.02)
    b.part((250, 248, 240)), b.limb([(-0.05, 0.0), (-0.02, 0.32), (0.04, 0.62)], 0.14, 0.23, 0.14)
    b.part((60, 62, 74)), b.limb([(0.20, -0.04), (0.32, 0.26), (0.30, 0.54)], 0.07, 0.08, 0.03)
    b.line([(-0.11, -0.36), (-0.32, -0.31)], 0.06, 0.012), b.spot(0.30, 0, 0.001), b.eye(-0.04, -0.40, 0.020, (240, 224, 170))
    for x in (-0.02, 0.16):
        b.line([(x + 0.05, 0.86), (x - 0.08, 0.88)], 0.07, 0.03, (222, 178, 120))


def _bat(b: Beast, colour, lightning=False) -> None:
    wing = tuple(int(v * 0.9) for v in colour)
    for s in (1, -1):
        b.part(wing, None, 0.0, 0.03)
        tips = [(0.50, 0.42), (0.78, 0.34), (1.02, 0.16)]
        b.limb([(0.06 * s, 0.0), (0.40 * s, -0.26), (0.70 * s, -0.30), (1.04 * s, 0.10)], 0.07, 0.05, 0.05, 0.015)
        for x, y in tips:
            b.limb([(x * 0.72 * s, -0.14), (x * 0.95 * s, y * 0.5), (x * s, y)], 0.19, 0.13, 0.012)
        b.limb([(0.10 * s, 0.05), (0.34 * s, 0.12)], 0.14, 0.17)
        for x, y in tips:
            b.mark([(0.42 * s, -0.27), (x * 0.9 * s, y * 0.3), (x * s, y)], 0.024, 0.010)
    b.part(colour, None, 0.05)
    b.limb([(0, 0.0), (0, 0.28)], 0.17, 0.10), b.limb([(0, -0.20), (0, -0.16)], 0.15, 0.14)
    for s in (1, -1):
        b.limb([(0.08 * s, -0.28), (0.15 * s, -0.50)], 0.07, 0.012), b.eye(0.06 * s, -0.21, 0.020, OCHRE)
        b.line([(0.04 * s, -0.10), (0.04 * s, -0.04)], 0.026, 0.010, (250, 246, 236)), b.line([(0.05 * s, 0.36), (0.07 * s, 0.46)], 0.024, 0.012)
    b.line([(-0.07, -0.11), (0.07, -0.11)], 0.016)
    if lightning:
        for s in (1, -1):
            b.line([(0.62 * s, -0.62), (0.52 * s, -0.48), (0.66 * s, -0.46), (0.54 * s, -0.32)], 0.035, 0.012, (214, 180, 90))


# ------------------------------------------------------------- in water ----
def _fish(b: Beast, colour, belly=(248, 242, 228), long=1.0, deep=0.22, snout=0.0, shark=False, spots=0, whisker=False, tail=0.26, patch=None, spikes=0, tusk=False, fluke=False,
          blunt=0.0, stripes=0) -> None:
    """Swims to the left; the nose at (0, 0)."""
    far = tuple(int(v * 0.88) for v in colour)
    end = (long, 0.0)
    b.part(far)
    if fluke:
        b.limb([end, (long + 0.18, -0.08), (long + 0.30, -0.24)], 0.05, 0.08, 0.015), b.limb([end, (long + 0.20, 0.0), (long + 0.36, 0.04)], 0.05, 0.07, 0.015)
    else:
        b.limb([end, (long + tail * 0.6, -tail * 0.55), (long + tail, -tail * (1.35 if shark else 1.0))], 0.05, 0.075, 0.015), b.limb([end, (long + tail * 0.6, tail * 0.45), (long + tail * 0.85, tail * 0.85)], 0.05, 0.07, 0.015)
    if shark or fluke:
        b.limb([(long * 0.46, -deep * 0.8), (long * 0.56, -deep * 1.9)], 0.11, 0.015) if not tusk else None
        b.limb([(long * 0.36, deep * 0.5), (long * 0.50, deep * 1.9)], 0.09, 0.015)
    else:
        b.limb([(long * 0.35, -deep * 0.8), (long * 0.52, -deep * 1.45), (long * 0.66, -deep * 1.05)], 0.06, 0.06, 0.02), b.limb([(long * 0.62, deep * 0.6), (long * 0.72, deep * 1.3)], 0.055, 0.015)
    b.part(colour, belly)
    if snout:
        b.limb([(-snout, 0.02), (0.10, 0.0)], 0.025, 0.07)
    b.limb([(0.02 + blunt * 0.2, 0.0), (long * 0.20, -0.01), (long * 0.45, -0.02), (long * 0.75, -0.01), end], 0.06 + blunt, max(deep * 0.86, blunt + 0.05), deep, deep * 0.55, 0.05)
    if patch is not None:
        b.spot(long * 0.24, -deep * 0.35, deep * 0.24, patch, 250), b.spot(long * 0.28, -deep * 0.38, deep * 0.24, patch, 250), b.mark([(0.10, deep * 0.75), (long * 0.6, deep * 0.75)], deep * 0.7, deep * 0.4, patch, 235)
    for _ in range(spots):
        t = b.rng.uniform(0.25, 0.85)
        b.spot(long * t, b.rng.uniform(-0.75, 0.25) * deep, b.rng.uniform(0.012, 0.022), alpha=170)
    for k in range(stripes):
        b.mark([(long * (0.35 + 0.1 * k), -deep), (long * (0.33 + 0.1 * k), -deep * 0.1)], 0.030, 0.012, alpha=170)
    if not fluke and not shark:                             # scales
        for k in range(9):
            x, y = long * (0.34 + 0.055 * (k % 6)), (-0.35 + 0.4 * (k // 3 % 3)) * deep
            b.mark([(x, y - 0.03), (x + 0.03, y), (x, y + 0.03)], 0.010, 0.008, alpha=130)
    gill = long * (0.26 if not blunt else 0.36)
    for k in range(3 if shark else 1):
        if not fluke:
            b.mark([(gill + 0.035 * k, -deep * 0.45), (gill + 0.03 + 0.035 * k, 0.0), (gill + 0.035 * k, deep * 0.45)], 0.020, 0.010)
    for k in range(spikes):
        x = long * (0.22 + 0.6 * k / spikes)
        b.line([(x, -deep * 0.92 + abs(k - spikes / 3) * 0.012), (x + 0.05, -deep * 1.15 + abs(k - spikes / 3) * 0.014)], 0.040, 0.010)
    if not (shark or fluke):
        b.part(far), b.limb([(long * 0.34, deep * 0.25), (long * 0.48, deep * 0.62)], 0.05, 0.02)
    b.eye(long * 0.13 + blunt * 0.5, -0.03 if not blunt else 0.05, 0.020, BONE)
    b.line([(-snout, 0.045), (0.07, 0.055)] if snout else [(-0.01, 0.05), (long * 0.08, 0.055 + blunt * 0.6), (long * 0.15 + blunt * 0.4, 0.085 + blunt * 0.5)], 0.016, 0.010)
    if shark:
        for k in range(4):
            b.line([(0.03 + 0.03 * k, 0.055 + 0.006 * k), (0.035 + 0.03 * k, 0.085 + 0.006 * k)], 0.018, 0.006, (252, 250, 244))
    if whisker:
        b.line([(0.02, 0.06), (-0.03, 0.12)], 0.014, 0.008), b.line([(0.05, 0.08), (0.03, 0.16)], 0.014, 0.008)
    if tusk:
        b.line([(0.03, -0.02), (-0.55, -0.14)], 0.045, 0.010, (240, 232, 214)), b.line([(0.03, 0.005), (-0.55, -0.135)], 0.013, 0.010)


def _seal(b: Beast, colour, belly, tusks=False, legs=False) -> None:
    b.part(tuple(int(v * 0.85) for v in colour)), b.limb([(1.02, 0.34), (1.22, 0.22), (1.34, 0.12)], 0.08, 0.07, 0.03), b.limb([(0.30, 0.20), (0.42, 0.44)], 0.08, 0.04)
    b.part(colour, belly, 0.0 if not tusks else 0.02)
    b.limb([(-0.10, -0.42), (0.02, -0.14), (0.24, 0.12), (0.64, 0.24), (1.04, 0.34)], 0.15, 0.20, 0.27, 0.22, 0.08), b.limb([(1.02, 0.34), (1.26, 0.36), (1.40, 0.34)], 0.07, 0.07, 0.03)
    b.limb([(-0.10, -0.42), (-0.24, -0.38)], 0.15, 0.10)
    b.part(tuple(int(v * 0.92) for v in colour)), b.limb([(0.14, 0.18), (0.04, 0.40), (-0.12, 0.46)], 0.09, 0.07, 0.03)
    b.eye(-0.17, -0.47, 0.026), b.top.append(([(-0.33, -0.42)], 0.028, 0.028, SUMI, 245))
    for k in (-1, 0, 1):
        b.line([(-0.28, -0.36), (-0.12, -0.33 + 0.05 * k)], 0.008, 0.005, alpha=180)
    if tusks:
        for x in (-0.31, -0.22):
            b.line([(x, -0.32), (x - 0.02, -0.02)], 0.060, 0.020), b.line([(x, -0.31), (x - 0.018, -0.04)], 0.034, 0.012, (250, 246, 234))


def _squid(b: Beast, colour) -> None:
    b.part(colour, (246, 226, 220), 0.0, 0.03)
    for k in range(7):
        a = -0.75 + 0.25 * k
        b.limb([(a * 0.16, 0.24), (a * 0.55, 0.52), (a * 0.75 + 0.10 * math.sin(k * 2.1), 0.80), (a * 1.0, 1.02 - abs(a) * 0.2)], 0.075, 0.055, 0.04, 0.012)
    b.limb([(-0.02, -0.55), (-0.24, -0.62)], 0.12, 0.015), b.limb([(0.02, -0.55), (0.24, -0.62)], 0.12, 0.015)
    b.limb([(0, -0.78), (0, -0.40), (0, 0.02), (0, 0.22)], 0.03, 0.17, 0.21, 0.15)
    for _ in range(12):
        b.spot(b.rng.uniform(-0.16, 0.16), b.rng.uniform(-0.6, 0.05), 0.016, alpha=110)
    for s in (-0.10, 0.10):
        b.eye(s, 0.16, 0.034, (246, 236, 200))


# ------------------------------------------- scales, shells and slime ----
def _snake(b: Beast, colour, belly=(240, 230, 200), pattern=None, rattle=False, thick=0.10) -> None:
    b.part(colour, belly, 0.0, 0.01)
    b.limb([(0.10, 0.40), (0.52, 0.36), (0.80, 0.52), (0.46, 0.66), (0.0, 0.62), (-0.34, 0.72)], thick * 0.9, thick, thick, thick * 1.05, thick, thick * 0.8)
    for k in range(9):
        if pattern:
            b.spot(-0.20 + 0.115 * k, 0.62 + 0.05 * math.sin(k), thick * 0.42, pattern, 210)
    b.part(colour, belly, 0.0, 0.01)
    b.limb([(0.98, 0.80), (0.62, 0.84), (0.20, 0.80), (0.02, 0.52), (0.24, 0.24), (0.14, -0.06), (-0.12, -0.18)] if not rattle else
           [(0.96, 0.62), (0.90, 0.86), (0.50, 0.88), (0.06, 0.78), (0.0, 0.48), (0.22, 0.22), (0.12, -0.06), (-0.12, -0.18)], 0.02, thick * 0.7, thick, thick, thick * 0.9, thick * 0.8, thick * 0.75)
    b.limb([(-0.10, -0.18), (-0.24, -0.15), (-0.36, -0.10)], thick * 0.95, thick * 0.95, thick * 0.45)
    if pattern:
        for x, y in ((0.62, 0.86), (0.44, 0.85), (0.26, 0.81), (0.10, 0.70), (0.04, 0.54), (0.12, 0.38), (0.22, 0.24), (0.20, 0.08)):
            b.spot(x, y, thick * 0.45, pattern, 215)
    for k in range(6):
        b.mark([(-0.06 + 0.05 * k, 0.16 + 0.07 * k), (0.10 + 0.03 * k, 0.20 + 0.06 * k)], 0.010, 0.008, alpha=110)
    if rattle:
        for k in range(4):
            b.line([(0.92 + 0.012 * k, 0.60 - 0.055 * k), (1.00 + 0.012 * k, 0.60 - 0.055 * k)], 0.060 - 0.008 * k, 0.045 - 0.006 * k, OCHRE if k % 2 else SUMI)
    b.eye(-0.22, -0.20, 0.020, OCHRE), b.line([(-0.39, -0.08), (-0.52, -0.05), (-0.60, -0.10)], 0.016, 0.008, (176, 92, 92)), b.line([(-0.52, -0.05), (-0.60, -0.01)], 0.012, 0.008, (176, 92, 92))
    b.line([(-0.37, -0.09), (-0.20, -0.09)], 0.013, 0.008)


def _lizard(b: Beast, colour, belly=(238, 230, 204), jaw=0.42, spikes=7, thick=0.17, bands=0, gills=False, teeth=True) -> None:
    far = tuple(int(v * 0.8) for v in colour)
    leg = lambda x, d, lean: b.limb([(x, 0.02), (x + d, 0.12), (x + d + lean, 0.27), (x + d + lean - 0.09, 0.29)], 0.10, 0.075, 0.045, 0.03)
    b.part(far), leg(0.02, -0.10, 0.02), leg(0.70, -0.10, 0.04)
    b.part(colour, belly, 0.0)
    b.limb([(0, 0), (0.36, -0.02), (0.72, 0.0), (1.08, 0.12), (1.36, 0.20), (1.52, 0.04), (1.40, -0.10)], thick * 0.85, thick * 1.05, thick * 0.85, thick * 0.5, thick * 0.28, 0.012)
    b.limb([(0.0, -0.02), (-0.22, -0.06)], thick * 0.8, thick * 0.72), b.limb([(-0.20, -0.08), (-0.22 - jaw * 0.6, -0.05), (-0.22 - jaw, -0.04)], thick * 0.62, thick * 0.34, thick * 0.32)
    if teeth:
        b.limb([(-0.20, 0.02), (-0.20 - jaw * 0.86, 0.11)], thick * 0.42, thick * 0.17)
    leg(0.12, -0.02, -0.04), leg(0.82, 0.02, 0.02)
    for k in range(bands):
        b.mark([(-0.05 + 0.24 * k, -0.22), (-0.09 + 0.24 * k, 0.04)], 0.075, 0.03)
    for k in range(spikes):
        x = 0.02 + 0.95 * k / max(1, spikes)
        y = -thick * (1.02 if x < 0.75 else 1.02 - (x - 0.75) * 0.9) + (0 if x < 0.7 else (x - 0.7) * 0.22)
        b.line([(x, y + 0.02), (x + 0.045, y - 0.055)], 0.050, 0.010)
    b.eye(-0.24, -0.15, 0.022, OCHRE)
    if teeth:
        for k in range(6):
            x = -0.26 - (jaw - 0.06) * k / 6
            b.line([(x, 0.015), (x - 0.008, 0.055)], 0.020, 0.006, (252, 250, 240))
    b.top.append(([(-0.22 - jaw * 1.02, -0.08)], 0.014, 0.014, SUMI, 230))
    if gills:
        for k in (-1, 0, 1):
            b.line([(-0.06, -0.10), (0.04 + 0.03 * k, -0.26 - 0.02 * k), (0.12 * k + 0.06, -0.34)], 0.030, 0.012, (206, 150, 150))


def _turtle(b: Beast, shell, skin, flippers=False, beak=False) -> None:
    far = tuple(int(v * 0.8) for v in skin)
    if flippers:
        b.part(far), b.limb([(-0.20, 0.06), (-0.40, 0.34), (-0.34, 0.56)], 0.10, 0.09, 0.03), b.limb([(0.50, 0.10), (0.74, 0.28)], 0.08, 0.03)
    else:
        b.part(far), b.limb([(-0.20, 0.10), (-0.24, 0.38)], 0.11, 0.085), b.limb([(0.42, 0.10), (0.40, 0.38)], 0.11, 0.085)
    b.part(skin)
    b.limb([(-0.30, 0.10), (-0.52, 0.0), (-0.66, -0.06)], 0.10, 0.095, 0.12), b.limb([(0.52, 0.16), (0.76, 0.26)], 0.07, 0.015)
    if flippers:
        b.limb([(-0.18, 0.12), (-0.10, 0.42), (0.10, 0.62)], 0.11, 0.10, 0.03)
    else:
        b.limb([(-0.08, 0.14), (-0.10, 0.40)], 0.12, 0.10), b.limb([(0.36, 0.14), (0.40, 0.40)], 0.12, 0.10)
    b.part(shell, None, 0.0, 0.10)
    b.limb([(-0.32, 0.10), (-0.14, -0.10), (0.12, -0.16), (0.36, -0.08), (0.54, 0.12)], 0.07, 0.20, 0.24, 0.20, 0.07), b.limb([(-0.32, 0.12), (0.54, 0.14)], 0.075, 0.075)
    b.mark([(-0.36, 0.06), (0.10, 0.02), (0.58, 0.08)], 0.026, 0.020)
    for x in (-0.12, 0.12, 0.36):
        b.mark([(x - 0.08, -0.02), (x - 0.10, -0.20), (x, -0.30), (x + 0.10, -0.20), (x + 0.08, -0.02)], 0.018, 0.014, alpha=190)
    b.eye(-0.70, -0.09, 0.022, BONE), b.line([(-0.79, -0.02), (-0.64, 0.01)], 0.016, 0.010)
    if beak:
        b.line([(-0.76, -0.06), (-0.82, 0.02)], 0.05, 0.012)
        for x in (-0.12, 0.12, 0.36):
            b.line([(x, -0.36), (x + 0.04, -0.44)], 0.06, 0.012)


def _toad(b: Beast, colour, belly) -> None:
    b.part(tuple(int(v * 0.8) for v in colour)), b.limb([(-0.16, 0.24), (-0.34, 0.48), (-0.46, 0.52)], 0.09, 0.06, 0.03)
    b.part(colour, belly, 0.0)
    b.limb([(-0.22, -0.02), (0.06, 0.08), (0.34, 0.28)], 0.26, 0.31, 0.20), b.limb([(-0.30, -0.26), (-0.28, -0.24)], 0.095, 0.10), b.limb([(-0.04, -0.27), (-0.04, -0.24)], 0.085, 0.09)
    b.limb([(-0.06, 0.24), (-0.14, 0.48), (-0.28, 0.53)], 0.10, 0.065, 0.035)
    b.part(colour, belly, 0.0), b.limb([(0.40, 0.30), (0.14, 0.34), (0.44, 0.50), (0.16, 0.54), (0.06, 0.54)], 0.16, 0.13, 0.075, 0.05, 0.03)
    b.layers[1]["marks"] += [([(b.rng.uniform(-0.1, 0.4), b.rng.uniform(-0.18, 0.12))], r, r, SUMI, 130) for r in (0.02, 0.03, 0.022, 0.026, 0.018, 0.03, 0.02)]
    b.line([(-0.47, 0.02), (-0.24, 0.09), (0.02, 0.0)], 0.022, 0.012)
    for x in (-0.31, -0.05):
        b.eye(x, -0.28, 0.034, (226, 196, 120)), b.line([(x - 0.02, -0.28), (x + 0.02, -0.28)], 0.02)


def _slime(b: Beast, colour, bubbles=True) -> None:
    b.part(colour, None, 0.02)
    b.limb([(-0.56, 0.50), (-0.20, 0.44), (0.24, 0.46), (0.60, 0.52)], 0.07, 0.13, 0.14, 0.06), b.limb([(-0.04, 0.06), (0.02, 0.34)], 0.27, 0.36)
    b.limb([(-0.40, 0.20), (-0.36, 0.44)], 0.09, 0.14), b.limb([(0.40, 0.08), (0.38, 0.40)], 0.07, 0.14)
    b.mark([(-0.20, -0.06), (-0.12, -0.13), (0.0, -0.15)], 0.05, 0.02, (255, 255, 255), 235)
    for x, y, r in ((0.14, 0.30, 0.06), (-0.20, 0.38, 0.04), (0.24, 0.10, 0.035), (0.0, 0.46, 0.03)) if bubbles else ():
        b.mark([(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, 6.3, 9)], 0.014, 0.012, alpha=170)
    for x in (-0.15, 0.07):
        b.eye(x, 0.10, 0.034, (250, 246, 232))
    b.line([(-0.24, 0.00), (-0.09, 0.05)], 0.030, 0.018), b.line([(0.14, 0.00), (0.01, 0.05)], 0.030, 0.018)
    b.line([(-0.16, 0.25), (-0.09, 0.22), (-0.03, 0.25), (0.03, 0.22), (0.10, 0.25)], 0.024, 0.014)


# ------------------------------------------------ those with many legs ----
def _spider(b: Beast, colour, mark=None, mite=False) -> None:
    for s in (1, -1):
        for k, (kx, ky, fx, fy) in enumerate(((0.40, -0.36, 0.62, 0.10), (0.52, -0.30, 0.86, 0.26), (0.48, -0.16, 0.80, 0.50), (0.34, 0.02, 0.50, 0.62))):
            q = 0.6 if mite else 1
            b.line([(0.08 * s, 0.10), (kx * s * q, ky * q + 0.10 * (1 - q)), (kx * s * q, ky * q + 0.01), (fx * s * q, fy)], 0.052, 0.016)
    b.under, b.top = b.top, []
    b.part(colour, None, 0.05), b.limb([(0, -0.24), (0, -0.10)], 0.27, 0.25)
    if mark is not None:
        b.mark([(-0.08, -0.36), (0.08, -0.36), (-0.08, -0.10), (0.08, -0.10), (-0.08, -0.36)], 0.055, 0.05, mark, 235)
    else:
        b.mark([(-0.12, -0.34), (0, -0.28), (0.12, -0.34)], 0.03, 0.02), b.mark([(-0.14, -0.20), (0, -0.14), (0.14, -0.20)], 0.03, 0.02)
    b.part(colour, None, 0.02), b.limb([(0, 0.14), (0, 0.22)], 0.16, 0.13)
    for s in (1, -1):
        b.line([(0.05 * s, 0.32), (0.07 * s, 0.42), (0.02 * s, 0.47)], 0.045, 0.012)
        b.eye(0.05 * s, 0.25, 0.020, BONE), b.eye(0.10 * s, 0.19, 0.013, BONE)


def _beetle(b: Beast, colour, horn=False, legs=3, jaws=True, glow=None) -> None:
    under = []
    for s in (1, -1):
        for k in range(legs):
            y = -0.08 + 0.22 * k
            under.append(([(0.14 * s, y), (0.44 * s, y - 0.08 + 0.05 * k), (0.56 * s, y + 0.12 + 0.05 * k)], 0.055, 0.018, SUMI, 240))
    b.under = under
    b.part(colour, None, 0.0), b.limb([(0, -0.46), (0, -0.40)], 0.13, 0.15), b.limb([(0, -0.24), (0, -0.20)], 0.22, 0.24)
    b.part(colour, None, 0.0), b.limb([(0, 0.06), (0, 0.30)], 0.31, 0.27)
    b.mark([(0, -0.25), (0.005, 0.56)], 0.026, 0.020)
    for s in (1, -1):
        b.mark([(0.12 * s, -0.10), (0.15 * s, 0.20), (0.09 * s, 0.46)], 0.014, 0.010, alpha=150)
        if glow is not None:
            b.spot(0.15 * s, 0.10, 0.055, glow, 240), b.spot(0.13 * s, 0.30, 0.045, glow, 240)
        if jaws:
            b.line([(0.07 * s, -0.55), (0.17 * s, -0.68), (0.05 * s, -0.80)], 0.050, 0.014)
        b.line([(0.09 * s, -0.54), (0.26 * s, -0.66), (0.36 * s, -0.62)], 0.018, 0.012), b.eye(0.09 * s, -0.48, 0.020, BONE)
    if horn:
        b.line([(0, -0.50), (0.01, -0.72), (-0.05, -0.92)], 0.080, 0.016)


def _scorpion(b: Beast, colour) -> None:
    under = []
    for k in range(4):
        x = -0.12 + 0.17 * k
        under += [([(x, 0.10), (x - 0.10, 0.02), (x - 0.12 + 0.05 * k, 0.40)], 0.05, 0.016, SUMI, 240)]
    b.under = under
    b.part(tuple(int(v * 0.85) for v in colour)), b.limb([(-0.24, 0.06), (-0.52, -0.10), (-0.66, -0.02)], 0.055, 0.05, 0.05), b.limb([(-0.68, -0.04), (-0.88, -0.08)], 0.10, 0.02)
    b.part(colour, (246, 226, 190), 0.0, 0.02)
    b.limb([(-0.24, 0.12), (0.10, 0.10), (0.46, 0.12)], 0.12, 0.16, 0.10)
    for x, y, r in ((0.58, 0.06, 0.085), (0.72, -0.08, 0.08), (0.78, -0.26, 0.075), (0.72, -0.43, 0.07), (0.58, -0.54, 0.065)):
        b.limb([(x, y), (x + 0.01, y - 0.01)], r, r)
    b.limb([(0.44, -0.58), (0.40, -0.57)], 0.085, 0.07)
    for x in (-0.06, 0.08, 0.22, 0.36):
        b.mark([(x, -0.08), (x + 0.03, 0.10), (x, 0.28)], 0.020, 0.014, alpha=190)
    b.part(colour, None, 0.0, 0.02), b.limb([(-0.28, 0.16), (-0.54, 0.24), (-0.74, 0.12)], 0.06, 0.055, 0.055), b.limb([(-0.78, 0.08), (-0.86, 0.02)], 0.12, 0.10)
    b.limb([(-0.84, 0.0), (-1.02, -0.08), (-1.12, 0.02)], 0.07, 0.05, 0.012), b.limb([(-0.88, 0.10), (-1.04, 0.10)], 0.05, 0.012)
    b.line([(0.38, -0.56), (0.24, -0.54), (0.18, -0.40)], 0.065, 0.012), b.eye(-0.30, 0.04, 0.018, BONE)


# -------------------------------------------------------- animal people ----
def _folk(b: Beast, colour, cloth=(120, 132, 156), ears="point", snout=0.16, nose=0.075, skull=0.155, big=1.0, tail=None, extra=None, mane=None, stripes=0) -> None:
    """An animal that walks upright, in a belted coat and with a spear."""
    dark = tuple(int(v * 0.8) for v in colour)
    b.under = [([(-0.42, -0.72), (-0.40, 0.98)], 0.040, 0.034, SUMI, 240), ([(-0.42, -0.72), (-0.425, -0.90)], 0.090, 0.014, SUMI, 240)]
    if tail:
        b.part(colour, None, 0.02), b.limb([(0.12, 0.42), (0.38, 0.62), (0.56, 0.50)], *tail)
    if extra == "sting":
        b.part(colour, None, 0.0, 0.01)
        for x, y, r in ((0.30, 0.50, 0.08), (0.46, 0.38, 0.075), (0.54, 0.20, 0.07), (0.52, 0.02, 0.065), (0.42, -0.12, 0.06)):
            b.limb([(x, y), (x, y - 0.01)], r, r)
        b.line([(0.40, -0.16), (0.30, -0.22), (0.22, -0.14)], 0.060, 0.012)
    if extra == "wings":
        b.part(dark), b.limb([(0.12, -0.12), (0.40, -0.10), (0.46, 0.34), (0.40, 0.66)], 0.08, 0.13, 0.11, 0.02)
        for k in range(3):
            b.mark([(0.32 + 0.06 * k, 0.0), (0.34 + 0.05 * k, 0.56 - 0.08 * k)], 0.020, 0.012)
    b.part(dark)
    b.limb([(0.10, 0.48), (0.13, 0.74), (0.12, 0.93)], 0.12 * big, 0.085 * big, 0.065 * big), b.limb([(-0.07, 0.48), (-0.10, 0.74), (-0.10, 0.93)], 0.12 * big, 0.085 * big, 0.065 * big)
    b.limb([(0.12, 0.95), (0.02, 0.96)], 0.055, 0.04), b.limb([(-0.10, 0.95), (-0.21, 0.96)], 0.055, 0.04)
    b.part(cloth, None, 0.0)                                # the coat, wider below
    b.limb([(0.02, -0.08), (0.02, 0.22), (0.03, 0.58)], 0.20 * big, 0.19 * big, 0.235 * big), b.limb([(-0.14, 0.62), (0.20, 0.62)], 0.13, 0.13)
    b.mark([(-0.16, -0.22), (0.0, 0.02), (0.10, 0.18)], 0.026, 0.016), b.mark([(0.18, -0.24), (0.02, 0.0)], 0.026, 0.016)
    b.mark([(-0.24, 0.22), (0.26, 0.22)], 0.105, 0.095, (74, 66, 72), 240), b.mark([(0.02, 0.28), (-0.02, 0.76)], 0.022, 0.012), b.mark([(0.14, 0.34), (0.18, 0.72)], 0.014, 0.008, alpha=150)
    b.part(cloth, None, 0.0), b.limb([(-0.14 * big, -0.14), (-0.27, 0.06), (-0.36, 0.08)], 0.105 * big, 0.095, 0.085)
    b.part(colour), b.limb([(-0.40, 0.08), (-0.42, 0.06)], 0.065, 0.06)
    b.part(cloth, None, 0.0), b.limb([(0.18 * big, -0.14), (0.30 * big, 0.10), (0.24 * big, 0.28)], 0.105 * big, 0.095, 0.085)
    b.part(colour), b.limb([(0.21 * big, 0.34), (0.20 * big, 0.37)], 0.06, 0.055)
    x, y = -0.02, -0.46
    if mane is not None:
        b.part(mane, None, 0.10), b.limb([(x + 0.06, y - 0.02), (x + 0.06, y + 0.10)], skull * 1.5, skull * 1.35)
    b.part(colour, None, 0.02 if ears != "none" else 0.0)
    b.limb([(0.02, -0.24), (x, y)], 0.11, skull), b.limb([(x, y), (x - 0.10 - snout, y + 0.06)], skull * 0.9, nose)
    if ears == "point":
        b.limb([(x + 0.09, y - 0.10), (x + 0.13, y - 0.30)], 0.065, 0.012), b.limb([(x - 0.05, y - 0.11), (x - 0.04, y - 0.28)], 0.055, 0.012)
    elif ears == "round":
        b.limb([(x + 0.10, y - 0.14), (x + 0.12, y - 0.18)], 0.065, 0.055), b.limb([(x - 0.08, y - 0.15), (x - 0.08, y - 0.18)], 0.05, 0.045)
    elif ears == "long":
        b.limb([(x + 0.05, y - 0.10), (x + 0.12, y - 0.34), (x + 0.20, y - 0.54)], 0.05, 0.065, 0.02), b.limb([(x - 0.03, y - 0.12), (x + 0.0, y - 0.36), (x + 0.04, y - 0.56)], 0.045, 0.055, 0.02)
    tip = (x - 0.10 - snout, y + 0.06)
    for k in range(stripes):
        b.mark([(x + 0.08 - 0.06 * k, y - skull), (x + 0.06 - 0.05 * k, y - skull * 0.35)], 0.026, 0.012)
    if extra == "trunk":
        b.limb([tip, (tip[0] - 0.06, y + 0.24), (tip[0] - 0.02, y + 0.42), (tip[0] - 0.12, y + 0.48)], 0.08, 0.055, 0.045, 0.035)
        b.part(dark), b.limb([(x + 0.12, y - 0.08), (x + 0.22, y + 0.02), (x + 0.16, y + 0.18)], 0.10, 0.13, 0.04)
        b.line([(x - 0.14, y + 0.12), (x - 0.24, y + 0.26), (x - 0.38, y + 0.24)], 0.050, 0.016), b.line([(x - 0.14, y + 0.115), (x - 0.24, y + 0.25), (x - 0.36, y + 0.235)], 0.026, 0.010, (250, 246, 234))
    elif extra == "tusks":
        for q in (0.0, 0.08):
            b.line([(tip[0] + q, y + 0.10), (tip[0] + q - 0.01, y + 0.32)], 0.050, 0.018), b.line([(tip[0] + q, y + 0.10), (tip[0] + q - 0.01, y + 0.30)], 0.026, 0.010, (250, 246, 234))
    elif extra == "wings":
        b.line([(x - 0.12, y + 0.02), (x - 0.26, y + 0.02), (x - 0.32, y + 0.12)], 0.095, 0.018), b.line([(x - 0.12, y + 0.02), (x - 0.24, y + 0.02)], 0.045, 0.025, (226, 190, 120))
    if extra not in ("trunk", "wings", "sting"):
        b.top.append(([(tip[0] - nose * 0.7, tip[1] - nose * 0.4)], nose * 0.34, nose * 0.34, SUMI, 245)), b.line([(tip[0] - nose * 0.7, tip[1] + nose * 0.4), (x - 0.06, y + 0.11)], 0.018, 0.010)
    if extra == "teeth":
        for k in range(4):
            q = 0.2 + 0.2 * k
            b.line([(tip[0] + (x - tip[0]) * q, tip[1] + nose * 0.35), (tip[0] + (x - tip[0]) * q, tip[1] + nose * 0.35 + 0.045)], 0.022, 0.008, (252, 250, 240))
    b.eye(x - 0.08, y - 0.03, 0.022, BONE if sum(colour) < 360 else None), b.line([(x - 0.14, y - 0.075), (x - 0.02, y - 0.085)], 0.022, 0.014)


# --------------------------------------------------------- who is built how ----
_DOE = dict(leg=0.86, thick=0.052, deep=0.23, loin=0.21, neck=(-0.30, -0.50), throat=0.095, skull=0.12, nose=(-0.21, 0.09), snout=0.055, ears="side", tail="stub", hoof=True, fur=0.015)
_OX = dict(long=1.15, deep=0.40, loin=0.32, leg=0.58, thick=0.085, neck=(-0.44, -0.02), throat=0.24, skull=0.19, nose=(-0.20, 0.16), snout=0.11, ears="side", tail="tuft", horns="bull", hoof=True, fur=0.06)
_HORSE = dict(long=1.1, leg=0.92, thick=0.065, deep=0.28, loin=0.27, neck=(-0.40, -0.52), throat=0.13, skull=0.13, nose=(-0.24, 0.17), snout=0.075, ears="tall", tail="horse", hoof=True, fur=0.01)
_HOG = dict(deep=0.32, loin=0.28, leg=0.50, thick=0.075, neck=(-0.34, 0.02), throat=0.24, skull=0.20, nose=(-0.32, 0.14), snout=0.085, ears="point", tail="tuft", hoof=True, fur=0.06, tusks=True)
_RODENT = dict(long=0.62, deep=0.27, loin=0.32, leg=0.30, thick=0.065, neck=(-0.26, -0.14), throat=0.20, skull=0.17, nose=(-0.17, 0.07), snout=0.075, ears="round", tail="stub", fur=0.03, whiskers=True)
_LOW = dict(long=1.0, deep=0.26, loin=0.28, leg=0.34, thick=0.085, neck=(-0.34, -0.02), throat=0.18, skull=0.16, nose=(-0.22, 0.07), snout=0.07, ears="round", tail="brush", fur=0.05)
_WOLF = dict(leg=0.72, thick=0.075, deep=0.27, loin=0.21, neck=(-0.34, -0.26), skull=0.16, nose=(-0.30, 0.09), snout=0.070, fur=0.045)
_HARE = dict(long=0.58, deep=0.21, loin=0.30, leg=0.34, thick=0.060, neck=(-0.20, -0.30), throat=0.13, skull=0.15, nose=(-0.13, 0.06), snout=0.075, ears="long", tail="stub", slope=-0.02, fur=0.02, whiskers=True)

KINDS: dict[str, tuple] = {
    "hare": (_four, (176, 142, 106), (244, 236, 222), _HARE), "deer": (_four, (190, 136, 88), (244, 232, 214), {**_DOE, "horns": "stag"}),
    "elk": (_four, (160, 116, 82), (214, 190, 158), {**_DOE, "deep": 0.29, "loin": 0.25, "horns": "stag", "mane": (108, 78, 58)}), "reindeer": (_four, (158, 142, 126), (242, 236, 226), {**_DOE, "deep": 0.27, "horns": "stag", "fur": 0.04}),
    "gazelle": (_four, (212, 164, 104), (250, 242, 226), {**_DOE, "thick": 0.042, "horns": "prong", "deep": 0.20, "loin": 0.18}),
    "moose": (_four, (104, 78, 62), (150, 122, 98), {**_DOE, "deep": 0.33, "loin": 0.26, "horns": "moose", "hump": 0.10, "nose": (-0.30, 0.18), "snout": 0.095, "neck": (-0.40, -0.26), "skull": 0.14, "throat": 0.16}),
    "ibex": (_four, (164, 136, 108), (226, 210, 184), {**_DOE, "leg": 0.66, "thick": 0.06, "horns": "sabre", "neck": (-0.32, -0.34)}), "mountain_goat": (_four, (240, 236, 224), None, {**_DOE, "leg": 0.56, "thick": 0.075, "deep": 0.31, "loin": 0.27, "horns": "prong", "neck": (-0.34, -0.26), "throat": 0.17, "fur": 0.07}),
    "red_squirrel": (_four, (196, 116, 72), (248, 236, 218), {**_RODENT, "tail": "bush", "deep": 0.20, "loin": 0.24, "neck": (-0.22, -0.24), "ears": "point", "skull": 0.14}),
    "fox": (_four, (206, 124, 70), (250, 242, 230), {**_WOLF, "leg": 0.54, "thick": 0.06, "deep": 0.22, "loin": 0.19, "nose": (-0.29, 0.10), "snout": 0.05, "tail": "ring", "socks": (60, 50, 52), "tip": (252, 248, 240)}),
    "arctic_fox": (_four, (240, 240, 240), None, {**_WOLF, "leg": 0.48, "thick": 0.065, "deep": 0.25, "loin": 0.23, "nose": (-0.23, 0.08), "snout": 0.05, "tail": "brush", "fur": 0.06}),
    "raccoon": (_four, (150, 146, 144), (222, 216, 206), {**_LOW, "leg": 0.40, "tail": "ring", "mask": (52, 48, 56), "ears": "point"}), "groundhog": (_four, (160, 128, 96), (206, 176, 138), {**_RODENT, "tail": "brush"}),
    "marmot": (_four, (178, 146, 106), (222, 196, 156), {**_RODENT, "tail": "brush"}), "beaver": (_four, (128, 90, 64), None, {**_RODENT, "tail": "flat", "loin": 0.34}), "capybara": (_four, (172, 132, 92), None, {**_RODENT, "long": 0.9, "deep": 0.32, "loin": 0.34, "leg": 0.36, "skull": 0.19, "nose": (-0.22, 0.05), "snout": 0.13, "tail": "none"}),
    "badger": (_four, (140, 138, 140), (70, 66, 70), {**_LOW, "mask": (48, 46, 52)}), "honey_badger": (_four, (216, 214, 208), (58, 54, 58), {**_LOW, "teeth": True}), "wolverine": (_four, (100, 76, 60), (150, 116, 84), {**_LOW, "leg": 0.42, "deep": 0.30, "tail": "ring", "teeth": True}),
    "wild_boar": (_four, (116, 92, 78), (150, 122, 100), {**_HOG, "mane": (74, 58, 54)}), "warthog": (_four, (158, 128, 110), None, {**_HOG, "fur": 0.02, "mane": (110, 80, 62), "nose": (-0.36, 0.16), "snout": 0.11}),
    "tapir": (_four, (70, 66, 72), (110, 104, 108), {**_HOG, "tusks": False, "tail": "none", "ears": "round", "nose": (-0.34, 0.18), "snout": 0.06, "fur": 0.01, "deep": 0.31, "loin": 0.33}),
    "lynx": (_cat, (198, 168, 130), (246, 238, 222), dict(tail="stub", ears="point", spots=16, leg=0.66)), "cougar": (_cat, (206, 162, 112), (248, 236, 216), dict()), "cheetah": (_cat, (228, 190, 120), (250, 242, 222), dict(spots=34, leg=0.76, thick=0.075, deep=0.24, loin=0.18, skull=0.15)),
    "lion": (_cat, (216, 172, 110), (246, 232, 206), dict(mane=(146, 96, 62), deep=0.31, thick=0.115, teeth=True)), "leopard": (_cat, (222, 180, 112), (250, 242, 222), dict(spots=34)), "jaguar": (_cat, (214, 164, 96), (250, 240, 216), dict(spots=36, deep=0.31, thick=0.12, skull=0.21)),
    "tiger": (_cat, (220, 144, 78), (252, 246, 232), dict(stripes=9, deep=0.31, loin=0.27, thick=0.12, skull=0.22, teeth=True)),
    "wolf": (_four, (138, 138, 144), (228, 222, 212), _WOLF), "coyote": (_four, (184, 156, 122), (240, 228, 208), {**_WOLF, "deep": 0.23, "loin": 0.19, "thick": 0.06}), "dingo": (_four, (216, 166, 104), (248, 236, 214), {**_WOLF, "fur": 0.01, "tail": "long"}),
    "hyena": (_four, (182, 158, 126), (214, 194, 164), {**_WOLF, "slope": 0.12, "deep": 0.31, "loin": 0.20, "spots": 24, "ears": "round", "tail": "tuft", "teeth": True, "skull": 0.19}),
    "attack_dog": (_four, (92, 72, 62), (184, 140, 100), {**_WOLF, "fur": 0.0, "tail": "long", "deep": 0.29, "teeth": True}), "killer_wolf": (_four, (72, 70, 80), (150, 146, 150), {**_WOLF, "deep": 0.31, "skull": 0.19, "fur": 0.08, "teeth": True, "eye": (228, 190, 96)}),
    "ice_wolf": (_four, (206, 222, 234), (246, 250, 252), {**_WOLF, "deep": 0.30, "skull": 0.18, "fur": 0.09, "teeth": True, "eye": (140, 184, 214)}),
    "hell_hound": (_four, (64, 54, 58), (168, 100, 76), {**_WOLF, "deep": 0.32, "skull": 0.20, "fur": 0.07, "teeth": True, "eye": (236, 176, 90)}),
    "black_bear": (_bear, (58, 54, 62), (112, 100, 96), dict(mask=None)), "grizzly_bear": (_bear, (142, 100, 68), None, dict(hump=0.16)), "polar_bear": (_bear, (244, 242, 232), None, dict(neck=(-0.44, -0.16), throat=0.22, nose=(-0.27, 0.08))), "blind_cave_bear": (_bear, (206, 196, 190), None, dict(teeth=True, hump=0.12)),
    "musk_ox": (_four, (100, 78, 64), None, {**_OX, "fur": 0.13, "leg": 0.42}), "bison": (_four, (128, 90, 66), None, {**_OX, "hump": 0.20, "mane": (78, 58, 50)}), "yak": (_four, (82, 68, 66), None, {**_OX, "fur": 0.13, "hump": 0.10, "leg": 0.46, "tail": "horse"}),
    "horse": (_four, (150, 102, 70), None, {**_HORSE, "mane": (64, 50, 50)}), "zebra": (_four, (250, 248, 240), None, {**_HORSE, "leg": 0.80, "stripes": 11, "mane": (60, 56, 62)}), "camel": (_four, (208, 170, 122), None, {**_HORSE, "hump": 0.30, "neck": (-0.56, -0.40), "tail": "tuft", "ears": "round", "nose": (-0.20, 0.08)}),
    "giraffe": (_four, (232, 204, 150), (250, 242, 222), {**_HORSE, "long": 0.85, "leg": 1.15, "slope": 0.16, "neck": (-0.42, -1.25), "throat": 0.095, "skull": 0.10, "nose": (-0.19, 0.08), "tail": "tuft", "horns": "giraffe", "spots": 34, "ears": "side"}),
    "rhinoceros": (_four, (158, 154, 154), None, {**_OX, "horns": "rhino", "fur": 0.0, "nose": (-0.34, 0.16), "snout": 0.11, "thick": 0.12, "leg": 0.46}), "hippo": (_four, (166, 142, 148), (214, 190, 186), {**_OX, "horns": None, "fur": 0.0, "deep": 0.44, "loin": 0.42, "neck": (-0.52, -0.06), "nose": (-0.36, 0.10), "snout": 0.18, "thick": 0.13, "leg": 0.32, "ears": "round", "tail": "none"}),
    "large_rat": (_four, (140, 126, 116), (208, 192, 176), {**_RODENT, "tail": "rat", "deep": 0.21, "loin": 0.27, "nose": (-0.22, 0.09), "snout": 0.05}), "giant_rat": (_four, (112, 100, 96), (190, 170, 156), {**_RODENT, "long": 0.75, "tail": "rat", "deep": 0.24, "loin": 0.29, "nose": (-0.26, 0.10), "snout": 0.055, "teeth": True, "fur": 0.06}),
    "naked_mole_dog": (_four, (224, 188, 172), None, {**_WOLF, "leg": 0.42, "fur": 0.0, "tail": "rat", "ears": "none", "teeth": True}), "giant_mole": (_four, (92, 82, 88), (140, 124, 124), {**_RODENT, "long": 0.8, "ears": "none", "nose": (-0.26, 0.09), "snout": 0.05, "leg": 0.24, "thick": 0.10}), "river_otter": (_four, (130, 98, 74), (222, 200, 170), {**_LOW, "long": 1.15, "deep": 0.21, "loin": 0.22, "leg": 0.28, "tail": "long", "whiskers": True, "fur": 0.02}),
    "vorpal_bunny": (_four, (248, 246, 240), None, {**_HARE, "teeth": True, "eye": (196, 110, 110)}),
    "elephant": (_elephant, (164, 158, 160), None, {}), "kangaroo": (_kangaroo, (190, 146, 108), (244, 228, 204), {}), "capuchin": (_ape, (134, 98, 72), None, dict(face=(244, 222, 192), tail=True)), "gorilla": (_ape, (66, 64, 72), None, dict(face=(108, 102, 106))),
    "penguin": (_penguin, None, None, {}), "ostrich": (_bird, (84, 78, 84), (110, 102, 104), dict(neck=0.75, legs=0.72, beak="flat", head=0.085, plump=0.30, tail=0.24, wing=(236, 230, 222), bill=(226, 184, 150))), "elk_bird": (_bird, (150, 120, 92), (220, 200, 170), dict(neck=0.42, legs=0.55, beak="strong", head=0.11, tail=0.25, crest=True)),
    "raven": (_bird, (52, 52, 64), None, dict(beak="strong", bill=(70, 68, 78))), "barn_owl": (_bird, (214, 178, 126), (250, 244, 230), dict(owl=True, upright=0.7, head=0.20, tail=0.22, legs=0.10, face=(252, 246, 236))), "snowy_owl": (_bird, (244, 244, 240), None, dict(owl=True, upright=0.7, head=0.20, tail=0.22, legs=0.10, bars=4)),
    "peregrine_falcon": (_bird, (120, 132, 152), (248, 242, 230), dict(beak="hook", upright=0.6, bars=4, crown=(66, 70, 86))), "eagle": (_bird, (122, 88, 64), None, dict(beak="hook", upright=0.5, crown=(246, 236, 214), plump=0.28, tail=0.40)), "vulture": (_bird, (82, 72, 74), None, dict(beak="hook", neck=0.16, head=0.11, plump=0.30, upright=0.4, face=(228, 178, 164))),
    "parrot": (_bird, (134, 178, 112), (226, 206, 120), dict(beak="parrot", upright=0.7, tail=0.62, wing=(108, 146, 176), legs=0.10, bill=(90, 84, 88))), "heron": (_bird, (166, 180, 196), (244, 244, 240), dict(neck=0.52, legs=0.62, beak="long", head=0.085, plump=0.20, tail=0.24, crest=True)), "albatross": (_bird, (248, 246, 240), None, dict(beak="flat", wing=(84, 86, 98), plump=0.27, legs=0.14)),
    "carp": (_fish, (206, 164, 96), None, dict(deep=0.25, whisker=True)), "brook_trout": (_fish, (128, 142, 112), (236, 200, 164), dict(spots=18, deep=0.19)), "salmon": (_fish, (170, 176, 186), (240, 206, 190), dict(spots=10, deep=0.21)), "pike": (_fish, (138, 154, 108), None, dict(long=1.25, deep=0.15, snout=0.10, stripes=5)),
    "sturgeon": (_fish, (140, 136, 130), None, dict(long=1.35, deep=0.16, snout=0.14, whisker=True, spikes=9)), "longnose_gar": (_fish, (158, 156, 118), None, dict(long=1.3, deep=0.13, snout=0.34, spots=12)), "cod": (_fish, (170, 154, 120), None, dict(deep=0.21, whisker=True, spots=22)), "tuna": (_fish, (92, 114, 144), None, dict(deep=0.24, tail=0.30, spikes=5)),
    "bull_shark": (_fish, (142, 148, 154), None, dict(long=1.3, deep=0.22, shark=True, tail=0.32)), "great_white_shark": (_fish, (114, 126, 140), (252, 250, 244), dict(long=1.35, deep=0.25, shark=True, tail=0.34)), "narwhal": (_fish, (170, 180, 188), (246, 246, 242), dict(long=1.2, deep=0.21, fluke=True, tusk=True, spots=20, blunt=0.05)),
    "orca": (_fish, (54, 56, 68), None, dict(long=1.3, deep=0.25, fluke=True, patch=(252, 250, 244), blunt=0.05)), "sperm_whale": (_fish, (116, 118, 128), (164, 164, 170), dict(long=1.5, deep=0.27, fluke=True, blunt=0.20)),
    "harbor_seal": (_seal, (158, 158, 162), (226, 222, 214), {}), "walrus": (_seal, (178, 136, 112), (220, 188, 164), dict(tusks=True)), "giant_squid": (_squid, (206, 142, 130), None, {}), "sea_turtle": (_turtle, (130, 146, 104), None, dict(skin=(186, 194, 150), flippers=True)),
    "desert_tortoise": (_turtle, (182, 146, 96), None, dict(skin=(188, 174, 142))), "snapping_turtle": (_turtle, (110, 108, 86), None, dict(skin=(150, 142, 108), beak=True)), "giant_toad": (_toad, (148, 146, 92), (240, 230, 190), {}),
    "rattlesnake": (_snake, (196, 166, 120), None, dict(pattern=(112, 82, 64), rattle=True, thick=0.085)), "python": (_snake, (178, 154, 96), None, dict(pattern=(92, 72, 56), thick=0.115)),
    "gila_monster": (_lizard, (226, 160, 118), None, dict(jaw=0.16, spikes=0, bands=7, teeth=False)), "alligator": (_lizard, (104, 116, 88), None, {}), "saltwater_crocodile": (_lizard, (142, 136, 98), None, dict(jaw=0.52, spikes=9)), "cave_crocodile": (_lizard, (196, 194, 196), None, dict(jaw=0.50, spikes=8)),
    "giant_olm": (_lizard, (242, 212, 204), None, dict(jaw=0.16, spikes=0, thick=0.13, teeth=False, gills=True)), "bubbly_slime": (_slime, (160, 200, 140), None, {}), "creeping_crud": (_slime, (142, 118, 90), None, dict(bubbles=False)), "noxious_slime": (_slime, (178, 150, 190), None, {}),
    "giant_bat": (_bat, (106, 88, 88), None, {}), "thunder_bat": (_bat, (108, 112, 140), None, dict(lightning=True)),
    "huge_spider": (_spider, (118, 100, 88), None, {}), "giant_spider": (_spider, (78, 70, 78), None, {}), "giant_cave_spider": (_spider, (206, 200, 200), None, {}), "phase_spider": (_spider, (150, 142, 188), None, {}), "dread_widow": (_spider, (48, 44, 54), None, dict(mark=(196, 150, 80))), "frost_mite": (_spider, (204, 222, 234), None, dict(mite=True)),
    "giant_roach": (_beetle, (142, 98, 66), None, dict(jaws=False)), "boring_beetle": (_beetle, (104, 112, 88), None, dict(horn=True)), "acid_beetle": (_beetle, (158, 176, 96), None, dict(glow=(222, 226, 140))), "ember_beetle": (_beetle, (92, 72, 68), None, dict(glow=(236, 184, 110))), "pebble_crawler": (_beetle, (160, 156, 150), None, dict(jaws=False)),
    "hare_man": (_folk, (186, 152, 116), None, dict(ears="long", snout=0.04, nose=0.085, cloth=(150, 172, 140), tail=(0.06, 0.07, 0.07))), "wolf_man": (_folk, (134, 134, 142), None, dict(tail=(0.05, 0.10, 0.03), cloth=(104, 112, 134))),
    "bear_man": (_folk, (142, 100, 68), None, dict(ears="round", snout=0.09, nose=0.09, skull=0.18, big=1.25, cloth=(170, 140, 104))), "tiger_man": (_folk, (222, 150, 84), None, dict(ears="round", snout=0.05, nose=0.10, skull=0.175, big=1.1, stripes=4, tail=(0.045, 0.045, 0.04), cloth=(86, 84, 98))),
    "python_man": (_folk, (178, 154, 96), None, dict(ears="none", snout=0.14, nose=0.06, skull=0.12, tail=(0.10, 0.07, 0.015), cloth=(140, 120, 150))), "alligator_man": (_folk, (112, 126, 92), None, dict(ears="none", snout=0.32, nose=0.05, skull=0.14, extra="teeth", big=1.1, tail=(0.12, 0.08, 0.015), cloth=(168, 144, 112))),
    "elephant_man": (_folk, (164, 158, 160), None, dict(ears="none", snout=0.06, nose=0.09, skull=0.20, big=1.3, extra="trunk", cloth=(188, 160, 110))), "scorpion_man": (_folk, (190, 146, 92), None, dict(ears="none", snout=0.02, nose=0.09, skull=0.14, extra="sting", cloth=(120, 88, 80))),
    "eagle_man": (_folk, (238, 226, 200), None, dict(ears="none", snout=0.0, nose=0.10, skull=0.15, extra="wings", cloth=(132, 100, 74))), "walrus_man": (_folk, (182, 142, 118), None, dict(ears="none", snout=0.06, nose=0.11, skull=0.18, big=1.3, extra="tusks", cloth=(116, 140, 160))),
    "giant_desert_scorpion": (_scorpion, (206, 164, 108), None, {}), "emperor_scorpion": (_scorpion, (62, 60, 76), None, {}),
}


def _build(species: str) -> Beast | None:
    base = species if species in KINDS else species.removeprefix("giant_")
    if base not in KINDS:
        return None
    make, colour, belly, more = KINDS[base]
    b = Beast(sum(map(ord, base)) % 97)
    more = dict(more)
    if base != species and make in (_four, _cat, _bear):    # the giant of its kind: heavier and shaggy, and it shows its teeth
        more.update(teeth=not more.get("hoof"), fur=more.get("fur", 0.03) + 0.03)
    if colour is None:
        make(b)
    elif belly is None:
        make(b, colour, **more)
    else:
        make(b, colour, belly, **more)
    return b


def painted(species: str) -> bool:
    return species in KINDS or species.removeprefix("giant_") in KINDS


def beast(species: str, size: int) -> pygame.Surface | None:
    """The painting of a species, ``size`` pixels wide and high, or None if it has no build here."""
    b = _build(species)
    return b.paint(size) if b else None
