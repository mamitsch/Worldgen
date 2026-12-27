"""Where a settlement stands on the ground: buildings, walls, fields and ponds.

A ``Structure`` is a rectangle of voxel columns in world coordinates. The
structures of a site are a pure function of (seed, site): the rooms of its floor
plan (history/ruins.py) put on the site's ground, a wall with four gates around a
defended walled town, stairs down to the rooms of a people that lives below, and for a farm the fields, pastures or ponds on the eight region
tiles around the farmstead.

Because every structure has one fixed place in the world, a detailed area only
has to list the structures that touch it. Two neighbouring areas list the same
structure where it crosses their border, so settlements dock as seamlessly as
the ground does, whichever area is computed first.

Structures are logical objects. They are not cut into the voxels yet; the only
thing they change there is that no wild plant grows inside a living place and no
wild creature is placed in it.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .core import py_rng

BUILDING, WALL, FIELD, POND, YARD = "building", "wall", "field", "pond", "yard"
GATE, ENTRANCE = "gate", "entrance"             # an opening in a wall; a stair from the ground down to a room
SLANT = 8                                       # columns a stair may start beside its room, where the ground above is built over
DOORSTEP = 3                                    # voxel columns per side of an entrance


@dataclass(frozen=True)
class Structure:
    site_id: int
    kind: str                       # building | wall | gate | entrance | field | pond | yard (streets and open ground of a living place)
    label: str                      # the room ("market", "barn") or what the field carries ("grain", "pasture")
    x: int                          # world voxel column of the north-west corner
    y: int
    w: int
    h: int
    level: int = 0                  # 0 = on the ground, negative = below, positive = upper floors
    condition: str = "intact"       # state of the room, see history/ruins.py
    room: int | None = None         # id of the room in ``world.site_plan(site_id)``
    ruined: bool = False
    role: str = ""                  # service the building is set aside for: inn, shop_general ... temple (see ROLES), shop_quarter
    quarter: bool = False           # stands in the quarter of the half peoples, see ``_quarter``

    def covers(self, gx: int, gy: int) -> bool:
        return self.x <= gx < self.x + self.w and self.y <= gy < self.y + self.h


# Buildings set aside for services, by the rank of a living place. Another package (inns, shops)
# fills them; here they only get their place. Villages, farms and mines of rank "hamlet" have none.
ROLES = {"village": ("inn", "shop_general"),
         "town": ("inn", "shop_general", "shop_weapons", "shop_armor", "shop_alchemist", "temple"),
         "city": ("inn", "shop_general", "shop_weapons", "shop_armor", "shop_alchemist", "shop_fletcher",
                  "shop_magic", "temple")}
ROLES["stronghold"] = ROLES["town"]
_KEEP = {"throne hall", "keep", "sanctum", "temple", "treasury", "crypt", "royal tomb", "ley tap", "engine hall",
         "reliquary", "brood chamber", "command post"}
_SPARE = ("armory", "forge", "barracks", "library", "cloister", "shrine", "refectory", "well")   # used when a place is small


def _roles(site, plan) -> dict[int, str]:
    """Room id -> role: ordinary rooms nearest the middle, on the ground where the people build on the ground."""
    wanted = ROLES.get(site.rank, ()) if site.ruined is None else ()
    c = plan.size / 2
    free = sorted((r for r in plan.rooms if r.kind not in _KEEP),
                  key=lambda r: (r.kind in _SPARE, r.kind in ("market", "meeting hall"), abs(r.level),
                                 (r.center[0] - c) ** 2 + (r.center[1] - c) ** 2, r.id))
    roles = {}
    holy = [r for r in plan.rooms if r.kind == "temple"]
    if "temple" in wanted and holy:                  # the people's own temple serves, if they built one
        roles[min(holy, key=lambda r: (abs(r.level), r.id)).id] = "temple"
        wanted = tuple(w for w in wanted if w != "temple")
    roles.update((r.id, role) for r, role in zip(free, wanted))
    return roles


def _quarter(world, site, plan, roles: dict[int, str]) -> set[int]:
    """Rooms of the quarter of the half peoples: homes, sheds and stores side by side at the edge of the town. One of them, the
    nearest to the middle, becomes its market (role ``shop_quarter``, added to ``roles``)."""
    from .data.relations import halves_of
    from .history.ruins import DWELLINGS
    if not site.quarter or site.ruined is not None:
        return set()
    free = [r for r in plan.rooms if r.id not in roles and (r.kind in DWELLINGS or r.kind in ("workshop", "storehouse"))]
    if not free:                            # a tiny one: whatever is left
        free = [r for r in plan.rooms if r.id not in roles and r.kind not in _KEEP] or [r for r in plan.rooms if r.id not in roles]
    if not free:
        return set()

    def apart(r, x, y) -> float:
        return (r.center[0] - x) ** 2 + (r.center[1] - y) ** 2

    c = plan.size / 2
    share = sum(halves_of(site).values()) / max(1, site.population)
    n = min(max(1, round(len(free) / 2)), max(3, round(2 * share * len(plan.rooms))))      # small houses, so more of them than people
    outer = sorted(free, key=lambda r: (-apart(r, c, c), r.id))[:max(1, len(free) // 3)]
    first = py_rng(world.config.seed, "quarter", site.id).choice(outer)
    homes = sorted(free, key=lambda r: (abs(r.level - first.level), apart(r, *first.center), r.id))[:n]
    roles[min(homes, key=lambda r: (abs(r.level), apart(r, c, c), r.id)).id] = "shop_quarter"
    return {r.id for r in homes}


def _entrances(plan, roles: dict[int, str]) -> list[tuple]:
    """(room, x, y) of the stairs from the ground to the rooms below: one to every inn, shop and temple down there, and
    one to every other room right below the ground. Each lies above its room, where nothing else stands. Where another
    building covers all of an inn, shop or temple, its stair starts just north or south of it."""
    n = DOORSTEP
    taken = [(r.x, r.y, r.w, r.h) for r in plan.rooms if r.level == 0]
    out = []

    def free(spots, gap: int):
        return next((q for q in spots if not any(q[0] < x + w + gap and x < q[0] + n + gap and q[1] < y + h + gap and y < q[1] + n + gap
                                                 for x, y, w, h in taken)), None)

    for r in sorted((r for r in plan.rooms if r.level < 0 and (r.id in roles or r.level == -1)),
                    key=lambda r: (r.id not in roles, r.id)):
        mx, my = r.x + (r.w - n) // 2, r.y + (r.h - n) // 2
        spots = sorted(((x, y) for x in range(r.x, r.x + r.w - n + 1) for y in range(r.y, r.y + r.h - n + 1)),
                       key=lambda q: (abs(q[0] - mx) + abs(q[1] - my), q))
        spot = free(spots, 1)
        if spot is None and r.id in roles:
            beside = ((x, y) for d in range(1, SLANT + 1) for y in (r.y - d, r.y + r.h - n + d)
                      for x in range(r.x, r.x + r.w - n + 1) if 0 <= y <= plan.size - n)
            spot = free(spots, 0) or free(beside, 0)
        if spot is not None:
            taken.append((*spot, n, n))
            out.append((r, *spot))
    return out


def site_structures(world, site) -> list[Structure]:
    cache = world._structures
    if site.id not in cache:
        if len(cache) > 400:
            cache.pop(next(iter(cache)))
        cache[site.id] = _build(world, site)
    return cache[site.id]


def _build(world, site) -> list[Structure]:
    if site.kind == "lair":             # a hole in the ground; nobody built anything
        return []
    from .stages.settlements import PASTURES, PONDS
    S = world.config.region_tile_voxels
    plan = world.site_plan(site.id)
    ox, oy = plan.region_tile[0] * S, plan.region_tile[1] * S
    ruined = site.ruined is not None
    roles = _roles(site, plan)
    apart = _quarter(world, site, plan, roles)
    out = [Structure(site.id, BUILDING, r.kind, ox + r.x, oy + r.y, r.w, r.h, r.level, r.condition, r.id, ruined,
                     roles.get(r.id, ""), r.id in apart) for r in plan.rooms]
    if not ruined and site.civ_id is not None and site.style != "grove":      # grove builders live among the trees
        label = "farmyard" if site.kind == "farm" else "pit head" if site.kind == "mine" else "streets"
        out.insert(0, Structure(site.id, YARD, label, ox, oy, plan.size, plan.size))
    if site.style == "walled" and site.defenses:
        n = plan.size
        c, state = n // 2, "breached" if ruined else "intact"
        for far in (0, n - 1):                       # a gate two columns wide in the middle of each side, between two towers
            deep = 0 if far == 0 else n - 2
            for kind, label, along, across, w, h in (
                    (WALL, "curtain wall", 0, far, c - 2, 1), (WALL, "gate tower", c - 2, deep, 2, 2), (GATE, "town gate", c, far, 2, 1),
                    (WALL, "gate tower", c + 2, deep, 2, 2), (WALL, "curtain wall", c + 4, far, n - c - 4, 1)):
                out.append(Structure(site.id, kind, label, ox + along, oy + across, w, h, 0, state, None, ruined))
                if label == "curtain wall":          # the corners belong to the walls in the north and south
                    along, w = (1, w - 1) if along == 0 else (along, w - 1)
                out.append(Structure(site.id, kind, label, ox + across, oy + along, h, w, 0, state, None, ruined))
    if not ruined and site.civ_id is not None:
        out += [Structure(site.id, ENTRANCE, r.kind, ox + x, oy + y, DOORSTEP, DOORSTEP, 0, r.condition, r.id, False,
                          roles.get(r.id, ""), r.id in apart) for r, x, y in _entrances(plan, roles)]
    if site.kind == "farm" and site.extent >= 3 and site.rx >= 0:
        rng = py_rng(world.config.seed, "fields", site.id)
        below = site.subtype == "fungus caverns"
        kind = POND if site.subtype in PONDS else FIELD
        crops = ["pasture"] if site.subtype in PASTURES else list(site.resources) or ["grain"]
        k = 0
        for j in range(site.extent):
            for i in range(site.extent):
                tile = (site.rx + i, site.ry + j)
                if tile == tuple(plan.region_tile):
                    continue
                for a, b, w, h in ((3, 3, S - 6, S // 2 - 5), (3, S // 2 + 2, S - 6, S // 2 - 5)):
                    crop = "fallow" if kind == FIELD and len(crops) > 1 and rng.random() < 0.15 else crops[k % len(crops)]
                    k += 1
                    out.append(Structure(site.id, kind, crop, tile[0] * S + a, tile[1] * S + b, w, h, -1 if below else 0))
    return out


def service_buildings(world, site_id: int) -> dict[str, Structure]:
    """Role -> building of a living place, e.g. ``service_buildings(world, 12)["inn"]``."""
    return {st.role: st for st in site_structures(world, world.sites[site_id])
            if st.role and st.kind == BUILDING}


def _cells(world) -> dict[tuple[int, int], list[int]]:
    """Region tile -> sites whose ground covers it."""
    if world._site_cells is None or world._site_cells.get("n") != len(world.sites):
        cells: dict = {"n": len(world.sites)}
        for s in world.sites:
            if s.rx < 0:
                continue
            for j in range(s.extent):
                for i in range(s.extent):
                    cells.setdefault((s.rx + i, s.ry + j), []).append(s.id)
        world._site_cells = cells
    return world._site_cells


def sites_on(world, rx0: int, ry0: int, rx1: int, ry1: int) -> list[int]:
    """Ids of the sites whose ground touches the region tiles [rx0, rx1) x [ry0, ry1)."""
    cells, cfg = _cells(world), world.config
    found: set[int] = set()
    for ry in range(ry0, ry1):
        for rx in range(rx0, rx1):
            found.update(cells.get((rx % cfg.region_width if cfg.wrap_x else rx, ry), ()))
    return sorted(found)


def _near(cfg, st: Structure, gx0: int, gx1: int) -> int:
    """x of a structure, moved by whole circumferences next to the rectangle [gx0, gx1)."""
    if not cfg.wrap_x:
        return st.x
    wv = cfg.world_voxels_x
    return st.x + round(((gx0 + gx1) / 2 - (st.x + st.w / 2)) / wv) * wv


def structures_in(world, gx0: int, gy0: int, gx1: int, gy1: int, level: int | None = None) -> list[Structure]:
    """Structures touching the voxel rectangle [gx0, gx1) x [gy0, gy1), in world coordinates.

    On a planet the rectangle may run past the east edge; structures then keep
    their own coordinates (0 .. world width), as plants and creatures do.
    """
    cfg = world.config
    S = cfg.region_tile_voxels
    out = []
    for sid in sites_on(world, gx0 // S, gy0 // S, -(-gx1 // S), -(-gy1 // S)):
        for st in site_structures(world, world.sites[sid]):
            if level is not None and st.level != level:
                continue
            x = _near(cfg, st, gx0, gx1)
            if x < gx1 and gx0 < x + st.w and st.y < gy1 and gy0 < st.y + st.h:
                out.append(st)
    return out


def add_grounds(world, mask: np.ndarray, site_ids, ox: int, oy: int) -> None:
    """Mark all the ground between the outermost houses and walls of the living places in a settled mask. A town whose
    houses stand among trees has no paved yard, but no pack lives between them either."""
    size_x, size_y = mask.shape
    for sid in site_ids:
        if world.sites[sid].ruined is not None:
            continue
        sts = [st for st in world.structures(sid) if st.level == 0 and st.kind in ("building", "wall", "gate") and not st.ruined]
        if not sts:
            continue
        x0, y0 = min(st.x for st in sts), min(st.y for st in sts)
        near = _near(world.config, sts[0], ox, ox + size_x) - sts[0].x
        x1, y1 = max(st.x + st.w for st in sts), max(st.y + st.h for st in sts)
        mask[max(0, x0 + near - ox):max(0, x1 + near - ox), max(0, y0 - oy):max(0, y1 - oy)] = True


def settled_mask(world, ox: int, oy: int, size_x: int, size_y: int, plants: bool = False) -> np.ndarray | None:
    """Columns [x, y] of a voxel block that lie in the streets, a building, a field or a pond of a living place.

    With ``plants`` the mask is the ground that is kept clear of wild growth:
    peoples who live among trees (grove builders) leave them standing in their fields.
    """
    cfg = world.config
    mask = None
    for st in structures_in(world, ox, oy, ox + size_x, oy + size_y, 0):
        if st.ruined or (plants and st.kind == FIELD and world.sites[st.site_id].style == "grove"):
            continue
        x = _near(cfg, st, ox, ox + size_x)
        if mask is None:
            mask = np.zeros((size_x, size_y), dtype=bool)
        mask[max(0, x - ox):max(0, x + st.w - ox), max(0, st.y - oy):max(0, st.y + st.h - oy)] = True
    return mask
