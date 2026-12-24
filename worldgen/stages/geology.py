"""Stage 6 - geology: provinces, strata columns, cavern layers.

The map is split into geological provinces (Voronoi cells). A province fixes
*which* rocks occur; each tile's column then decides *how thick* each layer is
from local tectonics: basins collect thick sediment, collision zones are
mostly metamorphic, volcanic tiles are capped with lava, and the intrusive
basement reaches down to the magma sea.
"""
from __future__ import annotations

import numpy as np

from ..core import grid_fbm, mix, py_rng, wrap_delta
from ..data import flora
from ..data import materials as M
from ..model import CavernLayer, GeoProvince, Layer, StrataColumn, World
from . import groundwater
from .biomes import Biome, CATEGORY


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    f = world.fields
    rng = py_rng(cfg.seed, "geology")

    n = max(4, (H * W) // cfg.province_area)
    seeds = [(rng.randrange(W), rng.randrange(H)) for _ in range(n)]
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    wx = xx + (grid_fbm(H, W, mix(cfg.seed, "prov_wx"), 16, 3, cfg.wrap_x) - 0.5) * 10
    wy = yy + (grid_fbm(H, W, mix(cfg.seed, "prov_wy"), 16, 3, cfg.wrap_x) - 0.5) * 10
    best = np.full((H, W), np.inf)
    province = np.zeros((H, W), dtype=np.int32)
    for i, (sx, sy) in enumerate(seeds):
        d = wrap_delta(wx - sx, W, cfg.wrap_x) ** 2 + (wy - sy) ** 2
        closer = d < best
        best = np.where(closer, d, best)
        province[closer] = i

    plates = world.plates
    for i, (sx, sy) in enumerate(seeds):
        oceanic = plates[int(f["plate"][sy, sx])].kind == "oceanic" and f["elevation"][sy, sx] < -200
        arid = f["rainfall"][sy, sx] < 400
        if oceanic:
            sed = rng.sample(M.SEDIMENTARY_OCEANIC, rng.randint(1, 2))
            ext, meta, intr = "basalt", [rng.choice(["slate", "schist"])], "gabbro"
        else:
            pool = list(M.SEDIMENTARY_CONTINENTAL)
            if arid:
                pool += ["sandstone", "sandstone", "rock_salt"]
            if f["elevation"][sy, sx] < 300:
                pool += ["limestone", "dolomite", "shale"]
            sed = []
            for _ in range(rng.randint(2, 3)):
                pick = rng.choice(pool)
                if pick not in sed:
                    sed.append(pick)
            meta_pool = [r for r in M.METAMORPHIC_ROCKS if r != "marble"]
            meta = rng.sample(meta_pool, rng.randint(1, 2))
            if any(s in ("limestone", "dolomite", "chalk") for s in sed) and rng.random() < 0.7:
                meta.append("marble")
            ext = rng.choices(M.EXTRUSIVE_ROCKS, weights=[4, 3, 2, 2, 0.5])[0]
            intr = rng.choices(M.INTRUSIVE_ROCKS, weights=[6, 2, 2])[0]
        world.provinces.append(GeoProvince(i, sx, sy, "oceanic" if oceanic else "continental", sed, ext, meta, intr))
    f["province"] = province

    # three cavern layers, as in Dwarf Fortress; the deepest borders the magma sea
    span = cfg.z_sea - cfg.z_magma
    world.caverns = [
        CavernLayer(1, int(span * 0.24), 16, round(rng.uniform(0.25, 0.4), 2), 26.0, water=True),
        CavernLayer(2, int(span * 0.50), 18, round(rng.uniform(0.3, 0.5), 2), 34.0, water=True),
        CavernLayer(3, int(span * 0.76), 20, round(rng.uniform(0.35, 0.55), 2), 44.0, water=False, magma=True),
    ]
    # every world misses a few cavern species, so its underworld has a character of its own
    for cav in world.caverns:
        species = [s.key for s in flora.cavern_species(cav.id)]
        plain = [k for k in species if flora.BY_KEY[k].alignment is None and not flora.BY_KEY[k].min_flux]
        for gone in rng.sample(plain, min(2, max(0, len(plain) - 4))):
            species.remove(gone)
        cav.flora = species
    groundwater.run(world)


_SOIL_BY_CATEGORY = {"ocean": ("pelagic_ooze", 2), "lake": ("silt", 3), "glacier": ("gravel", 1), "tundra": ("frozen_soil", 2),
                     "mountain": ("gravel", 0), "desert": ("sand", 3), "grassland": ("loam", 4), "hills": ("loam", 2),
                     "wetland": ("peat", 5), "forest": ("loam", 4)}


def build_column(world: World, x: int, y: int) -> StrataColumn:
    """The stratigraphic column of one world tile (pure function of the world)."""
    cfg = world.config
    f = world.fields
    rng = py_rng(cfg.seed, "column", x, y)
    prov = world.provinces[int(f["province"][y, x])]
    biome = Biome(int(f["biome"][y, x]))
    stress, volc = float(f["stress"][y, x]), float(f["volcanism"][y, x])
    slope = float(f["slope"][y, x])

    soil, thick = _SOIL_BY_CATEGORY[CATEGORY[biome]]
    if biome in (Biome.MARSH, Biome.SWAMP, Biome.MANGROVE) and rng.random() < 0.4:
        soil = "clay"
    if biome == Biome.BADLANDS:
        soil, thick = "clay", 1
    if volc > 80 and thick:
        soil = "volcanic_ash"
    if f["water"][y, x] == 3:          # river tiles carry alluvium
        soil, thick = rng.choice(["silt", "clay", "sand"]), max(thick, 3)
    thick = max(0, thick - int(slope / 350))

    sed = 0.32 * (1 - stress) ** 2 + 0.03
    if prov.crust == "oceanic":
        sed = 0.08
    ext = 0.06 + 0.14 * (volc - 55) / 45 if volc > 55 else 0.0
    meta = 0.08 + 0.34 * stress
    intr = max(0.2, 1.0 - sed - ext - meta)
    total = sed + ext + meta + intr

    layers: list[Layer] = []
    if ext:
        layers.append(Layer(M.EXTRUSIVE, prov.extrusive, ext / total))
    for rock in prov.sedimentary:
        layers.append(Layer(M.SEDIMENTARY, rock, sed / total / len(prov.sedimentary)))
    for rock in prov.metamorphic:
        layers.append(Layer(M.METAMORPHIC, rock, meta / total / len(prov.metamorphic)))
    layers.append(Layer(M.INTRUSIVE, prov.intrusive, intr / total))
    return StrataColumn(x, y, prov.id, soil, thick, layers)
