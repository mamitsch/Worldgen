"""The land around the party as blocks seen at an angle: an isometric second view of the same columns as ``LocalMap``.

Every column is a block with a textured top and up to two visible sides. The blocks are painted from the back to the
front, with plants, creatures and the party among them, so whatever stands behind a hill or a house is covered by it.
The view can be turned in quarters. ``steer`` translates a direction on the screen into one on the map.
"""
from __future__ import annotations

import numpy as np
import pygame

from worldgen.play import light

from . import art, brush, ink, mapview
from .game import Game
from .look import C

WIDTHS = (16, 32, 64)               # width of a block on the screen; its top is half as high
LEVEL = 1 / 2                       # height of one z level, in block widths
_WALL, _STOREY, _PEAK, _STUB = 0.80, 0.62, 0.20, 0.16      # house walls, an upper floor, one step of the roof, the walls of an opened house
_TOWN_WALL = 0.62
_REACH = 12                         # levels of height difference taken into account at the edges of the screen
_SIDE_LIGHT = (0.74, 0.56)          # left and right side of a block; the light comes from the upper left
_EARTH = (112, 84, 58)
_GREEN = ("loam", "peat")
# what lies on a column besides the materials of art.columns
_ROOF, _PLANKS, _BRICK, _RUIN, _COBBLE, _FIELD, _POND, _PLASTER = range(1000, 9000, 1000)
_ROOFS = (*mapview.ROLE_COLOUR.values(), *mapview._HOME_ROOFS, *mapview.QUARTER_ROOFS.values())
_COMPASS = ((0, -1), (1, 0), (0, 1), (-1, 0))


class IsoMap:
    """Draws and answers clicks like ``LocalMap``; ``turn`` counts quarter turns of the viewer."""

    def __init__(self, game: Game, width: int = 32, turn: int = 0):
        self.game = game
        self.width = width
        self.turn = turn
        self._roofs: dict[int, tuple] = {}                # number of the house -> place, size, form and steepness
        self._ways: list[tuple] = []                      # stairs down to people who live below
        self._scene: tuple | None = None                  # key and what _survey found
        self._pieces: dict[tuple, pygame.Surface] = {}
        self._masks: dict[int, tuple] = {}
        self._font: pygame.font.Font | None = None

    # ------------------------------------------------------------ directions ----
    def change_zoom(self, step: int) -> None:
        i = min(range(len(WIDTHS)), key=lambda k: abs(WIDTHS[k] - self.width))
        self.width = WIDTHS[max(0, min(len(WIDTHS) - 1, i + step))]

    def rotate(self, step: int = 1) -> None:
        self.turn = (self.turn + step) % 4

    def _to_map(self, a: int, b: int) -> tuple[int, int]:
        """A step along the axes of the view (a: down right, b: down left) as a step on the map."""
        for _ in range(self.turn):
            a, b = b, -a
        return a, b

    def _to_view(self, dx, dy):
        for _ in range(self.turn):
            dx, dy = -dy, dx
        return dx, dy

    def steer(self, right: int, down: int) -> tuple[int, int]:
        """The step on the map which leads towards this direction of the screen."""
        sign = lambda v: (v > 0) - (v < 0)
        return self._to_map(sign(right + down), sign(down - right))

    # --------------------------------------------------------------- blocks ----
    def _shape(self, w: int) -> tuple:
        """For each pixel of a block's top: whether it belongs to it, its place on the block and the lower rim."""
        if w not in self._masks:
            h = w // 2
            x, y = np.arange(w)[:, None] + 0.5 - w / 2, np.arange(h)[None, :] + 0.5
            a, b = (x / (w / 2) + y / (h / 2)) / 2, (y / (h / 2) - x / (w / 2)) / 2
            inside = (a >= 0) & (a < 1) & (b >= 0) & (b < 1)
            low = np.where(inside.any(1), h - inside[:, ::-1].argmax(1), h // 2)      # the row below the top's last one in each pixel column
            self._masks[w] = inside, a, b, low
        return self._masks[w]

    def _picture_of(self, what: int, side: bool = False) -> np.ndarray:
        """The texture of a surface, [x, y, rgb]."""
        if what < _ROOF:
            if side and what <= art.M.MAX_ID and art.M.BY_ID[what].key in _GREEN:
                return self._texture(_EARTH, "earth")
            return art.textures([what])[what]
        kind, n = what // 1000 * 1000, what % 1000
        if kind == _ROOF:
            return self._texture(_ROOFS[n], "shingles")
        if kind == _FIELD:
            return self._crops(list(mapview._FIELD_COLOUR)[n])
        return self._texture(*{_PLANKS: ((128, 92, 58), "plank"), _BRICK: ((138, 134, 130), "masonry"), _RUIN: ((104, 96, 88), "cobble"),
                               _COBBLE: ((168, 152, 124), "cobble"), _POND: (mapview._WATER_COLOUR, "water"), _PLASTER: ((196, 178, 146), "earth")}[kind])

    @staticmethod
    def _texture(colour: tuple, style: str) -> np.ndarray:
        return pygame.surfarray.array3d(art.surface_of(colour, style, art._FIELD, art._FIELD))

    def _crops(self, label: str) -> np.ndarray:
        colour = mapview._FIELD_COLOUR[label]
        if label in ("pasture", "livestock", "fallow", "honey"):
            return self._texture(colour, "grass")
        out = self._texture((124, 92, 62), "earth").copy()
        x, y = np.indices(out.shape[:2])
        if art.INK:
            out[(y % 8 > 2) & (x % 5 < 2)] = brush.pale(colour, 0.6, 0.56)
            out[(y % 8 == 0) & (brush.over(9, *out.shape[:2]) > 0.4)] = (120, 116, 118)
            return out
        out[(y % 8 > 3) & (x % 5 < 3)] = np.array(colour) * 0.9
        out[(y % 8 > 3) & (y % 8 < 6) & (x % 5 == 1)] = np.minimum(255, np.array(colour) * 1.15)
        out[y % 8 == 0] = (86, 62, 44)
        return out

    def _top(self, what: int, spot: int, rims: int) -> pygame.Surface:
        """The top of a block. ``rims``: 1 and 2 for a drop at the lower left and right, 4 and 8 for a rise behind,
        16 and 32 for a drop behind, which would not be seen otherwise."""
        key = (self.width, what, spot, rims)
        if key not in self._pieces:
            w = self.width
            inside, a, b, _low = self._shape(w)
            t, n = self._picture_of(what), art.TILE
            u = np.clip(a * n, 0, n - 1).astype(int) + spot % 8 * n
            v = np.clip(b * n, 0, n - 1).astype(int) + spot // 8 * n
            rgb = t[u % len(t), v % len(t)].astype(np.float32)
            if w < 32:                                      # fewer pixels than the texture has: take the mean of neighbours
                rgb = (rgb + t[(u + 1) % len(t), v % len(t)] + t[u % len(t), (v + 1) % len(t)] + t[(u + 1) % len(t), (v + 1) % len(t)]) / 4
            if art.INK:
                self._pieces[key] = self._cut(self._inked_top(rgb, a, b, spot, rims), inside)
                return self._pieces[key]
            line = 2.2 / w if w > 16 else 1.6 / w
            shine = np.ones(a.shape, np.float32)
            for bit, rim in ((1, b > 1 - line), (2, a > 1 - line)):
                if rims & bit:
                    shine[rim] = 1.24
            for bit, d in ((16, b), (32, a)):
                if rims & bit:
                    shine[d < line * 1.4] = 0.66
            for bit, d in ((4, b), (8, a)):
                if rims & bit:                              # the wall behind throws its shadow here
                    shine = np.where(d < 0.14, shine * 0.55, np.where(d < 0.34, shine * 0.78, shine))
            self._pieces[key] = self._cut(np.clip(rgb * shine[..., None], 0, 255), inside)
        return self._pieces[key]

    def _inked_top(self, rgb: np.ndarray, a: np.ndarray, b: np.ndarray, spot: int, rims: int) -> np.ndarray:
        """The top in ink: a line of the brush where the ground drops, a wash where it rises behind."""
        w = self.width
        thick, line, shade = max(1.0, w / 20), np.zeros(a.shape, np.float32), np.ones(a.shape, np.float32)
        lifted = lambda along, k: np.clip(brush.noise(9)[(along * 24 + spot * 24 + k * 90).astype(int) % 512, k * 50 + spot // 8 * 31] * 2.6 - 0.5, 0.12, 1)
        for bit, d, along, k in ((1, 1 - b, a, 0), (2, 1 - a, b, 1), (16, b, a, 2), (32, a, b, 3)):
            if rims & bit:
                line = np.maximum(line, brush.step(thick - d * w * 0.45, -0.6, 0.8) * lifted(along, k) * (0.9 if bit < 16 else 0.6))
        for bit, d in ((4, b), (8, a)):
            if rims & bit:
                shade = shade * (1 - 0.20 * np.clip(1 - d / 0.45, 0, 1))
        line = line[..., None]
        return rgb * shade[..., None] * (1 - line) + np.array(brush.SUMI) * line

    @staticmethod
    def _cut(rgb: np.ndarray, inside: np.ndarray) -> pygame.Surface:
        out = pygame.surfarray.make_surface(np.where(inside[..., None], rgb, (255, 0, 255)).astype(np.uint8)).convert()
        out.set_colorkey((255, 0, 255), pygame.RLEACCEL)
        return out

    def _side(self, what: int, right: int, spot: int, height: int, wall: int = 0) -> pygame.Surface:
        """One visible side, ``height`` pixels high. ``wall``: 1 plain house wall, 2 with a window, 3 with a door,
        4 with a lit window; 10 more for a wall of stone."""
        key = ("side", self.width, what, right, spot, height, wall)
        if key not in self._pieces:
            w, n = self.width, art.TILE
            half, low = w // 2, self._shape(w)[3]
            low = low[half:] if right else low[:half]
            t = self._picture_of(what, True) if not wall else self._texture((206, 200, 186), "masonry") if wall > 10 else self._texture((196, 178, 146), "earth")
            along = (np.arange(half) * n // half)[:, None] + (spot % 8) * n
            y = np.arange(w // 2 + height)[None, :]
            down = y - low[:, None]                         # pixels below the rim
            inside = (down >= 0) & (down < height)
            v = np.clip(down, 0, None) * 32 // w
            rgb = t[along % len(t), (v + (spot // 8) * n) % len(t)].astype(np.float32)
            if not wall and what <= art.M.MAX_ID and art.M.BY_ID[what].key in _GREEN:      # grass hangs over the edge
                grass = art.textures([what])[what][along % art._FIELD, v % art._FIELD]
                rgb = np.where((v < 3 + (along * 7 % 5 > 2) * 2)[..., None], grass, rgb)
            if wall:
                rgb = self._front(rgb, along % n, v, height * 32 // w, wall)
            if art.INK:
                self._pieces[key] = self._cut(self._inked_side(rgb, down, height, right, spot, wall, what), inside)
                return self._pieces[key]
            rgb *= _SIDE_LIGHT[right] * (1.18 if wall else 1.0) if wall or what // 1000 * 1000 != _ROOF else (0.93, 0.76)[right]
            if wall % 10 == 4:
                for row in self._storeys(height * 32 // w):
                    rgb = np.where(((along % n >= 5) & (along % n < 11) & (v >= row + 1) & (v < row + 7))[..., None], (255, 214, 120), rgb)
            if height * 32 // w > 6:
                rgb *= np.where(v >= height * 32 // w - 2, 0.7, 1.0)[..., None]
            self._pieces[key] = self._cut(np.clip(rgb, 0, 255), inside)
        return self._pieces[key]

    def _inked_side(self, rgb: np.ndarray, down: np.ndarray, height: int, right: int, spot: int, wall: int, what: int) -> np.ndarray:
        """A side in ink: a pale wash, darker to the right, and on bare ground strokes that fall like the rock does."""
        w, half = self.width, self.width // 2
        thick = max(1.0, w / 24)
        i = np.arange(half)[:, None]
        rgb = rgb * ((0.99, 0.88) if wall else (0.95, 0.83))[right]
        line = np.zeros(down.shape, np.float32)
        if not wall:
            hair = brush.noise(30)[(i * 64 // w + spot * 37 + right * 130) % 512, (down // 9 + spot * 5) % 512]
            line = np.clip((hair - 0.60) * 4, 0, 0.55) * np.clip(1.1 - down / max(6, height), 0.2, 1)
            line = np.maximum(line, brush.step(thick - (height - 1 - down), -0.6, 0.8) * 0.55)
        else:                                               # the shadow of the eaves
            rgb = rgb * (1 - 0.16 * np.clip(1 - down / (w * 0.16), 0, 1))[..., None]
            line = brush.step(thick * 1.2 - (height - 1 - down), -0.6, 0.8) * 0.9
        line = np.broadcast_to(line, down.shape)[..., None]
        return rgb * (1 - line) + np.array(brush.SUMI) * line

    def _panes(self, wall: int, right: int, spot: int, height: int) -> pygame.Surface:
        """Only the lit windows of a wall, to lay over the darkness."""
        key = ("panes", self.width, wall, right, spot, height)
        if key not in self._pieces:
            rgb = pygame.surfarray.array3d(self._side(0, right, spot, height, wall))
            lit = (abs(rgb.astype(int) - (255, 214, 120)).sum(2) < 90) if art.INK else (rgb == (255, 214, 120)).all(2)
            self._pieces[key] = self._cut(rgb, lit)
        return self._pieces[key]

    @staticmethod
    def _storeys(high: int) -> list[int]:
        """Where the windows of each floor begin, from the eaves down."""
        return [7] if high < 40 else [7, high - 19]

    @staticmethod
    def _front(rgb: np.ndarray, x: np.ndarray, y: np.ndarray, high: int, wall: int) -> np.ndarray:
        x, y = np.broadcast_arrays(x, y)
        if art.INK:                                         # white plaster between dark posts, a lattice before paper windows
            dark, paper = np.array(brush.SUMI, np.float32) + 18, np.array((252, 242, 212) if wall % 10 != 4 else (255, 214, 120), np.float32)
            rgb = np.array((254, 253, 251) if wall < 10 else (238, 238, 244), np.float32) * np.where((y % 8 == 7) & (wall > 10), 0.8, 1.0)[..., None] + 0 * rgb
            rgb = np.where((x < (1 if wall % 10 != 3 else 2))[..., None], dark, rgb)
            if wall % 10 in (2, 4) and high > 18:
                for row in IsoMap._storeys(high):
                    here = (x >= 4) & (x < 13) & (y >= row) & (y < row + 9)
                    bars = here & ((x == 4) | (x == 12) | (x == 8) | (y == row) | (y == row + 8))
                    rgb = np.where(here[..., None], paper, rgb)
                    rgb = np.where(bars[..., None], dark, rgb)
            elif wall % 10 == 3:
                here = (x >= 3) & (x < 14) & (y >= high - 19)
                rgb = np.where(here[..., None], np.array((214, 192, 168), np.float32), rgb)
                rgb = np.where((here & ((x == 3) | (x == 13) | (x == 8) | (y < high - 17)))[..., None], dark, rgb)
            return rgb
        beam = np.array((92, 62, 40), np.float32)
        if wall < 10:
            floor = (y >= high - 26) & (y < high - 24) if high >= 40 else y < 2
            rgb = np.where(((x < 2) | (y < 2) | floor)[..., None], beam, rgb)
        if wall % 10 in (2, 4) and high > 18:
            for row in IsoMap._storeys(high):
                rgb = np.where(((x >= 4) & (x < 12) & (y >= row) & (y < row + 8))[..., None], beam, rgb)
                rgb = np.where(((x >= 5) & (x < 11) & (y >= row + 1) & (y < row + 7))[..., None], np.array((120, 150, 180), np.float32), rgb)
        elif wall % 10 == 3:
            rgb = np.where(((x >= 3) & (x < 14) & (y >= high - 19))[..., None], beam * 0.5, rgb)
            rgb = np.where(((x >= 4) & (x < 13) & (y >= high - 18))[..., None], np.array((134, 86, 48), np.float32), rgb)
            rgb = np.where(((x == 11) & (abs(y - high + 9) < 1))[..., None], np.array((240, 206, 100), np.float32), rgb)
        return rgb

    # --------------------------------------------------------------- the land ----
    def _survey(self, rect: pygame.Rect) -> dict:
        """The columns in view with their heights in pixels, turned towards the viewer, and the painted scene."""
        game, w = self.game, self.width
        night = game.clock.light < 0.45
        key = (game.x, game.y, game.revision, w, self.turn, rect.size, night, len(game.gathered))
        if self._scene is not None and self._scene[0] == key:
            return self._scene[1]
        s, level = game.cfg.chunk_size, int(w * LEVEL)
        across = rect.w // w + 2
        down = rect.h // (w // 2) + 2
        r = (across + down) // 2 + 1 + _REACH * level // (w // 2) // 2
        n = 2 * r + 1
        x0, y0 = game.x - r, game.y - r
        high = np.zeros((n, n), np.int32)
        what = np.full((n, n), -1, np.int32)
        plants, houses, seen = {}, [], set()
        for cy in range(y0 // s, (y0 + n - 1) // s + 1):
            for cx in range(x0 // s, (x0 + n - 1) // s + 1):
                g = game.ground(cx, cy)
                if g is None:
                    continue
                ox, oy = cx * s - x0, cy * s - y0
                to = slice(max(0, ox), min(n, ox + s)), slice(max(0, oy), min(n, oy + s))
                of = slice(to[0].start - ox, to[0].stop - ox), slice(to[1].start - oy, to[1].stop - oy)
                high[to] = g.level[of].astype(np.int32) * level - np.where(g.water[of], level // 3, 0)        # water lies a little below its banks
                what[to] = art.columns(g, game.cfg.z_sea, mapview.laid_on(game, cx, cy))[of]
                for (lx, ly), p in g.plants.items():
                    if 0 <= lx + ox < n and 0 <= ly + oy < n and not g.water[lx, ly] and (p.x, p.y) not in game.gathered:
                        plants[lx + ox, ly + oy] = p
                for st in game.structures(cx, cy):
                    x = game.x + (st.x - game.x + game.cfg.world_voxels_x // 2) % game.cfg.world_voxels_x - game.cfg.world_voxels_x // 2 \
                        if game.cfg.wrap_x else st.x
                    if (x, st.y, st.kind, st.w) not in seen:
                        seen.add((x, st.y, st.kind, st.w))
                        houses.append((x - x0, st.y - y0, st))
        ground = int(high[r, r])
        wall = np.zeros((n, n), np.int32)                 # 0 land, else 1 + number of the house
        built = self._build(houses, high, what, wall, w, r)
        # from here on in the axes of the view: first index down right, second down left
        spin = lambda m: np.rot90(m, self.turn) if self.turn else m
        high, what, wall = spin(high), spin(what), spin(wall)
        scene = {"r": r, "high": high, "what": what, "wall": wall, "plants": plants, "houses": built, "ways": self._ways,
                 "zero": int(high[r, r]) if wall[r, r] == 0 else ground}
        scene["paint"] = self._paint_list(scene, rect, night)
        if len(self._pieces) > 6000:
            self._pieces.clear()
            scene["paint"] = self._paint_list(scene, rect, night)
        self._scene = key, scene
        return scene

    def _build(self, houses: list, high: np.ndarray, what: np.ndarray, wall: np.ndarray, w: int, r: int) -> list:
        """Put streets, fields, walls and houses on the land. Houses in front of the party or around it are opened."""
        self._roofs, self._ways = {}, []
        n = len(high)
        order = {"yard": 0, "field": 1, "pond": 1, "gate": 1, "wall": 2, "entrance": 3, "building": 3}
        out = []
        for x, y, st in sorted(houses, key=lambda q: order.get(q[2].kind, 1)):
            at = slice(max(0, x), max(0, min(n, x + st.w))), slice(max(0, y), max(0, min(n, y + st.h)))
            if at[0].start >= at[0].stop or at[1].start >= at[1].stop:
                continue
            land = what[at] >= 0
            if st.kind == "entrance":                       # a level spot for the stair, which is drawn later
                high[at] = np.where(land, high[at].max(), high[at])
                self._ways.append((x, y, st))
            elif st.kind in ("yard", "gate"):
                what[at] = np.where(land, _COBBLE, what[at])
            elif st.kind == "pond":
                what[at] = np.where(land, _POND, what[at])
            elif st.kind == "field":
                labels = list(mapview._FIELD_COLOUR)
                what[at] = np.where(land, _FIELD + (labels.index(st.label) if st.label in labels else 0), what[at])
            elif st.kind == "wall" or st.ruined:
                rise = int(w * _TOWN_WALL * (1.8 if st.label == "gate tower" else 1)) if not st.ruined else int(w * 0.14)
                high[at] = np.where(land, high[at] + rise, high[at])
                what[at] = np.where(land, _RUIN if st.ruined else _BRICK, what[at])
            else:
                foot = int(high[at].max())
                role = st.role.split("_")[0]
                walls = _WALL + (_STOREY if role == "inn" or min(st.w, st.h) >= 9 else 0.25 if role == "temple" else 0)
                inside = x <= r < x + st.w and y <= r < y + st.h
                da, db = self._to_view(np.arange(x, x + st.w)[:, None] - r, np.arange(y, y + st.h)[None, :] - r)
                rise = (foot - high[r, r]) / w + walls         # a wall this high covers the party from so many rows away
                hides = bool(((da + db > 0) & (abs(da - db) <= 1) & (da + db < 4 * rise)).any())
                xs, ys = np.arange(at[0].start, at[0].stop) - x, np.arange(at[1].start, at[1].stop) - y
                over_x, over_y = np.minimum(xs, st.w - 1 - xs)[:, None], np.minimum(ys, st.h - 1 - ys)[None, :]
                ring = np.minimum(over_x, over_y)
                if inside or hides:
                    high[at] = foot + np.where(ring == 0, int(w * _STUB), 0)
                    what[at] = np.where(ring == 0, _PLASTER, _PLANKS)
                else:
                    # shops and halls have hipped roofs, homes and inns a gable along one side, the temple a steep spire
                    along_x = (st.x // 7 + st.y // 7) % 2 if st.w == st.h else st.w > st.h
                    form = "hip" if role in ("shop", "temple") or min(st.w, st.h) >= 9 else "along x" if along_x else "along y"
                    step = max(2, int(w * _PEAK * (2.2 if role == "temple" else 1.4 if form != "hip" else 1.1)))
                    high[at] = foot + int(w * walls)      # the eaves; what rises above them is the roof
                    what[at] = _ROOF + _ROOFS.index(mapview.roof_of(self.game, st))
                    self._roofs[len(out) + 1] = x, y, st.w, st.h, form, step
                peak = 0 if inside or hides else self._rise(self._roofs[len(out) + 1], st.w / 2, st.h / 2)
                out.append((x, y, st, inside or hides, int(high[at].max() + peak)))
                wall[at] = 0 if inside or hides else len(out)
        return out

    @staticmethod
    def _rise(roof: tuple, i: float, j: float) -> float:
        """How far a roof is above its eaves at a corner of the grid of its house."""
        _x, _y, w, h, form, step = roof
        return step * min(*((i, w - i) if form != "along x" else ()), *((j, h - j) if form != "along y" else ()))

    def _corners(self, house: int, a: int, b: int, r: int) -> tuple[int, int, int, int]:
        """The roof above the four corners of a column: at the back, lower right, lower left and in front."""
        roof = self._roofs[house]
        out = []
        for da, db in ((-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5)):
            dx, dy = self._to_map(a - r + da, b - r + db)
            out.append(int(self._rise(roof, dx + r + 0.5 - roof[0], dy + r + 0.5 - roof[1])))
        return tuple(out)

    def _slope(self, what: int, spot: int, corners: tuple) -> pygame.Surface:
        """A piece of roof over one column, with its lowest point where a flat top would be. It is as much higher than
        a flat top as its highest corner."""
        key = ("slope", self.width, what, spot, corners)
        if key not in self._pieces:
            w, n, top = self.width, art.TILE, max(corners)
            h00, h10, h01, h11 = corners
            m = w * 3                                       # points along each side of the column, enough to leave no hole
            a, b = np.meshgrid((np.arange(m) + 0.5) / m, (np.arange(m) + 0.5) / m, indexing="ij")
            if abs(h11 - h00) >= abs(h10 - h01):            # two flat triangles which meet in the hip or the ridge
                first = a > b
                ga, gb = np.where(first, h10 - h00, h11 - h01), np.where(first, h11 - h10, h01 - h00)
                high = h00 + a * ga + b * gb
            else:
                first = a + b < 1
                ga, gb = np.where(first, h10 - h00, h11 - h01), np.where(first, h01 - h00, h11 - h10)
                high = np.where(first, h00 + a * ga + b * gb, h11 - (1 - a) * ga - (1 - b) * gb)
            x = ((a - b + 1) * w / 2).astype(int)
            y = ((a + b) * w / 4 + top - high).astype(int)
            t = self._picture_of(what)
            u, v = (a * n).astype(int) + spot % 8 * n, (b * n).astype(int) + spot // 8 * n
            # rows of shingles run along the slope
            tone = t[u % len(t), v % len(t)] if (abs(gb) >= abs(ga)).mean() > 0.5 else t[v % len(t), u % len(t)]
            shine = np.clip(1.0 + (0.62 * ga + 0.22 * gb) / w, 0.68, 1.18)
            tone = tone * shine[..., None]
            if art.INK:
                tone = self._inked_roof(t, u, v, abs(gb) >= abs(ga), a, b, corners, (ga * 0.40 + gb * 0.14) / w)
            rgb, inside = np.zeros((w, w // 2 + top + 1, 3), np.float32), np.zeros((w, w // 2 + top + 1), bool)
            order = np.argsort((a + b).ravel(), kind="stable")      # what is in front covers what is behind
            x, y = np.clip(x.ravel()[order], 0, w - 1), np.clip(y.ravel()[order], 0, w // 2 + top)
            rgb[x, y] = tone.reshape(-1, 3)[order]
            inside[x, y] = True
            self._pieces[key] = self._cut(np.clip(rgb, 0, 255), inside)
        return self._pieces[key]

    def _inked_roof(self, t: np.ndarray, u: np.ndarray, v: np.ndarray, down_b: np.ndarray, a: np.ndarray, b: np.ndarray, corners: tuple, lean: np.ndarray) -> np.ndarray:
        """Rows of tiles down each slope, and a full brush along the eaves."""
        h00, h10, h01, h11 = corners
        tone = np.where(down_b[..., None], t[u % len(t), v % len(t)], t[v % len(t), u % len(t)]) * np.clip(0.97 + lean, 0.80, 1.04)[..., None]
        line, thick = np.zeros(a.shape, np.float32), max(1.4, self.width / 14)
        for low, d in ((h01 == h11 == 0, 1 - b), (h10 == h11 == 0, 1 - a), (h00 == h01 == 0, a), (h00 == h10 == 0, b)):
            if low:
                line = np.maximum(line, brush.step(thick - d * self.width * 0.45, -0.6, 0.8) * 0.92)
        return tone * (1 - line[..., None]) + np.array(brush.SUMI) * line[..., None]

    def _gable(self, right: int, back: int, front: int, wall: int) -> pygame.Surface:
        """The part of a wall above the eaves, up to a roof which is ``back`` pixels high at one end and ``front`` at the other."""
        key = ("gable", self.width, right, back, front, wall)
        if key not in self._pieces:
            w, top = self.width, max(back, front)
            half, low = w // 2, self._shape(w)[3]
            low = low[half:] if right else low[:half]
            along = (np.arange(half) + 0.5) / half
            rise = front + (back - front) * along if right else back + (front - back) * along
            y = np.arange(w // 2 + top)[None, :] - top
            inside = (y < low[:, None]) & (y >= low[:, None] - np.round(rise)[:, None] - 1)
            t = self._texture((206, 200, 186), "masonry") if wall > 10 else self._texture((196, 178, 146), "earth")
            rgb = t[(np.arange(half) * art.TILE // half)[:, None], (y + 64) % len(t)] * _SIDE_LIGHT[right] * 1.18
            if art.INK:
                rgb = np.full(rgb.shape, 253.0 if wall < 10 else 240.0) * (0.99, 0.88)[right]
            edge = y < low[:, None] - np.round(rise)[:, None] + max(1, w // 16)
            rgb[np.broadcast_to(edge, inside.shape)] = brush.SUMI if art.INK else (74, 50, 34)
            self._pieces[key] = self._cut(np.clip(rgb, 0, 255), inside)
        return self._pieces[key]

    def _paint_list(self, scene: dict, rect: pygame.Rect, night: bool) -> list:
        """What to blit for the land, from the back to the front: one list per diagonal row, with places on the screen."""
        w, half, quarter = self.width, self.width // 2, self.width // 4
        high, what, wall, r = scene["high"], scene["what"], scene["wall"], scene["r"]
        n = len(high)
        pad = np.pad(high, 1, mode="edge")
        void = np.pad(what < 0, 1, mode="edge")
        deep = high - int(w * LEVEL) * 3                    # where the known land ends, the blocks show a bit of their sides
        front_l = np.where(void[1:-1, 2:], deep, pad[1:-1, 2:])
        front_r = np.where(void[2:, 1:-1], deep, pad[2:, 1:-1])
        back_l, back_r = pad[:-2, 1:-1], pad[1:-1, :-2]      # behind along the first axis: upper left; along the second: upper right
        drop_l, drop_r = high - front_l, high - front_r
        rims = (drop_l > 0) * 1 + (drop_r > 0) * 2 + (back_r > high) * 4 + (back_l > high) * 8 + (back_r < high) * 16 + (back_l < high) * 32
        i, j = np.indices((n, n))
        cx, cy = rect.w // 2, rect.h // 2
        sx = (i - j) * half + cx - half
        sy = (i + j - 2 * r) * quarter + cy - quarter - (high - scene["zero"])
        scene["sx"], scene["sy"], scene["drops"] = sx, sy, (drop_l, drop_r)
        lowest = sy + half + np.maximum(np.maximum(drop_l, drop_r), 0)
        lift = np.zeros((n, n), np.int32)                 # how far a roof rises above its eaves
        for a, b in np.argwhere(wall > 0).tolist():
            lift[a, b] = sum(self._corners(int(wall[a, b]), a, b, r)) // 4
        scene["lift"] = lift
        show = (what >= 0) & (sx > -w) & (sx < rect.w) & (sy - lift - w // 2 < rect.h) & (lowest > 0)
        scene["lit"] = []
        rows: list[list] = [[] for _ in range(2 * n - 1)]
        level = max(4, int(w * LEVEL))
        fixed = self._spots(n)
        for a, b in np.argwhere(show).tolist():
            k, x, y = int(what[a, b]), int(sx[a, b]), int(sy[a, b])
            spot, row = int(fixed[a, b]), rows[a + b]
            house = int(wall[a, b])
            corners = self._corners(house, a, b, r) if house else None
            for right, drop in ((0, int(drop_l[a, b])), (1, int(drop_r[a, b]))):
                if drop <= 0:
                    continue
                left = x + half * right
                other = (wall[a + 1, b] if a + 1 < n else 0) if right else (wall[a, b + 1] if b + 1 < n else 0)
                if house and other != house:                # the eaves, and the wall of the house below them
                    along = (b if right else a)
                    style = 3 if self._door(scene, a, b, right) else (4 if night else 2) if along % 2 else 1
                    if scene["houses"][house - 1][2].role == "temple":
                        style += 10
                    if style % 10 == 4 and not (high[a + 1:a + 4, b + 1:b + 4] > high[a, b] - drop + w // 3).any():
                        scene["lit"].append((style, right, spot, drop, (left, y)))
                    row.append((self._side(k, right, spot, drop, style), (left, y)))
                    back, front = (corners[1], corners[3]) if right else (corners[2], corners[3])
                    if back or front:
                        row.append((self._gable(right, back, front, style), (left, y - max(back, front))))
                    continue
                drop = min(drop, 40 * level)
                done = 0
                while done < drop:                          # tall cliffs are stacked from pieces of one level
                    part = min(level, drop - done) if not house and k != _BRICK else drop - done
                    row.append((self._side(k, right, spot, part), (left, y + done)))
                    done += part
            if house:
                row.append((self._slope(k, spot, corners), (x, y - max(corners))))
            else:
                row.append((self._top(k, spot, int(rims[a, b])), (x, y)))
                if art.INK and w > 16:
                    at = self._to_map(a - r, b - r)
                    size = w if k // 1000 * 1000 == _COBBLE else w * 3 // 4
                    look = ink.paving_at if k // 1000 * 1000 == _COBBLE else None if k >= _ROOF else ink.mark_at
                    m = None if look is None else look(at[0] + self.game.x, at[1] + self.game.y, size) if k >= _ROOF else look(k, at[0] + self.game.x, at[1] + self.game.y, size)
                    if m is not None:
                        m = ink.flat_mark(m)
                        row.append((m, (x + (w - size) // 2, y + quarter - m.get_height() // 2)))
        return rows

    def _spots(self, n: int) -> np.ndarray:
        """Which of the 64 pieces of its texture a column shows. It belongs to the place on the map, not on the screen."""
        x, y = np.arange(n) + self.game.x - n // 2, np.arange(n) + self.game.y - n // 2
        spots = x[:, None] % 8 + y[None, :] % 8 * 8
        return np.rot90(spots, self.turn) if self.turn else spots

    def _door(self, scene: dict, a: int, b: int, right: int) -> bool:
        """The door is in the middle of the side towards the lower left."""
        if right:
            return False
        house = scene["wall"][a, b]
        line = np.flatnonzero(scene["wall"][:, b] == house)
        return len(line) > 2 and a == line[len(line) // 2]

    # --------------------------------------------------------------- drawing ----
    def _cell(self, scene: dict, gx: int, gy: int) -> tuple[int, int] | None:
        """Where a voxel column is in the turned field of view."""
        game, r = self.game, scene["r"]
        dx, dy = gx - game.x, gy - game.y
        if game.cfg.wrap_x:
            w = game.cfg.world_voxels_x
            dx = (dx + w // 2) % w - w // 2
        a, b = self._to_view(dx, dy)
        return (a + r, b + r) if abs(a) <= r and abs(b) <= r else None

    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        game, w = self.game, self.width
        scene = self._survey(rect)
        self._rect = rect
        canvas = screen.subsurface(rect)
        canvas.fill(C.VOID)
        high, sx, sy, n = scene["high"], scene["sx"], scene["sy"], len(scene["high"])
        stand: dict[int, list] = {}
        glow = []

        def put(cell, image, lift: int = 0, size: int = 0, ring=None, order: int = 1):
            a, b = cell
            foot = int(sx[a, b]) + w // 2, int(sy[a, b]) + w // 4
            if not (-w < foot[0] < rect.w + w and -w < foot[1] < rect.h + 3 * w):
                return foot
            ahead = max(int(high[min(n - 1, a + 1), b]), int(high[a, min(n - 1, b + 1)]))
            row = a + b + (1 if ahead <= high[a, b] else 0)      # feet may reach over the blocks in front, if these are no higher
            stand.setdefault(row, []).append((a + b, order, image, foot, lift, size, ring))
            return foot

        r = scene["r"]
        x0, y0 = game.x - r, game.y - r
        gates = self._landmarks(scene, put, x0, y0, n)
        small = w < 32
        for (px, py), p in scene["plants"].items():
            a, b = self._to_view(px - r, py - r)
            a, b = a + r, b + r
            tall = p.kind in ("tree", "fungus_tree")
            if small and not tall or scene["wall"][a, b] or scene["what"][a, b] in (_PLANKS, _BRICK, _RUIN, _PLASTER):
                continue
            size = w * 5 // 4 if tall else w * 3 // 4
            image = art.plant(p, size)
            if image is None:
                continue
            if tall and (self._hides(scene, a, b) or any(0 <= a + b - i - j <= 5 and abs(a - i - b + j) <= 2 for i, j in gates)):
                image = art.faded(image)
            put((a, b), image, 0, size * 3 // 5 if tall else 0, None, 0)
        side = game.cfg.embark_size * game.cfg.chunk_size
        for cell_y in range(y0 // side, (y0 + n - 1) // side + 1):
            for cell_x in range(x0 // side, (x0 + n - 1) // side + 1):
                for (gx, gy), c in game.creatures_in_cell((cell_x, cell_y)).items():
                    cell = self._cell(scene, gx, gy)
                    if cell is None:
                        continue
                    size = max(18, w)
                    image = art.creature(c.species, size, bool(c.x & 1), c.aspect)
                    ring = mapview.creature_colour(c) if c.kind != "animal" else None
                    foot = put(cell, image if image is not None else c, 0, 0 if ring else size * 3 // 5, ring)
                    if ring:
                        glow.append((ring, foot, size))
        lead = next((c for c in [game.character, *game.party] if c is not None and c.alive and c.look), None)
        size = max(28, w)
        hero = art.figure(lead.look, size) if lead is not None else None
        if hero is None:
            hero = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(hero, (244, 200, 72), (size // 2, size * 3 // 5), size // 4)
        put((r, r), hero, 0, 0, C.PARTY, 2)

        if game.cursor is not None:
            cell = self._cell(scene, *game.cursor)
        rows = scene["paint"]
        for k in range(len(rows) + 1):
            if k < len(rows) and rows[k]:
                canvas.fblits(rows[k])
            if game.cursor is not None and cell is not None and k == sum(cell):
                x, y = int(sx[cell]), int(sy[cell])
                pygame.draw.polygon(canvas, C.EDGE if art.INK else (255, 246, 200), [(x + w // 2, y), (x + w - 1, y + w // 4), (x + w // 2, y + w // 2 - 1), (x, y + w // 4)],
                                    2 if w > 16 else 1)
            for _depth, _order, image, foot, lift, shade, ring in sorted(stand.get(k, ()), key=lambda q: (q[0], q[1])):
                if shade:
                    dark = art.shadow(shade)
                    canvas.blit(dark, dark.get_rect(center=foot))
                if ring is not None:
                    self._ring(canvas, ring, foot, max(size if image is hero else 0, max(18, w)))
                if isinstance(image, pygame.Surface):
                    canvas.blit(image, (foot[0] - image.get_width() // 2, foot[1] - image.get_height() + image.get_height() // 9 - lift))
                elif callable(image):
                    image(canvas, foot)
                else:
                    pygame.draw.circle(canvas, mapview.creature_colour(image), (foot[0], foot[1] - w // 4), w // 4)
        self._signs(canvas, scene)
        dark = int((1.0 - game.clock.light) * 170)
        if dark > 0:
            canvas.blit(art.night(rect.size, dark, max(130, w * 6) * light.reach(game.rpg) // 4 if game.rpg.lit else 1), (0, 0))
            for style, right, spot, drop, at in scene["lit"]:
                canvas.blit(self._panes(style, right, spot, drop), at)
            for colour, foot, n_ in glow:
                self._ring(canvas, colour, foot, n_)
        self._party(canvas, scene, hero, size)
        self._rose(canvas)

    def _hides(self, scene: dict, a: int, b: int) -> bool:
        """Whether a tree on this spot would cover the party or the front of a house."""
        da, db = a - scene["r"], b - scene["r"]
        if 0 < da + db <= 4 and abs(da - db) <= 1:
            return True
        wall = scene["wall"]
        return any(wall[a - i, b - j] for i, j in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2)) if a >= i and b >= j)

    @staticmethod
    def _ring(canvas: pygame.Surface, colour: tuple, foot: tuple[int, int], size: int) -> None:
        box = pygame.Rect(0, 0, size * 0.84, size * 0.42)
        box.center = foot
        if art.INK:
            ink.ring(canvas, colour, box, max(1, size // 20))
            return
        pygame.draw.ellipse(canvas, (20, 14, 10), box.inflate(2, 2), max(2, size // 14 + 1))
        pygame.draw.ellipse(canvas, colour, box, max(1, size // 18))

    def _party(self, canvas: pygame.Surface, scene: dict, hero: pygame.Surface, size: int) -> None:
        """The leader again in full light. Where something stands in front, only the golden outline shows."""
        r, w = scene["r"], self.width
        foot = int(scene["sx"][r, r]) + w // 2, int(scene["sy"][r, r]) + w // 4
        at = foot[0] - size // 2, foot[1] - size + size // 9
        high, front = scene["high"] + scene["lift"], False
        for k in range(1, 7):
            for i, j in ((k, k), (k, k - 1), (k - 1, k)):
                if r + i < len(high) and r + j < len(high) and high[r + i, r + j] - high[r, r] > (i + j) * w // 4 + w // 8:
                    front = True
        rim = art.outline(hero)
        if front:
            outline = pygame.Surface((size + 2, size + 2), pygame.SRCALPHA)
            for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
                outline.blit(rim, (dx, dy))
            outline.blit(art.outline(hero, (1, 1, 1)), (1, 1), special_flags=pygame.BLEND_RGBA_SUB)
            canvas.blit(outline, (at[0] - 1, at[1] - 1))
        else:
            self._ring(canvas, C.PARTY, foot, size)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                canvas.blit(rim, (at[0] + dx, at[1] + dy))
            canvas.blit(hero, at)
        mapview.draw_pointer(canvas, foot[0], at[1] - 3)

    def _landmarks(self, scene: dict, put, x0: int, y0: int, n: int) -> list:
        """Ways down and waystones; returns where the ways down are."""
        gates = []
        game, v, w = self.game, self.game.cfg.voxels_per_tile, self.width
        tiles = {(game.wrap(x) // v, y // v) for x in (max(x0, 0) if not game.cfg.wrap_x else x0, x0 + n - 1) for y in (y0, y0 + n - 1)
                 if game.wrap(x) is not None}
        for gx, gy in game.entrances_in(tiles):
            cell = self._cell(scene, gx, gy)
            if cell is not None:
                gates.append(cell)
                put(cell, lambda canvas, foot: self._gate(canvas, foot), 0, 0, None, -1)
        for x, y, st in scene["ways"]:                      # down to the homes and shops of a people that lives below
            cell = self._cell(scene, x0 + x + st.w // 2, y0 + y + st.h // 2)
            if cell is not None:
                board = art.sign(st.role, 36 if w > 32 else 26 if w > 16 else 18) if st.role else None
                put(cell, lambda canvas, foot, board=board: self._gate(canvas, foot, True, board), 0, 0, None, -1)
        for q in {id(q): q for tile in tiles for q in game.quests.dens(tile)}.values():
            cell = self._cell(scene, *game.quests.den_of(q))
            if cell is not None:                            # where a quest leads: the sign floats above the spot
                pet = art.creature(q.look, max(18, w)) if q.look else None
                if pet is not None:
                    put(cell, pet, 0, w * 3 // 5)
                put(cell, lambda canvas, foot: mapview.draw_quest(canvas, (foot[0], foot[1] - w * 5 // 4), max(7, w // 4)), 0, w * 3 // 5, None, 2)
        for tx, ty in tiles:
            stone = game.stones.in_tile(tx, ty) if 0 <= ty < game.cfg.height else None
            cell = self._cell(scene, *stone.position) if stone is not None else None
            if cell is not None:
                awake = stone.id in game.stones.touched
                put(cell, lambda canvas, foot, awake=awake: mapview.draw_waystone(
                    canvas, pygame.Rect(foot[0] - w // 2, foot[1] - w + w // 8, w, w), awake), 0, w * 3 // 5, None, 0)
        return gates

    def _gate(self, canvas: pygame.Surface, foot: tuple[int, int], lit: bool = False, board: pygame.Surface | None = None) -> None:
        """A stair into the ground in a frame of stone. Where people live below, lamps burn and a ``board`` names the shop."""
        w = self.width * (13 if lit else 10) // 8
        def ring(k, sink=0):
            return [(foot[0] + dx * k, foot[1] + dy * k / 2 + sink) for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0))]
        if art.INK:
            w = self.width * 5 // 4                         # no larger, or the blocks in front would cover its near corner
            ink.gate(canvas, foot, w, lit)
        for k, colour in () if art.INK else ((w * 0.78, (30, 26, 28)), (w * 0.75, (188, 168, 132) if lit else (156, 150, 148)), (w * 0.60, (92, 88, 90)),
                          (w * 0.56, (232, 160, 76) if lit else (10, 8, 12))):
            pygame.draw.polygon(canvas, colour, ring(k))
        k = w * 0.56
        for step in range(0 if art.INK else 4):             # steps leading down from the lower left
            t, tone = step / 4.5, 150 - 32 * step
            a, b = (foot[0] - k + k * t, foot[1] - k / 2 * t), (foot[0] + k * t, foot[1] + k / 2 - k / 2 * t)
            c = k / 4.5
            shade = (tone + 34 * step // 2, tone - 4 + 8 * step, tone - 20) if lit else (tone, tone - 4, tone - 2)
            pygame.draw.polygon(canvas, shade, [a, (a[0] + c * 0.7, a[1] - c * 0.35), (b[0] + c * 0.7, b[1] - c * 0.35), b])

        if board is not None:                               # on a post at the far corner
            top = foot[0], int(foot[1] - w * 0.5)
            pygame.draw.rect(canvas, brush.SUMI if art.INK else (70, 48, 32), (top[0] - max(1, w // 24), top[1] - w // 2, max(2, w // 12), w // 2 + w // 8))
            canvas.blit(board, board.get_rect(midbottom=(top[0], top[1] - w // 5)))

    def _signs(self, canvas: pygame.Surface, scene: dict) -> None:
        """A board above every inn, shop and temple."""
        w, r = self.width, scene["r"]
        for x, y, st, is_open, crown in scene["houses"]:
            if is_open and x <= r < x + st.w and y <= r < y + st.h:
                continue                                    # the party stands there and knows where it is
            board = art.sign(st.role, 36 if w > 32 else 26 if w > 16 else 18) if st.role else None
            if board is None:
                continue
            a, b = self._to_view(x + (st.w - 1) / 2 - r, y + (st.h - 1) / 2 - r)
            up = crown - scene["zero"]
            px = (a - b) * (w // 2) + self._rect.w // 2
            py = (a + b) * (w // 4) + self._rect.h // 2 - up - board.get_height() // 2
            canvas.blit(board, board.get_rect(center=(int(px), int(py))))

    def _rose(self, canvas: pygame.Surface) -> None:
        """Where north is."""
        c = canvas.get_width() - 34, 34
        if art.INK:
            self._font = self._font or pygame.font.SysFont("dejavusans,arial", 12, bold=True)
            points = [(name, *self._to_view(*way)) for name, way in zip("NESW", _COMPASS)]
            ink.rose(canvas, c, self._font, [(name, (a - b) * 15, (a + b) * 9) for name, a, b in points])
            return
        pygame.draw.circle(canvas, (24, 20, 18), c, 25)
        pygame.draw.circle(canvas, (150, 124, 70), c, 25, 2)
        self._font = self._font or pygame.font.SysFont("dejavusans,arial", 12, bold=True)
        for name, step in zip("NESW", _COMPASS):
            a, b = self._to_view(*step)
            at = c[0] + (a - b) * 15, c[1] + (a + b) * 9
            if name == "N":
                pygame.draw.line(canvas, (244, 200, 72), c, (c[0] + (a - b) * 7, c[1] + (a + b) * 4), 3)
            mark = self._font.render(name, True, (255, 220, 120) if name == "N" else (170, 160, 144))
            canvas.blit(mark, mark.get_rect(center=at))

    # ---------------------------------------------------------------- clicks ----
    def voxel_at(self, pos: tuple[int, int]) -> tuple[int, int]:
        """The column whose block is seen at this place of the screen: the frontmost one that covers it."""
        game, w = self.game, self.width
        if self._scene is None:
            return game.x, game.y
        scene = self._scene[1]
        r = scene["r"]
        px, py = pos[0] - self._rect.x, pos[1] - self._rect.y
        x = (px + 0.5 - scene["sx"]) / (w / 2) - 1          # -1 to 1 across the block
        dy = py + 0.5 - scene["sy"]
        depth = np.maximum(np.where(x < 0, *scene["drops"]), 0)
        hit = np.argwhere((scene["what"] >= 0) & (abs(x) < 1) & (dy >= abs(x) * w / 4 - scene["lift"]) & (dy < (2 - abs(x)) * w / 4 + depth))
        if not len(hit):
            return game.x, game.y
        a, b = max(hit.tolist(), key=sum)
        dx, dy = self._to_map(a - r, b - r)
        return game.x + dx, game.y + dy
