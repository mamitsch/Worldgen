"""The look of a Japanese ink painting (sumi-e): black strokes and pale colours on paper. ``F10`` leads back to the pixels.

Nothing here is a filter over other pictures. The land, houses, dungeons, fights and the planet are painted with the
strokes and washes of ``brush.py``, for white ground. At the end of each frame the window is multiplied by one sheet of
paper (``lay_paper``), so that map, panels and words all seem to be on the same sheet.

Blood red (``look.BLOOD``) is used in fights and nowhere else.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from worldgen.stages.biomes import Biome

from . import art, brush
from .brush import OCHRE, PLUM, SUMI, Sketch, blur, dab, over, pale, picture, step, stroke
from .look import BLOOD, C

PAPER = (241, 233, 214)
WHITE = (255, 255, 255)
_SEA = (96, 128, 168)
INDIGO = (74, 98, 146)

_kept: dict[tuple, object] = {}


def _keep(key: tuple, make, most: int = 400):
    if key not in _kept:
        if len(_kept) > most:
            _kept.clear()
        _kept[key] = make()
    return _kept[key]


# --------------------------------------------------------------- paper ----
def paper(size: tuple[int, int]) -> pygame.Surface:
    """A sheet of washi: warm, a little cloudy, with long fibres in it."""
    def make():
        w, h = size
        long = over(48, w // 8 + 1, h).repeat(8, 0)[:w]           # fibres that run along the sheet
        tone = 0.972 + 0.040 * over(3, w, h) + 0.030 * (over(40, w, h) - 0.5) + 0.022 * (long - 0.5)
        sheet = pygame.surfarray.make_surface(np.clip(np.array(PAPER, np.float32) * tone[..., None], 0, 255).astype(np.uint8))
        rng = np.random.default_rng(3)
        layer = pygame.Surface(size, pygame.SRCALPHA)
        for _ in range(w * h // 9000):                    # single fibres of mulberry bark
            x, y, a, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, math.pi), rng.uniform(6, 26)
            bend = rng.uniform(-0.5, 0.5)
            pts = [(x + r * t * math.cos(a + bend * t), y + r * t * math.sin(a + bend * t)) for t in (0, 0.33, 0.66, 1)]
            pygame.draw.lines(layer, (150, 122, 84, 34) if rng.random() < 0.5 else (255, 252, 240, 90), False, pts)
        sheet.blit(layer, (0, 0))
        return sheet
    return _keep(("paper", size), make)


def lay_paper(screen: pygame.Surface, area: pygame.Rect | None = None) -> None:
    """The paper under everything that has been painted. To be done once for each part of a frame."""
    area = area or screen.get_rect()
    screen.blit(paper(screen.get_size()), area, area, special_flags=pygame.BLEND_RGB_MULT)


def run_out(screen: pygame.Surface, area: pygame.Rect, wide: int = 15) -> None:
    """Let a painting run out into the sheet at its edges, as brush strokes end."""
    def make():
        w, h = area.size
        out = pygame.Surface(area.size, pygame.SRCALPHA)
        out.fill((*WHITE, 0))
        x, y = np.arange(w)[:, None], np.arange(h)[None, :]
        rim = np.minimum(np.minimum(x, w - 1 - x), np.minimum(y, h - 1 - y)) + (over(4, w, h) - 0.5) * wide * 1.1 + (over(30, w, h) - 0.5) * 6
        pygame.surfarray.pixels_alpha(out)[:] = (255 * (1 - step(rim, 1, wide * 0.8))).astype(np.uint8)
        return out
    screen.blit(_keep(("rim", area.size, wide), make), area)


def seal(size: int = 30) -> pygame.Surface:
    """The painter's seal, the sign for "warrior" in a red square. It is pressed on pictures of a fight only."""
    def make():
        s = Sketch(size, 2)
        s.patch([(0.06, 0.05), (0.95, 0.07), (0.94, 0.95), (0.05, 0.93)], BLOOD, 235)
        cut = lambda *p: s.line(p, 0.12, 0.10, WHITE, 245)
        cut((0.20, 0.42), (0.82, 0.40)), cut((0.51, 0.16), (0.50, 0.80)), cut((0.29, 0.80), (0.73, 0.79))
        return s.done()
    return _keep(("seal", size), make)


# ------------------------------------------------------------ the land ----
def tint(colour: tuple) -> tuple[int, int, int]:
    """The wash for ground of this colour: so thin that the paper stays the brightest thing in the picture."""
    return pale(colour, 0.44, 0.80)


def _mark(kind: str, size: int, k: int) -> pygame.Surface:
    """A few strokes that tell what the ground is made of."""
    def make():
        s = Sketch(size, k * 13 + len(kind))
        u = lambda a, b: float(s.rng.uniform(a, b))
        if kind == "tuft":
            for j in range(4):
                x, lean = 0.36 + 0.09 * j, (j - 1.5) * 0.10
                s.line([(x, 0.66), (x + lean * 0.4, 0.5), (x + lean, u(0.28, 0.42))], 0.035, 0.012, SUMI if k % 3 else (110, 132, 104), 190)
        elif kind == "mire":
            for j in range(3):
                y = 0.42 + 0.1 * j
                s.line([(u(0.15, 0.3), y), (u(0.6, 0.85), y)], 0.03, 0.015, (96, 118, 116), 170, 0.15)
            s.line([(0.5, 0.42), (0.55, 0.2)], 0.03, 0.012), s.line([(0.4, 0.5), (0.36, 0.3)], 0.025, 0.012)
        elif kind == "wave":
            y = 0.5
            s.line([(0.08, y), (0.25, y - 0.07), (0.42, y), (0.6, y - 0.06), (0.9, y + 0.01)], 0.028, 0.012, (70, 96, 134), 170, 0.12)
            if k % 2:
                s.line([(0.35, y + 0.14), (0.5, y + 0.09), (0.72, y + 0.14)], 0.02, 0.010, (70, 96, 134), 150, 0.2)
        elif kind == "sand":
            if k % 2:
                s.line([(0.05, 0.55), (0.35, 0.45), (0.65, 0.5), (0.95, 0.42)], 0.018, 0.010, (150, 122, 86), 150, 0.3)
            for _ in range(5):
                s.dab(u(0.1, 0.9), u(0.2, 0.9), 0.018, (130, 104, 72), 170)
        elif kind == "stone":
            x, y, r = 0.5, 0.52, u(0.14, 0.26)
            pts = [(x + r * math.cos(t) * u(0.85, 1.15), y + r * 0.7 * math.sin(t) * u(0.85, 1.15)) for t in np.linspace(0, 2 * math.pi, 7)[:6]]
            s.patch(pts, (246, 245, 244), 255)
            s.dab(x + r * 0.3, y + r * 0.25, r * 0.6, (150, 150, 158), 120, 0.7)
            s.line(pts[3:] + pts[:1], 0.022, 0.014, dry=0.1), s.line(pts[:4], 0.042, 0.022)
        elif kind == "crack":
            x, y = u(0.1, 0.3), u(0.3, 0.6)
            pts = [(x, y)]
            for _ in range(3):
                x, y = x + u(0.12, 0.25), y + u(-0.16, 0.16)
                pts.append((x, y))
            s.line(pts, 0.032, 0.010, dry=0.15)
            if k % 2:
                s.line([pts[1], (pts[1][0] + 0.06, pts[1][1] + 0.18)], 0.02, 0.008)
        elif kind == "snow":
            s.line([(0.1, 0.6), (0.4, 0.5), (0.85, 0.56)], 0.03, 0.012, (140, 156, 180), 130, 0.25)
            for _ in range(3):
                s.dab(u(0.1, 0.9), u(0.1, 0.9), 0.022, (150, 164, 188), 150)
        elif kind == "paving":                            # two or three flagstones
            for j in range(2 + k % 2):
                x, y, r = 0.27 + 0.42 * (j % 2) + u(-0.03, 0.03), 0.32 + 0.42 * (j // 2) + 0.12 * (j % 2) + u(-0.03, 0.03), u(0.20, 0.25)
                turn = u(0, 6)
                pts = [(x + r * math.cos(t) * u(0.85, 1.2), y + r * 0.85 * math.sin(t) * u(0.85, 1.2)) for t in np.linspace(turn, turn + 2 * math.pi, 6 + (k + j) % 2)[:-1]]
                s.dab(x, y, r * 0.8, (206, 198, 184), 130)
                s.line(pts + pts[:1], 0.024, 0.014, alpha=185, dry=0.14)
        elif kind == "glow":                              # the skin of cooling lava
            s.line([(0.1, 0.4), (0.4, 0.55), (0.6, 0.45), (0.9, 0.6)], 0.10, 0.05, (232, 170, 110), 220)
            s.line([(0.1, 0.36), (0.4, 0.50), (0.6, 0.40), (0.9, 0.55)], 0.03, 0.014, dry=0.1)
        return s.done()
    return _keep(("mark", kind, size, k), make, 900)


# style of a texture -> the marks on such ground and how many columns of a hundred carry one
_MARKS = {"grass": ("tuft", 7), "sand": ("sand", 6), "pebble": ("stone", 14), "rock": ("crack", 7), "layered": ("crack", 7), "ore": ("stone", 9),
          "gem": ("stone", 9), "arcane": ("stone", 9), "earth": ("sand", 4), "water": ("wave", 5), "snow": ("snow", 4), "ice": ("crack", 3),
          "lava": ("glow", 30), "cobble": ("paving", 15)}


def _chance(x: int, y: int) -> int:
    """A steady number from 0 to 9999 for a column of the world."""
    v = (x * 73856093 ^ y * 19349663) & 0xFFFFFFFF
    v = ((v ^ v >> 13) * 1274126177) & 0xFFFFFFFF
    return (v ^ v >> 16) % 10000


def mark_at(what: int, x: int, y: int, size: int) -> pygame.Surface | None:
    """The strokes on one column of the world, if it carries any. ``what`` as in ``art.columns``."""
    kind, share = ("mire", 9) if what == art.MIRE else _MARKS.get(art.style_of(what), ("", 0))
    v = _chance(x, y)
    return _mark(kind, size, v % 6) if v // 100 < share else None


def paving_at(x: int, y: int, size: int) -> pygame.Surface | None:
    v = _chance(x, y)
    return _mark("paving", size, v % 6) if v // 100 < _MARKS["cobble"][1] else None


def ground(g, z_sea: int, t: int, cx: int, cy: int, north, west, laid: tuple) -> pygame.Surface:
    """A chunk from above with ``t`` pixels per column: washes for the ground, strokes along shores and steps."""
    s = len(g.top)
    n = s * t
    what = art.columns(g, z_sea, laid)
    kinds = np.unique(what)
    table = np.zeros((int(kinds.max()) + 1, 3), np.float32)
    for k in kinds.tolist():
        table[k] = tint(art.colour_of(k))
    ox, oy = cx * s * t, cy * s * t                         # the grain of the paper goes on from chunk to chunk
    half = n // 2
    small = pygame.transform.smoothscale(pygame.surfarray.make_surface(table[what].astype(np.uint8)), (half, half))
    rgb = pygame.surfarray.array3d(small).astype(np.float32)
    bare = step(over(3, half, half, ox // 2, oy // 2) + 0.25 * over(12, half, half, ox // 2, oy // 2), 0.50, 0.85)[..., None]        # where the brush has left the paper white
    wet = (what == art.WATER) | (what == art.DEEP) | (what == art.MID)
    rgb = rgb + (255 - rgb) * bare * 0.75
    surf = pygame.transform.smoothscale(pygame.surfarray.make_surface(rgb.astype(np.uint8)), (n, n))

    layer = pygame.Surface((n, n), pygame.SRCALPHA)
    rng = np.random.default_rng((cx * 7919 + cy) & 0xFFFF)
    h, dry = g.surface.astype(np.int32), ~(g.water | g.ice)
    over_n = np.diff(h, axis=1, prepend=h[:, :1] if north is None else north.astype(np.int32)[:, None])
    over_w = np.diff(h, axis=0, prepend=h[:1] if west is None else west.astype(np.int32)[None, :])
    fall = {}
    for edge, name in ((over_n, "n"), (over_w, "w")):
        fall[name] = (edge != 0) & dry
    pad = np.pad(wet, 1, mode="edge")
    shore_n, shore_w = pad[1:-1, 1:-1] != pad[1:-1, :-2], pad[1:-1, 1:-1] != pad[:-2, 1:-1]
    thin = max(1.0, t / 14)
    jitter = lambda x, y: ((over_at(x, y, 0) - 0.5) * t * 0.7, (over_at(x, y, 1) - 0.5) * t * 0.7)

    def over_at(x, y, k):                                   # the same corner is moved the same way for both lines that meet in it
        return _chance(cx * s + x + k * 977, cy * s + y) / 10000

    def pull(x0, y0, x1, y1, wide, colour, alpha, skip):
        a, b = jitter(x0, y0), jitter(x1, y1)
        stroke(layer, [(x0 * t + a[0], y0 * t + a[1]), (x1 * t + b[0], y1 * t + b[1])], wide, wide * 0.75, rng, skip, colour, alpha)
    soft = _keep(("step", t), lambda: _falls(t))
    for name, rows in (("n", over_n), ("w", over_w)):
        for x, y in np.argwhere(fall[name]).tolist():       # a slope: a line along its edge, and a wash below it
            down = rows[x, y] < 0
            if down:
                layer.blit(soft[name == "w"], (x * t, y * t))
            deep = min(3, abs(int(rows[x, y])))
            pull(x, y, *((x + 1, y) if name == "n" else (x, y + 1)), thin * (0.8 + 0.5 * deep), SUMI, 215 if deep > 1 else 150, 0.10 if deep > 1 else 0.30)
    for x, y in np.argwhere(shore_n).tolist():
        pull(x, y, x + 1, y, thin * 1.9, SUMI, 225, 0.06)
    for x, y in np.argwhere(shore_w).tolist():
        pull(x, y, x, y + 1, thin * 1.9, SUMI, 225, 0.06)
    surf.blit(layer, (0, 0))
    if t >= 8:
        size = max(12, int(t * 1.5))
        for x in range(s):
            for y in range(s):
                m = mark_at(int(what[x, y]), cx * s + x, cy * s + y, size)
                if m is not None:
                    surf.blit(m, (x * t + (t - size) // 2, y * t + (t - size) // 2))
    return surf


def _falls(t: int) -> tuple[pygame.Surface, pygame.Surface]:
    """The wash below a step to the north and right of one to the west."""
    v = np.clip(1 - np.arange(t) / (t * 0.8), 0, 1) ** 1.5 * 0.13
    a = np.repeat(v[None, :], t, 0)
    colour = np.full((t, t, 3), (90, 92, 110), np.float32)
    return picture(colour, a), picture(colour, a.T)


# ------------------------------------------------------------ buildings ----
def _courses(surf: pygame.Surface, box: pygame.Rect, t: int, rng, alpha: int = 120) -> None:
    """Joints of masonry, only some of them, as a brush would hint at them."""
    layer = pygame.Surface(box.size, pygame.SRCALPHA)
    bh, bw = max(4, t // 2), max(8, t)
    for row, y in enumerate(range(0, box.h, bh)):
        if y and rng.random() < 0.75:
            a = rng.uniform(0, 0.3) * box.w
            stroke(layer, [(a, y), (min(box.w, a + rng.uniform(0.5, 1) * box.w), y)], 1.4, 1.0, rng, 0.25, SUMI, alpha)
        for x in range((row % 2) * bw // 2, box.w, bw):
            if rng.random() < 0.5:
                stroke(layer, [(x, y), (x, y + bh)], 1.4, 1.0, rng, 0.15, SUMI, alpha)
    surf.blit(layer, box)


def wall(surf: pygame.Surface, box: pygame.Rect, t: int, ruined: bool, tower: bool) -> None:
    """A piece of a town wall from above."""
    rng = np.random.default_rng(box.x * 31 + box.y)
    surf.fill((226, 224, 226) if not ruined else (232, 228, 222), box)
    if box.w > t or box.h > t:
        _courses(surf, box, t, rng, 90)
    corners = [box.topleft, (box.right - 1, box.y), (box.right - 1, box.bottom - 1), (box.x, box.bottom - 1), box.topleft]
    wide = max(1.6, t / 8)
    for a, b in zip(corners, corners[1:]):
        stroke(surf, [a, b], wide, wide * 0.7, rng, 0.45 if ruined else 0.06)
    if tower and not ruined:
        inner = box.inflate(-t // 2, -t // 2)
        surf.fill((248, 248, 248), inner)
        corners = [inner.topleft, inner.topright, inner.bottomright, inner.bottomleft, inner.topleft]
        for a, b in zip(corners, corners[1:]):
            stroke(surf, [a, b], wide * 0.8, wide * 0.6, rng, 0.05)


def house(surf: pygame.Surface, box: pygame.Rect, roof: tuple, ruined: bool, seed: int, t: int) -> None:
    """A house from above and slightly from the south: a tiled roof with eaves that sweep up, and below it the front of
    white plaster between dark posts."""
    rng = np.random.default_rng(seed)
    wide = max(1.4, t / 9)
    if ruined:
        surf.blit(surface(tint((120, 110, 100)), box.w, box.h), box)
        for a, b in (((box.x, box.bottom - 2), (box.x, box.y)), ((box.x, box.y), (box.x + box.w * 0.7, box.y)), ((box.right, box.y + box.h * 0.3), (box.right, box.bottom - 2)),
                     ((box.right, box.bottom - 2), (box.x + box.w * 0.45, box.bottom - 2))):
            stroke(surf, [a, b], wide * 2.2, wide, rng, 0.25)
        for _ in range(box.w * box.h // (t * t) // 3):
            m = _mark("stone", max(12, t), int(rng.integers(6)))
            surf.blit(m, (box.x + rng.uniform(0, max(1, box.w - t)), box.y + rng.uniform(0, max(1, box.h - t))))
        return
    front = min(int(t * 1.25), box.h // 2)
    top = pygame.Rect(box.x, box.y, box.w, box.h - front)
    fine = pygame.Rect(box.x + 1, top.bottom, box.w - 2, front)
    surf.fill((252, 251, 249), fine)                        # the front
    surf.fill((226, 226, 232), (fine.x, fine.y, fine.w, max(2, front // 4)))        # shadow of the eaves
    for k in range(max(2, round(fine.w / (2 * t))) + 1):
        x = fine.x + 1 + (fine.w - 2) * k / max(2, round(fine.w / (2 * t)))
        stroke(surf, [(x, fine.y), (x, fine.bottom)], wide, wide * 0.8, rng)
    stroke(surf, [(fine.x, fine.bottom - 1), (fine.right, fine.bottom - 1)], wide * 1.1, wide * 0.8, rng, 0.04)
    if front >= 9:
        door = pygame.Rect(0, 0, int(t * 0.62), front - max(2, t // 6))
        door.midbottom = fine.centerx, fine.bottom
        for x in range(fine.x + int(t * 0.55), fine.right - t // 2, 2 * t):
            pane = pygame.Rect(x, fine.y + front // 3, int(t * 0.7), int(t * 0.5))
            if not pane.inflate(4, 0).colliderect(door):    # a lattice before paper windows
                surf.fill((250, 238, 204), pane)
                pygame.draw.rect(surf, SUMI, pane, 1)
                for k in (1, 2):
                    pygame.draw.line(surf, (90, 86, 92), (pane.x + pane.w * k // 3, pane.y), (pane.x + pane.w * k // 3, pane.bottom - 1))
        surf.fill((206, 184, 160), door)
        for x in (door.x, door.centerx, door.right):
            stroke(surf, [(x, door.y), (x, door.bottom)], wide * 0.8, wide * 0.7, rng)
        stroke(surf, [(door.x - 1, door.y), (door.right + 1, door.y)], wide, wide, rng)
    colour = pale(roof, 0.55, 0.66)
    surf.blit(surface(colour, top.w, top.h), top)
    ridge = top.y + top.h * 2 // 5
    shade = pygame.Surface((top.w, max(1, ridge - top.y)))
    shade.fill((224, 226, 234))                             # the far side turns away from the viewer
    surf.blit(shade, top, special_flags=pygame.BLEND_RGB_MULT)
    layer = pygame.Surface((top.w, top.h), pygame.SRCALPHA)
    gap = max(4, t // 2)
    for x in range(gap, top.w - 2, gap):                    # rows of tiles run down the slope
        for a, b in ((1, ridge - top.y), (ridge - top.y, top.h - 2)):
            if rng.random() < 0.86:
                stroke(layer, [(x, a), (x + rng.uniform(-1, 1), a + (b - a) * rng.uniform(0.7, 1))], 1.5, 1.0, rng, 0.2, SUMI, 125)
    surf.blit(layer, top)
    lift = max(1, t // 7)
    sweep = lambda y, k=1: [(top.x - lift, y - lift * k), (top.x + t * 0.7, y), (top.right - t * 0.7, y), (top.right + lift, y - lift * k)]
    stroke(surf, sweep(ridge), wide * 1.7, wide * 1.4, rng)
    stroke(surf, sweep(top.y + 1), wide, wide * 0.9, rng, 0.05)
    stroke(surf, sweep(top.bottom), wide * 2.1, wide * 1.6, rng)
    for x in (top.x, top.right - 1):
        stroke(surf, [(x, top.y), (x, top.bottom - 2)], wide * 1.1, wide * 0.9, rng, 0.04)


def surface(colour: tuple, w: int, h: int) -> pygame.Surface:
    """A plain wash, a little uneven."""
    tone = 0.965 + 0.06 * over(5, max(1, w // 2), max(1, h // 2))
    s = pygame.surfarray.make_surface(np.clip(np.array(colour, np.float32) * tone[..., None], 0, 255).astype(np.uint8))
    return pygame.transform.smoothscale(s, (w, h))


def paved(surf: pygame.Surface, box: pygame.Rect, t: int, x0: int, y0: int) -> None:
    """A street or a yard: a warm wash with flagstones here and there. ``x0``, ``y0``: its place in the world."""
    surf.blit(surface((246, 240, 230), box.w, box.h), box)
    size = int(t * 1.7)
    for x in range(box.w // t):
        for y in range(box.h // t):
            m = paving_at(x0 + x, y0 + y, size)
            if m is not None:
                surf.blit(m, (box.x + x * t + (t - size) // 2, box.y + y * t + (t - size) // 2))


def pond(surf: pygame.Surface, box: pygame.Rect, t: int) -> None:
    rng = np.random.default_rng(box.x + box.y * 7)
    c, a, b = box.center, box.w / 2, box.h / 2
    pts = [(c[0] + a * math.cos(v) * rng.uniform(0.9, 1), c[1] + b * math.sin(v) * rng.uniform(0.9, 1)) for v in np.linspace(0, 2 * math.pi, 15)[:14]]
    pygame.draw.polygon(surf, (214, 228, 240), pts)
    stroke(surf, pts + pts[:1], max(1.6, t / 7), max(1.2, t / 11), rng, 0.05)
    for _ in range(max(1, box.w * box.h // (t * t) // 8)):
        m = _mark("wave", max(12, int(t * 1.4)), int(rng.integers(6)))
        surf.blit(m, (c[0] + rng.uniform(-0.5, 0.2) * a, c[1] + rng.uniform(-0.6, 0.2) * b))


def field(surf: pygame.Surface, box: pygame.Rect, t: int, colour: tuple, grows: bool) -> None:
    """Furrows with crops, or a meadow."""
    surf.blit(surface(tint(colour), box.w, box.h), box)
    rng = np.random.default_rng(box.x + box.y * 3 + box.w)
    if not grows:
        size = max(12, int(t * 1.4))
        for _ in range(box.w * box.h // (t * t) // 9):
            surf.blit(_mark("tuft", size, int(rng.integers(6))), (box.x + rng.uniform(0, max(1, box.w - size)), box.y + rng.uniform(0, max(1, box.h - size))))
        return
    layer = pygame.Surface(box.size, pygame.SRCALPHA)
    strong = pale(colour, 0.6, 0.56)
    for y in range(t // 2, box.h, max(5, t * 2 // 3)):
        stroke(layer, [(1, y + 2), (box.w - 2, y + 2)], 1.3, 1.0, rng, 0.35, SUMI, 130)
        for x in range(3, box.w - 2, max(4, t // 3)):
            pygame.draw.line(layer, (*strong, 235), (x, y), (x + rng.uniform(-1, 1), y - t * 0.3), max(1, t // 10))
    surf.blit(layer, box)


def sign(kind_picture: pygame.Surface, size: int) -> pygame.Surface:
    """A board over a door: white paper in a frame of four strokes."""
    s = Sketch(36, 5)
    s.patch([(0.05, 0.05), (0.95, 0.05), (0.95, 0.95), (0.05, 0.95)], (255, 254, 250))
    for a, b in (((0.02, 0.07), (0.98, 0.06)), ((0.94, 0.02), (0.93, 0.98)), ((0.98, 0.94), (0.02, 0.93)), ((0.07, 0.98), (0.06, 0.02))):
        s.line([a, b], 0.075, 0.05)
    out = s.done()
    out.blit(kind_picture, (2, 2))
    return out if size == 36 else pygame.transform.smoothscale(out, (size, size))


def ring(screen: pygame.Surface, colour: tuple, box: pygame.Rect, wide: int = 2) -> None:
    """A loop of the brush on the ground around somebody's feet. It is not quite closed."""
    key = ("ring", colour, box.w, box.h, wide)
    def make():
        out = pygame.Surface((box.w + 8, box.h + 8), pygame.SRCALPHA)
        rng = np.random.default_rng(4)
        pts = [(4 + box.w / 2 * (1 + math.cos(a)), 4 + box.h / 2 * (1 + math.sin(a))) for a in np.linspace(-1.9, 4.0, 26)]
        stroke(out, pts, wide + 2.4, wide + 1.0, rng, 0, SUMI, 170)
        stroke(out, pts, wide + 1.2, max(1.2, wide - 0.4), rng, 0, colour, 255)
        return out
    screen.blit(_keep(key, make), (box.x - 4, box.y - 4))


def texture(colour: tuple, style: str) -> np.ndarray:
    """What the blocks of the angled view are covered with, [x, y, rgb]: a pale wash, and joints on roofs and walls."""
    n = art._FIELD
    tone = 0.955 + 0.09 * over(8, n, n)[..., None]
    out = np.array(tint(colour) if style not in ("shingles", "plank") else pale(colour, 0.55, 0.66), np.float32) * tone
    x, y = np.indices((n, n))
    line = np.zeros((n, n), np.float32)
    lifted = step(over(9, n, n), 0.34, 0.44)
    if style == "shingles":                                 # tiles in rows down the slope
        line = np.maximum((x % 8 == 7) * (0.35 + 0.35 * lifted), (y % 16 == 15) * 0.28 * lifted)
    elif style == "masonry":
        line = np.maximum(y % 8 == 7, (x + y // 8 % 2 * 8) % 16 == 15) * lifted * 0.5
    elif style == "plank":
        line = (y % 8 == 7) * 0.5
    line = line[..., None]
    return np.clip(out * (1 - line) + np.array(SUMI, np.float32) * line, 0, 255).astype(np.uint8)


# --------------------------------------------------------- the world map ----
_B = Biome
# biome -> the colour of its wash and how strong it is
_WASH = {_B.GLACIER: ((206, 220, 236), 0.55), _B.TUNDRA: ((206, 212, 206), 0.6), _B.MOUNTAIN: ((190, 188, 196), 0.55), _B.DESERT_SAND: ((238, 220, 172), 0.85),
         _B.DESERT_ROCK: ((230, 204, 170), 0.85), _B.BADLANDS: ((226, 186, 164), 0.85), _B.GRASSLAND: ((206, 220, 170), 0.8),
         _B.SAVANNA: ((226, 218, 160), 0.85), _B.SHRUBLAND: ((208, 212, 168), 0.8), _B.HILLS: ((198, 212, 176), 0.8), _B.MARSH: ((182, 208, 200), 0.85),
         _B.SWAMP: ((166, 190, 178), 0.9), _B.MANGROVE: ((168, 200, 184), 0.9), _B.FOREST_CONIFER: ((160, 188, 172), 0.9),
         _B.FOREST_BROADLEAF: ((174, 204, 160), 0.9), _B.TAIGA: ((180, 200, 194), 0.85), _B.JUNGLE: ((154, 196, 158), 0.95)}
_TILE = 16


def _grow(grid: np.ndarray, n: int) -> np.ndarray:
    """A grid of tiles [x, y] or [x, y, rgb] as a soft picture with ``n`` pixels per tile, values as before."""
    flat = grid.ndim == 2
    rgb = np.repeat(grid[..., None], 3, 2) if flat else grid
    big = pygame.transform.smoothscale(pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8)),
                                       (grid.shape[0] * n, grid.shape[1] * n))
    out = pygame.surfarray.array3d(big).astype(np.float32)
    return out[..., 0] if flat else out


def world_scroll(world) -> pygame.Surface:
    """The planet as an ink painting, ``_TILE`` pixels per world tile: the sea is bare paper with a wash along the
    shores, the land pale washes, and mountains, woods, marshes and dunes each a few strokes of the brush."""
    f, n = world.fields, _TILE
    biome = f["biome"].T
    W, H = biome.shape
    w, h = W * n, H * n
    grain = 0.80 + 0.40 * (0.6 * over(40, w, h) + 0.4 * over(3, w, h))
    rng = np.random.default_rng(world.config.seed)
    dry_land = ~(f["ocean"].T | (biome == int(_B.LAKE)))
    land = _grow(dry_land * 255.0, n) / 255 + (over(12, w, h) - 0.5) * 0.42 > 0.5

    dens, colours = np.zeros((W, H), np.float32), np.zeros((W, H, 3), np.float32) + 240
    for b, (colour, d) in _WASH.items():
        dens[biome == int(b)], colours[biome == int(b)] = d * 255, colour
    wash = np.minimum(1, _grow(dens, n) / 255 * 1.1 * grain) * land
    near = blur(land.astype(np.float32), 24)                # the sea darkens towards the shore and fades outwards
    sea = np.clip(near * 1.7, 0, 1) ** 1.3 * 0.62 * grain * ~land
    shore = land & ~(np.roll(land, 2, 0) & np.roll(land, -2, 0) & np.roll(land, 2, 1) & np.roll(land, -2, 1))
    out = 255 * (1 - wash[..., None]) + _grow(colours, n) * wash[..., None]
    out = out * (1 - sea[..., None]) + np.array((150, 184, 214), np.float32) * sea[..., None]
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
                stroke(layer, [a, bend, b], 3.0, 3.0, rng, 0.05, _SEA, 210)
    high = f["elevation"].T
    for y in range(H):                                    # from the far edge to the near one, so that peaks stand before peaks
        for x in range(W):
            b, (cx, cy) = int(biome[x, y]), ((x + 0.5) * n, (y + 0.5) * n)
            at = lambda dx, dy: (cx + dx * n, cy + dy * n)
            if b == _B.MOUNTAIN:
                for dx, size in ((0.22, 0.62), (-0.12, 0.9 + 0.5 * min(1.0, max(0.0, high[x, y] - 1500) / 3000))):
                    dx += rng.uniform(-0.12, 0.12)
                    top, left, right = at(dx, 0.35 - size), at(dx - 0.52 * size, 0.42), at(dx + 0.5 * size, 0.42)
                    pygame.draw.polygon(layer, (250, 250, 252, 255), [left, top, right])
                    pygame.draw.polygon(layer, (*SUMI, 70), [top, right, at(dx + 0.08 * size, 0.42)])
                    stroke(layer, [left, at(dx - 0.2 * size, 0.38 - 0.55 * size), top], 1.6, 3.2, rng, 0.12)
                    stroke(layer, [top, at(dx + 0.2 * size, 0.36 - 0.5 * size), right], 3.0, 1.0, rng, 0.3)
                    stroke(layer, [at(dx + 0.02 * size, 0.42 - 0.75 * size), at(dx + 0.14 * size, 0.38 - 0.3 * size)], 1.6, 0.8, rng, 0.35)
            elif b == _B.HILLS:
                for dx, dy, size in ((0.18, -0.12, 0.3), (-0.14, 0.14, 0.4)):
                    arc = [at(dx + size * math.cos(t), dy + 0.18 - size * 0.8 * math.sin(t)) for t in np.linspace(math.pi, 0, 7)]
                    stroke(layer, arc, 1.4, 2.8, rng, 0.2)
            elif b in (_B.FOREST_CONIFER, _B.TAIGA):
                for _ in range(4 if b == _B.FOREST_CONIFER else 3):
                    px, py = at(rng.uniform(-0.4, 0.4), rng.uniform(-0.3, 0.4))
                    stroke(layer, [(px, py - 6), (px, py)], 1.0, 4.6, rng, 0.08, alpha=int(rng.uniform(170, 245)))
            elif b in (_B.FOREST_BROADLEAF, _B.JUNGLE, _B.MANGROVE, _B.SAVANNA, _B.SHRUBLAND):
                few = {_B.SAVANNA: 1, _B.SHRUBLAND: 2, _B.JUNGLE: 7}.get(b, 5)
                for _ in range(few):
                    px, py = at(rng.uniform(-0.42, 0.42), rng.uniform(-0.4, 0.4))
                    pygame.draw.circle(layer, (*SUMI, int(rng.uniform(110, 235))), (px, py), rng.uniform(1.6, 3.0 if few > 2 else 2.2))
            elif b in (_B.MARSH, _B.SWAMP):
                for _ in range(3):
                    px, py = at(rng.uniform(-0.4, 0.2), rng.uniform(-0.35, 0.4))
                    stroke(layer, [(px, py), (px + rng.uniform(4, 8), py)], 1.6, 1.0, rng, 0.2)
                    if b == _B.SWAMP:
                        stroke(layer, [(px + 2, py - 1), (px + 3, py - 5)], 1.4, 0.8, rng)
            elif b == _B.DESERT_SAND:
                arc = [at(-0.4 + 0.8 * t, 0.1 - 0.16 * math.sin(t * math.pi) + rng.uniform(-0.03, 0.03)) for t in np.linspace(0, 1, 5)]
                stroke(layer, arc, 0.9, 1.5, rng, 0.45, (168, 134, 92), 220)
            elif b in (_B.DESERT_ROCK, _B.BADLANDS):
                px, py = at(rng.uniform(-0.2, 0.2), rng.uniform(-0.1, 0.25))
                stroke(layer, [(px - 5, py), (px - 3, py - 5), (px + 3, py - 5), (px + 5, py)], 1.6, 1.4, rng, 0.25, (120, 84, 66))
            elif b in (_B.GRASSLAND, _B.TUNDRA) and rng.random() < 0.35:
                px, py = at(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
                for lean in (-2, 0, 2):
                    stroke(layer, [(px, py), (px + lean, py - 4)], 1.2, 0.7, rng, alpha=170)
            elif b < _B.GLACIER and near[int(cx), int(cy)] < 0.02 and rng.random() < 0.10:       # the open sea: a wave now and then
                px, py = at(rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3))
                stroke(layer, [(px - 6, py), (px - 2, py - 2), (px + 2, py), (px + 6, py - 1)], 1.0, 1.0, rng, 0.3, _SEA, 120)
    surf.blit(layer, (0, 0))
    return surf


def zones(scroll: pygame.Surface, danger: np.ndarray, wet: np.ndarray) -> pygame.Surface:
    """The scroll with the danger tiers over the land as pale washes, each a tone further from meadow green."""
    rgb = pygame.surfarray.array3d(scroll).astype(np.float32)
    tint = _grow(np.array(C.TIERS, np.float32)[danger.T.astype(int) - 1], _TILE)
    cover = (_grow(~wet.T * 255.0, _TILE)[..., None] / 255) ** 0.7 * 0.92
    grey = rgb.mean(axis=2, keepdims=True) / 238
    return pygame.surfarray.make_surface(np.clip(rgb * (1 - cover) + tint * np.minimum(grey, 1.04) * cover, 0, 255).astype(np.uint8))


def site_mark(kind: str, rank: str, ruined: bool, size: int) -> pygame.Surface:
    """A place on the scroll: towns are indigo seals, the larger the town; farms and mines dots, the rest ink rings."""
    def make():
        s = Sketch(size, len(kind) + len(rank))
        if kind == "farm":
            s.dab(0.5, 0.5, 0.24, OCHRE, 255), s.line([(0.3, 0.6), (0.5, 0.36), (0.7, 0.6)], 0.10, 0.08)
        elif kind == "mine":
            s.line([(0.28, 0.72), (0.5, 0.3), (0.74, 0.72)], 0.13, 0.10)
        elif ruined:
            s.line([(0.76, 0.3), (0.76, 0.78), (0.24, 0.78), (0.24, 0.24), (0.5, 0.24)], 0.12, 0.08)
        elif kind == "precursor_vault":
            s.patch([(0.1, 0.86), (0.5, 0.12), (0.9, 0.86)], PLUM), s.line([(0.1, 0.86), (0.5, 0.12), (0.9, 0.86), (0.1, 0.86)], 0.11, 0.08)
            s.line([(0.5, 0.14), (0.58, 0.84)], 0.07, 0.05)
        elif kind == "stronghold":                          # a keep with battlements
            s.patch([(0.16, 0.9), (0.2, 0.3), (0.8, 0.3), (0.84, 0.9)], (232, 234, 240))
            s.line([(0.16, 0.9), (0.2, 0.3), (0.8, 0.3), (0.84, 0.9), (0.16, 0.9)], 0.12, 0.10)
            for x in (0.24, 0.5, 0.76):
                s.line([(x, 0.3), (x, 0.12)], 0.14, 0.13)
            s.line([(0.5, 0.88), (0.5, 0.62)], 0.16, 0.14)
        elif kind in ("city", "capital", "fortress") or rank:
            k = {"city": 0.46, "town": 0.38, "village": 0.29, "hamlet": 0.24}.get(rank, 0.42)
            a, b = 0.5 - k, 0.5 + k
            s.patch([(a, a), (b, a + 0.02), (b - 0.01, b), (a + 0.01, b - 0.01)], INDIGO if kind != "capital" else (196, 150, 82))
            s.line([(a, a), (b, a), (b, b), (a, b), (a, a)], 0.08, 0.06)
            if k > 0.36:                                    # carved like a seal: a gate
                s.line([(a + 0.16, b - 0.12), (a + 0.16, a + 0.26), (b - 0.16, a + 0.26), (b - 0.16, b - 0.12)], 0.09, 0.08, WHITE, 245)
        else:
            s.dab(0.5, 0.5, 0.26, (252, 252, 250), 255), s.line([(0.5 + 0.3 * math.cos(a), 0.5 + 0.3 * math.sin(a)) for a in np.linspace(-1.5, 4.4, 14)], 0.17, 0.10)
        return s.done()
    return _keep(("site", kind, rank, ruined, size), make)


# ------------------------------------------------------------- a fight ----
_TALL = {_B.MOUNTAIN: 0.95, _B.GLACIER: 0.7, _B.BADLANDS: 0.6, _B.HILLS: 0.5, _B.TAIGA: 0.4}
_WOODS = {_B.FOREST_CONIFER: "tree_conifer", _B.TAIGA: "tree_conifer", _B.FOREST_BROADLEAF: "tree_broad", _B.JUNGLE: "tree_palm", _B.SWAMP: "tree_wet",
          _B.MANGROVE: "tree_wet", _B.SAVANNA: "tree_gold", _B.DESERT_ROCK: "tree_cactus", _B.SHRUBLAND: "shrub", _B.MARSH: "reed", _B.GRASSLAND: "tree_broad2",
          _B.HILLS: "pine", _B.MOUNTAIN: "pine", _B.BADLANDS: "tree_dead", _B.TUNDRA: "tree_dead"}


def _sun(surf: pygame.Surface, x: int, y: int, r: int, rng) -> None:
    """The red disc behind a fight, laid on with one turn of a broad brush: streaky, and dry where the brush lifts."""
    n = 2 * r + 24
    gx, gy = np.arange(n)[:, None] - n / 2, np.arange(n)[None, :] - n / 2
    d = np.hypot(gx, gy) / r + (over(6, n, n) - 0.5) * 0.05 + (over(24, n, n) - 0.5) * 0.03
    turn = np.arctan2(gy, gx)
    streak = over(30, n, n)[(np.clip(d, 0, 1.2) * 190).astype(int) % n, ((turn + 3.2) * 9).astype(int) % n]         # hairs of the brush follow the turn
    cover = step(1 - d, 0, 0.05) * (0.80 + 0.20 * step(d, 0.6, 0.98)) * np.clip(0.93 + 0.14 * streak, 0.9, 1)
    surf.blit(picture(np.full((n, n, 3), BLOOD, np.float32), cover), (x - n // 2, y - n // 2))


def _range(surf: pygame.Surface, foot: int, tall: float, tone: float, rough: float, rng) -> None:
    """A far range of hills: dark along the crest, dissolving into mist below."""
    w = surf.get_width()
    x = np.arange(w, dtype=np.float32)
    crest = sum(np.sin(x / d * rough + rng.uniform(0, 6)) * a for d, a in ((97, 0.5), (41, 0.3), (17, 0.14), (7, 0.06)))
    crest = foot - tall * (0.55 + 0.45 * crest)
    y = np.arange(foot + 1, dtype=np.float32)[None, :]
    into = y - crest[:, None]
    cover = step(into, -0.8, 1.2) * (tone * np.exp(-np.maximum(into, 0) / (tall * 0.42)) + 0.10 * tone) * np.clip((foot - y) / (tall * 0.3), 0, 1)
    line = step(1.8 - abs(into - 1), 0, 1.4) * np.clip(over(9, w, foot + 1) * 1.8 - 0.45, 0, 1) * min(1, tone * 1.5)
    cover = np.maximum(cover * (0.85 + 0.3 * over(12, w, foot + 1)), line)
    surf.blit(picture(np.broadcast_to(np.array((64, 72, 98), np.float32), (w, foot + 1, 3)), cover), (0, 0))


def battle_ground(size: tuple[int, int], horizon: int, colour: tuple, biome: Biome, night: bool, seed: int) -> pygame.Surface:
    """Where a fight takes place: a red sun over misty ranges, a line of trees, and mostly paper before them."""
    def make():
        w, h = size
        rng = np.random.default_rng(seed)
        surf = pygame.Surface(size)
        surf.fill(WHITE)
        if night:                                           # the sky is one dark wash which thins out downwards
            y = np.arange(horizon + 20, dtype=np.float32)[None, :] / (horizon + 20)
            cover = (0.74 - 0.60 * y ** 1.4) * (0.82 + 0.36 * over(4, w, horizon + 20)) * step(1 - y, 0, 0.12)
            surf.blit(picture(np.broadcast_to(np.array((58, 62, 88), np.float32), (w, horizon + 20, 3)), cover), (0, 0))
        side = 1 if rng.random() < 0.5 else -1
        _sun(surf, int(w * (0.5 + side * rng.uniform(0.16, 0.27))), int(horizon * 0.42), int(min(w, h) * 0.115), rng)
        tall = _TALL.get(biome, 0.28)
        _range(surf, horizon, horizon * tall * 0.95, 0.30, 0.7, rng)
        _range(surf, horizon + 2, horizon * tall * 0.62, 0.48, 1.1, rng)
        near = pygame.surfarray.pixels3d(surf)[:, horizon:]
        y = np.linspace(0, 1, h - horizon, dtype=np.float32)[None, :, None]
        patches = step(blur(over(1, w, h - horizon) * 0.75 + over(3, w, h - horizon) * 0.3, 10)[..., None], 0.36, 0.78)
        cover = (0.30 + 0.70 * patches) * (0.25 + 0.75 * y) * (0.7 if night else 0.62)
        base = np.array(pale(colour, 0.55, 0.62), np.float32) * (0.88 if night else 1.0)
        near[:] = (near * (1 - cover) + base * cover).astype(np.uint8)
        del near
        tree = _WOODS.get(biome)
        wood = biome in (_B.FOREST_CONIFER, _B.FOREST_BROADLEAF, _B.TAIGA, _B.JUNGLE, _B.SWAMP, _B.MANGROVE)
        for down, count, n, fade in ((0, 22 if wood else 5, h // 11, 95), (h // 60, 12 if wood else 3, h // 7, 165), (h // 22, 5 if wood else 2, h // 4, 255)):
            for _ in range(count if tree else 0):
                x = rng.random() * w
                if fade == 255 and abs(x - w / 2) < w * 0.36:       # the foreground stays free for the fighters
                    x = w * (0.05 if x < w / 2 else 0.95)
                n_ = n * 2 // 3 if tree in ("shrub", "reed") else n
                image = art.plant_picture(tree, n_, int(rng.integers(4)))
                surf.blit(art.faded(image, fade) if fade < 255 else image, (int(x - n_ / 2), horizon + down - int(n_ * 0.93)))
        layer = pygame.Surface(size, pygame.SRCALPHA)
        for _ in range(26):                                 # tufts, larger the nearer they are
            t = rng.uniform(0.08, 1) ** 0.8
            m = _mark("tuft" if biome not in (_B.DESERT_SAND, _B.DESERT_ROCK, _B.BADLANDS, _B.MOUNTAIN, _B.GLACIER) else "stone" if biome != _B.GLACIER else "snow",
                      int(12 + 30 * t) // 6 * 6, int(rng.integers(6)))
            layer.blit(m, (rng.uniform(0, w), horizon + (h - horizon) * t - m.get_height() / 2))
        surf.blit(layer, (0, 0))
        surf.blit(seal(), (14, 14))
        return surf
    return _keep(("ground", size, horizon, int(biome), night, seed, colour), make)


def hall(size: tuple[int, int], horizon: int, theme: str) -> pygame.Surface:
    """The room of a dungeon behind a fight: the far wall of its theme between two torches, blood on the stones."""
    from .crawl import look_of
    def make():
        w, h = size
        wall, floor, _ceiling, _glow = look_of(theme)
        surf = pygame.Surface(size)
        surf.fill(WHITE)
        t = fabric(*wall)
        n = len(t)
        x, y = np.arange(w), np.arange(horizon)
        back = t[(x * n // 2 // max(1, horizon)) % n][:, (y * n // 2 // horizon) % n].astype(np.float32)
        torches = w // 5, w * 4 // 5
        lit = 0.30 + sum(0.85 / (1 + ((x[:, None] - at) ** 2 + (y[None, :] - horizon * 0.42) ** 2) / (horizon * 0.42) ** 2) for at in torches)
        lit = np.clip(lit * (0.9 + 0.2 * over(5, w, horizon)), 0.25, 1)[..., None]
        back = back * lit + np.array((52, 54, 72), np.float32) * (1 - lit)
        pygame.surfarray.pixels3d(surf)[:, :horizon] = np.clip(back, 0, 255).astype(np.uint8)
        y = np.linspace(0, 1, h - horizon, dtype=np.float32)[None, :, None]
        cover = np.clip((1 - y) ** 2 * 0.75 + 0.16, 0, 0.8) * (0.85 + 0.3 * over(4, w, h - horizon)[..., None])
        base = np.array(pale(floor[0], 0.5, 0.40), np.float32)
        pygame.surfarray.pixels3d(surf)[:, horizon:] = (255 * (1 - cover) + base * cover).astype(np.uint8)
        rng = np.random.default_rng(len(theme) * 7)
        for k in range(5):                                  # joints of the floor, closer together the farther away
            y_ = horizon + (h - horizon) * (0.05 + 0.95 * (k / 5) ** 1.7)
            stroke(surf, [(rng.uniform(0, w * 0.2), y_), (rng.uniform(w * 0.7, w), y_)], 1.4 + k * 0.5, 1.0, rng, 0.35, SUMI, 170)
        for k in range(-5, 6):
            stroke(surf, [(w / 2 + k * w * 0.085, horizon + 2), (w / 2 + k * w * 0.30, h)], 1.2, 3.4, rng, 0.30)
        stroke(surf, [(0, horizon), (w, horizon)], 4.5, 3.0, rng, 0.05)
        for at in torches:
            stroke(surf, [(at, horizon * 0.72), (at, horizon * 0.46)], 5, 8, rng)
            for r, c in ((0.13, (238, 196, 150)), (0.085, BLOOD), (0.04, (250, 232, 190))):
                s = [(at - horizon * r * 0.5, horizon * 0.45), (at, horizon * (0.42 - r)), (at + horizon * r * 0.5, horizon * 0.45)]
                pygame.draw.polygon(surf, c, s)
                pygame.draw.circle(surf, c, (at, int(horizon * 0.44)), int(horizon * r * 0.5))
        surf.blit(seal(), (14, 14))
        return surf
    return _keep(("hall", size, horizon, theme), make)


def blood(screen: pygame.Surface, x: int, foot: int, n: int, wound: float, seed: int) -> None:
    """What a wound of ``wound`` (0 to 1) leaves on a creature ``n`` pixels tall and on the ground before it."""
    if wound <= 0.02:
        return
    rng = np.random.default_rng(seed)
    many = 1 + int(wound * 5)
    for k in range(many):
        px, py = x + rng.uniform(-0.22, 0.22) * n, foot - rng.uniform(0.25, 0.72) * n
        a = rng.uniform(-0.9, 0.9) - math.pi / 2 + math.pi * (k % 2)
        r = n * rng.uniform(0.05, 0.09) * (0.7 + wound * 0.6)
        dab(screen, px, py, r, BLOOD, 235, 0.8, k)
        for j in range(4):                                  # drops fly off in one direction
            far = r * (1.2 + j * rng.uniform(0.5, 0.9))
            dab(screen, px + math.cos(a) * far, py + math.sin(a) * far, max(1.4, r * (0.42 - 0.08 * j)), BLOOD, 235, 1, j + k)
    dab(screen, x + rng.uniform(-0.1, 0.1) * n, foot + n * 0.07, n * 0.26 * wound ** 0.5, BLOOD, 205, 0.30, seed)


def fallen(screen: pygame.Surface, x: float, y: float, n: int, seed: int) -> None:
    """The place where somebody died: a pool, and one stroke across it."""
    rng = np.random.default_rng(seed)
    dab(screen, x, y, n * 0.34, BLOOD, 190, 0.34, seed), dab(screen, x + n * 0.12, y + n * 0.03, n * 0.18, BLOOD, 225, 0.36, seed + 1)
    for _ in range(5):
        dab(screen, x + rng.uniform(-0.5, 0.5) * n, y + rng.uniform(-0.12, 0.12) * n, max(1.5, n * rng.uniform(0.015, 0.04)), BLOOD, 235, 0.7, seed)


def slash(screen: pygame.Surface, box: pygame.Rect) -> None:
    """One red stroke under a group that can be picked."""
    def make():
        out = pygame.Surface((box.w + 24, 26), pygame.SRCALPHA)
        rng = np.random.default_rng(box.w)
        stroke(out, [(6, 15), (box.w * 0.4, 9), (box.w + 18, 13)], 9, 3, rng, 0.05, BLOOD, 235)
        return out
    screen.blit(_keep(("slash", box.w), make), (box.x - 12, box.bottom - 10))


# ------------------------------------------------------------ dungeons ----
TEXELS = 384                        # side of a wall texture; two tiles of the dungeon


def _seams(count: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Broken stone: how far each pixel is from the nearest joint, in pixels, and a tone for each stone."""
    n = 192
    rng = np.random.default_rng(seed)
    which, seam = art._cells(rng, count, n)
    tone = rng.random(int(which.max()) + 1).astype(np.float32)[which]
    def larger(v):                                          # from the middle of four copies, so that it still repeats without a seam
        m = TEXELS // 2
        return np.roll(brush.resized(np.tile(v, (2, 2)), (2 * TEXELS, 2 * TEXELS))[m:m + TEXELS, m:m + TEXELS], (m, m), (0, 1))
    return larger(np.clip(seam / 24, 0, 1)) * 48, larger(tone)


def fabric(colour: tuple, style: str) -> np.ndarray:
    """A wall, floor or ceiling as a painter would hint at it, [x, y, rgb]: a pale wash and some of the joints."""
    return _keep(("fabric", colour, style), lambda: _weave(colour, style))


def layers(texture_: np.ndarray) -> np.ndarray:
    """The texture as it is, and twice softer: for what is far away, where single lines would turn to dots."""
    def make():
        out = [texture_.astype(np.float32)]
        for wide in (2, 5, 11):
            v = out[0]
            for axis in (0, 1):
                total = np.concatenate([v, v, v], axis).cumsum(axis)
                n = v.shape[axis]
                at = np.arange(n) + n
                v = (np.take(total, at + wide // 2, axis) - np.take(total, at + wide // 2 - wide, axis)) / wide
            out.append(v)
        return np.stack(out[1:])
    return _keep(("layers", id(texture_)), lambda: (make(), texture_))[0]


def _weave(colour: tuple, style: str) -> np.ndarray:
    n = TEXELS
    cell = n // 2
    tile = lambda cells, dx=0: brush.noise(cells)[(np.arange(n) * 512 // n + dx)[:, None] % 512, (np.arange(n) * 512 // n)[None, :]]
    slow, mid, fine = tile(1), tile(2), tile(24)
    base = np.array(pale(colour, 0.72, 0.70), np.float32)
    wash = 0.35 + 0.65 * step(slow, 0.25, 0.75)             # some places are left as paper
    ink = np.zeros((n, n), np.float32)
    x, y = np.indices((n, n)).astype(np.float32)
    x, y = x + (slow - 0.5) * 9, y + (mid - 0.5) * 7        # nobody draws a straight line
    press = 1.1 + 2.4 * mid                                 # half the thickness of a line
    broken = step(tile(2, 77), 0.26, 0.36)                  # where the brush was lifted
    line = lambda d, k=1.0: step(press * k - d, -1.3, 1.3)
    to = lambda v, every: np.abs((v + every / 2) % every - every / 2)       # distance to the nearest line of a row
    tones = None
    if style in ("masonry", "plates"):
        bw, bh = (cell, cell // 2) if style == "masonry" else (cell, cell)
        row = np.floor(y / bh)
        u = x + (row % 2) * bw / 2 * (style == "masonry")
        ink = np.maximum(line(to(y, bh)), line(to(u, bw))) * broken
        tones = np.random.default_rng(5).random((8, 8)).astype(np.float32)[(u // bw).astype(int) % 2 + 2 * ((row % 4).astype(int) > 1), row.astype(int) % 8]
        if style == "plates":
            rivet = np.hypot(to(x - 20, cell), to(y - 20, cell))
            ink = np.maximum(ink, step(7 - rivet, 0, 2) * 0.8)
            ink = np.maximum(ink, step(7 - np.hypot(to(x + 20, cell), to(y + 20, cell)), 0, 2) * 0.8)
    elif style in ("rock", "ice", "embers", "pebble", "cobble"):
        many = {"rock": 3, "ice": 2, "embers": 3, "pebble": 9, "cobble": 6}[style]
        seam, tones = _seams(many, many * 7 + sum(colour) % 5)
        ink = line(seam, 0.95) * (broken if style in ("rock", "ice") else np.maximum(broken, 0.35))
        if style in ("rock", "ice"):                        # the axe-cut strokes that give a rock its body
            hatch = line(to(x * 0.8 + y * 0.45, 26), 0.5) * step(tile(1, 200), 0.62, 0.72) * step(seam, 3, 9)
            ink = np.maximum(ink, hatch * (0.65 if style == "rock" else 0.35))
        if style == "embers":                               # a warm glow in the joints, ochre and never red
            glow = np.exp(-seam / 7) * step(tile(2, 40), 0.40, 0.55)
    elif style in ("plank", "timber"):
        u, v = (x, y) if style == "timber" else (y, x)
        ink = np.maximum(line(to(u, cell / 4)) * np.maximum(broken, 0.4), line(to(u + 18 * np.sin(v / 60), cell / 8), 0.35) * broken * 0.6)
        if style == "timber":
            for at in (22, cell - 22):
                ink = np.maximum(ink, line(to(y - at, cell), 1.1))
        tones = np.random.default_rng(2).random(8).astype(np.float32)[(u // (cell / 4)).astype(int) % 8]
    elif style == "resin":                                  # cells of a hive
        w, h = n / 6, n / 8
        row = np.floor(y / h)
        u, v = (x + (row % 2) * w / 2) % w - w / 2, y % h - h / 2
        d = np.maximum(np.abs(u) / w, np.abs(u) / w * 0.5 + np.abs(v) / h * 0.92)
        ink = step(d, 0.445, 0.485) * np.maximum(broken, 0.45) * (0.7 + 0.5 * mid)
        tones = np.clip(1 - d * 2, 0, 1)
    elif style == "earthwall":
        seam, tones = _seams(5, 11)
        ink = line(seam, 0.7) * step(tile(1, 120), 0.55, 0.62)
        post = to(x, cell)
        ink = np.maximum(ink * (post > 16), np.maximum(line(np.abs(post - 15), 1.2), line(np.abs(post - 5), 0.4) * broken))
    elif style == "layered":
        ink = np.maximum(line(to(y + 14 * (slow - 0.5) * 2, cell / 5)) * broken, line(to(x + 40 * slow, cell), 0.6) * step(tile(2, 9), 0.6, 0.7))
        tones = np.random.default_rng(8).random(16).astype(np.float32)[(y // (cell / 5)).astype(int) % 10]
    else:                                                   # earth, snow, sand: specks and a few short strokes
        ink = step(tile(26, 13), 0.80, 0.88) * step(mid, 0.45, 0.6) * (0.7 if style != "snow" else 0.35)
        ink = np.maximum(ink, line(to(y, cell / 3), 0.4) * step(tile(2, 31), 0.66, 0.74) * 0.6)
    if tones is not None:
        wash = np.clip(wash * (0.55 + 0.75 * tones), 0, 1)
    out = 255 * (1 - wash[..., None]) + base * wash[..., None]
    if style == "embers":
        out = out * (1 - glow[..., None] * 0.9) + np.array((238, 176, 112) if colour[0] < 118 else (206, 170, 216), np.float32) * glow[..., None] * 0.9
    ink = (np.clip(ink, 0, 1) * np.clip(0.72 + 0.5 * fine, 0.6, 1) * 0.92)[..., None]
    return np.clip(out * (1 - ink) + np.array(SUMI, np.float32) * ink, 0, 255).astype(np.uint8)


def stair(screen: pygame.Surface, box: pygame.Rect, down: bool, way: tuple[int, int], lit: bool) -> None:
    """Steps seen from above, along the ``way`` one walks onto them: down into the dark, or up with an arrow."""
    def make():
        n, (w, h) = 5, box.size
        out = pygame.Surface(box.size)
        out.fill((236, 236, 240))
        rng = np.random.default_rng(w)
        length = h if way[1] else w
        flip = way in ((0, -1), (-1, 0))
        for k in range(n):
            tone = (238, 204, 160, 108, 52)[k] if down else (214, 226, 236, 246, 255)[k]
            colour = (tone, tone, min(255, tone + 6))
            if lit and down:                                # lamps burn at the foot of the stair
                colour = tuple(int(v * (1 - k / 5) + c * k / 5) for v, c in zip(colour, (240, 200, 130)))
            a, b = length * k // n, length * (k + 1) // n
            if flip:
                a, b = length - b, length - a
            out.fill(colour, (0, a, w, b - a) if way[1] else (a, 0, b - a, h))
        for k in range(1, n):
            a = length * (n - k if flip else k) // n
            stroke(out, [(1, a), (w - 1, a)] if way[1] else [(a, 1), (a, h - 1)], max(1.3, w / 22), max(1, w / 30), rng, 0.08)
        edge = [(1, 1), (w - 2, 1), (w - 2, h - 2), (1, h - 2), (1, 1)]
        for a, b in zip(edge, edge[1:]):
            stroke(out, [a, b], max(1.6, w / 14), max(1.2, w / 20), rng, 0.04)
        if not down and w >= 12:
            (dx, dy), r, (cx, cy) = way, w * 0.27, (w / 2, h / 2)
            tip = (cx + dx * r, cy + dy * r)
            stroke(out, [(cx - dx * r, cy - dy * r), tip], w / 10, w / 12, rng)
            for side in (1, -1):
                stroke(out, [tip, (cx + side * dy * r * 0.7, cy + side * dx * r * 0.7)], w / 10, w / 16, rng)
        return out
    screen.blit(_keep(("stair", box.size, down, way, lit), make), box)


def plan(v: dict, t: int, wall: tuple, floor: tuple) -> pygame.Surface:
    """The known part of a dungeon floor from above, ``t`` pixels per tile: rooms are paper, rock is a grey wash, and a
    line of the brush runs where they meet."""
    def make():
        n = v["size"]
        rows = v["map"]
        out = pygame.Surface((n * t, n * t))
        out.fill(WHITE)
        rng = np.random.default_rng(n)
        rock, ground_ = pale(wall, 0.4, 0.56), pale(floor, 0.5, 0.86)
        known = lambda x, y: rows[y][x] if 0 <= y < n and 0 <= x < n else " "
        for y in range(n):
            for x in range(n):
                if known(x, y) != " ":
                    out.fill(rock if known(x, y) == "#" else ground_, (x * t, y * t, t, t))
        px = pygame.surfarray.pixels3d(out)
        there = (px.min(axis=2) < 255)[..., None]           # an uneven wash, but no spots on the bare paper
        px[:] = np.where(there, np.clip(px * (0.93 + 0.14 * over(2, n * t, n * t))[..., None], 0, 254), 255).astype(np.uint8)
        del px
        wide = max(1.5, t / 7)
        for y in range(n + 1):
            for x in range(n + 1):
                here = known(x, y) == "#"
                for other, a, b in ((known(x - 1, y), (x, y), (x, y + 1)), (known(x, y - 1), (x, y), (x + 1, y))):
                    if here != (other == "#") and " " not in (other, known(x, y)):
                        stroke(out, [(a[0] * t, a[1] * t), (b[0] * t, b[1] * t)], wide, wide * 0.8, rng, 0.05)
        for y in range(n):
            for x in range(n):
                tile = known(x, y)
                if tile in "+LS":                           # doors: a leaf across the gap, barred when it is locked
                    box = pygame.Rect(x * t, y * t, t, t).inflate(-t // 4, -t // 4)
                    out.fill({"+": (222, 196, 164), "L": (206, 176, 150), "S": (208, 194, 222)}[tile], box)
                    for a, b in ((box.topleft, box.topright), (box.topright, box.bottomright), (box.bottomright, box.bottomleft), (box.bottomleft, box.topleft)):
                        stroke(out, [a, b], wide, wide * 0.8, rng)
                    if tile == "L":
                        stroke(out, [box.topleft, box.bottomright], wide, wide, rng), stroke(out, [box.bottomleft, box.topright], wide, wide, rng)
        return out
    return _keep(("plan", tuple(v["map"]), t, wall, floor), make)


def stone(screen: pygame.Surface, box: pygame.Rect, awake: bool) -> None:
    """A waystone: a standing rock with a rope of straw around it, and a sign that shines blue once it is awake."""
    def make():
        n = max(12, int(box.h * 1.3))
        s = Sketch(n, 3)
        shape = [(0.22, 0.96), (0.28, 0.4), (0.42, 0.08), (0.6, 0.06), (0.74, 0.36), (0.8, 0.96)]
        s.patch(shape, (238, 238, 243)), s.dab(0.62, 0.6, 0.18, (170, 174, 190), 170, 1.8)
        s.line(shape[:3], 0.045, 0.03, dry=0.05), s.line(shape[2:], 0.05, 0.085), s.line([shape[0], shape[-1]], 0.05, 0.05)
        s.line([(0.26, 0.46), (0.5, 0.52), (0.76, 0.45)], 0.075, 0.07, OCHRE), s.line([(0.26, 0.49), (0.5, 0.56), (0.76, 0.48)], 0.02, 0.02)
        for x in (0.38, 0.62):
            s.line([(x, 0.54), (x - 0.02, 0.60), (x + 0.02, 0.66)], 0.05, 0.03, WHITE, 255), s.line([(x + 0.03, 0.54), (x + 0.01, 0.60), (x + 0.05, 0.66)], 0.014, 0.014)
        blue = (72, 138, 196) if awake else (150, 150, 160)
        if awake:
            s.dab(0.5, 0.29, 0.17, (170, 208, 236), 220)
        s.line([(0.5, 0.16), (0.5, 0.40)], 0.05, 0.03, blue, 255), s.line([(0.42, 0.26), (0.59, 0.24)], 0.05, 0.03, blue, 255)
        return s.done()
    image = _keep(("stone", box.h, awake), make)
    screen.blit(image, image.get_rect(midbottom=(box.centerx, box.bottom + 1)))


def flat_mark(m: pygame.Surface) -> pygame.Surface:
    """Strokes on the ground as somebody sees them who looks across it."""
    return _keep(("flat", id(m)), lambda: (pygame.transform.smoothscale(m, (m.get_width(), max(4, m.get_height() * 5 // 9))), m))[0]


def gate(canvas: pygame.Surface, foot: tuple[int, int], w: int, lit: bool) -> None:
    """A stair into the ground in a frame of stone, seen at an angle; ``w`` pixels wide."""
    def make():
        n = int(w * 1.7)
        out = pygame.Surface((n, n // 2 + 8), pygame.SRCALPHA)
        c = n / 2, (n // 2 + 8) / 2
        rng = np.random.default_rng(w)
        loop = lambda k: [(c[0] + dx * k, c[1] + dy * k / 2) for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0), (0, -1))]
        pygame.draw.polygon(out, (242, 238, 232) if lit else (232, 232, 238), loop(w * 0.76))
        k = w * 0.56
        pygame.draw.polygon(out, (240, 204, 142) if lit else (54, 54, 66), loop(k))
        for j in range(4):                                  # steps leading down from the lower left
            t, u = j / 4.5, k / 4.5
            a, b = (c[0] - k + k * t, c[1] - k / 2 * t), (c[0] + k * t, c[1] + k / 2 - k / 2 * t)
            tone = 246 - (18 if lit else 46) * j
            pygame.draw.polygon(out, (tone, tone, min(255, tone + 4)), [a, (a[0] + u, a[1] - u / 2), (b[0] + u, b[1] - u / 2), b])
            stroke(out, [(a[0] + u, a[1] - u / 2), (b[0] + u, b[1] - u / 2)], max(1.4, w / 28), max(1, w / 36), rng)
        for k_, wide in ((w * 0.56, w / 22), (w * 0.76, w / 15)):
            for a, b in zip(loop(k_), loop(k_)[1:]):
                stroke(out, [a, b], max(1.5, wide), max(1.2, wide * 0.7), rng, 0.05)
        return out
    image = _keep(("gate", w, lit), make)
    canvas.blit(image, image.get_rect(center=foot))


def rose(canvas: pygame.Surface, c: tuple[int, int], font: pygame.font.Font, points: list) -> None:
    """Where north is: ``points`` are (letter, x, y) around the middle."""
    dab(canvas, *c, 27, WHITE, 235)
    ring(canvas, (190, 200, 214), pygame.Rect(c[0] - 25, c[1] - 25, 50, 50), 2)
    for name, x, y in points:
        if name == "N":
            stroke(canvas, [c, (c[0] + x * 0.5, c[1] + y * 0.5)], 6, 2, np.random.default_rng(1))
        mark = font.render(name, True, SUMI if name == "N" else (140, 138, 146))
        canvas.blit(mark, mark.get_rect(center=(c[0] + x, c[1] + y)))


def frame(screen: pygame.Surface, rect: pygame.Rect, colour: tuple, wide: float = 1.6, dry: float = 0.03) -> None:
    """Four pulls of the brush around a panel or a button."""
    def make():
        w, h = rect.size
        out = pygame.Surface(rect.size, pygame.SRCALPHA)
        rng = np.random.default_rng(w * 3 + h)
        r = lambda: rng.uniform(-0.7, 0.7)
        e = 1 + wide / 2
        for a, b in (((e, h - e), (e + r(), 1)), ((1, e), (w - 2, e + r())), ((w - e, 1), (w - e + r(), h - 2)), ((w - 1, h - e), (1, h - e + r()))):
            stroke(out, [a, b], wide * 1.35, wide * 0.8, rng, dry, colour, 225)
        return out
    screen.blit(_keep(("frame", rect.size, colour, wide), make, 900), rect)


def door(wall_: np.ndarray, tile: str) -> np.ndarray:
    """A wall with a door of planks in it, one tile wide: under a round arch, with iron bands; a locked one is barred."""
    def make():
        n = TEXELS // 2
        out = pygame.surfarray.make_surface(wall_[:n, :n])
        rng = np.random.default_rng(6)
        x0, x1, top, foot = n * 0.17, n * 0.83, n * 0.34, n - 1
        arch = [(x0, foot), (x0, top)] + [(n / 2 - (n / 2 - x0) * math.cos(a), top - n * 0.20 * math.sin(a)) for a in np.linspace(0, math.pi, 12)] + [(x1, top), (x1, foot)]
        pygame.draw.polygon(out, {"L": (206, 182, 160), "S": (212, 200, 226)}.get(tile, (224, 200, 170)), arch)
        for k in range(1, 5):
            x = x0 + (x1 - x0) * k / 5
            stroke(out, [(x, foot), (x + 1, top - n * 0.17 * math.sin(math.pi * k / 5))], 2.6, 1.8, rng, 0.10)
        for y in (0.48, 0.82):
            stroke(out, [(x0, n * y), (x1, n * y)], 9, 7, rng, 0.03)
        stroke(out, arch, 7, 7, rng, 0.02)
        if tile == "L":
            stroke(out, [(x0 - 6, n * 0.66), (x1 + 6, n * 0.63)], 17, 14, rng, 0.02)
            pygame.draw.circle(out, (232, 190, 110), (n // 2, int(n * 0.645)), 12), pygame.draw.circle(out, SUMI, (n // 2, int(n * 0.645)), 12, 3)
        else:
            stroke(out, [(x1 - 20 + 7 * math.cos(a), n * 0.64 + 7 * math.sin(a)) for a in np.linspace(0, 6.3, 9)], 3.2, 3.2, rng)
        return pygame.surfarray.array3d(out)
    return _keep(("door", int(wall_[::7, ::7].sum()), tile), make)
