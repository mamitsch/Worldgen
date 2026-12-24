"""Plausibility review of generated worlds: climate zones, geology, biomes.

    python -m worldgen.review                     # 8 medium worlds
    python -m worldgen.review --size small --seeds 1 2 3 --tilt 0

``measure(world)`` returns the numbers for one world, ``report`` prints the
averages over several seeds next to rough values for the Earth, where there
is one to compare with. The tests in tests/test_plausibility.py assert the
relations that must hold in every world.
"""
from __future__ import annotations

import argparse
import collections

import numpy as np

from .config import WorldConfig
from .core import components, distance_to, pad_grid
from .model import WATER_LAKE, WATER_RIVER, World
from .pipeline import generate_world
from .stages.biomes import Biome

BANDS = [(60, 75), (45, 60), (30, 45), (15, 30), (0, 15)]          # absolute latitude
DESERTS = [int(Biome.DESERT_SAND), int(Biome.DESERT_ROCK), int(Biome.BADLANDS)]
ZONE_BIOMES = ["GLACIER", "TUNDRA", "TAIGA", "FOREST_CONIFER", "FOREST_BROADLEAF", "GRASSLAND", "SHRUBLAND", "HILLS",
               "SAVANNA", "DESERT_ROCK", "DESERT_SAND", "MARSH", "SWAMP", "MANGROVE", "JUNGLE", "MOUNTAIN"]
# rough values for the Earth (land shares refer to ice-free land where it matters)
EARTH = {"sea_level_temp": {0: 26, 15: 23, 30: 16, 45: 6, 60: -9}, "land_above_1000m": 0.27, "land_above_2000m": 0.11,
         "ocean_median_depth_m": -3700, "shelf_share_of_ocean": 0.08, "desert_share_of_land": 0.14,
         "largest_landmass_share": 0.57, "lake_share_of_land": 0.03}


def _neighbours(a: np.ndarray, wrap: bool):
    p = pad_grid(a, 1, wrap)
    return p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]


def measure(world: World) -> dict:
    cfg = world.config
    f = world.fields
    H, W = world.shape
    wrap = cfg.wrap_x
    land, lat, el, biome = ~f["ocean"], f["latitude"], f["elevation"], f["biome"]
    alat = np.abs(lat)
    sea_level_t = f["temperature"] + cfg.lapse_rate_c_per_km * np.clip(el, 0, None) / 1000.0
    out: dict = {"bands": {}, "biomes": {}}

    # --- climate by latitude band -------------------------------------------------
    for lo, hi in BANDS:
        m = (alat >= lo) & (alat < hi)
        ml = m & land
        n = max(1, int(ml.sum()))
        row = {"sea_level_temp": float(sea_level_t[m].mean()),
               "summer_land": float(f["temp_summer"][ml].mean()) if ml.any() else np.nan,
               "winter_land": float(f["temp_winter"][ml].mean()) if ml.any() else np.nan,
               "rain_land": float(f["rainfall"][ml].mean()) if ml.any() else np.nan,
               "desert_share": float(np.isin(biome[ml], DESERTS).sum() / n)}
        for name in ZONE_BIOMES:
            row[name] = float((biome[ml] == int(Biome[name])).sum() / n)
        out["bands"][lo] = row
    north, south = sea_level_t[lat > 0].mean(), sea_level_t[lat < 0].mean()
    out["hemisphere_temp_difference"] = float(abs(north - south))

    # seasons: coast against interior, poleward of 40 degrees
    dist = distance_to(f["ocean"], wrap, limit=max(8, W // 2))
    far = land & (alat > 40)
    coast, inland = far & (dist <= 2), far & (dist >= 6)
    out["season_range_coast"] = float(2 * f["seasonality"][coast].mean()) if coast.any() else np.nan
    out["season_range_inland"] = float(2 * f["seasonality"][inland].mean()) if inland.any() else np.nan
    out["season_range_equator"] = float(2 * f["seasonality"][land & (alat < 8)].mean()) if (land & (alat < 8)).any() else np.nan
    out["rain_coast"] = float(f["rainfall"][land & (dist <= 2)].mean())
    out["rain_inland"] = float(f["rainfall"][land & (dist >= 6)].mean()) if (land & (dist >= 6)).any() else np.nan

    # rain shadow: rain four tiles downwind of high ground against four tiles upwind
    up, down = [], []
    for y, x in zip(*np.nonzero(land & (el > 1800))):
        d = 1 if 30 < alat[y, 0] < 60 else -1                  # westerlies blow towards +x
        xu, xd = (x - 4 * d) % W, (x + 4 * d) % W
        if (wrap or 0 <= x - 4 * d < W and 0 <= x + 4 * d < W) and land[y, xu] and land[y, xd] \
                and el[y, xu] < 1500 and el[y, xd] < 1500:
            up.append(f["rainfall"][y, xu])
            down.append(f["rainfall"][y, xd])
    out["rain_shadow_ratio"] = float(np.mean(down) / np.mean(up)) if len(up) >= 5 else np.nan

    # --- biomes ----------------------------------------------------------------------
    n_land = max(1, int(land.sum()))
    for name in ZONE_BIOMES:
        m = biome == int(Biome[name])
        if m.any():
            out["biomes"][name] = {"share": float(m.sum() / n_land), "temp": float(f["temperature"][m].mean()),
                                   "rain": float(f["rainfall"][m].mean()), "abs_lat": float(alat[m].mean())}
    out["desert_share_of_land"] = float(np.isin(biome[land], DESERTS).sum() / n_land)
    hot = np.isin(biome, [int(Biome.JUNGLE), int(Biome.MANGROVE)])
    ice = np.isin(biome, [int(Biome.GLACIER), int(Biome.TUNDRA)])
    wet = np.isin(biome, [int(Biome.JUNGLE), int(Biome.SWAMP), int(Biome.MANGROVE), int(Biome.FOREST_BROADLEAF)])
    dry = np.isin(biome, DESERTS)
    borders = clash = 0
    for nb_hot, nb_ice, nb_wet, nb_dry, nb_b, nb_land in zip(_neighbours(hot, wrap), _neighbours(ice, wrap), _neighbours(wet, wrap),
                                                             _neighbours(dry, wrap), _neighbours(biome, wrap), _neighbours(land, wrap)):
        both = land & nb_land
        borders += int((both & (nb_b != biome)).sum())
        clash += int((both & ((hot & nb_ice) | (ice & nb_hot) | (wet & nb_dry) | (dry & nb_wet))).sum())
    out["clashing_biome_borders"] = clash / max(1, borders)

    # --- geology -----------------------------------------------------------------------
    plate = f["plate"]
    boundary = np.zeros((H, W), dtype=bool)
    for nb in _neighbours(plate, wrap):
        boundary |= nb != plate
    bdist = distance_to(boundary, wrap, limit=32)
    mountains = land & (el > 2000)
    out["mountain_share_of_land"] = float(mountains.sum() / n_land)
    out["mountains_near_plate_boundary"] = float((bdist[mountains] <= 5).mean()) if mountains.any() else np.nan
    out["land_near_plate_boundary"] = float((bdist[land] <= 5).mean())
    volcanoes = [v for v in world.volcanoes if v.kind != "hotspot"]
    out["volcanoes_near_plate_boundary"] = float(np.mean([bdist[v.y, v.x] <= 5 for v in volcanoes])) if volcanoes else np.nan
    continental = np.array([p.kind == "continental" for p in world.plates])[plate]
    out["land_on_continental_crust"] = float(continental[land].mean())
    out["land_above_1000m"] = float((el[land] > 1000).mean())
    out["land_above_2000m"] = float((el[land] > 2000).mean())
    out["land_median_m"] = float(np.median(el[land]))
    out["ocean_median_depth_m"] = float(np.median(el[~land]))
    out["shelf_share_of_ocean"] = float((el[~land] > -200).mean())
    _, comps = components(land, wrap_x=wrap)
    sizes = sorted((len(c) for c in comps), reverse=True)
    out["continents"] = int(sum(s >= max(20, 0.004 * H * W) for s in sizes))
    out["largest_landmass_share"] = float(sizes[0] / n_land)
    out["lake_share_of_land"] = float((f["water"] == WATER_LAKE).sum() / n_land)
    out["rivers"] = len(world.rivers)
    out["main_rivers_reaching_the_sea"] = float(np.mean([r.mouth == "ocean" for r in world.rivers if r.tributary_of is None])) \
        if world.rivers else np.nan
    out["river_tiles_in_desert"] = float(((f["water"] == WATER_RIVER) & dry).sum() / max(1, (f["water"] == WATER_RIVER).sum()))

    # strata of a sample of columns: sediment fills lowlands, metamorphic rock builds the ranges
    rng = np.random.default_rng(cfg.seed)
    ys, xs = np.nonzero(land)
    pick = rng.choice(len(xs), min(150, len(xs)), replace=False)
    rows = []
    for x, y in zip(xs[pick].tolist(), ys[pick].tolist()):
        layers = world.column(x, y).layers
        rows.append((el[y, x], sum(l.fraction for l in layers if l.kind == "sedimentary"),
                     sum(l.fraction for l in layers if l.kind == "metamorphic")))
    rows = np.array(rows)
    low, high = rows[:, 0] < 500, rows[:, 0] > 1500
    for key, col in (("sediment", 1), ("metamorphic", 2)):
        out[f"{key}_share_lowland"] = float(rows[low, col].mean()) if low.any() else np.nan
        out[f"{key}_share_highland"] = float(rows[high, col].mean()) if high.any() else np.nan
    ys, xs = np.nonzero(~land & (el < -2500))
    if len(xs):
        pick = rng.choice(len(xs), min(60, len(xs)), replace=False)
        base = collections.Counter(world.column(int(x), int(y)).layers[-1].material for x, y in zip(xs[pick], ys[pick]))
        out["deep_ocean_floor_gabbro"] = base["gabbro"] / sum(base.values())
    return out


def average(results: list[dict]) -> dict:
    def avg(values):
        if isinstance(values[0], dict):
            keys = sorted({k for v in values for k in v}, key=str)
            return {k: avg([v[k] for v in values if k in v]) for k in keys}
        return float(np.nanmean(np.array(values, dtype=float)))
    return avg(results)


def report(seeds: list[int], size: str | int = "medium", **overrides) -> dict:
    res = average([measure(generate_world(WorldConfig.preset(size, seed=s, **overrides))) for s in seeds])
    print(f"{len(seeds)} worlds, size {size}, overrides {overrides or 'none'}\n")
    print("CLIMATE   latitude  sea-level T (Earth)   summer  winter   rain mm  desert %")
    for lo, hi in BANDS:
        b = res["bands"][lo]
        print(f"          {lo:>2}-{hi:<2}     {b['sea_level_temp']:6.1f}  ({EARTH['sea_level_temp'][lo]:>3})      {b['summer_land']:6.1f}  {b['winter_land']:6.1f}   "
              f"{b['rain_land']:6.0f}   {100 * b['desert_share']:5.1f}")
    print(f"  seasonal range beyond 40 deg: coast {res['season_range_coast']:.0f} C, inland {res['season_range_inland']:.0f} C, "
          f"equator {res['season_range_equator']:.0f} C")
    print(f"  rain: coast {res['rain_coast']:.0f} mm, inland {res['rain_inland']:.0f} mm, behind mountains "
          f"{100 * res['rain_shadow_ratio']:.0f} % of the windward side")
    print("\nBIOMES    share of land per latitude band (%)")
    print("          " + "".join(n[:8].rjust(9) for n in ZONE_BIOMES))
    for lo, hi in BANDS:
        print(f"  {lo:>2}-{hi:<2}   " + "".join(f"{100 * res['bands'][lo][n]:9.1f}" for n in ZONE_BIOMES))
    print("\n          biome             share %   mean T   rain mm   mean |lat|")
    for name in ZONE_BIOMES:
        if name in res["biomes"]:
            b = res["biomes"][name]
            print(f"          {name:<17} {100 * b['share']:6.1f}   {b['temp']:6.1f}   {b['rain']:7.0f}   {b['abs_lat']:6.0f}")
    print(f"  clashing borders (ice next to jungle, wet forest next to desert): {100 * res['clashing_biome_borders']:.2f} %")
    print("\nGEOLOGY")
    for key in ("mountain_share_of_land", "mountains_near_plate_boundary", "land_near_plate_boundary",
                "volcanoes_near_plate_boundary", "land_on_continental_crust", "land_median_m", "land_above_1000m",
                "land_above_2000m", "ocean_median_depth_m", "shelf_share_of_ocean", "deep_ocean_floor_gabbro", "continents",
                "largest_landmass_share", "lake_share_of_land", "desert_share_of_land", "rivers", "main_rivers_reaching_the_sea",
                "river_tiles_in_desert", "sediment_share_lowland", "sediment_share_highland", "metamorphic_share_lowland",
                "metamorphic_share_highland"):
        earth = f"   (Earth about {EARTH[key]})" if key in EARTH else ""
        print(f"  {key:<32} {res.get(key, float('nan')):9.2f}{earth}")
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description="Measure how plausible the generated climate, geology and biomes are.")
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3, 7, 11, 23, 42, 99])
    ap.add_argument("--size", default="medium")
    ap.add_argument("--tilt", type=float, help="axial tilt in degrees (default: the config's 23.5)")
    args = ap.parse_args()
    overrides = {} if args.tilt is None else {"axial_tilt_deg": args.tilt}
    report(args.seeds, int(args.size) if args.size.isdigit() else args.size, **overrides)


if __name__ == "__main__":
    main()
