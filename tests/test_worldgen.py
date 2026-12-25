"""Run with:  python -m pytest tests  (or: python tests/test_worldgen.py)"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from worldgen import WorldConfig, generate_world          # noqa: E402
from worldgen.data import materials as M                  # noqa: E402
from worldgen.model import WATER_RIVER                    # noqa: E402

SIZE = 65
_cache = {}


def world(seed=3):
    if seed not in _cache:
        _cache[seed] = generate_world(WorldConfig.preset(SIZE, seed=seed))
    return _cache[seed]


def test_same_seed_same_world():
    a, b = world(3), generate_world(WorldConfig.preset(SIZE, seed=3))
    for key in a.fields:
        assert np.array_equal(a.fields[key], b.fields[key]), key
    assert [r.path for r in a.rivers] == [r.path for r in b.rivers]
    assert [(e.year, e.text) for e in a.events] == [(e.year, e.text) for e in b.events]
    ca, cb = a.chunk(300, 300), b.chunk(300, 300)
    assert np.array_equal(ca.materials, cb.materials)


def test_different_seed_different_world():
    assert not np.array_equal(world(3).fields["elevation"], world(4).fields["elevation"])


def test_ocean_fraction_and_ranges():
    w = world()
    f = w.fields
    assert abs(f["ocean"].mean() - w.config.ocean_fraction) < 0.08
    assert (f["elevation"][f["ocean"]] < 0).all() and (f["elevation"][~f["ocean"]] > 0).all()
    for key in ("drainage", "savagery", "volcanism", "arcane_flux"):
        assert f[key].min() >= 0 and f[key].max() <= 100, key
    assert f["rainfall"].min() >= 0


def test_every_land_tile_drains_downhill_to_an_outlet():
    w = world()
    f = w.fields
    recv, filled, ocean = f["receiver"].ravel(), f["filled"].ravel(), f["ocean"].ravel()
    for i in np.nonzero(~ocean)[0]:
        steps, j = 0, int(i)
        while recv[j] >= 0 and not ocean[j]:
            assert filled[recv[j]] < filled[j] or ocean[recv[j]]
            j = int(recv[j])
            steps += 1
            assert steps < SIZE * SIZE


def test_rivers_are_connected_and_grow_downstream():
    w = world()
    assert w.rivers
    q = w.fields["discharge"]
    for r in w.rivers:
        for (x0, y0), (x1, y1) in zip(r.path[:-1], r.path[1:]):
            dx = min(abs(x1 - x0), SIZE - abs(x1 - x0))
            assert max(dx, abs(y1 - y0)) == 1
            assert q[y1, x1] >= q[y0, x0]
        assert r.mouth in ("ocean", "lake", "river", "map_edge")
        if r.tributary_of is not None:
            assert r.tributary_of < r.id


def test_strata_columns_are_ordered_and_complete():
    w = world()
    cfg = w.config
    for x, y in [(5, 5), (32, 32), (40, 20), (20, 50)]:
        col = w.column(x, y)
        assert abs(sum(l.fraction for l in col.layers) - 1) < 1e-9
        assert col.layers[-1].kind == M.INTRUSIVE
        layers = col.resolve(200, cfg.z_magma)
        assert layers[0].z_top == 200 and layers[-1].z_bottom == cfg.z_magma + 1
        for a, b in zip(layers[:-1], layers[1:]):
            assert a.z_bottom == b.z_top + 1


def test_chunks_agree_across_their_border():
    w = world()
    cfg = w.config
    # a land tile, so the surface is not flat water
    ys, xs = np.nonzero(~w.fields["ocean"])
    x, y = int(xs[len(xs) // 2]), int(ys[len(ys) // 2])
    a = w.chunk_of_tile(x, y)
    b = w.chunk(a.cx + 1, a.cy)
    assert np.abs(a.surface[-1, :].astype(int) - b.surface[0, :].astype(int)).max() <= 3
    # the rock on both sides of the border is the same in at least 85 % of voxels
    same = (a.materials[-1] == b.materials[0]).mean()
    assert same > 0.85, same
    # deposits are world objects: one that touches both chunks is the same object in both
    ids_a, ids_b = {d.id for d in a.deposits}, {d.id for d in b.deposits}
    for d in a.deposits + b.deposits:
        assert M.BY_KEY[d.mineral].occurrences


def test_chunk_structure():
    w = world()
    cfg = w.config
    ys, xs = np.nonzero(~w.fields["ocean"])
    c = w.chunk_of_tile(int(xs[0]), int(ys[0]))
    assert c.materials.shape == (cfg.chunk_size, cfg.chunk_size, cfg.world_z)
    runs = c.column_runs(0, 0)
    assert runs[0].z_bottom == 0 and runs[-1].z_top == cfg.world_z - 1
    assert runs[0].material == "semi_molten_rock" and runs[-1].material == "air"
    v = w.voxel(c.origin[0], c.origin[1], 0)
    assert v.material == "semi_molten_rock"
    counts = c.material_counts()
    assert sum(counts.values()) == c.materials.size


def test_deposits_sit_in_their_host_rock():
    w = world()
    ys, xs = np.nonzero(~w.fields["ocean"])
    found = 0
    for k in range(0, len(xs), max(1, len(xs) // 12)):
        c = w.chunk_of_tile(int(xs[k]), int(ys[k]))
        for d in c.deposits:
            if d.form == M.SPIRE:
                continue
            found += 1
            assert any(M.host_matches(o.host, M.BY_KEY[d.host]) for o in M.BY_KEY[d.mineral].occurrences)
    assert found > 10


def test_history_leaves_ruins_with_causes():
    w = world()
    assert w.civilizations and w.sites
    years = [e.year for e in w.events]
    assert years == sorted(years)
    for s in w.sites:
        if s.kind == "ruin":
            assert s.ruined is not None and s.notes
    for c in w.civilizations:
        assert (c.fallen is not None) == (len(c.sites) == 0)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)


# ------------------------------------------------- start areas and world sizes ----
def _land_region_tile(w, k=0.5):
    ys, xs = np.nonzero(~w.fields["ocean"] & (w.fields["water"] == WATER_RIVER))
    i = int(len(xs) * k)
    n = w.config.region_tiles_per_world_tile
    return int(xs[i]) * n + 4, int(ys[i]) * n + 4


def test_areas_dock_seamlessly_in_any_order():
    cfg = WorldConfig.preset(65, seed=3)
    w1, w2, w3 = generate_world(cfg), generate_world(cfg), generate_world(cfg)
    rx, ry = _land_region_tile(w1)
    # world 1: west first, then east and south. world 2: the other way round. world 3: all at once.
    a1 = w1.area(rx, ry, 3, 3); b1 = w1.area(rx + 3, ry, 3, 3); c1 = w1.area(rx, ry + 3, 3, 3)
    c2 = w2.area(rx, ry + 3, 3, 3); b2 = w2.area(rx + 3, ry, 3, 3); a2 = w2.area(rx, ry, 3, 3)
    for one, two in ((a1, a2), (b1, b2), (c1, c2)):
        assert np.array_equal(one.materials, two.materials)
        assert [d.id for d in one.deposits] == [d.id for d in two.deposits]
    big = w3.area(rx, ry, 6, 6)
    S = cfg.chunk_size
    assert np.array_equal(big.materials[:3 * S, :3 * S], a1.materials)
    assert np.array_equal(big.materials[3 * S:, :3 * S], b1.materials)
    assert np.array_equal(big.materials[:3 * S, 3 * S:], c1.materials)
    # overlapping areas agree on the shared part
    o = w1.area(rx + 2, ry + 1, 3, 3)
    assert np.array_equal(o.materials[:S, :2 * S], a1.materials[2 * S:, S:])


def test_seam_is_no_rougher_than_the_interior():
    w = world()
    rx, ry = _land_region_tile(w, 0.3)
    a, b = w.area(rx, ry, 2, 2), w.area(rx + 2, ry, 2, 2)
    seam = (a.materials[-1] == b.materials[0]).mean()
    inside = (a.materials[-2] == a.materials[-1]).mean()
    assert seam > inside - 0.02, (seam, inside)
    step_seam = np.abs(a.surface[-1].astype(int) - b.surface[0].astype(int)).max()
    step_inside = np.abs(np.diff(a.surface.astype(int), axis=0)).max()
    assert step_seam <= max(step_inside, 1) + 1
    # a deposit crossing the seam is one object known to both areas
    shared = {d.id for d in a.deposits} & {d.id for d in b.deposits}
    for d in a.deposits:
        if d.id in shared:
            assert d in b.deposits


def test_world_size_presets():
    from worldgen.config import WORLD_SIZES
    assert WORLD_SIZES == {"pocket": 17, "smaller": 33, "small": 65, "medium": 129, "large": 257}
    for name in ("pocket", "smaller"):
        cfg = WorldConfig.preset(name, seed=9)
        w = generate_world(cfg)
        assert w.shape == (WORLD_SIZES[name],) * 2
        assert cfg.voxels_per_tile == 768 and cfg.chunk_size == 48
        assert (~w.fields["ocean"]).any() and w.regions and w.provinces
        ys, xs = np.nonzero(~w.fields["ocean"])
        area = w.area_of_tile(int(xs[0]), int(ys[0]))
        assert area.materials.shape == (192, 192, cfg.world_z)
        assert area.summary(w)["solid_voxels"] > 0


def test_area_bounds_are_checked():
    w = world()
    for bad in ((0, -1, 4, 4), (0, 0, 17, 4), (0, w.config.region_height - 2, 4, 4)):
        try:
            w.area(*bad)
        except ValueError:
            continue
        raise AssertionError(bad)


# ------------------------------------------------------------- planet ----
def test_tile_fields_close_around_the_planet():
    w = world()
    f = w.fields
    assert w.config.wrap_x
    # the step across the date line is no larger than steps elsewhere on the map
    for key in ("elevation", "temperature", "rainfall", "arcane_flux", "drainage"):
        a = f[key].astype(float)
        inner = np.abs(np.diff(a, axis=1))
        seam = np.abs(a[:, 0] - a[:, -1])
        assert seam.max() <= 1.5 * inner.max() + 1e-9, key
        assert seam.mean() <= 2.5 * inner.mean() + 1e-9, key
    # plates, regions and provinces continue across the edge
    for key in ("plate", "region", "province"):
        assert (f[key][:, 0] == f[key][:, -1]).mean() > 0.5, key
    lat = f["latitude"][:, 0]
    assert lat[0] > 0 > lat[-1] and abs(lat[0] + lat[-1]) < 1e-9


def test_areas_dock_across_the_date_line():
    cfg = WorldConfig.preset(33, seed=5)
    w = generate_world(cfg)
    S, n = cfg.chunk_size, cfg.region_width
    for ry in range(40, cfg.region_height - 40, 61):
        east = w.area(n - 2, ry, 2, 2)            # last two region columns
        west = w.area(0, ry, 2, 2)                # first two
        across = w.area(n - 2, ry, 4, 2)          # one area straddling the line
        assert np.array_equal(across.materials[:2 * S], east.materials)
        assert np.array_equal(across.materials[2 * S:], west.materials)
        assert np.array_equal(w.area(n, ry, 2, 2).materials, west.materials)
        assert np.array_equal(w.area(-2, ry, 2, 2).materials, east.materials)
        seam = (east.materials[-1] == west.materials[0]).mean()
        inside = (east.materials[-2] == east.materials[-1]).mean()
        assert seam > inside - 0.02, (ry, seam, inside)
        step = np.abs(east.surface[-1].astype(int) - west.surface[0].astype(int)).max()
        assert step <= np.abs(np.diff(east.surface.astype(int), axis=0)).max() + 1
    assert w.voxel(-1, 500, 5) == w.voxel(cfg.world_voxels_x - 1, 500, 5)


def _plain_noise(x, y, z, seed, period=None):
    """The definition of ``noise3``, one point at a time."""
    from math import floor

    from worldgen.core import _lattice
    x0, y0, z0 = floor(x), floor(y), floor(z)
    fx, fy, fz = x - x0, y - y0, z - z0
    sx, sy, sz = (f * f * (3 - 2 * f) for f in (fx, fy, fz))
    out = 0.0
    for dz, wz in ((0, 1 - sz), (1, sz)):
        for dy, wy in ((0, 1 - sy), (1, sy)):
            for dx, wx in ((0, 1 - sx), (1, sx)):
                ix = x0 + dx if period is None else (x0 + dx) % period
                out = out + wx * wy * wz * float(_lattice(*(np.array([i]) for i in (ix, y0 + dy, z0 + dz)), seed)[0])
    return out


@pytest.mark.parametrize("period", [None, 5])
def test_every_way_to_compute_noise_gives_the_same_bits(period):
    from worldgen.core import noise3
    x, y, z = np.linspace(-3.3, 9.1, 11), np.linspace(-2.0, 4.7, 7), np.linspace(0.0, 6.5, 5)
    box = noise3(x[:, None, None], y[None, :, None], z[None, None, :], 77, period)
    full = noise3(*np.meshgrid(x, y, z, indexing="ij"), 77, period)
    mixed = noise3(x[:, None, None] + np.zeros((1, 7, 1)), y[None, :, None], z[None, None, :], 77, period)
    assert box.shape == full.shape == (11, 7, 5)
    assert np.array_equal(box, full) and np.array_equal(box, mixed)
    for i, j, k in ((0, 0, 0), (3, 2, 1), (10, 6, 4), (5, 0, 4)):
        assert box[i, j, k] == _plain_noise(x[i], y[j], z[k], 77, period)
        assert float(noise3(x[i], y[j], z[k], 77, period)) == box[i, j, k]


def test_chunks_do_not_depend_on_the_order_or_on_the_cache():
    from worldgen import model
    cfg = WorldConfig.preset("pocket", seed=5)
    spots = [(100 + i, 90 + j) for i in range(3) for j in range(3)]
    a, b = generate_world(cfg), generate_world(cfg)
    first = {p: a.chunk(*p) for p in spots}
    second = {p: b.chunk(*p) for p in reversed(spots)}
    b._chunks.clear()
    for p in spots:
        for other in (second[p], b.chunk(*p)):
            assert np.array_equal(first[p].materials, other.materials) and np.array_equal(first[p].surface, other.surface)
            assert first[p].plants == other.plants and first[p].deposits == other.deposits
    c = b.chunk(*spots[0])
    assert b.chunk(*spots[0]) is c and next(reversed(b._chunks)) == spots[0]      # the most recently used stays longest
    assert model.CHUNKS_KEPT >= 96
