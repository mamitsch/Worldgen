"""Top-down drawing of the world: the ground around the party and the whole planet."""
from __future__ import annotations

import math

import numpy as np
import pygame

from worldgen.data import materials as M
from worldgen.play import light
from worldgen.stages.biomes import Biome

from . import art, brush, ink, scenery
from .game import Game
from .look import C

ZOOMS = (4, 6, 8, 12, 16, 24, 32)       # pixels per voxel column
RETRO_ZOOMS = (4, 8, 16, 32)            # the same with pictures: whole steps keep the pixels sharp

_CLASS_COLOUR = {M.AIR: (0, 0, 0), M.FLUID: (52, 96, 160), M.SOIL: (104, 118, 66), M.SEDIMENTARY: (158, 148, 124),
                 M.EXTRUSIVE: (84, 80, 84), M.INTRUSIVE: (150, 140, 142), M.METAMORPHIC: (118, 122, 132),
                 M.ORE: (206, 132, 58), M.GEM: (92, 208, 196), M.MINERAL: (222, 214, 170), M.ARCANE: (176, 98, 220),
                 M.SPECIAL: (120, 50, 40)}
_KEY_COLOUR = {"loam": (98, 124, 62), "sand": (206, 190, 134), "clay": (158, 112, 84), "silt": (136, 128, 96),
               "peat": (72, 62, 44), "gravel": (138, 136, 128), "frozen_soil": (196, 206, 212),
               "pelagic_ooze": (112, 116, 104), "volcanic_ash": (92, 90, 94), "magma": (226, 88, 30),
               "obsidian": (62, 58, 72), "basalt": (72, 72, 78), "chalk": (214, 212, 200), "limestone": (176, 172, 152),
               "marble": (204, 202, 206), "sandstone": (182, 152, 110)}
_WATER_COLOUR, _DEEP_COLOUR, _ICE_COLOUR = (58, 110, 176), (34, 66, 128), (214, 228, 236)
_PLANT_COLOUR = {"tree": (36, 84, 40), "fungus_tree": (120, 84, 130), "shrub": (70, 128, 58), "herb": (150, 190, 84),
                 "fungus": (190, 150, 170), "moss": (96, 140, 84)}

_BIOME_COLOUR = {
    Biome.OCEAN_ARCTIC: (60, 92, 138), Biome.OCEAN_TEMPERATE: (40, 78, 140), Biome.OCEAN_TROPICAL: (36, 96, 156),
    Biome.LAKE: (70, 124, 186), Biome.GLACIER: (226, 236, 242), Biome.TUNDRA: (164, 172, 150),
    Biome.MOUNTAIN: (132, 126, 120), Biome.DESERT_SAND: (218, 200, 138), Biome.DESERT_ROCK: (182, 150, 112),
    Biome.BADLANDS: (160, 108, 80), Biome.GRASSLAND: (132, 168, 84), Biome.SAVANNA: (178, 176, 96),
    Biome.SHRUBLAND: (146, 152, 96), Biome.HILLS: (120, 140, 90), Biome.MARSH: (88, 128, 104),
    Biome.SWAMP: (66, 100, 80), Biome.MANGROVE: (58, 112, 96), Biome.FOREST_CONIFER: (48, 100, 66),
    Biome.FOREST_BROADLEAF: (58, 122, 56), Biome.TAIGA: (72, 104, 88), Biome.JUNGLE: (34, 98, 44)}
_SITE_COLOUR = {"capital": (250, 214, 90), "town": (240, 240, 240), "fortress": (240, 240, 240),
                "ruin": (150, 60, 50), "precursor_vault": (190, 120, 240), "farm": (214, 196, 120), "mine": (176, 170, 178),
                "lair": (40, 26, 36), "stronghold": (222, 232, 244)}
_RANK_DOT = {"city": 1.0, "town": 0.8, "village": 0.6, "hamlet": 0.4}      # share of the usual dot
_FIELD_COLOUR = {"grain": (206, 184, 96), "pasture": (134, 170, 92), "orchard": (96, 146, 70), "vegetables": (120, 156, 76),
                 "fruit": (96, 146, 70), "honey": (188, 176, 110), "livestock": (150, 164, 104), "fallow": (150, 132, 98)}
ROLE_COLOUR = {"inn": (190, 120, 52), "shop": (72, 112, 150), "temple": (206, 196, 150)}
ROLE_SIGN = {"inn": "I", "shop_general": "G", "shop_weapons": "W", "shop_armor": "A", "shop_alchemist": "P",
             "shop_fletcher": "F", "shop_magic": "M", "shop_quarter": "Q", "temple": "T"}


def _palette() -> np.ndarray:
    pal = np.zeros((M.MAX_ID + 1, 3), np.uint8)
    for m in M.MATERIALS:
        pal[m.id] = _KEY_COLOUR.get(m.key, _CLASS_COLOUR.get(m.cls, (128, 128, 128)))
    return pal


_PALETTE = _palette()


def _shade(rgb: np.ndarray, height: np.ndarray, strength: float) -> np.ndarray:
    """Light from the north-west: slopes facing it get brighter. ``height`` is indexed like ``rgb``'s first two axes."""
    d0, d1 = np.gradient(height.astype(np.float32))
    light = np.clip(1.0 + strength * (d0 + d1), 0.6, 1.4)
    return np.clip(rgb.astype(np.float32) * light[:, :, None], 0, 255).astype(np.uint8)


class LocalMap:
    """The ground around the party, one square per voxel column, party in the centre."""

    def __init__(self, game: Game, zoom: int = 16, retro: bool = False):
        self.game = game
        self.zoom = zoom
        self.retro = retro                                # pictures and textures instead of plain colours
        self._base: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled: dict[tuple[int, int, int], pygame.Surface] = {}
        self._revision = game.revision
        self._origin = (0, 0)
        self._font, self._font_zoom = None, 0

    def change_zoom(self, step: int) -> None:
        zooms = RETRO_ZOOMS if self.retro else ZOOMS
        i = min(range(len(zooms)), key=lambda k: abs(zooms[k] - self.zoom))
        self.zoom = zooms[max(0, min(len(zooms) - 1, i + step))]

    def set_retro(self, on: bool) -> None:
        if on != self.retro:
            self.retro = on
            self._base.clear()
            self._scaled.clear()
            self.change_zoom(0)

    def _painted_chunk(self, cx: int, cy: int) -> pygame.Surface | None:
        """A chunk with textures, houses and small plants, without what stands upright: that is drawn in ``draw``."""
        game, z, s = self.game, self.zoom, self.game.cfg.chunk_size
        g = game.ground(cx, cy)
        if g is None:
            return None
        if game.cfg.wrap_x:
            cx %= game.cfg.region_width
        key = (cx, cy, z)
        if key in self._scaled:
            return self._scaled[key]
        if art.INK:
            return self._inked_chunk(g, cx, cy)
        full = self._base.get((cx, cy))
        if full is None:
            north, west = game.ground(cx, cy - 1), game.ground(cx - 1, cy)
            full = pygame.surfarray.make_surface(art.ground(g, game.cfg.z_sea, None if north is None else north.surface[:, -1],
                                                            None if west is None else west.surface[-1], laid_on(game, cx, cy)))
            self._paint_structures(full, game.structures(cx, cy), cx * s, cy * s)
            if len(self._base) > 24:
                self._base.pop(next(iter(self._base)))
            self._base[cx, cy] = full
        surf = full if z == art.TILE else (pygame.transform.scale if z > art.TILE else pygame.transform.smoothscale)(full, (s * z, s * z))
        if z < 8:                                         # too small for pictures
            for (lx, ly), p in g.plants.items():
                if p.kind in ("tree", "fungus_tree") and (cx * s + lx, cy * s + ly) not in game.gathered and not g.water[lx, ly]:
                    surf.fill(_PLANT_COLOUR[p.kind], (lx * z, ly * z, z, z))
        if len(self._scaled) > 20:
            self._scaled.pop(next(iter(self._scaled)))
        self._scaled[key] = surf
        return surf

    def _inked_chunk(self, g, cx: int, cy: int) -> pygame.Surface:
        """The same in ink. It is painted anew for each zoom, so that a line is always a line."""
        game, z, s = self.game, self.zoom, self.game.cfg.chunk_size
        t = max(8, z)
        full = self._base.get((cx, cy, t))
        if full is None:
            north, west = game.ground(cx, cy - 1), game.ground(cx - 1, cy)
            full = ink.ground(g, game.cfg.z_sea, t, cx, cy, None if north is None else north.surface[:, -1], None if west is None else west.surface[-1],
                              laid_on(game, cx, cy))
            self._ink_structures(full, game.structures(cx, cy), cx * s, cy * s, t)
            if len(self._base) > 16:
                self._base.pop(next(iter(self._base)))
            self._base[cx, cy, t] = full
        if z == t:
            return full
        surf = pygame.transform.smoothscale(full, (s * z, s * z))      # too small for plants: a dot for each tree
        for (lx, ly), p in g.plants.items():
            if p.kind in ("tree", "fungus_tree") and (cx * s + lx, cy * s + ly) not in game.gathered and not g.water[lx, ly]:
                brush.dab(surf, lx * z + z / 2, ly * z + z / 2, z * 0.7, brush.PINE, 235)
                brush.dab(surf, lx * z + z / 2 + 1, ly * z + z / 2 + 1, z * 0.28, brush.SUMI, 200)
        if len(self._scaled) > 20:
            self._scaled.pop(next(iter(self._scaled)))
        self._scaled[cx, cy, z] = surf
        return surf

    def _ink_structures(self, surf: pygame.Surface, structures: list, ox: int, oy: int, t: int) -> None:
        cfg = self.game.cfg
        layer = {"yard": 0, "field": 1, "pond": 1, "gate": 1, "wall": 2, "entrance": 3, "building": 3}
        for st in sorted(structures, key=lambda q: (layer.get(q.kind, 1), q.y)):
            x = (st.x - ox) % cfg.world_voxels_x if cfg.wrap_x else st.x - ox
            if x > surf.get_width() // t:
                x -= cfg.world_voxels_x
            box = pygame.Rect(x * t, (st.y - oy) * t, st.w * t, st.h * t)
            if st.kind == "building":
                ink.house(surf, box, roof_of(self.game, st), st.ruined, st.x + st.y, t)
            elif st.kind == "field":
                ink.field(surf, box, t, _FIELD_COLOUR.get(st.label, (150, 160, 80)), st.label not in ("pasture", "livestock", "fallow", "honey"))
            elif st.kind == "entrance":
                draw_stair(surf, box.inflate(-t // 2, -t // 2), True, (0, -1), True)
            elif st.kind == "pond":
                ink.pond(surf, box, t)
            elif st.kind in ("yard", "gate"):
                ink.paved(surf, box, t, st.x, st.y)
            else:
                ink.wall(surf, box, t, st.ruined, st.label == "gate tower")

    def _paint_structures(self, surf: pygame.Surface, structures: list, ox: int, oy: int) -> None:
        t, cfg = art.TILE, self.game.cfg
        layer = {"yard": 0, "field": 1, "pond": 1, "gate": 1, "wall": 2, "entrance": 3, "building": 3}
        for st in sorted(structures, key=lambda q: (layer.get(q.kind, 1), q.y)):
            x = (st.x - ox) % cfg.world_voxels_x if cfg.wrap_x else st.x - ox
            if x > surf.get_width() // t:
                x -= cfg.world_voxels_x
            box = pygame.Rect(x * t, (st.y - oy) * t, st.w * t, st.h * t)
            if st.kind == "building":
                art.house(surf, box, roof_of(self.game, st), st.ruined, st.x + st.y)
            elif st.kind == "field":
                colour = _FIELD_COLOUR.get(st.label, (150, 160, 80))
                grows = st.label not in ("pasture", "livestock", "fallow", "honey")
                surf.blit(art.surface_of(colour if not grows else (124, 92, 62), "grass" if not grows else "earth", box.w, box.h), box)
                for row in range(box.top, box.bottom, t // 2) if grows else ():
                    surf.fill((86, 62, 44), (box.x, row, box.w, 2))
                    for col in range(box.left + 2, box.right - 2, 5):
                        surf.fill(tuple(int(c * (0.8 + 0.25 * ((col * 7 + row) % 3) / 2)) for c in colour), (col, row + 2, 3, 4))
            elif st.kind == "entrance":
                draw_stair(surf, box.inflate(-t // 2, -t // 2), True, (0, -1), True)
            elif st.kind in ("yard", "gate", "pond"):
                look = art.surface_of((168, 152, 124), "cobble", box.w, box.h) if st.kind != "pond" else art.surface_of(_WATER_COLOUR, "water", box.w, box.h)
                surf.blit(look, box)
            else:
                surf.blit(art.surface_of((96, 90, 88) if st.ruined else (138, 134, 130), "masonry", box.w, box.h), box)
                if not st.ruined:
                    pygame.draw.rect(surf, (52, 48, 48), box, 1)
                    if st.label == "gate tower":            # its roof stands above the wall
                        surf.fill((176, 172, 166), box.inflate(-t // 3, -t // 3))
                        pygame.draw.rect(surf, (74, 70, 70), box.inflate(-t // 3, -t // 3), 2)

    def _chunk_surface(self, cx: int, cy: int) -> pygame.Surface | None:
        game, z = self.game, self.zoom
        g = game.ground(cx, cy)
        if g is None:
            return None
        if game.cfg.wrap_x:
            cx %= game.cfg.region_width
        key = (cx, cy, z)
        if key in self._scaled:
            return self._scaled[key]
        base = self._base.get((cx, cy))
        if base is None:
            rgb = _PALETTE[g.top]
            rgb = _shade(rgb, g.surface, 0.10)
            deep = g.surface < game.cfg.z_sea - 4
            rgb[g.water] = _WATER_COLOUR
            rgb[g.water & deep] = _DEEP_COLOUR
            rgb[g.ice] = _ICE_COLOUR
            base = pygame.surfarray.make_surface(rgb)
            if len(self._base) > 80:
                self._base.pop(next(iter(self._base)))
            self._base[(cx, cy)] = base
        s = game.cfg.chunk_size
        surf = pygame.transform.scale(base, (s * z, s * z))
        ox, oy = cx * s, cy * s
        self._draw_structures(surf, game.structures(cx, cy), ox, oy)
        for (lx, ly), p in g.plants.items():
            if (ox + lx, oy + ly) in game.gathered or g.water[lx, ly]:
                continue
            colour = _PLANT_COLOUR.get(p.kind, (90, 140, 70))
            big = p.kind in ("tree", "fungus_tree")
            if z < 8:
                if big:
                    surf.fill(colour, (lx * z, ly * z, z, z))
            else:
                r = z * (0.46 if big else 0.28 if p.kind == "shrub" else 0.16)
                pygame.draw.circle(surf, colour, (lx * z + z // 2, ly * z + z // 2), max(1, int(r)))
        if len(self._scaled) > 20:
            self._scaled.pop(next(iter(self._scaled)))
        self._scaled[key] = surf
        return surf

    def _draw_structures(self, surf: pygame.Surface, structures: list, ox: int, oy: int) -> None:
        """Streets, fields and ponds first, then walls and roofs; service buildings get their own roof colour."""
        z = self.zoom
        layer = {"yard": 0, "field": 1, "pond": 1, "gate": 1, "wall": 2, "entrance": 3, "building": 3}
        for st in sorted(structures, key=lambda t: layer.get(t.kind, 1)):
            x = (st.x - ox) % self.game.cfg.world_voxels_x if self.game.cfg.wrap_x else st.x - ox
            if x > surf.get_width() // z:                # a structure reaching in from the chunk to the west
                x -= self.game.cfg.world_voxels_x
            box = pygame.Rect(x * z, (st.y - oy) * z, st.w * z, st.h * z)
            if st.kind == "yard":
                tint = pygame.Surface(box.size, pygame.SRCALPHA)
                tint.fill((176, 160, 128, 150))
                surf.blit(tint, box)
            elif st.kind == "field":
                colour = _FIELD_COLOUR.get(st.label, (150, 160, 80))
                surf.fill(colour, box)
                for row in range(box.top + z, box.bottom, 2 * z):       # furrows
                    pygame.draw.line(surf, tuple(int(c * 0.82) for c in colour), (box.left, row), (box.right - 1, row), max(1, z // 6))
            elif st.kind == "pond":
                surf.fill(_WATER_COLOUR, box)
            elif st.kind == "gate":
                surf.fill((176, 160, 128), box)
            elif st.kind == "entrance":
                draw_stair(surf, box.inflate(-(z // 2), -(z // 2)), True, (0, -1), True)
            elif st.kind == "wall":
                surf.fill((70, 66, 64) if st.ruined else (150, 146, 140) if st.label == "gate tower" else (112, 108, 104), box)
            else:
                roof = (86, 76, 70) if st.ruined else \
                    roof_of(self.game, st) if st.quarter else ROLE_COLOUR.get(st.role.split("_")[0], (132, 92, 62))
                surf.fill(tuple(int(c * 0.55) for c in roof), box)
                surf.fill(roof, box.inflate(-max(2, z // 3), -max(2, z // 3)))

    def _draw_entrances(self, screen: pygame.Surface, rect: pygame.Rect, ox: int, oy: int) -> None:
        """A dark stair in a stone frame where a dungeon begins, and the waystones."""
        game, z, v = self.game, self.zoom, self.game.cfg.voxels_per_tile
        tiles = set()
        for gx in ((rect.left - ox) // z, (rect.right - ox) // z):
            for gy in ((rect.top - oy) // z, (rect.bottom - oy) // z):
                gx_ = game.wrap(gx)
                if gx_ is not None:
                    tiles.add((gx_ // v, gy // v))
        w, size = game.cfg.world_voxels_x, max(12, 2 * z)
        spot = lambda gx, gy: pygame.Rect(
            ox + (game.x + (gx - game.x + w // 2) % w - w // 2 if game.cfg.wrap_x else gx) * z + z // 2 - size // 2,
            oy + gy * z + z // 2 - size // 2, size, size)
        for gx, gy in game.entrances_in(tiles):
            box = spot(gx, gy)
            gate = art.sprite("thing/stair_down", box.w) if self.retro and not art.INK else None
            if gate is not None:
                screen.blit(gate, box)
            else:
                draw_stair(screen, box, True)
        for tx, ty in tiles:
            stone = game.stones.in_tile(tx, ty) if 0 <= ty < game.cfg.height else None
            if stone is not None:
                draw_waystone(screen, spot(*stone.position), stone.id in game.stones.touched)
            for q in game.quests.dens((tx, ty)):
                box = spot(*game.quests.den_of(q))
                pygame.draw.circle(screen, (30, 22, 18), box.center, box.w // 2)
                pet = art.creature(q.look, box.w) if q.look else None
                if pet is not None:
                    screen.blit(pet, box)
                else:
                    draw_quest(screen, box.center, max(5, box.w // 3))

    def _draw_signs(self, screen: pygame.Surface, rect: pygame.Rect, ox: int, oy: int) -> None:
        """A letter on the roof of each inn, shop and temple in view."""
        game, z, s = self.game, self.zoom, self.game.cfg.chunk_size
        if z < 6:
            return
        if self._font is None or self._font_zoom != z:
            self._font, self._font_zoom = pygame.font.SysFont("dejavusans,arial", max(11, min(30, z * 2)), bold=True), z
        size, seen = s * z, set()
        for cy in range((rect.top - oy) // size, (rect.bottom - 1 - oy) // size + 1):
            for cx in range((rect.left - ox) // size, (rect.right - 1 - ox) // size + 1):
                for st in game.structures(cx, cy):
                    if not st.role or st.ruined or (st.site_id, st.room) in seen:
                        continue
                    seen.add((st.site_id, st.room))
                    gx = st.x
                    if game.cfg.wrap_x:
                        w = game.cfg.world_voxels_x
                        gx = game.x + (gx - game.x + w // 2) % w - w // 2
                    if self.retro:
                        board = art.sign(st.role, 18 if z < 16 else 36)
                        if board is not None and not (z < 8):
                            spot = board.get_rect(center=(ox + gx * z + st.w * z // 2, oy + st.y * z + st.h * z // 3))
                            if st.kind == "entrance":       # beside the stair, not over it
                                spot.bottom = oy + st.y * z + z // 4
                                v = game.cfg.voxels_per_tile
                                stone = game.stones.in_tile(st.x // v, st.y // v)
                                if stone is not None and -2 < stone.position[0] - st.x < st.w + 1 and -4 < stone.position[1] - st.y < 1:
                                    spot.top = oy + (st.y + st.h) * z - z // 4      # a waystone stands there: below the stair
                            screen.blit(board, spot)
                            continue
                    mark = self._font.render(ROLE_SIGN.get(st.role, "?"), True, (250, 244, 226))
                    screen.blit(mark, mark.get_rect(center=(ox + gx * z + st.w * z // 2, oy + st.y * z + st.h * z // 2)))

    def voxel_at(self, pos: tuple[int, int]) -> tuple[int, int]:
        return (pos[0] - self._origin[0]) // self.zoom, (pos[1] - self._origin[1]) // self.zoom

    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        game, z, s = self.game, self.zoom, self.game.cfg.chunk_size
        if self._revision != game.revision:
            self._scaled.clear()
            self._revision = game.revision
        ox = rect.centerx - z // 2 - game.x * z          # screen position of voxel column (0, 0)
        oy = rect.centery - z // 2 - game.y * z
        self._origin = (ox, oy)
        clip = screen.get_clip()
        screen.set_clip(rect)
        screen.fill(C.VOID, rect)
        size = s * z
        for cy in range((rect.top - oy) // size, (rect.bottom - 1 - oy) // size + 1):
            for cx in range((rect.left - ox) // size, (rect.right - 1 - ox) // size + 1):
                surf = self._painted_chunk(cx, cy) if self.retro else self._chunk_surface(cx, cy)
                if surf is not None:
                    screen.blit(surf, (ox + cx * size, oy + cy * size))
        self._draw_signs(screen, rect, ox, oy)
        if not self.retro:
            self._draw_entrances(screen, rect, ox, oy)
        upright = self._plants_in_view(rect, ox, oy) if self.retro else []
        self._foes = []
        if game.cursor is not None:
            cx_, cy_ = game.cursor
            # the cursor is stored wrapped; draw it at the copy nearest to the party
            w = game.cfg.world_voxels_x
            if game.cfg.wrap_x:
                cx_ = game.x + (cx_ - game.x + w // 2) % w - w // 2
            pygame.draw.rect(screen, C.EDGE if art.INK else (250, 240, 200), (ox + cx_ * z, oy + cy_ * z, z, z), max(1, z // 8))
        side = game.cfg.embark_size * s
        x_lo, x_hi = (rect.left - ox) // z, (rect.right - 1 - ox) // z
        y_lo, y_hi = (rect.top - oy) // z, (rect.bottom - 1 - oy) // z
        w = game.cfg.world_voxels_x
        for cell_y in range(y_lo // side, y_hi // side + 1):
            for cell_x in range(x_lo // side, x_hi // side + 1):
                for (gx, gy), c in game.creatures_in_cell((cell_x, cell_y)).items():
                    if game.cfg.wrap_x:
                        gx = game.x + (gx - game.x + w // 2) % w - w // 2
                    if x_lo <= gx <= x_hi and y_lo <= gy <= y_hi:
                        if self.retro:
                            upright.append((gy + 0.5, gx, c, 1))
                        else:
                            self._draw_creature(screen, c, ox + gx * z + z // 2, oy + gy * z + z // 2)
        if self.retro:                                    # from the back to the front, the party among them
            for gy, gx, what, order in sorted(upright, key=lambda q: (q[0], q[1], q[3])):
                self._stand(screen, what, ox + gx * z + z // 2, oy + int(gy) * z + z)
            self._draw_entrances(screen, rect, ox, oy)    # never hidden by a tree
        dark = int((1.0 - game.clock.light) * 190)             # dusk and night dim the land, not the party marker
        if dark > 0:
            if self.retro:
                screen.blit(art.night(rect.size, dark, max(110, 9 * z) * light.reach(game.rpg) // 4 if game.rpg.lit else 1), rect.topleft)
            else:
                shade = pygame.Surface(rect.size, pygame.SRCALPHA)
                shade.fill((8, 10, 30, dark))
                screen.blit(shade, rect.topleft)
        centre = (rect.centerx - z // 2 + z // 2, rect.centery - z // 2 + z // 2)
        for foe, px, foot in self._foes if self.retro else ():       # dangers stay visible in the dark
            self._ring(screen, creature_colour(foe), px, foot)
        if self.retro and self._draw_party(screen, centre):
            screen.set_clip(clip)
            return
        r = max(3, int(z * 0.42))
        pygame.draw.circle(screen, (20, 16, 12), centre, r + 2)
        pygame.draw.circle(screen, (244, 200, 72), centre, r)
        pygame.draw.circle(screen, (150, 40, 30), centre, max(1, r // 2))
        screen.set_clip(clip)


    @property
    def sprite_size(self) -> int:
        """Figures are two columns wide, so that they can be recognised."""
        return max(16, 2 * self.zoom)

    def _plants_in_view(self, rect: pygame.Rect, ox: int, oy: int) -> list:
        """(row, column, plant, order) of all plants on the screen; none grows through a roof."""
        game, z, s = self.game, self.zoom, self.game.cfg.chunk_size
        if z < 8:
            return []
        out, size = [], s * z
        x_lo, x_hi = (rect.left - ox) // z - 1, (rect.right - ox) // z + 1
        y_lo, y_hi = (rect.top - oy) // z - 1, (rect.bottom - oy) // z + 2
        for cy in range(y_lo // s, y_hi // s + 1):
            for cx in range(x_lo // s, x_hi // s + 1):
                if not rect.colliderect((ox + cx * size, oy + cy * size, size, size)):
                    continue
                g = game.ground(cx, cy)
                if g is None:
                    continue
                roofed = built_on(game, cx, cy)
                for (lx, ly), p in g.plants.items():
                    gx, gy = cx * s + lx, cy * s + ly
                    if roofed[lx, ly]:
                        continue
                    if x_lo <= gx <= x_hi and y_lo <= gy <= y_hi and not g.water[lx, ly] and (game.wrap(gx), gy) not in game.gathered:
                        out.append((gy, gx, p, 0))
        return out

    def _stand(self, screen: pygame.Surface, what, px: int, foot: int) -> None:
        """A plant or creature with its feet in the middle of the lower edge of its square."""
        n = self.sprite_size
        if hasattr(what, "level"):
            image = art.creature(what.species, n, bool(what.x & 1), what.aspect)
            if image is None:
                self._draw_creature(screen, what, px, foot - self.zoom // 2)
                return
            if what.kind != "animal":                     # those who may attack stand in a ring with the colour of their level
                self._ring(screen, creature_colour(what), px, foot)
                self._foes.append((what, px, foot))
        else:
            tall = what.kind in ("tree", "fungus_tree")
            image = art.plant(what, n + n // 4 if tall else n * 3 // 4)
            if tall and image is not None:
                shade = art.shadow(n * 3 // 4)
                screen.blit(shade, shade.get_rect(center=(px, foot - n // 12)))
                if self._in_the_way(what):
                    image = art.faded(image)
        if image is not None:
            screen.blit(image, (px - image.get_width() // 2, foot - image.get_height() + image.get_height() // 10))

    def _ring(self, screen: pygame.Surface, colour: tuple, px: int, foot: int) -> None:
        n = self.sprite_size
        if art.INK:
            ink.ring(screen, colour, pygame.Rect(px - n * 0.42, foot - n * 0.22, n * 0.84, n * 0.30), max(1, n // 24))
            return
        pygame.draw.ellipse(screen, colour, (px - n * 0.42, foot - n * 0.26, n * 0.84, n * 0.3), max(1, n // 20))

    def _in_the_way(self, tree) -> bool:
        """Whether a tree would hide the party, or the front of a house or a way down north of it."""
        game, s = self.game, self.game.cfg.chunk_size
        if game.x - 1 <= tree.x <= game.x + 1 and game.y < tree.y <= game.y + 2:
            return True
        for dy in (1, 2):
            cx, lx = tree.x // s, tree.x % s
            cy, ly = (tree.y - dy) // s, (tree.y - dy) % s
            if built_on(game, cx, cy)[lx, ly]:
                return True
        v = game.cfg.voxels_per_tile
        return any(abs(gx - tree.x) <= 2 and 0 <= tree.y - gy <= 2 for gx, gy in game.entrances_in({(tree.x // v, tree.y // v)}))

    def _draw_party(self, screen: pygame.Surface, centre: tuple[int, int]) -> bool:
        """The leader stands for the party, in a golden ring."""
        lead = next((c for c in [self.game.character, *self.game.party] if c is not None and c.alive and c.look), None)
        n = max(24, self.sprite_size)
        image = art.figure(lead.look, n) if lead is not None else None
        if image is None:
            return False
        foot = centre[1] + self.zoom // 2
        ring = pygame.Rect(centre[0] - n * 0.42, foot - n * 0.2, n * 0.84, n * 0.32)
        if art.INK:
            ink.ring(screen, C.PARTY, ring, max(2, n // 16))
        else:
            pygame.draw.ellipse(screen, (24, 16, 8), ring.inflate(2, 2), max(3, n // 12 + 2))
            pygame.draw.ellipse(screen, C.PARTY, ring, max(2, n // 16))
        at = (centre[0] - n // 2, foot - n + n // 16)
        rim = art.outline(image)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            screen.blit(rim, (at[0] + dx, at[1] + dy))
        screen.blit(image, at)
        draw_pointer(screen, centre[0], at[1] - 3)
        return True

    def _draw_creature(self, screen: pygame.Surface, c, px: int, py: int) -> None:
        """Animals are round, everything else is a diamond; the colour tells the level."""
        z = self.zoom
        colour = creature_colour(c)
        r = max(2, int(z * 0.36))
        if c.kind == "animal":
            pygame.draw.circle(screen, (20, 16, 12), (px, py), r + 1)
            pygame.draw.circle(screen, colour, (px, py), r)
        else:
            r += 1
            pygame.draw.polygon(screen, (20, 16, 12), [(px, py - r - 2), (px + r + 2, py), (px, py + r + 2), (px - r - 2, py)])
            pygame.draw.polygon(screen, colour, [(px, py - r), (px + r, py), (px, py + r), (px - r, py)])


def draw_pointer(screen: pygame.Surface, x: int, y: int) -> None:
    """A golden arrow over the head of the party's leader, as large at every zoom."""
    pygame.draw.polygon(screen, C.EDGE, [(x - 9, y - 12), (x + 9, y - 12), (x, y + 2)])
    pygame.draw.polygon(screen, C.REWARD, [(x - 6, y - 10), (x + 6, y - 10), (x, y - 1)])


def built_on(game: Game, cx: int, cy: int) -> np.ndarray:
    """[x, y] of a chunk: whether a house or a wall stands on the column."""
    s, cfg = game.cfg.chunk_size, game.cfg
    structures = game.structures(cx, cy)
    key = (cx % cfg.region_width if cfg.wrap_x else cx, cy)
    kept = _BUILT.get(key)
    if kept is not None and kept[0] is structures:
        return kept[1]
    out = np.zeros((s, s), bool)
    for st in structures:
        if st.kind in ("building", "wall", "entrance"):
            x = st.x - key[0] * s
            if cfg.wrap_x and x > s:
                x -= cfg.world_voxels_x
            y = st.y - cy * s
            out[max(0, x):max(0, x + st.w), max(0, y):max(0, y + st.h)] = True
    if len(_BUILT) > 200:
        _BUILT.clear()
    _BUILT[key] = structures, out
    return out


_BUILT: dict[tuple[int, int], tuple[list, np.ndarray]] = {}


_HOME_ROOFS = ((158, 80, 56), (124, 86, 60), (132, 62, 56), (184, 152, 90), (116, 122, 80))       # tile, wood, dark tile, thatch, turf
QUARTER_ROOFS = {"low": (112, 104, 98), "fair": (150, 112, 128)}      # of the half peoples: weathered boards, or their own dyed tiles


def roof_of(game: Game, st) -> tuple[int, int, int]:
    """The colour of a roof: that of the service in the house, else that of the people who built the place.
    The quarter of the half peoples has one of its own, market and all."""
    if st.quarter and not st.ruined:
        return QUARTER_ROOFS[game.world.sites[st.site_id].quarter]
    role = st.role.split("_")[0]
    if role in ROLE_COLOUR:
        return ROLE_COLOUR[role]
    race = game.world.sites[st.site_id].race or ""
    return _HOME_ROOFS[sum(map(ord, race)) % len(_HOME_ROOFS)]


def laid_on(game: Game, cx: int, cy: int) -> tuple:
    """Snow on glaciers and cold land, loose stones in rocky deserts, pools in wetlands; see ``art.cover``. The ground
    itself knows only its material."""
    s, v, f = game.cfg.chunk_size, game.cfg.voxels_per_tile, game.world.fields
    tx, ty = (cx * s + s // 2) // v, (cy * s + s // 2) // v
    biome, cold = Biome(int(f["biome"][ty, tx])), float(f["temperature"][ty, tx])
    if biome == Biome.GLACIER:
        return ((art.SNOW, 0.96),)
    if cold < 0 and biome not in (Biome.LAKE, Biome.OCEAN_ARCTIC, Biome.OCEAN_TEMPERATE):
        return ((art.SNOW, round(min(0.85, 0.15 - cold * 0.05), 1)),)
    if biome in (Biome.MARSH, Biome.SWAMP, Biome.MANGROVE):
        return (art.MIRE, 1.0), (art.POOL, 0.15)
    return ((art.STONES, 0.4),) if biome == Biome.DESERT_ROCK else ()


def creature_colour(c) -> tuple[int, int, int]:
    if c.level <= 2:
        return (214, 200, 168) if c.kind == "animal" else C.KEEN[0]
    if c.level <= 4:
        return C.KEEN[0]
    return C.KEEN[1] if c.level <= 8 else C.KEEN[2]


def draw_waystone(screen: pygame.Surface, box: pygame.Rect, awake: bool) -> None:
    """A standing stone with a rune, which glows once the party has touched it."""
    if art.INK:
        ink.stone(screen, box, awake)
        return
    w, h = max(6, int(box.w * 0.55)), int(box.h * 1.25)
    x, y = box.centerx - w // 2, box.bottom - h
    shape = [(x, box.bottom), (x + w // 6, y + h // 5), (x + w // 2, y), (x + w - w // 6, y + h // 5), (x + w, box.bottom)]
    pygame.draw.polygon(screen, (150, 150, 158), shape)
    pygame.draw.polygon(screen, (24, 22, 26), shape, max(1, box.w // 16))
    rune = (110, 224, 255) if awake else (78, 82, 96)
    c, r = (x + w // 2, y + h * 6 // 11), max(2, w // 4)
    pygame.draw.polygon(screen, rune, [(c[0], c[1] - r), (c[0] + r, c[1]), (c[0], c[1] + r), (c[0] - r, c[1])])


def draw_star(screen: pygame.Surface, c: tuple[int, int], r: int, colour) -> None:
    pts = [(c[0] + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5), c[1] - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5))
           for k in range(10)]
    pygame.draw.polygon(screen, colour, pts)
    pygame.draw.polygon(screen, (24, 18, 10), pts, max(1, r // 6))


def draw_quest(screen: pygame.Surface, c: tuple[int, int], r: int, done: bool = False) -> None:
    """An exclamation mark where a quest leads; golden where a reward waits."""
    colour = C.REWARD if done else C.QUEST
    for grow, tone in ((2, C.EDGE), (0, colour)):
        w = max(2, r // 3) + grow
        pygame.draw.rect(screen, tone, (c[0] - w, c[1] - r - grow, 2 * w, int(r * 1.25) + 2 * grow), border_radius=w)
        pygame.draw.circle(screen, tone, (c[0], c[1] + int(r * 0.8)), w)


def _draw_tower(screen: pygame.Surface, c: tuple[int, int], r: int, colour) -> None:
    """A battlement: the sign of a stronghold on the world map."""
    x, y, side = c[0] - r, c[1] - r, 2 * r + 1
    third = max(1, side // 5)
    pygame.draw.rect(screen, (20, 16, 12), (x - 1, y - 1, side + 2, side + 2))
    pygame.draw.rect(screen, colour, (x, y + third, side, side - third))
    for left in (x, x + (side - third) // 2, x + side - third):
        pygame.draw.rect(screen, colour, (left, y, third, third))


class WorldMap:
    """The planet, one square per world tile: all of it, or a part that ``change_zoom`` enlarges and ``pan`` moves."""

    ZOOMS = (8, 14, 22, 36)               # pixels per tile when enlarged; the first view shows the whole planet
    LEGIBLE = 7                         # pixels per tile below which a part is shown at first, and marks make room for each other
    PAINT_UP_TO = 140                   # tiles per side of the largest planet that is painted; beyond that it takes too much memory

    def __init__(self, game: Game, retro: bool = False):
        self.game = game
        self.retro = retro
        self._tiles: dict[bool, pygame.Surface] = {}      # the painted planet, with and without the danger zones
        f = game.world.fields
        rgb = np.zeros(f["biome"].shape + (3,), np.uint8)
        for b, colour in _BIOME_COLOUR.items():
            rgb[f["biome"] == int(b)] = brush.pale(colour, 0.6, 0.62) if art.INK else colour
        rgb[(f["water"] == 3) & ~f["ocean"]] = (150, 180, 212) if art.INK else (70, 130, 200)
        if art.INK:                                       # the sea stays paper
            rgb[f["ocean"]] = (232, 240, 247)
        land = np.where(f["ocean"], 0.0, f["elevation"] / 250.0)
        rgb = _shade(rgb, land, 0.06)
        surface = lambda a: pygame.surfarray.make_surface(np.ascontiguousarray(a.transpose(1, 0, 2)))
        self._land = surface(rgb)
        grey = rgb.astype(np.float32).mean(axis=2, keepdims=True)          # the relief stays visible under the zones
        tint = np.array(C.TIERS, np.float32)[f["danger"].astype(int) - 1] * (0.72 + 0.28 * grey / max(1.0, grey.max()))
        wet = f["ocean"] | (f["water"] == 2)
        self._zones = surface(np.where(wet[:, :, None], (rgb * (1 if art.INK else 0.55)).astype(np.uint8), tint.astype(np.uint8)))
        self.danger = True                                # show the danger zones instead of the biomes
        self._scaled: pygame.Surface | None = None
        self._shown = None
        self._font, self._font_size = None, 0
        self._rect = pygame.Rect(0, 0, 1, 1)
        self.zoom: int | None = None                      # 0 = the whole planet, None = nobody has chosen yet
        self._view: tuple[float, float] | None = None     # tile in the middle of an enlarged map
        self._followed = None                             # the picked tile when the map last moved to it
        self._size = pygame.Rect(0, 0, 1, 1)              # room the map was last drawn in
        self._west, self._north, self._tile = 0.0, 0.0, 1.0     # tile coordinates of the upper left corner, pixels per tile

    # ------------------------------------------------------------- view ----
    def _steps(self, rect: pygame.Rect) -> list[float]:
        """Pixels per tile at every zoom."""
        H, W = self.game.world.shape
        fit = min(rect.w / W, rect.h / H)
        return [fit] + [z for z in self.ZOOMS if z >= 1.3 * fit]

    def _level(self, rect: pygame.Rect) -> int:
        steps = self._steps(rect)
        if self.zoom is None:
            return 1 if steps[0] < self.LEGIBLE and not self.game.choosing and len(steps) > 1 else 0
        return max(0, min(self.zoom, len(steps) - 1))

    def change_zoom(self, step: int) -> None:
        self.zoom = max(0, min(self._level(self._size) + step, len(self._steps(self._size)) - 1))
        self._view = None                                 # around the picked tile, or the party

    def pan(self, right: int, down: int) -> None:
        """Move an enlarged map by a quarter of the window."""
        if self._level(self._size) and self._view is not None:
            self._view = (self._view[0] + right * self._size.w / self._tile / 4, self._view[1] + down * self._size.h / self._tile / 4)

    def _aim(self, rect: pygame.Rect) -> None:
        """Work out which part of the planet ``rect`` shows."""
        game = self.game
        H, W = game.world.shape
        level = self._level(rect)
        self._size = pygame.Rect(rect)
        if level == 0:
            self._rect = self._fit(rect)
            self._west, self._north, self._tile = 0.0, 0.0, self._rect.w / W
            return
        self._tile = t = float(self._steps(rect)[level])
        w, h = min(rect.w, int(W * t)), min(rect.h, int(H * t))
        self._rect = r = pygame.Rect(rect.x + (rect.w - w) // 2, rect.y + (rect.h - h) // 2, w, h)
        cols, rows = r.w / t, r.h / t
        target = game.world_cursor or game.tile_xy
        if self._view is None or target != self._followed:
            seen = False
            if self._view is not None:                    # a tile in sight can be picked without the map jumping
                dx = (target[0] - self._west) % W if game.cfg.wrap_x else target[0] - self._west
                seen = 0 <= dx <= cols - 1 and 0 <= target[1] - self._north <= rows - 1
            if not seen:
                self._view = target[0] + 0.5, target[1] + 0.5
            self._followed = target
        x, y = self._view
        y = max(rows / 2, min(H - rows / 2, y))
        x = x % W if game.cfg.wrap_x and cols < W else max(cols / 2, min(W - cols / 2, x))
        self._view = x, y
        self._west, self._north = round((x - cols / 2) * t) / t, round((y - rows / 2) * t) / t      # whole pixels
        if game.cfg.wrap_x and cols < W:
            self._west %= W

    def centre(self, tx: float, ty: float) -> tuple[int, int]:
        """Middle of a tile on the screen; it can lie outside the window."""
        W, t = self.game.world.shape[1], self._tile
        dx = tx - self._west
        if self.game.cfg.wrap_x and self._rect.w < int(W * t):
            dx %= W
            if dx > W - 1:                                # its right part peeps in at the left edge
                dx -= W
        return int(self._rect.x + (dx + 0.5) * t), int(self._rect.y + (ty - self._north + 0.5) * t)

    def _part(self, source: pygame.Surface) -> pygame.Surface:
        """The visible part of a picture of the planet, enlarged, cut to whole tiles at its upper left."""
        H, W = self.game.world.shape
        n, t, r = source.get_width() // W, int(self._tile), self._rect
        x0, y0 = int(self._west + 1e-6), int(self._north + 1e-6)
        cols, rows = r.w // t + 2, min(H - y0, r.h // t + 2)
        cut = pygame.Surface((cols * n, rows * n))
        for shift in (0, W):                              # the planet goes on at its other edge
            cut.blit(source, ((shift - x0) * n, -y0 * n))
        return (pygame.transform.smoothscale if n > t else pygame.transform.scale)(cut, (cols * t, rows * t))

    def _fit(self, rect: pygame.Rect) -> pygame.Rect:
        H, W = self.game.world.shape
        scale = min(rect.w / W, rect.h / H)
        w, h = max(1, int(W * scale)), max(1, int(H * scale))
        return pygame.Rect(rect.x + (rect.w - w) // 2, rect.y + (rect.h - h) // 2, w, h)

    def _painted(self) -> pygame.Surface:
        if not self._tiles:
            self._tiles[False] = ink.world_scroll(self.game.world) if art.INK else scenery.world_tiles(self.game.world, _BIOME_COLOUR)
        if self.danger and True not in self._tiles and art.INK:
            self._tiles[True] = ink.zones(self._tiles[False], self.game.world.fields["danger"], self.game.world.fields["ocean"] | (self.game.world.fields["water"] == 2))
        if self.danger and True not in self._tiles:
            f, n = self.game.world.fields, scenery.WORLD_TILE
            rgb = pygame.surfarray.array3d(self._tiles[False]).astype(np.float32)
            grey = np.repeat(rgb.mean(axis=2, keepdims=True), 3, 2) / 128
            up = lambda a: np.repeat(np.repeat(a.transpose(1, 0, 2) if a.ndim == 3 else a.T, n, 0), n, 1)
            tint = up(np.array(C.TIERS, np.float32)[f["danger"].astype(int) - 1]) * (0.5 + 0.5 * np.minimum(grey, 1.15))
            wet = up(f["ocean"] | (f["water"] == 2))
            self._tiles[True] = pygame.surfarray.make_surface(np.clip(np.where(wet[..., None], rgb * 0.55, tint), 0, 255).astype(np.uint8))
        return self._tiles[self.danger]

    def tile_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        r = self._rect
        if not r.collidepoint(pos):
            return None
        H, W = self.game.world.shape
        if self._level(self._size) == 0:
            return min(W - 1, (pos[0] - r.x) * W // r.w), min(H - 1, (pos[1] - r.y) * H // r.h)
        tx, ty = int(self._west + (pos[0] - r.x) / self._tile), int(self._north + (pos[1] - r.y) / self._tile)
        return tx % W if self.game.cfg.wrap_x else min(W - 1, tx), min(H - 1, ty)

    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        game = self.game
        H, W = game.world.shape
        self._aim(rect)
        r, tw = self._rect, self._tile
        th = tw if self._level(rect) else r.h / H
        icons = self.retro and tw >= self.LEGIBLE         # on a huge world the pictures would be too small
        painted = icons and max(W, H) <= self.PAINT_UP_TO
        shown = (r.size, self.danger, painted, self._west, self._north, tw)
        whole = self._level(rect) == 0
        if self._scaled is None or self._shown != shown:
            source = self._painted() if painted else self._zones if self.danger else self._land
            self._scaled = self._part(source) if not whole else \
                (pygame.transform.smoothscale if painted else pygame.transform.scale)(source, r.size)
            self._shown = shown
        screen.fill(C.VOID, rect)
        before = screen.get_clip()
        screen.set_clip(r.clip(before) if whole else r)
        off = (0, 0) if whole else (round((self._west + 1e-6) % 1 * tw), round((self._north + 1e-6) % 1 * tw))
        screen.blit(self._scaled, (r.x - off[0], r.y - off[1]))
        if whole:                                         # marks at the edge may stick out
            screen.set_clip(before)
        self._marks(screen, r, tw, th, icons)
        screen.set_clip(before)

    def _marks(self, screen: pygame.Surface, r: pygame.Rect, tw: float, th: float, painted: bool) -> None:
        """Everything that is drawn on the land."""
        game, centre, crowded = self.game, self.centre, tw < self.LEGIBLE / 2
        near = r.inflate(4 * int(tw + 8), 4 * int(tw + 8))
        dot = max(2, int(tw * 0.45))
        for s in sorted(game.world.sites, key=lambda s: _RANK_DOT.get(getattr(s, "rank", ""), 0.7)):
            if crowded and (s.ruined is not None or getattr(s, "rank", "") != "city" or game.choosing):
                continue                                  # a planet of a few hundred pixels: the cities are enough
            if not near.collidepoint(centre(s.x, s.y)):
                continue
            if self.danger and s.ruined is None and s.kind in ("farm", "mine", "lair"):
                continue                                  # the hearts are drawn below, the farms would only hide the zones
            c = centre(s.x, s.y)
            if painted and (tw >= 12 or s.kind not in ("farm", "mine")):
                icon = (ink.site_mark if art.INK else scenery.site_icon)(
                    s.kind, getattr(s, "rank", ""), s.ruined is not None and s.kind != "precursor_vault",
                                         max(10, int(tw * (0.95 if s.kind not in ("farm", "mine", "lair") else 0.75))))
                screen.blit(icon, icon.get_rect(center=c))
                continue
            colour = _SITE_COLOUR.get(s.kind, (240, 240, 240)) if s.ruined is None or s.kind == "precursor_vault" \
                else _SITE_COLOUR["ruin"]
            size = max(2, round(dot * _RANK_DOT.get(getattr(s, "rank", ""), 0.7)))
            if s.kind in ("farm", "mine") and s.ruined is None:           # small square marks, so the map stays readable
                pygame.draw.rect(screen, (20, 16, 12), (c[0] - size, c[1] - size, 2 * size + 1, 2 * size + 1))
                pygame.draw.rect(screen, colour, (c[0] - size + 1, c[1] - size + 1, 2 * size - 1, 2 * size - 1))
                continue
            if s.kind == "stronghold":
                _draw_tower(screen, c, max(4, int(tw * 0.42)), colour)
                continue
            pygame.draw.circle(screen, (20, 16, 12), c, size + 1)
            pygame.draw.circle(screen, colour, c, size)
        if self.danger:
            self._draw_hearts(screen, centre, tw)
        if game.choosing:
            for tx, ty in self._apart(game.world.starts, 11) if crowded else game.world.starts:
                draw_star(screen, centre(tx, ty), max(6, int(tw * 0.62)), C.REWARD)
        for stone in game.stones.known if not game.choosing else ():
            c, s = centre(*stone.tile), max(3, int(tw * 0.3))         # up in the corner, so the settlement shows
            c = (c[0] + int(tw * 0.3), c[1] - int(th * 0.3))
            pygame.draw.polygon(screen, (16, 24, 34), [(c[0], c[1] - s - 2), (c[0] + s + 2, c[1]), (c[0], c[1] + s + 2), (c[0] - s - 2, c[1])])
            pygame.draw.polygon(screen, (104, 160, 208) if art.INK else (110, 224, 255), [(c[0], c[1] - s), (c[0] + s, c[1]), (c[0], c[1] + s), (c[0] - s, c[1])])
        for q in game.quests.open:
            ready = game.quests.ready(q, game.rpg)
            tile = (game.world.sites[q.payer].x, game.world.sites[q.payer].y) if ready else q.tile
            draw_quest(screen, centre(*tile), max(6, int(tw * 0.5)), ready)
        if game.world_cursor is not None:
            tx, ty = game.world_cursor
            c, w, h = centre(tx, ty), max(int(tw), 6), max(int(th), 6)
            pygame.draw.rect(screen, C.EDGE if art.INK else (250, 240, 200), (c[0] - w // 2 - 1, c[1] - h // 2 - 1, w + 3, h + 3), 2)
        if game.choosing:                                 # nobody is anywhere yet
            return
        c = centre(*game.tile_xy)
        pygame.draw.circle(screen, (20, 16, 12), c, dot + 4, 2)
        pygame.draw.circle(screen, C.PARTY, c, dot + 3, 2)
        if art.INK:                                       # a ring alone would drown among the seals
            pygame.draw.circle(screen, C.EDGE, c, dot + 6, 2)
            draw_pointer(screen, c[0], c[1] - dot - 7)

    def _apart(self, tiles, gap: int) -> list:
        """Of the tiles, the first ones first, those whose marks keep so many pixels from each other."""
        kept, spots = [], []
        for t in tiles:
            x, y = self.centre(t[0], t[1])
            if all(abs(x - a) >= gap or abs(y - b) >= gap for a, b in spots):
                kept.append(t)
                spots.append((x, y))
        return kept

    def _draw_hearts(self, screen: pygame.Surface, centre, tw: float) -> None:
        """The peaks of danger with their tier; each has a dungeon of full depth."""
        size = int(max(10, min(20, tw * 0.85)))
        if self._font is None or self._font_size != size:
            self._font, self._font_size = pygame.font.SysFont("dejavusans,arial", size, bold=True), size
        hearts = self.game.world.hearts
        if tw < 9:                                        # a large world: only the great ones fit, and of those the greatest
            hearts = [h for h in hearts if h[2] >= 7 and self._rect.collidepoint(centre(h[0], h[1]))]
            hearts = self._apart(sorted(hearts, key=lambda h: (-h[2], h[0], h[1])), 3 * size) if tw < self.LEGIBLE else hearts
        for x, y, tier in hearts:
            c, r = centre(x, y), max(6, int(size * 0.72))
            pygame.draw.polygon(screen, (250, 240, 214), [(c[0], c[1] - r - 2), (c[0] + r + 2, c[1]), (c[0], c[1] + r + 2), (c[0] - r - 2, c[1])])
            pygame.draw.polygon(screen, (24, 14, 20), [(c[0], c[1] - r), (c[0] + r, c[1]), (c[0], c[1] + r), (c[0] - r, c[1])])
            mark = self._font.render(str(tier), True, (250, 240, 214))
            screen.blit(mark, mark.get_rect(center=c))


# ------------------------------------------------------------- combat ----
_FAMILY = {"animal": "beast", "giant": "beast", "monster": "beast", "animal_person": "person", "humanoid": "person",
           "outlaw": "person", "undead": "undead", "demon": "demon", "slime": "slime", "construct": "construct",
           "elemental": "elemental", "dragon": "dragon"}
_INK = (18, 14, 12)


def species_colour(species: str, kind: str) -> tuple[int, int, int]:
    """A steady colour per species, in a range that suits its kind."""
    h = sum((i + 1) * ord(ch) for i, ch in enumerate(species))
    base = {"undead": (196, 200, 186), "slime": (96, 190, 110), "construct": (150, 150, 162), "elemental": (236, 150, 60),
            "demon": (176, 52, 52), "dragon": (70, 140, 96)}.get(kind, (150, 112, 76))
    return tuple(max(30, min(245, v + (h >> (4 * k)) % 61 - 30)) for k, v in enumerate(base))


def draw_figure(screen: pygame.Surface, kind: str, colour, cx: int, base: int, h: int, flying: bool = False) -> None:
    """A plain silhouette built from a few shapes, standing on ``base`` and ``h`` pixels tall."""
    family = _FAMILY.get(kind, "beast")
    dark = tuple(int(v * 0.6) for v in colour)
    o = max(2, h // 28)                                   # outline width
    if flying:
        base -= h // 3
        wing = [(cx, base - h * 0.55), (cx - h * 0.75, base - h * 0.95), (cx - h * 0.45, base - h * 0.45)]
        for side in (1, -1):
            pts = [(cx + (x - cx) * side, y) for x, y in wing]
            pygame.draw.polygon(screen, dark, pts)
            pygame.draw.polygon(screen, _INK, pts, o)

    def ellipse(x, y, w, hh, c=colour):
        r = pygame.Rect(int(cx + x - w / 2), int(base - y - hh / 2), int(w), int(hh))
        pygame.draw.ellipse(screen, c, r)
        pygame.draw.ellipse(screen, _INK, r, o)

    def box(x, y, w, hh, c=colour):
        r = pygame.Rect(int(cx + x - w / 2), int(base - y - hh / 2), int(w), int(hh))
        pygame.draw.rect(screen, c, r, border_radius=o)
        pygame.draw.rect(screen, _INK, r, o, border_radius=o)

    def eyes(x, y, gap, c=(250, 236, 150)):
        for s in (-1, 1):
            pygame.draw.circle(screen, _INK, (int(cx + x + s * gap), int(base - y)), max(2, h // 22))
            pygame.draw.circle(screen, c, (int(cx + x + s * gap), int(base - y)), max(1, h // 40))

    if family == "slime":
        ellipse(0, h * 0.22, h * 0.95, h * 0.44)
        ellipse(-h * 0.05, h * 0.42, h * 0.55, h * 0.36)
        eyes(-h * 0.05, h * 0.45, h * 0.1)
    elif family == "construct":
        for s in (-1, 1):
            box(s * h * 0.15, h * 0.14, h * 0.16, h * 0.28, dark)
            box(s * h * 0.36, h * 0.5, h * 0.14, h * 0.4, dark)
        box(0, h * 0.5, h * 0.52, h * 0.46)
        box(0, h * 0.86, h * 0.3, h * 0.24)
        eyes(0, h * 0.88, h * 0.07, (120, 220, 250))
    elif family == "elemental":
        pts = [(cx - h * 0.3, base), (cx - h * 0.36, base - h * 0.4), (cx - h * 0.14, base - h * 0.62),
               (cx - h * 0.1, base - h * 0.95), (cx + h * 0.12, base - h * 0.66), (cx + h * 0.3, base - h * 0.8),
               (cx + h * 0.36, base - h * 0.3), (cx + h * 0.26, base)]
        pygame.draw.polygon(screen, colour, pts)
        pygame.draw.polygon(screen, _INK, pts, o)
        ellipse(0, h * 0.25, h * 0.3, h * 0.36, (250, 226, 130))
        eyes(0, h * 0.42, h * 0.08, (255, 255, 255))
    elif family in ("person", "undead", "demon"):
        for s in (-1, 1):
            box(s * h * 0.1, h * 0.2, h * 0.14, h * 0.4, dark)
            box(s * h * 0.27, h * 0.56, h * 0.11, h * 0.36, dark)
        box(0, h * 0.58, h * 0.4, h * 0.4)
        ellipse(0, h * 0.88, h * 0.28, h * 0.26)
        if family == "demon":
            for s in (-1, 1):
                pts = [(cx + s * h * 0.08, base - h * 0.98), (cx + s * h * 0.24, base - h * 1.14), (cx + s * h * 0.15, base - h * 0.93)]
                pygame.draw.polygon(screen, dark, pts)
                pygame.draw.polygon(screen, _INK, pts, o)
        eyes(0, h * 0.9, h * 0.06, (20, 20, 20) if family == "undead" else (250, 236, 150))
    else:                                                 # beast and dragon: a body on four legs, head to the left
        for x in (-0.3, -0.16, 0.16, 0.3):
            box(x * h, h * 0.15, h * 0.1, h * 0.3, dark)
        if family == "dragon":
            pts = [(cx, base - h * 0.6), (cx + h * 0.5, base - h * 1.15), (cx + h * 0.42, base - h * 0.55)]
            pygame.draw.polygon(screen, dark, pts)
            pygame.draw.polygon(screen, _INK, pts, o)
        pts = [(cx + h * 0.4, base - h * 0.5), (cx + h * 0.72, base - h * 0.62), (cx + h * 0.42, base - h * 0.36)]
        pygame.draw.polygon(screen, dark, pts)
        pygame.draw.polygon(screen, _INK, pts, o)
        ellipse(0, h * 0.46, h * 0.9, h * 0.44)
        ellipse(-h * 0.46, h * 0.68, h * 0.38, h * 0.32)
        eyes(-h * 0.5, h * 0.72, h * 0.07)


def draw_stair(screen: pygame.Surface, box: pygame.Rect, down: bool, way: tuple[int, int] = (0, 1), lit: bool = False) -> None:
    """Steps seen from above, along the ``way`` one walks onto them: down into a dark hole in the floor, or up,
    lighter from step to step and with an arrow, since the hole in the ceiling can not be seen from there. Where people live below, it is ``lit``."""
    if art.INK:
        ink.stair(screen, box, down, way, lit)
        return
    n, w, h = 5, box.w, box.h
    side = max(1, w // 10)
    screen.fill((58, 54, 52), box)
    length = h if way[1] else w
    for k in range(n):
        a, b = length * k // n, length * (k + 1) // n
        tone = (150, 112, 74, 36, 8)[k] if down else (104, 126, 148, 172, 196)[k]
        for start, stop, shade in ((a, b, tone), (a, a + max(1, length // 24), tone * (5 if down else 3) // 4 if k < n - 1 or not down else tone)):
            if way in ((0, -1), (-1, 0)):
                start, stop = length - stop, length - start
            part = (side, start, w - 2 * side, stop - start) if way[1] else (start, side, stop - start, h - 2 * side)
            if lit and down:                                # lamps burn at the foot of the stair
                glow = k / (n - 1)
                colour = tuple(int(shade * (1 - glow) + c * glow) for c in (236, 168, 84))
            else:
                colour = min(255, shade), max(0, min(255, shade - 4)), max(0, min(255, shade - 10))
            screen.fill(colour, pygame.Rect(part).move(box.topleft))
    if not down and w >= 12:                                # an arrow: this way goes up
        (dx, dy), r, (cx, cy) = way, w * 0.26, box.center
        pygame.draw.polygon(screen, (54, 40, 30), [(cx + dx * r, cy + dy * r), (cx - dx * r * 0.6 - dy * r, cy - dy * r * 0.6 + dx * r),
                                                   (cx - dx * r * 0.6 + dy * r, cy - dy * r * 0.6 - dx * r)])


class DelveView:
    """The known part of a dungeon floor from above: the whole floor, or what is around the party."""

    def __init__(self, game: Game, retro: bool = False):
        self.game = game
        self.retro = retro
        self._origin, self._tile = (0, 0), 1

    def tile_at(self, pos: tuple[int, int]) -> tuple[int, int]:
        return (pos[0] - self._origin[0]) // self._tile, (pos[1] - self._origin[1]) // self._tile

    def draw(self, screen: pygame.Surface, rect: pygame.Rect, span: int | None = None, facing: tuple[int, int] | None = None) -> None:
        """``span``: how many tiles around the party to show, None for the whole floor. ``facing``: draw the party as an
        arrow which points there."""
        v = self.game.delve.view()
        n = v["size"]
        t = self._tile = max(4, min(rect.w, rect.h) // (span or n))
        ox, oy = self._origin = rect.centerx - n * t // 2, rect.centery - n * t // 2
        if span:
            ox, oy = self._origin = tuple(c - at * t - t // 2 for c, at in zip(rect.center, v["position"]))
        clip = screen.get_clip()
        screen.set_clip(rect)
        screen.fill(C.VOID if art.INK else (8, 7, 8), rect)
        px, py = v["position"]
        if self.retro and not span:
            self._painted(screen, rect, v, t, ox, oy)
            screen.set_clip(clip)
            return
        if art.INK:
            from .crawl import look_of
            wall, floor, _ceiling, _glow = look_of(self.game.delve.dungeon.theme)
            screen.blit(ink.plan(v, t, wall[0], floor[0]), (ox, oy))
        for y, line in enumerate(() if art.INK else v["map"]):
            for x, tile in enumerate(line):
                if tile == " ":
                    continue
                box = pygame.Rect(ox + x * t, oy + y * t, t, t)
                if tile == "#":
                    screen.fill((74, 68, 64), box)
                    if not span:
                        screen.fill((96, 90, 84), (box.x, box.y, t, max(1, t // 5)))
                    continue
                lit = max(0.0, 1.0 - max(abs(x - px), abs(y - py)) / 9.0)            # the party carries a light
                floor = tuple(int(c * (0.62 + 0.38 * lit)) for c in ((158, 140, 112) if (x + y) % 2 else (150, 133, 106)))
                screen.fill(floor, box)
                if tile in "+LS":
                    door = {"+": (128, 84, 46), "L": (150, 60, 44), "S": (120, 92, 160)}[tile]
                    leaf = box.inflate(-max(2, t // 4), -max(2, t // 4))
                    screen.fill((40, 30, 22), leaf.inflate(2, 2))
                    screen.fill(door, leaf)
                    if tile == "L":
                        pygame.draw.circle(screen, (236, 206, 110), leaf.center, max(1, t // 8))
        for f in v["features"]:
            self._feature(screen, f, pygame.Rect(ox + f["x"] * t, oy + f["y"] * t, t, t))
        centre = (ox + px * t + t // 2, oy + py * t + t // 2)
        r = max(3, int(t * 0.36))
        if facing is not None:
            fx, fy = facing
            for k, colour in ((r + 4, C.EDGE), (r + 1, C.REWARD)):
                pygame.draw.polygon(screen, colour, [(centre[0] + fx * k, centre[1] + fy * k), (centre[0] - fx * k - fy * k, centre[1] - fy * k + fx * k),
                                                     (centre[0] - fx * k // 2, centre[1] - fy * k // 2), (centre[0] - fx * k + fy * k, centre[1] - fy * k - fx * k)])
            screen.set_clip(clip)
            return
        pygame.draw.circle(screen, (20, 16, 12), centre, r + 2)
        pygame.draw.circle(screen, (244, 200, 72), centre, r)
        pygame.draw.circle(screen, (150, 40, 30), centre, max(1, r // 2))
        screen.set_clip(clip)

    def _painted(self, screen: pygame.Surface, rect: pygame.Rect, v: dict, t: int, ox: int, oy: int) -> None:
        """The whole floor with the walls and the ground of its theme and pictures of what is on it."""
        from .crawl import fabric, look_of
        wall, floor, _ceiling, _glow = look_of(self.game.delve.dungeon.theme)
        px, py = v["position"]
        if art.INK:
            screen.blit(ink.plan(v, t, wall[0], floor[0]), (ox, oy))
        wall, floor = (None, None) if art.INK else (art._keep(("plan", *what, t), lambda what=what: pygame.transform.smoothscale(
            pygame.surfarray.make_surface(fabric(*what)), (4 * t, 4 * t))) for what in (wall, floor))
        at = lambda x, y: v["map"][y][x] if 0 <= y < v["size"] and 0 <= x < v["size"] else " "
        for y, line in enumerate(() if art.INK else v["map"]):
            for x, tile in enumerate(line):
                if tile == " ":
                    continue
                box = pygame.Rect(ox + x * t, oy + y * t, t, t)
                part = pygame.Rect(x % 4 * t, y % 4 * t, t, t)
                far = max(abs(x - px), abs(y - py))
                light = int(255 * (0.5 + 0.5 * max(0.0, 1.0 - far / 9.0)))
                if tile == "#":
                    face = at(x, y + 1) not in "# "           # the side of the wall that looks at the viewer
                    screen.blit(wall, box, part)
                    screen.fill((light,) * 3 if face else (light * 5 // 9,) * 3, box, special_flags=pygame.BLEND_RGB_MULT)
                    if face:
                        screen.fill((0, 0, 0), (box.x, box.bottom - max(1, t // 10), t, max(1, t // 10)))
                    continue
                screen.blit(floor, box, part)
                screen.fill((light,) * 3, box, special_flags=pygame.BLEND_RGB_MULT)
                if at(x, y - 1) == "#":
                    screen.fill((130, 130, 130), (box.x, box.y, t, max(2, t // 4)), special_flags=pygame.BLEND_RGB_MULT)
                if tile in "+LS":
                    screen.blit(art.sprite("thing/door_locked" if tile == "L" else "thing/door", t, (170, 150, 214) if tile == "S" else None), box)
        for f in v["features"]:
            name = "item/node_" + f["what"] if f["kind"] == "node" else \
                "thing/" + f["kind"] + ("_open" if f.get("open") else "_dry" if f.get("dry") else "")
            image, box = art.sprite(name, t) if "way" not in f else None, pygame.Rect(ox + f["x"] * t, oy + f["y"] * t, t, t)
            if image is not None:
                screen.blit(image, box)
            else:
                self._feature(screen, f, box)
        lead = next((c for c in [self.game.character, *self.game.party] if c is not None and c.alive and c.look), None)
        n = max(26, t * 3 // 2)
        hero = art.figure(lead.look, n) if lead is not None else None
        centre = ox + px * t + t // 2, oy + py * t + t // 2
        if hero is None:
            pygame.draw.circle(screen, (244, 200, 72), centre, max(3, t // 3))
            return
        spot = hero.get_rect(midbottom=(centre[0], centre[1] + t // 2))
        rim = art.outline(hero)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            screen.blit(rim, spot.move(dx, dy))
        screen.blit(hero, spot)
        draw_pointer(screen, centre[0], spot.y - 3)

    @staticmethod
    def _feature(screen: pygame.Surface, f: dict, box: pygame.Rect) -> None:
        t = box.w
        if f["kind"] in ("stair_up", "stair_down"):
            draw_stair(screen, box, f["kind"] == "stair_down", tuple(f.get("way", (0, 1))))
        elif art.INK:
            name = "item/node_" + f["what"] if f["kind"] == "node" else "thing/" + f["kind"] + ("_open" if f.get("open") else "_dry" if f.get("dry") else "")
            image = art.sprite(name, max(10, t))
            if image is not None:
                screen.blit(image, image.get_rect(center=box.center))
        elif f["kind"] == "portal":
            pygame.draw.ellipse(screen, (44, 26, 84), box.inflate(-max(2, t // 5), 0))
            pygame.draw.ellipse(screen, (150, 110, 240), box.inflate(-max(2, t // 5), 0), max(1, t // 8))
            pygame.draw.ellipse(screen, (214, 196, 255), box.inflate(-t // 2, -t // 3), max(1, t // 10))
        elif f["kind"] == "chest":
            body = box.inflate(-t // 4, -t // 3)
            screen.fill((30, 20, 12), body.inflate(2, 2))
            screen.fill((92, 78, 62) if f["open"] else (176, 116, 48), body)
            if f["open"]:
                screen.fill((24, 18, 14), body.inflate(-max(2, t // 5), -max(2, t // 5)))
            else:
                screen.fill((240, 208, 96), (body.centerx - 1, body.y, 3, body.h))
        elif f["kind"] == "node":                         # a vein, crystals or fungi in the floor
            colour = {"ore": (206, 142, 78), "crystal": (156, 130, 246), "fungus": (128, 206, 116)}[f["what"]]
            for dx, dy, k in ((-0.2, 0.12, 0.17), (0.2, 0.16, 0.14), (0.02, -0.16, 0.2)):
                at, size = (box.centerx + int(dx * t), box.centery + int(dy * t)), max(2, int(k * t))
                if f["what"] == "fungus":
                    pygame.draw.circle(screen, (24, 34, 20), at, size + 1)
                    pygame.draw.circle(screen, colour, at, size)
                else:
                    pts = [(at[0], at[1] - size), (at[0] + size, at[1]), (at[0], at[1] + size), (at[0] - size, at[1])]
                    pygame.draw.polygon(screen, colour, pts)
                    pygame.draw.polygon(screen, (26, 18, 14), pts, 1)
        elif f["kind"] == "fountain":
            pygame.draw.circle(screen, (120, 118, 116), box.center, max(3, int(t * 0.44)))
            pygame.draw.circle(screen, (92, 88, 84) if f["dry"] else (84, 156, 214), box.center, max(2, int(t * 0.3)))
        elif f["kind"] == "trap":
            pts = [(box.centerx, box.y + 2), (box.right - 3, box.bottom - 3), (box.x + 2, box.bottom - 3)]
            pygame.draw.polygon(screen, (206, 58, 44), pts)
            pygame.draw.polygon(screen, (30, 14, 10), pts, 1)


_PICTURE_SIZE = {"tiny": 64, "small": 80, "medium": 96, "large": 128, "huge": 176}        # pixels in the front row


class BattleView:
    """The fight seen from the party: the monster groups stand where the map was."""

    def __init__(self, game: Game, retro: bool = False):
        self.game = game
        self.retro = retro
        self.group_rects: list[tuple[pygame.Rect, int]] = []

    def draw(self, screen: pygame.Surface, rect: pygame.Rect, highlight: bool, floor: int | None = None) -> None:
        """``floor`` is the lowest y the figures may stand on (the group list covers what is below)."""
        game, battle = self.game, self.game.battle
        tx, ty = game.tile_xy
        ground = _BIOME_COLOUR.get(Biome(int(game.world.fields["biome"][ty, tx])), (110, 120, 80))
        clip = screen.get_clip()
        screen.set_clip(rect)
        horizon = rect.y + int(rect.h * (0.36 if self.retro else 0.42))
        night = game.clock.is_night
        if battle.indoors:
            night, ground = False, (128, 112, 90)
        if self.retro:
            screen.blit(self._backdrop(rect, horizon - rect.y, night), rect)
        for k in range(0 if self.retro else 8):             # sky in bands, ground darker towards the horizon
            y0 = rect.y + (horizon - rect.y) * k // 8
            sky = (20 + 3 * k, 24 + 4 * k, 48 + 6 * k) if night else (96 + 12 * k, 140 + 9 * k, 196 + 5 * k)
            if battle.indoors:                              # a wall of the dungeon instead
                sky = (34 + 3 * k, 31 + 3 * k, 32 + 2 * k)
            screen.fill(sky, (rect.x, y0, rect.w, (horizon - rect.y) // 8 + 1))
        for k in range(0 if self.retro else 8):
            y0 = horizon + (rect.bottom - horizon) * k // 8
            f = (0.45 + 0.07 * k) * (0.6 if night else 1.0)
            screen.fill(tuple(int(v * f) for v in ground), (rect.x, y0, rect.w, (rect.bottom - horizon) // 8 + 1))
        floor = rect.bottom if floor is None else floor
        self.group_rects = []
        groups = [(g.index, g) for g in battle.groups]
        n = len(groups)
        mouse = pygame.mouse.get_pos()
        for rank, (i, g) in reversed(list(enumerate(groups))):        # back ranks first, the front group last and largest
            depth = rank / max(1, n - 1) if n > 1 else 0.0
            alive = g.members
            h = int(rect.h * (0.27 - 0.13 * depth))
            h = min(h, int((rect.w * 0.8) / (len(alive) * 1.5)))       # a large pack still fits side by side
            front = floor - 22
            base = int(front - (front - horizon - rect.h * (0.02 if self.retro else 0.04)) * depth)
            step = int(h * 1.5)
            shift = int(rect.w * (0.1 if n < 3 or not self.retro else 0.17)) * (0 if n == 1 else (-1 if rank % 2 == 0 else 1))
            x0 = rect.centerx - step * (len(alive) - 1) // 2 + shift
            box = pygame.Rect(x0 - step // 2, base - int(h * 1.3), step * len(alive), int(h * 1.3) + 26)
            if highlight and box.collidepoint(mouse) and not self.retro:
                pygame.draw.rect(screen, (250, 240, 200), box.inflate(8, 8), 2, border_radius=6)
            colour = species_colour(g.species, g.kind)
            if self.retro and art.has(f"creature/{g.species}"):
                self.group_rects.append((self._pack(screen, rect, g, rank, base, shift, highlight and mouse), i))
                continue
            for k, m in enumerate(alive):
                cx = x0 + k * step
                pygame.draw.ellipse(screen, (0, 0, 0), (cx - h * 0.45, base - h * 0.06, h * 0.9, h * 0.14))
                draw_figure(screen, g.kind, colour, cx, base, h, g.flying)
                bar = pygame.Rect(cx - h // 4, base + 8, h // 2, 5)
                pygame.draw.rect(screen, _INK, bar)
                pygame.draw.rect(screen, (190, 60, 50), (bar.x, bar.y, max(1, bar.w * m.hp // max(1, m.max_hp)), bar.h))
            self.group_rects.append((box, i))
        screen.set_clip(clip)

    def _backdrop(self, rect: pygame.Rect, horizon: int, night: bool) -> pygame.Surface:
        game = self.game
        if art.INK:
            if game.battle.indoors:
                return ink.hall(rect.size, horizon, game.delve.dungeon.theme if game.delve is not None else "crypt")
            biome = Biome(int(game.world.fields["biome"][game.tile_xy[1], game.tile_xy[0]]))
            return ink.battle_ground(rect.size, horizon, _BIOME_COLOUR[biome], biome, night, game.x * 31 + game.y)
        if game.battle.indoors:
            return scenery.hall(rect.size, horizon, game.delve.dungeon.theme if game.delve is not None else "crypt")
        tx, ty = game.tile_xy
        col = game.column(game.x, game.y)
        top = int(col[0].top[col[1], col[2]]) if col is not None else 0
        biome = Biome(int(game.world.fields["biome"][ty, tx]))
        return scenery.battle_ground(rect.size, horizon, art.textures([top])[top], biome, _BIOME_COLOUR[biome], night, game.x * 31 + game.y)

    def _pack(self, screen: pygame.Surface, rect: pygame.Rect, g, rank: int, base: int, shift: int, mouse) -> pygame.Rect:
        """A monster group as pictures, larger for large creatures and smaller in the back. Returns where it stands."""
        count = len(g.members)
        full = _PICTURE_SIZE.get(g.members[0].template.size, 96) * (1.0, 0.84, 0.7, 0.6)[min(rank, 3)] * (0.86 if len(self.game.battle.groups) > 2 else 1.0)
        n = max(32, min(int(full), int((rect.w - 16) * 1.25 / count)) // 16 * 16)       # shoulders may overlap a little
        step = min(int(n * 1.12), (rect.w - 16 - n) // max(1, count - 1)) if count > 1 else n
        wide = n + step * (count - 1)
        x0 = max(rect.x + 8, min(rect.right - 8 - wide, rect.centerx + shift - wide // 2)) + n // 2
        box = pygame.Rect(x0 - n // 2, base - n, wide, n + 16)
        if mouse and box.collidepoint(mouse) and not art.INK:
            pygame.draw.rect(screen, (250, 240, 200), box.inflate(8, 8), 2, border_radius=6)
        if art.INK:
            for k in range(sum(m.hp <= 0 for m in self.game.battle.enc.monsters.groups[g.index])):      # those who have fallen
                ink.fallen(screen, x0 + (k * 0.8 - 0.4) * n * (-1) ** k * 0.7, base + n * 0.05 + k % 3 * 5, n, g.index * 17 + k)
            if mouse and box.collidepoint(mouse):
                ink.slash(screen, box)
        image = art.creature(g.species, n, aspect=g.aspect)
        hovers = g.flying and (g.kind not in ("animal", "giant") or "bat" in g.species)        # birds sit on the ground
        for k, m in enumerate(g.members):
            cx = x0 + k * step
            if hovers:
                if art.INK:
                    screen.blit(art.shadow(int(n * 0.7)), (cx - n * 0.35, base - n * 0.08))
                else:
                    pygame.draw.ellipse(screen, (16, 14, 14), (cx - n * 0.3, base - n * 0.05, n * 0.6, n * 0.1))
            screen.blit(image, (cx - n // 2, base - n + (-n // 14 if hovers else n // 8)))
            bar = pygame.Rect(cx - n // 4, base + 8, n // 2, 5)
            if art.INK:
                ink.blood(screen, cx, base, n, 1 - m.hp / max(1, m.max_hp), m.uid * 31 + k)
                pygame.draw.rect(screen, C.WELL, bar)
            pygame.draw.rect(screen, _INK, bar.inflate(2, 2), 1 if art.INK else 0)
            pygame.draw.rect(screen, C.HP if art.INK else (200, 60, 50), (bar.x, bar.y, max(1, bar.w * m.hp // max(1, m.max_hp)), bar.h))
        return box
