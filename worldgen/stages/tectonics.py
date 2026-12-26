"""Stage 1 - plate tectonics: plates, boundaries, raw elevation, volcanism.

Plates are grown by randomised flood fill (as in Red Blob Games' planet
generator). Elevation comes from each plate's crust type plus uplift where
plates collide: continent/continent builds high ranges, ocean under continent
builds a coastal range with a trench and volcanic arc, diverging plates open
rifts and mid-ocean ridges.
"""
from __future__ import annotations

import math

import numpy as np

from ..core import components, mix, normalize, pad_grid, py_rng
from ..core import blur as _blur, grid_fbm as _grid_fbm
from ..model import Plate, Volcano, World
from ..names import make_name


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    rng = py_rng(cfg.seed, "tectonics")
    wrap = cfg.wrap_x

    def blur(a, passes=1):
        return _blur(a, passes, wrap)

    def grid_fbm(h, w, seed, cells=6.0, octaves=5):
        return _grid_fbm(h, w, seed, cells, octaves, wrap)

    # --- grow plates -------------------------------------------------------
    plate = np.full((H, W), -1, dtype=np.int32)
    frontier: list[tuple[int, int, int]] = []
    seeds = set()
    while len(seeds) < cfg.n_plates:
        seeds.add((rng.randrange(H), rng.randrange(W)))
    for pid, (y, x) in enumerate(sorted(seeds)):
        plate[y, x] = pid
        frontier.append((y, x, pid))
    while frontier:
        i = rng.randrange(len(frontier))
        frontier[i], frontier[-1] = frontier[-1], frontier[i]
        y, x, pid = frontier.pop()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if wrap:
                nx %= W
            if 0 <= ny < H and 0 <= nx < W and plate[ny, nx] == -1:
                plate[ny, nx] = pid
                frontier.append((ny, nx, pid))

    areas = np.bincount(plate.ravel(), minlength=cfg.n_plates)
    order = list(range(cfg.n_plates))
    rng.shuffle(order)
    # Continents drift apart as often as they collide: plates that do not touch a continent
    # already chosen are preferred, so a world gets several landmasses instead of one.
    pw = pad_grid(plate, 1, wrap)
    touching: dict[int, set[int]] = {pid: set() for pid in range(cfg.n_plates)}
    for dy, dx in ((0, 1), (1, 0)):
        a, b = pw[1:1 + H, 1:1 + W], pw[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
        for p, q in set(zip(a[a != b].tolist(), b[a != b].tolist())):
            touching[p].add(q)
            touching[q].add(p)
    continental, acc, target = set(), 0, cfg.continental_fraction * H * W
    for apart in (True, False):
        for pid in order:
            if acc >= target or pid in continental:
                continue
            if apart and (touching[pid] & continental or acc + int(areas[pid]) > 1.15 * target):
                continue
            continental.add(pid)
            acc += int(areas[pid])
    plates = []
    for pid in range(cfg.n_plates):
        ang, speed = rng.uniform(0, 2 * math.pi), rng.uniform(0.3, 1.0)
        cont = pid in continental
        plates.append(Plate(pid, "continental" if cont else "oceanic",
                            (round(math.cos(ang) * speed, 3), round(math.sin(ang) * speed, 3)),
                            round(rng.uniform(0.15, 0.4) if cont else rng.uniform(-0.6, -0.35), 3), int(areas[pid])))
    world.plates = plates

    vx = np.array([p.velocity[0] for p in plates])[plate]
    vy = np.array([p.velocity[1] for p in plates])[plate]
    is_cont = np.array([p.kind == "continental" for p in plates])[plate]
    base = np.array([p.base_elevation for p in plates])[plate]

    # --- classify boundaries ----------------------------------------------
    uplift = np.zeros((H, W))
    volc = np.zeros((H, W))
    pp = pad_grid(plate, 1, wrap)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nb = pp[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
        differ = nb != plate
        nvx = np.array([p.velocity[0] for p in plates])[nb]
        nvy = np.array([p.velocity[1] for p in plates])[nb]
        ncont = np.array([p.kind == "continental" for p in plates])[nb]
        conv = ((vx - nvx) * dx + (vy - nvy) * dy) * differ     # >0: closing, <0: opening
        c, d = np.clip(conv, 0, None), np.clip(-conv, 0, None)
        cc, co, oc, oo = is_cont & ncont, is_cont & ~ncont, ~is_cont & ncont, ~is_cont & ~ncont
        uplift += c * (1.0 * cc + 0.8 * co - 0.5 * oc + 0.45 * oo)
        uplift += d * (-0.35 * cc - 0.1 * (co | oc) + 0.2 * oo)
        volc += c * (0.9 * co + 0.2 * oc + 0.8 * oo) + d * (0.5 * cc + 0.4 * oo)

    # ranges vary along their length and spread sideways
    spread = max(2, W // 40)
    uplift *= 0.4 + 1.2 * grid_fbm(H, W, mix(cfg.seed, "uplift_var"), cells=10, octaves=3)
    peak = float(np.abs(uplift).max()) or 1.0
    wide = blur(uplift, spread)
    wide *= peak / (float(np.abs(wide).max()) or 1.0)
    stress = normalize(blur(np.abs(uplift), spread))

    raw = blur(base, max(2, W // 30)) + 1.25 * wide + 0.3 * blur(uplift, 1) / peak
    raw += (grid_fbm(H, W, mix(cfg.seed, "relief"), cells=7, octaves=6) - 0.5) * 0.55
    if cfg.ocean_edges:
        yy, xx = np.mgrid[0:H, 0:W]
        edge = np.minimum(yy, H - 1 - yy) / (H * 0.12)        # polar seas on a planet
        if not wrap:
            edge = np.minimum(edge, np.minimum(xx, W - 1 - xx) / (W * 0.12))
        raw -= 0.9 * np.clip(1 - edge, 0, 1) ** 2

    # --- sea level and metres ---------------------------------------------
    sea = float(np.quantile(raw, cfg.ocean_fraction))
    hi = float(np.quantile(raw, 0.997))                          # the top 0.3 % are capped as the highest summits
    land = raw > sea
    # Oceans are not bowls: a shallow shelf fringes the land, a steep continental slope drops
    # to the abyssal plain, and only trenches go deeper. Mid-ocean ridges stand above the plain.
    lo = float(np.quantile(raw[~land], 0.08)) if (~land).any() else sea - 1.0
    t = np.clip((sea - raw) / max(sea - lo, 1e-9), 0, 1)
    s = np.clip((t - 0.1) / 0.22, 0, 1)
    depth = np.where(t < 0.1, 180.0 * t / 0.1,
                     180.0 + (0.72 * cfg.max_depth_m - 180.0) * s * s * (3 - 2 * s)
                     + 0.28 * cfg.max_depth_m * np.clip((t - 0.32) / 0.68, 0, 1) ** 1.5)
    elev = np.where(land, np.clip((raw - sea) / (hi - sea), 0, 1) ** 1.2 * cfg.max_height_m + 1.0, -depth - 1.0)

    # water bodies below sea level that are cut off from the main ocean become land basins (future lakes)
    labels, comps = components(elev < 0, wrap_x=wrap)
    ocean = np.zeros((H, W), dtype=bool)
    for tiles in comps:
        touches = any(y in (0, H - 1) or (not wrap and x in (0, W - 1)) for x, y in tiles)
        if touches or len(tiles) >= max(20, 0.002 * H * W):
            for x, y in tiles:
                ocean[y, x] = True
    elev = np.where(~ocean & (elev < 0), 1.0, elev)

    # --- volcanism: arcs, rifts and hotspots ---------------------------------
    volc = normalize(blur(volc, 2))
    hot = np.zeros((H, W))
    hotspots = []
    for _ in range(cfg.n_hotspots):
        hy, hx = rng.randrange(H), rng.randrange(W)
        hotspots.append((hx, hy))
        hot[hy, hx] = 1.0
    hot = normalize(blur(hot, 3)) if cfg.n_hotspots else hot
    volcanism = np.clip(100 * np.maximum(volc ** 0.7, hot) * (0.6 + 0.8 * grid_fbm(H, W, mix(cfg.seed, "volc"), 12, 3)), 0, 100)
    # hotspots raise seamounts / shield volcanoes
    # a hotspot under the sea has to build up from the abyssal plain before it breaks the surface
    elev = elev + hot * np.where(ocean, 1.15 * cfg.max_depth_m, 0.25 * cfg.max_height_m)
    ocean &= elev < 0

    world.fields.update(plate=plate, elevation=elev, stress=stress, volcanism=volcanism, ocean=ocean)
    world._hotspots = hotspots


def place_volcanoes(world: World) -> None:
    """Pick volcano sites at local volcanism maxima (run after erosion)."""
    cfg = world.config
    H, W = world.shape
    rng = py_rng(cfg.seed, "volcanoes")
    v = world.fields["volcanism"]
    pad = pad_grid(v, 2, cfg.wrap_x, fill=-1)
    local_max = np.ones((H, W), dtype=bool)
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dy or dx:
                local_max &= v >= pad[2 + dy:2 + dy + H, 2 + dx:2 + dx + W]
    ys, xs = np.nonzero(local_max & (v >= 62))
    hot = set(world._hotspots)
    for y, x in sorted(zip(ys.tolist(), xs.tolist()), key=lambda t: -v[t[0], t[1]])[:max(4, W // 5)]:
        near_hot = any(abs(x - hx) <= 3 and abs(y - hy) <= 3 for hx, hy in hot)
        kind = "hotspot" if near_hot else ("arc" if world.fields["stress"][y, x] > 0.25 else "rift")
        world.volcanoes.append(Volcano(len(world.volcanoes), x, y, "Mount " + make_name(rng, eastern=world.config.eastern), kind))
        world.fields["volcanism"][y, x] = 100.0
