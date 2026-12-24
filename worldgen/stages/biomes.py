"""Stage 5 - biomes and named regions.

The classification follows Dwarf Fortress: elevation decides ocean and
mountain, freezing temperatures give tundra or glacier, everything else is
looked up from rainfall and drainage, with temperature picking tropical and
boreal variants. Rainfall is first corrected for evaporation (cold air needs
less rain to stay wet) and then mapped onto DF's 0-100 scale so that DF's
thresholds line up with real ones: 10 = 250 mm (desert line), 33 = 600 mm,
66 = 1100 mm (closed forest), 100 = 2500 mm.
"""
from __future__ import annotations

from enum import IntEnum

import numpy as np

from ..core import components, py_rng
from ..model import ALIGNMENT_NAMES, Region, World, WATER_LAKE
from ..names import make_name


class Biome(IntEnum):
    OCEAN_ARCTIC = 0
    OCEAN_TEMPERATE = 1
    OCEAN_TROPICAL = 2
    LAKE = 3
    GLACIER = 4
    TUNDRA = 5
    MOUNTAIN = 6
    DESERT_SAND = 7
    DESERT_ROCK = 8
    BADLANDS = 9
    GRASSLAND = 10
    SAVANNA = 11
    SHRUBLAND = 12
    HILLS = 13
    MARSH = 14
    SWAMP = 15
    MANGROVE = 16
    FOREST_CONIFER = 17
    FOREST_BROADLEAF = 18
    TAIGA = 19
    JUNGLE = 20


CATEGORY = {
    Biome.OCEAN_ARCTIC: "ocean", Biome.OCEAN_TEMPERATE: "ocean", Biome.OCEAN_TROPICAL: "ocean", Biome.LAKE: "lake",
    Biome.GLACIER: "glacier", Biome.TUNDRA: "tundra", Biome.MOUNTAIN: "mountain",
    Biome.DESERT_SAND: "desert", Biome.DESERT_ROCK: "desert", Biome.BADLANDS: "desert",
    Biome.GRASSLAND: "grassland", Biome.SAVANNA: "grassland", Biome.SHRUBLAND: "grassland", Biome.HILLS: "hills",
    Biome.MARSH: "wetland", Biome.SWAMP: "wetland", Biome.MANGROVE: "wetland",
    Biome.FOREST_CONIFER: "forest", Biome.FOREST_BROADLEAF: "forest", Biome.TAIGA: "forest", Biome.JUNGLE: "forest",
}
CATEGORIES = sorted(set(CATEGORY.values()))
_REGION_NOUN = {"ocean": "Sea", "lake": "Waters", "glacier": "Ice", "tundra": "Barrens", "mountain": "Peaks",
                "desert": "Wastes", "grassland": "Plains", "hills": "Hills", "wetland": "Fens", "forest": "Woods"}
MOUNTAIN_LINE_M = 2000.0


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    f = world.fields
    elev, temp, drain = f["elevation"], f["temperature"], f["drainage"]
    moisture = f["rainfall"] * np.clip(1 + (15 - temp) / 40.0, 0.6, 1.6)
    rain = np.interp(moisture, [0, 250, 600, 1100, 2500], [0, 10, 33, 66, 100])
    f["moisture"] = rain
    ocean, lake = f["ocean"], f["water"] == WATER_LAKE
    frozen, tropical, boreal = temp <= -5, temp >= 21, temp < 4
    B = Biome
    conds = [
        ocean & (temp <= -2), ocean & tropical, ocean, lake,
        (elev >= MOUNTAIN_LINE_M) & frozen & (rain >= 20), elev >= MOUNTAIN_LINE_M,
        frozen & (drain >= 75), frozen,
        (rain < 10) & (drain < 33), (rain < 10) & (drain < 66), rain < 10,
        (rain < 20) & (drain < 50), (rain < 33) & (drain < 50), rain < 33,
        (rain < 66) & (drain < 33), (rain < 66) & (drain < 50), rain < 66,
        (drain < 33) & tropical & (drain < 10), drain < 33,
        boreal, tropical, drain < 66,
    ]
    picks = [
        B.OCEAN_ARCTIC, B.OCEAN_TROPICAL, B.OCEAN_TEMPERATE, B.LAKE,
        B.GLACIER, B.MOUNTAIN,
        B.GLACIER, B.TUNDRA,
        B.DESERT_SAND, B.DESERT_ROCK, B.BADLANDS,
        B.GRASSLAND, B.SAVANNA, B.HILLS,
        B.MARSH, B.SHRUBLAND, B.HILLS,
        B.MANGROVE, B.SWAMP,
        B.TAIGA, B.JUNGLE, B.FOREST_CONIFER,
    ]
    biome = np.select(conds, [int(p) for p in picks], default=int(B.FOREST_BROADLEAF)).astype(np.int8)
    f["biome"] = biome

    # --- regions: connected areas of one biome category ----------------------
    cat_index = np.array([CATEGORIES.index(CATEGORY[Biome(b)]) for b in range(len(Biome))])[biome]
    labels, comps = components(cat_index, by_value=True, wrap_x=cfg.wrap_x)
    rng = py_rng(cfg.seed, "regions")
    for rid, tiles in enumerate(comps):
        xs, ys = np.array([t[0] for t in tiles]), np.array([t[1] for t in tiles])
        cat = CATEGORIES[int(cat_index[ys[0], xs[0]])]
        align = int(np.sign(round(float(f["alignment"][ys, xs].mean()) * 1.5)))
        world.regions.append(Region(rid, f"The {make_name(rng)} {_REGION_NOUN[cat]}", cat, len(tiles),
                                    ALIGNMENT_NAMES[align], round(float(f["savagery"][ys, xs].mean()), 1),
                                    (round(float(xs.mean()), 1), round(float(ys.mean()), 1))))
    f["region"] = labels
    from . import fauna, vegetation
    vegetation.run(world)
    fauna.run(world)
