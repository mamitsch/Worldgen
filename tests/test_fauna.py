"""Fauna: creature table, cell levels, placement and seams.

Run with:  python -m pytest tests/test_fauna.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen import voxel                                # noqa: E402
from worldgen.data import fauna as A                      # noqa: E402
from worldgen.data import materials as M                  # noqa: E402
from worldgen.stages import fauna                         # noqa: E402
from worldgen.stages.biomes import Biome                  # noqa: E402

SIZE = 65
_cache = {}
AIR, WATER = M.mid("air"), M.mid("water")


def world(seed=3):
    if seed not in _cache:
        _cache[seed] = generate_world(WorldConfig.preset(SIZE, seed=seed))
    return _cache[seed]


def tile_of(w, biomes, water=0):
    f = w.fields
    ys, xs = np.nonzero(np.isin(f["biome"], [int(b) for b in biomes]) & (f["water"] == water))
    return int(xs[len(xs) // 2]), int(ys[len(xs) // 2])


def start_area(level=None, size=4):
    key = ("start", level, size)
    if key not in _cache:
        w = world()
        _cache[key] = w.area_of_tile(*tile_of(w, [Biome.FOREST_BROADLEAF, Biome.FOREST_CONIFER, Biome.GRASSLAND]), size,
                                     level=level)
    return _cache[key]


def edge_distance(area, c):
    nx, ny = area.level_map.shape
    lx, ly = c.x - area.origin[0], c.y - area.origin[1]
    return min(lx, ly, nx - 1 - lx, ny - 1 - ly)


# ------------------------------------------------------------------ table ----
def test_creature_table_mixes_dwarf_fortress_and_wizardry():
    assert len(A.FAUNA) > 200
    wiz = [c for c in A.FAUNA if c.wizardry]
    df = [c for c in A.FAUNA if "Dwarf Fortress" in c.source]
    assert len(wiz) > 60 and len(df) > 130
    # Dwarf Fortress carries the low levels, Wizardry the high ones
    assert np.mean([c.level for c in wiz]) > np.mean([c.level for c in df]) + 2
    assert sum(1 for c in df if c.level <= 2) > 3 * sum(1 for c in wiz if c.level <= 2)
    for level in range(1, A.MAX_LEVEL + 1):
        assert any(abs(c.level - level) <= 1 for c in A.FAUNA)
    known = {b.name.lower() for b in Biome} | {"ocean", "river", "lake", "cavern1", "cavern2", "cavern3"}
    for c in A.FAUNA:
        assert set(c.habitats) <= known, c.key
        assert c.medium in (A.LAND, A.WATER, A.AIR)


def test_level_weight_keeps_strong_monsters_out_of_weak_places():
    hare, dragon, slime = A.BY_KEY["hare"], A.BY_KEY["dragon"], A.BY_KEY["bubbly_slime"]
    assert A.level_weight(dragon, 1) == 0 and A.level_weight(dragon, 16.9) == 0 < A.level_weight(dragon, 17)
    assert A.level_weight(hare, 20) > 0 and A.wildlife_share(20) > 0   # wildlife never disappears
    assert A.wildlife_share(1) > 0.8 > A.wildlife_share(5) > A.wildlife_share(12)
    assert A.level_weight(slime, 1) > A.level_weight(slime, 6) > A.level_weight(slime, 12)


# ------------------------------------------------------------- world map ----
def test_wild_level_follows_savagery_evil_and_magic():
    w = generate_world(WorldConfig.preset(SIZE, seed=3), until="history")       # before the danger zones are laid out
    f = w.fields
    wild = f["wild_level"]
    assert wild.min() >= w.config.wild_level_min - 1.5 and wild.max() <= A.MAX_LEVEL
    assert wild.max() - wild.min() > 3
    assert wild[f["savagery"] > 70].mean() > wild[f["savagery"] < 30].mean() + 1
    if (f["alignment"] == -1).any():
        assert wild[f["alignment"] == -1].mean() > wild[f["alignment"] == 0].mean()
    assert w.tile(3, 3).wild_level == round(float(wild[3, 3]), 1)


def test_tile_fauna_fits_habitat_and_level():
    w = world()
    f = w.fields
    H, W = w.shape
    seen = set()
    for y in range(2, H, 5):
        for x in range(2, W, 5):
            for level in (1, 5, 12):
                table = w.fauna(x, y, level)
                assert set(table) == set(fauna.STREAMS)
                for stream, shares in table.items():
                    layer = fauna._LAYER[stream]
                    for key, share in shares:
                        c = A.BY_KEY[key]
                        seen.add(key)
                        assert share >= 0
                        assert c.level <= level + w.config.cavern_level_step * layer + 1
                        assert c.alignment is None or c.alignment == int(f["alignment"][y, x])
                        assert f["arcane_flux"][y, x] >= c.min_flux
                        if layer:
                            assert stream in c.habitats
                        else:
                            assert f["savagery"][y, x] >= c.min_savagery
                            assert c.temp[0] <= f["temperature"][y, x] <= c.temp[1]
                    if shares:
                        assert abs(sum(s for _, s in shares) - 1) < 0.01
    assert len(seen) > 0.6 * sum(bool(c.habitats) for c in A.FAUNA)       # the others live in dungeons only
    # every land tile has creatures at level 1, and the sea has fish
    for y in range(2, H, 5):
        for x in range(2, W, 5):
            if f["ocean"][y, x]:
                assert w.fauna(x, y, 1)["water"]
            elif f["biome"][y, x] not in (int(Biome.GLACIER), int(Biome.LAKE)):
                assert w.fauna(x, y, 1)["land"] or w.fauna(x, y, 1)["air"], w.tile(x, y)
    # a level 1 forest is Dwarf Fortress wildlife, a level 10 forest is mostly monsters
    x, y = tile_of(w, [Biome.FOREST_BROADLEAF])
    low, high = w.fauna(x, y, 1)["land"], w.fauna(x, y, 10)["land"]
    assert sum(s for k, s in low if A.BY_KEY[k].benign) > 0.6
    assert sum(s for k, s in high if A.BY_KEY[k].wizardry) > sum(s for k, s in low if A.BY_KEY[k].wizardry)


# ------------------------------------------------------------ start area ----
def test_start_area_is_tame_in_the_middle_and_wilder_towards_the_edge():
    w = world()
    area = start_area()
    cfg = w.config
    assert area.level == cfg.start_level == 1
    lm = area.level_map
    nx, ny = lm.shape
    assert lm.shape == area.surface.shape
    assert abs(lm[nx // 2, ny // 2] - 1) < 1e-6
    border = np.concatenate((lm[0], lm[-1], lm[:, 0], lm[:, -1]))
    assert border.min() >= cfg.wild_level_min - 1.5 and border.min() > 2
    row = lm[nx // 2]
    assert row[4] > row[ny // 6] > row[ny // 3] >= row[ny // 2]                    # falls from the edge to the middle
    surface = [c for c in area.creatures if c.layer == 0]
    inner = [c for c in surface if edge_distance(area, c) >= nx * 0.3]
    outer = [c for c in surface if edge_distance(area, c) < nx * 0.12]
    assert len(inner) > 10 and len(outer) > 10
    assert max(c.level for c in inner) <= 2
    assert np.mean([c.level for c in outer]) > np.mean([c.level for c in inner]) + 0.8
    assert max(c.level for c in outer) >= 3
    inner = [c for c in inner if not c.group.startswith("starter:")]               # these are set there on purpose
    share = lambda cs: sum(1 for c in cs if "Wizardry" in c.source) / len(cs)      # noqa: E731
    assert share(outer) > share(inner) + 0.2
    assert share(inner) < 0.25


def test_level_is_an_input_of_the_cell():
    w = world()
    x, y = tile_of(w, [Biome.FOREST_BROADLEAF, Biome.FOREST_CONIFER, Biome.GRASSLAND])
    low, high, wild = start_area(1, 3), w.area_of_tile(x, y, 3, level=12), w.area_of_tile(x, y, 3, level=0)
    assert (low.level, high.level, wild.level) == (1, 12, 0)
    mid = low.level_map.shape[0] // 2
    assert abs(high.level_map[mid, mid] - 12) < 1e-6
    assert np.allclose(wild.level_map, fauna.wild_level_at(w, *np.meshgrid(
        np.arange(wild.origin[0], wild.origin[0] + 2 * mid), np.arange(wild.origin[1], wild.origin[1] + 2 * mid),
        indexing="ij")), atol=1e-4)
    mean = lambda a: np.mean([c.level for c in a.creatures if c.layer == 0])      # noqa: E731
    assert mean(high) > mean(wild) > mean(low)
    # the terrain does not depend on the level
    assert np.array_equal(low.materials, high.materials) and low.plants == high.plants
    # the border strip is the same whatever the level
    assert np.allclose(low.level_map[0], high.level_map[0]) and np.allclose(low.level_map[:, -1], high.level_map[:, -1])
    for bad in (-1, 21, 0.5):
        try:
            w.area_of_tile(x, y, 1, level=bad)
            assert False
        except ValueError:
            pass


def test_creatures_stand_swim_and_fly_in_the_right_voxels():
    w = world()
    for area in (start_area(), w.area_of_tile(*tile_of(w, [Biome.FOREST_BROADLEAF, Biome.HILLS, Biome.GRASSLAND], 3), 3)):
        mat = area.materials
        assert area.creatures
        spots, layers = set(), {0: 0, 1: 0, 2: 0, 3: 0}
        for c in area.creatures:
            sp = A.BY_KEY[c.species]
            lx, ly = c.x - area.origin[0], c.y - area.origin[1]
            assert (c.kind, c.source) == (sp.kind, sp.source)
            assert c.level == sp.level or c.level > sp.level and not sp.benign       # an elder of a dangerous place
            assert (lx, ly, c.z) not in spots
            spots.add((lx, ly, c.z))
            layers[c.layer] += 1
            s = area.surface[lx, ly]
            if c.layer:
                assert f"cavern{c.layer}" in sp.habitats and c.z < s
                assert mat[lx, ly, c.z] == AIR
                assert mat[lx, ly, c.z - 1 - (sp.medium == A.AIR)] not in voxel._FLUIDS or sp.medium == A.AIR
            elif sp.medium == A.WATER:
                assert mat[lx, ly, c.z] == WATER and c.z > s
            elif sp.medium == A.AIR:
                assert mat[lx, ly, c.z] == AIR and c.z >= s + 3
            else:
                assert c.z == s + 1 and mat[lx, ly, c.z] == AIR and mat[lx, ly, s] not in voxel._FLUIDS
                assert area.river_level[lx, ly] < 0
        assert all(n > 0 for n in layers.values()), layers
        for group, members in area.packs().items():
            assert len({m.species for m in members}) == 1
            sp = A.BY_KEY[members[0].species]
            assert len(members) <= (sp.group[1] if sp.benign else max(sp.group[1], fauna.MAX_HEADS))
            xs, ys = [m.x for m in members], [m.y for m in members]
            assert max(xs) - min(xs) <= 2 * fauna.PACK_RADIUS and max(ys) - min(ys) <= 2 * fauna.PACK_RADIUS
        summary = area.fauna_summary()
        assert summary["creatures"] == len(area.creatures) == sum(area.fauna_counts().values())
    # rivers have fish: a small stream can miss its few spawn cells by chance, the largest river of the world cannot
    big = max(w.rivers, key=lambda r: r.discharge)
    rivers = [area] + [w.area_of_tile(*big.path[int(len(big.path) * k)], 3) for k in (0.5, 0.7, 0.9)]
    assert any(A.BY_KEY[c.species].medium == A.WATER for a in rivers for c in a.creatures)


def test_fauna_density_is_configurable():
    cfg = WorldConfig.preset(SIZE, seed=3)
    x, y = tile_of(world(), [Biome.FOREST_BROADLEAF])
    n = len(world().area_of_tile(x, y, 2).creatures)
    assert len(generate_world(cfg.with_(fauna_density=0)).area_of_tile(x, y, 2).creatures) == 0
    assert len(generate_world(cfg.with_(fauna_density=2)).area_of_tile(x, y, 2).creatures) > 1.4 * n
    none = generate_world(cfg.with_(wizardry_share=0)).area_of_tile(x, y, 2)
    assert none.creatures and not any("Wizardry" in c.source and "Dwarf" not in c.source for c in none.creatures)


# ------------------------------------------------------------ seamlessness ----
def test_cells_of_different_level_dock_seamlessly_in_any_order():
    cfg = WorldConfig.preset(SIZE, seed=3)
    w1, w2 = generate_world(cfg), generate_world(cfg)
    x, y = tile_of(w1, [Biome.FOREST_BROADLEAF, Biome.FOREST_CONIFER, Biome.GRASSLAND])
    n = cfg.region_tiles_per_world_tile
    rx, ry = x * n + 5, y * n + 5
    a1 = w1.area(rx, ry, 3, 3, level=1); b1 = w1.area(rx + 3, ry, 3, 3, level=9)
    b2 = w2.area(rx + 3, ry, 3, 3, level=9); a2 = w2.area(rx, ry, 3, 3, level=1)
    assert a1.creatures == a2.creatures and b1.creatures == b2.creatures
    assert np.array_equal(a1.level_map, a2.level_map)
    # the level does not jump at the border, although one cell is level 1 and the other level 9
    seam = np.abs(a1.level_map[-1] - b1.level_map[0]).max()
    assert seam < 0.05
    assert abs(a1.level_map[a1.level_map.shape[0] // 2].mean() - b1.level_map[b1.level_map.shape[0] // 2].mean()) > 3
    # packs on the border are the same pack from both sides and are complete
    both = a1.packs().keys() & b1.packs().keys()
    S = cfg.chunk_size
    wild = w1.area(rx + 1, ry, 4, 3, level=0)            # a window across the border, pure wild level
    strip = lambda cs: sorted((c.species, c.x, c.y, c.z) for c in cs      # noqa: E731
                              if abs(c.x - (rx + 3) * S + 0.5) < 2 and ry * S + 8 <= c.y < (ry + 3) * S - 8)
    assert strip(a1.creatures + b1.creatures) == strip(wild.creatures)
    for g in both:
        members = a1.packs()[g] + b1.packs()[g]
        assert len({m.species for m in members}) == 1
        assert len(members) <= max(A.BY_KEY[members[0].species].group[1], fauna.MAX_HEADS)
    spots = [(c.x, c.y, c.z) for c in a1.creatures + b1.creatures]
    assert len(spots) == len(set(spots))


def test_fauna_closes_across_the_date_line():
    w = world()
    cfg = w.config
    f = w.fields
    ys = [y for y in range(cfg.height) if not f["ocean"][y, 0] or not f["ocean"][y, -1]] or [cfg.height // 2]
    ry = ys[len(ys) // 2] * cfg.region_tiles_per_world_tile
    west = w.area(cfg.region_width - 2, ry, 2, 2, level=0)
    east = w.area(0, ry, 2, 2, level=0)
    across = w.area(cfg.region_width - 2, ry, 4, 2, level=0)
    key = lambda cs: sorted((c.species, c.x, c.y, c.z, c.group) for c in cs)      # noqa: E731
    assert key(west.creatures + east.creatures) == key(across.creatures)
    assert all(0 <= c.x < cfg.world_voxels_x for c in across.creatures)
    assert np.abs(west.level_map[-1] - east.level_map[0]).max() < 0.05


# ------------------------------------------------------------- starter packs ----
def weak_packs(area):
    packs = {}
    for c in area.creatures:
        if fauna.is_starter(c):
            packs.setdefault(c.group, []).append(c)
    return packs


def test_start_cell_always_has_enough_weak_packs():
    w = world()
    f = w.fields
    places = [[Biome.FOREST_BROADLEAF, Biome.FOREST_CONIFER], [Biome.DESERT_SAND, Biome.DESERT_ROCK, Biome.BADLANDS],
              [Biome.TUNDRA, Biome.TAIGA]]
    tried = 0
    for biomes in places:
        if not (np.isin(f["biome"], [int(b) for b in biomes]) & (f["water"] == 0)).any():
            continue
        a = w.area_of_tile(*tile_of(w, biomes), 4, level=1)
        land = float((a.materials[np.arange(192)[:, None], np.arange(192)[None, :], a.surface + 1] == AIR).mean())
        if land < 0.5:
            continue
        tried += 1
        packs = weak_packs(a)
        assert len(packs) >= 8, (biomes, len(packs))
        for group, cs in packs.items():
            if group.startswith("starter:"):
                assert len(cs) >= A.BY_KEY[cs[0].species].group[0]
                assert all(edge_distance(a, c) >= fauna.EDGE_STRIP for c in cs)      # the seams stay as they are
        columns = [(c.x, c.y, c.z) for c in a.creatures]
        assert len(columns) == len(set(columns))
    assert tried


def test_starter_packs_only_in_tame_cells_and_switchable():
    w = world()
    for level in (0, 6):
        assert not any(c.group.startswith("starter:") for c in start_area(level).creatures)
    a = start_area(1)
    before = [c for c in a.creatures if not c.group.startswith("starter:")]
    again = w.area(a.rx, a.ry, a.width, a.height, level=1)
    assert [c.__dict__ for c in again.creatures] == [c.__dict__ for c in a.creatures]
    cfg = w.config
    try:
        w.config = cfg.with_(starter_packs=0)
        none = w.area(a.rx, a.ry, a.width, a.height, level=1)
    finally:
        w.config = cfg
    assert [c.__dict__ for c in none.creatures] == [c.__dict__ for c in before]      # they come on top, nothing moves


def test_high_land_is_varied_and_not_crowded(monkeypatch):
    pool = [("frost_giant", 8.0), ("frost_wyrm", 1.0), ("troll_berserker", 1.0)]
    assert fauna._varied(pool, 17) == [("frost_giant", 2.0), ("frost_wyrm", 1.0), ("troll_berserker", 1.0)]
    assert fauna._varied(pool[:2], 17) == pool[:2] and fauna._varied(pool, 5) == pool      # too few kinds; low land
    w = world()
    f = w.fields
    cold = np.argwhere(np.isin(f["biome"], [int(b) for b in (Biome.GLACIER, Biome.TUNDRA)]))
    for y, x in cold[:: max(1, len(cold) // 20)]:                        # not frost giants alone
        for level in (17, 20, 23):
            monsters = [(k, s) for k, s in fauna.tile_fauna(w, int(x), int(y), level) if not A.BY_KEY[k].benign]
            assert sum(A.BY_KEY[k].level >= level - fauna.VARIED_REACH for k, _ in monsters) >= 3
            assert max(s for _, s in monsters) <= 0.51 * sum(s for _, s in monsters)
    tile = tile_of(w, [Biome.FOREST_BROADLEAF, Biome.FOREST_CONIFER, Biome.GRASSLAND])

    def packs(level):
        a = w.area_of_tile(*tile, 4, level=level)
        return {c.group for c in a.creatures if c.layer == 0 and not A.BY_KEY[c.species].benign}
    thin = packs(20)
    monkeypatch.setattr(fauna, "CROWD", ((1, 1.0), (40, 1.0)))
    assert 0 < len(thin) < 0.5 * len(packs(20)) and thin <= packs(20)


def test_dangerous_waters_are_varied():
    pool = [("depth_dweller", 1e-9), ("rynjin", 1.0)]
    assert fauna._varied(pool, 17, water=True) == [("depth_dweller", 2.0), ("rynjin", 2.0)]
    assert fauna._varied(pool, 5, water=True) == pool and len(fauna._varied(pool[:1], 17, water=True)) == 1
    for place in ("river", "lake", "ocean"):
        assert sum(place in c.habitats and not c.benign for c in A.FAUNA) >= 2
