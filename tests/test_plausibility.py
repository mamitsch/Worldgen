"""Does the world look like a planet? Climate zones, geology and biomes, averaged over a few seeds.

The same numbers are printed by ``python -m worldgen.review``.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world                              # noqa: E402
from worldgen.core import pad_grid                                            # noqa: E402
from worldgen.review import average, measure                                  # noqa: E402
from worldgen.stages.biomes import Biome                                      # noqa: E402
from worldgen.stages.climate import insolation, sea_level_temperature         # noqa: E402

SEEDS = (3, 5, 8, 13)
_cache = {}


def worlds(**overrides):
    key = tuple(sorted(overrides.items()))
    if key not in _cache:
        _cache[key] = [generate_world(WorldConfig.preset(65, seed=s, **overrides)) for s in SEEDS]
    return _cache[key]


def numbers(**overrides):
    key = ("avg",) + tuple(sorted(overrides.items()))
    if key not in _cache:
        _cache[key] = average([measure(w) for w in worlds(**overrides)])
    return _cache[key]


# ------------------------------------------------------------ the sun ----
def test_insolation_follows_the_axial_tilt():
    lat = np.array([0.0, 30.0, 60.0, 90.0])
    mean, warm, cold = insolation(lat, 23.44)
    assert 405 < mean[0] < 430 and 160 < mean[3] < 185           # W/m2, the Earth's values
    assert (np.diff(mean) < 0).all()
    assert cold[3] < 1 and warm[3] > 400                          # polar night and midnight sun
    assert warm[0] - cold[0] < 30                                 # no seasons to speak of at the equator
    flat_mean, flat_warm, flat_cold = insolation(lat, 0.0)
    assert np.allclose(flat_warm, flat_cold) and flat_mean[3] < 1  # no tilt: no seasons, no sun at the pole
    steep, _, _ = insolation(lat, 70.0)
    assert steep[3] > steep[0]                                    # a planet lying on its side has hot poles


def test_temperature_curve_for_different_tilts():
    lat = np.array([0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0])
    cfg = WorldConfig()
    mean, swing = sea_level_temperature(lat, cfg)
    assert abs(mean[0] - cfg.equator_temp_c) < 0.5 and abs(mean[-1] - cfg.pole_temp_c) < 1.0
    assert (np.diff(mean) < 0).all() and (np.diff(swing) > 0).all()
    upright, no_swing = sea_level_temperature(lat, cfg.with_(axial_tilt_deg=0.0))
    assert upright[-1] < mean[-1] - 20 and upright[0] > mean[0] and not no_swing.any()
    tipped, big_swing = sea_level_temperature(lat, cfg.with_(axial_tilt_deg=70.0))
    assert tipped[-1] > tipped[0] and big_swing[4] > 1.5 * swing[4]


# ------------------------------------------------------------ climate ----
def test_poles_are_cold_and_the_equator_is_hot():
    n = numbers()
    temps = [n["bands"][lo]["sea_level_temp"] for lo in (60, 45, 30, 15, 0)]
    assert temps == sorted(temps)
    assert temps[0] < -3 and temps[-1] > 24
    assert n["hemisphere_temp_difference"] < 1.5                  # both hemispheres get the same sun
    for w in worlds():
        f = w.fields
        assert (f["temp_summer"] >= f["temperature"]).all() and (f["temp_winter"] <= f["temperature"]).all()
        # altitude cools: the highest land of a latitude row is colder than its coast
        land = ~f["ocean"]
        warm_belt = land & (np.abs(f["latitude"]) < 30)
        high, low = warm_belt & (f["elevation"] > 2500), warm_belt & (f["elevation"] < 200)
        if high.any() and low.any():
            assert f["temperature"][high].mean() < f["temperature"][low].mean() - 8


def test_seasons_grow_with_latitude_and_distance_from_the_sea():
    n = numbers()
    assert n["season_range_equator"] < 5
    assert n["season_range_coast"] > 10
    assert n["season_range_inland"] > n["season_range_coast"] + 4
    assert n["bands"][60]["winter_land"] < n["bands"][30]["winter_land"] - 15


def test_axial_tilt_changes_the_world():
    earthlike, upright, tipped = numbers(), numbers(axial_tilt_deg=0.0), numbers(axial_tilt_deg=60.0)
    assert upright["season_range_inland"] == 0
    assert upright["bands"][60]["sea_level_temp"] < earthlike["bands"][60]["sea_level_temp"] - 8
    assert tipped["bands"][60]["sea_level_temp"] > earthlike["bands"][60]["sea_level_temp"] + 15
    assert tipped["season_range_inland"] > 1.5 * earthlike["season_range_inland"]
    # ice follows the sun: an upright planet freezes at the poles, a tipped one loses its tundra
    cold = lambda r: r["bands"][60]["TUNDRA"] + r["bands"][60]["GLACIER"]        # noqa: E731
    assert cold(upright) >= cold(earthlike) - 0.02 > cold(tipped)


def test_rain_belts_and_rain_shadow():
    n = numbers()
    b = n["bands"]
    assert b[0]["rain_land"] > 1.8 * b[15]["rain_land"]           # wet equator, dry subtropics
    assert b[60]["rain_land"] < b[45]["rain_land"]                # cold air carries little water
    assert b[15]["desert_share"] > 0.08 and b[0]["desert_share"] < 0.03
    assert b[15]["desert_share"] > 4 * b[0]["desert_share"]
    assert n["rain_coast"] > 1.3 * n["rain_inland"]
    assert n["rain_shadow_ratio"] < 0.8
    for w in worlds():
        assert w.fields["rainfall"].max() <= 4600


# ------------------------------------------------------------- biomes ----
def test_biomes_sit_in_their_climate_zone():
    n = numbers()
    z = n["biomes"]
    order = [z[k]["abs_lat"] for k in ("TUNDRA", "TAIGA", "FOREST_BROADLEAF", "JUNGLE")]
    assert order == sorted(order, reverse=True), order
    assert z["JUNGLE"]["abs_lat"] < 15 and z["TUNDRA"]["abs_lat"] > 50
    assert z["JUNGLE"]["rain"] > 1800 and z["DESERT_ROCK"]["rain"] < 320
    assert z["TAIGA"]["temp"] < z["FOREST_CONIFER"]["temp"] < z["JUNGLE"]["temp"]
    assert n["bands"][60]["TUNDRA"] + n["bands"][60]["GLACIER"] > 0.5
    assert n["bands"][0]["JUNGLE"] > 0.15 and n["bands"][0]["TUNDRA"] == 0
    assert 0.04 < n["desert_share_of_land"] < 0.3
    assert n["clashing_biome_borders"] < 0.005
    for w in worlds():
        f = w.fields
        b = f["biome"]
        assert (f["temp_summer"][b == int(Biome.TUNDRA)] < 10).all()
        assert (f["temp_winter"][b == int(Biome.JUNGLE)] >= 18).all()
        assert (f["temp_summer"][(b == int(Biome.GLACIER))] < 0).all()
        mangrove = b == int(Biome.MANGROVE)
        if mangrove.any():
            po = pad_grid(f["ocean"], 1, w.config.wrap_x, fill=False)
            coastal = po[:-2, 1:-1] | po[2:, 1:-1] | po[1:-1, :-2] | po[1:-1, 2:]
            assert coastal[mangrove].all() and (f["temp_winter"][mangrove] >= 18).all()
        hills = b == int(Biome.HILLS)
        if hills.any():
            assert f["slope"][hills].mean() > 1.5 * f["slope"][b == int(Biome.GRASSLAND)].mean()


# ------------------------------------------------------------ geology ----
def test_mountains_and_volcanoes_follow_the_plates():
    n = numbers()
    assert n["mountains_near_plate_boundary"] > 0.85
    assert n["mountains_near_plate_boundary"] > n["land_near_plate_boundary"] + 0.1
    assert n["volcanoes_near_plate_boundary"] > 0.9
    assert n["land_on_continental_crust"] > 0.8
    assert 0.02 < n["mountain_share_of_land"] < 0.2
    assert 0.1 < n["land_above_1000m"] < 0.45


def test_oceans_have_shelves_and_abyssal_plains():
    n = numbers()
    assert n["ocean_median_depth_m"] < -2500
    assert 0.02 < n["shelf_share_of_ocean"] < 0.2
    assert n["deep_ocean_floor_gabbro"] > 0.6                      # oceanic crust, not granite
    for w in worlds():
        el, ocean = w.fields["elevation"], w.fields["ocean"]
        assert el[ocean].min() >= -w.config.max_depth_m - 1


def test_strata_and_water_fit_the_relief():
    n = numbers()
    assert n["sediment_share_lowland"] > n["sediment_share_highland"]
    assert n["metamorphic_share_highland"] > n["metamorphic_share_lowland"]
    assert n["main_rivers_reaching_the_sea"] > 0.95
    assert n["lake_share_of_land"] < 0.12
    assert n["continents"] >= 1.5                                 # on average more than one landmass
