"""Paints the walls, floors and roofs of the dungeons and the rock of the caves for the Godot game: ``python tools/rock_art.py [NAME ...]``.

Everything is a wash of pastel over white paper with black strokes on it, as the rest of the game, but with the body of real stone: every block
and every facet has its own tone, a lit and a shaded edge, cracks, chips and stains. Needs numpy, scipy and Pillow.

    art/dungeon/THEME_wall.jpg      a strip of four tiles, one tile high, that goes on from its right edge at its left one
    art/dungeon/THEME_floor.jpg     two by two tiles, that go on at every edge; so do _ceiling and _stair
    art/dungeon/THEME_trim.jpg      what pillars and beams are covered with, where somebody has built
    art/dungeon/THEME_things.webp   four by two pictures of a tile each, with holes: what hangs on the walls, and the doors
    art/rock/*.jpg                  grey, for the caves, which bring their own colours
"""
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.spatial import cKDTree

OUT = Path(__file__).resolve().parent.parent / "godot/art"
T = 512                                  # pixels of a tile
INK = np.array((30, 29, 36), np.float32)
PAPER = np.array((253, 251, 246), np.float32)
LIGHT = np.array((-0.55, -0.83))         # where the light comes from: above, a little from the left


# ----------------------------------------------------------- tools ----
def noise(rng, w, h, size, rough=0.55, octaves=4):
    """Soft noise from 0 to 1 that repeats at every edge; ``size``: pixels of its largest patches."""
    fx, fy = np.fft.fftfreq(w)[None, :], np.fft.fftfreq(h)[:, None]
    f2 = fx * fx + fy * fy
    white = np.fft.fft2(rng.standard_normal((h, w)))
    out = np.zeros((h, w), np.float32)
    k = 1.0
    for _ in range(octaves):
        if size < 1.5:
            break
        v = np.real(np.fft.ifft2(white * np.exp(-f2 * (size * 1.5) ** 2)))
        out += k * (v / (v.std() + 1e-9)).astype(np.float32)
        k *= rough
        size /= 2.1
        white = np.roll(white, 7, 0)
    out /= out.std() + 1e-9
    return np.clip(0.5 + out * 0.21, 0, 1)


def step(v, lo, hi):
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def soft(v, r):
    """Blurred, over the edges."""
    h, w = v.shape
    f = np.exp(-(np.fft.fftfreq(w)[None, :] ** 2 + np.fft.fftfreq(h)[:, None] ** 2) * (r * 4.4) ** 2)
    return np.real(np.fft.ifft2(np.fft.fft2(v) * f)).astype(np.float32)


class Brush:
    """A layer of ink; every stroke that leaves it on one side comes in on the other."""

    def __init__(self, w, h, rng, wrap=(True, False), over=2):
        self.w, self.h, self.rng, self.wrap, self.over = w, h, rng, wrap, over
        self.image = Image.new("L", (w * over, h * over), 0)
        self.draw = ImageDraw.Draw(self.image)

    def _all(self, points):
        for dx in (-self.w, 0, self.w) if self.wrap[0] else (0,):
            for dy in (-self.h, 0, self.h) if self.wrap[1] else (0,):
                p = np.asarray(points) + (dx, dy)
                if p[:, 0].max() > -9 and p[:, 0].min() < self.w + 9 and p[:, 1].max() > -9 and p[:, 1].min() < self.h + 9:
                    yield p * self.over

    def stroke(self, points, wide, thin=0.4, tone=235, shake=0.0):
        """A stroke that swells after its start and runs out thin."""
        p = np.asarray(points, np.float64)
        gaps = np.hypot(*np.diff(p, axis=0).T)
        along = np.concatenate([[0], np.cumsum(gaps)])
        n = max(4, int(along[-1] / 5))
        t = np.linspace(0, along[-1], n)
        q = np.stack([np.interp(t, along, p[:, k]) for k in (0, 1)], 1)
        if shake:
            q[1:-1] += np.cumsum(self.rng.normal(0, shake, (n - 2, 2)), 0) * 0.5
        d = np.gradient(q, axis=0)
        d /= np.hypot(d[:, 0], d[:, 1])[:, None] + 1e-9
        s = np.linspace(0, 1, n)
        r = (thin + (wide - thin) * np.sin(np.pi * np.clip(s * 0.86 + 0.14, 0, 1)) ** 0.7) / 2 * (1 + 0.22 * np.sin(s * n * 0.7 + self.rng.random() * 6))
        side = np.stack([-d[:, 1], d[:, 0]], 1) * r[:, None]
        for a in self._all(np.concatenate([q + side, (q - side)[::-1]])):
            self.draw.polygon([tuple(v) for v in a], fill=int(tone))

    def shape(self, points, tone=255):
        for a in self._all(points):
            self.draw.polygon([tuple(v) for v in a], fill=int(tone))

    def dot(self, x, y, r, tone=235, flat=1.0):
        a = np.linspace(0, 2 * np.pi, 14)[:-1] + self.rng.random()
        self.shape(np.stack([x + np.cos(a) * r * self.rng.uniform(0.8, 1.15, 13), y + np.sin(a) * r * flat * self.rng.uniform(0.8, 1.15, 13)], 1), tone)

    def crack(self, x, y, angle, length, wide=3.0, forks=2):
        n = max(3, int(length / 14))
        p = [(x, y)]
        for _ in range(n):
            angle += self.rng.normal(0, 0.42)
            x += np.cos(angle) * length / n
            y += np.sin(angle) * length / n
            p.append((x, y))
        self.stroke(p, wide, 0.5)
        for _ in range(forks):
            k = self.rng.integers(1, n)
            self.crack(*p[k], angle + self.rng.choice([-1, 1]) * self.rng.uniform(0.6, 1.2), length * self.rng.uniform(0.2, 0.45), wide * 0.6, 0)

    def done(self, dry=0.0, size=5.0):
        """The ink from 0 to 1. ``dry``: how much of the paper shows through the strokes."""
        v = np.asarray(self.image.resize((self.w, self.h), Image.BOX), np.float32) / 255
        if dry:
            v = v * (1 - dry * step(noise(self.rng, self.w, self.h, size, octaves=2), 0.52, 0.75))
        return v


class Sheet:
    """What a picture is made of: light and shadow (1 is the plain colour), and ink. Pixels are [row, column]."""

    def __init__(self, seed, w, h, tall=True):
        self.rng = np.random.default_rng(zlib.crc32(seed.encode()))
        self.w, self.h, self.tall = w, h, tall
        self.y, self.x = np.indices((h, w)).astype(np.float32)
        self.shade = np.ones((h, w), np.float32)
        self.ink = np.zeros((h, w), np.float32)
        self.tint = []                   # [colour, how much of it where]
        self.brush = Brush(w, h, self.rng, (True, not tall))

    def noise(self, size, rough=0.55, octaves=4):
        return noise(self.rng, self.w, self.h, size, rough, octaves)

    def warped(self, by, size):
        return self.x + (self.noise(size) - 0.5) * by, self.y + (self.noise(size) - 0.5) * by

    def draw(self, v):
        self.ink = np.maximum(self.ink, np.clip(v, 0, 1))

    # ---- stone ----
    def cells(self, size, flat=1.0, warp=0.5, jitter=0.42):
        """The nearest stone of every pixel: [which, how far its edge is, where that edge looks, its middle from here]. ``flat``: how much wider than high."""
        cw = self.w / max(2, round(self.w / (size * flat)))
        ch = self.h / max(2, round(self.h / size))
        nx, ny = round(self.w / cw), round(self.h / ch)
        i, j = np.meshgrid(np.arange(nx), np.arange(ny))
        at = np.stack([(i + 0.5 + (j % 2) * 0.5 * (ny % 2 == 0)) * cw, (j + 0.5) * ch], -1).reshape(-1, 2)
        at = at + self.rng.uniform(-jitter, jitter, at.shape) * (cw, ch)
        many, who = [], []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                many.append(at + (dx * self.w, dy * self.h))
                who.append(np.arange(len(at)))
        many, who = np.concatenate(many) / (flat, 1), np.concatenate(who)
        x, y = self.warped(size * warp, size * 0.9)
        p = np.stack([x.ravel() / flat, y.ravel()], 1)
        _, near = cKDTree(many).query(p, 4)
        a = many[near[:, 0]]
        gap = np.full(len(p), 1e9)
        way = np.zeros(len(p))
        for k in (1, 2, 3):
            d = many[near[:, k]] - a
            long = np.hypot(d[:, 0], d[:, 1]) + 1e-6
            g = (((many[near[:, k]] + a) / 2 - p) * d).sum(1) / long
            closer = g < gap
            gap = np.where(closer, g, gap)
            way = np.where(closer, (d @ LIGHT) / long, way)
        shape = (self.h, self.w)
        return who[near[:, 0]].reshape(shape), gap.reshape(shape).astype(np.float32), way.reshape(shape).astype(np.float32), ((p - a).reshape(shape + (2,)) / size).astype(np.float32)

    def facets(self, size, strong=0.5, line=2.6, flat=1.0, warp=0.5, broken=0.35, bevel=7.0):
        """Rock that has split along its planes."""
        which, gap, way, from_ = self.cells(size, flat, warp)
        n = which.max() + 1
        lean = self.rng.normal(0, 1, (n, 2))
        tone = self.rng.uniform(-0.5, 0.5, n)[which] + (lean[which] * from_).sum(-1) * 0.75 + (from_ @ -LIGHT) * -0.35
        self.shade *= 1 - strong * 0.42 * step(-tone, -0.45, 0.75) + strong * 0.10 * step(tone, 0.3, 0.9)
        edge = np.exp(-np.maximum(gap, 0) / bevel)
        self.shade *= 1 + edge * way * strong * 0.42
        press = line * (0.35 + 1.3 * self.noise(size * 0.7)) * (1 - 0.45 * way)
        lifted = step(self.noise(size * 0.5), broken - 0.05, broken + 0.08)
        self.draw(step(press - gap, -0.8, 1.0) * lifted)
        return which, gap, way, from_, lean

    def hatch(self, cells, share=0.4, count=(3, 8), long=0.5, wide=2.4, size=None, tone=200):
        """The axe-cut strokes of the old painters: a row of them down the shaded side of some stones."""
        which, gap, _, _, lean = cells
        n = which.max() + 1
        big = np.bincount(which.ravel(), minlength=n)
        ys, xs = np.nonzero(gap > np.percentile(gap, 88))
        seen = {}
        for k in self.rng.permutation(len(ys))[:4000]:
            seen.setdefault(which[ys[k], xs[k]], (xs[k], ys[k]))
        for c, (x, y) in seen.items():
            if self.rng.random() > share:
                continue
            r = np.sqrt(big[c]) * 0.5
            a = np.arctan2(lean[c, 1], lean[c, 0])
            if np.sin(a) < 0:
                a += np.pi
            a = mix(a, np.pi / 2, 0.45)
            across = np.array((-np.sin(a), np.cos(a)))
            down = np.array((np.cos(a), np.sin(a)))
            many = self.rng.integers(*count)
            for i in range(many):
                s = np.array((x, y)) + across * (i - many / 2) * r * self.rng.uniform(0.16, 0.24) - down * r * self.rng.uniform(0.1, 0.45)
                self.brush.stroke([s, s + down * r * long * self.rng.uniform(0.5, 1.2) + across * self.rng.normal(0, 2)], wide * self.rng.uniform(0.6, 1.2), 0.3, tone)

    def blocks(self, rows, wide=(0.3, 0.62), line=3.0, bevel=9.0, strong=1.0, round_=5.0, warp=7.0, tone=0.26, chips=0.35):
        """Dressed stone in courses. ``rows``: how high each course is, as shares of the picture."""
        x, y = self.warped(warp, 60)
        edges = np.concatenate([[0], np.cumsum(rows)]) / np.sum(rows) * self.h
        row = np.clip(np.searchsorted(edges, y % self.h, "right") - 1, 0, len(rows) - 1)
        top, low = y % self.h - edges[row], edges[row + 1] - y % self.h
        gap = np.minimum(top, low)
        way = np.where(top < low, -LIGHT[1] * -1, LIGHT[1]) * -1          # an edge above is lit
        shade = np.zeros_like(x)
        corner = np.full_like(x, 1e9)
        out = []
        for k in range(len(rows)):
            cuts = [self.rng.uniform(0, 0.4) * T]
            while cuts[-1] < cuts[0] + self.w - wide[0] * T * 1.6:
                cuts.append(cuts[-1] + self.rng.uniform(*wide) * T)
            if cuts[0] + self.w - cuts[-1] < wide[0] * T * 0.6:
                cuts.pop()
            cuts = np.array(cuts + [cuts[0] + self.w])
            here = row == k
            u = (x[here] - cuts[0]) % self.w + cuts[0]
            b = np.clip(np.searchsorted(cuts, u, "right") - 1, 0, len(cuts) - 2)
            left, right = u - cuts[b], cuts[b + 1] - u
            side = np.minimum(left, right)
            g = gap[here]
            # rounded corners
            r = round_ * (1 + (b * 7 % 5) * 0.35)
            c = r - np.hypot(np.maximum(r - side, 0), np.maximum(r - g, 0))
            both = np.where((side < r) & (g < r), c, np.minimum(side, g))
            w_ = way[here]
            way[here] = np.where(side < g, np.where(left < right, 0.55, -0.55), w_)
            gap[here] = both
            tones = self.rng.uniform(-1, 1, len(cuts))
            shade[here] = tones[b] + (0.5 - left / (left + right + 1e-6)) * self.rng.uniform(-0.5, 0.5, len(cuts))[b]
            for i in range(len(cuts) - 1):
                out.append((cuts[i], edges[k], cuts[i + 1] - cuts[i], edges[k + 1] - edges[k]))
        rough = self.noise(34)
        gap = gap - step(rough, 0.62, 0.8) * chips * 22 * np.exp(-np.maximum(gap, 0) / 12)      # where the edges have crumbled
        self.shade *= 1 + shade * tone * 0.5 * strong
        self.shade *= 1 + np.exp(-np.maximum(gap, 0) / bevel) * way * 0.30 * strong
        press = line * (0.5 + 1.1 * self.noise(90)) * (1 - 0.4 * way)
        self.draw(step(press - gap, -0.9, 1.1) * np.maximum(step(self.noise(70), 0.24, 0.34), 0.25))
        return out, gap

    def grain(self, strong=0.16, size=70, fine=5, pitted=0.28):
        """The wash lies unevenly, and stone is never smooth."""
        self.shade *= 1 + (self.noise(size) - 0.5) * strong * 2 + (self.noise(fine, 0.7) - 0.5) * strong * 1.1
        pits = step(self.noise(4.5, 0.4, 2), 0.80, 0.90) * step(self.noise(120), 0.45, 0.6)
        self.draw(pits * pitted)

    def stain(self, colour, much=0.6, foot=0.0, size=110, lo=0.5, hi=0.68):
        """A second colour in patches; ``foot``: how high up from the ground, as a share of the wall."""
        v = step(self.noise(size, 0.7), lo, hi)
        if foot:
            v = step(self.noise(size, 0.75) + (self.y / self.h - 1 + foot) * 1.3 / foot, 0.62, 0.95)
        self.tint.append((np.array(colour, np.float32), v * much))
        return v

    def drips(self, count, long=(0.2, 0.6), dark=0.16, wide=14):
        """Where water has run down for a long time."""
        v = np.zeros_like(self.shade)
        for _ in range(count):
            at, to, w = self.rng.uniform(0, self.w), self.rng.uniform(*long) * self.h, wide * self.rng.uniform(0.5, 1.5)
            d = np.abs((self.x + 5 * np.sin(self.y / 37 + at) - at + self.w / 2) % self.w - self.w / 2)
            v = np.maximum(v, np.exp(-(d / w) ** 2) * (1 - step(self.y, to * 0.4, to)))
        self.shade *= 1 - v * dark * (0.6 + 0.8 * self.noise(20))

    def cracks(self, count, long=(60, 200), wide=3.2, forks=2):
        for _ in range(count):
            self.brush.crack(self.rng.uniform(0, self.w), self.rng.uniform(0.05, 0.75) * self.h, self.rng.uniform(0.7, 2.4), self.rng.uniform(*long), wide, forks)

    def specks(self, count, r=(1, 3), foot=0.0):
        for _ in range(count):
            y = self.h * (1 - foot * self.rng.random() ** 1.6) if foot else self.rng.uniform(0, self.h)
            self.brush.dot(self.rng.uniform(0, self.w), y, self.rng.uniform(*r), self.rng.integers(120, 230), 0.7)

    def hollow(self, top=0.10, foot=0.12, much=0.30):
        """The shadow under the roof and over the floor."""
        v = self.y / self.h
        self.shade *= 1 - much * (np.exp(-v / top) + 0.9 * np.exp(-(1 - v) / foot))

    # ---- colour ----
    def grey(self, dry=0.3):
        self.draw(self.brush.done(dry))
        return np.clip(self.shade, 0.15, 1.35)

    def paint(self, colour, dry=0.35, pale=0.60, deep=0.62):
        """The picture in colour: light places run out into the paper, dark ones into a deeper, cooler tone of the same colour."""
        s = self.grey(dry)[..., None]
        c = np.array(colour, np.float32)
        c = c / c.max() * 255 * 0.93
        base = mix(PAPER, mix(np.full(3, c.mean()), c, 1.15), pale)
        low = base * deep * np.array((0.93, 0.95, 1.06))
        out = np.where(s < 1, mix(low, base, np.clip((s - 0.45) / 0.55, 0, 1)), mix(base, PAPER, np.clip((s - 1) / 0.28, 0, 1)))
        for tint, much in self.tint:
            out = mix(out, tint * np.clip(0.35 + 0.65 * s, 0, 1.1), much[..., None])
        out = mix(out, INK, self.ink[..., None] * 0.93)
        return np.clip(out, 0, 255).astype(np.uint8)


# ------------------------------------------------------- the kinds of wall ----
def masonry(s, rows, **more):
    bricks, gap = s.blocks(rows, **more)
    s.grain(0.15)
    for x, y, w, h in bricks:                                    # chisel marks, short and in rows
        if s.rng.random() < 0.30:
            for k in range(s.rng.integers(3, 8)):
                a = (x + w * s.rng.uniform(0.15, 0.7), y + h * s.rng.uniform(0.2, 0.8))
                s.brush.stroke([a, (a[0] + s.rng.uniform(8, 22), a[1] + s.rng.uniform(4, 12))], 2.0, 0.3, 150)
        if s.rng.random() < 0.22:
            s.brush.crack(x + w * s.rng.uniform(0.2, 0.8), y + 2, s.rng.uniform(1.1, 2.0), h * s.rng.uniform(0.6, 1.2), 2.8, 1)
    return bricks


def rock(s, size=170, small=46, hatch=0.5, line=3.4, flat=1.15, strong=1.0, warp=0.55):
    fine = s.facets(small, 0.42 * strong, 1.3, flat, 0.7, 0.60)
    big = s.facets(size, 1.05 * strong, line, flat, warp, 0.30, 13)
    s.hatch(big, hatch, (4, 9), 0.62, 3.0)
    s.hatch(fine, 0.10, (2, 5), 0.7, 1.8, tone=170)
    s.grain(0.17)
    return big


def boards(s, wide=0.25, upright=True, posts=False):
    n = round(s.w / (wide * T)) if upright else round(s.h / (wide * T))
    x, y = s.warped(7, 90)
    u, v = (x, y) if upright else (y, x)
    span = (s.w if upright else s.h) / n
    k = np.floor(u / span).astype(int) % n
    left = u % span
    gap = np.minimum(left, span - left)
    s.shade *= 1 + s.rng.uniform(-0.17, 0.12, n)[k]
    s.shade *= 1 + np.exp(-gap / 6) * np.where(left < span / 2, 0.16, -0.30)
    s.draw(step(2.6 * (0.6 + 0.8 * s.noise(80)) - gap, -0.8, 1))
    # the grain runs along the board and around its knots
    bend = s.noise(150, 0.4) * 60 + s.rng.uniform(0, 99, n)[k]
    long = s.noise(9, 0.5, 2) if False else None
    ring = np.abs(((left + bend + np.sin(v / 61 + k) * 7) / 11.5) % 1 - 0.5) * 11.5
    s.shade *= 1 - 0.13 * step(3.4 - ring, 0, 2)
    s.draw(step(0.8 - ring, -0.6, 0.6) * step(s.noise(46), 0.50, 0.62) * 0.75)
    for i in range(n):
        for _ in range(s.rng.integers(0, 3)):
            a, b = (i + s.rng.uniform(0.3, 0.7)) * span, s.rng.uniform(0.1, 0.9) * (s.h if upright else s.w)
            for r in (11, 6.5, 2.5):
                t = np.linspace(0, 2 * np.pi, 16)
                p = np.stack([a + np.cos(t) * r * 0.62, b + np.sin(t) * r * 1.5], 1)
                s.brush.stroke(p if upright else p[:, ::-1], 2.0, 1.0, 190)
        for b in (0.06, 0.94) if upright else ():
            s.brush.dot((i + 0.5) * span + s.rng.normal(0, 4), s.h * b, 3.6)
    s.grain(0.09)


def beam(s, y, high, upright=False):
    """A squared timber across the whole wall, or upright at ``y``."""
    wob = (s.noise(120) - 0.5) * 8
    d = (np.abs((s.x - y + s.w / 2) % s.w - s.w / 2) if upright else np.abs(s.y - y)) + wob
    on = step(high / 2 - d, -1, 1)
    at = ((s.x - y + s.w / 2) % s.w - s.w / 2 if upright else s.y - y) / high
    s.ink *= 1 - on
    along = s.y if upright else s.x
    ring = np.abs(((at * high + 6 * np.sin(along / 70 + y) + s.noise(100) * 26) / 9) % 1 - 0.5) * 9
    s.shade = mix(s.shade, (1.10 - 0.46 * (at + 0.5)) * (1 - 0.14 * step(2.6 - ring, 0, 2)), on)
    s.draw(np.maximum(step(3.0 - np.abs(d - high / 2), -1, 1), on * step(0.7 - ring, -0.6, 0.6) * step(s.noise(60), 0.5, 0.6) * 0.7))
    below = (s.y - y - high / 2) if not upright else ((s.x - y + s.w / 2) % s.w - s.w / 2 - high / 2)
    s.shade *= 1 - 0.34 * np.exp(-np.maximum(below, 0) / 16) * (below > 0)
    return on


def plaster(s, holes=0):
    """Earth as termites and ants leave it: pellets of soil laid course on course and rubbed smooth, with the mouths of small tunnels."""
    s.shade *= 1 + (s.noise(190) - 0.5) * 0.40
    up = s.y + 26 * (s.noise(260) - 0.5) + 7 * (s.noise(60) - 0.5)
    course = up / 46 % 1                                          # each course bulges a little over the one below
    s.shade *= 1.05 - 0.17 * course ** 3 + 0.05 * np.exp(-course * 9)
    s.draw(step(0.045 - np.minimum(course, 1 - course), -0.02, 0.03) * step(s.noise(90), 0.58, 0.66) * 0.5)
    s.facets(24, 0.34, 0.9, 1.4, 0.5, 0.72, 4)
    s.facets(120, 0.34, 1.7, 1.4, 0.9, 0.64, 10)
    s.grain(0.17)
    s.specks(int(260 * s.w / 768), (0.9, 2.6))
    spots = []
    for _ in range(holes * 30):
        x, y, r = s.rng.uniform(0, s.w), s.rng.uniform(0.20, 0.80) * s.h, s.rng.uniform(11, 34)
        if len(spots) < holes and all(np.hypot((x - u + s.w / 2) % s.w - s.w / 2, y - v) > 2.6 * (r + q) for u, v, q in spots):
            spots.append((x, y, r))
    for x, y, r in spots:
        dx, dy = (s.x - x + s.w / 2) % s.w - s.w / 2, s.y - y
        turn = np.arctan2(dy, dx)
        d = np.hypot(dx, dy * 1.18) / (r * (1 + 0.07 * np.sin(turn * 3 + x) + 0.04 * np.sin(turn * 7 + y)))
        rim = np.exp(-((d - 1.32) / 0.26) ** 2)                   # a collar of fresh soil around it
        s.shade *= 1 + rim * (0.05 - 0.22 * np.clip(dy / r, -1, 1))
        s.draw(step(0.07 - np.abs(d - 1.68), -0.05, 0.05) * step(s.noise(28), 0.42, 0.56) * 0.7)
        inside = step(1 - d, -0.05, 0.05)
        s.ink = mix(s.ink, 0.90 - 0.42 * np.clip(dy / r, 0, 1) ** 2, inside)      # light falls on its floor
        s.shade = mix(s.shade, 0.6, inside)
        s.draw(step(0.085 - np.abs(d - 1), -0.05, 0.05))


def webs(s, count):
    """Old webs that hang from the roof, with loose threads."""
    pale, dark = Brush(s.w, s.h, s.rng, (True, False)), Brush(s.w, s.h, s.rng, (True, False))
    for k in range(count):
        x = (k + s.rng.uniform(0.25, 0.75)) * s.w / count
        far = s.rng.uniform(0.30, 0.52) * T
        rays = [(a + s.rng.normal(0, 0.05), far * s.rng.uniform(0.72, 1.12)) for a in np.linspace(0.06, np.pi - 0.06, 9)]
        at = lambda a, r: np.array((x + np.cos(a) * r, -4 + np.sin(a) * r))
        for a, r in rays:
            pale.stroke([at(a, 0), at(a, r)], 3.8, 1.2)
            dark.stroke([at(a, 0) + (2, 2.5), at(a, r) + (2, 2.5)], 2.0, 0.5)
        for ring in np.linspace(0.16, 0.94, 8):
            for (a, r), (b, q) in zip(rays, rays[1:]):
                if s.rng.random() < 0.88:                         # torn here and there
                    pale.stroke([at(a, r * ring), at((a + b) / 2, (r + q) / 2 * ring * 0.90), at(b, q * ring)], 2.9, 1.4)
        for _ in range(3):
            a, r = rays[s.rng.integers(1, 8)]
            u = at(a, r * s.rng.uniform(0.5, 0.95))
            pale.stroke([u, u + (s.rng.normal(0, 5), s.rng.uniform(40, 130))], 1.7, 0.4)
    s.shade *= 1 - 0.75 * soft(np.clip(dark.done(), 0, 1), 5)
    lines = np.clip(pale.done(), 0, 1)
    s.ink *= 1 - lines
    s.shade = mix(s.shade, 1.12, lines)
    s.tint.append((np.array((240, 238, 236), np.float32), lines))


def strata(s, rows=9):
    """Layers of old mud and sand, one over the other."""
    y = s.y + (s.noise(260, 0.5) - 0.5) * 20 + (s.noise(40) - 0.5) * 9
    y = y % s.h
    cuts = np.sort(np.concatenate([[0], (np.arange(1, rows) + s.rng.uniform(-0.35, 0.35, rows - 1)) / rows, [1]])) * s.h
    k = np.clip(np.searchsorted(cuts, y, "right") - 1, 0, rows - 1)
    top, low = y - cuts[k], cuts[k + 1] - y
    s.shade *= 1 + s.rng.uniform(-0.22, 0.16, rows)[k]
    s.shade *= 1 + 0.16 * np.exp(-top / 7) - 0.32 * np.exp(-low / 11)
    s.draw(step(2.9 * (0.3 + 1.4 * s.noise(60)) - np.minimum(top, low), -0.8, 1) * np.maximum(step(s.noise(70), 0.34, 0.44), 0.12))
    thin = np.abs((y / 13) % 1 - 0.5) * 13
    s.draw(step(0.7 - thin, -0.6, 0.6) * step(s.noise(80), 0.60, 0.70) * 0.7)
    cells = s.facets(130, 0.40, 1.8, 1.7, 0.5, 0.52)
    s.hatch(cells, 0.45, (3, 8), 0.45, 2.2, tone=170)
    s.grain(0.16)


def plates(s, rows=2):
    """Sheets of bronze on their rivets, with a band of the old thunder pattern."""
    span, high = T / 1.0, s.h / rows
    x, y = s.warped(4, 150)
    u, v = x % span, y % high
    gap = np.minimum(np.minimum(u, span - u), np.minimum(v, high - v))
    lit = np.where(gap == u, 0.5, np.where(gap == v, 0.9, np.where(gap == span - u, -0.5, -0.9)))
    n = (np.floor(x / span) + np.floor(y / high) * 5).astype(int) % 23
    s.shade *= 1 + s.rng.uniform(-0.12, 0.09, 23)[n]
    s.shade *= 1 + np.exp(-gap / 7) * lit * 0.32 - 0.16 * step(np.abs(u / span - 0.5 + 0.22 * (v / high - 0.5)), 0.05, 0.4)
    s.draw(step(2.8 - gap, -0.8, 1))
    s.draw(step(1.0 - np.abs(gap - 15), -0.7, 0.7) * 0.75)
    for i in range(round(s.w / span)):
        for j in range(rows):
            for a in (32, span / 2, span - 32):
                for b in (32, high - 32) if a != span / 2 else (30, high - 30):
                    cx, cy = i * span + a, j * high + b
                    d = np.hypot(s.x - cx, s.y - cy)
                    s.shade = np.where(d < 9.5, 1.18 - 0.55 * np.clip(((s.x - cx) * -LIGHT[0] + (s.y - cy) * -LIGHT[1]) / 9 * 0.6 + 0.45, 0, 1), s.shade)
                    s.draw(step(1.7 - np.abs(d - 9.5), -0.7, 0.7))
    s.grain(0.12)
    s.stain((122, 168, 150), 0.62, size=80, lo=0.60, hi=0.76)      # verdigris
    s.drips(10, (0.3, 0.9), 0.18, 9)


def meander(s, y, high, wide=2.6):
    """A band of square spirals, as on old bronze."""
    n = round(s.w / (high * 1.12))
    w = s.w / n
    on = step(high * 0.72 - np.abs(s.y - y), -1, 1)
    s.ink *= 1 - on
    s.shade = mix(s.shade, 0.94 + 0.08 * (s.noise(40) - 0.5), on)
    for e in (-0.72, 0.72):
        s.brush.stroke([(k * s.w / 24, y + e * high) for k in range(25)], 3.4, 2.4, 235, 0.3)
    for i in range(n):
        a, b, f = (i + 0.5) * w, y, high * 0.42 / 4
        side = 1 if i % 2 == 0 else -1
        p = [(-4, 4), (-4, -4), (4, -4), (4, 3), (-2.2, 3), (-2.2, -2), (2, -2), (2, 1), (-0.3, 1), (-0.3, -0.4)]
        s.brush.stroke([(a + side * q[0] * f, b + q[1] * f) for q in p], wide, wide * 0.7, 220)


def clouds(s, y, high):
    """Curling clouds cut into the stone."""
    n = round(s.w / (high * 1.7))
    w = s.w / n
    on = step(high * 0.66 - np.abs(s.y - y), -1, 1)
    s.ink *= 1 - on * 0.9
    s.shade = mix(s.shade, 0.95, on)
    for e in (-0.66, 0.66):
        s.brush.stroke([(k * s.w / 24, y + e * high) for k in range(25)], 3.2, 2.2, 235, 0.3)
    for i in range(n):
        a = (i + 0.5) * w
        for side in (1, -1):
            t = np.linspace(-0.3, 8.6, 60)
            r = high * 0.40 * (1 - np.clip(t, 0, 9) / 9.6)
            s.brush.stroke(np.stack([a + side * (high * 0.42 - np.cos(t) * r), y + high * 0.02 - np.sin(t) * r], 1), 3.6, 1.0)
        s.brush.stroke([(a - w * 0.5, y + high * 0.42), (a - w * 0.2, y + high * 0.50), (a, y + high * 0.40), (a + w * 0.2, y + high * 0.50), (a + w * 0.5, y + high * 0.42)], 2.6, 1.0)


def icicles(s, count=30, long=(0.08, 0.3)):
    for _ in range(count):
        x, w, l = s.rng.uniform(0, s.w), s.rng.uniform(7, 20), s.rng.uniform(*long) * s.h
        d = np.abs((s.x - x + s.w / 2) % s.w - s.w / 2)
        r = w * (1 - s.y / l) ** 0.8 if False else w * np.clip(1 - s.y / l, 0, 1) ** 0.8
        on = step(r - d, -0.7, 0.9)
        s.ink *= 1 - on
        off = ((s.x - x + s.w / 2) % s.w - s.w / 2) / (r + 1)
        s.shade = mix(s.shade, 1.16 - 0.34 * np.clip(off, 0, 1), on)
        s.draw(step(1.6 - np.abs(d - r), -0.7, 0.7) * (s.y < l) * np.where(off > 0, 1, 0.55))


def roots(s, count=14, from_top=True):
    for _ in range(count):
        x, y, a = s.rng.uniform(0, s.w), -4.0, np.pi / 2
        n, l = s.rng.integers(8, 20), s.rng.uniform(10, 20)
        p = [(x, y)]
        for _ in range(n):
            a = mix(a + s.rng.normal(0, 0.42), np.pi / 2, 0.16)
            x, y = x + np.cos(a) * l, y + np.sin(a) * l
            p.append((x, y))
            if s.rng.random() < 0.3:
                b = a + s.rng.choice([-1, 1]) * 0.8
                s.brush.stroke([(x, y), (x + np.cos(b) * l, y + np.sin(b) * l), (x + np.cos(b) * l * 1.6, y + np.sin(b) * l * 2.2)], 2.4, 0.4)
        s.brush.stroke(p, s.rng.uniform(4, 9), 0.6)


def glow(s, colour, size=150, much=0.95, reach=9):
    """Cracks with fire, or worse, behind them."""
    _, gap, _, _ = s.cells(size, 1.1, 0.9)
    where = step(s.noise(170), 0.42, 0.56)
    s.ink *= 1 - np.exp(-(np.maximum(gap, 0) / 6) ** 2) * where * 0.9
    s.tint.append((np.array(colour, np.float32), np.exp(-np.maximum(gap, 0) / (reach * 2.6)) * where * much * 0.75))
    s.tint.append((np.array(mix(np.array(colour, np.float32), PAPER, 0.62), np.float32) * 1.06, step(3.6 * (0.4 + s.noise(50)) - gap, -1, 1.4) * where))
    s.draw(step(1.6 - np.abs(gap - 6.5 * (0.5 + s.noise(40))), -0.8, 0.8) * where * 0.8)
    s.shade *= 1 - 0.16 * (1 - where)


# --------------------------------------------------------------- the themes ----
MOSS, SOOT, RUST = (146, 160, 118), (92, 86, 90), (190, 140, 96)
COLOURS = {                                                       # wall, floor, roof
    "hive": ((142, 112, 78), (134, 110, 80), (122, 98, 70)), "crypt": ((140, 142, 160), (126, 126, 142), (120, 122, 140)),
    "warren": ((160, 126, 88), (138, 112, 82), (138, 110, 80)), "dragon": ((170, 118, 96), (152, 122, 98), (134, 100, 88)),
    "magma": ((132, 108, 110), (140, 104, 92), (112, 96, 102)), "frost": ((160, 198, 226), (186, 206, 226), (150, 184, 214)),
    "stone": ((158, 148, 130), (146, 138, 124), (140, 132, 118)), "storm": ((126, 146, 178), (118, 132, 154), (108, 124, 150)),
    "vault": ((178, 152, 98), (142, 130, 110), (150, 132, 98)), "rift": ((150, 122, 142), (128, 112, 126), (124, 104, 124)),
    "den": ((172, 130, 86), (138, 118, 94), (146, 114, 80)), "lair": ((150, 140, 122), (136, 122, 100), (126, 118, 106)),
}


def wall(theme):
    s = Sheet(theme + " wall", 4 * T, T)
    c = COLOURS[theme][0]
    match theme:
        case "crypt":
            masonry(s, (0.9, 1.1, 1.0, 1.2))
            s.cracks(5)
            s.drips(9)
            s.stain(MOSS, 0.55, 0.42)
            s.hollow()
        case "storm":
            masonry(s, (0.86, 0.86, 1.1, 1.18), wide=(0.45, 0.85))
            clouds(s, T * 0.32, T * 0.165)
            s.cracks(3)
            s.drips(16, (0.4, 1.0), 0.22)
            s.hollow()
        case "vault":
            plates(s)
            meander(s, T * 0.5, T * 0.10)
            s.hollow()
        case "den":
            boards(s, 0.2)
            for y in (0.13, 0.80):
                beam(s, T * y, T * 0.085)
                for k in range(20):
                    s.brush.dot(T * 0.1 + k * T * 0.2 + s.rng.normal(0, 3), T * y, 4.2)
            s.stain(SOOT, 0.22, size=160)
            s.hollow(much=0.24)
        case "warren":
            s.facets(80, 0.45, 1.5, 1.3, 0.8, 0.66)
            stones = s.facets(150, 0.55, 2.2, 1.2, 0.8, 0.58, 12)
            s.hatch(stones, 0.4, (3, 7), 0.4, 2.6, tone=170)
            s.grain(0.22)
            s.specks(420, (1, 4))
            roots(s, 16)
            s.hollow(much=0.34)
        case "hive":
            plaster(s, 8)
            roots(s, 5)
            s.hollow()
            webs(s, 4)
        case "dragon":
            rock(s, 190, 52)
            s.stain(SOOT, 0.55, size=170, lo=0.56, hi=0.78)
            s.cracks(6, (80, 220), 4)
            s.hollow()
        case "magma":
            rock(s, 150, 48, 0.4)
            glow(s, (236, 146, 74), 210)
            s.hollow(much=0.24)
        case "rift":
            rock(s, 170, 40, 0.55, warp=0.9)
            glow(s, (186, 122, 206), 230, reach=8)
            s.hollow(much=0.32)
        case "frost":
            big = s.facets(210, 0.75, 2.6, 1.0, 0.25, 0.42, 16)
            s.facets(64, 0.35, 1.1, 1.0, 0.3, 0.66)
            s.hatch(big, 0.7, (3, 7), 0.8, 2.2, tone=150)
            s.shade *= 1.04 + 0.2 * step(s.noise(120), 0.6, 0.75)
            s.cracks(8, (90, 260), 2.2, 3)
            s.grain(0.08, pitted=0)
            icicles(s, 34)
            s.tint.append((np.array((250, 252, 255), np.float32), step(s.y / s.h + (s.noise(70) - 0.5) * 0.25, 0.84, 0.92) * 0.9))
            s.hollow(0.06, 0.05, 0.16)
        case "stone":
            strata(s)
            s.cracks(5)
            s.hollow()
        case "lair":
            rock(s, 180, 50, 0.6)
            s.stain(MOSS, 0.5, 0.35)
            s.drips(8)
            s.hollow()
    return s.paint(c)


def flags(s, size=150, flat=1.25, strong=0.85):
    cells = s.facets(size, strong, 3.2, flat, 0.22, 0.22, 8)
    s.hatch(cells, 0.2, (2, 5), 0.4, 2.0, tone=140)
    s.grain(0.13)
    s.specks(150, (1, 3))


def dirt(s, pebbles=60):
    s.shade *= 1 + (s.noise(150) - 0.5) * 0.42
    s.facets(120, 0.22, 1.2, 1.5, 0.9, 0.72)
    s.grain(0.2)
    s.specks(500, (0.8, 2.6))
    for _ in range(pebbles):
        x, y, r = s.rng.uniform(0, s.w), s.rng.uniform(0, s.h), 3 + 13 * s.rng.random() ** 2.5
        dx, dy = (s.x - x + s.w / 2) % s.w - s.w / 2, (s.y - y + s.h / 2) % s.h - s.h / 2
        a = np.arctan2(dy, dx)
        d = np.hypot(dx, dy * 1.35) / (r * (1 + 0.14 * np.sin(a * 3 + x)))
        on = step(1 - d, -0.08, 0.08)
        s.shade = mix(s.shade * (1 - 0.3 * np.exp(-np.maximum(np.hypot(dx - 3, dy * 1.35 - 5) / r - 0.8, 0) * 4)), 1.1 - 0.4 * np.clip((dx * 0.4 + dy) / r, 0, 1), on)
        s.ink = np.maximum(s.ink * (1 - on), step(0.14 - np.abs(d - 1), -0.05, 0.08) * 0.85)


def ground(theme):
    s = Sheet(theme + " floor", 768, 768, False)
    match theme:
        case "crypt" | "storm": flags(s, 170)
        case "vault":
            s.blocks((1, 1, 1, 1), wide=(0.36, 0.39), warp=4, chips=0.15, tone=0.18)
            s.grain(0.12)
        case "stone" | "dragon":
            flags(s, 130)
            dirt(s, 20)
        case "magma":
            flags(s, 170)
            glow(s, (236, 146, 74), 260)
        case "rift":
            flags(s, 150)
            glow(s, (186, 122, 206), 300)
        case "frost":
            s.facets(230, 0.35, 1.8, 1.2, 0.4, 0.55)
            s.cracks(5, (80, 200), 2.0)
            s.tint.append((np.array((252, 253, 255), np.float32), step(s.noise(190), 0.42, 0.6) * 0.85))
            s.grain(0.07)
        case "den":
            boards(s, 0.25, upright=False)
            s.stain((150, 134, 112), 0.35)
        case _: dirt(s)
    return s.paint(COLOURS[theme][1], pale=0.5)


def roof(theme):
    s = Sheet(theme + " roof", 768, 768, False)
    match theme:
        case "crypt" | "storm": masonry(s, (1, 1, 1, 1), wide=(0.36, 0.6))
        case "vault":
            s.blocks((1, 1), wide=(0.70, 0.76), warp=4, chips=0.1, tone=0.16)
            s.grain(0.12)
        case "den": boards(s, 0.25, upright=False)
        case "hive": plaster(s)
        case "stone": strata(s, 7)
        case "frost":
            s.facets(200, 0.7, 2.4, 1.0, 0.25, 0.42, 16)
            s.grain(0.09)
        case "warren":
            s.facets(130, 0.6, 1.9, 1.2, 0.8, 0.55)
            s.grain(0.22)
            s.specks(300, (1, 4))
        case _: rock(s, 170, 50, 0.5)
    return s.paint(COLOURS[theme][2])


def steps(theme):
    s = Sheet(theme + " stair", 768, 768, False)
    masonry(s, (1, 1, 1, 1, 1), wide=(0.3, 0.6))
    a = np.array(COLOURS[theme][0]) * 0.45 + np.array((170, 166, 160)) * 0.55
    return s.paint(a)


def trim(theme):
    """What pillars and beams are covered with: a band that goes on at its ends, a quarter as wide as long."""
    s = Sheet(theme + " trim", T, T // 4)
    mid = T / 8
    match theme:
        case "den":
            beam(s, mid, T / 4 * 0.98)
            for k in range(4):
                s.brush.dot(64 + k * 128, mid, 5)
        case "vault":
            s.grain(0.12)
            s.stain((122, 168, 150), 0.5, size=60, lo=0.60, hi=0.76)
            meander(s, mid, T * 0.12, 3.4)
        case _:
            masonry(s, (1,), wide=(0.46, 0.54))
            for e in (0.22, 0.78):
                s.brush.stroke([(k * 32, T / 4 * e) for k in range(-1, 18)], 3.0, 2.0, 200, 0.4)
            if theme == "storm":
                clouds(s, mid, T * 0.10)
    v = np.abs(s.y - mid) / mid
    s.shade *= 1.04 - 0.34 * step(v, 0.55, 1.0) * np.where(s.y > mid, 1.0, 0.2)
    c = np.array(COLOURS[theme][0])
    return s.paint(c * 0.8 + 40)


def cave(kind):
    """Grey pictures for the caves: rock, the ground, dressed stone, paving."""
    w = 1536 if kind == "rock" else 1024
    s = Sheet("cave " + kind, w, w, False)
    match kind:
        case "rock":
            fine = s.facets(58, 0.45, 1.3, 1.2, 0.7, 0.60)
            mid = s.facets(150, 0.6, 2.2, 1.2, 0.6, 0.45, 9)
            big = s.facets(330, 1.0, 4.4, 1.0, 0.6, 0.30, 20)
            s.hatch(big, 0.8, (5, 11), 0.5, 3.6)
            s.hatch(mid, 0.45, (3, 7), 0.6, 2.6, tone=180)
            s.cracks(10, (120, 320), 4)
            s.grain(0.17)
        case "ground": dirt(s, 110)
        case "hewn":
            masonry(s, (1, 1, 1, 1), wide=(0.42, 0.8))
        case "paving":
            s.blocks((1, 1, 1, 1), wide=(0.36, 0.62), warp=6, tone=0.2)
            s.grain(0.13)
    v = s.grey() * 0.74
    return np.clip(mix(v, 0.11, s.ink * 0.92) * 255, 0, 255).astype(np.uint8)


# ------------------------------------------------- what hangs on the walls ----
IRON, GOLD, BONE, WOOD = (112, 114, 126), (222, 186, 110), (236, 228, 208), (178, 142, 106)


class Hung:
    """One picture with holes in it, a tile wide and high. Places count from 0 to 1, from the upper left corner."""

    def __init__(self, seed):
        self.rng = np.random.default_rng(zlib.crc32(seed.encode()))
        self.rgb = np.zeros((T, T, 3), np.float32) + INK
        self.alpha = np.zeros((T, T), np.float32)
        y, x = np.indices((T, T)).astype(np.float32) / T
        self.x, self.y = x, y
        self.grain = noise(self.rng, T, T, 60) - 0.5 + (noise(self.rng, T, T, 6, 0.7) - 0.5) * 0.6

    def mask(self, points):
        im = Image.new("L", (T * 2, T * 2), 0)
        ImageDraw.Draw(im).polygon([(a * T * 2, b * T * 2) for a, b in points], fill=255)
        return np.asarray(im.resize((T, T), Image.BOX), np.float32) / 255

    def put(self, m, colour, shade=None):
        c = np.array(colour, np.float32) * ((1 if shade is None else shade) + self.grain * 0.22)[..., None]
        a = self.alpha + m - self.alpha * m
        self.rgb = np.where(a[..., None] > 0, mix(self.rgb * (self.alpha / np.maximum(a, 1e-4))[..., None], np.clip(c, 0, 255), (m / np.maximum(a, 1e-4))[..., None]), self.rgb)
        self.alpha = a

    def fill(self, points, colour, round_=0.45, line=3.4, dark=None):
        """A shape with its light from the upper left, and a brush line around it."""
        p = np.asarray(points, np.float64)
        m = self.mask(p)
        lo, hi = p.min(0), p.max(0)
        u, v = (self.x - lo[0]) / (hi[0] - lo[0] + 1e-6), (self.y - lo[1]) / (hi[1] - lo[1] + 1e-6)
        self.put(m, colour, 1.10 - round_ * np.clip(0.55 * u + 0.45 * v, 0, 1) ** 1.5)
        if line:
            for k in range(len(p)):
                a, b = p[k], p[(k + 1) % len(p)]
                self.line([a, b], line * (1.15 if a[1] > lo[1] + (hi[1] - lo[1]) * 0.5 else 0.8), line * 0.5)

    def line(self, points, wide=3.0, thin=0.6, colour=INK, tone=235, shake=0.0):
        b = Brush(T, T, self.rng, (False, False))
        b.stroke(np.asarray(points) * T, wide, thin, tone, shake)
        self.put(b.done(), colour)

    def box(self, x, y, w, h, colour, **more):
        j = lambda: self.rng.normal(0, 0.0025)
        self.fill([(x + j(), y + j()), (x + w + j(), y + j()), (x + w + j(), y + h + j()), (x + j(), y + h + j())], colour, **more)

    def oval(self, x, y, rx, ry, colour, turn=0.0, n=22, **more):
        t = np.linspace(0, 2 * np.pi, n + 1)[:-1]
        a, b = np.cos(t) * rx, np.sin(t) * ry
        self.fill(np.stack([x + a * np.cos(turn) - b * np.sin(turn), y + a * np.sin(turn) + b * np.cos(turn)], 1), colour, **more)

    def haze(self, x, y, rx, ry, colour, much=0.5):
        d = ((self.x - x) / rx) ** 2 + ((self.y - y) / ry) ** 2
        fade = np.clip(np.minimum(np.minimum(self.x, 1 - self.x), np.minimum(self.y, 1 - self.y)) * 14, 0, 1)
        self.put(np.exp(-d * 1.6) * much * np.clip(1 + self.grain * 1.4, 0.2, 1.5) * fade, colour)

    def arch(self, x, y, w, h, n=12):
        """From the lower left over the top to the lower right."""
        t = np.linspace(np.pi, 0, n)
        return [(x, y + h)] + [(x + w / 2 + np.cos(a) * w / 2, y + min(w / 2, h * 0.6) * (1 - np.sin(a))) for a in t] + [(x + w, y + h)]

    def spiral(self, x, y, r, turns=1.6, side=1, wide=3.4, colour=INK, start=0.0):
        t = np.linspace(0, turns * 2 * np.pi, 50)
        q = r * (1 - t / (turns * 2 * np.pi) * 0.88)
        self.line(np.stack([x + side * np.cos(t + start) * q, y + np.sin(t + start) * q], 1), wide, 0.9, colour)

    def skull(self, x, y, r):
        self.oval(x, y, r, r * 0.92, BONE)
        self.box(x - r * 0.52, y + r * 0.62, r * 1.04, r * 0.55, BONE, line=2.2)
        for d in (-0.4, 0.4):
            self.oval(x + d * r, y + r * 0.10, r * 0.25, r * 0.29, INK, line=0)
        self.fill([(x, y + r * 0.32), (x + r * 0.12, y + r * 0.58), (x - r * 0.12, y + r * 0.58)], INK, line=0)
        for k in range(-2, 3):
            self.line([(x + k * r * 0.19, y + r * 0.74), (x + k * r * 0.19, y + r * 1.12)], 2.0, 1.0)

    def bone(self, x, y, long, turn, r=0.012):
        c, s = np.cos(turn) * long / 2, np.sin(turn) * long / 2
        n = np.array((-np.sin(turn), np.cos(turn))) * r
        for e in (-1, 1):
            for d in (-1, 1):
                self.oval(x + e * c + d * n[0], y + e * s + d * n[1], r * 1.25, r * 1.25, BONE, line=2.0)
        self.fill([(x - c + n[0] * 0.8, y - s + n[1] * 0.8), (x + c + n[0] * 0.8, y + s + n[1] * 0.8), (x + c - n[0] * 0.8, y + s - n[1] * 0.8), (x - c - n[0] * 0.8, y - s - n[1] * 0.8)], BONE, line=2.0)

    def letter(self, x, y, r, colour=INK, wide=3.4):
        """Something that looks like a character of an old script."""
        for _ in range(self.rng.integers(2, 4)):
            b = y + self.rng.uniform(-0.8, 0.8) * r
            w = self.rng.uniform(0.5, 1.0) * r
            self.line([(x - w, b + 0.05 * r), (x + w, b - 0.08 * r)], wide, 1.2, colour)
        a = x + self.rng.uniform(-0.3, 0.3) * r
        self.line([(a, y - r), (a + self.rng.normal(0, 0.05) * r, y + r)], wide, 1.0, colour)
        for d in (-1, 1):
            if self.rng.random() < 0.7:
                self.line([(x + d * 0.1 * r, y), (x + d * 0.95 * r, y + 0.95 * r)], wide * 0.9, 0.6, colour)

    def flame(self, x, y, h):
        self.haze(x, y - h * 0.4, h * 2.6, h * 2.6, (255, 226, 160), 0.62)
        self.fill([(x - h * 0.24, y - h * 0.15), (x - h * 0.13, y - h * 0.6), (x + h * 0.04, y - h * 1.05), (x + h * 0.14, y - h * 0.6), (x + h * 0.24, y - h * 0.18), (x, y + h * 0.04)], (250, 196, 110), round_=0.1, line=1.8)

    def done(self):
        rgb = np.clip(self.rgb, 0, 255)
        return np.concatenate([rgb, np.clip(self.alpha, 0, 1)[..., None] * 255], -1).astype(np.uint8)


def niche(p, stone):
    p.fill(p.arch(0.26, 0.20, 0.48, 0.50), stone, line=4.5)
    p.fill(p.arch(0.31, 0.26, 0.38, 0.44), (58, 58, 72), round_=-0.5, line=3)
    p.box(0.22, 0.69, 0.56, 0.055, stone, line=4)
    p.skull(0.42, 0.585, 0.062)
    p.skull(0.58, 0.592, 0.056)
    p.skull(0.50, 0.478, 0.058)


def stele(p, stone):
    p.fill([(0.31, 0.86), (0.31, 0.20), (0.37, 0.12), (0.63, 0.12), (0.69, 0.20), (0.69, 0.86)], stone, line=4.5)
    p.line([(0.345, 0.82), (0.345, 0.22), (0.39, 0.16), (0.61, 0.16), (0.655, 0.22), (0.655, 0.82), (0.345, 0.82)], 2.2, 1.6)
    for i in range(2):
        for k in range(5):
            p.letter(0.43 + i * 0.14, 0.27 + k * 0.115, 0.040)
    p.box(0.25, 0.86, 0.50, 0.09, stone, line=4.5)
    p.line([(0.62, 0.12), (0.585, 0.24), (0.61, 0.31), (0.57, 0.40)], 4, 0.6)


def candles(p, stone):
    p.box(0.20, 0.60, 0.60, 0.05, stone, line=4)
    for x in (0.28, 0.72):
        p.fill([(x - 0.03, 0.65), (x + 0.03, 0.65), (x, 0.73)], stone)
    for x, h in ((0.28, 0.12), (0.39, 0.19), (0.50, 0.09), (0.61, 0.16), (0.71, 0.11)):
        p.box(x - 0.021, 0.60 - h, 0.042, h, (246, 238, 220), line=2.6)
        for d in (-0.018, 0.006):
            p.line([(x + d, 0.60 - h), (x + d, 0.60 - h * p.rng.uniform(0.3, 0.7))], 5, 3, (246, 240, 226))
        p.flame(x, 0.595 - h, 0.055)
    for x in (0.33, 0.66):
        p.line([(x, 0.65), (x + 0.004, 0.70 + 0.05 * p.rng.random())], 6, 3, (246, 240, 226))


def cobweb(p, _):
    a = np.linspace(0.04, 1.53, 7)
    r = [p.rng.uniform(0.42, 0.62) for _ in a]
    grey = (238, 238, 244)
    p.haze(0.18, 0.16, 0.42, 0.40, (74, 74, 92), 0.42)
    for t, q in zip(a, r):
        p.line([(0.005, 0.005), (np.cos(t) * q, np.sin(t) * q)], 2.6, 1.4, grey)
    for k in np.linspace(0.18, 0.92, 7):
        for (t, q), (u, v) in zip(list(zip(a, r)), list(zip(a, r))[1:]):
            m = (t + u) / 2
            p.line([(np.cos(t) * q * k, np.sin(t) * q * k), (np.cos(m) * (q + v) / 2 * k * 0.90, np.sin(m) * (q + v) / 2 * k * 0.90), (np.cos(u) * v * k, np.sin(u) * v * k)], 2.0, 1.4, grey)
    p.line([(0.30, 0.20), (0.302, 0.36)], 1.4, 1.2, grey)
    for d in (-1, 1):
        for k in range(4):
            p.line([(0.302, 0.385), (0.302 + d * 0.035, 0.355 + k * 0.018), (0.302 + d * 0.046, 0.385 + k * 0.022)], 2.2, 0.8)
    p.oval(0.302, 0.39, 0.016, 0.022, INK, line=0)


def claws(p, stone):
    for k in range(4):
        x = 0.27 + k * 0.125
        a = [(x + 0.10, 0.20 + 0.03 * abs(k - 1.5)), (x + 0.055, 0.42), (x - 0.02, 0.62), (x - 0.09, 0.78 - 0.04 * abs(k - 1.5))]
        p.line([(u + 0.012, v + 0.004) for u, v in a], 17, 1.5, (250, 246, 238), 190)
        p.line(a, 15, 1.0, (52, 50, 60), 235)
    for _ in range(9):
        p.line([(p.rng.uniform(0.2, 0.75), p.rng.uniform(0.3, 0.75))] * 1 + [(p.rng.uniform(0.2, 0.75), p.rng.uniform(0.3, 0.75))], 1.2, 0.4, tone=90)


def bones(p, _):
    p.haze(0.5, 0.96, 0.42, 0.07, INK, 0.5)
    for x, y, l, t in ((0.27, 0.93, 0.24, 0.1), (0.62, 0.95, 0.30, -0.15), (0.42, 0.90, 0.26, -0.5), (0.70, 0.89, 0.22, 0.6), (0.52, 0.87, 0.24, 0.25)):
        p.bone(x, y, l, t)
    for k in range(5):                                               # ribs
        x = 0.28 + k * 0.042
        p.line([(x, 0.90), (x - 0.028, 0.83), (x - 0.005, 0.755), (x + 0.035, 0.745)], 7, 2.5)
        p.line([(x, 0.90), (x - 0.028, 0.83), (x - 0.005, 0.755), (x + 0.035, 0.745)], 4, 1.6, BONE)
    p.skull(0.63, 0.80, 0.075)


def ferns(p, _):
    p.haze(0.45, 0.93, 0.4, 0.10, (96, 116, 84), 0.55)
    for i in range(11):
        x, a = 0.45 + p.rng.normal(0, 0.10), p.rng.uniform(-1.1, 1.1)
        long = p.rng.uniform(0.22, 0.44)
        t = np.linspace(0, 1, 12)
        s = np.stack([x + np.sin(a) * long * t, 0.99 - np.cos(a * 0.7) * long * t + 0.35 * long * abs(a) * t ** 2], 1)
        c = np.array((134, 158, 108)) * p.rng.uniform(0.82, 1.12)
        for k in range(2, 12):
            w = 0.055 * (1 - t[k]) + 0.010
            for d in (-1, 1):
                p.line([s[k], (s[k][0] + d * w, s[k][1] - w * 0.35 + 0.012)], 6.5, 1.0, c * 0.96)
        p.line(s, 3.0, 0.8)


def hole(p, stone):
    t = np.linspace(0, 2 * np.pi, 20)[:-1]
    r = 1 + p.rng.normal(0, 0.07, 19)
    out = np.stack([0.5 + np.cos(t) * 0.29 * r, 0.62 + np.sin(t) * 0.25 * r], 1)
    p.fill(out, np.array(stone) * 0.86, line=4.5)
    p.fill((out - (0.5, 0.62)) * 0.82 + (0.508, 0.634), (40, 40, 52), round_=0.0, line=2.5)
    for x, y, s in ((0.42, 0.60, 1.0), (0.63, 0.68, 0.7)):
        for d in (-1, 1):
            p.oval(x + d * 0.030 * s, y, 0.017 * s, 0.011 * s, (250, 214, 120), turn=d * 0.3, line=0)
            p.oval(x + d * 0.030 * s, y, 0.004 * s, 0.010 * s, INK, line=0)
    for k in range(7):
        a = p.rng.uniform(0, 2 * np.pi)
        c = np.array((0.5 + np.cos(a) * 0.30, 0.62 + np.sin(a) * 0.26))
        p.line([c, c + np.array((np.cos(a), np.sin(a))) * p.rng.uniform(0.05, 0.12)], 4, 0.5, shake=0.8)


def bell(p, _):
    p.box(0.20, 0.13, 0.60, 0.055, WOOD, line=4)
    for x in (0.24, 0.72):
        p.fill([(x, 0.185), (x + 0.04, 0.185), (x + 0.02, 0.27)], WOOD)
    p.line([(0.5, 0.18), (0.5, 0.29)], 7, 6)
    p.fill([(0.40, 0.31), (0.44, 0.275), (0.56, 0.275), (0.60, 0.31), (0.625, 0.60), (0.655, 0.665), (0.345, 0.665), (0.375, 0.60)], (150, 172, 158), line=4.5)
    for y in (0.35, 0.47, 0.60):
        w = 0.105 + (y - 0.31) * 0.08
        p.line([(0.5 - w, y), (0.5, y + 0.012), (0.5 + w, y)], 2.6, 1.6)
    for x in (0.44, 0.5, 0.56):
        for y in (0.385, 0.43):
            p.oval(x, y, 0.011, 0.011, (206, 214, 190), line=1.8)
    p.letter(0.5, 0.54, 0.034)


def scorch(p, _):
    p.haze(0.5, 0.52, 0.33, 0.36, (70, 66, 74), 0.72)
    x, y = 0.56, 0.02
    for k in range(9):
        n = (0.5 + p.rng.uniform(-0.13, 0.13), y + 0.10)
        p.line([(x, y), n], 7 - k * 0.5, 3.5 - k * 0.3, (34, 32, 42))
        if p.rng.random() < 0.75:
            d = p.rng.choice([-1, 1])
            q = (n[0] + d * 0.11, n[1] + 0.06)
            p.line([n, q, (q[0] + d * 0.05, q[1] + 0.08)], 3.6, 0.5, (34, 32, 42))
        x, y = n
    for _ in range(16):
        a = p.rng.uniform(0, 2 * np.pi)
        r = p.rng.uniform(0.18, 0.34)
        p.line([(0.5 + np.cos(a) * r * 0.7, 0.52 + np.sin(a) * r * 0.7), (0.5 + np.cos(a) * r, 0.52 + np.sin(a) * r)], 3, 0.4, tone=150)


def medallion(p, stone):
    p.oval(0.5, 0.48, 0.30, 0.30, stone, n=40, line=4.5)
    p.oval(0.5, 0.48, 0.255, 0.255, np.array(stone) * 0.95, n=40, line=2.4, round_=-0.2)
    for x, y, r, d, s in ((0.42, 0.42, 0.085, 1, 2.6), (0.59, 0.40, 0.070, -1, 2.2), (0.52, 0.57, 0.095, -1, 3.4), (0.36, 0.56, 0.055, 1, 1.2), (0.66, 0.54, 0.050, -1, 0.4)):
        p.spiral(x, y, r, 1.7, d, 4.0, start=s)
    for k in range(3):
        p.line([(0.31 + k * 0.03, 0.665 - k * 0.018), (0.45, 0.69 - k * 0.02), (0.60, 0.665 - k * 0.012), (0.70 - k * 0.02, 0.63 - k * 0.012)], 3, 0.8)


def trickle(p, _):
    x = 0.48
    for k in range(5):
        a = x + (k - 2) * 0.022
        p.line([(a, 0.30), (a + p.rng.normal(0, 0.01), 0.55), (a + (k - 2) * 0.012, 0.93)], 10, 5, (206, 226, 242), 210)
    p.line([(0.37, 0.29), (0.44, 0.315), (0.52, 0.31), (0.60, 0.285)], 7, 1.5)
    p.oval(0.48, 0.955, 0.27, 0.040, (190, 214, 234), round_=0.12, line=3)
    for r in (0.10, 0.18):
        t = np.linspace(2.7, 6.5, 20)
        p.line(np.stack([0.48 + np.cos(t) * r, 0.95 + np.sin(t) * r * 0.13], 1), 2.2, 0.6, (90, 110, 140))
    for k in (0.43, 0.52):
        p.line([(k, 0.36), (k + 0.006, 0.6), (k - 0.004, 0.86)], 2.2, 0.5, (100, 124, 156))


def gear(p, _):
    for x, y, r, n, c in ((0.42, 0.42, 0.20, 14, (206, 176, 110)), (0.665, 0.625, 0.135, 10, (150, 172, 156))):
        q = []
        for k in range(n):
            for d, s in ((-0.32, 0.84), (-0.22, 1.0), (0.22, 1.0), (0.32, 0.84)):
                a = (k + d) * 2 * np.pi / n
                q.append((x + np.cos(a) * r * s, y + np.sin(a) * r * s))
        p.fill(q, c, line=3.4)
        p.oval(x, y, r * 0.60, r * 0.60, (70, 66, 70), n=30, line=3, round_=-0.3)
        for k in range(4):
            a = k * np.pi / 2 + 0.4
            u, v = np.array((np.cos(a), np.sin(a))), np.array((-np.sin(a), np.cos(a)))
            p.fill([np.array((x, y)) + u * r * 0.1 + v * r * 0.09, np.array((x, y)) + u * r * 0.63 + v * r * 0.07, np.array((x, y)) + u * r * 0.63 - v * r * 0.07, np.array((x, y)) + u * r * 0.1 - v * r * 0.09], c, line=2.4)
        p.oval(x, y, r * 0.20, r * 0.20, c, line=3)
        p.oval(x, y, r * 0.06, r * 0.06, INK, line=0)


def mask(p, _):
    """The face of the glutton on old bronzes, with a ring in its mouth."""
    c = (190, 168, 112)
    p.fill([(0.24, 0.34), (0.30, 0.22), (0.42, 0.27), (0.50, 0.21), (0.58, 0.27), (0.70, 0.22), (0.76, 0.34), (0.73, 0.52), (0.62, 0.64), (0.38, 0.64), (0.27, 0.52)], c, line=4.5)
    for d in (-1, 1):
        p.spiral(0.5 + d * 0.165, 0.305, 0.055, 1.4, d, 4)
        p.oval(0.5 + d * 0.125, 0.425, 0.055, 0.036, (240, 230, 200), turn=d * -0.25, line=3.6)
        p.oval(0.5 + d * 0.12, 0.425, 0.016, 0.027, INK, line=0)
        p.line([(0.5 + d * 0.04, 0.40), (0.5 + d * 0.11, 0.365), (0.5 + d * 0.20, 0.37)], 6, 1.5)
        p.line([(0.5 + d * 0.03, 0.45), (0.5 + d * 0.055, 0.51), (0.5 + d * 0.02, 0.525)], 4, 1)
        p.spiral(0.5 + d * 0.175, 0.53, 0.036, 1.3, -d, 3)
    p.line([(0.40, 0.575), (0.5, 0.56), (0.60, 0.575)], 7, 2)
    t = np.linspace(-0.6, 2 * np.pi - 2.6, 40)
    ring = np.stack([0.5 + np.cos(t - 0.0) * 0.115, 0.69 + np.sin(t) * 0.115], 1)
    p.line(ring, 17, 15)
    p.line(ring, 10, 9, (214, 188, 126))
    for d in (-1, 1):
        p.fill([(0.5 + d * 0.055, 0.572), (0.5 + d * 0.085, 0.574), (0.5 + d * 0.066, 0.635)], BONE, line=2)


def puppet(p, stone):
    p.fill(p.arch(0.25, 0.10, 0.50, 0.86), stone, line=4.5)
    p.fill(p.arch(0.30, 0.16, 0.40, 0.80), (72, 66, 68), round_=-0.3, line=3)
    for d in (-1, 1):
        p.fill([(0.5 + d * 0.02, 0.66), (0.5 + d * 0.085, 0.66), (0.5 + d * 0.075, 0.95), (0.5 + d * 0.025, 0.95)], (176, 154, 122), line=3)
        p.line([(0.5 + d * 0.02, 0.80), (0.5 + d * 0.085, 0.80)], 3, 2)
        p.fill([(0.5 + d * 0.105, 0.42), (0.5 + d * 0.15, 0.44), (0.5 + d * 0.145, 0.70), (0.5 + d * 0.105, 0.70)], (176, 154, 122), line=3)
        p.oval(0.5 + d * 0.125, 0.56, 0.021, 0.021, GOLD, line=2.4)
    p.fill([(0.385, 0.40), (0.615, 0.40), (0.60, 0.67), (0.40, 0.67)], (196, 170, 126), line=3.6)
    p.oval(0.5, 0.50, 0.042, 0.042, (150, 196, 190), line=3)
    p.box(0.475, 0.36, 0.05, 0.045, (150, 130, 104))
    p.oval(0.5, 0.295, 0.070, 0.078, (222, 204, 168), line=3.6)
    for d in (-1, 1):
        p.line([(0.5 + d * 0.018, 0.295), (0.5 + d * 0.048, 0.290)], 4, 2)
        p.line([(0.5 + d * 0.02, 0.33), (0.5 + d * 0.02, 0.365)], 2, 1.4)
    p.line([(0.485, 0.335), (0.515, 0.335)], 3, 2)
    p.line([(0.5, 0.22), (0.5, 0.255)], 3, 2)


def lantern(p, _):
    p.line([(0.70, 0.12), (0.52, 0.13), (0.5, 0.17)], 8, 5)
    p.box(0.68, 0.07, 0.045, 0.13, IRON)
    p.line([(0.5, 0.16), (0.5, 0.26)], 3, 3)
    p.haze(0.5, 0.42, 0.40, 0.40, (255, 224, 156), 0.62)
    p.box(0.44, 0.26, 0.12, 0.028, WOOD, line=3)
    p.fill([(0.445, 0.288), (0.555, 0.288), (0.605, 0.36), (0.615, 0.43), (0.595, 0.50), (0.555, 0.555), (0.445, 0.555), (0.405, 0.50), (0.385, 0.43), (0.395, 0.36)], (250, 214, 146), round_=0.16, line=3.6)
    for x in (-0.055, 0, 0.055):
        p.line([(0.5 + x * 0.7, 0.29), (0.5 + x * 1.5, 0.42), (0.5 + x * 0.7, 0.555)], 2, 1.4, tone=170)
    p.box(0.44, 0.555, 0.12, 0.028, WOOD, line=3)
    for x in (0.48, 0.5, 0.52):
        p.line([(x, 0.583), (x + p.rng.normal(0, 0.004), 0.68)], 3, 1)


def rack(p, _):
    for y in (0.34, 0.70):
        p.box(0.16, y, 0.68, 0.045, WOOD, line=3.6)
    def blade(x, top, low, kind):
        if kind == "spear":
            p.box(x - 0.009, top + 0.12, 0.018, low - top - 0.12, (150, 116, 84), line=2.4)
            p.fill([(x, top), (x + 0.028, top + 0.09), (x + 0.010, top + 0.14), (x - 0.010, top + 0.14), (x - 0.028, top + 0.09)], (214, 218, 226), line=2.8)
            for k in range(5):
                p.line([(x, top + 0.145), (x + (k - 2) * 0.012, top + 0.20)], 3, 0.8, (176, 132, 88))
        elif kind == "sword":
            p.fill([(x - 0.017, top + 0.16), (x + 0.017, top + 0.16), (x + 0.015, low - 0.05), (x, low), (x - 0.015, low - 0.05)], (214, 218, 226), line=2.8)
            p.line([(x, top + 0.18), (x, low - 0.06)], 1.8, 1)
            p.box(x - 0.045, top + 0.14, 0.09, 0.024, GOLD, line=2.8)
            p.box(x - 0.012, top + 0.03, 0.024, 0.11, (120, 96, 84), line=2.6)
            p.oval(x, top + 0.02, 0.018, 0.018, GOLD, line=2.4)
        else:
            p.box(x - 0.011, top + 0.04, 0.022, low - top - 0.04, (150, 116, 84), line=2.6)
            p.fill([(x + 0.01, top + 0.05), (x + 0.075, top + 0.01), (x + 0.09, top + 0.12), (x + 0.07, top + 0.21), (x + 0.01, top + 0.15)], (206, 210, 220), line=3)
    blade(0.25, 0.10, 0.93, "spear")
    blade(0.40, 0.22, 0.88, "sword")
    blade(0.55, 0.20, 0.90, "axe")
    blade(0.73, 0.22, 0.86, "sword")


def notices(p, _):
    for x, y, w, h, t in ((0.22, 0.20, 0.27, 0.40, -0.03), (0.55, 0.28, 0.22, 0.30, 0.05), (0.42, 0.62, 0.20, 0.17, -0.06)):
        c = np.array((x + w / 2, y + h / 2))
        at = lambda a, b: tuple(c + (a * w / 2 * np.cos(t) - b * h / 2 * np.sin(t), a * w / 2 * np.sin(t) + b * h / 2 * np.cos(t)))
        p.fill([at(-1, -1), at(1, -0.97), at(0.97, 0.75), at(0.7, 1), at(-1.02, 0.97)], (244, 234, 208), round_=0.22, line=2.6)
        p.oval(*at(0, -0.88), 0.010, 0.010, IRON, line=2)
        if h > 0.25:
            o = np.array(at(0, -0.25))
            p.oval(o[0], o[1], w * 0.20, w * 0.23, (232, 214, 184), line=2.6)
            p.line([o + (-w * 0.22, -w * 0.08), o + (0, -w * 0.29), o + (w * 0.22, -w * 0.08)], 6, 2)
            for d in (-1, 1):
                p.line([o + (d * w * 0.05, -w * 0.02), o + (d * w * 0.13, -w * 0.05)], 3, 1.5)
            p.line([o + (-w * 0.07, w * 0.12), o + (w * 0.07, w * 0.11)], 3, 1)
        for k in range(3 if h > 0.25 else 4):
            b = (0.35 + k * 0.2) if h > 0.25 else (-0.5 + k * 0.36)
            p.line([at(-0.7, b), at(p.rng.uniform(0.2, 0.75), b)], 2.6, 1.2, shake=0.4)


def shelf(p, _):
    for y in (0.40, 0.66):
        p.box(0.17, y, 0.66, 0.035, WOOD, line=3.6)
        for x in (0.23, 0.77):
            p.line([(x, y + 0.035), (x, y + 0.09)], 6, 3)
    for x, w, h, c, y in ((0.27, 0.050, 0.15, (156, 178, 160), 0.40), (0.41, 0.038, 0.19, (206, 180, 146), 0.40), (0.56, 0.062, 0.12, (190, 170, 160), 0.40), (0.71, 0.042, 0.16, (160, 176, 200), 0.40), (0.34, 0.070, 0.13, (204, 176, 130), 0.66), (0.66, 0.055, 0.15, (170, 160, 176), 0.66)):
        p.fill([(x - w * 0.55, y), (x - w, y - h * 0.42), (x - w * 0.75, y - h * 0.72), (x - w * 0.38, y - h * 0.82), (x - w * 0.42, y - h), (x + w * 0.42, y - h), (x + w * 0.38, y - h * 0.82), (x + w * 0.75, y - h * 0.72), (x + w, y - h * 0.42), (x + w * 0.55, y)], c, line=3)
    p.fill([(0.46, 0.66), (0.45, 0.60), (0.58, 0.60), (0.57, 0.66)], (238, 228, 204), line=2.6)


def totem(p, _):
    p.box(0.482, 0.20, 0.036, 0.79, (150, 118, 84), line=3.4)
    p.line([(0.30, 0.44), (0.5, 0.41), (0.70, 0.45)], 16, 9)
    p.line([(0.30, 0.44), (0.5, 0.41), (0.70, 0.45)], 10, 5, (170, 136, 100))
    p.skull(0.5, 0.25, 0.095)
    for d in (-1, 1):
        p.fill([(0.5 + d * 0.07, 0.18), (0.5 + d * 0.17, 0.12), (0.5 + d * 0.20, 0.03), (0.5 + d * 0.13, 0.07), (0.5 + d * 0.045, 0.145)], (206, 190, 160), line=3)
        x = 0.5 + d * 0.19
        for k in range(3):
            p.line([(x + (k - 1) * 0.02, 0.45), (x + (k - 1) * 0.034, 0.60 - abs(k - 1) * 0.03)], 9, 2, (226, 214, 190))
            p.line([(x + (k - 1) * 0.02, 0.45), (x + (k - 1) * 0.034, 0.60 - abs(k - 1) * 0.03)], 2, 0.8)
    for y in (0.44, 0.47, 0.50):
        p.line([(0.47, y), (0.53, y + 0.012)], 4, 3)


def hands(p, _):
    for x, y, r, t, c in ((0.33, 0.40, 0.080, -0.2, (190, 130, 84)), (0.60, 0.33, 0.072, 0.25, (206, 164, 96)), (0.52, 0.62, 0.084, 0.05, (110, 92, 88)), (0.76, 0.56, 0.060, 0.4, (190, 130, 84))):
        o = np.array((x, y))
        p.oval(x, y, r * 0.52, r * 0.58, c, line=0, round_=0.05)
        for k, (a, l) in enumerate(((-1.25, 0.95), (-0.42, 1.25), (-0.10, 1.38), (0.20, 1.28), (0.52, 1.05))):
            a += t
            v = np.array((np.sin(a), -np.cos(a)))
            p.line([o + v * r * 0.40, o + v * r * l], r * 118, r * 80, c)
        for _ in range(12):
            q = o + p.rng.normal(0, r * 0.9, 2)
            p.oval(q[0], q[1], 0.004, 0.004, c, line=0, n=7)


def mushrooms(p, _):
    p.haze(0.5, 0.96, 0.36, 0.06, INK, 0.4)
    for x, h, r, c in ((0.36, 0.20, 0.080, (206, 160, 130)), (0.60, 0.27, 0.105, (190, 176, 200)), (0.49, 0.12, 0.055, (206, 160, 130)), (0.74, 0.11, 0.050, (190, 176, 200)), (0.27, 0.08, 0.040, (190, 176, 200))):
        p.fill([(x - r * 0.20, 0.99), (x - r * 0.15, 0.99 - h), (x + r * 0.15, 0.99 - h), (x + r * 0.24, 0.99)], (240, 232, 214), line=2.8)
        t = np.linspace(np.pi, 2 * np.pi, 12)
        p.fill([(x + np.cos(a) * r, 0.99 - h + np.sin(a) * r * 0.85) for a in t] + [(x + r * 0.5, 0.99 - h + r * 0.17), (x - r * 0.5, 0.99 - h + r * 0.17)], c, line=3.4)
        for _ in range(5):
            p.oval(x + p.rng.uniform(-0.55, 0.55) * r, 0.99 - h - p.rng.uniform(0.15, 0.6) * r, r * 0.10, r * 0.07, (250, 244, 232), line=0)


def cocoon(p, _):
    for x, y, w, h in ((0.40, 0.42, 0.13, 0.27), (0.66, 0.34, 0.085, 0.19)):
        p.line([(x, 0.0), (x + 0.005, y - h * 0.9)], 7, 4, (236, 230, 218))
        p.oval(x, y, w, h, (238, 230, 212), n=26, line=4)
        for k in range(11):
            b = y - h * 0.85 + k * h * 0.17
            r = w * np.sqrt(max(0.05, 1 - ((b - y) / h) ** 2)) * 0.95
            s = 0.03 * (1 if k % 2 else -1)
            p.line([(x - r, b - s * 0.5), (x, b + 0.018), (x + r, b + s)], 2.0, 0.7, tone=190)
        p.haze(x + w * 0.1, y + h * 0.15, w * 0.45, h * 0.45, (170, 130, 86), 0.45)


def eggs(p, _):
    p.haze(0.5, 0.95, 0.40, 0.08, INK, 0.4)
    for x, y, r in ((0.40, 0.76, 0.072), (0.57, 0.75, 0.078), (0.30, 0.86, 0.082), (0.48, 0.86, 0.088), (0.67, 0.87, 0.082), (0.39, 0.945, 0.07), (0.57, 0.95, 0.074), (0.76, 0.95, 0.06), (0.23, 0.955, 0.055)):
        p.oval(x, y, r * 0.86, r, (244, 230, 194), line=3.2, round_=0.35)
        p.haze(x + r * 0.1, y + r * 0.2, r * 0.45, r * 0.5, (206, 146, 84), 0.55)
        p.line([(x - r * 0.45, y - r * 0.35), (x - r * 0.2, y - r * 0.65)], 5, 2, (255, 252, 244))


def lavafall(p, stone):
    p.haze(0.5, 0.6, 0.34, 0.6, (244, 176, 104), 0.6)
    e = lambda y, d: 0.5 + d * (0.050 + 0.055 * y ** 2) + 0.018 * np.sin(y * 11 + d) + 0.03 * np.sin(y * 4)
    ys = np.linspace(0.16, 0.95, 16)
    p.fill([(e(y, -1), y) for y in ys] + [(e(y, 1), y) for y in ys[::-1]], (246, 170, 92), round_=0.12, line=5)
    p.line([(e(y, 0.1), y) for y in ys], 20, 6, (255, 232, 170))
    for d in (-0.6, 0.65):
        p.line([(e(y, d), y) for y in ys[3:14]], 4, 0.8, (206, 116, 66))
    p.oval(0.52, 0.96, 0.30, 0.035, (246, 170, 92), round_=0.1, line=4)
    p.oval(0.53, 0.958, 0.17, 0.016, (255, 232, 170), round_=0.0, line=0)
    for x, w in ((0.40, 0.06), (0.52, 0.09)):
        p.fill([(x - w, 0.17), (x - w * 0.4, 0.09), (x + w * 0.7, 0.10), (x + w, 0.18), (x, 0.21)], stone, line=4)


def shards(p, _):
    p.haze(0.5, 0.96, 0.36, 0.06, INK, 0.5)
    for x, h, w, t in ((0.30, 0.24, 0.05, -0.35), (0.66, 0.34, 0.06, 0.30), (0.41, 0.42, 0.065, -0.12), (0.54, 0.52, 0.075, 0.08), (0.74, 0.20, 0.045, 0.5), (0.48, 0.22, 0.05, -0.2)):
        a = (x + t * h, 0.99 - h)
        p.fill([(x - w, 0.99), (x - w * 0.75 + t * h * 0.7, 0.99 - h * 0.74), a, (x + w * 0.7 + t * h * 0.72, 0.99 - h * 0.68), (x + w, 0.99)], (104, 96, 116), line=3.6)
        p.fill([(x - w, 0.99), (x - w * 0.75 + t * h * 0.7, 0.99 - h * 0.74), a, (x - w * 0.05 + t * h * 0.6, 0.99 - h * 0.6), (x - w * 0.1, 0.99)], (168, 158, 182), line=2.0)


def frozen(p, _):
    """Somebody who did not get away, behind a hand's breadth of ice."""
    p.fill([(0.24, 0.98), (0.21, 0.56), (0.30, 0.18), (0.48, 0.08), (0.66, 0.13), (0.77, 0.46), (0.75, 0.98)], (206, 228, 244), line=4.5, round_=0.25)
    c = (124, 146, 176)
    p.oval(0.49, 0.30, 0.062, 0.075, c, line=0)
    p.fill([(0.40, 0.40), (0.58, 0.40), (0.64, 0.66), (0.61, 0.95), (0.37, 0.95), (0.35, 0.66)], c, line=0, round_=0.2)
    p.line([(0.42, 0.44), (0.32, 0.34), (0.335, 0.22)], 24, 15, c)
    p.line([(0.57, 0.44), (0.655, 0.56), (0.62, 0.70)], 24, 15, c)
    p.fill([(0.40, 0.26), (0.49, 0.17), (0.585, 0.26), (0.54, 0.245), (0.45, 0.245)], (104, 124, 156), line=0)
    p.haze(0.5, 0.5, 0.30, 0.50, (222, 238, 250), 0.55)
    for x, y, a, l in ((0.33, 0.30, 1.2, 0.3), (0.62, 0.24, 1.9, 0.34), (0.45, 0.62, 1.0, 0.3), (0.68, 0.6, 2.0, 0.25)):
        p.line([(x, y), (x + np.cos(a) * l, y + np.sin(a) * l)], 5, 0.6, (250, 253, 255), 220)
        p.line([(x + 0.03, y + 0.02), (x + 0.03 + np.cos(a) * l * 0.6, y + 0.02 + np.sin(a) * l * 0.6)], 1.8, 0.4, tone=130)


def snow(p, _):
    x = np.linspace(0.02, 0.98, 26)
    for h, c in ((0.26, (226, 238, 250)), (0.17, (250, 252, 255))):
        y = 0.99 - h * np.exp(-((x - 0.5 - (0.26 - h)) / 0.27) ** 2) * (1 + 0.10 * np.sin(x * 19))
        p.fill([(0.02, 0.995)] + list(zip(x, y)) + [(0.98, 0.995)], c, round_=0.12, line=0)
        p.line(list(zip(x[4:-3], y[4:-3])), 3, 0.6, (120, 140, 170))
    for _ in range(26):
        p.oval(p.rng.uniform(0.1, 0.9), p.rng.uniform(0.2, 0.75), 0.006, 0.006, (252, 254, 255), line=0, n=8)


def face(p, stone):
    """The rock looks back."""
    c = np.array(stone)
    p.haze(0.5, 0.48, 0.34, 0.40, c * 0.78, 0.7)
    for d in (-1, 1):
        p.fill([(0.5 + d * 0.035, 0.33), (0.5 + d * 0.13, 0.25), (0.5 + d * 0.26, 0.29), (0.5 + d * 0.25, 0.36), (0.5 + d * 0.13, 0.345), (0.5 + d * 0.05, 0.39)], c * 1.04, line=4)
        p.fill([(0.5 + d * 0.065, 0.40), (0.5 + d * 0.13, 0.365), (0.5 + d * 0.20, 0.385), (0.5 + d * 0.135, 0.43)], (60, 58, 66), line=2.5, round_=0)
        p.oval(0.5 + d * 0.13, 0.40, 0.013, 0.013, (244, 214, 130), line=0)
        p.fill([(0.5 + d * 0.10, 0.50), (0.5 + d * 0.22, 0.46), (0.5 + d * 0.25, 0.60), (0.5 + d * 0.15, 0.66)], c * 1.05, line=3)
    p.fill([(0.47, 0.37), (0.53, 0.37), (0.575, 0.56), (0.5, 0.60), (0.425, 0.56)], c * 1.10, line=4)
    p.fill([(0.34, 0.68), (0.43, 0.655), (0.5, 0.67), (0.57, 0.655), (0.66, 0.68), (0.57, 0.735), (0.43, 0.735)], (60, 58, 66), line=4, round_=0)
    p.fill([(0.38, 0.77), (0.62, 0.77), (0.58, 0.87), (0.42, 0.87)], c * 1.02, line=3.4)
    for x, y in ((0.37, 0.20), (0.62, 0.17), (0.70, 0.74), (0.29, 0.72)):
        p.line([(x, y), (x + p.rng.normal(0, 0.05), y + 0.09)], 4, 0.6, shake=1)


def figure(p, stone):
    """A guardian that nobody has finished: the lower half is still the block."""
    c = np.array(stone)
    p.box(0.27, 0.55, 0.46, 0.43, c * 0.98, line=4.5)
    p.fill([(0.31, 0.56), (0.33, 0.40), (0.42, 0.33), (0.58, 0.33), (0.67, 0.40), (0.69, 0.56)], c * 1.05, line=4)
    p.fill([(0.41, 0.33), (0.40, 0.19), (0.45, 0.12), (0.55, 0.12), (0.60, 0.19), (0.59, 0.33), (0.5, 0.37)], c * 1.09, line=4)
    p.fill([(0.38, 0.17), (0.43, 0.09), (0.5, 0.05), (0.57, 0.09), (0.62, 0.17)], c * 0.98, line=3.6)
    for d in (-1, 1):
        p.line([(0.5 + d * 0.018, 0.215), (0.5 + d * 0.065, 0.205)], 5, 2)
        p.line([(0.5 + d * 0.02, 0.28), (0.5 + d * 0.05, 0.33), (0.5 + d * 0.04, 0.40)], 3.4, 1)
        p.line([(0.5 + d * 0.10, 0.42), (0.5 + d * 0.04, 0.50), (0.5, 0.52)], 5, 2)
    p.line([(0.5, 0.22), (0.488, 0.26), (0.51, 0.265)], 3, 1.4)
    p.line([(0.47, 0.295), (0.53, 0.295)], 3.4, 1.4)
    p.line([(0.5, 0.52), (0.5, 0.98)], 1.8, 1.4, tone=150)
    for k in range(5):
        for i in range(4):
            x, y = 0.31 + i * 0.105 + 0.03 * (k % 2), 0.62 + k * 0.07
            p.line([(x, y), (x + 0.045, y + 0.028)], 2.6, 0.6, tone=190)


def chisel(p, stone):
    c = np.array(stone)
    p.box(0.18, 0.22, 0.64, 0.56, c * 0.86, line=5, round_=-0.25)
    for i in range(3):
        for k in range(3):
            if (i, k) in ((1, 1), (2, 0)):
                continue
            p.box(0.20 + i * 0.205, 0.245 + k * 0.178, 0.185, 0.155, c * p.rng.uniform(0.96, 1.08), line=3.4)
    for x, y in ((0.41, 0.43), (0.615, 0.25)):
        for k in range(6):
            p.line([(x + 0.02 + k * 0.028, y + 0.02), (x + 0.005 + k * 0.028, y + 0.14)], 3, 1, tone=200)
    for x in (0.27, 0.48):                                          # wedges, still in the rock
        p.fill([(x - 0.022, 0.155), (x + 0.022, 0.155), (x + 0.010, 0.25), (x - 0.010, 0.25)], IRON, line=3)


def talismans(p, _):
    for x, y, h, t in ((0.28, 0.12, 0.44, -0.05), (0.50, 0.08, 0.52, 0.02), (0.71, 0.14, 0.42, 0.07)):
        w = 0.062
        q = lambda a, b: (x + a * w + b * h * -np.sin(t), y + b * h + a * w * np.sin(t))
        p.fill([q(-1, 0), q(1, 0), q(1.02, 0.97), q(0.4, 1.0), q(-0.98, 0.98)], (244, 222, 150), round_=0.2, line=3)
        p.line([q(-0.6, 0.10), q(0, 0.06), q(0.6, 0.10)], 4, 2)
        for k in range(3):
            o = q(0, 0.24 + k * 0.17)
            p.letter(o[0], o[1], 0.035)
        s = q(0, 0.74)
        p.spiral(s[0], s[1], 0.032, 1.6, 1, 3.4)
        p.line([q(0, 0.78), q(-0.2, 0.86), q(0.1, 0.95)], 4, 1)


def seal(p, _):
    c = (150, 96, 170)
    p.haze(0.5, 0.48, 0.38, 0.38, (206, 160, 220), 0.6)
    t = np.linspace(0, 2 * np.pi, 70)
    for r, w in ((0.33, 6), (0.285, 2.6), (0.15, 4)):
        for a in (0, 1):
            u = t[: 38] + a * np.pi
            p.line(np.stack([0.5 + np.cos(u) * r, 0.48 + np.sin(u) * r], 1), w, w * 0.6, np.array(c) * 0.62)
    for k in range(8):
        a = k * np.pi / 4
        v, n = np.array((np.cos(a), np.sin(a))), np.array((-np.sin(a), np.cos(a)))
        for i in range(3):                                          # the eight signs of the old book
            o = np.array((0.5, 0.48)) + v * (0.185 + i * 0.030)
            for s in ((-1, 1),) if (k >> i) & 1 else ((-1, -0.18), (0.18, 1)):
                p.line([o + n * 0.042 * s[0], o + n * 0.042 * s[1]], 5.5, 4)
    p.line([(0.30, 0.10), (0.42, 0.30), (0.47, 0.42), (0.56, 0.55), (0.60, 0.72), (0.70, 0.90)], 13, 2)
    p.line([(0.33, 0.15), (0.42, 0.30), (0.47, 0.42), (0.56, 0.55), (0.60, 0.72), (0.67, 0.84)], 6, 1, (236, 200, 244))
    p.spiral(0.5, 0.48, 0.10, 1.2, 1, 5)


def chains(p, _):
    def run(a, b, sag):
        n = 13
        t = np.linspace(0, 1, n)
        q = np.stack([mix(a[0], b[0], t), mix(a[1], b[1], t) + sag * 4 * t * (1 - t)], 1)
        for k in range(n - 1):
            m, d = (q[k] + q[k + 1]) / 2, q[k + 1] - q[k]
            l, turn = np.hypot(*d), np.arctan2(d[1], d[0])
            u = np.linspace(0, 2 * np.pi, 18)
            w = 0.018 if k % 2 == 0 else 0.007
            e = np.stack([np.cos(u) * l * 0.68, np.sin(u) * w], 1) @ np.array(((np.cos(turn), np.sin(turn)), (-np.sin(turn), np.cos(turn)))) + m
            p.line(e, 10, 9)
            p.line(e, 5, 4, (170, 172, 186))
    for x, y in ((0.14, 0.16), (0.86, 0.12), (0.14, 0.72), (0.86, 0.76)):
        p.oval(x, y, 0.045, 0.045, IRON, line=4)
        p.oval(x, y, 0.016, 0.016, INK, line=0)
    run((0.14, 0.16), (0.86, 0.76), 0.03)
    run((0.86, 0.12), (0.14, 0.72), 0.05)
    p.box(0.44, 0.40, 0.13, 0.16, GOLD, line=4)
    p.oval(0.505, 0.47, 0.016, 0.016, INK, line=0)
    p.line([(0.505, 0.475), (0.505, 0.52)], 6, 3)


def eyes(p, _):
    for x, y, r, t in ((0.36, 0.34, 0.12, -0.2), (0.66, 0.50, 0.095, 0.3), (0.38, 0.66, 0.075, 0.1), (0.67, 0.22, 0.05, -0.4)):
        c, s = np.cos(t), np.sin(t)
        a = np.linspace(0, np.pi, 12)
        rim = [(-np.cos(u), -np.sin(u) * 0.55) for u in a] + [(np.cos(u), np.sin(u) * 0.48) for u in a[1:-1]]
        q = [(x + (u * c - v * s) * r, y + (u * s + v * c) * r) for u, v in rim]
        p.haze(x, y, r * 1.7, r * 1.4, (90, 60, 96), 0.6)
        p.fill(q, (246, 236, 226), line=5, round_=0.15)
        p.oval(x, y, r * 0.42, r * 0.42, (186, 136, 206), line=3)
        p.oval(x, y, r * 0.12, r * 0.36, INK, line=0)
        for k in range(6):
            u = p.rng.uniform(0, 2 * np.pi)
            o = np.array((x + np.cos(u) * r * 1.05, y + np.sin(u) * r * 0.7))
            p.line([o, o + (np.cos(u) * r * 0.6, np.sin(u) * r * 0.5)], 4, 0.5, shake=0.7)


HUNG = {"crypt": (niche, stele, candles, cobweb), "lair": (claws, bones, ferns, hole), "storm": (bell, scorch, medallion, trickle), "vault": (gear, mask, puppet, lantern),
        "den": (lantern, rack, notices, shelf), "warren": (totem, hands, mushrooms, bones), "hive": (cocoon, eggs, hole, cobweb), "dragon": (claws, eggs, bones, scorch),
        "magma": (lavafall, shards, scorch, hole), "frost": (frozen, trickle, snow, claws), "stone": (face, figure, hole, chisel), "rift": (talismans, seal, chains, eyes)}


def door(p, stone, kind):
    """Two leaves in a frame of the stone around them. A locked one lies behind a bar; a secret one is a slab of the wall that has turned."""
    c = np.array(stone)
    if kind == "secret":
        p.box(0.17, 0.10, 0.66, 0.90, (44, 42, 56), line=5, round_=0)
        p.fill([(0.235, 0.125), (0.80, 0.105), (0.80, 1.0), (0.235, 0.985)], mix(c, np.array((186, 164, 220)), 0.6), line=4.5, round_=0.3)
        for y, cut in ((0.34, 0.50), (0.56, 0.42), (0.78, 0.60)):
            p.line([(0.24, y), (0.80, y - 0.006)], 3.6, 2)
            p.line([(cut, y - 0.21), (cut + 0.004, y - 0.005)], 3.4, 2)
        p.line([(0.55, 0.78), (0.552, 0.99)], 3.4, 2)
        for k in range(4):
            p.line([(0.26 + k * 0.05, 0.995), (0.20 + k * 0.05, 0.975)], 2.4, 0.6, tone=150)
        p.spiral(0.52, 0.45, 0.055, 1.6, 1, 3.6)
        return
    wood = np.array((186, 148, 108) if kind == "door" else (158, 128, 108))
    p.box(0.09, 0.02, 0.82, 0.115, c * 1.02, line=5)                       # lintel
    for x in (0.12, 0.775):
        p.box(x, 0.135, 0.105, 0.865, c, line=4.5)
        for y in (0.42, 0.70):
            p.line([(x, y), (x + 0.105, y + 0.004)], 3, 1.6)
    p.box(0.225, 0.135, 0.55, 0.865, (44, 42, 52), line=3, round_=0)
    for side in (0, 1):
        x = 0.235 + side * 0.268
        p.box(x, 0.15, 0.262, 0.85, wood, line=3.6, round_=0.25)
        for k in (1, 2):
            a = x + k * 0.087
            p.line([(a, 0.155), (a + 0.003, 0.6), (a, 0.995)], 2.6, 1.6)
        for _ in range(12):
            a, b = x + p.rng.uniform(0.02, 0.24), p.rng.uniform(0.2, 0.85)
            p.line([(a, b), (a + p.rng.normal(0, 0.004), b + p.rng.uniform(0.04, 0.12))], 1.6, 0.4, tone=140)
        for y in (0.24, 0.90):
            p.box(x, y, 0.262, 0.042, IRON, line=2.8)
            for k in range(4):
                p.oval(x + 0.035 + k * 0.064, y + 0.021, 0.0105, 0.0105, (206, 208, 216), line=1.8, n=10)
        o = (0.5 + (side * 2 - 1) * 0.062, 0.565)
        p.oval(o[0], o[1], 0.030, 0.030, GOLD, line=2.8)
        t = np.linspace(-0.4, np.pi + 0.4, 24)
        ring = np.stack([o[0] + np.cos(t) * 0.036, o[1] + 0.016 + np.sin(t) * 0.048], 1)
        p.line(ring, 9, 8)
        p.line(ring, 4.5, 4, (226, 200, 140))
    if kind == "locked":
        for x in (0.265, 0.67):
            p.box(x, 0.375, 0.065, 0.115, IRON, line=3.4)
        p.box(0.19, 0.398, 0.62, 0.068, (150, 116, 84), line=4.5)
        p.line([(0.21, 0.43), (0.5, 0.435), (0.79, 0.428)], 2, 0.8, tone=150)
        t = np.linspace(np.pi, 2 * np.pi, 16)
        p.line(np.stack([0.5 + np.cos(t) * 0.052, 0.435 + np.sin(t) * 0.055], 1), 11, 11)
        p.fill([(0.40, 0.43), (0.60, 0.43), (0.615, 0.49), (0.585, 0.555), (0.415, 0.555), (0.385, 0.49)], (236, 198, 110), line=4)
        p.oval(0.5, 0.48, 0.017, 0.017, INK, line=0)
        p.line([(0.5, 0.485), (0.5, 0.53)], 7, 3)


def hung(theme):
    """Four things of the theme above, below them the doors: shut, locked, secret."""
    c = np.array(COLOURS[theme][0], np.float32)
    stone = mix(c / c.max() * 232, 214, 0.40)
    rows = []
    cells = [(f.__name__, lambda p, f=f: f(p, stone)) for f in HUNG[theme]] + [(k, lambda p, k=k: door(p, stone, k)) for k in ("door", "locked", "secret")]
    for name, make in cells:
        p = Hung(theme + name)
        make(p)
        rows.append(p.done())
    rows.append(np.zeros_like(rows[0]))
    return np.concatenate([np.concatenate(rows[:4], 1), np.concatenate(rows[4:], 1)], 0)


def keep(name, picture, quality=84):
    path = OUT / name
    path.parent.mkdir(exist_ok=True)
    Image.fromarray(picture).save(path, quality=quality)
    print(name, picture.shape, path.stat().st_size // 1024, "KB", flush=True)


def main(wanted):
    for theme in COLOURS:
        if wanted and theme not in wanted:
            continue
        for part, make in (("wall", wall), ("floor", ground), ("ceiling", roof), ("stair", steps)):
            keep(f"dungeon/{theme}_{part}.jpg", make(theme))
        if theme in ("crypt", "storm", "vault", "den"):
            keep(f"dungeon/{theme}_trim.jpg", trim(theme))
        keep(f"dungeon/{theme}_things.webp", hung(theme), 82)
    if not wanted or "cave" in wanted:
        for kind in ("rock", "ground", "hewn", "paving"):
            keep(f"rock/{kind}.jpg", cave(kind))


if __name__ == "__main__":
    main(sys.argv[1:])
