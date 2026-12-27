"""The dungeon through the eyes of the party: square rooms and passages, quarter turns, whole steps.

The picture is flat walls made to look deep. For every pixel column a ray finds the first wall on the plan of the floor,
and a strip of the wall's texture is drawn as high as its distance demands. What stands in the dungeon is a picture that
always faces the party. The view knows only what ``Delve.view()`` tells, so unexplored places are dark.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from . import art, brush, ink
from .game import Game
from .look import C
from .mapview import DelveView

GRAIN = 3                           # screen pixels per painted pixel, as in the fights
CELL = 64                           # texture pixels per tile
EYE = 0.46                          # how far behind the middle of its tile the party's eyes are
BACK = {"stair_up": 0.96, "stair_down": 1.2}      # the same for a party on a stair which it is about to take: it sees the whole flight
LENS = 0.80                         # height of a wall one tile away, as a share of the picture
FAR = 8                             # tiles until everything is dark
FACES = ((0, -1), (1, 0), (0, 1), (-1, 0))        # north, east, south, west
FACE_NAMES = ("north", "east", "south", "west")

# theme -> wall (colour, style), floor, ceiling, light of the place
LOOKS = {
    "hive": (((168, 122, 58), "resin"), ((116, 88, 52), "earth"), ((104, 74, 38), "resin"), (255, 214, 140)),
    "crypt": (((128, 128, 142), "masonry"), ((104, 104, 116), "cobble"), ((70, 70, 84), "masonry"), (196, 214, 255)),
    "warren": (((134, 104, 72), "earthwall"), ((112, 88, 62), "earth"), ((84, 66, 48), "earthwall"), (255, 206, 140)),
    "dragon": (((146, 98, 80), "rock"), ((128, 100, 80), "pebble"), ((92, 62, 54), "rock"), (255, 200, 150)),
    "magma": (((104, 82, 80), "embers"), ((110, 62, 44), "embers"), ((66, 50, 52), "rock"), (255, 176, 120)),
    "frost": (((176, 206, 228), "ice"), ((184, 202, 220), "snow"), ((130, 164, 196), "ice"), (206, 232, 255)),
    "stone": (((146, 138, 124), "layered"), ((132, 124, 112), "pebble"), ((98, 92, 86), "layered"), (255, 236, 206)),
    "storm": (((104, 122, 148), "masonry"), ((96, 108, 126), "cobble"), ((62, 74, 98), "layered"), (190, 220, 255)),
    "vault": (((158, 138, 96), "plates"), ((120, 112, 100), "plates"), ((96, 86, 68), "plates"), (255, 232, 170)),
    "rift": (((122, 66, 84), "embers"), ((84, 58, 74), "cobble"), ((60, 38, 58), "rock"), (255, 170, 190)),
    "den": (((142, 106, 68), "timber"), ((118, 100, 78), "earth"), ((92, 68, 46), "plank"), (255, 214, 150)),
    "lair": (((130, 120, 106), "rock"), ((112, 98, 78), "earth"), ((86, 80, 74), "rock"), (255, 226, 180)),
}
_OTHER = LOOKS["crypt"]
_THINGS = {"chest": ("thing/chest", 0.46), "fountain": ("thing/fountain", 0.66), "portal": ("thing/portal", 0.92), "trap": ("thing/trap", 0.42)}


def sight_of(v: dict) -> float:
    """Tiles until everything is dark, by the light the party has: a torch or better shows all there is."""
    return min(FAR, 1.5 + 1.7 * v.get("reach", 4))


def look_of(theme: str) -> tuple:
    """(wall, floor, ceiling, light) of a theme; the light as factors near 1."""
    wall, floor, ceiling, glow = LOOKS.get(theme, _OTHER)
    return wall, floor, ceiling, np.array(glow, np.float32) / 255 * 0.5 + 0.56


def fabric(colour: tuple, style: str) -> np.ndarray:
    """A wall, floor or ceiling texture, [x, y, rgb]; two tiles wide and high."""
    if art.INK:
        return ink.fabric(colour, style)
    key = (colour, style)
    if key not in _FABRIC:
        _FABRIC[key] = _weave(colour, style)
    return _FABRIC[key]


_FABRIC: dict[tuple, np.ndarray] = {}


def _weave(colour: tuple, style: str) -> np.ndarray:
    n = art._FIELD
    rng = np.random.default_rng(sum(colour))
    x, y = np.indices((n, n))
    if style == "masonry":
        return art._masonry(colour, 32, 16)
    if style == "plates":                                   # riveted sheets of metal
        out = art._masonry(colour, 32, 32).astype(np.float32)
        rivet = ((x % 16 // 2 == 2) | (x % 16 // 2 == 5)) & ((y % 32 // 2 == 2) | (y % 32 // 2 == 13))
        out[rivet] = np.minimum(255, np.array(colour) * 1.4)
        out[np.roll(rivet, (1, 1), (0, 1)) & ~rivet] *= 0.6
        return out.astype(np.uint8)
    if style == "timber":                                   # upright boards between beams
        out = art.texture(colour, "plank", 5).transpose(1, 0, 2).astype(np.float32)
        beam = (y % CELL < 6) | (y % CELL > CELL - 7)
        out[beam] = np.array(colour) * 0.62
        out[(y % CELL == 6) | (y % CELL == CELL - 7)] *= 0.5
        return out.astype(np.uint8)
    if style == "resin":                                    # smooth cells, dark at the seams, with a wet shine
        row = y // 14 % 9
        u, v = (x + row % 2 * 8) % 16 - 7.5, y % 14 - 6.5
        d = np.maximum(abs(u), abs(u) * 0.5 + abs(v) * 0.95) / 7.6
        tone = np.where(d > 0.92, 0.5, 1.08 - 0.42 * d) + 0.25 * ((u + 3) ** 2 + (v + 3) ** 2 < 3.5)
        tone *= 0.9 + 0.2 * art._steps(art._noise(rng, 6), 3)
        return np.clip(np.array(colour) * tone[..., None], 0, 255).astype(np.uint8)
    if style == "earthwall":                                # packed earth with stones, held by posts
        out = art.texture(colour, "earth", 9).astype(np.float32)
        stones = art.texture((136, 128, 118), "pebble", 4)
        some = art._noise(rng, 8) > 0.66
        out[some] = stones[some]
        post = x % CELL < 8
        out[post] = (np.array((96, 66, 42)) * (0.8 + 0.3 * art._steps(art._noise(rng, 32), 3))[..., None])[post]
        out[(x % CELL == 0) | (x % CELL == 7)] *= 0.6
        return np.clip(out, 0, 255).astype(np.uint8)
    if style == "embers":                                   # dark rock with glowing cracks
        out = art.texture(colour, "rock", 3).astype(np.float32)
        _which, seam = art._cells(rng, 9)
        some = art._noise(rng, 6) > 0.42
        glow = np.array((255, 150, 50) if colour[0] < 118 else (240, 80, 130), np.float32)
        out[(seam < 3.4) & some] = out[(seam < 3.4) & some] * 0.6 + glow * 0.3
        out[(seam < 1.3) & some] = glow
        return np.clip(out, 0, 255).astype(np.uint8)
    return art.texture(colour, style, 2)


class CrawlView:
    """Draws the view, turns, and knows which way is forward. The plan of the floor sits in the corner."""

    def __init__(self, game: Game, show_plan: bool = True):
        self.game = game
        self.facing = 0
        self.plan = DelveView(game, True)
        self.show_plan = show_plan
        self.plan_rect = pygame.Rect(0, 0, 0, 0)
        self._seen_at: tuple | None = None                 # (dungeon, floor, tile) when the view was last drawn
        self._kept: tuple | None = None
        self._font: pygame.font.Font | None = None

    # ------------------------------------------------------------- turning ----
    def turn(self, step: int) -> None:
        self.facing = (self.facing + step) % 4

    def ahead(self, forward: int, right: int = 0) -> tuple[int, int]:
        """A step seen from the party as a step on the plan."""
        (fx, fy), (rx, ry) = FACES[self.facing], FACES[(self.facing + 1) % 4]
        return fx * forward + rx * right, fy * forward + ry * right

    def step(self, forward: int, right: int = 0) -> None:
        """Walk without turning."""
        self.game.move(*self.ahead(forward, right))
        self._note()

    def _note(self) -> None:
        d = self.game.delve
        self._seen_at = (d.dungeon.name, d.depth, d.pos) if d is not None else None

    def _follow(self, v: dict) -> None:
        """After a walk over the plan the party looks where it was going; in a new place towards the longest way."""
        d = self.game.delve
        now = (d.dungeon.name, d.depth, d.pos)
        if now == self._seen_at:
            return
        old, self._seen_at = self._seen_at, now
        x, y = d.pos
        stair = self._stair_here(v)
        if stair is not None and (old is None or old[:2] != now[:2]):      # it comes off the stair and looks into the room
            self.facing = FACES.index((-stair["way"][0], -stair["way"][1]))
            return
        if old is not None and old[:2] == now[:2] and d.prev is not None:
            last = (x - d.prev[0], y - d.prev[1])
            if last in FACES:
                self.facing = FACES.index(last)
                return
        def depth(face):
            k = 1
            while k < 9 and self._tile(v, x + face[0] * k, y + face[1] * k) == ".":
                k += 1
            return k
        self.facing = max(range(4), key=lambda i: depth(FACES[i]))

    @staticmethod
    def _stair_here(v: dict) -> dict | None:
        return next((f for f in v["features"] if "way" in f and (f["x"], f["y"]) == tuple(v["position"])), None)

    def _eye(self, v: dict) -> float:
        """How far behind the middle of the party's tile the eyes are."""
        stair, (fx, fy), (px, py) = self._stair_here(v), FACES[self.facing], v["position"]
        ready = stair is not None and tuple(stair["way"]) == (fx, fy) and self._tile(v, px - fx, py - fy) == "."
        return BACK[stair["kind"]] if ready else EYE

    @staticmethod
    def _tile(v: dict, x: int, y: int) -> str:
        return v["map"][y][x] if 0 <= y < v["size"] and 0 <= x < v["size"] else " "

    # ------------------------------------------------------------- drawing ----
    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        v = self.game.delve.view()
        self._follow(v)
        d = self.game.delve
        theme = d.dungeon.theme
        key = (rect.size, self.facing, v["position"], v["reach"], theme, tuple(v["map"]), repr(v["features"]), v["depth"] == 1 and not self.game.clock.is_night,
               art.INK)
        if self._kept is None or self._kept[0] != key:
            self._kept = key, (self._paint_ink if art.INK else self._paint)(rect.size, v, theme)
        screen.blit(self._kept[1], rect)
        if art.INK:
            ink.run_out(screen, rect)
        if not self.show_plan:
            self.plan_rect = pygame.Rect(0, 0, 0, 0)
            return
        side = max(121, min(rect.w, rect.h) // 4) // 11 * 11
        self.plan_rect = pygame.Rect(rect.right - side - 10, rect.y + 10, side, side)
        frame = self.plan_rect.inflate(6, 6)
        pygame.draw.rect(screen, C.PANEL if art.INK else (24, 20, 18), frame)
        if not art.INK:
            pygame.draw.rect(screen, (150, 124, 70), frame, 2)
        self.plan.draw(screen, self.plan_rect, span=11, facing=FACES[self.facing])
        if art.INK:
            ink.frame(screen, frame, C.FRAME, 2.4)
        self._font = self._font or pygame.font.SysFont("dejavusans,arial", 14, bold=True)
        mark = self._font.render(f"Facing {FACE_NAMES[self.facing]}", True, C.TEXT if art.INK else (236, 214, 160))
        spot = mark.get_rect(topright=(frame.right, frame.bottom + 5))
        shade = pygame.Surface(spot.inflate(12, 4).size, pygame.SRCALPHA)
        shade.fill((255, 255, 255, 200) if art.INK else (16, 13, 12, 170))
        screen.blit(shade, spot.inflate(12, 4))
        screen.blit(mark, spot)

    def _paint(self, size: tuple[int, int], v: dict, theme: str) -> pygame.Surface:
        w, h = size[0] // GRAIN + 1, size[1] // GRAIN + 1
        wall, floor, ceiling, glow = look_of(theme)
        rgb, reach = self._walls(w, h, v, fabric(*wall), fabric(*floor), fabric(*ceiling))
        light = self._light(reach["z"], w, h, reach["dusk"], sight_of(v))
        out = np.clip(rgb * light[..., None] * glow, 0, 255).astype(np.uint8)
        surf = pygame.surfarray.make_surface(out)
        self._things(surf, v, reach["near"], glow)
        return pygame.transform.scale(surf, (w * GRAIN, h * GRAIN))

    def _paint_ink(self, size: tuple[int, int], v: dict, theme: str) -> pygame.Surface:
        """The same place in ink. The washes are worked out at half size, so that they are soft; the edges of the walls
        are pulled with the brush over the finished sheet."""
        w, h = size[0] // 2 + 1, size[1] // 2 + 1
        wall, floor, ceiling, _glow = look_of(theme)
        rgb, reach = self._walls(w, h, v, fabric(*wall), fabric(*floor), fabric(*ceiling))
        z = reach["z"]
        light = np.clip(1.10 / (1 + 0.055 * z * z), 0, 1) * np.clip((sight_of(v) + 1.0 - z) / 3.5, 0, 1)
        light *= np.clip((reach["dusk"][:, None] - z) / np.minimum(2.0, reach["dusk"][:, None] * 0.6) + 0.12, 0, 1)
        side = np.where(reach["side"][:, None] & (abs(z - reach["far"][:, None]) < 0.02), 0.88, 1.0)
        over_head = np.where((np.arange(h) < h / 2)[None, :] & (z < reach["near"] - 0.02), 0.84, 1.0)
        light = np.clip(light * side * over_head * (0.93 + 0.14 * brush.over(1, w, h)), 0, 1)[..., None]
        rgb = rgb * light + np.array((46, 48, 64), np.float32) * (1 - light)
        small = pygame.surfarray.make_surface(np.clip(rgb, 0, 255).astype(np.uint8))
        surf = pygame.transform.smoothscale(small, (w * 2, h * 2))
        self._edges(surf, reach, 2)
        self._things(surf, v, np.repeat(np.repeat(reach["near"], 2, 0), 2, 1), np.ones(3))
        return surf

    @staticmethod
    def _edges(surf: pygame.Surface, reach: dict, k: int) -> None:
        """Pull the brush along the foot, the top and the corners of each wall; ``k`` pixels stand for one ray."""
        H = surf.get_height()
        far, near, faces = reach["far"], reach["near"], reach["faces"]
        rng = np.random.default_rng(int(far.sum() * 10) % 9999)
        half = LENS * H / 2 / np.maximum(far, 0.05)
        start = 0
        limit = len(far)
        for i in range(1, limit + 1):
            if i < limit and faces[i] == faces[start]:
                continue
            a, b, face = start, i - 1, faces[start]
            start = i
            if face is None:
                continue
            mid = float(far[(a + b) // 2])
            wide = min(6.0, max(1.6, 6.5 / (0.5 + mid)))
            alpha = int(max(90, 240 - 26 * mid))

            def behind(x, y, z=mid):
                p, q = min(limit - 1, max(0, int(x / k))), min(near.shape[1] - 1, max(0, int(y / k)))
                return near[p, q] < far[p] - 0.05
            xa, xb = a * k, (b + 1) * k
            for sign in (-1, 1):
                p, q = (xa, H / 2 + sign * half[a]), (xb, H / 2 + sign * half[b])
                if (0 <= p[1] <= H) or (0 <= q[1] <= H):
                    brush.stroke(surf, [p, q], wide, wide * 0.7, rng, 0.05, brush.SUMI, alpha, behind)
            for x, j in ((xa, a), (xb, b)):
                other = j - 1 if j == a else j + 1
                if 0 <= other < limit and (faces[other] is None or far[other] >= far[j] - 0.02):      # the nearer wall owns the corner
                    top = max(0, H / 2 - half[j])
                    brush.stroke(surf, [(x, top), (x + rng.uniform(-1, 1), H / 2), (x, min(H, H / 2 + half[j]))], wide, wide * 0.75, rng, 0.05, brush.SUMI, alpha, behind)

    @staticmethod
    def _light(z: np.ndarray, w: int, h: int, dusk: np.ndarray | None = None, limit: float = FAR) -> np.ndarray:
        """The party's lantern: bright near by, dark after a few tiles, in few steps mixed by a grid."""
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
        grain = np.tile(bayer, (w // 4 + 1, h // 4 + 1))[:w, :h]
        bright = 1.16 / (1 + 0.075 * z * z) * np.clip((limit - z) / 2.5, 0, 1)
        if dusk is not None:                                # unknown places swallow the light before they begin
            bright = bright * np.clip((dusk[:, None] - z) / np.minimum(2.0, dusk[:, None] * 0.6), 0, 1)
        return np.clip(np.round(bright * 12 + grain) / 12, 0, 1.1)

    def _walls(self, w: int, h: int, v: dict, wall: np.ndarray, floor: np.ndarray, ceiling: np.ndarray) -> tuple:
        """The bare place with its stairs: [x, y, rgb], the distance of each pixel, and that of the wall or stair there."""
        (fx, fy), (rx, ry) = FACES[self.facing], FACES[(self.facing + 1) % 4]
        px, py = v["position"]
        eye = self._eye(v)
        ex, ey = px + 0.5 - fx * eye, py + 0.5 - fy * eye
        lens = LENS * h
        slope = (np.arange(w) + 0.5 - w / 2) / lens          # sideways per tile forward
        dx, dy = fx + rx * slope, fy + ry * slope
        rgb = np.zeros((w, h, 3), np.float32)
        far = np.full(w, float(FAR))
        spot, side, kind, faces = np.zeros(w), np.zeros(w, bool), [" "] * w, [None] * w
        for i in range(w):                                  # walk along the ray from tile to tile
            x, y = math.floor(ex), math.floor(ey)
            ax, ay = abs(1 / dx[i]) if dx[i] else 1e9, abs(1 / dy[i]) if dy[i] else 1e9
            sx, sy = (1 if dx[i] > 0 else -1), (1 if dy[i] > 0 else -1)
            tx = ((x + 1 - ex) if sx > 0 else (ex - x)) * ax
            ty = ((y + 1 - ey) if sy > 0 else (ey - y)) * ay
            while True:
                if tx < ty:
                    t, x, tx, across = tx, x + sx, tx + ax, False
                else:
                    t, y, ty, across = ty, y + sy, ty + ay, True
                if t >= FAR:
                    break
                tile = self._tile(v, x, y)
                if tile != ".":
                    far[i], kind[i] = t, tile
                    along = (ex + dx[i] * t) if across else (ey + dy[i] * t)
                    spot[i] = along % 1.0 + (int(along) % 2)
                    side[i] = across != (fy != 0)           # a wall to the left or right rather than ahead
                    if tile != " ":                       # the plane it lies in; a door is a face of its own
                        faces[i] = (across, y if across else x, (x, y) if tile != "#" else None)
                    break
        rows = np.arange(h) + 0.5 - h / 2
        # floor and ceiling: each row lies at one distance
        z = lens / 2 / np.maximum(abs(rows), 0.5)
        wx, wy = ex + dx[:, None] * z[None, :], ey + dy[:, None] * z[None, :]
        cell = len(floor) // 2                              # texture pixels per tile
        u, t = (wx * cell).astype(int) % len(floor), (wy * cell).astype(int) % len(floor)
        below = rows > 0
        if art.INK:                                        # softer the farther away
            soft = np.where(z < 1.3, 0, np.where(z < 2.6, 1, 2))[None, :]
            rgb[:, below] = ink.layers(floor)[soft[:, below], u[:, below], t[:, below]]
            rgb[:, ~below] = ink.layers(ceiling)[soft[:, ~below], u[:, ~below], t[:, ~below]]
        else:
            rgb[:, below] = floor[u[:, below], t[:, below]]
            rgb[:, ~below] = ceiling[u[:, ~below], t[:, ~below]]
        depth = np.repeat(np.minimum(z, 99)[None, :], w, 0)
        high = lens / np.maximum(far, 0.05)
        up = (rows[None, :] / high[:, None]) + 0.5            # 0 at the top of the wall, 1 at its foot
        inside = (up >= 0) & (up < 1) & (far < FAR)[:, None]
        tex = {" ": np.zeros((2, 2, 3))}
        for k in set(kind) - {" "}:
            tex[k] = self._panel(k, wall)
        for i in np.flatnonzero(inside.any(1)):
            t = tex[kind[i]]
            if art.INK and kind[i] == "#":
                t = ink.layers(t)[0 if far[i] < 2.4 else 1]
            row = inside[i]
            strip = t[int(spot[i] * cell) % len(t), (up[i, row] * cell).astype(int) % len(t[0])]
            rgb[i, row] = strip * (0.78 if side[i] and not art.INK else 1.0)
            depth[i, row] = far[i]
        near = np.repeat(far[:, None], h, 1)
        for f in v["features"]:
            if "way" in f:
                self._stair(rgb, depth, near, f, (ex, ey, dx[:, None], dy[:, None], -rows[None, :] / lens), v)
        dark = np.where(np.array(kind) == " ", far, 99.0)
        away = abs(np.arange(w)[:, None] - np.arange(w)[None, :]) * 0.045
        return rgb, {"z": depth, "near": near, "far": far, "faces": faces, "side": side, "dusk": (dark[None, :] + away).min(1)}

    def _stair(self, rgb: np.ndarray, depth: np.ndarray, near: np.ndarray, f: dict, rays: tuple, v: dict) -> None:
        """A stair fills its tile and is built of blocks, so that it is right from every side. One that leads up rises
        into a shaft in the ceiling, one that leads down sinks into a shaft in the floor and on under the wall."""
        ex, ey, dx, dy, dh = rays
        up, (wx, wy) = f["kind"] == "stair_up", f["way"]
        here = (f["x"], f["y"]) == tuple(v["position"])
        ox, oy = ex - f["x"] - 0.5, ey - f["y"] - 0.5
        # the ray in the stair's own measures: along the way, across it, and upwards; each 0 to 1 on this floor
        start = (ox * wx + oy * wy + 0.5, ox * -wy + oy * wx + 0.5, 0.5)
        speed = [np.broadcast_to(np.where(abs(q) < 1e-6, 1e-6, q), depth.shape) for q in (dx * wx + dy * wy, dx * -wy + dy * wx, dh)]
        cols = np.flatnonzero(self._through(start, speed, ((0, 1), (0, 1), (-9, 9)))[2][:, 0])
        if not len(cols):
            return
        cols = slice(cols[0], cols[-1] + 1)
        speed, depth, near, rgb = [q[cols] for q in speed], depth[cols], near[cols], rgb[cols]
        colour = tuple(int(0.4 * a + 0.6 * b) for a, b in zip(look_of(self.game.delve.dungeon.theme)[0][0], (170, 166, 160)))
        stone = fabric(colour, "masonry").astype(np.float32)
        cell, line = len(stone) // 2, art.INK
        day = v["depth"] == 1 and not self.game.clock.is_night
        drop, top = 0.25, 2.4                               # how deep the steps go down (steeper ones would hide from the eye), and the upper end of the shaft

        def paint(t, side, where, shade, base=None):
            """Colour the pixels ``where`` a block is hit after ``t`` on a side that looks along the axis ``side``."""
            at = [start[q] + speed[q][where] * t[where] for q in range(3)]
            axis = side[where]
            a = np.where(axis == 1, at[0], at[1])
            b = np.where(axis == 2, at[0], at[2])
            if base is not None:                            # a step is one row of stones, whatever its height
                a, b = np.where(axis == 1, a, a + base[2]), np.where(axis == 1, b, 0.06 + b - np.where(axis == 2, base[0], base[1]))
            tone = stone[(a * cell).astype(int) % len(stone), (b * cell).astype(int) % len(stone)]
            rgb[where] = tone * shade(at, axis)[:, None]
            depth[where] = t[where]

        # the opening: what is seen through it lies on the inside of the shaft
        t = (0.5 if up else -0.5) / speed[2]
        s, c = start[0] + speed[0] * t, start[1] + speed[1] * t
        hole = (t > 0) & (t < near) & (s > 0.0) & (s < 1) & (c > 0) & (c < 1)
        goes_on = not up and self._tile(v, f["x"] + wx, f["y"] + wy) == "#"
        if hole.any():
            shaft = ((0, 1), (0, 1), (1, top)) if up else ((0, 1), (0, 1), (-1.5, 0))
            _t, out, _hit, _side, side = self._through(start, speed, shaft)
            if up:
                paint(out, side, hole, lambda at, axis: np.where(axis == 1, 0.62, 0.86) * np.where(axis == 2, 0.0, np.clip(1.25 - (at[2] - 1) * 0.8, 0.12, 1)))
                if day:                                     # daylight falls in from above
                    high = np.clip((start[2] + speed[2] * out - 1) / (top - 1), 0, 1)[hole][:, None]
                    rgb[hole] = rgb[hole] * (1 - high * 0.7) + np.array((250, 250, 235)) * high * 1.5
            else:
                paint(out, side, hole, lambda at, axis: np.where((axis == 0) & (at[2] < (1 if goes_on else -0.03)), 0.02, np.where(axis == 1, 0.55, 0.8)) * np.clip(1 + at[2] * 1.4, 0.05, 1))
            rim = hole & (((abs(s - 0.5) > 0.47) & ~(goes_on & (s > 0.5) & (abs(c - 0.5) < 0.40))) | (abs(c - 0.5) > 0.47))
            rgb[rim] = brush.SUMI if line else np.array(colour) * (0.55 if up else 1.15)
            depth[rim] = t[rim]
        if goes_on:                                         # a low arch in the wall behind, where the stair goes on
            t = (1 - start[0]) / speed[0]
            c, height = start[1] + speed[1] * t, start[2] + speed[2] * t
            low = 0.56 - 0.9 * np.maximum(0, abs(c - 0.5) - 0.24) ** 1.6 * 4
            arch = (t > 0) & (abs(t - depth) < 0.02) & (height > 0) & (abs(c - 0.5) < 0.47)
            ring, gap = arch & (height < low + 0.07), arch & (height < low) & (abs(c - 0.5) < 0.40)
            rgb[ring] = np.array(brush.pale(colour) if line else colour) * np.where((c + 0.02 + height * 0.02)[ring] * 8 % 1 < 0.1, 0.6, 1.0)[:, None]
            rgb[gap] = np.array(colour) * 0.02
        steps = 7 if up else 5
        if up and here and self._eye(v) == EYE:
            return                                          # the party stands at the foot and looks away from the stair
        for k in range(steps):
            block = ((k / steps, 1), (0, 1), (k / steps, (k + 1) / steps)) if up else \
                ((k / steps, (k + 1) / steps), (0, 1), (-1.5, -drop * (k + 1) / steps))
            t, _out, hit, side, _side = self._through(start, speed, block)
            seen = hit & (t > 0.02) & ((t < near) if up else hole) & (t < depth + 1e-4)
            if not seen.any():
                continue
            def shade(at, axis, k=k):
                tone = np.where(axis == 2, 1.22, np.where(axis == 0, 0.86, 0.6))
                edge = np.where(axis == 2, (at[0] - k / steps) * steps, np.where(axis == 0, block[2][1] - at[2], 1.0) * steps)
                if line:                                    # in ink each step ends in a dark line
                    tone = np.where(axis == 2, 1.05, np.where(axis == 0, 0.82, 0.64))
                    tone = np.where(edge < (0.10 if up else 0.0), 0.22, tone)
                    if not up:
                        tone = np.where((axis == 2) & (edge > 0.86), 0.2, np.where((axis == 2) & (edge < 0.3), 0.72, tone))
                    return tone * (1.0 if up else 1 - 0.68 * k / steps)
                tone = np.where(edge < 0.14, tone * np.where(axis == 2, 1.22, 1.3), tone)      # the worn edge catches the light
                if not up:                                  # from above only the treads show: a bright edge, then the shadow of the step before
                    tone = np.where(axis == 2, np.where(edge > 0.82, 1.45, np.where(edge < 0.2, 0.5, 1.0)), tone)
                foot = (axis == 0) & up & (at[2] - block[2][0] < 0.02)
                return np.where(foot, tone * 0.45, tone) * (1.0 if up else 1 - 0.75 * k / steps)
            paint(t, side, seen, shade, (k / steps, block[2][0] if up else -drop * k / steps - 0.05, k * 0.37))
            if up:
                near[seen] = t[seen]

    @staticmethod
    def _through(start: tuple, speed: list, box: tuple) -> tuple:
        """Where rays enter and leave a box: distances in and out, whether they meet it, and the axis of either side."""
        ends = [((lo - o) / d, (hi - o) / d) for (lo, hi), o, d in zip(box, start, speed)]
        first, last = np.stack([np.minimum(*q) for q in ends]), np.stack([np.maximum(*q) for q in ends])
        t0, t1 = first.max(0), last.min(0)
        return t0, t1, (t0 < t1) & (t1 > 0), first.argmax(0), last.argmin(0)

    @staticmethod
    def _panel(tile: str, wall: np.ndarray) -> np.ndarray:
        """The wall, or a door set into it."""
        if tile == "#":
            return wall
        if art.INK:
            return ink.door(wall, tile)
        out = wall[:CELL, :CELL].copy()
        name = {"L": "thing/door_locked"}.get(tile, "thing/door")
        door = art.sprite(name, 32, (170, 150, 214) if tile == "S" else None)
        if door is not None:
            image = pygame.transform.scale(door, (50, 56))
            a, solid = pygame.surfarray.array3d(image), pygame.surfarray.array_alpha(image) > 0
            part = out[7:57, 8:64]
            part[solid] = np.minimum(255, a[solid] * 1.5 + 8)
        return out

    def _things(self, surf: pygame.Surface, v: dict, near: np.ndarray, glow: np.ndarray) -> None:
        """Pictures of what stands on the known tiles, from far to near, cut where a wall is nearer."""
        w, h = surf.get_size()
        (fx, fy), (rx, ry) = FACES[self.facing], FACES[(self.facing + 1) % 4]
        px, py = v["position"]
        lens, eye = LENS * h, self._eye(v)
        row = []
        for f in v["features"]:
            dx, dy = f["x"] - px, f["y"] - py
            forward, right = dx * fx + dy * fy, dx * rx + dy * ry
            if 0 <= forward < FAR - 1:
                row.append((forward, right, f))
        for forward, right, f in sorted(row, key=lambda q: -q[0]):
            name, tall = _THINGS.get(f["kind"], (None, 0.5))
            if f["kind"] == "node":
                name = f"item/node_{f['what']}"
            if f.get("open"):
                name = "thing/chest_open"
            if f.get("dry"):
                name = "thing/fountain_dry"
            if name is None or not art.has(name):
                continue
            z = forward + eye
            n = max(6, int(lens / z * tall))
            foot = h / 2 + lens / z / 2 * (0.94 if f["kind"] != "portal" else 0.98)
            if not forward:                                  # what is on the party's own tile lies at its feet, small enough to look over
                z, n, foot = 0.8, int(h * 0.42 * tall), h * 0.97
            image = self._fine(name, n)
            left = int(w / 2 + right * lens / z - n / 2)
            light = float(self._light(np.full((4, 4), z), 4, 4, None, sight_of(v)).mean())
            if art.INK:
                light = max(0.62, min(1.0, light + 0.15))
            image = image.copy()
            image.fill(tuple(int(min(255, 255 * light * g)) for g in glow), special_flags=pygame.BLEND_RGB_MULT)
            if f["kind"] not in ("portal", "trap"):
                shade = art.shadow(n)
                self._behind(surf, shade, left, int(foot - shade.get_height() * 0.7), z, near)
            self._behind(surf, image, left, int(foot - n), z, near)

    @staticmethod
    def _fine(name: str, n: int) -> pygame.Surface:
        """A picture whose pixels are as fine as those of the walls, also close by."""
        if art.INK:
            return art.sprite(name, n)
        def make():
            image = art.sprite(name)
            while image.get_width() < n:
                image = pygame.transform.scale2x(image)      # smooths the stairs of slanted lines while it doubles
            return pygame.transform.scale(image, (n, n))
        return art._keep(("fine", name, n), make)

    @staticmethod
    def _behind(surf: pygame.Surface, image: pygame.Surface, left: int, top: int, z: float, near: np.ndarray) -> None:
        """Blit the pixels which no wall and no stair covers."""
        part = pygame.Rect(left, top, *image.get_size()).clip(surf.get_rect())
        if not part.w or not part.h:
            return
        hidden = near[part.x:part.right, part.y:part.bottom] <= z
        if hidden.all():
            return
        cut = image.subsurface(part.move(-left, -top))
        if hidden.any():
            cut = cut.copy()
            alpha = pygame.surfarray.pixels_alpha(cut)
            alpha[hidden] = 0
            del alpha
        surf.blit(cut, part)

    # -------------------------------------------------------------- clicks ----
    def click(self, pos: tuple[int, int], rect: pygame.Rect) -> None:
        """On the plan: walk there. In the view: the sides turn, the middle goes ahead, the lower edge goes back."""
        if self.plan_rect.collidepoint(pos):
            self.game.delve_walk(*self.plan.tile_at(pos))
        elif pos[0] < rect.x + rect.w // 4:
            self.turn(-1)
        elif pos[0] >= rect.right - rect.w // 4:
            self.turn(1)
        else:
            self.step(-1 if pos[1] > rect.bottom - rect.h // 7 else 1)
