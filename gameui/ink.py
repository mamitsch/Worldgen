"""A first try at the look of a Japanese ink painting (sumi-e), switched with F10.

    ink.wash(screen, area)              # repaint what a map view has just drawn there, in ink on paper

It paints nothing of its own: it takes the finished picture of the retro look and lays it out again as a wash of
thinned ink with brush lines along the edges, on warm paper. Light ground is left as bare paper, the way such a
painting leaves most of the sheet empty. Only strong reds survive as vermilion. The pictures themselves are still
pixel art underneath; ``world_scroll`` shows the other way, a map drawn with brush strokes from the start.
"""
from __future__ import annotations

import math
import zlib

import numpy as np
import pygame

from worldgen.stages.biomes import Biome

from . import art

PAPER = (236, 227, 205)
SUMI = (34, 32, 40)                 # the ink, a black that leans to blue
VERMILION = (196, 52, 38)
_FADE = 18                          # the picture runs out into the paper this far from its edge

_paper: dict[tuple, tuple] = {}
_last: tuple | None = None          # the picture last washed and what came of it
_range = [0.05, 0.85]               # the darkest and the lightest tone of the scene, followed slowly


def _sheet(w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The paper [x, y, rgb], how much the ink grains on it, and how far the picture has faded at the edge."""
    if (w, h) not in _paper:
        _paper.clear()
        rng = np.random.default_rng(31)
        tile = lambda v: np.tile(v, (w // len(v) + 1, h // len(v) + 1))[:w, :h]
        cloud, fibre = tile(art._noise(rng, 3, 256)), tile(art._noise(rng, 40, 256))
        long = tile(np.repeat(art._noise(rng, 48, 256)[:, ::8], 8, 1))        # fibres that run along the sheet
        tone = 0.965 + 0.05 * cloud + 0.022 * (fibre - 0.5) + 0.02 * (long - 0.5)
        paper = np.clip(np.array(PAPER, np.float32) * tone[..., None], 0, 255)
        grain = 0.80 + 0.40 * (0.6 * fibre + 0.4 * cloud)
        x, y = np.arange(w, dtype=np.float32)[:, None], np.arange(h, dtype=np.float32)[None, :]
        rim = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) + (cloud - 0.5) * 26 + (fibre - 0.5) * 8
        _paper[(w, h)] = paper, grain.astype(np.float32), np.clip(rim / _FADE, 0, 1).astype(np.float32)
    return _paper[(w, h)]


def _soft(v: np.ndarray, shrink: int, size: tuple[int, int], blur: int = 0) -> np.ndarray:
    """``v`` (0 to 1) made ``shrink`` times smaller and spread out again: this is how wet ink runs."""
    w, h = v.shape[0] // shrink * shrink, v.shape[1] // shrink * shrink
    small = v[:w, :h].reshape(w // shrink, shrink, h // shrink, shrink).mean(axis=(1, 3))
    for _ in range(blur):
        small = (small + np.roll(small, 1, 0) + np.roll(small, -1, 0) + np.roll(small, 1, 1) + np.roll(small, -1, 1)) / 5
    grey = np.repeat((np.clip(small, 0, 1) * 255).astype(np.uint8)[..., None], 3, 2)
    return pygame.surfarray.array3d(pygame.transform.smoothscale(pygame.surfarray.make_surface(grey), size))[..., 0] / np.float32(255)


def _step(v: np.ndarray, lo: float, hi: float) -> np.ndarray:
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def painted(rgb: np.ndarray, span: tuple | str | None = None) -> np.ndarray:
    """A picture [x, y, rgb] in ink on paper. ``span``: the tones that count as full ink and as bare paper; without
    it the scene's own darkest and lightest tones do, so that most of a landscape stays paper. "dim" keeps more
    ink on the sheet, for a place without daylight."""
    w, h = rgb.shape[:2]
    paper, grain, rim = _sheet(w, h)
    src = rgb.astype(np.float32)
    lum = (src @ np.array((0.30, 0.59, 0.11), np.float32)) / 255
    if span == "dim":                                     # a dungeon: measured against its own walls, light or dark
        middle = float(np.median(lum[::4, ::4]))
        span = 0.45 * middle, 1.25 * middle
    if span is None:
        lo, hi = np.percentile(lum[::4, ::4], (2, 92))
        _range[0] += 0.3 * (lo - _range[0])               # a step on the map must not make the whole sheet flicker
        _range[1] += 0.3 * (max(hi, lo + 0.2) - _range[1])
        span = _range
    v = np.clip((lum - span[0]) / (span[1] - span[0]), 0, 1)

    # the wash: three dilutions of ink with soft borders; the lightest third of the scene stays paper
    wet = 1 - _soft(v, 4, (w, h), blur=1)
    wash = 0.16 * _step(wet, 0.22, 0.34) + 0.22 * _step(wet, 0.48, 0.60) + 0.30 * _step(wet, 0.74, 0.88)
    pool = np.clip(np.abs(wet - (1 - _soft(v, 8, (w, h), blur=2))) * 2.2, 0, 0.22)      # ink gathers where a wash ends
    wash = (wash + pool * (wet > 0.2)) * grain

    # the brush: lines where the scene has an edge, breaking up where the brush runs dry
    half = _soft(v, 2, (w, h))
    gx, gy = np.zeros_like(half), np.zeros_like(half)
    gx[1:-1] = half[2:] - half[:-2]
    gy[:, 1:-1] = half[:, 2:] - half[:, :-2]
    line = _step(np.hypot(gx, gy), 0.10, 0.30) * np.clip(1.5 * grain - 0.55, 0.25, 1.0)
    dark = _step(1 - v, 0.86, 0.98) * 0.5                 # what was nearly black is laid in with a full brush

    ink = (1 - (1 - wash) * (1 - 0.92 * line) * (1 - dark)) * rim
    # a breath of the colour stays in the thin washes, as in a painting with light colours
    hue = src / np.maximum(src.max(axis=2, keepdims=True), 1) * 255
    tint = np.array(SUMI, np.float32) * 0.80 + hue * 0.20 * (1 - line[..., None])
    out = paper * (1 - ink[..., None]) + tint * ink[..., None]
    red = (src[..., 0] > 150) & (src[..., 0] > 1.9 * src[..., 1]) & (src[..., 0] > 1.9 * src[..., 2])
    out[red] = out[red] * 0.25 + np.array(VERMILION, np.float32) * 0.75
    return np.clip(out, 0, 255).astype(np.uint8)


def seal(size: int = 26) -> pygame.Surface:
    """The painter's red seal: the sign for mountain, cut in stone."""
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.rect(out, (*VERMILION, 225), out.get_rect(), border_radius=3)
    u = size / 13
    box = lambda x, y, bw, bh: pygame.draw.rect(out, (*PAPER, 235), (round(x * u), round(y * u), max(1, round(bw * u)), max(1, round(bh * u))))
    box(6, 2.5, 1.3, 7.5), box(3, 5.5, 1.2, 4.5), box(9, 5.5, 1.2, 4.5), box(3, 9.5, 7.2, 1.3)
    rng = np.random.default_rng(2)
    alpha = pygame.surfarray.pixels_alpha(out)
    alpha[rng.random((size, size)) > 0.93] = 60           # worn stone prints unevenly
    del alpha
    return out


def sheet(picture: pygame.Surface, span: tuple | str | None = None) -> pygame.Surface:
    """A picture in ink, with the seal in its corner."""
    done = pygame.surfarray.make_surface(painted(pygame.surfarray.array3d(picture), span))
    done.blit(seal(), (14, 44))
    return done


def wash(screen: pygame.Surface, area: pygame.Rect) -> None:
    """Repaint ``area`` of the screen in ink. The same picture is not worked out twice."""
    global _last
    area = area.clip(screen.get_rect())
    if area.w < 32 or area.h < 32:
        return
    part = screen.subsurface(area)
    rgb = pygame.surfarray.array3d(part)
    mark = (area.size, zlib.adler32(rgb))
    if _last is None or _last[0] != mark:
        _last = mark, sheet(part)
    part.blit(_last[1], (0, 0))


# ------------------------------------------------------- the world map ----
# This one is not a wash over pixel art: it is painted from the world's data with brush strokes.
_B = Biome
# biome -> how much ink its wash holds, and the colour mixed into it
_WASH = {_B.GLACIER: (0.03, (96, 120, 150)), _B.TUNDRA: (0.07, (96, 110, 124)), _B.MOUNTAIN: (0.20, SUMI), _B.DESERT_SAND: (0.07, (168, 124, 70)),
         _B.DESERT_ROCK: (0.12, (140, 104, 76)), _B.BADLANDS: (0.16, (140, 84, 62)), _B.GRASSLAND: (0.08, (86, 104, 70)),
         _B.SAVANNA: (0.10, (130, 116, 66)), _B.SHRUBLAND: (0.11, (92, 100, 70)), _B.HILLS: (0.13, (76, 88, 70)), _B.MARSH: (0.16, (64, 84, 80)),
         _B.SWAMP: (0.22, (50, 66, 62)), _B.MANGROVE: (0.22, (50, 70, 62)), _B.FOREST_CONIFER: (0.27, (40, 58, 54)),
         _B.FOREST_BROADLEAF: (0.24, (48, 66, 50)), _B.TAIGA: (0.22, (48, 62, 66)), _B.JUNGLE: (0.31, (36, 60, 46))}
_SEA = (58, 78, 108)
_TILE = 16


def _grow(grid: np.ndarray, n: int) -> np.ndarray:
    """A grid of tiles [x, y] or [x, y, rgb] as a soft picture with ``n`` pixels per tile, values as before."""
    flat = grid.ndim == 2
    rgb = np.repeat(grid[..., None], 3, 2) if flat else grid
    big = pygame.transform.smoothscale(pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8)),
                                       (grid.shape[0] * n, grid.shape[1] * n))
    out = pygame.surfarray.array3d(big).astype(np.float32)
    return out[..., 0] if flat else out


def _stroke(layer: pygame.Surface, points, wide: float, thin: float, rng, dry: float = 0.0, colour: tuple = SUMI, alpha: int = 235) -> None:
    """One pull of the brush through ``points``: it starts ``wide``, ends ``thin`` and skips where it runs ``dry``."""
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    whole, done = max(1e-6, sum(lengths)), 0.0
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        for k in range(int(length * 1.5) + 1):
            t = k / (length * 1.5 + 1)
            share = (done + t * length) / whole
            if rng.random() < dry * (0.4 + share):
                continue
            pygame.draw.circle(layer, (*colour, alpha), (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t),
                               max(0.7, (wide + (thin - wide) * share) / 2))
        done += length


def world_scroll(world) -> pygame.Surface:
    """The planet as an ink painting, ``_TILE`` pixels per world tile: the sea is bare paper with a wash along the
    shores, the land thin washes, and mountains, woods, marshes and dunes each a few strokes of the brush."""
    f, n = world.fields, _TILE
    biome = f["biome"].T
    W, H = biome.shape
    w, h = W * n, H * n
    paper, grain, _rim = _sheet(w, h)
    rng = np.random.default_rng(world.config.seed)
    cloud = np.tile(art._noise(np.random.default_rng(5), 12, 256), (w // 256 + 1, h // 256 + 1))[:w, :h]
    dry_land = ~(f["ocean"].T | (biome == int(_B.LAKE)))
    land = _grow(dry_land * 255.0, n) / 255 + (cloud - 0.5) * 0.42 > 0.5

    dens, tint = np.zeros((W, H), np.float32), np.zeros((W, H, 3), np.float32) + np.array(SUMI, np.float32)
    for b, (d, colour) in _WASH.items():
        dens[biome == int(b)], tint[biome == int(b)] = d * 255, colour
    wash = _grow(dens, n) / 255 * 1.25 * grain * land
    near = _soft(land.astype(np.float32), 8, (w, h), blur=3)               # the sea darkens towards the shore and fades outwards
    sea = np.clip(near * 1.6, 0, 1) ** 1.4 * 0.42 * grain * ~land
    shore = land & ~(np.roll(land, 2, 0) & np.roll(land, -2, 0) & np.roll(land, 2, 1) & np.roll(land, -2, 1))
    out = paper * (1 - wash[..., None]) + _grow(tint, n) * wash[..., None]
    out = out * (1 - sea[..., None]) + np.array(_SEA, np.float32) * sea[..., None]
    line = (shore * np.clip(1.7 * grain - 0.7, 0.2, 1) * 0.85)[..., None]
    out = out * (1 - line) + np.array(SUMI, np.float32) * line
    surf = pygame.surfarray.make_surface(np.clip(out, 0, 255).astype(np.uint8))

    layer = pygame.Surface((w, h), pygame.SRCALPHA)
    river = (f["water"].T == 3) & dry_land
    wet = river | ~dry_land
    mid = lambda x, y: ((x + 0.5) * n + rng.uniform(-2, 2), (y + 0.5) * n + rng.uniform(-2, 2))
    for x, y in zip(*np.nonzero(river)):
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            if 0 <= y + dy < H and wet[(x + dx) % W, y + dy] and (dx + dy > 0 or not river[(x + dx) % W, y + dy]):
                a, b = mid(x, y), mid(x + dx, y + dy)
                bend = ((a[0] + b[0]) / 2 + rng.uniform(-3, 3), (a[1] + b[1]) / 2 + rng.uniform(-3, 3))
                _stroke(layer, [a, bend, b], 3.0, 3.0, rng, 0.05, _SEA, 210)
    high = f["elevation"].T
    for y in range(H):                                    # from the far edge to the near one, so that peaks stand before peaks
        for x in range(W):
            b, (cx, cy) = int(biome[x, y]), ((x + 0.5) * n, (y + 0.5) * n)
            at = lambda dx, dy: (cx + dx * n, cy + dy * n)
            if b == _B.MOUNTAIN:
                for dx, size in ((0.22, 0.62), (-0.12, 0.9 + 0.5 * min(1.0, max(0.0, high[x, y] - 1500) / 3000))):
                    dx += rng.uniform(-0.12, 0.12)
                    top, left, right = at(dx, 0.35 - size), at(dx - 0.52 * size, 0.42), at(dx + 0.5 * size, 0.42)
                    pygame.draw.polygon(layer, (*PAPER, 255), [left, top, right])
                    pygame.draw.polygon(layer, (*SUMI, 70), [top, right, at(dx + 0.08 * size, 0.42)])
                    _stroke(layer, [left, at(dx - 0.2 * size, 0.38 - 0.55 * size), top], 1.6, 3.2, rng, 0.12)
                    _stroke(layer, [top, at(dx + 0.2 * size, 0.36 - 0.5 * size), right], 3.0, 1.0, rng, 0.3)
                    _stroke(layer, [at(dx + 0.02 * size, 0.42 - 0.75 * size), at(dx + 0.14 * size, 0.38 - 0.3 * size)], 1.6, 0.8, rng, 0.35)
            elif b == _B.HILLS:
                for dx, dy, size in ((0.18, -0.12, 0.3), (-0.14, 0.14, 0.4)):
                    arc = [at(dx + size * math.cos(t), dy + 0.18 - size * 0.8 * math.sin(t)) for t in np.linspace(math.pi, 0, 7)]
                    _stroke(layer, arc, 1.4, 2.8, rng, 0.2)
            elif b in (_B.FOREST_CONIFER, _B.TAIGA):
                for _ in range(4 if b == _B.FOREST_CONIFER else 3):
                    px, py = at(rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.4))
                    _stroke(layer, [(px, py - 6), (px, py)], 1.0, 4.6, rng, 0.08, alpha=int(rng.uniform(170, 245)))
            elif b in (_B.FOREST_BROADLEAF, _B.JUNGLE, _B.MANGROVE, _B.SAVANNA, _B.SHRUBLAND):
                few = {_B.SAVANNA: 1, _B.SHRUBLAND: 2, _B.JUNGLE: 7}.get(b, 5)
                for _ in range(few):
                    px, py = at(rng.uniform(-0.42, 0.42), rng.uniform(-0.4, 0.4))
                    pygame.draw.circle(layer, (*SUMI, int(rng.uniform(110, 235))), (px, py), rng.uniform(1.6, 3.0 if few > 2 else 2.2))
            elif b in (_B.MARSH, _B.SWAMP):
                for _ in range(3):
                    px, py = at(rng.uniform(-0.4, 0.2), rng.uniform(-0.35, 0.4))
                    _stroke(layer, [(px, py), (px + rng.uniform(4, 8), py)], 1.6, 1.0, rng, 0.2)
                    if b == _B.SWAMP:
                        _stroke(layer, [(px + 2, py - 1), (px + 3, py - 5)], 1.4, 0.8, rng)
            elif b == _B.DESERT_SAND:
                arc = [at(-0.4 + 0.8 * t, 0.1 - 0.16 * math.sin(t * math.pi) + rng.uniform(-0.03, 0.03)) for t in np.linspace(0, 1, 5)]
                _stroke(layer, arc, 0.9, 1.5, rng, 0.45, (120, 92, 60), 200)
            elif b in (_B.DESERT_ROCK, _B.BADLANDS):
                px, py = at(rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.25))
                _stroke(layer, [(px - 5, py), (px - 3, py - 5), (px + 3, py - 5), (px + 5, py)], 1.6, 1.4, rng, 0.25, (92, 62, 52))
            elif b in (_B.GRASSLAND, _B.TUNDRA) and rng.random() < 0.35:
                px, py = at(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
                for lean in (-2, 0, 2):
                    _stroke(layer, [(px, py), (px + lean, py - 4)], 1.2, 0.7, rng, alpha=170)
            elif b < _B.GLACIER and near[int(cx), int(cy)] < 0.02 and rng.random() < 0.10:       # the open sea: a wave now and then
                px, py = at(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
                _stroke(layer, [(px - 6, py), (px - 2, py - 2), (px + 2, py), (px + 6, py - 1)], 1.0, 1.0, rng, 0.3, _SEA, 120)
    surf.blit(layer, (0, 0))
    return surf


def zones(scroll: pygame.Surface, danger: np.ndarray) -> pygame.Surface:
    """The scroll with the danger tiers laid over the land as thin washes of colour."""
    from .mapview import TIER_COLOUR
    rgb = pygame.surfarray.array3d(scroll).astype(np.float32)
    tint = _grow(np.array(TIER_COLOUR, np.float32)[danger.T.astype(int) - 1], _TILE)
    lit = rgb.mean(axis=2, keepdims=True) / 235
    land = (np.abs(rgb - np.array(PAPER)).sum(axis=2, keepdims=True) > 26) | (lit < 0.9)
    return pygame.surfarray.make_surface(np.clip(rgb * (1 - 0.5 * land) + tint * lit * 0.5 * land, 0, 255).astype(np.uint8))


def site_mark(kind: str, rank: str, ruined: bool, size: int) -> pygame.Surface:
    """A place on the scroll: towns are red seals, the larger the town; farms and mines dots, the rest ink rings."""
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    c, r = (size / 2, size / 2), size / 2
    if kind in ("farm", "mine"):
        pygame.draw.circle(out, (*SUMI, 230), c, r * 0.45)
    elif ruined:
        pygame.draw.rect(out, (*SUMI, 220), (r * 0.4, r * 0.4, r * 1.2, r * 1.2), max(1, size // 7))
        pygame.draw.rect(out, (0, 0, 0, 0), (r * 1.1, r * 0.3, r * 0.6, r * 0.5))
    elif kind in ("city", "stronghold") or rank:
        k = {"city": 1.0, "town": 0.8, "village": 0.58, "hamlet": 0.5}.get(rank, 0.9)
        box = pygame.Rect(0, 0, round(size * k), round(size * k))
        box.center = (size // 2, size // 2)
        pygame.draw.rect(out, (*SUMI, 240), box.inflate(2, 2), border_radius=2)
        pygame.draw.rect(out, (*VERMILION, 255), box, border_radius=2)
        if kind == "stronghold":
            pygame.draw.rect(out, (*PAPER, 255), box.inflate(-box.w // 2, -box.h // 2))
    else:
        pygame.draw.circle(out, (*SUMI, 240), c, r * 0.8, max(2, size // 5))
    return out
