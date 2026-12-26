"""The painter's hand of the ink look: strokes, dabs of colour, plants, and old sprites drawn anew with the brush.

Everything here is painted for white ground, with black strokes and pale colours. The window lays the sheet of paper
over the finished picture at the end (``ink.paper``), so colours keep their place and no picture shows an edge.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

SUMI = (34, 32, 40)                 # the ink, a black that leans to blue
SAGE, MOSS, PINE = (178, 200, 166), (158, 182, 148), (138, 164, 150)
STRAW, OCHRE, CLAY = (232, 216, 166), (222, 192, 148), (216, 186, 166)
SKY, SLATE, PLUM, ROSE = (180, 204, 222), (178, 188, 202), (204, 186, 212), (234, 194, 200)
_NOISE = 512

_grain: dict[int, np.ndarray] = {}


def noise(cells: int) -> np.ndarray:
    """Smooth noise from 0 to 1, [512, 512], repeating, with ``cells`` waves in 64 pixels."""
    if cells not in _grain:
        from .art import _noise
        _grain[cells] = _noise(np.random.default_rng(31 + cells), cells, _NOISE).astype(np.float32)
    return _grain[cells]


def over(cells: int, w: int, h: int, dx: int = 0, dy: int = 0) -> np.ndarray:
    """A piece of that noise, w x h, from any place."""
    return noise(cells)[(np.arange(w) + dx)[:, None] % _NOISE, (np.arange(h) + dy)[None, :] % _NOISE]


def step(v: np.ndarray, lo: float, hi: float) -> np.ndarray:
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def pastel(rgb, soft: float = 0.44, low: float = 0.66) -> np.ndarray:
    """Colours turned pale: hardly any of their strength is left, and dark ones become light."""
    c = np.asarray(rgb, np.float32)
    lum = (c @ np.array((0.30, 0.59, 0.11), np.float32))[..., None]
    light = 255 * (low + (0.985 - low) * (lum / 255) ** 0.8)
    reds = np.clip((c[..., :1] - np.maximum(c[..., 1:2], c[..., 2:])) / 160, 0, 1)       # red is kept for blood: what was red is dusty here
    waters = np.clip((np.minimum(c[..., 1:2], c[..., 2:]) - c[..., :1]) / 160, 0, 1)     # and bright turquoise shouts beside ink
    return np.clip(light + (c - lum) * soft * (1 - 0.45 * reds - 0.45 * waters), 0, 255)


def pale(rgb, soft: float = 0.44, low: float = 0.66) -> tuple[int, int, int]:
    return tuple(int(v) for v in pastel(rgb, soft, low))


# ------------------------------------------------------------- pictures ----
def resized(v: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """An array of 0 to 1 brought to another size, softly."""
    s = pygame.surfarray.make_surface(np.repeat((np.clip(v, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2))
    return pygame.surfarray.array3d(pygame.transform.smoothscale(s, size))[..., 0].astype(np.float32) / 255


def blur(v: np.ndarray, shrink: int) -> np.ndarray:
    """Spread out over about ``shrink`` pixels: this is how wet ink runs."""
    w, h = v.shape
    return resized(resized(v, (max(1, w // shrink), max(1, h // shrink))), (w, h))


def picture(rgb: np.ndarray, alpha: np.ndarray, size: tuple[int, int] | None = None) -> pygame.Surface:
    """[x, y, rgb] and its cover from 0 to 1 as a picture, brought to ``size`` without dark seams."""
    if size is not None and size != alpha.shape:
        weighed = pygame.surfarray.make_surface(np.clip(rgb * alpha[..., None], 0, 255).astype(np.uint8))
        rgb = pygame.surfarray.array3d(pygame.transform.smoothscale(weighed, size)).astype(np.float32)
        alpha = resized(alpha, size)
        rgb = rgb / np.maximum(alpha, 1 / 255)[..., None]
    out = pygame.Surface(alpha.shape, pygame.SRCALPHA)
    pygame.surfarray.pixels3d(out)[:] = np.clip(rgb, 0, 255).astype(np.uint8)
    pygame.surfarray.pixels_alpha(out)[:] = (np.clip(alpha, 0, 1) * 255).astype(np.uint8)
    return out


_tips: dict[tuple, pygame.Surface] = {}


def _tip(r: float, colour: tuple, alpha: int) -> tuple[pygame.Surface, float]:
    """The print of a brush tip and half its width. Neighbouring prints of a stroke lie on each other, so each is thinner than the stroke."""
    key = (round(r * 4), colour, alpha // 8)
    if key not in _tips:
        r = max(0.5, key[0] / 4)
        n = int(2 * r) + 3
        g = np.arange(n) + 0.5 - n / 2
        d = np.hypot(g[:, None], g[None, :])
        layers = max(1.0, 2 * r * (2 if r < 2 else 1))
        thin = 1 - (1 - min(0.985, alpha / 255)) ** (1.6 / layers)
        if len(_tips) > 3000:
            _tips.clear()
        _tips[key] = picture(np.full((n, n, 3), colour, np.float32), np.clip(r + 0.5 - d, 0, 1) * min(1, r / 0.5) * thin)
    tip = _tips[key]
    return tip, tip.get_width() / 2


def stroke(layer: pygame.Surface, points, wide: float, thin: float, rng, dry: float = 0.0, colour: tuple = SUMI, alpha: int = 235,
           hidden=None) -> None:
    """One pull of the brush through ``points``: it starts ``wide``, ends ``thin``, swells a little on its way and skips
    where it runs ``dry``. ``hidden(x, y)`` tells where something stands before it."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    whole, done, wave = max(1e-6, sum(lengths)), 0.0, rng.uniform(0, 6)
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        many = max(1, round(length) * (2 if wide < 4 else 1))         # whole prints per pixel, or the line shows beads
        for k in range(many):
            t = k / many
            share = (done + t * length) / whole
            if dry and rng.random() < dry * (0.3 + share):
                continue
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            if hidden is not None and hidden(x, y):
                continue
            r = (wide + (thin - wide) * share) / 2 * (1 + 0.16 * math.sin(wave + share * 9))
            tip, half = _tip(r, colour, alpha)
            layer.blit(tip, (round(x - half), round(y - half)))
        done += length


_dabs: dict[tuple, pygame.Surface] = {}


def dab(layer: pygame.Surface, x: float, y: float, r: float, colour: tuple, alpha: int = 200, flat: float = 1.0, seed: int = 0) -> None:
    """A drop of thinned colour: ragged at its rim, where the pigment gathers."""
    w, h = max(3, int(r * 2.4)), max(3, int(r * 2.4 * flat))
    key = (w, h, colour, alpha, seed % 7)
    if key not in _dabs:
        gx, gy = (np.arange(w)[:, None] + 0.5) / w * 2 - 1, (np.arange(h)[None, :] + 0.5) / h * 2 - 1
        d = np.hypot(gx, gy) * 1.2 + (over(12, w, h, seed % 7 * 61) - 0.5) * 0.7
        cover = step(1 - d, 0, 0.16) * (0.80 + 0.32 * step(d, 0.55, 0.95))
        if len(_dabs) > 1500:
            _dabs.clear()
        _dabs[key] = picture(np.full((w, h, 3), colour, np.float32), cover * alpha / 255)
    layer.blit(_dabs[key], (x - w / 2, y - h / 2))


class Sketch:
    """A small sheet to paint a picture on, in coordinates from 0 to 1. It is worked on larger than it is shown."""

    def __init__(self, size: int, seed: int = 0, tall: float = 1.0):
        self.size = size, int(size * tall)
        self.n = max(96, min(384, 3 * size))
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.layer = pygame.Surface((self.n, int(self.n * tall)), pygame.SRCALPHA)
        self.fine = max(1.0, self.n / size * 1.15) / self.n          # the thinnest line that still shows

    def line(self, points, wide: float, thin: float | None = None, colour: tuple = SUMI, alpha: int = 235, dry: float = 0.0) -> None:
        n, thin = self.n, wide if thin is None else thin
        stroke(self.layer, [(x * n, y * n) for x, y in points], max(wide, self.fine) * n, max(thin, self.fine * 0.7) * n, self.rng, dry, colour, alpha)

    def dab(self, x: float, y: float, r: float, colour: tuple, alpha: int = 200, flat: float = 1.0) -> None:
        dab(self.layer, x * self.n, y * self.n, r * self.n, colour, alpha, flat, int(self.rng.integers(99)))

    def patch(self, points, colour: tuple, alpha: int = 255) -> None:
        pygame.draw.polygon(self.layer, (*colour, alpha), [(x * self.n, y * self.n) for x, y in points])

    def done(self) -> pygame.Surface:
        rgb = pygame.surfarray.array3d(self.layer).astype(np.float32)
        alpha = pygame.surfarray.array_alpha(self.layer).astype(np.float32) / 255
        tooth = np.clip(0.62 + 0.75 * over(40, *alpha.shape, self.seed * 37), 0.55, 1)
        return picture(rgb, alpha * tooth, self.size)


# ------------------------------------------------- the old sprites anew ----
def _cast(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Where an old sprite holds the shadow it throws: a solid black patch that reaches its outer edge."""
    black = (alpha > 0.5) & (rgb.max(axis=2) < 10)
    near = lambda m: np.pad(m, 1)[1:-1, :-2] | np.pad(m, 1)[1:-1, 2:] | np.pad(m, 1)[:-2, 1:-1] | np.pad(m, 1)[2:, 1:-1] | m
    core = ~near(near(alpha <= 0.5)) & ~near(~black & (alpha > 0.5)) & black | (black & ~near(~black & (alpha > 0.5)))
    grown = core & (np.arange(len(core))[None, :] >= len(core) // 3)       # it lies on the ground, not in the hair
    return near(grown) & black if grown.sum() > 5 else np.zeros_like(black)


def brushed(image: pygame.Surface, size: int, tint: tuple | None = None) -> pygame.Surface:
    """A small pixel picture painted with the brush: its shape rounded off, an outline that swells and thins, black
    where it was dark, and inside a thin wash of its colours that does not quite keep to the lines."""
    cast = _cast(pygame.surfarray.array3d(image), pygame.surfarray.array_alpha(image) / 255)
    big = image
    if cast.any():
        big = image.copy()
        big.lock()
        for x, y in np.argwhere(cast).tolist():
            big.set_at((x, y), (0, 0, 0, 0))
        big.unlock()
    while big.get_width() < 256:
        big = pygame.transform.scale2x(big)                 # rounds the stairs of slanted lines while it doubles
    r = max(96, min(384, size * (3 if size < 64 else 2)))
    alpha = pygame.surfarray.array_alpha(big).astype(np.float32) / 255
    rgb = pygame.surfarray.array3d(big).astype(np.float32) * (alpha > 0.5)[..., None]
    if tint is not None:
        rgb *= np.array(tint, np.float32) / 255
    seen = np.maximum(blur(alpha, 8), 0.02)
    wash = np.stack([blur(rgb[..., k] / 255, 8) / seen for k in range(3)], 2) * 255       # colour runs a little
    lum = rgb @ np.array((0.30, 0.59, 0.11), np.float32) / 255 + (1 - alpha) * 0.6
    to = (r, r)
    a, dark = resized(blur(alpha, 6), to), resized(blur(1 - lum, 5 if size > 40 else 3), to)
    wash = np.stack([resized(wash[..., k] / 255, to) for k in range(3)], 2) * 255
    seed = int(alpha.sum()) % 400
    slow, tooth = over(7, r, r, seed), over(40, r, r, seed)
    a = a + (slow - 0.5) * 0.10
    body = step(a, 0.36, 0.52)
    line = max(1.4, r / size * 1.05 + r * 0.004)                # thickness of the outline while working
    gx, gy = np.gradient(blur(a, max(2, int(line))))
    steep = np.hypot(gx, gy)
    heavy = np.where(steep > 1e-4, -(gx + gy) / np.maximum(steep, 1e-4), 0)        # more ink on the side away from the light
    width = line * (0.72 + 0.62 * heavy + 1.1 * (slow - 0.5))
    away = np.abs(a - 0.44) / np.maximum(steep, 1e-3)
    rim = step(width - away, -0.6, 0.9) * (steep > 0.4 / r)
    ex, ey = np.gradient(dark)
    inner = step(np.hypot(ex, ey) * r / 96, 0.05, 0.13) * body * 0.70
    black = step(dark, 0.80, 0.93) * body * 0.88
    ink = np.clip(1 - (1 - rim * 0.94) * (1 - inner) * (1 - black), 0, 1) * np.clip(0.55 + 0.9 * tooth, 0.6, 1)
    colour = pastel(np.clip(wash, 0, 255), 0.46, 0.64)
    light = step(over(5, r, r, seed + 90), 0.45, 0.8)[..., None] * 0.55       # bare paper where the wash did not reach
    colour = colour * (1 - light) + 255 * light
    out = colour * (1 - ink[..., None]) + np.array(SUMI, np.float32) * ink[..., None]
    cover = np.maximum(body, rim * 0.95)
    if cast.any():                                          # the shadow is a thin wash on the ground
        shade = resized(blur(resized(cast.astype(np.float32), (256, 256)), 14), to) * (1 - cover) * 0.30
        edge = np.minimum(np.arange(r), np.arange(r)[::-1]) / (0.10 * r)
        shade *= np.clip(np.minimum(edge[:, None], edge[None, :]), 0, 1)
        out = np.where((cover > 0.02)[..., None], out, np.array(SUMI, np.float32))
        cover = cover + shade
    return picture(out, cover, (size, size))


# --------------------------------------------------------------- plants ----
def _cloud(s: Sketch, x: float, y: float, r: float, colour: tuple, dots: int = 9) -> None:
    """A pad of leaves: a wash, then the points of a nearly dry brush, denser on the shaded side."""
    for _ in range(3):
        s.dab(x + s.rng.uniform(-0.4, 0.4) * r, y + s.rng.uniform(-0.25, 0.25) * r, r * s.rng.uniform(0.7, 0.95), colour, 205, 0.72)
    for _ in range(dots):
        t, d = s.rng.uniform(0, 2 * math.pi), r * s.rng.uniform(0.3, 1.0)
        s.dab(x + math.cos(t) * d, y + math.sin(t) * d * 0.62 + r * 0.12, r * s.rng.uniform(0.10, 0.22), SUMI, int(s.rng.uniform(120, 225)), 0.8)


def _spruce(s: Sketch, colour: tuple = PINE) -> None:
    s.line([(0.5, 0.94), (0.505, 0.5), (0.5, 0.08)], 0.045, 0.012)
    for k in range(6):
        y, wide = 0.22 + 0.115 * k, 0.09 + 0.055 * k
        s.dab(0.5, y + 0.01, wide * 0.95, colour, 190, 0.5)
        for side in (-1, 1):
            w = wide * s.rng.uniform(0.85, 1.12)
            s.line([(0.5, y - 0.05), (0.5 + side * w * 0.55, y), (0.5 + side * w, y + 0.045)], 0.034, 0.010, alpha=int(s.rng.uniform(190, 245)), dry=0.12)


def _pine(s: Sketch) -> None:
    lean = 1 if s.seed % 2 else -1
    trunk = [(0.5, 0.95), (0.5 + 0.05 * lean, 0.72), (0.5 - 0.06 * lean, 0.48), (0.5 + 0.03 * lean, 0.22)]
    s.line(trunk, 0.075, 0.025, dry=0.10)
    s.line([(0.5 - 0.05 * lean, 0.5), (0.5 - 0.26 * lean, 0.44)], 0.03, 0.012)
    s.line([(0.5 + 0.03 * lean, 0.62), (0.5 + 0.27 * lean, 0.58)], 0.03, 0.012)
    for x, y, r in ((0.03, 0.18, 0.19), (-0.27, 0.40, 0.17), (0.28, 0.53, 0.17), (0.16, 0.31, 0.15)):
        x = 0.5 + x * lean
        s.dab(x, y, r, PINE, 215, 0.55), s.dab(x + 0.03, y - 0.01, r * 0.8, MOSS, 190, 0.5)
        for k in range(7):                                # needles stand up from the pad
            at = x + r * (k / 3 - 1) * 0.9
            s.line([(at, y + 0.045), (at + (k - 3) * 0.006, y - 0.035)], 0.020, 0.008, alpha=220)


def _leafy(s: Sketch, colour: tuple, second: tuple | None = None) -> None:
    s.line([(0.49, 0.95), (0.51, 0.72), (0.47, 0.52)], 0.062, 0.03, dry=0.08)
    s.line([(0.505, 0.70), (0.64, 0.50)], 0.03, 0.012)
    s.line([(0.49, 0.62), (0.33, 0.48)], 0.026, 0.010)
    for x, y, r in ((0.5, 0.24, 0.23), (0.30, 0.40, 0.19), (0.70, 0.40, 0.19), (0.5, 0.45, 0.17)):
        _cloud(s, x + s.rng.uniform(-0.03, 0.03), y + s.rng.uniform(-0.03, 0.03), r, second if second and s.rng.random() < 0.5 else colour)


def _birch(s: Sketch) -> None:
    s.patch([(0.465, 0.95), (0.48, 0.2), (0.52, 0.2), (0.545, 0.95)], (252, 252, 250))
    s.line([(0.465, 0.95), (0.48, 0.2)], 0.016, 0.010)
    s.line([(0.545, 0.95), (0.52, 0.2)], 0.024, 0.012)
    for y in (0.86, 0.75, 0.66, 0.56):
        s.line([(0.475, y), (0.515, y + 0.008)], 0.022, 0.010)
    for x, y, r in ((0.5, 0.18, 0.18), (0.34, 0.33, 0.15), (0.67, 0.31, 0.16)):
        _cloud(s, x, y, r, (204, 216, 178), 6)


def _willow(s: Sketch) -> None:
    s.line([(0.5, 0.95), (0.52, 0.65), (0.47, 0.32)], 0.07, 0.03, dry=0.1)
    s.dab(0.5, 0.26, 0.26, SAGE, 190, 0.6)
    for k in range(13):
        x = 0.16 + 0.056 * k
        top = 0.20 + 0.5 * (x - 0.5) ** 2
        s.line([(0.5 + (x - 0.5) * 0.6, top), (x, top + 0.14), (x + s.rng.uniform(-0.02, 0.02), s.rng.uniform(0.58, 0.8))], 0.014, 0.008,
               MOSS if k % 3 == 0 else SUMI, 190, 0.18)


def _bare(s: Sketch) -> None:
    s.line([(0.5, 0.95), (0.47, 0.66), (0.53, 0.42), (0.5, 0.12)], 0.085, 0.014, dry=0.18)
    for a, b, c in (((0.48, 0.68), (0.30, 0.52), (0.18, 0.50)), ((0.52, 0.5), (0.70, 0.36), (0.78, 0.20)), ((0.52, 0.36), (0.38, 0.24), (0.34, 0.12)),
                    ((0.68, 0.38), (0.82, 0.38), (0.88, 0.34)), ((0.32, 0.53), (0.26, 0.40), (0.2, 0.36))):
        s.line([a, b, c], 0.032, 0.009, dry=0.12)


def _palm(s: Sketch) -> None:
    s.line([(0.46, 0.95), (0.49, 0.65), (0.55, 0.36)], 0.055, 0.03, dry=0.15)
    for dx, dy in ((-0.34, 0.10), (-0.30, -0.08), (-0.14, -0.22), (0.10, -0.24), (0.27, -0.10), (0.33, 0.10), (0.16, 0.2), (-0.16, 0.2)):
        mid = (0.55 + dx * 0.55, 0.34 + dy * 0.6 - 0.08)
        s.line([(0.55, 0.35), mid, (0.55 + dx, 0.36 + dy)], 0.075, 0.02, MOSS, 215)
        s.line([(0.55, 0.35), mid, (0.55 + dx, 0.36 + dy)], 0.026, 0.008, dry=0.15)


def _cactus(s: Sketch) -> None:
    for pts, w in (([(0.5, 0.94), (0.5, 0.2)], 0.17), ([(0.5, 0.62), (0.28, 0.6), (0.27, 0.38)], 0.10), ([(0.5, 0.52), (0.72, 0.5), (0.73, 0.28)], 0.10)):
        s.line(pts, w + 0.035, w + 0.03), s.line(pts, w - 0.01, w - 0.015, SAGE, 255)
    for x in (0.47, 0.53):
        s.line([(x, 0.9), (x, 0.24)], 0.010, 0.008, dry=0.35)


def _cap(s: Sketch, colour: tuple) -> None:
    s.line([(0.42, 0.95), (0.45, 0.5)], 0.018, 0.012), s.line([(0.58, 0.95), (0.55, 0.5)], 0.026, 0.014)
    s.patch([(0.43, 0.94), (0.46, 0.45), (0.54, 0.45), (0.57, 0.94)], (250, 248, 244))
    rim = [(0.5 + 0.36 * math.cos(t), 0.46 - 0.32 * math.sin(t)) for t in np.linspace(0, math.pi, 12)]
    s.patch(rim, (252, 250, 248)), s.dab(0.5, 0.31, 0.27, colour, 230, 0.6)
    s.line(rim[::-1], 0.03, 0.02), s.line([(0.14, 0.46), (0.5, 0.52), (0.86, 0.46)], 0.022, 0.018)
    for x, y in ((0.4, 0.3), (0.58, 0.26), (0.66, 0.38), (0.32, 0.41)):
        s.dab(x, y, 0.035, (255, 255, 255), 230, 0.7)


def _shrub(s: Sketch, colour: tuple) -> None:
    for x in (0.38, 0.5, 0.63):
        s.line([(0.5, 0.9), (x, 0.55)], 0.022, 0.010)
    for x, y, r in ((0.32, 0.58, 0.19), (0.66, 0.56, 0.20), (0.5, 0.42, 0.20)):
        _cloud(s, x, y, r, colour, 8)


def _blades(s: Sketch, count: int, high: float, colour: tuple, heads: bool = False) -> None:
    for k in range(count):
        x, lean = 0.5 + (k - (count - 1) / 2) * 0.07, (k - (count - 1) / 2) * 0.10 + s.rng.uniform(-0.04, 0.04)
        top = 0.9 - high * s.rng.uniform(0.75, 1.0)
        pts = [(x, 0.9), (x + lean * 0.35, (0.9 + top) / 2), (x + lean, top)]
        s.line(pts, 0.05, 0.02, colour, 180)
        s.line(pts, 0.028, 0.008, alpha=215)
        if heads:
            s.line([(x + lean, top - 0.02), (x + lean * 1.1, top + 0.12)], 0.05, 0.03, OCHRE if k % 2 else SUMI, 235)


def _flower(s: Sketch, colour: tuple) -> None:
    for x, y in ((0.5, 0.36), (0.3, 0.52), (0.71, 0.5)):
        s.line([(0.5, 0.92), ((0.5 + x) / 2, 0.72), (x, y)], 0.022, 0.010, alpha=200)
        for t in np.linspace(0, 2 * math.pi, 6)[:5]:
            s.dab(x + 0.075 * math.cos(t), y + 0.07 * math.sin(t), 0.075, colour, 235)
        s.dab(x, y, 0.035, SUMI, 220)


def _ground(s: Sketch, colour: tuple, caps: bool = False) -> None:
    if caps:
        for x, y, r in ((0.36, 0.62, 0.15), (0.64, 0.56, 0.18), (0.52, 0.78, 0.12)):
            s.line([(x, y + r * 1.5), (x, y)], 0.045, 0.03, alpha=200)
            s.dab(x, y, r * 1.12, SUMI, 230, 0.6), s.dab(x, y - 0.008, r * 0.86, colour, 255, 0.55)
        return
    for _ in range(4):
        s.dab(s.rng.uniform(0.25, 0.75), s.rng.uniform(0.6, 0.85), 0.17, colour, 170, 0.5)
    for _ in range(9):
        s.dab(s.rng.uniform(0.18, 0.82), s.rng.uniform(0.55, 0.88), 0.026, SUMI, 190)


def plant(shape: str, size: int, colour: tuple | None = None, seed: int = 0) -> pygame.Surface:
    """A plant by the name of its old picture, such as "tree_conifer"; each has a few ways to grow."""
    s = Sketch(size, seed)
    if shape == "tree_conifer":
        _pine(s) if seed % 4 == 3 else _spruce(s)
    elif shape == "pine":
        _pine(s)
    elif shape == "tree_gold":
        _leafy(s, STRAW, OCHRE)
    elif shape == "tree_broad2":
        _leafy(s, (196, 208, 164), SAGE)
    elif shape == "tree_pale":
        _birch(s)
    elif shape == "tree_blossom":
        _leafy(s, ROSE, (242, 212, 216))
    elif shape == "tree_wet":
        _willow(s)
    elif shape == "tree_dead":
        _bare(s)
    elif shape == "tree_palm":
        _palm(s)
    elif shape == "tree_cactus":
        _cactus(s)
    elif shape == "tree_fungus":
        _cap(s, colour or PLUM)
    elif shape.startswith("tree"):
        _leafy(s, SAGE, MOSS)
    elif shape.startswith("shrub"):
        _shrub(s, colour or (SAGE if shape == "shrub" else MOSS))
    elif shape == "reed":
        _blades(s, 5, 0.72, STRAW, True)
    elif shape == "flower":
        _flower(s, colour or ROSE)
    elif shape == "fungus":
        _ground(s, colour or CLAY, True)
    elif shape == "moss":
        _ground(s, MOSS)
    else:
        _blades(s, 5, 0.45, SAGE)
    return s.done()


# ------------------------------------------------------- dungeon things ----
def _chest(s: Sketch, opened: bool) -> None:
    wood, dark = (226, 200, 168), (196, 164, 132)
    s.dab(0.54, 0.93, 0.46, (150, 150, 162), 120, 0.16)
    top = 0.5
    s.patch([(0.1, top), (0.9, top), (0.87, 0.93), (0.13, 0.93)], wood)
    s.dab(0.72, 0.78, 0.17, dark, 150, 0.8)
    if opened:
        s.patch([(0.1, top), (0.15, 0.36), (0.85, 0.36), (0.9, top)], (66, 60, 62))
        s.patch([(0.15, 0.36), (0.17, 0.12), (0.83, 0.12), (0.85, 0.36)], dark)
        s.line([(0.15, 0.36), (0.16, 0.12), (0.84, 0.11), (0.85, 0.36)], 0.045, 0.035)
        s.line([(0.1, top), (0.15, 0.36), (0.85, 0.36), (0.9, top)], 0.035, 0.03)
    else:
        lid = [(0.1, top), (0.12, 0.34), (0.24, 0.22), (0.5, 0.19), (0.76, 0.22), (0.88, 0.34), (0.9, top)]
        s.patch(lid, wood), s.dab(0.4, 0.29, 0.2, (244, 228, 204), 170, 0.35)
        s.line(lid, 0.05, 0.04, dry=0.05)
    for y in (0.66, 0.8):
        s.line([(0.15, y), (0.4, y + 0.01), (0.85, y)], 0.012, 0.008, alpha=130, dry=0.2)
    for x in (0.27, 0.73):
        s.line([(x, top if opened else 0.23), (x, 0.92)], 0.055, 0.05)
    s.line([(0.09, top), (0.91, top)], 0.05, 0.055)
    s.line([(0.1, top), (0.13, 0.94), (0.87, 0.94), (0.9, top)], 0.05, 0.045)
    if not opened:
        s.patch([(0.43, 0.46), (0.57, 0.46), (0.56, 0.63), (0.44, 0.63)], (232, 206, 140))
        s.line([(0.43, 0.46), (0.57, 0.46), (0.56, 0.63), (0.44, 0.63), (0.43, 0.46)], 0.025, 0.022)
        s.line([(0.5, 0.52), (0.5, 0.58)], 0.03, 0.02)


def _fountain(s: Sketch, dry: bool) -> None:
    rock, shade, water = (236, 236, 241), (188, 190, 204), (206, 206, 210) if dry else (178, 206, 226)
    loop = lambda y, rx, ry, a=0.0, b=2 * math.pi: [(0.5 + rx * math.cos(t), y + ry * math.sin(t)) for t in np.linspace(a, b, 20)]
    s.dab(0.52, 0.93, 0.46, (150, 150, 162), 120, 0.16)
    s.patch(loop(0.62, 0.43, 0.13, 0, math.pi) + loop(0.80, 0.36, 0.13, math.pi, 0), rock)
    s.patch(loop(0.80, 0.36, 0.13), rock), s.dab(0.7, 0.8, 0.15, shade, 170, 0.7)
    s.patch(loop(0.62, 0.43, 0.13), rock), s.patch(loop(0.62, 0.36, 0.095), water)
    s.patch([(0.44, 0.64), (0.46, 0.3), (0.54, 0.3), (0.56, 0.64)], rock), s.line([(0.535, 0.34), (0.55, 0.62)], 0.03, 0.03, shade)
    s.line([(0.45, 0.32), (0.43, 0.65)], 0.03, 0.035), s.line([(0.55, 0.32), (0.57, 0.65)], 0.03, 0.035)
    s.patch(loop(0.28, 0.21, 0.06, 0, math.pi), rock), s.patch(loop(0.28, 0.21, 0.055), water)
    s.line(loop(0.28, 0.21, 0.055), 0.026, 0.026), s.line([(0.29, 0.29), (0.38, 0.37), (0.5, 0.39), (0.62, 0.37), (0.71, 0.29)], 0.035, 0.03)
    s.line(loop(0.62, 0.36, 0.095), 0.014, 0.014, alpha=170), s.line(loop(0.62, 0.43, 0.13, math.pi, 2 * math.pi), 0.03, 0.03)
    s.line(loop(0.62, 0.43, 0.13, 0, math.pi), 0.045, 0.045, dry=0.04)
    s.line([(0.07, 0.62), (0.12, 0.78), (0.2, 0.88), (0.5, 0.94), (0.8, 0.88), (0.88, 0.78), (0.93, 0.62)], 0.05, 0.05, dry=0.04)
    if not dry:
        blue = (92, 132, 168)
        s.line([(0.5, 0.27), (0.5, 0.1)], 0.02, 0.014, blue)
        for side in (-1, 1):
            s.line([(0.5, 0.11), (0.5 + 0.09 * side, 0.09), (0.5 + 0.13 * side, 0.24)], 0.018, 0.012, blue)
            s.line([(0.5 + 0.2 * side, 0.3), (0.5 + 0.25 * side, 0.42), (0.5 + 0.26 * side, 0.58)], 0.02, 0.014, blue)
            s.line([(0.5 + 0.2 * side - 0.05, 0.655), (0.5 + 0.2 * side + 0.05, 0.655)], 0.012, 0.01, blue)


def _trap(s: Sketch) -> None:
    s.patch([(0.2, 0.62), (0.8, 0.62), (0.96, 0.92), (0.04, 0.92)], (206, 206, 214))
    s.patch([(0.27, 0.67), (0.73, 0.67), (0.84, 0.87), (0.16, 0.87)], (74, 72, 84))
    s.line([(0.2, 0.62), (0.8, 0.62), (0.96, 0.92), (0.04, 0.92), (0.2, 0.62)], 0.035, 0.035)
    for x, foot, top in ((0.34, 0.72, 0.36), (0.5, 0.71, 0.28), (0.66, 0.72, 0.36), (0.26, 0.85, 0.46), (0.5, 0.86, 0.4), (0.74, 0.85, 0.46)):
        s.patch([(x - 0.05, foot), (x, top), (x + 0.05, foot)], (240, 240, 245))
        s.line([(x - 0.05, foot), (x, top)], 0.02, 0.016), s.line([(x + 0.05, foot), (x, top)], 0.032, 0.018)


THINGS = {"chest": lambda s: _chest(s, False), "chest_open": lambda s: _chest(s, True), "fountain": lambda s: _fountain(s, False),
          "fountain_dry": lambda s: _fountain(s, True), "trap": _trap}


def thing(name: str, size: int) -> pygame.Surface:
    """What stands in a dungeon, one of ``THINGS``."""
    s = Sketch(size, 5)
    THINGS[name](s)
    return s.done()
