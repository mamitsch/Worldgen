"""Fauna: which creatures live where, and how dangerous a start area is.

Two things decide the creatures of a place: its habitat (biome, temperature,
savagery, alignment, arcane flux, cavern layer) and its *level*.

``wild_level`` is a field on the world map, like savagery: the level of the
untamed land, high in savage, evil and strongly arcane country. Each start
area ("cell") gets its own level as an input. That level holds in the middle
of the cell; towards the border it blends into the wild level, and the
outermost strip is pure wild level. Because the wild level depends on the
position alone, two neighbouring cells always agree along their common border,
whatever levels they were given and whichever was computed first. A start
area of level 1 therefore has harmless wildlife in the middle and stronger
monsters, mostly from Wizardry, towards its edge.

Creatures are placed like plants: nothing is rolled in sequence. The world is
divided into spawn cells; a hash of the cell decides whether a pack lives
there, which species it is and where its members stand. A pack whose anchor
lies in the pure wild strip looks the same from both sides of a border, so
packs are never cut in half by it.

A tame cell gets one thing more: ``starter_packs`` tops up the weak hostile
packs around its tame middle, so that a new party always finds enough fights
it can win, in a desert as well as in a forest.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core import blur, grid_fbm, mix
from ..data import fauna as A
from ..data.behavior import HOSTILE, behavior_of
from ..model import Creature, World, WATER_LAKE, WATER_OCEAN, WATER_RIVER
from .biomes import Biome

SPAWN_CELL = 16                  # voxels; at most one pack per spawn cell and stream
PACK_RADIUS = 6                  # voxels; how far pack members stand from their anchor
EDGE_STRIP = PACK_RADIUS + 2     # voxels; the outermost strip of a cell has the pure wild level
WILD = 0                         # level argument: the cell has no level of its own
STARTER_CELL_LEVEL = 2.0         # cells of their own level up to this are start cells and get the starter packs
STARTER_MONSTER_LEVEL = 2        # strongest species of a starter pack
STARTER_CLEAR = 32               # voxels around the tamest spot of the cell (inn, party) that stay free of them
STARTER_SPACING = 20             # voxels between two starter packs, less where the ground is short
STARTER_ANYWHERE = ("rogue", "bushwacker", "giant_rat", "orc", "kobold")   # follow people into any country
CROWD = ((5, 1.0), (7, 0.45), (10, 0.3), (13, 0.5), (17, 0.35), (20, 0.2), (23, 0.15))
# ^ (level of the place, share of its monster packs that are really there): the higher the land, the farther its packs
#   hunt and the longer they take to beat, so fewer of them make it dangerous enough. Waters are thinned out like the
#   land, or their packs would be most of what a party sees near a shore. Wildlife is not thinned out.
VARIED_FROM, VARIED_KINDS, VARIED_REACH = 10, 3, 6
# ^ from this level of the place on, no monster makes up more than half of the packs, where so many species live that
#   are at most so many levels below the place. Few kinds live in the water and none of them is that strong, so there
#   all of them count, elders as they are
PLACE_MAX = 40                   # the land itself may be more dangerous than the strongest species: then all are elders
MAX_HEADS = 9                    # largest pack the dangers of a zone make; as many as fit into one group of a fight
ELDER_FROM, ELDER_SHARE = 5, 0.9        # from this level of a place on, its monsters have at least this share of its level
STREAMS = ("land", "air", "water", "cavern1", "cavern2", "cavern3")
_LAYER = {"land": 0, "air": 0, "water": 0, "cavern1": 1, "cavern2": 2, "cavern3": 3}
_MEDIUM = {"land": A.LAND, "air": A.AIR, "water": A.WATER}
_WATER_HABITAT = {WATER_OCEAN: "ocean", WATER_LAKE: "lake", WATER_RIVER: "river"}


def run(world: World) -> None:
    """World stage: the wildness of the land per tile. The danger stage turns it into the final ``wild_level``."""
    cfg = world.config
    H, W = world.shape
    f = world.fields
    rough = grid_fbm(H, W, mix(cfg.seed, "wild_level"), 9, 3, cfg.wrap_x) - 0.5
    wild = (cfg.wild_level_min + 4.0 * f["savagery"] / 100.0 + 3.0 * f["arcane_flux"] / 100.0
            + 2.0 * (f["alignment"] == -1) - 0.5 * (f["alignment"] == 1) + 2.0 * rough)
    f["wild_level"] = np.clip(blur(wild, 1, cfg.wrap_x), 1.0, float(A.MAX_LEVEL))


# ------------------------------------------------------------- levels ----
@dataclass(frozen=True)
class Haven:
    """Tame land around one spot, such as the inn a game starts at.

    It depends on the world position only, not on a cell, so it may reach over the
    border of a cell: every cell calculated with the same haven still joins its neighbours.
    """
    x: int                       # world voxel column of the middle
    y: int
    radius: float                # voxels around it that have the haven's level
    fade: float = 64.0           # voxels over which the level then returns to that of the land
    level: float = 1.0


def wild_level_at(world: World, gx, gy):
    """Wild level of voxel columns (arrays of global coordinates)."""
    from ..voxel import _bilinear
    cfg = world.config
    return _bilinear(world.fields["wild_level"], gx, gy, cfg.voxels_per_tile, cfg.wrap_x)


def resolve_level(cfg, level) -> float:
    """The level argument of an area: None = the configured start level, WILD = no own level."""
    level = cfg.start_level if level is None else level
    if level != WILD and not (1 <= level <= A.MAX_LEVEL):
        raise ValueError(f"level must be 1..{A.MAX_LEVEL}, or 0 for the wild level")
    return float(level)


def level_at(world: World, gx, gy, rect: tuple[int, int, int, int], level: float, haven: Haven | None = None):
    """Level of voxel columns for a cell covering ``rect`` = (x0, y0, x1, y1) with the given cell level.

    Inside the cell the level is the cell's own in the middle and the wild
    level in the outermost strip, with a smooth ramp between. Outside the cell
    it is the wild level. A ``haven`` tames the land around its middle on top of that.
    """
    wild = wild_level_at(world, gx, gy)
    if level == WILD:
        return _soothe(world, gx, gy, wild, haven)
    x0, y0, x1, y1 = rect
    gx, gy = np.asarray(gx, float), np.asarray(gy, float)
    d = np.minimum(np.minimum(gx - x0, x1 - 1 - gx), np.minimum(gy - y0, y1 - 1 - gy))
    half = min(x1 - x0, y1 - y0) / 2.0
    ramp = max(1.0, world.config.level_edge_band * (half - EDGE_STRIP))
    t = np.clip(1.0 - (d - EDGE_STRIP) / ramp, 0.0, 1.0)
    t = t * t * (3 - 2 * t)
    return _soothe(world, gx, gy, level + (wild - level) * t, haven)


def _soothe(world: World, gx, gy, level, haven: Haven | None):
    """``level`` lowered to the haven's level around its middle, untouched beyond its rim, never raised."""
    if haven is None:
        return level
    dx = np.asarray(gx, float) - haven.x
    if world.config.wrap_x:
        half = world.config.world_voxels_x / 2.0
        dx = (dx + half) % (2 * half) - half
    d = np.hypot(dx, np.asarray(gy, float) - haven.y)
    t = np.clip((d - haven.radius) / max(1.0, haven.fade), 0.0, 1.0)
    t = t * t * (3 - 2 * t)
    return np.minimum(level, haven.level + (level - haven.level) * t)


def individual_level(cfg, species: "A.Creature", place: float) -> int:
    """Level of one creature: that of its species, but in deadly land even an orc is a veteran.

    Not every habitat has monsters for the highest tiers, and no species is above level 20. So the danger
    of a place counts: a monster there has at least ``ELDER_SHARE`` of its level. Wildlife stays
    as it is, and so do worlds without danger zones; ``cfg`` None = a dungeon."""
    if species.benign or place < ELDER_FROM or (cfg is not None and not cfg.danger_zones):
        return species.level
    return max(species.level, round(ELDER_SHARE * float(place)))


def pack_heads(cfg, species: "A.Creature", size: int, place: float, u: float) -> int:
    """Heads of a pack in land of the given level: in dangerous land loners band together and packs are larger.
    ``u`` (0 to 1) decides about the fraction."""
    from .danger import heads_of
    if species.benign or cfg is None or not cfg.danger_zones or not (n := heads_of(place)):
        return size
    return max(size, min(MAX_HEADS, int(n + u)))


# ------------------------------------------------------------ species ----
def _habitat(world: World, x: int, y: int, stream: str) -> str:
    f = world.fields
    if stream.startswith("cavern"):
        return stream
    if stream == "water":
        return _WATER_HABITAT.get(int(f["water"][y, x]), "river")
    name = Biome(int(f["biome"][y, x])).name.lower()
    return "ocean" if name.startswith("ocean") else name


def tile_fauna(world: World, x: int, y: int, level: float, stream: str = "land") -> list[tuple[str, float]]:
    """Creatures of one world tile at a given level with their shares, most common first.

    ``stream`` is where they live: "land", "air", "water" or "cavern1" .. "cavern3".
    The level is the level of the place itself; cavern layers are not added here.
    """
    cfg = world.config
    level = round(min(float(level), A.MAX_LEVEL) * 2) / 2
    key = (x, y, stream, level)
    cache = world._fauna
    if key not in cache:
        f = world.fields
        habitat = _habitat(world, x, y, stream)
        temp, flux, align = float(f["temperature"][y, x]), float(f["arcane_flux"][y, x]), int(f["alignment"][y, x])
        underground = stream.startswith("cavern")
        savagery = 100.0 if underground else float(f["savagery"][y, x])
        medium = _MEDIUM.get(stream)
        pools: dict[bool, list] = {True: [], False: []}        # ordinary wildlife, everything else
        for c in A.FAUNA:
            if habitat not in c.habitats or (medium and c.medium != medium):
                continue
            if underground and c.medium == A.WATER:
                continue
            if not A.eligible(c, flux, align, savagery):
                continue
            if not underground and not (c.temp[0] <= temp <= c.temp[1]):
                continue
            w = c.weight * A.level_weight(c, level) * (cfg.wizardry_share if c.wizardry else 1.0)
            if c.alignment is not None or c.min_flux:
                w *= 2.0                                   # the magical fauna stands out, like the magical flora
            if w > 0:
                pools[c.benign].append((c.key, w))
        pools[False] = _varied(pools[False], level, stream == "water")
        # each pool is normalised on its own: where no monster matches the level of the place,
        # the strongest ones that live there take its share instead of leaving it to the deer
        quota = A.wildlife_share(level)
        if not pools[False] or not pools[True]:
            quota = 1.0 if pools[True] else 0.0
        items = []
        for benign, share in ((True, quota), (False, 1.0 - quota)):
            total = sum(w for _, w in pools[benign])
            items += [(k, round(share * w / total, 4)) for k, w in pools[benign]]
        cache[key] = sorted((it for it in items if it[1] > 0), key=lambda t: (-t[1], t[0]))
    return cache[key]


def _varied(pool: list[tuple[str, float]], level: float, water: bool = False) -> list[tuple[str, float]]:
    """The monsters of a tile with none of them more common than all others together, see ``VARIED_FROM``."""
    if water and level >= VARIED_FROM:
        pool = [(k, A.BY_KEY[k].weight) for k, _ in pool]
        if len(pool) < 2:
            return pool
    elif level < VARIED_FROM or sum(A.BY_KEY[k].level >= level - VARIED_REACH for k, _ in pool) < VARIED_KINDS:
        return pool
    top = max(pool, key=lambda t: t[1])
    rest = sum(w for _, w in pool) - top[1]
    return [(k, min(w, rest)) for k, w in pool]


def _pick(shares: list, u: float) -> str:
    u *= sum(w for _, w in shares)
    for key, w in shares:
        u -= w
        if u < 0:
            return key
    return shares[-1][0]


# ---------------------------------------------------------- placement ----
def _cavern_floors(world: World, mat: np.ndarray, surf: np.ndarray) -> dict[int, np.ndarray]:
    """Per cavern layer: z of the lowest dry floor voxel of each column, -1 where the layer is closed."""
    from ..voxel import _AIR, _FLUIDS
    cfg = world.config
    out = {}
    for cav in world.caverns:
        centre = cfg.z_sea - cav.depth_below_sea + 0.25 * (surf - cfg.z_sea).clip(0, None)
        reach = cav.thickness / 2 + 8
        z0 = max(3, int(centre.min() - reach))
        z1 = min(mat.shape[2], int(centre.max() + reach) + 1)
        zs = np.arange(z0, z1)[None, None, :]
        sub, below = mat[:, :, z0:z1], mat[:, :, z0 - 1:z1 - 1]
        floor = ((sub == _AIR) & ~np.isin(below, _FLUIDS) & (np.abs(zs - centre[:, :, None]) <= reach)
                 & (zs < surf[:, :, None] - 4))
        out[cav.id] = np.where(floor.any(axis=2), z0 + floor.argmax(axis=2), -1).astype(np.int32)
    return out


def populate(world: World, area) -> list[Creature]:
    """Creatures of a start area. Pure function of (config, area rectangle, area level, haven)."""
    from ..voxel import _AIR, _FLUIDS, _WATER, _lattice, owning_tile
    cfg = world.config
    f = world.fields
    mat, surf = area.materials, area.surface
    nx, ny, Z = mat.shape
    x0, y0 = area.origin
    rect = (x0, y0, x0 + nx, y0 + ny)
    wv = cfg.world_voxels_x
    ncx = wv // SPAWN_CELL if cfg.wrap_x else None
    world_h = cfg.region_height * cfg.chunk_size
    floors = area.cavern_floors = _cavern_floors(world, mat, surf)
    ii = np.arange(nx)[:, None], np.arange(ny)[None, :]
    above = mat[ii[0], ii[1], np.minimum(surf + 1, Z - 1)]
    ground = mat[ii[0], ii[1], surf]
    stands = (above == _AIR) & ~np.isin(ground, _FLUIDS) & (area.river_level < 0)
    swims = above == _WATER
    density = cfg.fauna_density

    # every spawn cell whose pack could reach into the area
    cxs = np.arange((x0 - PACK_RADIUS) // SPAWN_CELL, (x0 + nx - 1 + PACK_RADIUS) // SPAWN_CELL + 1)
    cys = np.arange((y0 - PACK_RADIUS) // SPAWN_CELL, (y0 + ny - 1 + PACK_RADIUS) // SPAWN_CELL + 1)
    ccx, ccy = np.meshgrid(cxs, cys, indexing="ij")
    ccx, ccy = ccx.ravel(), ccy.ravel()
    hx = ccx % ncx if ncx else ccx                        # the hash sees wrapped cells, so packs close around the planet
    creatures: list[Creature] = []
    taken: set[tuple[int, int, int]] = set()
    for si, stream in enumerate(STREAMS):
        seed = mix(cfg.seed, "fauna", stream)
        zero = np.zeros_like(hx)
        ax = ccx * SPAWN_CELL + (_lattice(hx, ccy, zero + 1, seed) * SPAWN_CELL).astype(np.int64)
        ay = ccy * SPAWN_CELL + (_lattice(hx, ccy, zero + 2, seed) * SPAWN_CELL).astype(np.int64)
        inside = (ay >= 0) & (ay < world_h) & (cfg.wrap_x | ((ax >= 0) & (ax < wv)))
        tx, ty = owning_tile(world, ax, ay)
        layer = _LAYER[stream]
        lvl = np.clip(level_at(world, ax, ay, rect, area.level, area.haven) + cfg.cavern_level_step * layer, 1, PLACE_MAX if cfg.danger_zones else A.MAX_LEVEL)
        if stream == "land":
            chance = 0.16 + 0.30 * f["vegetation"][ty, tx] / 100.0
        elif stream == "air":
            chance = np.full(len(ax), 0.10)
        elif stream == "water":
            chance = np.full(len(ax), 0.22)
        else:
            chance = np.full(len(ax), 0.30)
        u_there = _lattice(hx, ccy, zero + 3, seed)
        spawn = inside & (u_there < chance * density)
        thinned = chance * density * (np.interp(lvl, *zip(*CROWD)) if _LAYER[stream] == 0 else 1.0)
        u_species = _lattice(hx, ccy, zero + 4, seed)
        u_size = _lattice(hx, ccy, zero + 5, seed)
        u_more = _lattice(hx, ccy, zero + 6, seed)
        for i in np.nonzero(spawn)[0].tolist():
            shares = tile_fauna(world, int(tx[i]), int(ty[i]), float(lvl[i]), stream)
            if not shares:
                continue
            sp = A.BY_KEY[_pick(shares, float(u_species[i]))]
            if not sp.benign and u_there[i] >= thinned[i]:
                continue
            size = sp.group[0] + int(u_size[i] * (sp.group[1] - sp.group[0] + 1))
            size = pack_heads(cfg, sp, size, lvl[i], float(u_more[i]))
            k = np.arange(size)
            cell = (np.full(size, hx[i]), np.full(size, ccy[i]))
            mx = int(ax[i]) + (_lattice(*cell, 10 + 3 * k, seed) * (2 * PACK_RADIUS + 1)).astype(np.int64) - PACK_RADIUS
            my = int(ay[i]) + (_lattice(*cell, 11 + 3 * k, seed) * (2 * PACK_RADIUS + 1)).astype(np.int64) - PACK_RADIUS
            uz = _lattice(*cell, 12 + 3 * k, seed)
            group = f"{stream}:{int(hx[i])}:{int(ccy[i])}"
            for m in range(size):
                lx, ly = int(mx[m]) - x0, int(my[m]) - y0
                if not (0 <= lx < nx and 0 <= ly < ny):
                    continue                              # this member belongs to the neighbouring cell
                s = int(surf[lx, ly])
                if stream == "land":
                    if not stands[lx, ly]:
                        continue
                    z = s + 1
                elif stream == "water":
                    if not swims[lx, ly]:
                        continue
                    depth = 1
                    while s + 1 + depth < Z and mat[lx, ly, s + 1 + depth] == _WATER:
                        depth += 1
                    z = s + 1 + int(float(uz[m]) * depth)
                elif stream == "air":
                    z = s + 3 + int(float(uz[m]) * 8)
                    if z >= Z or mat[lx, ly, z] != _AIR:
                        continue
                else:
                    z = int(floors[layer][lx, ly])
                    if z < 0:
                        continue
                    if sp.medium == A.AIR and z + 1 < Z and mat[lx, ly, z + 1] == _AIR:
                        z += 1
                if (lx, ly, z) in taken:
                    continue
                taken.add((lx, ly, z))
                gx = (x0 + lx) % wv if cfg.wrap_x else x0 + lx
                creatures.append(Creature(sp.key, sp.kind, individual_level(cfg, sp, lvl[i]), gx, y0 + ly, z, layer, group, sp.source))
    creatures.sort(key=lambda c: (c.x, c.y, c.z))
    return creatures


def is_starter(c: Creature) -> bool:
    """A hostile creature of the surface that a party of level 1 can take on."""
    return (c.layer == 0 and c.level <= STARTER_MONSTER_LEVEL and A.BY_KEY[c.species].medium == A.LAND
            and behavior_of(c.species).temper == HOSTILE)


def _starter_species(world: World, x: int, y: int) -> list[tuple[str, float]]:
    """Weak hostile species for a tile: those at home there, and where they are few also the ones that go anywhere."""
    f = world.fields
    flux, align, savagery = float(f["arcane_flux"][y, x]), int(f["alignment"][y, x]), float(f["savagery"][y, x])
    habitat, temp = _habitat(world, x, y, "land"), float(f["temperature"][y, x])
    share = lambda c: world.config.wizardry_share if c.wizardry else 1.0        # noqa: E731
    out = [(c.key, c.weight * share(c)) for c in A.FAUNA
           if c.level <= STARTER_MONSTER_LEVEL and c.medium == A.LAND and habitat in c.habitats
           and c.temp[0] <= temp <= c.temp[1] and A.eligible(c, flux, align, savagery)
           and behavior_of(c.key).temper == HOSTILE]
    out = [t for t in out if t[1] > 0]
    if len(out) < 3:
        known = {k for k, _ in out}
        out += [(k, share(A.BY_KEY[k])) for k in STARTER_ANYWHERE if k not in known and share(A.BY_KEY[k]) > 0]
    return out


def starter_packs(world: World, area, settled: np.ndarray | None = None) -> int:
    """Top up a start cell to ``config.starter_packs`` weak hostile packs. Returns how many were added.

    They stand on the tamest free ground of the cell, wherever ``area.level_map`` has it,
    but not within ``STARTER_CLEAR`` of its middle and never where they could reach the
    border strip, so the seams to the neighbours stay as they are. ``settled`` marks the
    columns of living places. A cell that is mostly water or town may hold fewer.
    """
    from ..voxel import _AIR, _FLUIDS, _lattice, owning_tile
    cfg = world.config
    if area.level == WILD or area.level > STARTER_CELL_LEVEL:
        return 0
    have = len({c.group for c in area.creatures if is_starter(c)})
    want = round(cfg.starter_packs * min(1.0, cfg.fauna_density)) - have
    mat, surf = area.materials, area.surface
    nx, ny, Z = mat.shape
    margin = EDGE_STRIP + PACK_RADIUS
    if want <= 0 or min(nx, ny) <= 2 * margin:
        return 0
    x0, y0 = area.origin
    ix, iy = np.arange(nx)[:, None], np.arange(ny)[None, :]
    free = ((mat[ix, iy, np.minimum(surf + 1, Z - 1)] == _AIR) & ~np.isin(mat[ix, iy, surf], _FLUIDS)
            & (area.river_level < 0))
    if settled is not None:
        free &= ~settled
    for c in area.creatures:
        if c.layer == 0:
            free[(c.x - x0) % cfg.world_voxels_x, c.y - y0] = False

    lvl = area.level_map
    haven = getattr(area, "haven", None)                   # the tame ground around the inn, where the party starts
    mid = (((haven.x - x0) % cfg.world_voxels_x if cfg.wrap_x else haven.x - x0, haven.y - y0) if haven is not None
           else np.argwhere(lvl <= lvl.min() + 0.05).mean(axis=0))
    ax, ay = np.nonzero(free[margin:nx - margin, margin:ny - margin])
    ax, ay = ax + margin, ay + margin
    far = np.hypot(ax - mid[0], ay - mid[1]) >= STARTER_CLEAR
    ax, ay = ax[far], ay[far]
    seed = mix(cfg.seed, "starter_packs")
    hx = (x0 + ax) % cfg.world_voxels_x if cfg.wrap_x else x0 + ax
    zero = np.zeros_like(hx)
    # tamest ground first, in steps of half a level; within a step the hash decides
    order = np.argsort(np.floor(lvl[ax, ay] * 2) + _lattice(hx, y0 + ay, zero, seed), kind="stable")
    around = [(dx, dy) for dx in range(-PACK_RADIUS, PACK_RADIUS + 1) for dy in range(-PACK_RADIUS, PACK_RADIUS + 1)]
    anchors: list[tuple[int, int]] = []
    added = 0
    for spacing in (STARTER_SPACING, STARTER_SPACING // 2, PACK_RADIUS):
        open_ = np.ones(len(order), dtype=bool)
        ox, oy = ax[order], ay[order]
        for px, py in anchors:
            open_ &= np.hypot(ox - px, oy - py) >= spacing
        while added < want and open_.any():
            i = int(open_.argmax())
            px, py = int(ox[i]), int(oy[i])
            open_[i] = False
            gx, gy = int(x0 + px) % cfg.world_voxels_x if cfg.wrap_x else x0 + px, y0 + py
            key = np.full(len(around) + 2, gx), np.full(len(around) + 2, gy), np.arange(len(around) + 2) + 1
            u = _lattice(*key, seed)
            tx, ty = owning_tile(world, np.array([gx]), np.array([gy]))
            sp = A.BY_KEY[_pick(_starter_species(world, int(tx[0]), int(ty[0])), float(u[0]))]
            size = sp.group[0] + int(u[1] * (sp.group[1] - sp.group[0] + 1))
            spots = [around[k] for k in np.argsort(u[2:]) if free[px + around[k][0], py + around[k][1]]][:size]
            if len(spots) < size:
                continue                                  # a cliff, a shore, a gap between two houses
            for dx, dy in spots:
                lx, ly = px + dx, py + dy
                free[lx, ly] = False
                cx = int(x0 + lx) % cfg.world_voxels_x if cfg.wrap_x else x0 + lx
                area.creatures.append(Creature(sp.key, sp.kind, sp.level, cx, y0 + ly, int(surf[lx, ly]) + 1, 0,
                                               f"starter:{gx}:{gy}", sp.source))
            anchors.append((px, py))
            added += 1
            open_ &= np.hypot(ox - px, oy - py) >= spacing
        if added >= want:
            break
    area.creatures.sort(key=lambda c: (c.x, c.y, c.z))
    return added
