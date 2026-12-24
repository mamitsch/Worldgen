"""Top-down drawing of the world: the ground around the party and the whole planet."""
from __future__ import annotations

import numpy as np
import pygame

from worldgen.data import materials as M
from worldgen.stages.biomes import Biome

from .game import Game

ZOOMS = (4, 6, 8, 12, 16, 24, 32)       # pixels per voxel column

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
                "ruin": (150, 60, 50), "precursor_vault": (190, 120, 240)}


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

    def __init__(self, game: Game, zoom: int = 16):
        self.game = game
        self.zoom = zoom
        self._base: dict[tuple[int, int], pygame.Surface] = {}
        self._scaled: dict[tuple[int, int, int], pygame.Surface] = {}
        self._revision = game.revision
        self._origin = (0, 0)

    def change_zoom(self, step: int) -> None:
        i = min(range(len(ZOOMS)), key=lambda k: abs(ZOOMS[k] - self.zoom))
        self.zoom = ZOOMS[max(0, min(len(ZOOMS) - 1, i + step))]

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
        screen.fill((10, 10, 14), rect)
        size = s * z
        for cy in range((rect.top - oy) // size, (rect.bottom - 1 - oy) // size + 1):
            for cx in range((rect.left - ox) // size, (rect.right - 1 - ox) // size + 1):
                surf = self._chunk_surface(cx, cy)
                if surf is not None:
                    screen.blit(surf, (ox + cx * size, oy + cy * size))
        if game.cursor is not None:
            cx_, cy_ = game.cursor
            # the cursor is stored wrapped; draw it at the copy nearest to the party
            w = game.cfg.world_voxels_x
            if game.cfg.wrap_x:
                cx_ = game.x + (cx_ - game.x + w // 2) % w - w // 2
            pygame.draw.rect(screen, (250, 240, 200), (ox + cx_ * z, oy + cy_ * z, z, z), max(1, z // 8))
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
                        self._draw_creature(screen, c, ox + gx * z + z // 2, oy + gy * z + z // 2)
        centre = (rect.centerx - z // 2 + z // 2, rect.centery - z // 2 + z // 2)
        r = max(3, int(z * 0.42))
        pygame.draw.circle(screen, (20, 16, 12), centre, r + 2)
        pygame.draw.circle(screen, (244, 200, 72), centre, r)
        pygame.draw.circle(screen, (150, 40, 30), centre, max(1, r // 2))
        screen.set_clip(clip)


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


def creature_colour(c) -> tuple[int, int, int]:
    if c.level <= 2:
        return (214, 200, 168) if c.kind == "animal" else (232, 214, 96)
    if c.level <= 4:
        return (232, 214, 96)
    return (236, 142, 54) if c.level <= 8 else (222, 58, 48)


class WorldMap:
    """The whole planet, one square per world tile."""

    def __init__(self, game: Game):
        self.game = game
        f = game.world.fields
        rgb = np.zeros(f["biome"].shape + (3,), np.uint8)
        for b, colour in _BIOME_COLOUR.items():
            rgb[f["biome"] == int(b)] = colour
        rgb[(f["water"] == 3) & ~f["ocean"]] = (70, 130, 200)
        land = np.where(f["ocean"], 0.0, f["elevation"] / 250.0)
        rgb = _shade(rgb, land, 0.06)
        self._base = pygame.surfarray.make_surface(np.ascontiguousarray(rgb.transpose(1, 0, 2)))
        self._scaled: pygame.Surface | None = None
        self._rect = pygame.Rect(0, 0, 1, 1)

    def _fit(self, rect: pygame.Rect) -> pygame.Rect:
        H, W = self.game.world.shape
        scale = min(rect.w / W, rect.h / H)
        w, h = max(1, int(W * scale)), max(1, int(H * scale))
        return pygame.Rect(rect.x + (rect.w - w) // 2, rect.y + (rect.h - h) // 2, w, h)

    def tile_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        r = self._rect
        if not r.collidepoint(pos):
            return None
        H, W = self.game.world.shape
        return min(W - 1, (pos[0] - r.x) * W // r.w), min(H - 1, (pos[1] - r.y) * H // r.h)

    def draw(self, screen: pygame.Surface, rect: pygame.Rect) -> None:
        game = self.game
        H, W = game.world.shape
        r = self._rect = self._fit(rect)
        if self._scaled is None or self._scaled.get_size() != r.size:
            self._scaled = pygame.transform.scale(self._base, r.size)
        screen.fill((10, 10, 14), rect)
        screen.blit(self._scaled, r)
        tw, th = r.w / W, r.h / H
        centre = lambda tx, ty: (int(r.x + (tx + 0.5) * tw), int(r.y + (ty + 0.5) * th))
        dot = max(2, int(tw * 0.45))
        for s in game.world.sites:
            c = centre(s.x, s.y)
            pygame.draw.circle(screen, (20, 16, 12), c, dot + 1)
            pygame.draw.circle(screen, _SITE_COLOUR.get(s.kind, (240, 240, 240)) if s.ruined is None or s.kind == "precursor_vault"
                               else _SITE_COLOUR["ruin"], c, dot)
        if game.world_cursor is not None:
            tx, ty = game.world_cursor
            pygame.draw.rect(screen, (250, 240, 200), (int(r.x + tx * tw) - 1, int(r.y + ty * th) - 1, int(tw) + 3, int(th) + 3), 2)
        c = centre(*game.tile_xy)
        pygame.draw.circle(screen, (20, 16, 12), c, dot + 4, 2)
        pygame.draw.circle(screen, (244, 200, 72), c, dot + 3, 2)
