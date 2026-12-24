"""Stage 3 - climate and the arcane layer.

Temperature follows latitude and altitude. Rainfall is carried by the
prevailing winds of each latitude band: air picks up moisture over the sea,
rains out when forced up a slope and arrives dry behind the range (rain
shadow). Drainage and savagery are DF-style independent fields. Arcane flux
follows ley lines between nexus points and decides, with a slow noise field,
which lands are hallowed (good) or blighted (evil).
"""
from __future__ import annotations

import numpy as np

from ..core import mix, normalize, pad_grid, py_rng, wrap_delta
from ..core import blur as _blur, grid_fbm as _grid_fbm
from ..model import LeyLine, LeyNode, World
from ..names import make_name


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _sweep(elev, ocean, capacity, direction: int, wrap_x: bool):
    H, W = elev.shape
    rain = np.zeros((H, W))
    cols = list(range(W) if direction > 0 else range(W - 1, -1, -1))
    if wrap_x:
        cols = cols + cols          # the wind circles the planet: the first lap only primes the moisture
    ground = np.clip(elev, 0, None)
    first = 0 if direction > 0 else W - 1
    moist = capacity[:, first] * 0.8
    prev = ground[:, first]
    for x in cols:
        oc, cap = ocean[:, x], capacity[:, x]
        moist = np.where(oc, moist + (cap - moist) * 0.3, moist)
        rise = np.clip(ground[:, x] - prev, 0, None) / 1000.0
        p = moist * (0.035 + 0.55 * rise) + np.clip(moist - cap, 0, None) * 0.5
        p = np.minimum(p, moist)
        rain[:, x] = p
        moist = moist - np.where(oc, 0.2, 0.75) * p      # land returns a quarter by evaporation
        prev = ground[:, x]
    return rain


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    f = world.fields
    elev, ocean = f["elevation"], f["ocean"]
    wrap = cfg.wrap_x

    def blur(a, passes=1):
        return _blur(a, passes, wrap)

    def grid_fbm(h, w, seed, cells=6.0, octaves=5):
        return _grid_fbm(h, w, seed, cells, octaves, wrap)

    # --- temperature ---------------------------------------------------------
    lat = np.linspace(cfg.lat_north, cfg.lat_south, H)[:, None] * np.ones((1, W))
    alat = np.abs(lat)
    sea_level_t = cfg.equator_temp_c - (cfg.equator_temp_c - cfg.pole_temp_c) * np.sin(np.radians(alat)) ** 2.5
    temp = sea_level_t - cfg.lapse_rate_c_per_km * np.clip(elev, 0, None) / 1000.0
    temp += (grid_fbm(H, W, mix(cfg.seed, "temp"), 8, 3) - 0.5) * 5.0

    # --- rainfall ------------------------------------------------------------
    capacity = np.clip((sea_level_t + 15) / 45.0, 0.08, 1.0)        # warm air holds more water
    westerly = _sigmoid((alat - 30) / 4) * (1 - _sigmoid((alat - 60) / 4))   # wind blowing towards +x
    rain = westerly * _sweep(elev, ocean, capacity, +1, wrap) + (1 - westerly) * _sweep(elev, ocean, capacity, -1, wrap)
    band = (0.55 + 0.75 * np.exp(-(lat / 12) ** 2) - 0.3 * np.exp(-((alat - 28) / 9) ** 2)
            + 0.25 * np.exp(-((alat - 50) / 12) ** 2))
    rain = blur(rain * band, 2) * (0.7 + 0.6 * grid_fbm(H, W, mix(cfg.seed, "rain"), 9, 4))
    land = ~ocean
    ref = float(np.quantile(rain[land], 0.9)) if land.any() else 1.0
    rainfall = np.clip((rain / (ref or 1.0)) ** 0.6 * 2000.0, 0, 5000)         # mm per year

    # --- DF-style free fields ----------------------------------------------
    pe = pad_grid(elev, 1, wrap)
    gy, gx = (pe[2:, 1:-1] - pe[:-2, 1:-1]) / 2.0, (pe[1:-1, 2:] - pe[1:-1, :-2]) / 2.0
    slope = np.hypot(gx, gy)                                           # metres per tile
    drainage = np.clip(100 * (0.55 * grid_fbm(H, W, mix(cfg.seed, "drainage"), 10, 4)
                              + 0.45 * np.clip(slope / 500.0, 0, 1)) * 1.25, 0, 100)
    savagery = np.clip(100 * (grid_fbm(H, W, mix(cfg.seed, "savagery"), 6, 4) - 0.2) / 0.6, 0, 100)

    # --- arcane flux: ley nodes and lines ----------------------------------------
    rng = py_rng(cfg.seed, "ley")
    nodes = []
    for i in range(cfg.n_ley_nodes):
        nodes.append(LeyNode(i, rng.randrange(W), rng.randrange(H), make_name(rng) + " Nexus", round(rng.uniform(0.6, 1.0), 2)))
    lines, seen = [], set()
    for n in nodes:
        near = sorted((m for m in nodes if m.id != n.id),
                      key=lambda m: wrap_delta(m.x - n.x, W, wrap) ** 2 + (m.y - n.y) ** 2)[:2]
        for m in near:
            key = (min(n.id, m.id), max(n.id, m.id))
            if key not in seen:
                seen.add(key)
                lines.append(LeyLine(key[0], key[1], round((n.strength + m.strength) / 2, 2)))
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    flux = np.zeros((H, W))
    for n in nodes:
        flux = np.maximum(flux, n.strength * np.exp(-(wrap_delta(xx - n.x, W, wrap) ** 2 + (yy - n.y) ** 2) / (2 * (W / 20) ** 2)))
    for ln in lines:
        a, b = nodes[ln.a], nodes[ln.b]
        dx, dy = wrap_delta(b.x - a.x, W, wrap), b.y - a.y
        px = wrap_delta(xx - a.x - dx / 2, W, wrap) + dx / 2        # x relative to a, centred on the line
        t = np.clip((px * dx + (yy - a.y) * dy) / (dx * dx + dy * dy or 1), 0, 1)
        d2 = (px - t * dx) ** 2 + (yy - a.y - t * dy) ** 2
        flux = np.maximum(flux, 0.75 * ln.strength * np.exp(-d2 / (2 * (W / 45) ** 2)))
    flux = np.clip(100 * (0.8 * flux + 0.35 * grid_fbm(H, W, mix(cfg.seed, "flux"), 14, 4) ** 2), 0, 100)
    moral = blur(grid_fbm(H, W, mix(cfg.seed, "alignment"), 5, 3), 1)
    lo, hi = np.quantile(moral, 0.3), np.quantile(moral, 0.7)
    alignment = np.zeros((H, W), dtype=np.int8)
    alignment[(moral < lo) & (flux > 22)] = -1
    alignment[(moral > hi) & (flux > 22)] = 1

    world.ley_nodes, world.ley_lines = nodes, lines
    f.update(latitude=lat, temperature=temp, rainfall=rainfall, drainage=drainage, savagery=savagery,
             slope=slope, arcane_flux=flux, alignment=alignment)
