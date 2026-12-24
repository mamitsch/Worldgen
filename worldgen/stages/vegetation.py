"""Vegetation: how densely each world tile is overgrown and which species grow there.

Like Dwarf Fortress' vegetation field this is derived, not rolled: plant cover
follows moisture and warmth, tree cover follows the biome, and rivers carry a
green band through dry country. The species of a tile come from the flora
table, filtered by biome, temperature, alignment and arcane flux. Individual
plants are only placed when an area is generated in detail (see ``voxel.py``).
"""
from __future__ import annotations

import numpy as np

from ..core import grid_fbm, mix
from ..data import flora as F
from ..model import World, WATER_RIVER
from .biomes import Biome

# share of the ground under tree crowns (0-100) in a typical tile of each biome
_TREE_BASE = {
    Biome.GLACIER: 0, Biome.TUNDRA: 2, Biome.MOUNTAIN: 6, Biome.DESERT_SAND: 0.5, Biome.DESERT_ROCK: 1,
    Biome.BADLANDS: 2, Biome.GRASSLAND: 4, Biome.SAVANNA: 12, Biome.SHRUBLAND: 14, Biome.HILLS: 22,
    Biome.MARSH: 8, Biome.SWAMP: 60, Biome.MANGROVE: 70, Biome.FOREST_CONIFER: 78, Biome.FOREST_BROADLEAF: 82,
    Biome.TAIGA: 68, Biome.JUNGLE: 95,
}


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    f = world.fields
    land = ~f["ocean"] & (f["biome"] != int(Biome.LAKE))
    warmth = np.clip((f["temperature"] + 12) / 16.0, 0.0, 1.0)             # nothing grows on permanent ice
    patch = 0.75 + 0.5 * grid_fbm(H, W, mix(cfg.seed, "vegetation"), 12, 3, cfg.wrap_x)
    riverside = np.where(f["water"] == WATER_RIVER, 18.0, 0.0)             # gallery forest and reed belts
    veg = np.clip((f["moisture"] * 1.15 + 6 + riverside) * warmth * patch, 0, 100)
    veg[f["biome"] == int(Biome.GLACIER)] = 0
    base = np.zeros(len(Biome))
    for b, v in _TREE_BASE.items():
        base[int(b)] = v
    trees = np.clip(base[f["biome"]] * patch + riverside * 0.6 * warmth, 0, 100)
    trees = np.minimum(trees, veg * 1.2)                                   # no forest without plant cover
    f["vegetation"] = np.where(land, veg, 0.0)
    f["tree_cover"] = np.where(land, trees, 0.0)


def tile_flora(world: World, x: int, y: int) -> dict:
    """Species of one tile with their shares, split into trees and undergrowth."""
    f = world.fields
    biome = Biome(int(f["biome"][y, x])).name.lower()
    temp, flux, align = float(f["temperature"][y, x]), float(f["arcane_flux"][y, x]), int(f["alignment"][y, x])
    out: dict[str, list] = {"tree": [], "undergrowth": []}
    for s in F.FLORA:
        if biome not in s.habitats or not F.eligible(s, flux, align):
            continue
        if not (s.temp[0] <= temp <= s.temp[1]):
            continue
        weight = s.weight * (2.0 if s.alignment is not None or s.min_flux else 1.0)   # the magical flora stands out
        out["tree" if s.kind in F.TREE_KINDS else "undergrowth"].append((s.key, weight))
    for kind, items in out.items():
        total = sum(w for _, w in items) or 1.0
        out[kind] = [(k, round(w / total, 3)) for k, w in sorted(items, key=lambda t: -t[1])]
    return out
