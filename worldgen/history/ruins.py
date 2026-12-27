"""Floor plans of sites and ruins, as logical structure.

A plan is a pure function of (seed, site record, history). It is computed on
demand like a voxel chunk and never stored. Three things shape it:

* the culture that built the site picks the layout family (``Site.style``):
  walled town, carved hall, grove, tower, warren, step pyramid, grid camp, vault;
* the site's role and history pick the rooms: a capital has a throne hall, a
  people that tapped the ley lines has a tap chamber, a site with burials has a
  crypt, book copies need a library;
* the cause of its fall decides the state of every room: a razed town is burnt
  and looted, a plague town stands intact with sealed houses, an arcane surge
  leaves a crater of fused glass around the ley works.

Artifacts, book copies and tombs recorded by the history are placed in rooms, so
a ruin holds exactly what the chronicle says was lost there.

Cells are voxel columns: a plan of 48 x 48 cells covers one region tile.
``region_tile`` says where it sits, so a later voxel stage can carve it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

from ..core import py_rng
from ..data.cultures import CULTURE_BY_RACE

PRIME, SECURE, COMMON = "prime", "secure", "common"
_SECURE_ROOMS = {"treasury", "crypt", "royal tomb", "ley tap", "engine hall", "ley core", "stasis hall", "reliquary"}
_PRIME_ROOMS = {"throne hall", "keep", "sanctum", "market", "temple", "great hall", "command post", "sealed gate",
                "meeting hall", "brood chamber"}
_DWELLING = {"walled": "house", "hall": "quarters", "grove": "tree dwelling", "tower": "chamber", "warren": "burrow",
             "pyramid": "dwelling", "grid": "cell block", "vault": "habitation cell"}
DWELLINGS = frozenset(_DWELLING.values())
_SMITHING = {"iron", "copper", "tin", "gold", "silver", "steel goods", "crude iron", "arms", "war gear", "scalemail",
             "firearms", "machine parts", "clockwork"}
_GLYPH = {"collapsed": ":", "burned": "^", "flooded": "~", "buried": "=", "fused": "*", "lair": "&"}


@dataclass
class Room:
    id: int
    kind: str
    level: int                      # 0 = ground, negative = below, positive = upper floors
    x: int
    y: int
    w: int
    h: int
    condition: str = "intact"       # intact | looted | burned | collapsed | flooded | buried | fused | warped | sealed | emptied | overgrown | lair | dormant | breached
    features: list[str] = field(default_factory=list)
    artifacts: list[int] = field(default_factory=list)
    books: list[int] = field(default_factory=list)
    tombs: list[int] = field(default_factory=list)      # figure ids buried here
    links: list[int] = field(default_factory=list)      # rooms reached from here (doors, tunnels, stairs)

    @property
    def center(self):
        return self.x + self.w / 2, self.y + self.h / 2


@dataclass
class SitePlan:
    site_id: int
    name: str
    kind: str                       # what the site is or was
    style: str
    material: str
    ruined: bool
    cause: str
    size: int                       # cells per side
    region_tile: tuple[int, int]    # north-west region tile of the plan
    rooms: list[Room] = field(default_factory=list)
    features: list[str] = field(default_factory=list)   # things true of the whole site

    @property
    def levels(self) -> list[int]:
        return sorted({r.level for r in self.rooms}, reverse=True)

    def rooms_of(self, kind: str) -> list[Room]:
        return [r for r in self.rooms if r.kind == kind]

    def grid(self, level: int = 0) -> list[str]:
        """Text picture of one level: # walls, a letter per room, damage glyphs inside."""
        g = [[" "] * self.size for _ in range(self.size)]
        for r in self.rooms:
            if r.level != level:
                continue
            fill = _GLYPH.get(r.condition, r.kind[0])
            for y in range(max(0, r.y), min(self.size, r.y + r.h)):
                for x in range(max(0, r.x), min(self.size, r.x + r.w)):
                    edge = x in (r.x, r.x + r.w - 1) or y in (r.y, r.y + r.h - 1)
                    g[y][x] = "#" if edge else fill
        return ["".join(row) for row in g]

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ slots ----
# A layout family is a generator of slots (rank, level, x, y, w, h), best first
# within each rank. Rooms are then dealt into the slots by their own rank.
def _walled(S, rng, n):
    c = S // 2
    yield PRIME, 0, c - 7, c - 7, 14, 14
    for dx, dy in ((-6, -6), (1, -6), (-6, 1), (1, 1)):
        yield SECURE, -1, c + dx, c + dy, 5, 5
    blocks = [(x, y) for x in range(2, S - 8, 8) for y in range(2, S - 8, 8)
              if not (c - 14 < x < c + 8 and c - 14 < y < c + 8)]      # streets between blocks, keep in the middle
    blocks.sort(key=lambda b: (b[0] + 3 - c) ** 2 + (b[1] + 3 - c) ** 2)
    for i, (x, y) in enumerate(blocks):
        yield (PRIME if i < 3 else COMMON), 0, x, y, rng.randint(5, 6), rng.randint(5, 6)


def _hall(S, rng, n):
    c = S // 2
    yield COMMON, 0, c - 4, S - 10, 8, 6                 # gatehouse on the surface
    depth = max(2, min(5, 1 + n // 8))
    for level in range(-1, -depth - 1, -1):
        rank = SECURE if level == -depth else COMMON
        yield (SECURE if level == -depth else PRIME), level, c - 8, 3, 16, 9
        for y in range(14, S - 9, 9):
            yield rank, level, c - 12, y, 9, 7
            yield rank, level, c + 3, y, 9, 7


def _grove(S, rng, n):
    c = S // 2
    yield PRIME, 0, c - 4, c - 4, 8, 8                   # the heart tree
    yield SECURE, -1, c - 3, c - 3, 6, 6                 # root cellar under it
    ring, i = 0, 0
    while True:
        ring += 1
        r = 3 + 8 * ring
        if r > c - 4:
            return
        k = max(5, int(2 * math.pi * r / 9))
        for j in range(k):
            a = 2 * math.pi * (j + 0.5 * (ring % 2)) / k
            yield (PRIME if i < 3 else COMMON), (1 if ring == 1 and j % 2 else 0), int(c + r * math.cos(a)) - 2, int(c + r * math.sin(a)) - 2, 5, 5
            i += 1


def _tower(S, rng, n):
    c, top = S // 2, max(2, min(6, n // 4))
    spots = [(x, y) for x in range(3, S - 9, 8) for y in range(3, S - 9, 8) if abs(x + 3 - c) > 11 or abs(y + 3 - c) > 11]
    spots.sort(key=lambda b: (b[0] + 3 - c) ** 2 + (b[1] + 3 - c) ** 2)
    yield PRIME, 0, c - 6, c - 6, 12, 12                 # the hall at the foot
    yield PRIME, 0, *spots.pop(0), 6, 6                  # a yard at the gate
    yield PRIME, top, c - 6, c - 6, 12, 12               # the high chamber
    yield SECURE, -1, c - 6, c - 6, 12, 6
    yield SECURE, -1, c - 6, c, 12, 6
    yield SECURE, -2, c - 5, c - 5, 10, 10
    for level in range(1, top):
        yield COMMON, level, c - 6, c - 6, 12, 6
        yield COMMON, level, c - 6, c, 12, 6
    for x, y in spots:
        yield COMMON, 0, x, y, 6, 6


def _warren(S, rng, n):
    c = S // 2
    placed = [(-1, c - 3, c - 3, 6, 6)]
    yield PRIME, 0, c - 2, c - 2, 4, 4                   # the mouth of the burrow
    yield PRIME, *placed[0]
    made, tries = 0, 0
    while made < n + 6 and tries < 4000:
        tries += 1
        level, x, y, w, h = rng.choice(placed)
        nw, nh = rng.randint(4, 7), rng.randint(4, 7)
        dx, dy = rng.choice(((1, 0), (-1, 0), (0, 1), (0, -1)))
        nx = x + dx * (w + 2) if dx > 0 else x - (nw + 2) if dx < 0 else x + rng.randint(-2, 2)
        ny = y + dy * (h + 2) if dy > 0 else y - (nh + 2) if dy < 0 else y + rng.randint(-2, 2)
        nl = -2 if made > n // 2 and rng.random() < 0.5 else level
        if not (1 <= nx and nx + nw < S - 1 and 1 <= ny and ny + nh < S - 1):
            continue
        if any(l == nl and nx < px + pw + 1 and px < nx + nw + 1 and ny < py + ph + 1 and py < ny + nh + 1
               for l, px, py, pw, ph in placed):
            continue
        placed.append((nl, nx, ny, nw, nh))
        made += 1
        far = (nx - c) ** 2 + (ny - c) ** 2 > (S / 4) ** 2
        yield (SECURE if nl == -2 and far else COMMON), nl, nx, ny, nw, nh


def _pyramid(S, rng, n):
    c, base = S // 2, 18
    steps = max(2, min(4, n // 6))
    yield PRIME, steps, c - 3, c - 3, 6, 6               # sanctum on the summit
    yield SECURE, 0, c - 4, c - 4, 8, 8                  # chamber in the heart of the base
    yield SECURE, -1, c - 3, c - 3, 6, 6
    for level in range(1, steps):
        half = max(3, (base - 4 * level) // 2)
        yield PRIME, level, c - half, c - half, 2 * half, 2 * half
    spots = [(x, y) for x in range(3, S - 9, 8) for y in range(3, S - 9, 8)
             if abs(x + 3 - c) > base // 2 + 2 or abs(y + 3 - c) > base // 2 + 2]
    spots.sort(key=lambda b: (b[0] + 3 - c) ** 2 + (b[1] + 3 - c) ** 2)
    for x, y in spots:
        yield COMMON, 0, x, y, 6, 6


def _grid(S, rng, n):
    c = S // 2
    yield PRIME, 0, c - 6, c - 6, 12, 12
    yield SECURE, -1, c - 6, c - 6, 12, 6
    yield SECURE, -1, c - 6, c, 12, 6
    cells = [(x, y) for x in range(4, S - 9, 8) for y in range(4, S - 9, 8) if abs(x + 3 - c) > 9 or abs(y + 3 - c) > 9]
    cells.sort(key=lambda b: (b[0] + 3 - c) ** 2 + (b[1] + 3 - c) ** 2)
    for i, (x, y) in enumerate(cells):
        yield (PRIME if i < 2 else COMMON), 0, x, y, 6, 6


def _vault(S, rng, n):
    c = S // 2
    yield PRIME, 0, c - 4, S - 12, 8, 8                  # the sealed gate
    yield SECURE, -1, c - 5, c - 5, 10, 10               # ley core
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):    # four halls on the axes, two levels down
        yield SECURE, -2, c + 14 * dx - 5, c + 14 * dy - 5, 10, 10
    for j in range(8):                                   # eight chambers in a ring around the core
        a = math.pi * j / 4 + math.pi / 8
        yield COMMON, -1, int(c + 15 * math.cos(a)) - 3, int(c + 15 * math.sin(a)) - 3, 7, 7
    yield COMMON, -2, c - 4, c - 4, 8, 8


_LAYOUT = {"walled": _walled, "hall": _hall, "grove": _grove, "tower": _tower, "warren": _warren,
           "pyramid": _pyramid, "grid": _grid, "vault": _vault}


# ------------------------------------------------------------------- rooms ----
def _tech_year(world, civ_id, key):
    return next((e.year for e in world.events if e.kind == "discovery" and e.civ_id == civ_id and e.cause == key), None)


def _program(world, site, rng):
    """Which rooms the site has, most important first."""
    if site.style == "vault":
        return ["sealed gate", "ley core", "engine hall", "stasis hall", "archive", "observatory", "assembly hall",
                "conduit chamber", "foundry", "habitation cell", "habitation cell", "garden dome", "store"]
    kind = site.original_kind or site.kind
    rooms = {"capital": ["throne hall", "treasury", "market", "temple", "barracks"],
             "fortress": ["keep", "treasury", "armory", "barracks"],
             "temple": ["sanctum", "reliquary", "cloister", "refectory"],
             "town": ["market", "temple", "meeting hall"],
             "village": ["meeting hall", "shrine"],
             "farm": ["farmhouse", "barn", "granary"],
             "mine": ["shaft head", "ore store", "bunkhouse", "gallery", "gallery"]}.get(kind, ["meeting hall"])
    if kind == "farm" and site.subtype in ("vineyard", "orchard", "forest garden"):
        rooms.append("press house")
    if kind == "mine" and not site.subtype.endswith(("quarry", "pit")):
        rooms.append("smelter")
    if site.style == "grid":
        rooms[0] = "brood chamber" if site.race == "trang" else "command post"
    end = site.ruined if site.ruined is not None else world.config.history_years
    builder = site.owners[0][1] if site.owners else site.civ_id
    for key, room in (("ley_tapping", "ley tap"), ("ley_engines", "engine hall")):
        year = _tech_year(world, builder, key)
        civ = world.civilizations[builder]
        known = (year is not None and year <= end) or (civ.origin == "starfaring" and key == "ley_tapping")
        if known and kind not in ("village", "farm", "mine") and (
                kind == "capital" or float(world.fields["arcane_flux"][site.y, site.x]) > 45):      # on a ley line
            rooms.append(room)
    dead = [f for f in world.figures if f.buried_at == site.id]
    if any(f.role == "ruler" for f in dead):
        rooms.append("royal tomb")
    if dead:
        rooms.append("crypt")
    if any(site.id in b.copies for b in world.books):
        rooms.append("library")
    if _SMITHING & set(site.resources):
        rooms.append("forge")
    rooms += ["storehouse", "well", "workshop"]
    n = max(len(rooms) + (0 if kind in ("farm", "mine") else 2), min(36, 6 + site.peak_population // 120))
    dwelling = _DWELLING.get(site.style, "house")
    while len(rooms) < n:
        rooms.append(rng.choice((dwelling, dwelling, dwelling, "workshop", "storehouse")))
    return rooms


def _link(a: Room, b: Room):
    if b.id not in a.links:
        a.links.append(b.id)
        b.links.append(a.id)


def _connect(rooms: list[Room]):
    """Doors within a level (each room to its nearest earlier one) and one stair between neighbouring levels."""
    by_level: dict[int, list[Room]] = {}
    for r in rooms:
        same = by_level.setdefault(r.level, [])
        if same:
            _link(r, min(same, key=lambda o: (o.center[0] - r.center[0]) ** 2 + (o.center[1] - r.center[1]) ** 2))
        same.append(r)
    levels = sorted(by_level)
    for lo, hi in zip(levels, levels[1:]):
        a, b = min(((x, y) for x in by_level[lo] for y in by_level[hi]),
                   key=lambda p: (p[0].center[0] - p[1].center[0]) ** 2 + (p[0].center[1] - p[1].center[1]) ** 2)
        _link(a, b)
        a.features.append("stair up")
        b.features.append("stair down")


# ------------------------------------------------------------------ damage ----
def _damage(plan: SitePlan, site, rng, age: int):
    rooms, cause = plan.rooms, site.ruin_cause
    S = plan.size

    def some(share):
        return [r for r in rooms if rng.random() < share]

    if cause == "razed":
        side = rng.choice(("north", "east", "south", "west"))
        plan.features += [f"breach in the {side} wall", "scorched ground", "mass grave outside the walls"]
        for r in some(0.6):
            r.condition = rng.choice(("burned", "burned", "collapsed"))
        for r in rooms:
            if r.kind in ("treasury", "reliquary", "storehouse", "market", "armory"):
                r.condition = "looted"
    elif cause == "plague":
        plan.features += ["plague pit beyond the last houses", "everything left where it stood"]
        for r in rooms:
            if r.kind in _DWELLING.values() and rng.random() < 0.35:
                r.condition = "sealed"
                r.features.append("plague mark painted on the door")
    elif cause == "arcane_surge":
        heart = next((r for r in rooms if r.kind in ("engine hall", "ley tap")), rng.choice(rooms))
        heart.features.append("origin of the surge")
        plan.features += ["crater of fused glass", "wild magic lingers", "arcane crystal grown through the floors"]
        cx, cy = heart.center
        for r in rooms:
            d = math.hypot(r.center[0] - cx, r.center[1] - cy) + 6 * abs(r.level - heart.level)
            r.condition = "fused" if d < S * 0.22 else "warped" if d < S * 0.45 else r.condition
    elif cause == "eruption":
        plan.features += ["buried under ash and cooled lava"]
        for r in rooms:
            r.condition = "buried" if r.level >= 0 else "sealed"
    elif cause == "earthquake":
        line = rng.randint(S // 4, 3 * S // 4)
        plan.features.append(f"fissure running north to south at x={line}")
        for r in rooms:
            if r.x <= line < r.x + r.w or (r.level < 0 and rng.random() < 0.4):
                r.condition = "collapsed"
    elif cause == "flood":
        plan.features.append("silt a man's height deep")
        for r in rooms:
            r.condition = "flooded" if r.level < 0 else "collapsed" if rng.random() < 0.25 else "overgrown"
    elif cause in ("famine", "abandoned"):
        plan.features.append("left in good order, doors barred from outside")
        for r in rooms:
            r.condition = "emptied"
    elif cause == "beast":
        plan.features.append("claw marks on the gates")
        den = max(rooms, key=lambda r: r.w * r.h)
        den.condition = "lair"
        den.features.append("gnawed bones")
        for r in some(0.4):
            if r is not den:
                r.condition = "collapsed"
    elif cause == "cataclysm":
        plan.features += ["machines dormant", "qi conduits cold"]
        for r in rooms:
            r.condition = "sealed"
        rng.choice(rooms[2:]).condition = "breached"
        next(r for r in rooms if r.kind == "ley core").condition = "dormant"
    if age > 80 and cause != "cataclysm":
        plan.features.append("overgrown")
        for r in rooms:
            if r.level >= 0 and r.condition == "intact" and rng.random() < 0.5:
                r.condition = "overgrown"


# -------------------------------------------------------------------- plan ----
def _place(plan, world, site):
    """Put what the chronicle left here into the rooms."""
    def room(*kinds):
        for kind in kinds:
            found = plan.rooms_of(kind)
            if found:
                return found[0]
        return plan.rooms[0]

    for art in world.artifacts:
        if art.site_id == site.id and art.holder is None:
            buried = bool(art.history) and art.history[-1][1].startswith("buried with")
            target = room("royal tomb", "crypt") if buried else room("ley core", "treasury", "reliquary", "sanctum", "throne hall", "keep")
            target.artifacts.append(art.id)
            if target.condition == "looted":
                target.features.append("hidden compartment the looters missed")
    for book in world.books:
        if site.id in book.copies:
            room("library", "archive", "sanctum").books.append(book.id)
    for f in world.figures:
        if f.buried_at == site.id:
            kinds = ("royal tomb", "crypt") if f.role == "ruler" else ("crypt", "royal tomb")
            room(*kinds).tombs.append(f.id)


def build_plan(world, site) -> SitePlan:
    cfg = world.config
    rng = py_rng(cfg.seed, "site-plan", site.id)
    culture = CULTURE_BY_RACE.get(site.race)
    style = site.style or "walled"
    size = 96 if site.peak_population >= 1500 and style != "vault" else 48
    n = cfg.region_tiles_per_world_tile
    k = size // cfg.region_tile_voxels
    if site.rx >= 0:                    # the settlements stage chose the ground; the plan sits in its middle
        corner = (site.rx + (site.extent - k) // 2, site.ry + (site.extent - k) // 2)
    else:
        corner = (site.x * n + (n - k) // 2, site.y * n + (n - k) // 2)
    plan = SitePlan(site.id, site.name, site.original_kind or site.kind, style, culture.material if culture else "stone",
                    site.ruined is not None, site.ruin_cause, size, corner)
    program = _program(world, site, rng)
    slots: dict[str, list] = {PRIME: [], SECURE: [], COMMON: []}
    for rank, *slot in _LAYOUT.get(style, _walled)(size, rng, len(program)):
        slots[rank].append(slot)
    for kind in program:
        want = SECURE if kind in _SECURE_ROOMS else PRIME if kind in _PRIME_ROOMS else COMMON
        for rank in (want, COMMON, PRIME, SECURE):
            if slots[rank]:
                level, x, y, w, h = slots[rank].pop(0)
                plan.rooms.append(Room(len(plan.rooms), kind, level, x, y, w, h))
                break
    _connect(plan.rooms)
    if style == "walled":
        plan.features.append(f"curtain wall of {plan.material} with four gates" if site.defenses else "open streets, no wall")
    elif style in ("hall", "warren", "vault"):
        plan.features.append("cut into the living rock" if style != "warren" else "dug into the earth")
    elif style == "tower" and site.defenses:
        plan.features.append("ring ditch and palisade")
    if site.ruined is not None:
        _damage(plan, site, rng, cfg.history_years - site.ruined)
    _place(plan, world, site)
    return plan
