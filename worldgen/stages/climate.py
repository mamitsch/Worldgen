"""Stage 3 - climate and the arcane layer.

Temperature starts from the sun: the planet's axial tilt fixes how much
sunlight every latitude receives over the year and how far summer and winter
differ. Annual insolation gives the mean temperature (cold poles, hot equator
at an Earth-like tilt), the summer/winter insolation swing gives the seasons,
damped near the sea and full-strength deep inland. Altitude cools.

Rainfall is carried by the prevailing winds of each latitude band: air picks
up moisture over the sea, rains out when forced up a slope and arrives dry
behind the range (rain shadow). On top of that the rising air of the
equatorial belt rains everywhere under it, and the sinking air of the
subtropics suppresses rain (the desert belts). Drainage and savagery are
DF-style independent fields. Arcane flux follows ley lines between nexus
points and decides, with a slow noise field, which lands are hallowed (good)
or blighted (evil).
"""
from __future__ import annotations

import numpy as np

from ..core import distance_to, mix, normalize, pad_grid, py_rng, wrap_delta
from ..core import blur as _blur, grid_fbm as _grid_fbm
from ..model import LeyLine, LeyNode, World
from ..names import make_name


EARTH_TILT_DEG = 23.44
SOLAR_CONSTANT = 1361.0


def insolation(lat_deg, tilt_deg: float, steps: int = 72):
    """Sunlight at the top of the atmosphere for each latitude (W/m2, circular orbit).

    Returns (annual mean, mean of the warm season, mean of the cold season); a
    season is the quarter of the year around a solstice.
    """
    phi = np.radians(np.clip(np.asarray(lat_deg, float), -89.99, 89.99))[..., None]
    orbit = np.linspace(0.0, 2 * np.pi, steps, endpoint=False)
    decl = np.arcsin(np.sin(np.radians(tilt_deg)) * np.sin(orbit))          # where the sun stands overhead
    h0 = np.arccos(np.clip(-np.tan(phi) * np.tan(decl), -1.0, 1.0))         # half day length as an hour angle
    q = SOLAR_CONSTANT / np.pi * (h0 * np.sin(phi) * np.sin(decl) + np.cos(phi) * np.cos(decl) * np.sin(h0))
    june = (orbit >= np.pi / 4) & (orbit < 3 * np.pi / 4)
    december = (orbit >= 5 * np.pi / 4) & (orbit < 7 * np.pi / 4)
    a, b = q[..., june].mean(-1), q[..., december].mean(-1)
    return q.mean(-1), np.maximum(a, b), np.minimum(a, b)


def sea_level_temperature(lat_deg, cfg):
    """Annual mean and seasonal half-swing (deep inland) at sea level for each latitude.

    The scale is pinned to an Earth-like tilt: there the equator gets
    ``equator_temp_c`` and the pole ``pole_temp_c``. Any other tilt changes the
    insolation and moves the temperatures with it. The exponent stands in for
    the heat that air and oceans carry towards the poles.
    """
    q_mean, q_warm, q_cold = insolation(lat_deg, cfg.axial_tilt_deg)
    ref, _, _ = insolation(np.array([0.0, 90.0]), EARTH_TILT_DEG)
    rel = (q_mean - ref[1]) / (ref[0] - ref[1])
    mean = cfg.pole_temp_c + (cfg.equator_temp_c - cfg.pole_temp_c) * np.sign(rel) * np.abs(rel) ** 0.7
    swing = 0.1 * cfg.season_strength * (q_warm - q_cold) / 2.0
    return mean, swing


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

    # --- temperature: sun, sea and altitude ----------------------------------------
    lat_rows = np.linspace(cfg.lat_north, cfg.lat_south, H)
    lat = lat_rows[:, None] * np.ones((1, W))
    alat = np.abs(lat)
    mean_rows, swing_rows = sea_level_temperature(lat_rows, cfg)
    sea_level_t = mean_rows[:, None] * np.ones((1, W))
    cooling = cfg.lapse_rate_c_per_km * np.clip(elev, 0, None) / 1000.0
    temp = sea_level_t - cooling + (grid_fbm(H, W, mix(cfg.seed, "temp"), 8, 3) - 0.5) * 5.0
    # the sea stores heat: seasons are weak on the coast and grow with the distance from it
    coast_dist = distance_to(ocean, wrap, limit=max(8, W // 2))
    continentality = np.where(ocean, 0.25, 0.4 + 0.6 * (1 - np.exp(-coast_dist / max(3.0, W / 20.0))))
    seasonality = swing_rows[:, None] * continentality
    temp_summer, temp_winter = temp + seasonality, temp - seasonality

    # --- rainfall ------------------------------------------------------------
    capacity = np.clip((sea_level_t + 15) / 45.0, 0.08, 1.0)        # warm air holds more water
    westerly = _sigmoid((alat - 30) / 4) * (1 - _sigmoid((alat - 60) / 4))   # wind blowing towards +x
    carried = westerly * _sweep(elev, ocean, capacity, +1, wrap) + (1 - westerly) * _sweep(elev, ocean, capacity, -1, wrap)
    # the tilt moves the rain belt of rising air north and south over the year, which widens it
    itcz_width = 7.0 + 0.2 * abs(cfg.axial_tilt_deg)
    itcz = np.exp(-(lat / itcz_width) ** 2)
    band = (0.6 + 0.9 * itcz - 0.42 * np.exp(-((alat - 26) / 8) ** 2) + 0.25 * np.exp(-((alat - 50) / 10) ** 2)
            - 0.3 * _sigmoid((alat - 65) / 5))
    sea_belt = ocean & (alat < itcz_width)
    convective = (float(carried[sea_belt].mean()) if sea_belt.any() else float(carried.mean())) * 0.45 * itcz * capacity
    rain = blur(carried * band + convective, 2) * (0.7 + 0.6 * grid_fbm(H, W, mix(cfg.seed, "rain"), 9, 4))
    land = ~ocean
    ref = float(np.quantile(rain[land], 0.9)) if land.any() else 1.0
    rainfall = (rain / (ref or 1.0)) ** 0.8 * 2000.0                           # mm per year
    rainfall = np.where(rainfall > 2500, 2500 + 2000 * (1 - np.exp(-(rainfall - 2500) / 2000.0)), rainfall)   # wettest slopes level off near 4500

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
        nodes.append(LeyNode(i, rng.randrange(W), rng.randrange(H), make_name(rng, eastern=world.config.eastern) + " Nexus", round(rng.uniform(0.6, 1.0), 2)))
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
    f.update(temp_summer=temp_summer, temp_winter=temp_winter, seasonality=seasonality, continentality=continentality)
    f.update(latitude=lat, temperature=temp, rainfall=rainfall, drainage=drainage, savagery=savagery,
             slope=slope, arcane_flux=flux, alignment=alignment)
