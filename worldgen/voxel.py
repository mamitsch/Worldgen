"""Stage 7 - voxels on demand.

A chunk is ``chunk_size x chunk_size`` columns wide and spans every z-level.
It is a pure function of (config, cx, cy): all noise is sampled in global
voxel coordinates and mineral deposits are generated per fixed "deposit cell"
of the world, so neighbouring chunks agree on everything that crosses their
border. Nothing here keeps state, which is what lets a game server generate
chunks lazily and store only the players' changes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .core import _lattice, fbm, mix, noise3, py_rng
from .data import flora as F
from .data import materials as M
from .model import Creature, Deposit, Plant, Voxel, World, WATER_RIVER

DEPOSIT_CELL = (64, 64, 32)      # voxels; every deposit fits inside one cell's 3x3x3 neighbourhood
SURFACE_CELL = 64                # voxels; one candidate surface lens per horizontal cell
SPIRE_CELL = 192                 # adamantine spires: one candidate per horizontal cell
WARP_VOXELS = 110                # how far geological borders wander from the tile grid

_AIR, _WATER, _ICE, _MAGMA, _SEMI = (M.mid(k) for k in ("air", "water", "ice", "magma", "semi_molten_rock"))
_OBSIDIAN = M.mid("obsidian")
_CLS_OF_ID = {m.id: m.cls for m in M.MATERIALS}
_IS_LAYER_ROCK = np.zeros(M.MAX_ID + 1, dtype=bool)
_IS_SOIL = np.zeros(M.MAX_ID + 1, dtype=bool)
_IS_RESOURCE = np.zeros(M.MAX_ID + 1, dtype=bool)      # ores, gems, minerals: what counts as an outcrop
_POROUS = np.zeros(M.MAX_ID + 1, dtype=bool)
for _m in M.MATERIALS:
    _IS_LAYER_ROCK[_m.id] = _m.cls in M.LAYER_CLASSES
    _IS_SOIL[_m.id] = _m.cls == M.SOIL
    _IS_RESOURCE[_m.id] = _m.cls in (M.ORE, M.GEM, M.MINERAL, M.ARCANE)
    _POROUS[_m.id] = M.POROSITY.get(_m.key, 0) > 0
_FLUIDS = (_AIR, _WATER, _ICE, _MAGMA)


# ------------------------------------------------------------ terrain ----
def _scale(cfg, scale: float):
    """Noise scale and x-period: on a planet the scale is nudged so the noise closes around the world."""
    if not cfg.wrap_x:
        return float(scale), None
    period = max(1, round(cfg.world_voxels_x / scale))
    return cfg.world_voxels_x / period, period


def _near(cfg, x, ref):
    """Shift world x-coordinates by whole circumferences so they lie next to ``ref``."""
    if not cfg.wrap_x:
        return x
    wv = cfg.world_voxels_x
    return x + np.round((ref - x) / wv) * wv


def _bilinear(field: np.ndarray, gx, gy, vpt: int, wrap_x: bool = False):
    H, W = field.shape
    u = np.asarray(gx, float) / vpt - 0.5
    v = np.clip(np.asarray(gy, float) / vpt - 0.5, 0, H - 1)
    y0 = np.minimum(v.astype(int), H - 2)
    if wrap_x:
        xf = np.floor(u)
        fx = u - xf
        x0, x1 = xf.astype(int) % W, (xf.astype(int) + 1) % W
    else:
        u = np.clip(u, 0, W - 1)
        x0 = np.minimum(u.astype(int), W - 2)
        x1, fx = x0 + 1, u - x0
    fy = v - y0
    return (field[y0, x0] * (1 - fx) * (1 - fy) + field[y0, x1] * fx * (1 - fy)
            + field[y0 + 1, x0] * (1 - fx) * fy + field[y0 + 1, x1] * fx * fy)


def surface_z(world: World, gx, gy):
    """Surface z-level of voxel columns (arrays of global coordinates)."""
    cfg = world.config
    f = world.fields
    vpt = cfg.voxels_per_tile
    elev = _bilinear(f["elevation"], gx, gy, vpt, cfg.wrap_x)
    rough = np.clip(_bilinear(f["slope"], gx, gy, vpt, cfg.wrap_x) * 0.25, 12.0, 320.0)
    gx, gy = np.asarray(gx, float), np.asarray(gy, float)
    sc, per = _scale(cfg, 96.0)
    detail = fbm(gx / sc, gy / sc, 0.0, mix(cfg.seed, "detail"), 5, period_x=per) - 0.5
    z = cfg.z_sea + np.floor((elev + 2.0 * rough * detail) / cfg.meters_per_z)
    return np.clip(z, cfg.z_magma + 24, cfg.world_z - 2).astype(np.int32)


def owning_tile(world: World, gx, gy):
    """Tile whose geology a voxel column uses. Borders are warped so provinces interfinger."""
    cfg = world.config
    H, W = world.shape
    vpt = cfg.voxels_per_tile
    gx, gy = np.asarray(gx, float), np.asarray(gy, float)
    sc, per = _scale(cfg, 220.0)
    wx = (fbm(gx / sc, gy / sc, 3.7, mix(cfg.seed, "warp_x"), 3, period_x=per) - 0.5) * 2 * WARP_VOXELS
    wy = (fbm(gx / sc, gy / sc, 9.1, mix(cfg.seed, "warp_y"), 3, period_x=per) - 0.5) * 2 * WARP_VOXELS
    tx = np.floor((gx + wx) / vpt).astype(np.int32)
    tx = tx % W if cfg.wrap_x else np.clip(tx, 0, W - 1)
    ty = np.clip(np.floor((gy + wy) / vpt), 0, H - 1).astype(np.int32)
    return tx, ty


def _rock_depth(world: World, gx, gy, z, surf, soil):
    """Normalised depth 0..1 between the top of rock and the magma sea."""
    cfg = world.config
    rock_top = surf - soil
    sc, per = _scale(cfg, 24.0)
    jitter = (noise3(np.asarray(gx, float) / sc, np.asarray(gy, float) / sc, 5.5, mix(cfg.seed, "strata"), per) - 0.5) * 0.04
    return (rock_top - z) / np.maximum(rock_top - cfg.z_magma, 1) + jitter


def hosts_at(world: World, gx, gy, z) -> list[str | None]:
    """Layer rock at each voxel, ignoring caverns and deposits (None = not rock)."""
    return _hosts_depth(world, gx, gy, z)[0]


def _hosts_depth(world: World, gx, gy, z):
    """Layer rock and normalised rock depth (0 = top of rock, 1 = magma sea) at each voxel."""
    gx, gy, z = np.asarray(gx), np.asarray(gy), np.asarray(z)
    surf = surface_z(world, gx, gy)
    tx, ty = owning_tile(world, gx, gy)
    cols = [world.column(int(a), int(b)) for a, b in zip(tx, ty)]
    soil = np.array([c.soil_thickness for c in cols])
    depth = _rock_depth(world, gx, gy, z, surf, soil)
    out: list[str | None] = []
    for i, col in enumerate(cols):
        if z[i] > surf[i] - soil[i] or z[i] <= world.config.z_magma + 4:
            out.append(None)
            continue
        acc, rock = 0.0, col.layers[-1].material
        for layer in col.layers:
            acc += layer.fraction
            if depth[i] < acc:
                rock = layer.material
                break
        out.append(rock)
    return out, depth


def host_at(world: World, gx: int, gy: int, z: int) -> str | None:
    return hosts_at(world, [gx], [gy], [z])[0]


# ----------------------------------------------------------- deposits ----
def _candidates(world: World, key: tuple[int, int, int]) -> list[tuple[int, int, int]]:
    """Positions tried for deposits in one cell (before looking at the rock)."""
    cx, cy, cz = key
    cfg = world.config
    rng = py_rng(cfg.seed, "deposit", cx, cy, cz)
    attempts = 3.0 / cfg.mineral_scarcity
    n = int(attempts) + (1 if rng.random() < attempts - int(attempts) else 0)
    return [(cx * DEPOSIT_CELL[0] + rng.randrange(DEPOSIT_CELL[0]), cy * DEPOSIT_CELL[1] + rng.randrange(DEPOSIT_CELL[1]),
             cz * DEPOSIT_CELL[2] + rng.randrange(DEPOSIT_CELL[2])) for _ in range(n)]


_ROCK_OPTIONS: dict[str, list] = {}


def _rock_options(rock_key: str) -> list:
    """Minerals that can form in a layer rock: (material, form, host preference 0..1)."""
    if rock_key not in _ROCK_OPTIONS:
        rock, out = M.BY_KEY[rock_key], []
        for m in M.DEPOSIT_MATERIALS:
            occs = [o for o in m.occurrences if o.form in M.UNDERGROUND_FORMS]
            hit = [o for o in occs if M.host_matches(o.host, rock)]
            if hit:
                best = max(hit, key=lambda o: o.weight)
                out.append((m, best.form, best.weight / max(o.weight for o in occs)))
        _ROCK_OPTIONS[rock_key] = out
    return _ROCK_OPTIONS[rock_key]


def site_options(world: World, gxs, gys, zs):
    """What could form at each candidate site, before any dice are rolled.

    Returns one entry per site: ``None`` outside rock, otherwise
    ``(host rock, [(material, form, suitability), ...])``. Suitability combines
    the host preference, the mineral's depth window, its tectonic affinity and,
    for arcane minerals, the ley-line flux. The balance tool averages exactly
    these numbers to calibrate how often each mineral is placed.
    """
    f = world.fields
    hosts, depth = _hosts_depth(world, gxs, gys, zs)
    txs, tys = owning_tile(world, gxs, gys)
    volc, stress = f["volcanism"][tys, txs] / 100.0, np.clip(f["stress"][tys, txs], 0, 1)
    flux, align = f["arcane_flux"][tys, txs], f["alignment"][tys, txs]
    out = []
    for i, host in enumerate(hosts):
        if host is None:
            out.append(None)
            continue
        d, opts = float(depth[i]), []
        setting = {"volcanic": float(volc[i]), "orogenic": float(stress[i]), "tectonic": float(max(volc[i], stress[i]))}
        for m, form, pref in _rock_options(host):
            if flux[i] < m.min_flux or (m.alignment is not None and m.alignment != align[i]):
                continue
            lo, hi = m.depth
            off = lo - d if d < lo else d - hi if d > hi else 0.0
            w = pref * max(0.06, 1.0 - off / 0.12)
            if m.affinity:
                w *= 0.3 + 1.6 * setting[m.affinity]
            if m.cls == M.ARCANE:
                w *= 1 + (float(flux[i]) - m.min_flux) / 40.0
            opts.append((m, form, w))
        out.append((host, opts))
    return out


def _placement_rates(cfg) -> dict[str, float]:
    """Chance per unit of suitability that a site becomes each mineral (from the balance table)."""
    from .data.balance_table import SUITABILITY
    total = sum(m.abundance for m in M.DEPOSIT_MATERIALS)
    return {m.key: cfg.mineral_richness * m.abundance / total / max(SUITABILITY.get(m.key, 0.05), 0.004)
            for m in M.DEPOSIT_MATERIALS}


def district_factor(world: World, mineral: M.Material, gxs, gys):
    """Mineral districts: slow noise that makes some country rich in a mineral and some barren (mean 1)."""
    cfg = world.config
    sc, per = _scale(cfg, 700.0)
    n = fbm(np.asarray(gxs, float) / sc, np.asarray(gys, float) / sc, mineral.id * 3.3, mix(cfg.seed, "district"), 2,
            period_x=per)
    return np.clip(1.0 + 4.0 * (n - 0.5), 0.1, 2.4)


def load_deposit_cells(world: World, keys: list[tuple[int, int, int]]) -> None:
    """Generate (and cache) the deposits of many cells with one batched rock lookup."""
    cfg = world.config
    cache = world._deposit_cells
    todo = [k for k in dict.fromkeys(keys) if k not in cache]
    if not todo:
        return
    cands = [(k, i, pos) for k in todo for i, pos in enumerate(_candidates(world, k))]
    for k in todo:
        cache[k] = []
    if not cands:
        return
    gxs, gys, zs = (np.array([c[2][a] for c in cands]) for a in range(3))
    sites = site_options(world, gxs, gys, zs)
    rates = _placement_rates(cfg)
    district = {m.key: district_factor(world, m, gxs, gys) for m in M.DEPOSIT_MATERIALS}
    for n, ((key, k, (gx, gy, z)), site) in enumerate(zip(cands, sites)):
        if site is None:
            continue
        host, opts = site
        cx, cy, cz = key
        r = py_rng(cfg.seed, "deposit_shape", cx, cy, cz, k)
        probs = [min(0.6, rates[m.key] * w * float(district[m.key][n])) for m, _, w in opts]
        total = sum(probs)
        u = r.random() * max(1.0, total)
        if u >= total:
            continue
        for (mineral, form, _), p in zip(opts, probs):
            u -= p
            if u < 0:
                break
        if form == M.VEIN:
            pts, p = [(float(gx), float(gy), float(z))], (float(gx), float(gy), float(z))
            ang, dip = r.uniform(0, 6.2832), r.uniform(-0.25, 0.25)
            for _ in range(r.randint(2, 3)):
                ln = r.uniform(8, 19)
                ang += r.uniform(-0.6, 0.6)
                p = (p[0] + np.cos(ang) * ln, p[1] + np.sin(ang) * ln, p[2] + dip * ln)
                pts.append(tuple(round(float(c), 2) for c in p))
            rad = round(r.uniform(0.9, 1.7), 2)
            radii = (rad, rad, rad)
        elif form == M.CLUSTER:
            pts = [(float(gx), float(gy), float(z))]
            radii = (round(r.uniform(4, 9), 2), round(r.uniform(4, 9), 2), round(r.uniform(2, 4.5), 2))
        else:
            pts = [(float(gx), float(gy), float(z))]
            rad = round(r.uniform(1.2, 2.3), 2)
            radii = (rad, rad, rad)
        cache[key].append(Deposit(f"{cx}:{cy}:{cz}:{k}", mineral.key, form, host, (int(gx), int(gy), int(z)), pts, radii))


# ---------------------------------------------------- surface resources ----
def _lens_options(world: World, tx: int, ty: int) -> list[tuple[str, float]]:
    """Surface lenses that fit a world tile: clay by rivers, bog iron in fens, salt in deserts ..."""
    from .stages.biomes import Biome, CATEGORY
    f = world.fields
    biome = Biome(int(f["biome"][ty, tx]))
    cat = CATEGORY[biome]
    if cat in ("ocean", "lake", "glacier"):
        return []
    temp, volc = float(f["temperature"][ty, tx]), float(f["volcanism"][ty, tx])
    where = {cat}
    if biome in (Biome.DESERT_SAND, Biome.DESERT_ROCK) and temp > 10:
        where.add("arid")
    if temp >= 21 and f["moisture"][ty, tx] >= 40:
        where.add("tropical")
    if volc > 60:
        where.add("volcanic")
    if f["water"][ty, tx] == WATER_RIVER:
        where.add("riverside")
    if biome == Biome.TAIGA or (cat == "wetland" and temp < 6):
        where.add("cold")
    return [(mineral, w) for mineral, place, w in M.SURFACE_LENSES if place in where]


def load_surface_cells(world: World, keys: list[tuple[int, int]]) -> None:
    """Generate (and cache) the surface lenses of many cells. A lens is a thin sheet draped over the ground."""
    cfg = world.config
    cache = world._surface_cells
    todo = [k for k in dict.fromkeys(keys) if k not in cache]
    cands = []
    for key in todo:
        cache[key] = []
        r = py_rng(cfg.seed, "surface", *key)
        if r.random() < 0.4 * cfg.surface_resources and 0 <= key[1] * SURFACE_CELL < cfg.height * cfg.voxels_per_tile:
            cands.append((key, r, key[0] * SURFACE_CELL + r.randrange(SURFACE_CELL), key[1] * SURFACE_CELL + r.randrange(SURFACE_CELL)))
    if not cands:
        return
    gxs, gys = np.array([c[2] for c in cands]), np.array([c[3] for c in cands])
    txs, tys = owning_tile(world, gxs, gys)
    surf = surface_z(world, gxs, gys)
    for (key, r, gx, gy), tx, ty, z in zip(cands, txs.tolist(), tys.tolist(), surf.tolist()):
        col = world.column(tx, ty)
        opts = [(m, w) for m, w in _lens_options(world, tx, ty) if m != col.soil_material]
        total = sum(w for _, w in opts)
        if not opts or col.soil_thickness < 1 or r.random() < 4.0 / (4.0 + total):
            continue
        mineral = r.choices([m for m, _ in opts], weights=[w for _, w in opts])[0]
        radii = (round(r.uniform(5, 12), 2), round(r.uniform(5, 12), 2), round(r.uniform(1.5, 3.2), 2))
        cache[key].append(Deposit(f"lens:{key[0]}:{key[1]}", mineral, M.LENS, col.soil_material, (gx, gy, z),
                                  [(float(gx), float(gy), float(z))], radii))


def _apply_lens(mat: np.ndarray, dep: Deposit, ox: int, oy: int, surf: np.ndarray, cfg) -> int:
    S = mat.shape[0]
    cx, cy = dep.points[0][0], dep.points[0][1]
    cx = float(_near(cfg, cx, ox))
    rx, ry, thick = dep.radii
    x0, x1 = max(0, int(cx - rx) - ox), min(S, int(cx + rx) - ox + 2)
    y0, y1 = max(0, int(cy - ry) - oy), min(S, int(cy + ry) - oy + 2)
    if x0 >= x1 or y0 >= y1:
        return 0
    px, py = np.meshgrid(np.arange(x0, x1) + ox, np.arange(y0, y1) + oy, indexing="ij")
    r2 = ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2
    depth = np.where(r2 < 1.0, np.ceil(thick * np.sqrt(np.clip(1.0 - r2, 0, 1))), 0).astype(np.int32)
    top = surf[x0:x1, y0:y1]
    z0, z1 = max(0, int(top.min()) - int(depth.max())), int(top.max()) + 1
    zs = np.arange(z0, z1)[None, None, :]
    sub = mat[x0:x1, y0:y1, z0:z1]
    ok = (zs <= top[:, :, None]) & (zs > (top - depth)[:, :, None]) & (_IS_SOIL[sub] | _IS_LAYER_ROCK[sub])
    sub[ok] = M.mid(dep.mineral)
    return int(ok.sum())


def _meander(cfg, gx, gy):
    """Offsets that bend the straight tile-to-tile river segments into meanders."""
    sc, per = _scale(cfg, 70.0)
    gx, gy = np.asarray(gx, float), np.asarray(gy, float)
    return ((noise3(gx / sc, gy / sc, 2.2, mix(cfg.seed, "meander_x"), per) - 0.5) * 60,
            (noise3(gx / sc, gy / sc, 8.8, mix(cfg.seed, "meander_y"), per) - 0.5) * 60)


def placers_of_segment(world: World, seg: tuple) -> list[tuple[Deposit, float]]:
    """Placer deposits in the bed of one river segment: (deposit, position along the segment 0..1).

    Heavy minerals collect downstream of the rocks they weather out of, so the
    choice depends on the geological province of the segment's upper tile.
    """
    cfg = world.config
    x0, y0, x1, y1, q, l0, l1 = seg
    tx, ty = int(x0), int(y0)
    r = py_rng(cfg.seed, "placer", tx, ty)
    prov = world.provinces[int(world.fields["province"][ty, tx])]
    rocks = [M.BY_KEY[k] for k in [prov.intrusive, prov.extrusive, *prov.metamorphic, *prov.sedimentary]]
    opts = [(m, w) for m, src, w in M.PLACERS if any(M.host_matches(src, rock) for rock in rocks)]
    out = []
    vpt, wv = cfg.voxels_per_tile, cfg.world_voxels_x
    bed = "gravel" if l0 - l1 > 60 else "sand"
    for k in range(2):
        if not opts or r.random() >= 0.3 * cfg.surface_resources:
            continue
        t = r.uniform(0.1, 0.9)
        mineral = r.choices([m for m, _ in opts], weights=[w for _, w in opts])[0]
        rad = round(r.uniform(3, 7), 2)
        px, py = (x0 + t * (x1 - x0)) * vpt, (y0 + t * (y1 - y0)) * vpt
        gx, gy = px, py
        for _ in range(4):               # undo the meander: find the column whose warped position is (px, py)
            wx, wy = _meander(cfg, gx, gy)
            gx, gy = px - float(wx), py - float(wy)
        z = cfg.z_sea + int(np.floor((l0 + t * (l1 - l0)) / cfg.meters_per_z)) - 2
        gxi = int(gx) % wv if cfg.wrap_x else int(gx)
        out.append((Deposit(f"placer:{tx}:{ty}:{k}", mineral, M.PLACER, bed, (gxi, int(gy), z),
                            [(float(gxi), float(int(gy)), float(z))], (rad, rad, 1.0)), t))
    return out


def deposits_in_cell(world: World, cx: int, cy: int, cz: int) -> list[Deposit]:
    load_deposit_cells(world, [(cx, cy, cz)])
    return world._deposit_cells[(cx, cy, cz)]


def spire_in_cell(world: World, sx: int, sy: int) -> Deposit | None:
    """Rare adamantine spires rising out of the magma sea."""
    cfg = world.config
    if cfg.wrap_x:
        sx %= max(1, cfg.world_voxels_x // SPIRE_CELL)
    rng = py_rng(cfg.seed, "spire", sx, sy)
    if rng.random() > 0.12 / cfg.mineral_scarcity:
        return None
    gx = sx * SPIRE_CELL + rng.randrange(8, SPIRE_CELL - 8)
    gy = sy * SPIRE_CELL + rng.randrange(8, SPIRE_CELL - 8)
    top = cfg.z_magma + rng.randint(22, 44)
    rad = round(rng.uniform(2.0, 3.2), 2)
    return Deposit(f"spire:{sx}:{sy}", "adamantine", M.SPIRE, "deep", (gx, gy, top),
                   [(float(gx), float(gy), float(cfg.z_magma - 4)), (float(gx), float(gy), float(top))], (rad, rad, rad))


def _seg_project(px, py, a, b):
    """Squared distance to a 2D segment and the position 0..1 of the nearest point on it."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = np.clip(((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy or 1.0), 0, 1)
    return (px - a[0] - t * dx) ** 2 + (py - a[1] - t * dy) ** 2, t


def _seg_dist2(px, py, pz, a, b):
    ax, ay, az = a
    dx, dy, dz = b[0] - ax, b[1] - ay, b[2] - az
    t = np.clip(((px - ax) * dx + (py - ay) * dy + (pz - az) * dz) / (dx * dx + dy * dy + dz * dz or 1.0), 0, 1)
    return (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2 + (pz - az - t * dz) ** 2


def _apply_deposit(mat: np.ndarray, dep: Deposit, ox: int, oy: int, cfg=None) -> int:
    S, _, Z = mat.shape
    points = dep.points
    if cfg is not None and cfg.wrap_x:          # a deposit on the far side of the date line is brought next to the chunk
        shift = float(_near(cfg, points[0][0], ox) - points[0][0])
        if shift:
            points = [(p[0] + shift, p[1], p[2]) for p in points]
    xs, ys, zs = [p[0] for p in points], [p[1] for p in points], [p[2] for p in points]
    r = max(dep.radii) + 1
    x0, x1 = max(0, int(min(xs) - r) - ox), min(S, int(max(xs) + r) - ox + 1)
    y0, y1 = max(0, int(min(ys) - r) - oy), min(S, int(max(ys) + r) - oy + 1)
    z0, z1 = max(0, int(min(zs) - r)), min(Z, int(max(zs) + r) + 1)
    if x0 >= x1 or y0 >= y1 or z0 >= z1:
        return 0
    px, py, pz = np.meshgrid(np.arange(x0, x1) + ox, np.arange(y0, y1) + oy, np.arange(z0, z1), indexing="ij")
    if len(points) == 1:
        cx, cy, cz = points[0]
        inside = ((px - cx) / dep.radii[0]) ** 2 + ((py - cy) / dep.radii[1]) ** 2 + ((pz - cz) / dep.radii[2]) ** 2 <= 1.0
    else:
        d2 = np.full(px.shape, np.inf)
        for a, b in zip(points[:-1], points[1:]):
            d2 = np.minimum(d2, _seg_dist2(px, py, pz, a, b))
        inside = d2 <= dep.radii[0] ** 2
    sub = mat[x0:x1, y0:y1, z0:z1]
    if dep.form == M.SPIRE:
        ok = inside & (sub != _AIR) & (sub != _WATER)
    else:
        mineral = M.BY_KEY[dep.mineral]
        allowed = np.zeros(M.MAX_ID + 1, dtype=bool)
        for m in M.MATERIALS:
            if m.cls in M.LAYER_CLASSES and any(M.host_matches(o.host, m) for o in mineral.occurrences):
                allowed[m.id] = True
        ok = inside & allowed[sub]
    sub[ok] = M.mid(dep.mineral)
    return int(ok.sum())


# -------------------------------------------------------------- chunk ----
@dataclass
class Run:
    z_bottom: int
    z_top: int
    material: str


class VoxelBlock:
    """Shared read API of chunks and start areas (materials[x, y, z], origin in world voxels)."""
    origin: tuple[int, int]
    materials: np.ndarray
    surface: np.ndarray
    deposits: list

    def voxel(self, lx: int, ly: int, z: int) -> Voxel:
        m = M.BY_ID[int(self.materials[lx, ly, z])]
        return Voxel(self.origin[0] + lx, self.origin[1] + ly, z, m.key, m.cls)

    def column_runs(self, lx: int, ly: int) -> list[Run]:
        """Run-length encoded column, bottom to top."""
        col = self.materials[lx, ly]
        cuts = np.nonzero(np.diff(col))[0] + 1
        starts = np.concatenate(([0], cuts))
        ends = np.concatenate((cuts - 1, [len(col) - 1]))
        return [Run(int(a), int(b), M.BY_ID[int(col[a])].key) for a, b in zip(starts, ends)]

    def material_counts(self) -> dict[str, int]:
        ids, counts = np.unique(self.materials, return_counts=True)
        return {M.BY_ID[int(i)].key: int(c) for i, c in sorted(zip(ids, counts), key=lambda t: -t[1])}

    # --- groundwater, rivers, plants, surface resources ---------------------
    def aquifer_mask(self) -> np.ndarray:
        """bool [x, y, z]: water-bearing voxels (porous ground below the water table of an aquifer column)."""
        zz = np.arange(self.materials.shape[2])[None, None, :]
        return _POROUS[self.materials] & (zz <= self.water_table[:, :, None]) & (self.aquifer[:, :, None] > 0)

    def aquifer_summary(self) -> dict:
        mask = self.aquifer_mask()
        cols = mask.any(axis=2)
        zz = np.arange(mask.shape[2])[None, None, :]
        top = np.where(mask, zz, -1).max(axis=2)
        return {"columns": int(cols.sum()), "light_columns": int((cols & (self.aquifer == 1)).sum()),
                "heavy_columns": int((cols & (self.aquifer == 2)).sum()), "voxels": int(mask.sum()),
                "mean_depth_below_surface": round(float((self.surface - top)[cols].mean()), 1) if cols.any() else None}

    def river_summary(self) -> dict | None:
        cols = self.river_level >= 0
        if not cols.any():
            return None
        return {"columns": int(cols.sum()), "level_z": [int(self.river_level[cols].min()), int(self.river_level.max())]}

    def plant_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for p in self.plants:
            out[p.species] = out.get(p.species, 0) + 1
        return dict(sorted(out.items(), key=lambda t: -t[1]))

    def surface_resources(self) -> list[dict]:
        """What a prospector finds without digging: lenses, river placers and ore cropping out at the surface."""
        out = [{"kind": d.form, "mineral": d.mineral, "center": list(d.center)} for d in self.deposits
               if d.form in (M.LENS, M.PLACER)]
        top = np.take_along_axis(self.materials, self.surface[:, :, None].astype(np.intp), axis=2)[:, :, 0]
        ids, counts = np.unique(top[_IS_RESOURCE[top]], return_counts=True)
        seen = {(o["kind"], o["mineral"]) for o in out}
        for i, c in zip(ids.tolist(), counts.tolist()):
            key = M.BY_ID[i].key
            if (M.LENS, key) not in seen and (M.PLACER, key) not in seen:
                out.append({"kind": "outcrop", "mineral": key, "columns": c})
        return out

    def columns_to_list(self) -> list:
        sx, sy = self.materials.shape[:2]
        return [[[(r.z_bottom, r.z_top, r.material) for r in self.column_runs(x, y)] for y in range(sy)] for x in range(sx)]


@dataclass
class Chunk(VoxelBlock):
    """One region tile in full detail."""
    cx: int
    cy: int
    origin: tuple[int, int]             # global voxel coordinates of local (0, 0)
    materials: np.ndarray               # uint16 [x, y, z] of material ids
    surface: np.ndarray                 # int32 [x, y] z of the topmost solid voxel
    deposits: list[Deposit]             # deposits that actually placed voxels here
    water_table: np.ndarray = None      # int32 [x, y] z of the water table (never above the surface or a river)
    aquifer: np.ndarray = None          # int8 [x, y] 0 = none, 1 = light, 2 = heavy
    river_level: np.ndarray = None      # int32 [x, y] z of the river's water surface, -1 = no river
    plants: list[Plant] = None          # trees, shrubs, herbs and cave fungi
    structures: list = None             # buildings, walls, fields and ponds touching the chunk, see layout.py

    def to_dict(self) -> dict:
        return {"cx": self.cx, "cy": self.cy, "origin": list(self.origin), "size": list(self.materials.shape),
                "columns": self.columns_to_list(), "deposits": [d.__dict__ for d in self.deposits],
                "water_table": self.water_table.tolist(), "aquifer": self.aquifer.tolist(),
                "river_level": self.river_level.tolist(), "plants": [p.__dict__ for p in self.plants]}


@dataclass
class Area(VoxelBlock):
    """A start area ("embark"): a rectangle of region tiles computed in full detail.

    An area is only a window onto the world: it is assembled from the region
    tiles it covers, and each of those is a pure function of (config, position).
    Two areas therefore agree on every voxel they share and dock seamlessly to
    any neighbour, whichever of them was computed first. On a planet an area
    may straddle the date line; ``rx`` then simply runs past the east edge.
    """
    rx: int                             # region-tile coordinates of the north-west corner
    ry: int
    width: int                          # size in region tiles
    height: int
    origin: tuple[int, int]
    materials: np.ndarray
    surface: np.ndarray
    deposits: list[Deposit]
    water_table: np.ndarray = None
    aquifer: np.ndarray = None
    river_level: np.ndarray = None
    plants: list[Plant] = None
    level: float = 0.0                  # monster level given to this cell (0 = the wild level of the land)
    level_map: np.ndarray = None        # level of every column: the cell's level, rising or falling to the wild
    #                                     level at the border; cavern layers lie cavern_level_step higher each
    creatures: list[Creature] = None    # animals and monsters, in packs
    structures: list = None             # buildings, walls, fields and ponds touching the area, see layout.py
    sites: list[int] = None             # ids of the sites whose ground touches the area
    cavern_floors: dict = None          # cavern layer -> z of the lowest dry floor voxel per column, -1 = closed
    haven: object = None                # stages.fauna.Haven: tame land around one spot, may reach over the border

    def settlements(self, world: World) -> list[dict]:
        """The places in this area: who lives there, on what, and how much of it lies inside."""
        out = []
        for sid in self.sites:
            s = world.sites[sid]
            mine = [st for st in self.structures if st.site_id == sid]
            out.append({"id": s.id, "name": s.name, "kind": s.kind, "subtype": s.subtype, "rank": s.rank,
                        "people": s.population, "residents": dict(s.residents), "quarter": s.quarter, "ruined": s.ruined,
                        "civilization": s.civ_id, "parent": s.parent,
                        "structures_here": len(mine), "structures": len(world.structures(sid))})
        return out

    def fauna_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for c in self.creatures:
            out[c.species] = out.get(c.species, 0) + 1
        return dict(sorted(out.items(), key=lambda t: (-t[1], t[0])))

    def packs(self) -> dict[str, list[Creature]]:
        """Creatures by pack. A pack at the border can continue in the neighbouring cell."""
        out: dict[str, list[Creature]] = {}
        for c in self.creatures:
            out.setdefault(c.group, []).append(c)
        return out

    def fauna_summary(self) -> dict:
        cs = self.creatures
        by_level: dict[int, int] = {}
        for c in cs:
            by_level[c.level] = by_level.get(c.level, 0) + 1
        return {"cell_level": self.level,
                "level_middle": round(float(self.level_map[self.level_map.shape[0] // 2, self.level_map.shape[1] // 2]), 1),
                "level_border": [round(float(v), 1) for v in (self.level_map[0].min(), self.level_map[0].max())],
                "creatures": len(cs), "packs": len({c.group for c in cs}),
                "by_layer": {k: sum(1 for c in cs if c.layer == k) for k in range(4)},
                "by_level": dict(sorted(by_level.items())),
                "wizardry": sum(1 for c in cs if "Wizardry" in c.source),
                "species": self.fauna_counts()}

    def world_tiles(self, cfg) -> list[tuple[int, int]]:
        n = cfg.region_tiles_per_world_tile
        return sorted({(x // n % cfg.width, y // n) for x in range(self.rx, self.rx + self.width)
                       for y in range(self.ry, self.ry + self.height)})

    def summary(self, world: World) -> dict:
        cfg = world.config
        solid = (self.materials != _AIR) & (self.materials != _WATER) & (self.materials != _ICE)
        return {"region_tiles": [self.rx, self.ry, self.width, self.height], "origin": list(self.origin),
                "size_voxels": list(self.materials.shape),
                "world_tiles": [world.tile(x, y).__dict__ for x, y in self.world_tiles(cfg)],
                "surface_z": [int(self.surface.min()), int(self.surface.max())],
                "water_voxels": int((self.materials == _WATER).sum()), "solid_voxels": int(solid.sum()),
                "water_table_z": [int(self.water_table.min()), int(self.water_table.max())],
                "aquifer": self.aquifer_summary(), "river": self.river_summary(),
                "plants": len(self.plants), "flora": self.plant_counts(),
                "fauna": self.fauna_summary(),
                "settlements": self.settlements(world),
                "surface_resources": self.surface_resources(),
                "deposits": [{"id": d.id, "mineral": d.mineral, "form": d.form, "host": d.host, "center": list(d.center)}
                             for d in self.deposits]}


def generate_area(world: World, rx: int, ry: int, width: int | None = None, height: int | None = None,
                  level: float | None = None, haven=None) -> Area:
    from .stages import fauna
    cfg = world.config
    level = fauna.resolve_level(cfg, level)
    width = width or cfg.embark_size
    height = height or width
    if not (1 <= width <= cfg.max_area_size and 1 <= height <= cfg.max_area_size):
        raise ValueError(f"area size must be 1..{cfg.max_area_size} region tiles per side")
    if ry < 0 or ry + height > cfg.region_height or (not cfg.wrap_x and (rx < 0 or rx + width > cfg.region_width)):
        raise ValueError("area lies outside the world")
    S = cfg.chunk_size
    mat = np.empty((width * S, height * S, cfg.world_z), dtype=np.uint16)
    surf = np.empty((width * S, height * S), dtype=np.int32)
    wt = np.empty((width * S, height * S), dtype=np.int32)
    aq = np.empty((width * S, height * S), dtype=np.int8)
    riv = np.empty((width * S, height * S), dtype=np.int32)
    deposits: dict[str, Deposit] = {}
    plants: list[Plant] = []
    for i in range(width):
        for j in range(height):
            c = world.chunk(rx + i, ry + j)
            sl = (slice(i * S, (i + 1) * S), slice(j * S, (j + 1) * S))
            mat[sl], surf[sl], wt[sl], aq[sl], riv[sl] = c.materials, c.surface, c.water_table, c.aquifer, c.river_level
            plants.extend(c.plants)
            for d in c.deposits:
                deposits[d.id] = d
    area = Area(rx, ry, width, height, (rx * S, ry * S), mat, surf, [deposits[k] for k in sorted(deposits)],
                wt, aq, riv, plants, level, haven=haven)
    gx, gy = np.meshgrid(np.arange(rx * S, (rx + width) * S), np.arange(ry * S, (ry + height) * S), indexing="ij")
    area.level_map = fauna.level_at(world, gx, gy, (rx * S, ry * S, (rx + width) * S, (ry + height) * S),
                                    level, haven).astype(np.float32)
    area.creatures = fauna.populate(world, area)
    from . import layout
    x0, y0, x1, y1 = rx * S, ry * S, (rx + width) * S, (ry + height) * S
    area.structures = layout.structures_in(world, x0, y0, x1, y1)
    area.sites = layout.sites_on(world, rx, ry, rx + width, ry + height)
    settled = layout.settled_mask(world, x0, y0, x1 - x0, y1 - y0) if area.structures else None
    if settled is None and area.sites:
        settled = np.zeros((x1 - x0, y1 - y0), dtype=bool)
    if settled is not None:
        layout.add_grounds(world, settled, area.sites, x0, y0)
    if settled is not None:             # no wild beasts between the houses and on the fields of a living place
        wv = cfg.world_voxels_x
        area.creatures = [c for c in area.creatures
                          if c.layer != 0 or not settled[(c.x - x0) % wv if cfg.wrap_x else c.x - x0, c.y - y0]]
    fauna.starter_packs(world, area, settled)
    return area


def generate_chunk(world: World, cx: int, cy: int) -> Chunk:
    cfg = world.config
    f = world.fields
    S, Z, vpt = cfg.chunk_size, cfg.world_z, cfg.voxels_per_tile
    H, W = world.shape
    ox, oy = cx * S, cy * S
    gx, gy = np.meshgrid(np.arange(ox, ox + S), np.arange(oy, oy + S), indexing="ij")
    zz = np.arange(Z)[None, None, :]
    gx3, gy3 = gx[:, :, None], gy[:, :, None]

    surf = surface_z(world, gx, gy)
    raw_surf = surf
    tx, ty = owning_tile(world, gx, gy)
    mat = np.full((S, S, Z), _AIR, dtype=np.uint16)
    ground = mat[:, :, :min(Z, int(surf.max()) + 1)]                       # nothing but air above the highest column
    zt = np.arange(ground.shape[2])[None, :]
    flux2, align2 = f["arcane_flux"][ty, tx], f["alignment"][ty, tx]
    density = cfg.vegetation_density
    sprouts: list[tuple[np.ndarray, np.ndarray, np.ndarray, list[str], int]] = []     # lx, ly, z, species, layer

    # --- strata ------------------------------------------------------------
    for tile_x, tile_y in sorted(set(zip(tx.ravel().tolist(), ty.ravel().tolist()))):
        col = world.column(tile_x, tile_y)
        sel = (tx == tile_x) & (ty == tile_y)
        s2 = surf[sel][:, None]                                        # the columns of this tile only, one row each
        d = _rock_depth(world, gx[sel][:, None], gy[sel][:, None], zt, s2, col.soil_thickness)
        ids = np.array([M.mid(l.material) for l in col.layers], dtype=np.uint16)
        cum = np.cumsum([l.fraction for l in col.layers])
        rock = ids[np.clip(np.searchsorted(cum, d, side="right"), 0, len(ids) - 1)]
        rock[zt > s2 - col.soil_thickness] = M.mid(col.soil_material)
        rock[zt > s2] = _AIR
        ground[sel] = rock

    # --- magma sea -----------------------------------------------------------
    sc, per = _scale(cfg, 40.0)
    magma_top = cfg.z_magma + np.round((noise3(gx / sc, gy / sc, 1.5, mix(cfg.seed, "magma"), per) - 0.5) * 8)
    mat = np.where(zz <= magma_top[:, :, None], _MAGMA, mat)
    mat[:, :, 0:2] = _SEMI

    # --- caverns -------------------------------------------------------------
    for cav in world.caverns:
        sc, per = _scale(cfg, 120.0)
        ps, pper = _scale(cfg, cav.passage_scale)
        centre = (cfg.z_sea - cav.depth_below_sea
                  + 0.25 * (surf - cfg.z_sea).clip(0, None)
                  + (noise3(gx / sc, gy / sc, cav.id * 7.3, mix(cfg.seed, "cav_z"), per) - 0.5) * 12)
        half = cav.thickness / 2
        z0, z1 = max(2, int(centre.min() - half)), min(Z, int(centre.max() + half) + 2)
        zs = np.arange(z0, z1)[None, None, :]
        band = 1 - np.abs(zs - centre[:, :, None]) / half
        n = fbm(gx3[:, :1] / ps, gy3[:1] / ps, zs / (ps * 0.45) + cav.id * 31.0, mix(cfg.seed, "cavern", cav.id), 3, period_x=pper)
        opened = (band > 0) & (n * (0.55 + 0.45 * band) > 0.6 - 0.22 * cav.openness) & (zs < surf[:, :, None] - 8)
        sub = mat[:, :, z0:z1]
        opened &= _IS_LAYER_ROCK[sub]
        fill = _AIR
        pool = np.broadcast_to(zs < centre[:, :, None] - half * 0.45, opened.shape)
        sub[opened & ~pool] = fill
        sub[opened & pool] = _WATER if cav.water else (_MAGMA if cav.magma else _AIR)
        # cave flora: fungi sprout on dry cavern floors, denser where the layer holds water
        dry = opened & ~pool
        floor = dry[:, :, 1:] & ~opened[:, :, :-1]
        u = _lattice(gx3, gy3, zs[:, :, 1:], mix(cfg.seed, "cave_flora", cav.id))
        lx, ly, lz = np.nonzero(floor & (u < 0.05 * density * (1.3 if cav.water else 0.7)))
        if len(lx) and cav.flora:
            species = [F.BY_KEY[k] for k in cav.flora]
            plain = [sp for sp in species if sp.alignment is None and not sp.min_flux]
            pick = _lattice(gx[lx, ly], gy[lx, ly], lz + z0 + 1, mix(cfg.seed, "cave_species", cav.id))
            names = []
            for i, (a, b) in enumerate(zip(lx.tolist(), ly.tolist())):
                sp = _weighted(species, float(pick[i]), boost=True)
                if not F.eligible(sp, float(flux2[a, b]), int(align2[a, b])):
                    sp = _weighted(plain, float(pick[i]) * 7.13 % 1.0)
                names.append(sp.key)
            sprouts.append((lx, ly, lz + z0 + 1, names, cav.id))

    # --- mineral deposits ----------------------------------------------------
    placed: list[Deposit] = []
    dx, dy, dz = DEPOSIT_CELL
    ncx = cfg.world_voxels_x // dx if cfg.wrap_x else None
    cells = [(ccx % ncx if ncx else ccx, ccy, ccz) for ccx in range(ox // dx - 1, (ox + S - 1) // dx + 2)
             for ccy in range(oy // dy - 1, (oy + S - 1) // dy + 2) for ccz in range(0, Z // dz + 1)]
    cells = list(dict.fromkeys(cells))
    load_deposit_cells(world, cells)
    for cell in cells:
        for dep in world._deposit_cells[cell]:
            if _apply_deposit(mat, dep, ox, oy, cfg):
                placed.append(dep)
    for sx in range((ox - 8) // SPIRE_CELL, (ox + S + 8) // SPIRE_CELL + 1):
        for sy in range((oy - 8) // SPIRE_CELL, (oy + S + 8) // SPIRE_CELL + 1):
            dep = spire_in_cell(world, sx, sy)
            if dep and _apply_deposit(mat, dep, ox, oy, cfg):
                placed.append(dep)
    # surface lenses: clay pits, bog iron, salt flats, sulphur ...
    nsx = cfg.world_voxels_x // SURFACE_CELL if cfg.wrap_x else None
    scells = [(sx % nsx if nsx else sx, sy) for sx in range((ox - 14) // SURFACE_CELL, (ox + S + 14) // SURFACE_CELL + 1)
              for sy in range((oy - 14) // SURFACE_CELL, (oy + S + 14) // SURFACE_CELL + 1)]
    scells = list(dict.fromkeys(scells))
    load_surface_cells(world, scells)
    for cell in scells:
        for dep in world._surface_cells[cell]:
            if _apply_lens(mat, dep, ox, oy, surf, cfg):
                placed.append(dep)

    # --- volcano conduits ----------------------------------------------------
    for v in world.volcanoes:
        vx, vy = float(_near(cfg, (v.x + 0.5) * vpt, ox)), (v.y + 0.5) * vpt
        if abs(vx - ox - S / 2) > S + 12 or abs(vy - oy - S / 2) > S + 12:
            continue
        dist = np.hypot(gx - vx, gy - vy)[:, :, None]
        below = zz <= surf[:, :, None] - 2
        mat = np.where((dist <= 9) & (dist > 6) & below & (mat != _AIR), _OBSIDIAN, mat)
        mat = np.where((dist <= 6) & below, _MAGMA, mat)

    # --- rivers ----------------------------------------------------------------
    # A river's water surface is interpolated between the water levels of the two tiles a segment
    # joins, so it only ever falls downstream. The ground follows the river, not the other way round:
    # the channel is cut to a bed below that level and the banks are graded towards one level above
    # it, which carves a valley through high ground and raises a levee across a hollow.
    lake_id = f["lake"][ty, tx]
    is_lake = lake_id >= 0
    ocean_w = _bilinear(f["ocean"].astype(float), gx, gy, vpt, cfg.wrap_x) > 0.0
    sea_floor = ocean_w & (surf < cfg.z_sea)
    river_level = np.full((S, S), -1, dtype=np.int32)
    t0x, t1x = ox // vpt - 1, (ox + S) // vpt + 1
    t0y, t1y = max(0, oy // vpt - 1), min(H - 1, (oy + S) // vpt + 1)
    xs_t = [t % W for t in range(t0x, t1x + 1)] if cfg.wrap_x else range(max(0, t0x), min(W - 1, t1x) + 1)
    segs = {s for tyy in range(t0y, t1y + 1) for txx in xs_t for s in world.river_segments.get((txx, tyy), ())}
    if segs:
        wx, wy = _meander(cfg, gx, gy)
        mx, my = gx + wx, gy + wy
        edge = np.full((S, S), np.inf)            # distance to the nearest channel edge (negative inside)
        wz = np.zeros((S, S), dtype=np.int32)
        cut = np.zeros((S, S), dtype=np.int32)
        reach = np.ones((S, S))
        gravel = np.zeros((S, S), dtype=bool)
        hits = []
        for seg in sorted(segs):
            x0, y0, x1, y1, q, l0, l1 = seg
            width = float(np.clip(1.6 * np.sqrt(q), 3, 40))
            shift = float(_near(cfg, x0 * vpt, ox) - x0 * vpt)
            a, b = (x0 * vpt + shift, y0 * vpt), (x1 * vpt + shift, y1 * vpt)
            d2, t = _seg_project(mx, my, a, b)
            e = np.sqrt(d2) - width / 2
            better = e < edge
            if e.min() > width + 6:
                continue
            edge = np.where(better, e, edge)
            wz = np.where(better, cfg.z_sea + np.floor((l0 + t * (l1 - l0)) / cfg.meters_per_z).astype(np.int32), wz)
            cut = np.where(better, 2 if width < 10 else 3, cut)
            reach = np.where(better, width + 6, reach)
            gravel = np.where(better, l0 - l1 > 60, gravel)
            hits.append((seg, a, b))
        active = (edge < reach) & ~sea_floor & ~is_lake
        channel = active & (edge <= 0)
        if active.any():
            k = np.clip(edge / reach, 0, 1)
            k = k * k * (3 - 2 * k)
            graded = np.rint(wz + 1 + (surf - (wz + 1)) * k).astype(np.int32)
            new = np.where(channel, wz - cut, np.where(active, graded, surf))
            n3, a3 = new[:, :, None], active[:, :, None]
            alluvium = np.where(gravel, M.mid("gravel"), np.where(channel, M.mid("sand"), M.mid("silt")))[:, :, None]
            mat = np.where(a3 & (zz > surf[:, :, None]) & (zz <= n3), alluvium, mat)          # levees and raised beds
            mat = np.where(channel[:, :, None] & (zz == n3) & (mat != _MAGMA), alluvium, mat)   # the river bed
            mat = np.where(a3 & (zz > n3), _AIR, mat)
            mat = np.where(channel[:, :, None] & (zz > n3) & (zz <= wz[:, :, None]), _WATER, mat)
            surf = new
            river_level = np.where(channel, wz, -1).astype(np.int32)
            for seg, a, b in hits:
                for dep, t in placers_of_segment(world, seg):
                    px, py = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
                    spot = channel & ((mx - px) ** 2 + (my - py) ** 2 <= dep.radii[0] ** 2)
                    if spot.any():
                        s3 = spot[:, :, None] & (zz <= surf[:, :, None]) & (zz >= surf[:, :, None] - 1)
                        mat = np.where(s3 & (_IS_SOIL[mat] | _IS_LAYER_ROCK[mat]), M.mid(dep.mineral), mat)
                        placed.append(dep)

    # --- lakes and ocean ---------------------------------------------------------
    lake_top = None
    if is_lake.any():
        levels = np.array([l.level_m for l in world.lakes] + [0.0])[lake_id]
        lake_z = np.minimum((cfg.z_sea + np.floor(levels / cfg.meters_per_z)).astype(np.int32), surf)
        depth = np.clip(np.round((levels - f["elevation"][ty, tx]) / 6.0), 2, 12).astype(np.int32)
        bed = np.where(is_lake, lake_z - depth, surf)
        lake3 = is_lake[:, :, None]
        mat = np.where(lake3 & (zz > bed[:, :, None]) & (zz <= lake_z[:, :, None]), _WATER, mat)
        mat = np.where(lake3 & (zz > lake_z[:, :, None]), _AIR, mat)
        surf = bed
        lake_top = lake_z
    wet = ocean_w[:, :, None] & (zz > surf[:, :, None]) & (zz <= cfg.z_sea) & (mat == _AIR)
    mat = np.where(wet, _WATER, mat)
    # frozen surface water
    cold = _bilinear(f["temperature"], gx, gy, vpt, cfg.wrap_x) < -4
    if cold.any():
        is_water = mat == _WATER
        top_water = is_water & ~np.concatenate((is_water[:, :, 1:], np.zeros((S, S, 1), bool)), axis=2)
        mat = np.where(top_water & cold[:, :, None] & (zz >= surf[:, :, None]), _ICE, mat)

    mat = mat.astype(np.uint16)
    surf = surf.astype(np.int32)

    # --- groundwater -----------------------------------------------------------------
    # The water table follows the smooth relief, so it lies deep under hills and comes to the
    # surface in hollows. It never stands above the ground, and it meets rivers, lakes and the sea.
    smooth = cfg.z_sea + _bilinear(f["elevation"], gx, gy, vpt, cfg.wrap_x) / cfg.meters_per_z
    table = np.floor(smooth - _bilinear(f["water_table"], gx, gy, vpt, cfg.wrap_x)).astype(np.int32)
    table = np.minimum(np.maximum(table, cfg.z_sea), surf)
    table = np.where(river_level >= 0, river_level, table)
    if lake_top is not None:
        table = np.where(is_lake, lake_top, table)
    table = np.where(sea_floor, cfg.z_sea, table).astype(np.int32)
    aquifer = np.where(sea_floor | is_lake, 0, f["aquifer"][ty, tx]).astype(np.int8)

    # --- surface vegetation ------------------------------------------------------------
    top = np.take_along_axis(mat, surf[:, :, None].astype(np.intp), axis=2)[:, :, 0]
    above = np.take_along_axis(mat, np.minimum(surf + 1, Z - 1)[:, :, None].astype(np.intp), axis=2)[:, :, 0]
    open_ground = (above == _AIR) & (river_level < 0) & ~is_lake
    sc, per = _scale(cfg, 28.0)
    grove = 0.4 + 1.2 * noise3(gx / sc, gy / sc, 4.4, mix(cfg.seed, "grove"), per)
    p_tree = 0.10 * density * grove * _bilinear(f["tree_cover"], gx, gy, vpt, cfg.wrap_x) / 100.0
    p_under = 0.07 * density * _bilinear(f["vegetation"], gx, gy, vpt, cfg.wrap_x) / 100.0
    u = _lattice(gx, gy, np.zeros_like(gx), mix(cfg.seed, "plant"))
    pick = _lattice(gx, gy, np.ones_like(gx), mix(cfg.seed, "plant_species"))
    is_tree = open_ground & _IS_SOIL[top] & (u < p_tree)
    is_under = open_ground & (_IS_SOIL[top] | _IS_LAYER_ROCK[top]) & ~is_tree & (u >= p_tree) & (u < p_tree + p_under)
    for mask, group in ((is_tree, "tree"), (is_under, "undergrowth")):
        lx, ly = np.nonzero(mask)
        names, keep = [], []
        for i, (a, b) in enumerate(zip(lx.tolist(), ly.tolist())):
            shares = world.flora(int(tx[a, b]), int(ty[a, b]))[group]
            if group == "undergrowth" and not _IS_SOIL[top[a, b]]:
                shares = [sh for sh in shares if F.BY_KEY[sh[0]].kind == F.MOSS]      # bare rock only carries lichen
            if shares:
                names.append(_pick_share(shares, float(pick[a, b])))
                keep.append(i)
        if keep:
            sprouts.append((lx[keep], ly[keep], surf[lx[keep], ly[keep]] + 1, names, 0))

    # a plant survives only if nothing later (river, lake, volcano) took its ground or its air
    plants: list[Plant] = []
    for lx, ly, lz, names, layer in sprouts:
        lz = np.minimum(lz, Z - 1)
        here, below = mat[lx, ly, lz], mat[lx, ly, lz - 1]
        ok = (here == _AIR) & ~np.isin(below, _FLUIDS)
        for a, b, c, name, good in zip(lx.tolist(), ly.tolist(), lz.tolist(), names, ok.tolist()):
            if good and (layer == 0 or c < surf[a, b]):
                plants.append(Plant(name, F.BY_KEY[name].kind, ox + a, oy + b, c, layer))
    # settlements: a living place keeps its buildings, walls and fields clear of wild growth
    from . import layout
    structures = layout.structures_in(world, ox, oy, ox + S, oy + S)
    cleared = layout.settled_mask(world, ox, oy, S, S, plants=True) if structures else None
    if cleared is not None:
        plants = [p for p in plants if p.layer != 0 or not cleared[p.x - ox, p.y - oy]]
    plants.sort(key=lambda p: (p.x, p.y, p.z))

    return Chunk(cx, cy, (ox, oy), mat, surf, placed, table, aquifer, river_level, plants, structures)


def _weighted(species: list, u: float, boost: bool = False):
    """Pick a species by weight with a uniform number u in [0, 1); ``boost`` doubles the magical ones."""
    weights = [sp.weight * (2.0 if boost and (sp.alignment is not None or sp.min_flux) else 1.0) for sp in species]
    u *= sum(weights)
    for sp, w in zip(species, weights):
        u -= w
        if u < 0:
            return sp
    return species[-1]


def _pick_share(shares: list, u: float) -> str:
    u *= sum(w for _, w in shares)
    for key, w in shares:
        u -= w
        if u < 0:
            return key
    return shares[-1][0]
