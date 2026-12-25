"""Where a settlement stands on the ground: buildings, walls, fields and ponds.

A ``Structure`` is a rectangle of voxel columns in world coordinates. The
structures of a site are a pure function of (seed, site): the rooms of its floor
plan (history/ruins.py) put on the site's ground, a wall around a defended
walled town, and for a farm the fields, pastures or ponds on the eight region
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


@dataclass(frozen=True)
class Structure:
    site_id: int
    kind: str                       # building | wall | field | pond | yard (streets and open ground of a living place)
    label: str                      # the room ("market", "barn") or what the field carries ("grain", "pasture")
    x: int                          # world voxel column of the north-west corner
    y: int
    w: int
    h: int
    level: int = 0                  # 0 = on the ground, negative = below, positive = upper floors
    condition: str = "intact"       # state of the room, see history/ruins.py
    room: int | None = None         # id of the room in ``world.site_plan(site_id)``
    ruined: bool = False
    role: str = ""                  # service the building is set aside for: inn, shop_general ... temple (see ROLES)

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
    out = [Structure(site.id, BUILDING, r.kind, ox + r.x, oy + r.y, r.w, r.h, r.level, r.condition, r.id, ruined,
                     roles.get(r.id, "")) for r in plan.rooms]
    if not ruined and site.civ_id is not None and site.style != "grove":      # grove builders live among the trees
        label = "farmyard" if site.kind == "farm" else "pit head" if site.kind == "mine" else "streets"
        out.insert(0, Structure(site.id, YARD, label, ox, oy, plan.size, plan.size))
    if site.style == "walled" and site.defenses:
        n = plan.size
        for x, y, w, h in ((0, 0, n, 1), (0, n - 1, n, 1), (0, 1, 1, n - 2), (n - 1, 1, 1, n - 2)):
            out.append(Structure(site.id, WALL, "curtain wall", ox + x, oy + y, w, h, 0,
                                 "breached" if ruined else "intact", None, ruined))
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
    return {st.role: st for st in site_structures(world, world.sites[site_id]) if st.role}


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
