"""Larger pictures of the retro look: the tiles of the world map and what stands behind a fight."""
from __future__ import annotations

import math

import numpy as np
import pygame

from worldgen.stages.biomes import Biome

from . import art

WORLD_TILE = 16
# biome -> texture and what stands on it: (picture, how many, size)
_LOOK = {
    Biome.OCEAN_ARCTIC: ("water", ()), Biome.OCEAN_TEMPERATE: ("water", ()), Biome.OCEAN_TROPICAL: ("water", ()), Biome.LAKE: ("water", ()),
    Biome.GLACIER: ("ice", ()), Biome.TUNDRA: ("grass", (("thing/moss", 1, 10),)), Biome.MOUNTAIN: ("rock", (("mountain", 1, 16),)),
    Biome.DESERT_SAND: ("sand", (("dune", 1, 12),)), Biome.DESERT_ROCK: ("rock", (("thing/tree_cactus", 1, 9),)),
    Biome.BADLANDS: ("layered", (("mesa", 1, 14),)), Biome.GRASSLAND: ("grass", (("thing/herb", 1, 7),)),
    Biome.SAVANNA: ("grass", (("thing/tree_gold", 1, 10), ("thing/herb", 1, 7))), Biome.SHRUBLAND: ("grass", (("thing/shrub", 2, 9),)),
    Biome.HILLS: ("grass", (("hill", 1, 14),)), Biome.MARSH: ("grass", (("thing/reed", 2, 9),)),
    Biome.SWAMP: ("grass", (("thing/tree_wet", 1, 12), ("thing/reed", 1, 8))), Biome.MANGROVE: ("grass", (("thing/tree_wet", 2, 11),)),
    Biome.FOREST_CONIFER: ("grass", (("thing/tree_conifer", 4, 11),)), Biome.FOREST_BROADLEAF: ("grass", (("thing/tree_broad", 4, 11),)),
    Biome.TAIGA: ("grass", (("thing/tree_conifer", 3, 10),)), Biome.JUNGLE: ("grass", (("thing/tree_palm", 2, 12), ("thing/tree_broad", 2, 11)))}


def _rise(kind: str, size: int) -> pygame.Surface:
    """Mountains, hills, mesas and dunes, drawn at ``size`` pixels."""
    out = pygame.Surface((size, size), pygame.SRCALPHA)
    s = size / 16
    p = lambda *xy: [(round(x * s), round(y * s)) for x, y in xy]
    if kind == "mountain":
        for dx, k in ((5, 0.72), (0, 1.0)):
            top, foot, half = 15 - 14 * k, 15, 6.5 * k
            c = 6.5 + dx * 1.1
            pygame.draw.polygon(out, (158, 150, 144), p((c - half, foot), (c, top), (c + 1, foot)))
            pygame.draw.polygon(out, (92, 86, 86), p((c, top), (c + half, foot), (c + 0.6, foot)))
            pygame.draw.polygon(out, (240, 244, 248), p((c - half * 0.36, top + 5 * k), (c, top), (c + half * 0.34, top + 4.6 * k), (c, top + 3.6 * k)))
            pygame.draw.lines(out, (34, 28, 30), False, p((c - half, foot), (c, top), (c + half, foot)))
    elif kind == "hill":
        for box in ((5, 5, 11, 9), (0, 7, 11, 8)):
            r = pygame.Rect(*(round(v * s) for v in box))
            pygame.draw.ellipse(out, (58, 78, 42), r.move(0, 1))
            pygame.draw.ellipse(out, (142, 164, 98), r)
            pygame.draw.ellipse(out, (112, 136, 78), r.move(2, 2).clip(r))
        pygame.draw.rect(out, (0, 0, 0, 0), (0, round(12 * s), size, size))
    elif kind == "mesa":
        pygame.draw.polygon(out, (112, 66, 46), p((2, 14), (4, 6), (12, 6), (14.6, 14)))
        pygame.draw.polygon(out, (196, 132, 92), p((3, 6.6), (5, 3.6), (11.6, 3.6), (13, 6.6)))
        pygame.draw.line(out, (150, 92, 64), *p((3.4, 10), (13.4, 10)))
    else:
        for y in (6, 12):
            pygame.draw.lines(out, (236, 220, 164), False, p((1, y), (5, y - 3.4), (9, y - 1), (14, y)))
            pygame.draw.lines(out, (170, 146, 92), False, p((2, y + 1), (5, y - 2.2), (9, y), (14, y + 1)))
    return out


def world_tiles(world, colours: dict) -> pygame.Surface:
    """The planet with ``WORLD_TILE`` pixels per world tile."""
    f = world.fields
    biome = f["biome"]
    H, W = biome.shape
    n = WORLD_TILE
    kinds = list(_LOOK)
    block = np.stack([art.texture(colours[b], _LOOK[b][0], 40 + int(b)) for b in kinds])
    index = np.zeros(max(int(b) for b in kinds) + 1, np.intp)
    for k, b in enumerate(kinds):
        index[int(b)] = k
    which = index[biome].T
    ax, ay = np.arange(W * n), np.arange(H * n)
    dx, dy = art._shake(256)
    look = which[np.clip(ax[:, None] + dx[ax % 256][:, ay % 256], 0, W * n - 1) // n, np.clip(ay[None, :] + dy[ax % 256][:, ay % 256], 0, H * n - 1) // n]
    rgb = block[look, (ax % art._FIELD)[:, None], (ay % art._FIELD)[None, :]].astype(np.float32)
    sea = np.isin(look, [k for k, b in enumerate(kinds) if _LOOK[b][0] == "water"])
    shore = np.zeros_like(sea)
    for axis in (0, 1):
        for step in (1, -1):
            shore |= sea & ~np.roll(sea, step, axis)
    rgb[shore] = rgb[shore] * 0.5 + np.array((196, 222, 236)) * 0.5
    out = pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8))
    rng = np.random.default_rng(5)
    river = (f["water"] == 3) & ~f["ocean"]
    for y in range(H):
        for x in range(W):
            if river[y, x]:
                _river(out, river | f["ocean"] | (f["water"] == 2), x, y, n)
        for x in range(W):
            things = _LOOK[Biome(int(biome[y, x]))][1]
            spots = sorted((float(rng.uniform(0.3, 0.72 if count > 1 else 0.55)), float(rng.uniform(0.18, 0.82)), name, size)
                           for name, count, size in things for _ in range(count - (1 if river[y, x] and count > 1 else 0)))
            for fy, fx, name, size in spots:
                image = art.sprite(name, size) if "/" in name else _rise(name, size)
                fx = 0.5 if size >= 14 else fx
                out.blit(image, (round((x + fx) * n - size / 2), round((y + fy) * n - size * 0.6)))
    return out


def _river(surf: pygame.Surface, wet: np.ndarray, x: int, y: int, n: int) -> None:
    H, W = wet.shape
    c = (x * n + n // 2, y * n + n // 2)
    links = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= y + dy < H and wet[y + dy, (x + dx) % W]]
    for colour, width in (((34, 62, 110), 5), ((84, 146, 212), 3)):
        for dx, dy in links or [(0, 0)]:
            pygame.draw.line(surf, colour, c, (c[0] + dx * n // 2, c[1] + dy * n // 2), width)
        pygame.draw.circle(surf, colour, c, width // 2 + 1)


def site_icon(kind: str, rank: str, ruined: bool, size: int) -> pygame.Surface:
    """A settlement, ruin or lair on the world map."""
    def make():
        out = pygame.Surface((16, 16), pygame.SRCALPHA)
        ink, wall, roof = (24, 16, 14), (226, 214, 190), (178, 70, 48)

        def hut(x, y, w=6, h=4, colour=roof):
            pygame.draw.rect(out, ink, (x - 1, y - 1, w + 2, h + 2))
            pygame.draw.rect(out, wall, (x, y, w, h))
            pygame.draw.polygon(out, ink, [(x - 2, y), (x + w / 2, y - 5), (x + w + 1, y)])
            pygame.draw.polygon(out, colour, [(x - 1, y - 1), (x + w / 2, y - 4), (x + w, y - 1)])
            out.fill(ink, (x + w // 2, y + h - 2, 1, 2))

        def tower(x, y, h, colour=(176, 172, 170)):
            out.fill(ink, (x - 1, y - 1, 6, h + 2))
            out.fill(colour, (x, y, 4, h))
            for k in (0, 3):
                out.fill(colour, (x + k, y - 2, 1, 2))
            out.fill(ink, (x + 1, y + 3, 2, 2))
        if kind == "lair":
            pygame.draw.ellipse(out, (92, 84, 80), (1, 4, 14, 11))
            pygame.draw.ellipse(out, (10, 8, 10), (4, 7, 8, 8))
        elif kind == "precursor_vault":
            pygame.draw.polygon(out, ink, [(0, 15), (8, 0), (15, 15)])
            pygame.draw.polygon(out, (190, 120, 240), [(2, 14), (8, 2), (13, 14)])
            pygame.draw.polygon(out, (120, 70, 170), [(8, 2), (13, 14), (8, 14)])
        elif ruined:
            tower(2, 7, 7, (126, 116, 108)), tower(10, 10, 4, (126, 116, 108))
            out.fill((126, 116, 108), (6, 12, 4, 3))
        elif kind == "farm":
            hut(2, 9, 5, 4, (150, 104, 58))
            for x in (9, 11, 13):
                out.fill((226, 196, 96), (x, 8, 1, 6))
        elif kind == "mine":
            pygame.draw.polygon(out, ink, [(0, 15), (7, 3), (15, 15)])
            pygame.draw.polygon(out, (150, 144, 142), [(2, 14), (7, 5), (13, 14)])
            out.fill((104, 68, 40), (5, 9, 6, 6))
            out.fill((12, 10, 10), (6, 10, 4, 5))
        elif kind == "stronghold":                          # a keep with a red banner
            tower(1, 7, 7, (206, 214, 226)), tower(11, 7, 7, (206, 214, 226))
            out.fill(ink, (4, 4, 8, 11)), out.fill((206, 214, 226), (5, 5, 6, 9)), out.fill((40, 34, 40), (7, 10, 2, 4))
            for x in (5, 7, 9):
                out.fill((206, 214, 226), (x, 3, 1, 2))
            out.fill(ink, (8, 0, 1, 4)), out.fill((214, 60, 48), (9, 0, 4, 2))
        elif kind == "fortress" or rank == "city" or kind == "capital":
            colour = (232, 200, 96) if kind == "capital" else (184, 180, 178)
            tower(1, 5, 9, colour), tower(11, 5, 9, colour), tower(6, 3, 11, colour)
        elif rank == "town":
            hut(1, 7), hut(8, 10), hut(9, 4, 5, 3)
        else:
            hut(1, 9), hut(9, 10, 5, 4)
        return pygame.transform.scale(out, (size, size)) if size >= 16 else pygame.transform.smoothscale(out, (size, size))
    return art._keep(("site", kind, rank, ruined, size), make)


# ------------------------------------------------------- behind a fight ----
_BACK: dict[tuple, pygame.Surface] = {}
GRAIN = 3                           # screen pixels per painted pixel


def floor_in_depth(texture: np.ndarray, w: int, h: int, zoom: float = 26.0) -> np.ndarray:
    """A texture lying on the ground, seen by someone who stands on it: [x, y, rgb], ``y`` from the horizon down."""
    y = np.arange(h, dtype=np.float32) + 1.0
    far = h / y                                            # distance of each line, 1 at the lower edge
    n = len(texture)
    u = ((np.arange(w)[:, None] - w / 2) * far[None, :] * zoom / 40 + 1000 * n).astype(int) % n
    v = (far[None, :] * zoom * 1.6 + 0 * u).astype(int) % n
    out = texture[u, v].astype(np.float32)
    mean = texture.reshape(-1, 3).mean(0)
    mist = np.clip((far - 2.5) / 9, 0, 1)[None, :, None]    # detail far away turns to a plain tone
    return out * (1 - mist) + mean * mist


def battle_ground(size: tuple[int, int], horizon: int, texture: np.ndarray, biome: Biome, colour: tuple, night: bool, seed: int) -> pygame.Surface:
    """Sky, a far skyline and the ground under the party's feet, painted small and enlarged, so that its pixels
    are as large as those of the monsters."""
    key = (size, horizon, int(biome), night, seed, int(texture[0, 0, 0]), int(texture[9, 5, 1]))
    if key in _BACK:
        return _BACK[key]
    w, h, hz = size[0] // GRAIN + 1, size[1] // GRAIN + 1, horizon // GRAIN
    rng = np.random.default_rng(seed)
    rgb = np.zeros((w, h, 3), np.float32)
    low, high = ((52, 62, 104), (12, 14, 34)) if night else ((206, 220, 226), (84, 130, 190))
    t = np.linspace(0, 1, hz)
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
    grain = np.tile(bayer, (w // 4 + 1, hz // 4 + 1))[:w, :hz]
    band = np.clip(np.round((t[None, :] * 9 + grain)) / 9, 0, 1)[..., None]        # few tones, mixed in a grid: the old way
    rgb[:, :hz] = np.array(high) * (1 - band) + np.array(low) * band
    rgb[:, hz:] = floor_in_depth(texture, w, h - hz) * np.linspace(0.74, 1.10, h - hz)[None, :, None]
    surf = pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8))
    if night:
        for x, y in zip(rng.integers(0, w, 40), rng.integers(0, max(1, hz - 10), 40)):
            surf.set_at((int(x), int(y)), (226, 226, 240) if x % 3 else (150, 150, 190))
        pygame.draw.circle(surf, (236, 234, 214), (w * 4 // 5, hz // 3), 7)
        pygame.draw.circle(surf, (24, 28, 56), (w * 4 // 5 - 3, hz // 3 - 2), 6)
    else:
        for _ in range(5):
            cx, cy = int(rng.integers(0, w)), int(rng.integers(8, max(9, hz // 2)))
            for k in range(5):
                r = int(rng.integers(3, 7))
                pygame.draw.ellipse(surf, (238, 242, 246), (cx + k * 5 - r, cy - r // 2 + 2, 2 * r + 4, r))
    # a far range, then what the land is made of along the horizon
    tall = {Biome.MOUNTAIN: 46, Biome.HILLS: 26, Biome.BADLANDS: 30, Biome.TAIGA: 22, Biome.GLACIER: 30}.get(biome, 13)
    xs = np.arange(w)
    ridge = sum(np.sin(xs / d + rng.uniform(0, 6)) * a for d, a in ((41, 0.5), (17, 0.3), (6.5, 0.2)))
    ridge = hz - tall * 2 / GRAIN * (0.55 + 0.45 * ridge)
    far = tuple(int(v * 0.55 + m * 0.45) for v, m in zip(colour, low))
    pygame.draw.polygon(surf, far, [(0, hz)] + [(int(x), int(y)) for x, y in zip(xs, ridge)] + [(w, hz)])
    if tall > 25 and biome != Biome.HILLS:
        for x in range(0, w):
            for y in range(int(ridge[x]), min(hz, int(ridge[x]) + 5 + (x * 7 % 4))):
                surf.set_at((x, y), tuple(min(255, int(v * 0.4 + 145)) for v in far))
    pygame.draw.line(surf, tuple(int(v * 0.55) for v in colour), (0, hz), (w, hz), 2)
    trees = [t for t in _LOOK[biome][1] if "/" in t[0]]
    if trees:
        wood = biome in (Biome.FOREST_CONIFER, Biome.FOREST_BROADLEAF, Biome.TAIGA, Biome.JUNGLE, Biome.SWAMP, Biome.MANGROVE)
        for depth, count, size_ in ((0, 34 if wood else 7, 16), (4, 16 if wood else 4, 24), (11, 5 if wood else 2, 32)):
            for _ in range(count):
                name = trees[int(rng.integers(len(trees)))][0]
                n = size_ if "tree" in name else size_ * 2 // 3
                x = float(rng.random()) * w
                if depth == 11 and abs(x - w / 2) < w * 0.34:       # the foreground stays free for the fighters
                    x = w * (0.08 if x < w / 2 else 0.92)
                image = art.sprite(name, n, (150, 164, 170) if depth == 0 else None, bool(rng.random() < 0.5))
                surf.blit(image, (int(x - n / 2), hz + depth - n + n // 8))
    out = pygame.transform.scale(surf, (w * GRAIN, h * GRAIN))
    if night:
        out.fill((150, 158, 206), (0, hz * GRAIN, w * GRAIN, h * GRAIN), special_flags=pygame.BLEND_RGB_MULT)
    if len(_BACK) > 6:
        _BACK.clear()
    _BACK[key] = out
    return out


def hall(size: tuple[int, int], horizon: int, theme: str = "crypt") -> pygame.Surface:
    """The room of a dungeon behind a fight, built like the walls of its theme."""
    from .crawl import CELL, fabric, look_of
    key = ("hall", size, horizon, theme)
    if key not in _BACK:
        wall, floor, _ceiling, glow = look_of(theme)
        w, h, hz = size[0] // GRAIN + 1, size[1] // GRAIN + 1, horizon // GRAIN
        t = fabric(*wall)
        x, y = np.arange(w), np.arange(hz)
        back = t[(x + 11) % len(t)][:, (y * CELL // hz) % len(t[0])].astype(np.float32)
        torches = (w // 5, w * 4 // 5)
        lit = 0.42 + sum(0.75 / (1 + ((x[:, None] - at) ** 2 + (y[None, :] - hz * 0.45) ** 2) / 420) for at in torches)
        back *= np.clip(np.round(lit * 10) / 10, 0, 1.25)[..., None] * glow
        ground = floor_in_depth(fabric(*floor), w, h - hz) * np.linspace(0.55, 1.08, h - hz)[None, :, None] * glow
        surf = pygame.surfarray.make_surface(np.clip(np.concatenate([back, ground], 1), 0, 255).astype(np.uint8))
        pygame.draw.line(surf, (24, 20, 20), (0, hz), (w, hz), 2)
        for at in torches:
            pygame.draw.rect(surf, (40, 30, 26), (at - 1, hz // 2, 3, 12))
            for r, c in ((5, (190, 92, 30)), (3, (244, 160, 56)), (1, (255, 240, 180))):
                pygame.draw.circle(surf, c, (at, hz // 2 - 3), r)
        _BACK[key] = pygame.transform.scale(surf, (w * GRAIN, h * GRAIN))
    return _BACK[key]
