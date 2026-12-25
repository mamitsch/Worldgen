"""Animals the free tile sets do not have, drawn by code at 32 x 32 pixels in the same manner:
seen from the side, lit from the upper left, with a dark outline and a hard shadow to the lower right.

    surface = draw("horse")

A picture is a list of soft shapes (ellipses and tapered limbs) painted back to front at eight times the size
and then reduced, so that the edges fall on whole pixels.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

N, S = 32, 8                    # pixels of the finished picture, samples per pixel
GROUND = 28.0
_Y, _X = np.mgrid[0:N * S, 0:N * S].astype(np.float32) / S + 0.5 / S


def rgb(h) -> tuple[int, int, int]:
    return tuple(int(h[k:k + 2], 16) for k in (0, 2, 4)) if isinstance(h, str) else h


class Canvas:
    def __init__(self, seed: int):
        self.colour = np.zeros((N * S, N * S, 3), np.float32)
        self.on = np.zeros((N * S, N * S), bool)
        self.rng = np.random.default_rng(seed)
        self.pattern = None                 # colour(x, y, base) laid over the parts that ask for it

    def _paint(self, inside, nx, ny, colour, fur=0.10, pattern=False, belly=None):
        light = np.clip(0.98 - 0.36 * nx - 0.46 * ny, 0.42, 1.45)
        base = np.broadcast_to(np.array(rgb(colour), np.float32), inside.shape + (3,)).copy()
        if belly is not None:
            base[ny > 0.42] = rgb(belly)
        if pattern and self.pattern is not None:
            base = self.pattern(_X, _Y, base)
        grain = self.rng.random((N, N), np.float32).repeat(S, 0).repeat(S, 1)
        light = light * (1 - fur / 2 + fur * grain)
        self.colour[inside] = np.clip(base * light[..., None], 0, 255)[inside]
        self.on |= inside

    def ball(self, x, y, rx, ry, colour, angle=0.0, **kw):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        dx, dy = _X - x, _Y - y
        u, v = (dx * c + dy * s) / rx, (-dx * s + dy * c) / ry
        self._paint(u * u + v * v <= 1, u * c - v * s, u * s + v * c, colour, **kw)

    def limb(self, points, widths, colour, **kw):
        """A tapered stroke through the points."""
        best = np.full(_X.shape, 9.0, np.float32)
        nx, ny = np.zeros_like(best), np.zeros_like(best)
        for (x0, y0), (x1, y1), w0, w1 in zip(points, points[1:], widths, widths[1:]):
            lx, ly = x1 - x0, y1 - y0
            t = np.clip(((_X - x0) * lx + (_Y - y0) * ly) / max(1e-6, lx * lx + ly * ly), 0, 1)
            r = np.maximum(0.3, (w0 + (w1 - w0) * t) / 2)
            dx, dy = (_X - x0 - t * lx) / r, (_Y - y0 - t * ly) / r
            d = np.hypot(dx, dy)
            near = d < best
            best[near], nx[near], ny[near] = d[near], dx[near], dy[near]
        self._paint(best <= 1, nx, ny, colour, **kw)

    def spike(self, points, colour, **kw):
        """A flat filled polygon."""
        m = pygame.Surface((N * S, N * S))
        pygame.draw.polygon(m, (255, 255, 255), [(x * S, y * S) for x, y in points])
        inside = pygame.surfarray.array3d(m)[:, :, 0].T > 0
        flat = np.zeros_like(_X)
        self._paint(inside, flat, flat, colour, **kw)

    def surface(self, shadow=True, dots=()) -> pygame.Surface:
        cover = self.on.reshape(N, S, N, S).mean((1, 3))
        total = (self.colour * self.on[..., None]).reshape(N, S, N, S, 3).sum((1, 3))
        count = np.maximum(1, self.on.reshape(N, S, N, S).sum((1, 3)))
        solid = cover >= 0.38
        out = np.zeros((N, N, 4), np.uint8)
        out[..., :3] = total / count[..., None]
        for x, y, colour in dots:
            if solid[int(y), int(x)]:
                out[int(y), int(x), :3] = rgb(colour)
        pad = np.pad(solid, 1)
        edge = (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]) & ~solid
        if shadow:                          # the picture thrown to the right and down
            for y in range(N):
                for x in range(N):
                    k = int((GROUND - y) * 0.55)
                    if solid[y, x] and y > 14 and x + k + 1 < N and int(GROUND - (GROUND - y) * 0.3) < N:
                        yy = int(GROUND - (GROUND - y) * 0.3)
                        if not solid[yy, x + k + 1]:
                            out[yy, x + k + 1] = (0, 0, 0, 255)
        out[solid, 3] = 255
        out[edge] = (14, 10, 10, 255)
        s = pygame.Surface((N, N), pygame.SRCALPHA)
        pygame.surfarray.blit_array(s, out[..., :3].transpose(1, 0, 2))
        alpha = pygame.surfarray.pixels_alpha(s)
        alpha[:] = out[..., 3].T
        del alpha
        return s


# ------------------------------------------------------------- patterns ----
def stripes(colour, step=2.6, share=0.42, slant=0.25):
    def f(x, y, base):
        base[((x + slant * y + 0.6 * np.sin(y * 1.1)) % step) < step * share] = rgb(colour)
        return base
    return f


def spots(colour, step=2.7, share=0.36):
    def f(x, y, base):
        row = np.floor(y / step)
        u, v = (x + (row % 2) * step / 2) % step - step / 2, y % step - step / 2
        base[u * u + v * v < (step * share) ** 2] = rgb(colour)
        return base
    return f


def patches(colour, step=3.4):
    def f(x, y, base):
        base[(np.sin(x * 6.28 / step + np.sin(y * 1.7)) + np.sin(y * 6.28 / step + np.cos(x * 1.3))) > -0.35] = rgb(colour)
        return base
    return f


# ----------------------------------------------------------------- beasts ----
def quad(c: Canvas, main, belly=None, legs=None, head=None, length=13.0, deep=7.0, leg=7.0, thick=2.4, neck=3.5, rise=35.0,
         nw=4.6, skull=2.9, snout=3.0, sw=2.4, muzzle=None, ears="round", ear=None, horns=None, horn="e8dcb8", tail="thin",
         tip=None, mane=None, hump=0.0, eye="101010", hoof=None, pattern=None, fur=0.12, x=17.5):
    """A four-legged animal looking to the left. Lengths in pixels, ``rise``: how steeply the neck stands."""
    c.pattern = pattern
    legs, head = legs or main, head or main
    far = tuple(int(v * 0.62) for v in rgb(legs))
    top = GROUND - leg - deep / 2
    front, back = x - length / 2 + deep * 0.36, x + length / 2 - deep * 0.36
    def shank(px, colour, bend):
        c.limb([(px, top + deep * 0.1), (px + bend, GROUND - leg * 0.45), (px - 0.2, GROUND - 0.6)],
               [thick * 1.6, thick, thick * 0.82], colour, fur=fur)
        c.limb([(px - 0.9, GROUND - 0.7), (px + 0.3, GROUND - 0.7)], [thick * 0.8] * 2, hoof or colour)
    shank(front + 1.9, far, -0.3), shank(back - 2.2, far, 0.7)
    end = (back + deep * 0.3, top - deep * 0.18)
    if tail == "thin":
        c.limb([end, (end[0] + 2.2, end[1] + 2.5), (end[0] + 2.0, end[1] + 7)], [1.3, 1.0, 0.9], tip or main)
    elif tail == "tuft":
        c.limb([end, (end[0] + 2.4, end[1] + 2.5), (end[0] + 2.2, end[1] + 7)], [1.2, 0.9, 0.9], main)
        c.ball(end[0] + 2.2, end[1] + 7.6, 1.2, 1.7, tip or main)
    elif tail == "bush":
        c.limb([end, (end[0] + 3.2, end[1] + 2.2), (end[0] + 5.4, end[1] + 5.4)], [2.0, 4.0, 2.4], main, fur=0.3)
        c.ball(end[0] + 5.6, end[1] + 5.8, 1.3, 1.3, tip or main)
    elif tail == "ring":
        c.pattern = stripes(tip, 2.4, 0.5, 0.0)
        c.limb([end, (end[0] + 3.4, end[1] + 1.4), (end[0] + 6.0, end[1] + 4.2)], [2.2, 3.4, 2.4], main, pattern=True)
        c.pattern = pattern
    elif tail == "long":
        c.limb([end, (end[0] + 3.0, end[1] + 3.6), (end[0] + 5.8, end[1] + 2.6), (end[0] + 6.4, end[1] - 0.6)],
               [1.9, 1.6, 1.5, 1.4], main, pattern=True)
        c.ball(end[0] + 6.4, end[1] - 0.8, 0.9, 1.1, tip or main)
    elif tail == "up":                      # the squirrel's
        c.limb([end, (end[0] + 3.8, end[1] - 1), (end[0] + 3.4, end[1] - 8), (end[0] + 0.6, end[1] - 10)],
               [2.4, 4.2, 4.6, 2.6], tip or main, fur=0.35)
    elif tail == "flat":
        c.limb([end, (end[0] + 6.5, end[1] + 4.8)], [3.0, 4.4], tip or main, fur=0.05)
    elif tail == "horse":
        c.limb([end, (end[0] + 2.6, end[1] + 3), (end[0] + 2.2, end[1] + 9)], [1.6, 2.8, 1.4], tip or main, fur=0.3)
    elif tail == "short":
        c.ball(end[0] + 0.7, end[1] + 0.4, 1.3, 1.2, tip or main)
    if hump:
        c.ball(front + 1.2, top - deep * 0.32, deep * 0.55, deep * 0.3 + hump, main, fur=fur)
    c.ball(back - deep * 0.02, top, deep * 0.5, deep * 0.52, main, belly=belly, pattern=True, fur=fur)
    c.ball(x, top + deep * 0.04, length / 2, deep * 0.47, main, belly=belly, pattern=True, fur=fur)
    c.ball(front, top, deep * 0.5, deep * 0.53, main, belly=belly, pattern=True, fur=fur)
    shank(front - 0.8, legs, -0.3), shank(back + 0.6, legs, 0.9)
    a = math.radians(rise)
    nx, ny = front - 0.8 - neck * math.cos(a), top - deep * 0.18 - neck * math.sin(a)
    if mane == "lion":
        c.ball(nx + 0.7, ny + 0.6, skull * 1.75, skull * 1.85, tip or "6a3a1a", fur=0.4)
    c.limb([(front, top - deep * 0.02), (nx, ny)], [nw * 1.35, nw * 0.86], main, pattern=True, belly=belly, fur=fur)
    if mane and mane != "lion":
        c.limb([(front + 1.6, top - deep * 0.45), (nx + nw * 0.32, ny - nw * 0.3)], [1.5, 1.9], mane, fur=0.3)
    if horns:
        antlers(c, horns, nx, ny - skull * 0.6, horn)
    if ears in ("round", "point", "long", "big", "tiny"):
        size = {"round": 1.25, "point": 1.5, "long": 1.4, "big": 2.0, "tiny": 0.8}[ears]
        for k, dx in enumerate((1.6, -0.2)):
            shade = ear or (tuple(int(v * 0.7) for v in rgb(head)) if k == 0 else head)
            if ears in ("round", "big", "tiny"):
                c.ball(nx + dx, ny - skull * 0.86, size, size, shade)
            elif ears == "point":
                c.spike([(nx + dx - 1.1, ny - skull * 0.6), (nx + dx + 0.3, ny - skull * 0.7 - 2.9), (nx + dx + 1.5, ny - skull * 0.5)], shade)
            else:
                c.limb([(nx + dx, ny - skull * 0.5), (nx + dx + 1.4, ny - skull - 4.8)], [1.7, 1.5], shade)
    c.ball(nx, ny, skull, skull * 0.92, head, pattern=ears in ("round", "point") and pattern is not None, fur=fur)
    c.limb([(nx - skull * 0.4, ny + 0.4), (nx - skull * 0.55 - snout, ny + 1.2)], [sw * 1.25, sw], muzzle or head, fur=fur)
    c.pattern = None
    tipx = nx - skull * 0.55 - snout - sw * 0.35
    return [(nx - skull * 0.45, ny - 0.4, eye), (tipx, ny + 0.6, "181010")]


def antlers(c, kind, x, y, colour):
    if kind == "antlers":
        for d in (2.4, -0.6):
            c.limb([(x + d, y), (x + d + 0.8, y - 3.5), (x + d - 0.8, y - 7.2)], [1.2, 1.1, 0.8], colour)
            c.limb([(x + d + 0.7, y - 3.2), (x + d - 2.2, y - 5)], [1.0, 0.7], colour)
            c.limb([(x + d + 0.4, y - 4.6), (x + d + 2.6, y - 6.8)], [1.0, 0.7], colour)
    elif kind == "palm":                   # the moose
        for d in (3.0, -1.6):
            c.limb([(x, y + 0.4), (x + d * 1.3, y - 2.2)], [1.2, 1.6], colour)
            c.ball(x + d * 1.7, y - 3.6, 2.5, 1.7, colour, angle=-25 if d > 0 else 25)
            for k in (-1.4, 0.2, 1.7):
                c.limb([(x + d * 1.7 + k, y - 4.2), (x + d * 1.7 + k * 1.3, y - 6.4)], [0.9, 0.7], colour)
    elif kind == "bull":
        c.limb([(x + 1.2, y + 0.3), (x + 3.0, y - 1.0), (x + 2.7, y - 3.4)], [1.5, 1.2, 0.8], colour)
        c.limb([(x - 0.8, y + 0.3), (x - 2.8, y - 1.0), (x - 2.6, y - 3.4)], [1.5, 1.2, 0.8], colour)
    elif kind == "curl":                    # the ibex: long and swept back
        for d in (1.4, -0.2):
            c.limb([(x + d, y + 0.3), (x + d + 1.2, y - 4.4), (x + d + 5.0, y - 5.8), (x + d + 7.4, y - 3.6)], [1.7, 1.5, 1.2, 0.8], colour)
    elif kind == "straight":
        for d in (1.4, -0.3):
            c.limb([(x + d, y + 0.3), (x + d + 1.4, y - 5.5)], [1.1, 0.7], colour)
    elif kind == "knobs":
        for d in (1.4, -0.4):
            c.limb([(x + d, y + 0.4), (x + d, y - 2.0)], [0.9, 1.2], colour)


def bird(c: Canvas, main, wing=None, head=None, belly=None, beak="d8a030", size=1.0, neck=0.0, leg=3.5, legs="c08a30",
         beak_len=2.4, tail=5.0, hook=False, crest=None, eye="101010", x=16.0, wattle=None):
    """A bird on its feet looking to the left."""
    wing, head = wing or main, head or main
    y = GROUND - leg - 4.6 * size
    for d in (0.8, -1.2):
        c.limb([(x + d, y + 3 * size), (x + d - 0.2, GROUND - 0.4)], [1.2, 0.9], legs)
        c.limb([(x + d - 1.6, GROUND - 0.4), (x + d + 0.6, GROUND - 0.4)], [0.9, 0.9], legs)
    c.limb([(x + 3 * size, y + 1), (x + 3 * size + tail, y + 1 + tail * 0.62)], [3.0 * size, 2.0 * size], wing)
    c.ball(x, y, 5.4 * size, 4.4 * size, main, angle=24, belly=belly)
    hx, hy = x - 3.6 * size - neck * 0.12, y - 4.6 * size - neck
    c.limb([(x - 2.6 * size, y - 1.4 * size), (x - 3.0 * size + neck * 0.12, y - 2 * size - neck * 0.5), (hx + 0.4, hy)],
           [5.0 * size if not neck else 4.0, 3.4 * size if not neck else 1.9, 3.2 * size if not neck else 1.8],
           head if neck and wattle is None else wattle or main)
    c.ball(x + 1.4 * size, y - 0.3, 4.6 * size, 2.9 * size, wing, angle=32, fur=0.25)
    if crest:
        c.limb([(hx, hy - 1.4 * size), (hx + 3.4, hy - 3.2 * size)], [1.8, 1.0], crest)
    r = 2.5 * size if not neck else 2.1
    c.limb([(hx - r * 0.5, hy + 0.3), (hx - r - beak_len, hy + 0.7)], [1.9, 0.9], beak)
    if hook:
        c.limb([(hx - r - beak_len + 0.6, hy + 0.7), (hx - r - beak_len + 0.6, hy + 2.0)], [1.1, 0.8], beak)
    c.ball(hx, hy, r, r * 0.95, head)
    return [(hx - r * 0.4, hy - 0.4, eye)]


def owl(c: Canvas, main, face, belly, eye="f0c030"):
    for d in (-2, 2):
        c.limb([(16 + d, 26), (16 + d, 27.4)], [2.4, 2.2], "c08a30")
    c.ball(16, 19, 6.4, 7.8, main, fur=0.3)
    c.ball(16, 21, 4.0, 5.4, belly, fur=0.35)
    c.limb([(10.6, 16), (10.2, 23.5)], [3.4, 2.0], main, fur=0.3)
    c.limb([(21.4, 16), (21.8, 23.5)], [3.4, 2.0], main, fur=0.3)
    c.ball(16, 10.4, 5.8, 4.9, main, fur=0.2)
    c.ball(13.6, 10.8, 2.7, 2.8, face)
    c.ball(18.4, 10.8, 2.7, 2.8, face)
    c.spike([(15.0, 11.6), (17.0, 11.6), (16.0, 14.2)], "c08a30")
    return [(13, 10, eye), (14, 10, "101010"), (18, 10, "101010"), (19, 10, eye)]


def fish(c: Canvas, main, belly="d8d8c8", length=20.0, deep=8.0, fin=None, tail=5.0, snout=0.0, pattern=None, tusk=False,
         dorsal=3.0, blunt=False, eye="101010", patch=None, y=17.0, flukes=False):
    fin = fin or tuple(int(v * 0.75) for v in rgb(main))
    c.pattern = pattern
    x, r = 15.5, length / 2
    end = x + r - 1.5
    if flukes:
        c.limb([(end - 1, y), (end + 3.4, y - 4.4)], [2.6, 1.6], fin)
        c.limb([(end + 0.5, y - 0.6), (end + 5.0, y - 1.0)], [2.4, 1.4], fin)
    else:
        c.spike([(end - 1, y), (end + tail, y - tail * 0.95), (end + tail * 0.62, y), (end + tail, y + tail * 0.95)], fin)
    if dorsal:
        c.spike([(x - 2.5, y - deep * 0.36), (x + 1.5, y - deep / 2 - dorsal), (x + 3.6, y - deep * 0.3)], fin)
    c.ball(x + 1.5, y, r, deep * 0.42, main, belly=belly, pattern=True, fur=0.06)
    c.ball(x - r * (0.42 if blunt else 0.22), y, r * (0.55 if blunt else 0.72), deep / 2, main, belly=belly, pattern=True, fur=0.06)
    if snout:
        c.limb([(x - r * 0.7, y + 0.4), (x - r - snout, y + 0.9)], [2.6, 1.1], main)
    if tusk:
        c.limb([(x - r * 0.8, y), (x - r - 7.5, y - 3.5)], [1.2, 0.6], "f0e8d0")
    if patch:
        c.ball(x - r * 0.52, y - deep * 0.16, 1.9, 1.1, patch, fur=0)
    c.spike([(x - 2.5, y + deep * 0.2), (x + 1.8, y + deep * 0.5 + 2.4), (x + 1.5, y + deep * 0.2)], fin)
    c.pattern = None
    return [(x - r * 0.62, y - deep * 0.08, eye)]


def seal(c: Canvas, main, belly, tusks=False, whiskers=True):
    c.limb([(25, 25.4), (29.4, 22.4)], [3.0, 1.8], main)
    c.limb([(25, 25.8), (30, 26)], [3.0, 1.8], main)
    c.limb([(11, 15), (13, 21), (19, 24), (26, 25.6)], [6.4, 9.6, 8.6, 3.4], main, belly=belly, fur=0.14)
    c.limb([(14, 23.5), (9.6, 27.3)], [3.4, 2.2], tuple(int(v * 0.78) for v in rgb(main)))
    c.ball(10, 12.6, 3.9, 3.5, main)
    c.ball(7.6, 13.8, 2.6, 2.0, belly)
    if tusks:
        for d in (0, 2.2):
            c.limb([(6.8 + d, 14.8), (6.6 + d, 20)], [1.3, 0.9], "f4ecd4")
    return [(9, 11, "101010"), (5, 13, "181010")]


def squid(c: Canvas, main, dark):
    for k in range(6):
        c.limb([(12.5 + k * 1.4, 17), (8.5 + k * 3.0, 23), (10.5 + k * 2.6 + (k % 2) * 2, 28.6)], [2.0, 1.5, 0.9], dark if k % 2 else main)
    c.spike([(16, 1.5), (9.6, 9.6), (22.4, 9.6)], dark)
    c.ball(16, 10.5, 4.7, 8.6, main)
    return [(13, 16, "f0e060"), (18, 16, "f0e060"), (14, 16, "101010"), (19, 16, "101010")]


def ape(c: Canvas, main, face, back=None):
    c.limb([(20, 20), (22, 27.4)], [4.6, 3.2], tuple(int(v * 0.7) for v in rgb(main)))
    c.ball(18.5, 17.5, 7.2, 6.4, back or main, angle=28, fur=0.22)
    c.limb([(12, 14), (8.5, 21), (8.2, 27)], [5.4, 4.4, 3.2], main, fur=0.22)
    c.limb([(19, 21), (17.6, 27.2)], [5.0, 3.6], main, fur=0.22)
    c.ball(10.6, 9.6, 4.2, 4.2, main, fur=0.2)
    c.ball(9.2, 10.8, 2.7, 2.6, face, fur=0.05)
    return [(8, 9, "101010"), (10, 9, "101010"), (8, 12, "201010")]


def monkey(c: Canvas, main, face):
    c.limb([(20, 22), (25, 23), (26.5, 16), (23.5, 13.5)], [1.7, 1.6, 1.5, 1.4], main)
    c.ball(17, 20.6, 4.6, 5.6, main, angle=18, fur=0.2)
    c.limb([(14.6, 18), (11.4, 21.6), (11.6, 25.6)], [2.4, 1.9, 1.6], main)
    c.limb([(18, 24), (14.4, 23.6), (14.2, 27.4)], [3.2, 2.4, 1.9], main)
    c.ball(13.8, 12.8, 3.7, 3.6, main)
    c.ball(17.0, 12.6, 1.3, 1.4, face)
    c.ball(12.8, 13.4, 2.6, 2.6, face, fur=0.03)
    return [(11, 12, "101010"), (13, 12, "101010"), (12, 14, "301818")]


def hopper(c: Canvas, main, belly):
    """The kangaroo."""
    c.limb([(18, 22), (24, 25.6), (29.6, 26.8)], [4.6, 3.2, 1.5], main)
    c.ball(17, 19.6, 5.0, 6.0, main, angle=24, belly=belly)
    c.limb([(14.6, 16.6), (12.4, 9.6)], [5.4, 3.2], main)
    c.limb([(13, 15.6), (9.6, 18.6)], [1.9, 1.3], main)
    c.limb([(18, 21.6), (14.6, 24.6), (17.6, 27.0)], [5.0, 3.0, 2.0], main)
    c.limb([(17.8, 27.3), (12.6, 27.4)], [1.8, 1.5], main)
    for d in (0.4, 2.0):
        c.limb([(12 + d, 6.6), (12.8 + d, 2.6)], [1.8, 1.2], main)
    c.ball(11.8, 7.8, 2.7, 2.3, main)
    c.limb([(11, 8.2), (8.0, 9.2)], [2.4, 1.6], main)
    return [(10, 7, "101010"), (7, 8, "181010")]


def person(c: Canvas, skin, cloth, head, belly=None, weapon="8a8a92", snout=2.6, ears="point", tusks=False, big=1.0, skull=3.6,
           ear=None, face=None):
    """An animal that walks upright, with a tunic and a spear."""
    dark = tuple(int(v * 0.7) for v in rgb(skin))
    c.limb([(23.4, 4), (22.6, 28)], [1.1, 1.1], "6a4a2a")
    c.spike([(22.4, 5.4), (23.4, 0.6), (24.8, 5.4)], weapon)
    c.limb([(18, 20), (19, 27.2)], [3.4 * big, 2.6], dark)
    c.limb([(14, 20), (13.4, 27.2)], [3.6 * big, 2.8], skin)
    c.limb([(19.6, 14.6), (22.6, 18.4)], [3.0 * big, 2.3], dark)
    c.ball(16.2, 16.6, 4.6 * big, 5.6, cloth, fur=0.18)
    c.limb([(12.2, 20.4), (20.0, 20.4)], [1.7, 1.7], "3a2616")
    c.limb([(12.8, 14.2), (10.4, 18.8), (11.4, 21.4)], [3.4 * big, 2.7, 2.2], skin)
    if ears == "long":
        for d in (0.0, 2.6):
            c.limb([(14.4 + d, 6.4), (15.4 + d, 0.8)], [2.0, 1.7], ear or head)
    elif ears == "round":
        for d in (-0.6, 4.4):
            c.ball(14 + d, 5.4, 1.7, 1.7, ear or dark)
    elif ears == "point":
        for d in (-1.2, 3.2):
            c.spike([(13.4 + d, 6.6), (14.6 + d, 1.4), (16.4 + d, 6.0)], ear or head)
    elif ears == "big":
        for d in (-1.8, 5.4):
            c.ball(14 + d, 5.0, 2.7, 2.7, ear or dark)
    c.ball(15.6, 8.4, skull, skull * 0.94, head)
    c.limb([(13.8, 9.2), (13.2 - snout, 10.2)], [3.2, 2.2], face or head)
    if tusks:
        for d in (0, 1.8):
            c.limb([(11.6 + d, 11), (11.4 + d, 15.4)], [1.2, 0.8], "f4ecd4")
    return [(13, 7, "101010"), (16, 7, "101010"), (11 - snout * 0.5, 9, "181010")]


def _cat(main, belly="e8dcc0", **kw):
    base = dict(length=14, deep=5.8, leg=6.4, thick=2.3, neck=2.8, rise=38, nw=3.8, skull=2.9, snout=1.3, sw=2.4, ears="round", tail="long")
    return quad, dict(base, main=main, belly=belly, **kw)


def _dog(main, belly="c8b898", **kw):
    base = dict(length=12.5, deep=5.6, leg=6.8, thick=2.0, neck=3.4, rise=44, nw=3.6, skull=2.6, snout=3.0, sw=1.9, ears="point", tail="bush")
    return quad, dict(base, main=main, belly=belly, **kw)


def _deer(main, belly="d8c8a8", **kw):
    base = dict(length=13, deep=6.0, leg=9.0, thick=1.7, neck=5.4, rise=58, nw=3.2, skull=2.3, snout=2.8, sw=1.7, ears="point",
                tail="short", hoof="2a2018")
    return quad, dict(base, main=main, belly=belly, **kw)


def _ox(main, belly=None, **kw):
    base = dict(length=16, deep=9.6, leg=6.0, thick=2.8, neck=2.6, rise=4, nw=6.4, skull=3.3, snout=3.0, sw=3.4, ears="tiny",
                horns="bull", tail="tuft", hoof="2a2018", fur=0.26)
    return quad, dict(base, main=main, belly=belly, **kw)


def _low(main, belly="c0a888", **kw):
    base = dict(length=13, deep=6.4, leg=3.2, thick=2.4, neck=1.8, rise=12, nw=4.6, skull=2.8, snout=2.4, sw=2.0, ears="round",
                tail="short", fur=0.22)
    return quad, dict(base, main=main, belly=belly, **kw)


def _horse(main, **kw):
    base = dict(length=14, deep=6.8, leg=9.0, thick=2.1, neck=5.8, rise=50, nw=4.0, skull=2.5, snout=3.8, sw=2.2, ears="point",
                tail="horse", hoof="2a2018", fur=0.05)
    return quad, dict(base, main=main, **kw)


BEASTS = {
    "hare": _low("a08866", "e0d4c0", length=9.5, deep=6.4, leg=3.4, ears="long", neck=2.6, rise=50, snout=1.2, tail="short", tip="f0ece0", x=18),
    "red_squirrel": _low("b05a28", "ecdcc0", length=8.5, deep=5.0, leg=3.2, thick=1.7, neck=2.6, rise=52, nw=3.2, skull=2.3, snout=1.4, ears="point", tail="up", x=17),
    "groundhog": _low("866442", "a88258", snout=1.8, ears="tiny", tail="thin", tip="4a3420"),
    "marmot": _low("a48450", "c8a468", snout=1.8, ears="tiny", tail="bush", tip="4a3420", length=12),
    "badger": _low("8a8a88", "3a3434", legs="2c2828", head="ececE4".lower(), muzzle="2c2828", snout=2.8),
    "honey_badger": _low("c8c8c4", "282424", legs="282424", head="282424", snout=2.2),
    "wolverine": _low("5a3c26", "3a2618", tail="bush", snout=2.2, leg=3.8, tip="3a2618"),
    "raccoon": _low("84807c", "a8a098", muzzle="d8d4cc", head="b8b4ac", ears="point", tail="ring", tip="2c2a2a", leg=3.8, eye="101010", length=11.5),
    "capybara": _low("a4723c", "b88850", deep=8.0, length=14.5, leg=3.8, skull=3.4, snout=2.8, sw=4.2, ears="tiny", tail=None),
    "beaver": _low("7c4e2a", "96683c", tail="flat", tip="3a3030", snout=1.8, sw=2.8, length=12, deep=7.4),
    "tapir": _low("e4e0d8", "e4e0d8", legs="34302e", head="34302e", deep=8.4, length=15, leg=5.4, thick=3.0, snout=4.4, sw=2.0, tail="short", neck=2.8),
    "fox": _dog("cc6420", "f0e6d6", legs="3a2418", tip="f4f0e8", muzzle="f0e6d6"),
    "arctic_fox": _dog("e8ecf0", "ffffff", tip="ffffff"),
    "coyote": _dog("a88a60", "dccaa8", tip="3a2c20"),
    "dingo": _dog("cc9048", "ecd4a8", tip="f0e4cc"),
    "hyena": _dog("b09a70", "a89468", pattern=spots("4a3824"), mane="4a3824", muzzle="3a3028", tail="short", deep=6.4, neck=4.2, rise=30, thick=2.3, ears="round", tip="3a2c20"),
    "lynx": _cat("b89468", tail="short", tip="2a2018", pattern=spots("7a5a38", 2.4, 0.26), leg=7.0, length=12, ears="point"),
    "cougar": _cat("bc8c58"),
    "leopard": _cat("d8a648", pattern=spots("3a2818", 2.5, 0.34)),
    "jaguar": _cat("c8882c", pattern=spots("2c1c10", 3.0, 0.40), deep=6.8, thick=2.7, nw=4.6),
    "cheetah": _cat("dcb060", pattern=spots("2c2014", 2.2, 0.28), leg=8.6, deep=5.0, thick=1.8, skull=2.4, nw=3.0),
    "tiger": _cat("dc7c20", "f4ece0", pattern=stripes("201410"), length=15.5, deep=7.0, thick=2.9, nw=4.8, skull=3.4, muzzle="f0e0cc"),
    "lion": _cat("d0a050", mane="lion", tip="6a3a1a", length=14.5, deep=6.8, thick=2.7, skull=3.0, muzzle="e4c890"),
    "deer": _deer("a8723c", horns="antlers", horn="c8b490"),
    "gazelle": _deer("cc9450", "f4ece0", horns="straight", horn="3a3028", length=12, deep=5.2, tail="thin", tip="2a2018"),
    "elk": _deer("9c7c54", legs="4c3826", head="5c4228", horns="antlers", horn="d8c8a0", length=14.5, deep=7.2, thick=2.1, nw=4.6, mane="4c3826"),
    "reindeer": _deer("8c8078", "d8d4cc", horns="antlers", horn="b8a078", deep=6.8, nw=4.8, mane="e0dcd4"),
    "moose": _deer("58402e", "4a3626", legs="8c7c6c", horns="palm", horn="d8c090", length=15, deep=8.6, thick=2.3, nw=5.4, neck=3.4, rise=34, skull=2.8, snout=4.2, sw=3.0, hump=0.8),
    "mountain_goat": _deer("ece8dc", "fffcf0", horns="straight", horn="3a3430", leg=6.6, thick=2.3, deep=7.4, neck=3.4, nw=4.6, fur=0.22),
    "ibex": _deer("9c7a50", "c8b088", horns="curl", horn="7a6a54", leg=7.2, thick=2.1, deep=6.6, neck=3.8),
    "horse": _horse("8c5428", mane="2c1c14", tip="2c1c14"),
    "zebra": _horse("f0f0ea", pattern=stripes("201c1c", 2.4, 0.46), mane="201c1c", tail="tuft", tip="201c1c", muzzle="2c2828"),
    "giraffe": _horse("ecc878", pattern=patches("a4642c"), neck=12, rise=70, nw=3.0, leg=9.4, length=11.5, deep=6.0, snout=2.6, skull=2.0, sw=1.7, horns="knobs", horn="5a3a20", tail="tuft", tip="3a2416", mane="8c5428", x=19),
    "camel": (quad, dict(main="c8a064", belly="b89058", length=14, deep=6.6, leg=9.0, thick=2.0, neck=7.0, rise=48, nw=2.8, skull=2.2, snout=2.8, sw=2.0, ears="tiny", tail="tuft", tip="7a5a30", hump=3.4, x=18)),
    "bison": _ox("7c5430", legs="4c3220", head="3c2818", hump=2.0, horn="2c2624", fur=0.4),
    "musk_ox": _ox("50382a", "382820", legs="b8a890", hump=1.0, horn="d8ccb0", fur=0.4, leg=4.6, deep=10.4),
    "rhinoceros": _ox("8e8c8a", "7c7876", horns=None, fur=0.06, length=17.5, deep=10.4, thick=3.4, leg=5.0, skull=3.3, snout=4.4, sw=3.4, ears="tiny", tail="thin"),
    "hippo": _ox("94747c", "b8909a", horns=None, fur=0.05, length=18, deep=11, leg=3.6, thick=3.6, skull=3.8, snout=4.0, sw=5.4, tail="thin", x=18),
    "warthog": _low("80685a", "6c564a", length=13.5, deep=7.4, leg=4.8, thick=2.2, skull=3.2, snout=3.8, sw=2.8, mane="4a2c1a", ears="point", tail="thin", tip="4a2c1a"),
    "wild_boar": _low("4c3a2e", "40302a", length=14, deep=8.4, leg=4.4, thick=2.2, skull=3.4, snout=4.2, sw=2.6, mane="2a201a", ears="point", tail="thin"),
    "gorilla": (ape, dict(main="3c3a40", face="5c5450", back="6c6a6e")),
    "capuchin": (monkey, dict(main="5c3c26", face="ecd0a4")),
    "kangaroo": (hopper, dict(main="b07c4c", belly="dcc09c")),
    "barn_owl": (owl, dict(main="b88848", face="f4ecdc", belly="ecdcc0", eye="101010")),
    "snowy_owl": (owl, dict(main="e8ecf0", face="ffffff", belly="fafcff")),
    "eagle": (bird, dict(main="5c3c22", wing="482e1a", head="f4f0e8", beak="e8b030", size=1.25, hook=True, tail=5.5)),
    "peregrine_falcon": (bird, dict(main="d8d4c8", wing="50606e", head="3c4854", beak="e0b848", size=0.95, hook=True, beak_len=1.4)),
    "vulture": (bird, dict(main="3a3030", wing="2c2424", head="d08c80", beak="e8dcc0", size=1.2, neck=2.0, hook=True, wattle="e8e0d4")),
    "parrot": (bird, dict(main="d02c24", wing="2858c0", head="d83028", beak="2c2828", size=0.95, hook=True, beak_len=0.8, tail=7.5, crest="e8b830")),
    "heron": (bird, dict(main="8c9cac", wing="6c7c90", head="e8ecf0", beak="d8b040", size=0.82, neck=7.0, leg=8.6, beak_len=5.0, crest="2c3440", x=18)),
    "albatross": (bird, dict(main="f0f2f4", wing="3c4048", head="f8fafa", beak="e8b890", size=1.15, beak_len=3.4, hook=True, legs="b0a8b8")),
    "penguin": (bird, dict(main="242830", wing="1c2028", head="1c2028", belly="f4f4ec", beak="e89830", size=1.15, leg=1.2, tail=2.0, beak_len=1.6, legs="e89830", eye="f0f0f0")),
    "ostrich": (bird, dict(main="2c2828", wing="201c1c", head="d8a890", beak="c89870", size=1.05, neck=8.0, leg=9.0, tail=3.0, legs="d8a890", beak_len=1.8, x=18)),
    "raven_perched": (bird, dict(main="24242c", wing="1a1a22", beak="3c3c40", size=1.0, legs="3c3c40", eye="e8e8e8")),
    "elk_bird": (bird, dict(main="8c6a48", wing="6c4c30", head="b89468", beak="3a3028", size=1.15, neck=5.0, leg=7.0, tail=3.0, legs="6c4c30", crest="d8c8a0", x=18)),
    "carp": (fish, dict(main="a88840", belly="d8c890", deep=9.0, pattern=spots("8c6c2c", 2.0, 0.3))),
    "brook_trout": (fish, dict(main="4c7050", belly="e08850", deep=6.6, pattern=spots("e8d070", 2.4, 0.24))),
    "salmon": (fish, dict(main="d06c5c", belly="f0c8b8", deep=7.4)),
    "pike": (fish, dict(main="5c7838", belly="d8d8a0", length=23, deep=5.6, snout=1.6, pattern=spots("c0cc78", 2.2, 0.26), dorsal=1.8)),
    "sturgeon": (fish, dict(main="6c6c70", belly="c8c8c0", length=23, deep=6.0, snout=2.4, pattern=spots("a8a8a4", 3.0, 0.26), dorsal=1.8)),
    "longnose_gar": (fish, dict(main="7c8450", belly="dce0b8", length=20, deep=4.8, snout=6.0, dorsal=1.6)),
    "cod": (fish, dict(main="8c7c54", belly="ece4d0", deep=7.6, pattern=spots("6c5c38", 2.0, 0.28))),
    "tuna": (fish, dict(main="2c4878", belly="d0d8e0", deep=9.0, length=21, fin="e0b838", dorsal=2.4)),
    "orca": (fish, dict(main="1c1e26", belly="f4f4f4", deep=11.0, length=24, dorsal=4.6, patch="ffffff", blunt=True, flukes=True, tail=4)),
    "sperm_whale": (fish, dict(main="54606c", belly="7c8894", deep=13.0, length=24, dorsal=0.6, blunt=True, flukes=True, eye="e8e8e8")),
    "narwhal": (fish, dict(main="98a4b0", belly="e4e8ec", deep=9.0, length=19, dorsal=0.0, tusk=True, blunt=True, flukes=True, pattern=spots("6c7884", 2.4, 0.3))),
    "harbor_seal": (seal, dict(main="8c8c90", belly="b4b4b4")),
    "walrus": (seal, dict(main="9c6444", belly="c8987c", tusks=True)),
    "river_otter": (quad, dict(main="6c4a30", belly="b89c80", length=15, deep=4.8, leg=2.8, thick=2.0, neck=3.4, rise=34, nw=3.6, skull=2.5, snout=1.6, sw=2.4, ears="tiny", tail="bush")),
    "giant_squid": (squid, dict(main="c85c4c", dark="8c3830")),
    "large_rat": (quad, dict(main="6c5844", belly="8c7860", length=12, deep=5.6, leg=2.6, thick=1.7, neck=1.8, rise=8, nw=3.8, skull=2.5, snout=2.6, sw=1.5, ears="big", ear="c89080", tail="thin", tip="c89080")),
    "naked_mole_dog": _low("d8a090", "e8b8a8", ears="tiny", fur=0.05, tail="thin", snout=2.8, length=13, leg=4.0),
    "giant_mole": _low("4c4450", "5c5460", ears=None, snout=3.4, sw=1.8, muzzle="d89c94", legs="d89c94", tail=None, deep=8.0),
    "unicorn": _horse("f4f4fa", mane="c8b0e8", tip="c8b0e8", muzzle="e8dce8"),
    # animals that walk upright
    "hare_man": (person, dict(skin="a08866", cloth="5c7848", head="a88e6a", ears="long", snout=0.8)),
    "bear_man": (person, dict(skin="5c3c24", cloth="7c3428", head="6c482c", ears="round", snout=2.0, big=1.3, skull=4.2, face="a47c54")),
    "walrus_man": (person, dict(skin="9c6444", cloth="48607c", head="9c6444", ears=None, snout=1.4, tusks=True, big=1.35, skull=4.2, face="c8987c")),
    "wolf_man": (person, dict(skin="7c7c82", cloth="6c3430", head="8c8c92", ears="point", snout=3.4)),
    "rodent_man": (person, dict(skin="8c7458", cloth="5c5438", head="94785a", ears="big", ear="d09c8c", snout=3.0, big=0.9)),
    "elephant_man": (person, dict(skin="8c8c92", cloth="7c4878", head="94949a", ears="big", ear="84848a", snout=0.6, big=1.4, skull=4.2)),
}


def head(kind: str) -> pygame.Surface:
    """Only the head of an animal folk, placed to sit on the human figure of the tile set."""
    look = {"felpurr": dict(main="d8a050", ears="point", snout=0.7, face="f0dcb8"),
            "rawulf": dict(main="8c7c6c", ears="point", snout=2.4, face="c8b8a4"),
            "rattkin": dict(main="7c6450", ears="big", snout=2.4, face="94785e"),
            "gorn": dict(main="a0683c", ears="point", snout=1.6, face="c89c70"),
            "trynnie": dict(main="a8683c", ears="big", snout=1.4, face="e8c89c"),
            "umpani": dict(main="8c8c90", ears="point", snout=3.0, face="9c9ca0"),
            "mook": dict(main="c89c6c", ears=None, snout=0.8, face="e8c89c")}[kind]
    c = Canvas(5)
    x, y, r = 16.0, 6.6, 3.0 if kind != "mook" else 3.7
    if look["ears"] == "point":
        for d in (-2.4, 0.9):
            c.spike([(x + d - 0.4, y - 1.6), (x + d + 0.8, y - 5.6), (x + d + 2.2, y - 1.4)], look["main"])
    elif look["ears"] == "big":
        for d in (-3.0, 3.0):
            c.ball(x + d, y - 2.2, 2.0, 2.0, "d09c8c")
    c.ball(x, y, r, r, look["main"], fur=0.2)
    c.limb([(x - 0.6, y + 0.9), (x - 0.8 - look["snout"], y + 1.4)], [2.6, 1.8], look["face"])
    if kind == "umpani":
        c.limb([(x - 3.6, y + 1), (x - 4.6, y - 3)], [1.7, 0.8], "ece4d0")
    return c.surface(shadow=False, dots=[(14, 5, "101010"), (17, 5, "101010")])


# ---------------------------------------------------- things and plants ----
def _things(name: str, c: Canvas):
    wood, dark, steel = "8a5a30", "5a3820", "9aa0a8"
    line, ball = c.limb, c.ball
    if name in ("musket", "blunderbuss"):
        line([(5, 26), (10, 21)], [5.4, 3.4], wood)
        line([(10, 21), (17, 14)], [3.2, 2.4], dark)
        line([(11, 19.4), (27, 4)] if name == "musket" else [(11, 19.4), (22, 8), (26, 4.4)], [2.0, 1.8] if name == "musket" else [2.6, 2.8, 5.6], steel)
        line([(12.4, 21.6), (13.6, 24.2)], [1.2, 1.0], steel)
    elif name == "shuriken":
        for k in range(4):
            a = k * math.pi / 2 + 0.4
            c.spike([(16 + 11 * math.cos(a), 16 + 11 * math.sin(a)), (16 + 4.4 * math.cos(a + 0.9), 16 + 4.4 * math.sin(a + 0.9)),
                     (16 + 3.4 * math.cos(a - 0.8), 16 + 3.4 * math.sin(a - 0.8))], steel if k % 2 else "c4c8d0")
        ball(16, 16, 2.0, 2.0, "2c2c34")
    elif name == "dart":
        line([(8, 24), (22, 10)], [1.8, 1.8], wood)
        c.spike([(20.4, 8.6), (26.5, 5.5), (23.4, 11.6)], "c4c8d0")
        c.spike([(9.6, 20), (5, 22.5), (4.4, 27.6), (9.5, 27), (12, 22.4)], "d8d0c0")
    elif name == "trousers":
        c.spike([(9.5, 6), (22.5, 6), (24.5, 27), (17.6, 27), (16, 13.5), (14.4, 27), (7.5, 27)], "b0b0b0", fur=0.2)
        line([(9.8, 6.6), (22.2, 6.6)], [2.4, 2.4], "6a5a48")
    elif name == "bomb":
        ball(15, 19, 7.6, 7.6, "b0b0b0")
        line([(19, 12.6), (21, 8.6), (25, 8)], [3.0, 1.4, 1.1], "a08858")
        ball(26, 7.4, 1.8, 1.8, "f8d050", fur=0)
    elif name == "pouch":
        ball(16, 20, 7.4, 7.0, "a87c4c", fur=0.2)
        c.spike([(12, 13), (10, 6.6), (16, 9), (22, 6.6), (20, 13)], "a87c4c")
        line([(11.8, 13), (20.2, 13)], [1.9, 1.9], "e0c878")
    elif name == "nuggets":                                 # laid over a stone: what is worth digging for
        for x, y, r in ((11.4, 17, 2.7), (18.6, 14.6, 2.2), (20.4, 20.6, 3.0), (14.6, 22.4, 2.0)):
            ball(x, y, r, r * 0.86, "d0d0d0", fur=0.3)
    elif name == "log":
        for x, y in ((9, 22), (15, 24.6), (12, 16.6)):
            line([(x, y), (x + 11, y - 5)], [6.4, 6.0], "8a5c34", fur=0.35)
            ball(x, y, 2.6, 3.1, "dcb47c", angle=-20, fur=0.1)
    elif name == "bundle":
        for k in range(7):
            line([(8 + k * 2.6, 26 - k % 2), (11.5 + k * 1.5, 16), (6 + k * 3.4, 6 + k % 3)], [1.9, 1.7, 1.1], "c8c070", fur=0.3)
        line([(10, 16.4), (22, 16.4)], [2.6, 2.6], "8a6238")
    elif name == "lute":
        line([(17, 15), (26, 5)], [2.4, 2.0], dark)
        line([(25, 4), (28, 7)], [2.0, 1.6], dark)
        ball(12, 20, 7.6, 6.4, "b87838", angle=-45)
        ball(13.4, 18.8, 1.9, 1.9, "2c1c10", fur=0)
    elif name == "circlet":
        c.ball(16, 18, 9.5, 5.4, "d8b048", fur=0.05)
        c.ball(16, 16.8, 7.4, 3.4, "3c2c14", fur=0)
        ball(16, 22.6, 2.0, 2.4, "58a8e8", fur=0)
    elif name == "feather":
        c.spike([(8, 25), (9, 17), (16, 8), (25, 4), (23, 13), (16, 21)], "e0dcd0", fur=0.25)
        line([(5.4, 27.6), (22, 7)], [1.1, 0.9], "8c8478")
    elif name == "horns":
        line([(9, 25), (8, 15), (13, 6)], [5.0, 3.8, 1.0], "ece4cc")
        line([(19, 26), (20, 16), (26, 8)], [5.0, 3.8, 1.0], "ece4cc")
    elif name == "antlers":
        antlers_at = ((12, -1), (20, 1))
        for x, s in antlers_at:
            line([(16 + 2 * s, 27), (x, 18), (x + 3 * s, 6)], [2.6, 2.2, 1.0], "c8b088")
            line([(x, 18), (x + 6 * s, 14)], [1.8, 1.0], "c8b088")
            line([(x + s, 12.5), (x + 6 * s, 9)], [1.7, 0.9], "c8b088")
    elif name == "gland":
        ball(16, 19, 6.6, 7.4, "b0b0b0", fur=0.05)
        line([(16, 13), (18, 7), (22, 5.4)], [3.6, 2.0, 1.4], "b07070")
    elif name == "coins":
        for x, y in ((9, 24), (20, 24.6), (14, 21), (22, 19.6), (10, 17.6), (17, 15), (13, 11.4)):
            ball(x, y, 4.4, 2.7, "e0b440", fur=0.05)
        return [(12, 10, "c02020"), (15, 10, "c02020")]
    elif name == "tree_conifer":
        line([(16, 24), (16, 28.6)], [2.6, 3.0], dark)
        for k, (y, w) in enumerate(((23.5, 9.5), (17.5, 7.6), (11.5, 5.4))):
            c.spike([(16 - w, y + 1), (16, y - 10.5), (16, y + 2)], "3c7444", fur=0.5)
            c.spike([(16 + w, y + 1), (16, y - 10.5), (16, y + 2)], "28563a", fur=0.5)
    elif name in ("tree_broad", "tree_broad2"):
        main = "4c8438" if name == "tree_broad" else "6c9848"
        line([(16, 18), (16, 28.4)], [3.0, 4.0], wood)
        for x, y, r in ((21.4, 14, 6.2), (10.4, 14.4, 6.2), (16, 16.4, 6.6), (18.6, 8.4, 6.2), (12.8, 8.6, 6.0)) if name == "tree_broad" else (
                (16, 14.6, 7.6), (16, 7.6, 5.8), (12, 11.5, 5.4), (20, 11.5, 5.4)):
            ball(x, y, r, r * 0.92, main, fur=0.55)
    elif name == "tree_palm":
        line([(18, 28.4), (17, 20), (15, 11)], [3.0, 2.2, 1.9], "a07c4c")
        for dx, dy in ((-10, 5), (-9, -2), (-3, -6), (5, -6), (10, -1), (9, 6)):
            line([(15, 10.6), (15 + dx * 0.6, 10.6 + dy * 0.6 - 2.6), (15 + dx, 10.6 + dy)], [2.4, 2.8, 0.8], "58983c", fur=0.4)
    elif name == "tree_dead":
        line([(16, 28.4), (15.6, 18), (17.4, 5)], [4.0, 2.6, 1.0], "7c7068")
        for pts in ([(15.6, 18), (10, 12), (8.6, 6)], [(16, 15), (22, 10), (25, 9)], [(12, 14), (6.6, 13)], [(20, 11.6), (21.4, 5.6)]):
            line(pts, [1.8, 1.3, 0.8][:len(pts)], "7c7068")
    elif name == "cactus":
        line([(16, 28.4), (16, 7)], [5.2, 4.6], "4c8c50", fur=0.3)
        line([(16, 19.6), (9.6, 19), (9.4, 12.4)], [3.0, 3.0, 2.8], "4c8c50", fur=0.3)
        line([(16, 16.6), (22.6, 16), (22.8, 9.8)], [3.0, 3.0, 2.8], "4c8c50", fur=0.3)
    elif name in ("herb", "reed"):
        tall = name == "reed"
        for k, dx in enumerate((-6, -3.4, -1, 1.6, 4, 6.4)):
            h = (15 if tall else 8) + (k * 5 % 4)
            line([(16 + dx * 0.6, 28), (16 + dx, 28 - h * 0.6), (16 + dx * 1.5, 28 - h)], [1.6, 1.5, 0.8], ("7ca848", "94bc54")[k % 2])
            if tall and k % 2 == 0:
                line([(16 + dx * 1.45, 28 - h), (16 + dx * 1.5, 24 - h)], [2.2, 2.0], "7c5030")
    elif name == "flower":
        for k, (dx, dy) in enumerate(((-6, 20), (0, 17.4), (6, 20.6), (-2.6, 23.6), (3.6, 24))):
            line([(16 + dx * 0.6, 28), (16 + dx, dy)], [1.3, 1.1], "6c9c44")
            ball(16 + dx, dy, 2.2, 2.0, "f0f0f0", fur=0.05)
    elif name == "moss":
        for x, y, r in ((12, 26, 4.6), (19.6, 26.4, 4.4), (16, 24.6, 4.0), (24, 27, 2.6), (8, 27, 2.4)):
            ball(x, y, r, r * 0.42, "6c9c5c", fur=0.6)
    elif name == "mushrooms":
        for x, y, r in ((10, 20.6, 4.4), (21, 22.4, 3.8), (15.4, 16.4, 5.2)):
            line([(x, 28), (x, y)], [2.6, 2.2], "e8dcc8")
            c.ball(x, y, r, r * 0.66, "c89cb0", belly="e8d0d8", fur=0.1)
    else:
        raise KeyError(name)
    return []


def draw(name: str) -> pygame.Surface:
    if name.startswith("head_"):
        return head(name[5:])
    c = Canvas(sum((i + 1) * ord(ch) for i, ch in enumerate(name)))
    if name not in BEASTS:
        return c.surface(dots=_things(name, c), shadow=name.startswith("tree") or name == "cactus")
    shape, kw = BEASTS[name]
    dots = shape(c, **kw)
    if name == "rhinoceros":
        c.limb([(5.6, 17.2), (3.8, 12.2)], [2.2, 0.8], "e8e0d0")
        c.limb([(8.0, 15.6), (7.6, 12.8)], [1.6, 0.8], "e8e0d0")
    elif name == "camel":
        c.ball(20.6, 10.0, 2.6, 3.0, "c8a064", fur=0.2)
    elif name == "unicorn":
        c.limb([(7.6, 6.2), (4.6, 0.8)], [1.3, 0.6], "f0d060")
    elif name == "elephant_man":
        c.limb([(12.4, 10), (10.4, 13.6), (10.8, 18.4), (8.6, 19.8)], [2.8, 2.4, 1.9, 1.5], "94949a")
    elif name in ("warthog", "wild_boar"):
        c.limb([(5.4, 21.0), (4.4, 17.8)], [1.3, 0.8], "f4ecd4")
    return c.surface(dots=dots, shadow=shape not in (fish, squid))
