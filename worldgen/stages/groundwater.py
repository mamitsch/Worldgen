"""Groundwater: the water table and the aquifers of the world map.

Every land tile gets a water table (z-levels below the surface): shallow in wet
lowlands and along rivers, deep under deserts, steep slopes and well-drained
ground. An aquifer exists where the ground is permeable and rain recharges
it: in sandy or loamy soil, in porous sedimentary rock (sandstone,
conglomerate, chalk) or in karst (limestone, dolomite). As in Dwarf Fortress
most aquifers are light; heavy ones need plenty of rain and very porous ground.
Connected tiles with the same host material form one named ``Aquifer``.
The voxel stage turns this into a water table per column.
"""
from __future__ import annotations

import numpy as np

from ..core import blur, components, py_rng
from ..data import materials as M
from ..model import Aquifer, World, WATER_LAKE, WATER_RIVER
from ..names import make_name
from .biomes import Biome, CATEGORY

AQUIFER_NONE, AQUIFER_LIGHT, AQUIFER_HEAVY = 0, 1, 2
_KARST = ("limestone", "dolomite")


def run(world: World) -> None:
    from .geology import _SOIL_BY_CATEGORY
    cfg = world.config
    H, W = world.shape
    f = world.fields
    land = ~f["ocean"]
    wet = f["moisture"] / 100.0
    drain = f["drainage"] / 100.0
    steep = np.clip(f["slope"] / 600.0, 0, 1)

    # --- water table -----------------------------------------------------------
    depth = 1.0 + 16.0 * (1 - wet) ** 1.5 + 5.0 * drain + 8.0 * steep
    depth = np.where((f["water"] == WATER_RIVER) | (f["water"] == WATER_LAKE), 0.5, depth)
    depth = np.where(land, blur(depth, 1, cfg.wrap_x), 0.0)
    f["water_table"] = np.clip(depth, 0.0, 30.0)

    # --- aquifers ----------------------------------------------------------------
    n_mat = M.MAX_ID + 1
    rock_host = np.zeros((H, W), dtype=np.int32)             # material id of the water-bearing rock, 0 = none
    prov_host = np.zeros(len(world.provinces), dtype=np.int32)
    for p in world.provinces:
        porous = [r for r in p.sedimentary if M.POROSITY.get(r, 0) > 0]
        if porous:
            prov_host[p.id] = M.mid(max(porous, key=lambda r: M.POROSITY[r]))
    rock_host = prov_host[f["province"]]
    soil_host = np.zeros(len(Biome), dtype=np.int32)
    for b in Biome:
        soil, thick = _SOIL_BY_CATEGORY[CATEGORY[b]]
        if thick >= 3 and M.POROSITY.get(soil, 0) > 0 and CATEGORY[b] not in ("ocean", "lake"):
            soil_host[int(b)] = M.mid(soil)
    soil_host = soil_host[f["biome"]]
    porosity = np.zeros(n_mat)
    for key, v in M.POROSITY.items():
        porosity[M.mid(key)] = v
    # the more porous of soil and rock carries the aquifer
    host = np.where(porosity[soil_host] > porosity[rock_host], soil_host, rock_host)
    frozen = f["temperature"] <= -5
    recharge = (f["moisture"] >= cfg.aquifer_min_moisture) | (f["water"] == WATER_RIVER)
    has = land & (host > 0) & recharge & ~frozen & (f["elevation"] < 2600) & (f["water"] != WATER_LAKE)
    heavy = has & (wet >= 0.45) & (drain < 0.5) & (porosity[host] >= 0.8)
    aquifer = np.where(heavy, AQUIFER_HEAVY, np.where(has, AQUIFER_LIGHT, AQUIFER_NONE)).astype(np.int8)
    f["aquifer"] = aquifer
    f["aquifer_host"] = np.where(has, host, 0).astype(np.int32)

    rng = py_rng(cfg.seed, "aquifers")
    labels, comps = components(np.where(has, host, -1).astype(np.int32), by_value=True, wrap_x=cfg.wrap_x)
    aq_id = np.full((H, W), -1, dtype=np.int32)
    for tiles in comps:
        x0, y0 = tiles[0]
        if not has[y0, x0]:
            continue
        xs, ys = np.array([t[0] for t in tiles]), np.array([t[1] for t in tiles])
        mat = M.BY_ID[int(host[y0, x0])]
        kind = "soil" if mat.cls == M.SOIL else "karst" if mat.key in _KARST else "bedrock"
        aid = len(world.aquifers)
        world.aquifers.append(Aquifer(aid, make_name(rng, eastern=world.config.eastern) + " Aquifer", kind, mat.key, len(tiles),
                                      round(float((aquifer[ys, xs] == AQUIFER_HEAVY).mean()), 2),
                                      round(float(f["water_table"][ys, xs].mean()), 1),
                                      (round(float(xs.mean()), 1), round(float(ys.mean()), 1))))
        aq_id[ys, xs] = aid
    f["aquifer_id"] = aq_id
