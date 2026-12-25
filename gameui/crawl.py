"""The dungeon through the eyes of the party: square rooms and passages, quarter turns, whole steps.

The picture is flat walls made to look deep. For every pixel column a ray finds the first wall on the plan of the floor,
and a strip of the wall's texture is drawn as high as its distance demands. What stands in the dungeon is a picture that
always faces the party. The view knows only what ``Delve.view()`` tells, so unexplored places are dark.
"""
from __future__ import annotations

import math

import numpy as np
import pygame

from . import art
from .game import Game
from .mapview import DelveView

GRAIN = 3                           # screen pixels per painted pixel, as in the fights
CELL = 64                           # texture pixels per tile
EYE = 0.46                          # how far behind the middle of its tile the party's eyes are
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


def look_of(theme: str) -> tuple:
    """(wall, floor, ceiling, light) of a theme; the light as factors near 1."""
    wall, floor, ceiling, glow = LOOKS.get(theme, _OTHER)
    return wall, floor, ceiling, np.array(glow, np.float32) / 255 * 0.5 + 0.56


def fabric(colour: tuple, style: str) -> np.ndarray:
    """A wall, floor or ceiling texture, [x, y, rgb]; two tiles wide and high."""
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
    def _tile(v: dict, x: int, y: int) -> str:
        return v["map"][y][x] if 0 <= y < v["size"] and 0 <= x < v["size"] else " "

    # ------------------------------------------------------------- drawing ----
    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        v = self.game.delve.view()
        self._follow(v)
        d = self.game.delve
        theme = d.dungeon.theme
        key = (rect.size, self.facing, v["position"], theme, tuple(v["map"]), repr(v["features"]))
        if self._kept is None or self._kept[0] != key:
            self._kept = key, self._paint(rect.size, v, theme)
        screen.blit(self._kept[1], rect)
        if not self.show_plan:
            self.plan_rect = pygame.Rect(0, 0, 0, 0)
            return
        side = max(121, min(rect.w, rect.h) // 4) // 11 * 11
        self.plan_rect = pygame.Rect(rect.right - side - 10, rect.y + 10, side, side)
        frame = self.plan_rect.inflate(6, 6)
        pygame.draw.rect(screen, (24, 20, 18), frame)
        pygame.draw.rect(screen, (150, 124, 70), frame, 2)
        self.plan.draw(screen, self.plan_rect, span=11, facing=FACES[self.facing])
        self._font = self._font or pygame.font.SysFont("dejavusans,arial", 14, bold=True)
        mark = self._font.render(f"Facing {FACE_NAMES[self.facing]}", True, (236, 214, 160))
        spot = mark.get_rect(topright=(frame.right, frame.bottom + 5))
        shade = pygame.Surface(spot.inflate(12, 4).size, pygame.SRCALPHA)
        shade.fill((16, 13, 12, 170))
        screen.blit(shade, spot.inflate(12, 4))
        screen.blit(mark, spot)

    def _paint(self, size: tuple[int, int], v: dict, theme: str) -> pygame.Surface:
        w, h = size[0] // GRAIN + 1, size[1] // GRAIN + 1
        wall, floor, ceiling, glow = look_of(theme)
        rgb, reach = self._walls(w, h, v, fabric(*wall), fabric(*floor), fabric(*ceiling))
        light = self._light(reach["z"], w, h, reach["dusk"])
        out = np.clip(rgb * light[..., None] * glow, 0, 255).astype(np.uint8)
        surf = pygame.surfarray.make_surface(out)
        self._things(surf, v, reach["wall"], glow)
        return pygame.transform.scale(surf, (w * GRAIN, h * GRAIN))

    @staticmethod
    def _light(z: np.ndarray, w: int, h: int, dusk: np.ndarray | None = None) -> np.ndarray:
        """The party's lantern: bright near by, dark after a few tiles, in few steps mixed by a grid."""
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.5
        grain = np.tile(bayer, (w // 4 + 1, h // 4 + 1))[:w, :h]
        bright = 1.16 / (1 + 0.075 * z * z) * np.clip((FAR - z) / 2.5, 0, 1)
        if dusk is not None:                                # unknown places swallow the light before they begin
            bright = bright * np.clip((dusk[:, None] - z) / np.minimum(2.0, dusk[:, None] * 0.6), 0, 1)
        return np.clip(np.round(bright * 12 + grain) / 12, 0, 1.1)

    def _walls(self, w: int, h: int, v: dict, wall: np.ndarray, floor: np.ndarray, ceiling: np.ndarray) -> tuple:
        """The bare place: [x, y, rgb], and the distance of each pixel and of the wall in each column."""
        (fx, fy), (rx, ry) = FACES[self.facing], FACES[(self.facing + 1) % 4]
        px, py = v["position"]
        ex, ey = px + 0.5 - fx * EYE, py + 0.5 - fy * EYE
        lens = LENS * h
        slope = (np.arange(w) + 0.5 - w / 2) / lens          # sideways per tile forward
        dx, dy = fx + rx * slope, fy + ry * slope
        rgb = np.zeros((w, h, 3), np.float32)
        far = np.full(w, float(FAR))
        spot, side, kind = np.zeros(w), np.zeros(w, bool), [" "] * w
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
                    break
        rows = np.arange(h) + 0.5 - h / 2
        # floor and ceiling: each row lies at one distance
        z = lens / 2 / np.maximum(abs(rows), 0.5)
        wx, wy = ex + dx[:, None] * z[None, :], ey + dy[:, None] * z[None, :]
        u, t = (wx * CELL).astype(int) % len(floor), (wy * CELL).astype(int) % len(floor)
        below = rows > 0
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
            row = inside[i]
            strip = t[int(spot[i] * CELL) % len(t), (up[i, row] * CELL).astype(int) % len(t[0])]
            rgb[i, row] = strip * (0.78 if side[i] else 1.0)
            depth[i, row] = far[i]
        dark = np.where(np.array(kind) == " ", far, 99.0)
        away = abs(np.arange(w)[:, None] - np.arange(w)[None, :]) * 0.045
        return rgb, {"z": depth, "wall": far, "dusk": (dark[None, :] + away).min(1)}

    @staticmethod
    def _panel(tile: str, wall: np.ndarray) -> np.ndarray:
        """The wall, or a door set into it."""
        if tile == "#":
            return wall
        out = wall[:CELL, :CELL].copy()
        name = {"L": "thing/door_locked"}.get(tile, "thing/door")
        door = art.sprite(name, 32, (170, 150, 214) if tile == "S" else None)
        if door is not None:
            image = pygame.transform.scale(door, (50, 56))
            a, solid = pygame.surfarray.array3d(image), pygame.surfarray.array_alpha(image) > 0
            part = out[7:57, 8:64]
            part[solid] = np.minimum(255, a[solid] * 1.5 + 8)
        return out

    def _things(self, surf: pygame.Surface, v: dict, wall: np.ndarray, glow: np.ndarray) -> None:
        """Pictures of what stands on the known tiles, from far to near, cut where a wall is nearer."""
        w, h = surf.get_size()
        (fx, fy), (rx, ry) = FACES[self.facing], FACES[(self.facing + 1) % 4]
        px, py = v["position"]
        lens = LENS * h
        row = []
        for f in v["features"]:
            dx, dy = f["x"] - px, f["y"] - py
            forward, right = dx * fx + dy * fy, dx * rx + dy * ry
            if 0 <= forward < FAR - 1:
                row.append((forward, right, f))
        for forward, right, f in sorted(row, key=lambda q: -q[0]):
            if f["kind"] == "stair_up":
                self._steps(surf, forward, right, wall)
                continue
            if f["kind"] == "stair_down":
                self._hole(surf, forward, right, wall)
                continue
            name, tall = _THINGS.get(f["kind"], (None, 0.5))
            if f["kind"] == "node":
                name = f"item/node_{f['what']}"
            if f.get("open"):
                name = "thing/chest_open"
            if f.get("dry"):
                name = "thing/fountain_dry"
            if name is None or not art.has(name):
                continue
            z = forward + EYE
            n = max(6, int(lens / z * tall))
            foot = h / 2 + lens / z / 2 * (0.94 if f["kind"] != "portal" else 0.98)
            if not forward:                                  # what is on the party's own tile lies at its feet, small enough to look over
                z, n, foot = 0.8, int(h * 0.42 * tall), h * 0.97
            image = self._fine(name, n)
            left = int(w / 2 + right * lens / z - n / 2)
            light = float(self._light(np.full((4, 4), z), 4, 4).mean())
            image = image.copy()
            image.fill(tuple(int(min(255, 255 * light * g)) for g in glow), special_flags=pygame.BLEND_RGB_MULT)
            if f["kind"] not in ("portal", "trap"):
                shade = art.shadow(n)
                self._behind(surf, shade, left, int(foot - shade.get_height() * 0.7), z, wall)
            self._behind(surf, image, left, int(foot - n), z, wall)

    @staticmethod
    def _fine(name: str, n: int) -> pygame.Surface:
        """A picture whose pixels are as fine as those of the walls, also close by."""
        def make():
            image = art.sprite(name)
            while image.get_width() < n:
                image = pygame.transform.scale2x(image)      # smooths the stairs of slanted lines while it doubles
            return pygame.transform.scale(image, (n, n))
        return art._keep(("fine", name, n), make)

    def _steps(self, surf: pygame.Surface, forward: int, right: int, wall: np.ndarray) -> None:
        """A stair up: blocks of stone that rise away from the viewer into an opening in the ceiling."""
        w, h = surf.get_size()
        lens, count = LENS * h, 6
        near, far = (forward + EYE - 0.42, forward + EYE + 0.42) if forward else (0.95, 1.5)
        def at(across, z, up):                               # up: 0 on the floor, 1 at the ceiling
            return w / 2 + (right + across) * lens / z, h / 2 + lens / z * (0.5 - up)
        across = 0.36
        xs = [at(k * across, z, 0)[0] for k in (-1, 1) for z in (near, far)]
        columns = [x for x in range(max(0, int(min(xs))), min(w, int(max(xs)) + 1)) if wall[x] > forward + EYE - 0.05 or not forward]
        if not columns:
            return
        glow = look_of(self.game.delve.dungeon.theme)[3]
        surf.set_clip(pygame.Rect(columns[0], 0, columns[-1] - columns[0] + 1, h))
        def tone(v, z):
            light = float(np.clip(1.16 / (1 + 0.075 * z * z), 0.1, 1.1))
            return tuple(int(min(255, v * light * g)) for g in glow)
        pygame.draw.polygon(surf, (6, 5, 8), [at(-across, near + 0.1, 1), at(across, near + 0.1, 1), at(across, far, 1), at(-across, far, 1)])
        top = 1.0 if forward else 0.34                        # on the party's own tile only the lowest steps are in sight
        for k in reversed(range(count)):
            z0, z1 = near + (far - near) * k / count, near + (far - near) * (k + 1) / count
            low, high = top * k / count, top * (k + 1) / count
            for side in (-1, 1):                             # the cheek of the stair where it is seen from beside
                if (right + side * across) * side < 0:
                    pygame.draw.polygon(surf, tone(88, z0), [at(side * across, z0, 0), at(side * across, z1, 0), at(side * across, z1, high), at(side * across, z0, high)])
            if high < 0.5:
                pygame.draw.polygon(surf, tone(190, z0), [at(-across, z0, high), at(across, z0, high), at(across, z1, high), at(-across, z1, high)])
            face = [at(-across, z0, high), at(across, z0, high), at(across, z0, low), at(-across, z0, low)]
            pygame.draw.polygon(surf, tone(134, z0), face)
            pygame.draw.line(surf, tone(205, z0), face[0], face[1])
            pygame.draw.line(surf, tone(62, z0), face[3], face[2])
            for x in (-0.12, 0.16) if k % 2 else (-0.22, 0.04, 0.26):      # joints between the stones
                pygame.draw.line(surf, tone(96, z0), at(x, z0, high), at(x, z0, low))
        surf.set_clip(None)

    @staticmethod
    def _hole(surf: pygame.Surface, forward: int, right: int, wall: np.ndarray) -> None:
        """A stair down is an opening in the floor with steps that sink into it."""
        w, h = surf.get_size()
        lens = LENS * h
        def at(across, z, sink=0.0):
            return w / 2 + (right + across) * lens / z, h / 2 + lens / z * (0.5 + sink)
        near, far = max(0.62, forward + EYE - 0.40), forward + EYE + 0.40
        if not forward:
            near, far = 0.84, 1.15
        left, end = at(-0.4, far)[0], at(0.4, far)[0]
        columns = [x for x in range(max(0, int(left)), min(w, int(end) + 1)) if wall[x] > far - 0.05]
        if not columns:
            return
        surf.set_clip(pygame.Rect(max(0, columns[0] - int(lens / near * 0.2)), 0, columns[-1] - columns[0] + int(lens / near * 0.4), h))
        light = max(0.12, 1.1 / (1 + 0.075 * near * near) - 0.04 * near)
        tone = lambda v: tuple(int(min(255, c * light)) for c in (v, v * 0.96, v * 0.94))
        ring = lambda k, a, b: [at(-k, a), at(k, a), at(k, b), at(-k, b)]
        pygame.draw.polygon(surf, tone(168), ring(0.40, near, far))
        pygame.draw.polygon(surf, (4, 3, 5), ring(0.33, near + 0.05, far - 0.05))
        steps = 5
        for k in range(steps):                               # from the far edge towards the viewer, each one deeper
            z = far - 0.05 - (far - near - 0.1) * k / steps
            nearer = far - 0.05 - (far - near - 0.1) * (k + 0.72) / steps
            sink = 0.0
            pygame.draw.polygon(surf, tone(150 - 26 * k), [at(-0.33, z, sink), at(0.33, z, sink), at(0.33, nearer, sink), at(-0.33, nearer, sink)])
        surf.set_clip(None)

    @staticmethod
    def _behind(surf: pygame.Surface, image: pygame.Surface, left: int, top: int, z: float, wall: np.ndarray) -> None:
        """Blit the pixel columns which no wall covers."""
        w = surf.get_width()
        free = [x for x in range(max(0, left), min(w, left + image.get_width())) if wall[x] > z]
        if not free:
            return
        if len(free) == free[-1] - free[0] + 1:              # one piece
            surf.blit(image, (free[0], top), (free[0] - left, 0, len(free), image.get_height()))
            return
        for x in free:
            surf.blit(image, (x, top), (x - left, 0, 1, image.get_height()))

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
