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

from .core import fbm, mix, noise3, py_rng
from .data import materials as M
from .model import Deposit, Voxel, World

DEPOSIT_CELL = (64, 64, 32)      # voxels; every deposit fits inside one cell's 3x3x3 neighbourhood
SPIRE_CELL = 192                 # adamantine spires: one candidate per horizontal cell
WARP_VOXELS = 110                # how far geological borders wander from the tile grid

_AIR, _WATER, _ICE, _MAGMA, _SEMI = (M.mid(k) for k in ("air", "water", "ice", "magma", "semi_molten_rock"))
_OBSIDIAN = M.mid("obsidian")
_CLS_OF_ID = {m.id: m.cls for m in M.MATERIALS}
_IS_LAYER_ROCK = np.zeros(M.MAX_ID + 1, dtype=bool)
for _m in M.MATERIALS:
    _IS_LAYER_ROCK[_m.id] = _m.cls in M.LAYER_CLASSES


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
    return out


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


def load_deposit_cells(world: World, keys: list[tuple[int, int, int]]) -> None:
    """Generate (and cache) the deposits of many cells with one batched rock lookup."""
    cfg = world.config
    f = world.fields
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
    hosts = hosts_at(world, gxs, gys, zs)
    txs, tys = owning_tile(world, gxs, gys)
    for (key, k, (gx, gy, z)), host, tx, ty in zip(cands, hosts, txs, tys):
        if host is None:
            continue
        cx, cy, cz = key
        r = py_rng(cfg.seed, "deposit_shape", cx, cy, cz, k)
        rock = M.BY_KEY[host]
        flux, align = float(f["arcane_flux"][ty, tx]), int(f["alignment"][ty, tx])
        options, weights = [], []
        for m in M.DEPOSIT_MATERIALS:
            if flux < m.min_flux or (m.alignment is not None and m.alignment != align):
                continue
            for occ in m.occurrences:
                if M.host_matches(occ.host, rock):
                    options.append((m, occ.form))
                    weights.append(occ.weight * (1 + (flux - m.min_flux) / 40.0 if m.cls == M.ARCANE else 1.0))
        if not options or r.random() < 12.0 / (12.0 + sum(weights)):
            continue
        mineral, form = r.choices(options, weights=weights)[0]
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

    def to_dict(self) -> dict:
        return {"cx": self.cx, "cy": self.cy, "origin": list(self.origin), "size": list(self.materials.shape),
                "columns": self.columns_to_list(), "deposits": [d.__dict__ for d in self.deposits]}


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
                "deposits": [{"id": d.id, "mineral": d.mineral, "form": d.form, "host": d.host, "center": list(d.center)}
                             for d in self.deposits]}


def generate_area(world: World, rx: int, ry: int, width: int | None = None, height: int | None = None) -> Area:
    cfg = world.config
    width = width or cfg.embark_size
    height = height or width
    if not (1 <= width <= cfg.max_area_size and 1 <= height <= cfg.max_area_size):
        raise ValueError(f"area size must be 1..{cfg.max_area_size} region tiles per side")
    if ry < 0 or ry + height > cfg.region_height or (not cfg.wrap_x and (rx < 0 or rx + width > cfg.region_width)):
        raise ValueError("area lies outside the world")
    S = cfg.chunk_size
    mat = np.empty((width * S, height * S, cfg.world_z), dtype=np.uint16)
    surf = np.empty((width * S, height * S), dtype=np.int32)
    deposits: dict[str, Deposit] = {}
    for i in range(width):
        for j in range(height):
            c = world.chunk(rx + i, ry + j)
            mat[i * S:(i + 1) * S, j * S:(j + 1) * S] = c.materials
            surf[i * S:(i + 1) * S, j * S:(j + 1) * S] = c.surface
            for d in c.deposits:
                deposits[d.id] = d
    return Area(rx, ry, width, height, (rx * S, ry * S), mat, surf, [deposits[k] for k in sorted(deposits)])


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
    tx, ty = owning_tile(world, gx, gy)
    mat = np.zeros((S, S, Z), dtype=np.uint16)

    # --- strata ------------------------------------------------------------
    for tile_x, tile_y in sorted(set(zip(tx.ravel().tolist(), ty.ravel().tolist()))):
        col = world.column(tile_x, tile_y)
        sel = (tx == tile_x) & (ty == tile_y)
        s3 = surf[:, :, None]
        d = _rock_depth(world, gx3, gy3, zz, s3, col.soil_thickness)
        ids = np.array([M.mid(l.material) for l in col.layers], dtype=np.uint16)
        cum = np.cumsum([l.fraction for l in col.layers])
        rock = ids[np.clip(np.searchsorted(cum, d, side="right"), 0, len(ids) - 1)]
        block = np.where(zz > s3, _AIR, np.where(zz > s3 - col.soil_thickness, M.mid(col.soil_material), rock))
        mat = np.where(sel[:, :, None], block.astype(np.uint16), mat)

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
        n = fbm(gx3 / ps, gy3 / ps, zs / (ps * 0.45) + cav.id * 31.0, mix(cfg.seed, "cavern", cav.id), 3, period_x=pper)
        opened = (band > 0) & (n * (0.55 + 0.45 * band) > 0.6 - 0.22 * cav.openness) & (zs < surf[:, :, None] - 8)
        sub = mat[:, :, z0:z1]
        opened &= _IS_LAYER_ROCK[sub]
        fill = _AIR
        pool = np.broadcast_to(zs < centre[:, :, None] - half * 0.45, opened.shape)
        sub[opened & ~pool] = fill
        sub[opened & pool] = _WATER if cav.water else (_MAGMA if cav.magma else _AIR)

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
    t0x, t1x = ox // vpt - 1, (ox + S) // vpt + 1
    t0y, t1y = max(0, oy // vpt - 1), min(H - 1, (oy + S) // vpt + 1)
    xs_t = [t % W for t in range(t0x, t1x + 1)] if cfg.wrap_x else range(max(0, t0x), min(W - 1, t1x) + 1)
    segs = {s for tyy in range(t0y, t1y + 1) for txx in xs_t for s in world.river_segments.get((txx, tyy), ())}
    if segs:
        sc, per = _scale(cfg, 70.0)
        mx = gx + (noise3(gx / sc, gy / sc, 2.2, mix(cfg.seed, "meander_x"), per) - 0.5) * 60
        my = gy + (noise3(gx / sc, gy / sc, 8.8, mix(cfg.seed, "meander_y"), per) - 0.5) * 60
        for x0, y0, x1, y1, q in sorted(segs):
            width = float(np.clip(1.6 * np.sqrt(q), 3, 40))
            shift = float(_near(cfg, x0 * vpt, ox) - x0 * vpt)
            d2 = _seg_dist2(mx, my, 0.0, (x0 * vpt + shift, y0 * vpt, 0.0), (x1 * vpt + shift, y1 * vpt, 0.0))
            channel = d2 <= (width / 2) ** 2
            if not channel.any():
                continue
            depth = 2 if width < 10 else 3
            bed = surf - depth
            ch3 = channel[:, :, None]
            mat = np.where(ch3 & (zz > bed[:, :, None]) & (zz < surf[:, :, None]), _WATER, mat)
            mat = np.where(ch3 & (zz >= surf[:, :, None]), _AIR, mat)
            surf = np.where(channel, bed, surf)

    # --- lakes and ocean ---------------------------------------------------------
    lake_id = f["lake"][ty, tx]
    if (lake_id >= 0).any():
        levels = np.array([l.level_m for l in world.lakes] + [0.0])[lake_id]
        is_lake = lake_id >= 0
        lake_z = np.minimum((cfg.z_sea + np.floor(levels / cfg.meters_per_z)).astype(np.int32), surf)
        depth = np.clip(np.round((levels - f["elevation"][ty, tx]) / 6.0), 2, 12).astype(np.int32)
        bed = np.where(is_lake, lake_z - depth, surf)
        lake3 = is_lake[:, :, None]
        mat = np.where(lake3 & (zz > bed[:, :, None]) & (zz <= lake_z[:, :, None]), _WATER, mat)
        mat = np.where(lake3 & (zz > lake_z[:, :, None]), _AIR, mat)
        surf = bed
    ocean_w = _bilinear(f["ocean"].astype(float), gx, gy, vpt, cfg.wrap_x) > 0.0
    wet = ocean_w[:, :, None] & (zz > surf[:, :, None]) & (zz <= cfg.z_sea) & (mat == _AIR)
    mat = np.where(wet, _WATER, mat)
    # frozen surface water
    cold = _bilinear(f["temperature"], gx, gy, vpt, cfg.wrap_x) < -4
    if cold.any():
        is_water = mat == _WATER
        top_water = is_water & ~np.concatenate((is_water[:, :, 1:], np.zeros((S, S, 1), bool)), axis=2)
        mat = np.where(top_water & cold[:, :, None] & (zz >= surf[:, :, None]), _ICE, mat)

    return Chunk(cx, cy, (ox, oy), mat.astype(np.uint16), surf.astype(np.int32), placed)
