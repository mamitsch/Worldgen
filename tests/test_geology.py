"""Deeper geology: mineral balance, groundwater, river levels, flora, surface resources.

Run with:  python -m pytest tests/test_geology.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen import balance, voxel                       # noqa: E402
from worldgen.core import components                      # noqa: E402
from worldgen.data import flora as F                      # noqa: E402
from worldgen.data import materials as M                  # noqa: E402
from worldgen.model import WATER_LAKE, WATER_RIVER        # noqa: E402
from worldgen.stages.biomes import Biome                  # noqa: E402

SIZE = 65
_cache = {}
AIR, WATER, ICE = M.mid("air"), M.mid("water"), M.mid("ice")


def world(seed=3):
    if seed not in _cache:
        _cache[seed] = generate_world(WorldConfig.preset(SIZE, seed=seed))
    return _cache[seed]


def river_areas(w, n=6, size=3):
    """Start areas centred on river tiles that are neither lake nor coast."""
    f = w.fields
    ok = (f["water"] == WATER_RIVER) & (f["elevation"] > 120)
    ys, xs = np.nonzero(ok)
    out = []
    for k in np.linspace(0, len(xs) - 1, n).astype(int):
        key = ("area", w.config.seed, int(xs[k]), int(ys[k]), size)
        if key not in _cache:
            _cache[key] = w.area_of_tile(int(xs[k]), int(ys[k]), size)
        out.append(_cache[key])
    return out


# ------------------------------------------------------------------ rivers ----
def test_water_level_never_rises_downstream():
    w = world()
    f = w.fields
    level, recv, ocean = f["water_level"].ravel(), f["receiver"].ravel(), f["ocean"].ravel()
    for i in np.nonzero(~ocean)[0]:
        j = int(recv[i])
        if j >= 0:
            assert level[j] <= level[i]
    assert (level[ocean] == 0).all()
    for r in w.rivers:
        assert len(r.levels) == len(r.path)
        assert all(b <= a for a, b in zip(r.levels[:-1], r.levels[1:])), r.name
    # every segment falls or stays level, and the last one of a river that reaches the sea ends at sea level
    to_sea = 0
    for (x0, y0, x1, y1, q, l0, l1) in {s for segs in w.river_segments.values() for s in segs}:
        assert l1 <= l0
        if f["ocean"][int(y1), int(x1) % SIZE]:
            assert l1 == 0
            to_sea += 1
    assert to_sea


def test_river_water_surface_falls_step_by_step_in_the_voxels():
    w = world()
    seen = 0
    for area in river_areas(w):
        lvl, surf, mat = area.river_level, area.surface, area.materials
        cols = lvl >= 0
        if not cols.any():
            continue
        seen += 1
        xs, ys = np.nonzero(cols)
        for x, y in zip(xs.tolist(), ys.tolist()):
            column = mat[x, y]
            # water fills the channel from the bed exactly up to the river's level
            assert surf[x, y] < lvl[x, y]
            assert np.isin(column[surf[x, y] + 1:lvl[x, y] + 1], (WATER, ICE)).all()
            assert column[lvl[x, y] + 1] == AIR and column[surf[x, y]] not in (AIR, WATER)
        # neighbouring river columns differ by at most one level: rapids, never a wall of water
        for axis in (0, 1):
            a = lvl[:-1] if axis == 0 else lvl[:, :-1]
            b = lvl[1:] if axis == 0 else lvl[:, 1:]
            both = (a >= 0) & (b >= 0)
            assert np.abs(a - b)[both].max(initial=0) <= 1
        # the banks hold the water: dry ground next to the river is at least as high as the water
        pad = np.pad(surf, 1, mode="edge")
        padl = np.pad(lvl, 1, mode="constant", constant_values=-2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ns = pad[1 + dx:1 + dx + surf.shape[0], 1 + dy:1 + dy + surf.shape[1]]
            nl = padl[1 + dx:1 + dx + surf.shape[0], 1 + dy:1 + dy + surf.shape[1]]
            dry_neighbour = cols & (nl == -1)
            leak = dry_neighbour & (ns < lvl)
            # open water (a lake or the sea at the mouth) may lie lower; dry land may not
            shifted = np.roll(np.roll(mat, -dx, axis=0), -dy, axis=1)
            nwet = np.take_along_axis(shifted, np.minimum(ns + 1, mat.shape[2] - 1)[:, :, None].astype(np.intp), axis=2)[:, :, 0]
            assert not (leak & ~np.isin(nwet, (WATER, ICE))).any()
        # every stretch of water at one level touches a lower stretch (or leaves the area): no trapped pools
        labels, comps = components(np.where(cols, lvl, -1), by_value=True)
        lowest = lvl[cols].min()
        W_, H_ = lvl.shape
        for tiles in comps:
            xs2 = np.array([t[1] for t in tiles])     # components() returns (col, row) of the array
            ys2 = np.array([t[0] for t in tiles])
            here = lvl[xs2[0], ys2[0]]
            if here < 0 or here == lowest:
                continue
            ok = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = xs2 + dx, ys2 + dy
                outside = (nx < 0) | (nx >= W_) | (ny < 0) | (ny >= H_)
                nb = lvl[np.clip(nx, 0, W_ - 1), np.clip(ny, 0, H_ - 1)]
                ok |= bool(outside.any()) or bool(((nb >= 0) & (nb < here)).any())
            assert ok, (area.rx, area.ry, here)
    assert seen >= 3


# ------------------------------------------------------------- groundwater ----
def test_aquifers_on_the_world_map():
    w = world()
    f = w.fields
    assert w.aquifers and set(np.unique(f["aquifer"])) <= {0, 1, 2}
    has = f["aquifer"] > 0
    assert 0.1 < has[~f["ocean"]].mean() < 0.9
    assert not has[f["ocean"]].any() and not has[f["biome"] == int(Biome.GLACIER)].any()
    light, heavy = (f["aquifer"] == 1).sum(), (f["aquifer"] == 2).sum()
    assert heavy < light                                   # as in Dwarf Fortress most aquifers are light
    for key in np.unique(f["aquifer_host"][has]):
        assert M.POROSITY[M.BY_ID[int(key)].key] > 0
    assert sum(a.tiles for a in w.aquifers) == int(has.sum())
    for a in w.aquifers:
        assert a.kind in ("soil", "bedrock", "karst") and M.POROSITY[a.host] > 0
    # the water table is shallow along rivers and deep under dry country
    table = f["water_table"]
    assert table[f["water"] == WATER_RIVER].mean() < table[~f["ocean"] & (f["moisture"] < 20)].mean()
    t = w.tile(*w.rivers[0].path[0])
    assert t.aquifer in ("none", "light", "heavy") and t.water_table_z >= 0


def test_aquifer_voxels_are_porous_ground_below_the_water_table():
    w = world()
    f = w.fields
    ys, xs = np.nonzero(f["aquifer"] > 0)
    found = 0
    for k in (len(xs) // 5, len(xs) // 2, 4 * len(xs) // 5):
        area = w.area_of_tile(int(xs[k]), int(ys[k]), 2)
        assert (area.water_table <= area.surface).all() or (area.river_level >= 0).any()
        mask = area.aquifer_mask()
        zz = np.arange(mask.shape[2])[None, None, :]
        assert voxel._POROUS[area.materials[mask]].all()
        assert (zz <= area.water_table[:, :, None])[mask].all()
        assert not mask[area.aquifer == 0].any()
        info = area.aquifer_summary()
        assert info["voxels"] == int(mask.sum())
        found += info["voxels"]
    assert found > 0
    # dry land columns never carry their water table above the ground
    area = w.area_of_tile(int(xs[len(xs) // 2]), int(ys[len(xs) // 2]), 2)
    dry = area.river_level < 0
    assert (area.water_table[dry] <= np.maximum(area.surface[dry], w.config.z_sea) + 12).all()


# ------------------------------------------------------------------- flora ----
def test_vegetation_follows_the_biomes():
    w = world()
    f = w.fields
    b = f["biome"]
    forest = np.isin(b, [int(Biome.FOREST_BROADLEAF), int(Biome.JUNGLE), int(Biome.TAIGA), int(Biome.FOREST_CONIFER)])
    barren = np.isin(b, [int(Biome.GLACIER), int(Biome.DESERT_SAND), int(Biome.DESERT_ROCK), int(Biome.TUNDRA)])
    assert f["vegetation"].min() >= 0 and f["vegetation"].max() <= 100
    assert f["tree_cover"][forest].mean() > 50 > 15 > f["tree_cover"][barren].mean()
    assert (f["vegetation"][f["ocean"]] == 0).all()
    ys, xs = np.nonzero(forest)
    flora = w.flora(int(xs[0]), int(ys[0]))
    assert flora["tree"] and abs(sum(s for _, s in flora["tree"]) - 1) < 0.01
    name = Biome(int(b[ys[0], xs[0]])).name.lower()
    for key, _ in flora["tree"] + flora["undergrowth"]:
        assert name in F.BY_KEY[key].habitats
    # aligned and arcane species only grow where the land allows them
    for y, x in zip(*np.nonzero(~f["ocean"])):
        if (x + y) % 7:
            continue
        for key, _ in sum(w.flora(int(x), int(y)).values(), []):
            assert F.eligible(F.BY_KEY[key], float(f["arcane_flux"][y, x]), int(f["alignment"][y, x]))


def test_plants_stand_on_solid_ground_and_caves_have_their_own_flora():
    w = world()
    f = w.fields
    cfg = w.config
    ys, xs = np.nonzero(np.isin(f["biome"], [int(Biome.FOREST_BROADLEAF), int(Biome.JUNGLE)]) & (f["water"] == 0))
    area = w.area_of_tile(int(xs[len(xs) // 2]), int(ys[len(xs) // 2]), 3)
    assert area.plants
    mat = area.materials
    layers = {0: 0, 1: 0, 2: 0, 3: 0}
    spots = set()
    for p in area.plants:
        lx, ly = p.x - area.origin[0], p.y - area.origin[1]
        assert mat[lx, ly, p.z] == AIR
        assert mat[lx, ly, p.z - 1] not in voxel._FLUIDS
        assert (lx, ly, p.z) not in spots
        spots.add((lx, ly, p.z))
        sp = F.BY_KEY[p.species]
        assert sp.kind == p.kind
        layers[p.layer] += 1
        if p.layer == 0:
            assert p.z == area.surface[lx, ly] + 1
            assert not any(h.startswith("cavern") for h in sp.habitats)
            if p.kind == F.TREE:
                assert voxel._IS_SOIL[mat[lx, ly, p.z - 1]]
        else:
            assert p.z < area.surface[lx, ly] and f"cavern{p.layer}" in sp.habitats
            assert p.species in w.caverns[p.layer - 1].flora
    assert all(n > 0 for n in layers.values()), layers
    trees = sum(1 for p in area.plants if p.layer == 0 and p.kind == F.TREE)
    assert trees > 0.02 * area.surface.size          # a forest, not a few lone trees
    assert sum(area.plant_counts().values()) == len(area.plants)
    # the three cavern layers differ, and so do two worlds
    assert set(w.caverns[0].flora) != set(w.caverns[2].flora)
    assert all(c.flora for c in w.caverns)
    # a desert is nearly bare
    ys, xs = np.nonzero(np.isin(f["biome"], [int(Biome.DESERT_SAND), int(Biome.DESERT_ROCK), int(Biome.GLACIER)]))
    if len(xs):
        bare = w.area_of_tile(int(xs[len(xs) // 2]), int(ys[len(xs) // 2]), 2)
        assert sum(1 for p in bare.plants if p.layer == 0) < 0.25 * trees


# ------------------------------------------------------------ seamlessness ----
def test_new_layers_dock_seamlessly_in_any_order():
    cfg = WorldConfig.preset(SIZE, seed=3)
    w1, w2 = generate_world(cfg), generate_world(cfg)
    ys, xs = np.nonzero(~w1.fields["ocean"] & (w1.fields["water"] == WATER_RIVER))
    n = cfg.region_tiles_per_world_tile
    rx, ry = int(xs[len(xs) // 2]) * n + 5, int(ys[len(xs) // 2]) * n + 5
    a1 = w1.area(rx, ry, 2, 2); b1 = w1.area(rx + 2, ry, 2, 2)
    b2 = w2.area(rx + 2, ry, 2, 2); a2 = w2.area(rx, ry, 2, 2)
    big = w2.area(rx, ry, 4, 2)
    S = cfg.chunk_size
    for one, two, sl in ((a1, a2, slice(0, 2 * S)), (b1, b2, slice(2 * S, 4 * S))):
        for key in ("water_table", "aquifer", "river_level", "surface"):
            assert np.array_equal(getattr(one, key), getattr(two, key)), key
            assert np.array_equal(getattr(one, key), getattr(big, key)[sl]), key
        assert one.plants == two.plants
        assert [d.id for d in one.deposits] == [d.id for d in two.deposits]
    assert a1.plants + b1.plants == big.plants or sorted(map(repr, a1.plants + b1.plants)) == sorted(map(repr, big.plants))
    # the water table and the river do not jump at the seam
    for key in ("water_table",):
        seam = np.abs(getattr(a1, key)[-1].astype(int) - getattr(b1, key)[0].astype(int)).max()
        inside = np.abs(np.diff(getattr(a1, key).astype(int), axis=0)).max()
        assert seam <= inside + 1, key
    la, lb = a1.river_level[-1], b1.river_level[0]
    both = (la >= 0) & (lb >= 0)
    assert np.abs(la - lb)[both].max(initial=0) <= 1


# ---------------------------------------------------------------- minerals ----
def test_mineral_balance_matches_the_targets():
    worlds = [world(3), world(4)]
    rows, info = balance.report(worlds, 160)
    assert 0.3 < info["richness"] < 0.65
    by = {r["mineral"]: r for r in rows}
    for r in rows:
        if r["target"] >= 0.03:                      # common minerals: enough samples to compare
            assert 0.5 < r["share"] / r["target"] < 2.0, r
    assert sum(1 for r in rows if r["deposits"]) >= len(rows) - 6
    iron = sum(by[k]["share"] for k in ("hematite", "limonite", "magnetite"))
    assert iron > 5 * by["native_gold"]["share"] > 0
    assert by["hematite"]["share"] > by["native_silver"]["share"] > by["diamond"]["share"]
    # worth and abundance run against each other: the ten rarest are worth more than the ten commonest
    order = sorted(rows, key=lambda r: -r["target"])
    assert np.mean([r["value"] for r in order[-10:]]) > 3 * np.mean([r["value"] for r in order[:10]])
    table = __import__("worldgen.data.balance_table", fromlist=["SUITABILITY"]).SUITABILITY
    assert set(table) == {m.key for m in M.DEPOSIT_MATERIALS}


def test_minerals_respect_depth_flux_and_alignment():
    w = world()
    cfg = w.config
    cells = balance.sample_cells(w, 220)
    voxel.load_deposit_cells(w, cells)
    deps = [d for key in cells for d in w._deposit_cells[key]]
    assert len(deps) > 300
    gx, gy, z = (np.array([d.center[a] for d in deps]) for a in range(3))
    hosts, depth = voxel._hosts_depth(w, gx, gy, z)
    tx, ty = voxel.owning_tile(w, gx, gy)
    by: dict[str, list[float]] = {}
    for d, host, dep, x, y in zip(deps, hosts, depth, tx, ty):
        m = M.BY_KEY[d.mineral]
        assert host == d.host
        assert any(M.host_matches(o.host, M.BY_KEY[host]) for o in m.occurrences)
        assert w.fields["arcane_flux"][y, x] >= m.min_flux
        assert m.alignment is None or m.alignment == w.fields["alignment"][y, x]
        by.setdefault(d.mineral, []).append(float(dep))
    shallow = [v for k in ("lignite", "bauxite", "gypsum", "limonite") for v in by.get(k, [])]
    deep = [v for k in ("cassiterite", "topaz", "native_platinum", "diamond", "ruby") for v in by.get(k, [])]
    assert shallow and deep and np.mean(shallow) + 0.15 < np.mean(deep)
    assert np.mean([v <= 0.42 for v in shallow]) > 0.85


def test_scarcity_and_richness_are_configurable():
    base = world(3)
    poor = generate_world(base.config.with_(mineral_richness=0.2), until="geology")
    cells = balance.sample_cells(base, 60)
    n = []
    for w in (base, poor):
        voxel.load_deposit_cells(w, cells)
        n.append(sum(len(w._deposit_cells[k]) for k in cells))
    assert n[1] < 0.6 * n[0]


# ------------------------------------------------------- surface resources ----
def test_surface_lenses_and_placers():
    w = world()
    f = w.fields
    cfg = w.config
    lenses, placers = [], []
    for area in river_areas(w, 6):
        for res in area.surface_resources():
            assert res["kind"] in ("lens", "placer", "outcrop") and res["mineral"] in M.BY_KEY
        lenses += [(area, d) for d in area.deposits if d.form == M.LENS]
    # placers are rare: look them up from the river segments and open the ground around each
    S = cfg.chunk_size
    expected = []
    for seg in sorted({s for segs in w.river_segments.values() for s in segs}):
        if f["ocean"][int(seg[3]), int(seg[2]) % SIZE] or f["lake"][int(seg[1]), int(seg[0])] >= 0:
            continue
        expected += [d for d, _ in voxel.placers_of_segment(w, seg)]
    assert len(expected) >= 5
    for d in expected[:8]:
        area = w.area(d.center[0] // S - 1, d.center[1] // S - 1, 3, 3)
        placers += [(area, p) for p in area.deposits if p.id == d.id]
        assert all(p == d for p in area.deposits if p.id == d.id)
    assert lenses and len(placers) >= 5
    lens_minerals = {m for m, _, _ in M.SURFACE_LENSES}
    for area, d in lenses:
        assert d.mineral in lens_minerals and M.BY_KEY[d.host].cls == M.SOIL
        mid = M.mid(d.mineral)
        if any(o.mineral == d.mineral and o.id != d.id and abs(o.center[0] - d.center[0]) <= 40
               and abs(o.center[1] - d.center[1]) <= 40 for o in area.deposits):
            continue        # an ordinary deposit of the same mineral lies right below; its voxels are not the lens
        xs, ys, zs = np.nonzero(area.materials == mid)
        near = (np.abs(xs + area.origin[0] - d.center[0]) <= 14) & (np.abs(ys + area.origin[1] - d.center[1]) <= 14)
        # a lens is a thin sheet at the surface (rivers may have cut into it, never buried it deep)
        assert near.any()
        assert (zs[near] >= area.surface[xs[near], ys[near]] - 4).all()
    placer_minerals = {m for m, _, _ in M.PLACERS}
    for area, d in placers:
        assert d.mineral in placer_minerals and d.host in ("sand", "gravel")
        mid = M.mid(d.mineral)
        lx, ly = d.center[0] - area.origin[0], d.center[1] - area.origin[1]
        x0, x1, y0, y1 = max(0, lx - 45), lx + 45, max(0, ly - 45), ly + 45
        sub = area.materials[x0:x1, y0:y1]
        xs, ys, zs = np.nonzero(sub == mid)
        river = area.river_level[x0:x1, y0:y1]
        in_bed = river[xs, ys] >= 0
        assert in_bed.any()                         # the nugget gravel lies under the river
        assert (zs[in_bed] < river[xs[in_bed], ys[in_bed]]).all()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
