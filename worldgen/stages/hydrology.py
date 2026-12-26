"""Stages 2 and 4 - erosion, drainage, rivers and lakes.

Depressions are filled with priority-flood (Barnes et al.), every land tile
drains along the steepest descent of the filled surface, and discharge is
accumulated downstream. Erosion uses a stream-power rule: the more water and
the steeper the drop, the more a tile is lowered towards its receiver.
"""
from __future__ import annotations

import heapq

import numpy as np

from ..core import components, pad_grid, py_rng
from ..model import Lake, River, World, WATER_LAKE, WATER_NONE, WATER_OCEAN, WATER_RIVER
from ..names import make_name

_NEI8 = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
_EPS = 0.01


def priority_flood(elev: np.ndarray, ocean: np.ndarray, wrap_x: bool = False) -> np.ndarray:
    """Raise every land depression to its spill level (plus a tiny gradient)."""
    H, W = elev.shape
    e = elev.ravel().tolist()
    filled = list(e)
    closed = bytearray(ocean.ravel().astype(np.uint8).tobytes())
    near_ocean = np.zeros((H, W), dtype=bool)
    po = pad_grid(ocean, 1, wrap_x, fill=False)
    for dy, dx in _NEI8:
        near_ocean |= po[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
    outlet = ~ocean & near_ocean
    outlet[0, :] |= ~ocean[0, :]
    outlet[-1, :] |= ~ocean[-1, :]
    if not wrap_x:
        outlet[:, 0] |= ~ocean[:, 0]
        outlet[:, -1] |= ~ocean[:, -1]
    heap = []
    for i in np.nonzero(outlet.ravel())[0].tolist():
        closed[i] = 1
        heap.append((e[i], i))
    heapq.heapify(heap)
    while heap:
        h, i = heapq.heappop(heap)
        y, x = divmod(i, W)
        for dy, dx in _NEI8:
            ny, nx = y + dy, x + dx
            if wrap_x:
                nx %= W
            if 0 <= ny < H and 0 <= nx < W:
                n = ny * W + nx
                if not closed[n]:
                    closed[n] = 1
                    f = e[n] if e[n] > h + _EPS else h + _EPS
                    filled[n] = f
                    heapq.heappush(heap, (f, n))
    return np.array(filled).reshape(H, W)


def receivers(filled: np.ndarray, ocean: np.ndarray, wrap_x: bool = False) -> np.ndarray:
    """Index of the steepest-descent neighbour for every land tile (-1 = none)."""
    H, W = filled.shape
    surf = np.where(ocean, -1e9, filled)        # any ocean neighbour is a valid outlet
    pad = pad_grid(surf, 1, wrap_x, fill=np.inf)
    yy, xx = np.mgrid[0:H, 0:W]
    best = np.zeros((H, W))
    recv = np.full((H, W), -1, dtype=np.int64)
    for dy, dx in _NEI8:
        nb = pad[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
        drop = (filled - nb) / (1.41421356 if dy and dx else 1.0)
        better = drop > best
        best = np.where(better, drop, best)
        recv = np.where(better, (yy + dy) * W + (xx + dx) % W, recv)
    recv[ocean] = -1
    return recv


def accumulate(filled: np.ndarray, recv: np.ndarray, source: np.ndarray, ocean: np.ndarray) -> np.ndarray:
    acc = np.where(ocean, 0.0, source).ravel().tolist()
    r = recv.ravel().tolist()
    order = np.argsort(np.where(ocean, -np.inf, filled).ravel(), kind="stable")[::-1].tolist()
    for i in order:
        j = r[i]
        if j >= 0:
            acc[j] += acc[i]
    return np.array(acc).reshape(filled.shape)


def erode(world: World) -> None:
    """Carve valleys before the climate exists (uniform rain)."""
    cfg = world.config
    elev, ocean = world.fields["elevation"], world.fields["ocean"]
    land = ~ocean
    for _ in range(cfg.erosion_iterations):
        filled = priority_flood(elev, ocean, cfg.wrap_x)
        recv = receivers(filled, ocean, cfg.wrap_x)
        acc = accumulate(filled, recv, np.ones_like(elev), ocean)
        # shallow pits silt up, deep ones survive as lake basins
        depth = filled - elev
        elev = np.where(land & (depth < cfg.lake_min_depth_m), filled, elev)
        target = np.where(recv >= 0, np.maximum(elev.ravel()[np.clip(recv, 0, None)], 0.0), elev)
        cut = np.clip(0.035 * np.sqrt(acc), 0, 0.5) * np.clip(elev - target, 0, None)
        elev = np.where(land, np.maximum(elev - cut, 0.5), elev)
    world.fields["elevation"] = elev


def run(world: World) -> None:
    """Final drainage with real rainfall: discharge, lakes, rivers."""
    cfg = world.config
    H, W = world.shape
    f = world.fields
    elev, ocean = f["elevation"], f["ocean"]
    land = ~ocean
    rng = py_rng(cfg.seed, "hydrology")

    filled = priority_flood(elev, ocean, cfg.wrap_x)
    depth = filled - elev
    elev = np.where(land & (depth < cfg.lake_min_depth_m), filled, elev)
    f["elevation"] = elev
    recv = receivers(filled, ocean, cfg.wrap_x)
    # frozen ground and deserts contribute little runoff
    runoff = f["rainfall"] / 1000.0 * np.clip((f["temperature"] + 12) / 12, 0.15, 1.0)
    acc = accumulate(filled, recv, runoff, ocean)

    # --- lakes -------------------------------------------------------------
    lake_mask = land & (filled - elev >= cfg.lake_min_depth_m)
    _, comps = components(lake_mask, wrap_x=cfg.wrap_x)
    lake_id = np.full((H, W), -1, dtype=np.int32)
    for tiles in comps:
        lid = len(world.lakes)
        level = float(np.median([filled[y, x] for x, y in tiles]))
        world.lakes.append(Lake(lid, "Lake " + make_name(rng, eastern=world.config.eastern), tiles, round(level, 1)))
        for x, y in tiles:
            lake_id[y, x] = lid

    # --- rivers ------------------------------------------------------------
    is_river = land & (acc >= cfg.river_threshold)
    rflat, aflat, rivflat = recv.ravel(), acc.ravel(), is_river.ravel()
    upstream: dict[int, list[int]] = {}
    mouths = []
    for i in np.nonzero(rivflat)[0].tolist():
        j = int(rflat[i])
        if j >= 0 and rivflat[j]:
            upstream.setdefault(j, []).append(i)
        else:
            mouths.append(i)
    oflat, lflat = ocean.ravel(), lake_id.ravel()
    stack = [(m, None) for m in sorted(mouths, key=lambda i: -aflat[i])]
    segments: dict[tuple[int, int], list] = {}
    while stack:
        start, parent = stack.pop(0)
        rid = len(world.rivers)
        path, cur = [start], start
        while True:
            ups = sorted(upstream.get(cur, []), key=lambda i: -aflat[i])
            if not ups:
                break
            for other in ups[1:]:
                stack.append((other, rid))
            cur = ups[0]
            path.append(cur)
        j = int(rflat[start])
        mouth = "river" if parent is not None else ("map_edge" if j < 0 else "ocean" if oflat[j] else "lake")
        tiles = [(i % W, i // W) for i in reversed(path)]
        world.rivers.append(River(rid, "River " + make_name(rng, eastern=world.config.eastern), tiles, round(float(aflat[start]), 1), parent, mouth))
    level = water_levels(world, filled, recv, lake_id)
    vflat = level.ravel()
    for r in world.rivers:
        r.levels = [round(float(level[y, x]), 1) for x, y in r.path]
    for i in np.nonzero(rivflat)[0].tolist():
        j = int(rflat[i])
        if j < 0 or (lflat[i] >= 0 and lflat[i] == lflat[j]):      # inside a lake the lake itself is the water body
            continue
        x0, y0, y1 = i % W + 0.5, i // W + 0.5, j // W + 0.5
        dxw = j % W - i % W
        x1 = x0 + (dxw - W if dxw > 1 else dxw + W if dxw < -1 else dxw)     # keep the segment short across the date line
        seg = (x0, y0, x1, y1, float(aflat[i]), float(vflat[i]), float(vflat[j]))
        segments.setdefault((i % W, i // W), []).append(seg)
        segments.setdefault((j % W, j // W), []).append(seg)
    world.river_segments = segments

    water = np.full((H, W), WATER_NONE, dtype=np.int8)
    water[is_river] = WATER_RIVER
    water[lake_id >= 0] = WATER_LAKE
    water[ocean] = WATER_OCEAN
    f.update(filled=filled, receiver=recv, discharge=acc, water=water, lake=lake_id, water_level=level)


def water_levels(world: World, filled: np.ndarray, recv: np.ndarray, lake_id: np.ndarray) -> np.ndarray:
    """Water level (metres) of the stream draining every land tile.

    A stream runs one z-level below its banks and takes the lake level inside
    a lake. Levels are fixed from the outlets upstream, so that a tile is never
    lower than the tile it drains into: followed downstream, the water level
    falls or stays flat all the way to the sea. The voxel stage interpolates
    these levels along each river segment.
    """
    cfg = world.config
    elev, ocean = world.fields["elevation"], world.fields["ocean"]
    lake_level = np.array([l.level_m for l in world.lakes] + [0.0])[lake_id]
    base = np.where(lake_id >= 0, lake_level, elev - cfg.meters_per_z)
    base = np.where(ocean, 0.0, np.maximum(base, 0.0)).ravel().tolist()
    r = recv.ravel().tolist()
    order = np.argsort(np.where(ocean, -np.inf, filled).ravel(), kind="stable").tolist()
    for i in order:                      # outlets first: a receiver is always settled before its sources
        j = r[i]
        if j >= 0 and base[j] > base[i]:
            base[i] = base[j]
    return np.array(base).reshape(filled.shape)
