"""Dungeons under ruins, vaults and towns: floors, doors, traps, fountains, chests, monsters.

A dungeon is a pure function of (seed, site), like a floor plan or a voxel chunk:
``world.dungeon(site_id)`` gives the same dungeon every time (for the same level of the land above). What the party has
done in it (doors found, chests opened, monsters slain) is state of the delve,
see ``delve.py``.

The rules of depth (Marcus, 2026-12-25):

* A dungeon has 3, 6, 9 ... floors, always a multiple of three, and at most three per danger tier of its land.
* With surface level S the monsters of floor d have level S + d (the *tier*).
* Every encounter is one of three kinds: monsters of the floor's tier
  (``standard``), more monsters of a lower level (``horde``), or a single
  unique monster one level above the tier (``unique``).
* Every third floor has a boss. It guards the stair down, on the last floor the hoard.

A floor is a grid of tiles as in Wizardry: rooms and corridors, doors, locked
doors, secret doors that look like wall until somebody finds them, stairs,
fountains to drink from, traps on the floor and on chests.
"""
from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, field

from ..core import mix, py_rng
from ..data.lore import called
from ..words import plural as _plural
from .themes import QUEEN, THEMES, TITAN, WARLORD, theme_of

WALL, FLOOR, DOOR, LOCKED, SECRET = "#", ".", "+", "L", "S"
PASSABLE = (FLOOR, DOOR)
SIDES = ((0, -1), (1, 0), (-1, 0), (0, 1))      # north first: a stair in the upper wall is seen from the front
FLOOR_SIZE = 28                       # tiles per side
STANDARD, HORDE, UNIQUE, BOSS = "standard", "horde", "unique", "boss"
BOSS_EVERY = 3
BOSS_LEVELS_ABOVE = 2                   # a boss stands this many levels above the tier of its floor
TITAN_LEVELS_ABOVE = 3                  # and more, where it fights alone
TITAN_FADES_FROM, TITAN_FADE = 17, 0.008        # its level alone outgrows a party: from this tier it loses this share per tier
LIEUTENANT_LEVELS, GUARD_LEVELS = 2, 1  # levels of the followers against the tier, one less down to EARLY
BOSS_READY = 2                          # levels above its floor at which a party is ready for a boss
EARLY = 8                               # up to this tier parties have few answers: bosses are gentler
BOSS_EDGE = ((9, 1.0), (14, 1.12), (32, 1.12), (47, 1.0))
# ^ (tier, factor on the strength of a boss): in between, a party with the gear of its level has answers to everything.
#   Below, some still wear what they started with; the last bosses of the world are hard enough without
EARLY_MIGHT = 0.8                       # share of a boss's strength at tier 1, rising to all of it
SWARM_LEVEL = 0.75                      # level of a swarm as a share of the tier: many grow dangerous faster than one
GUARDS, SWARM = (4, 5), (9, 12)         # how many there are; a second lieutenant replaces two guards
LONERS = {1: 0.6, 2: 0.65, 3: 0.8}      # largest pack in the wild -> share of a swarm: loners are tougher
SMALL_FRY = 7                           # below this tier a swarm has more heads
WARLORD_GIFT_CHANCE = 0.7               # that a warlord knows a command; a queen always does
MIN_CHOICE = 3                          # species a floor can choose from, where the theme has as many
CATACOMBS = ("city", "town", "village")      # living places (Site.rank) with three floors under them
ENTRANCE_SEARCH = 90                  # voxels around the middle of a site in which the entrance may lie
ENCOUNTER_KINDS = ((STANDARD, 55), (HORDE, 30), (UNIQUE, 15))
ROOM_ENCOUNTER_CHANCE = 0.6
FIRST_FLOOR_PACKS = 0.6               # packs of the first floor have this share of the usual heads; levels stay
MIN_HORDE = 3
MAX_UNIQUES_PER_FLOOR = 1

# what lives in dungeons at all (fauna kinds); every cave dweller counts as well
# traps on the floor: key -> (name, who is hit, damage per tier as dice sides, condition, what a save uses)
FLOOR_TRAPS = {
    "dart": ("dart trap", "one", 4, None, "spd"),
    "pit": ("pit", "all", 3, None, "climbing"),
    "blade": ("scything blade", "front", 5, None, "spd"),
    "gas": ("poison gas", "all", 1, "poisoned", "vit"),
    "flame": ("flame jet", "front", 4, None, "spd"),
    "alarm": ("alarm gong", "none", 0, None, None),
    "teleporter": ("teleporter", "none", 0, None, None),
    "drain": ("mana drain", "all", 0, None, None),
}
# traps on chests, after the chests of Wizardry
CHEST_TRAPS = {
    "needle": ("poison needle", "opener", 2, "poisoned", "dex"),
    "gas_bomb": ("gas bomb", "all", 1, "poisoned", "vit"),
    "blades": ("spring blades", "opener", 5, None, "spd"),
    "stunner": ("stunner", "opener", 1, "paralyzed", "vit"),
    "exploding": ("exploding box", "all", 3, None, "spd"),
    "alarm": ("alarm", "none", 0, None, None),
    "teleporter": ("teleporter", "none", 0, None, None),
}
# fountains: key -> (what the party learns after the first sip, weight)
FOUNTAINS = {
    "healing": ("The water closes wounds.", 30),
    "mana": ("The water hums with power: spell points return.", 22),
    "vigor": ("The water is cold and clear and washes all weariness away.", 18),
    "purity": ("The water cleanses poison and sickness.", 12),
    "poison": ("The water is foul. It burns in the throat.", 12),
    "stupor": ("A heavy sweetness. Eyelids droop.", 6),
}
_EPITHETS = ("the Gnawer", "the Pale", "Bonebreaker", "the Unsleeping", "Gravewarden", "the Hollow", "Ironhide",
             "the Patient", "Skullkeeper", "the Drowned", "Emberjaw", "the Last", "Doorwarden", "the Blind",
             "Coinbiter", "the Old", "Ashmouth", "the Chained")


@dataclass
class Rect:
    id: int
    x: int
    y: int
    w: int
    h: int
    kind: str = "room"              # entry | room | vault (locked) | secret | boss | lair
    doors: list = field(default_factory=list)     # (x, y)

    def inside(self, x: int, y: int) -> bool:
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    @property
    def center(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2

    def tiles(self):
        return [(x, y) for y in range(self.y, self.y + self.h) for x in range(self.x, self.x + self.w)]


@dataclass
class Trap:
    kind: str
    x: int
    y: int
    difficulty: int                 # to notice (Scouting) and to disarm (Skulduggery)


@dataclass
class Chest:
    id: int
    x: int
    y: int
    level: int                      # item level of what is inside
    rich: float = 1.0
    trap: str | None = None
    locked: bool = False
    difficulty: int = 50


@dataclass
class Fountain:
    id: int
    x: int
    y: int
    kind: str
    sips: int                       # then it runs dry


@dataclass
class Pack:
    """An encounter waiting in a room: ``groups`` are (species key, monster level, count)."""
    id: int
    room: int
    kind: str                       # standard | horde | unique | boss
    groups: list
    name: str = ""                  # of a unique monster or boss, whose group is the first
    variant: str = ""               # of a boss: titan | warlord | queen
    gifts: tuple = ()               # commands with which a boss helps its followers
    lieutenants: tuple = ()         # names of the single monsters in the groups after the first
    might: float = 1.0              # factor on the strength of a boss and its lieutenants, see ``themes.Theme``

    @property
    def level(self) -> int:
        return max(g[1] for g in self.groups)

    def describe(self) -> str:
        parts = []
        for i, (key, level, count) in enumerate(self.groups):
            names = ([self.name] if self.name else []) + list(self.lieutenants)
            who = names[i] if i < len(names) else called(key)
            parts.append(f"{count} x {who} (level {level})" if count > 1 else f"{who} (level {level})")
        return ", ".join(parts)


@dataclass
class Floor:
    depth: int                      # 1 = the first floor under the surface
    tier: int                       # monster level of this floor
    grid: list                      # rows of tile characters
    rooms: list
    up: tuple[int, int]
    down: tuple[int, int] | None    # None on the last floor
    traps: dict = field(default_factory=dict)        # (x, y) -> Trap
    chests: dict = field(default_factory=dict)       # (x, y) -> Chest
    fountains: dict = field(default_factory=dict)    # (x, y) -> Fountain
    packs: dict = field(default_factory=dict)        # room id -> Pack
    wandering: list = field(default_factory=list)    # Packs that may turn up in the corridors
    boss: int | None = None                          # room id of the boss
    gate: tuple[int, int] | None = None              # where the portal of a slain boss opens, on floors that can have one
    moved: dict = field(default_factory=dict)        # where a thing stood before ``_arrange`` -> where it stands, for old saves

    @property
    def size(self) -> int:
        return len(self.grid)

    def tile(self, x: int, y: int) -> str:
        if 0 <= y < len(self.grid) and 0 <= x < len(self.grid[0]):
            return self.grid[y][x]
        return WALL

    def room_at(self, x: int, y: int) -> Rect | None:
        return next((r for r in self.rooms if r.inside(x, y)), None)

    def room_of(self, x: int, y: int) -> Rect | None:
        """The room of a tile; the niche of a stair belongs to the room it opens into."""
        room = self.room_at(x, y)
        if room is None and (x, y) in (self.up, self.down):
            room = next((r for dx, dy in SIDES if (r := self.room_at(x + dx, y + dy))), None)
        return room

    def places(self, room: Rect, solid=(), corners: bool = True) -> list[tuple[int, int]]:
        """Tiles of a room where something can stand without being in the way, the best kind only: in a corner
        (or along a wall), else at any wall. Never next to a door, a passage or the niche of a stair, and never so
        that the free floor falls into two parts or that ``solid``, what stands there already, gets out of reach."""
        tiles = room.tiles()
        ahead = {(x + dx, y + dy) for x, y in _doors(self.grid, room) for dx, dy in SIDES}
        here = {t for t in tiles if t in solid}
        walls = {t: sum(self.tile(t[0] + dx, t[1] + dy) == WALL for dx, dy in SIDES) for t in tiles
                 if t not in ahead and t not in here and t != room.center}
        for want in ((2, 1) if corners else (1, 2)):
            best = [t for t, n in walls.items() if n == want and _passes(tiles, here | {t})]
            if best:
                return best
        return []

    def secret_doors(self) -> list:
        return [(x, y) for y, row in enumerate(self.grid) for x, t in enumerate(row) if t == SECRET]

    def text(self, secrets: bool = True) -> list[str]:
        """The whole floor as text, for tests and the demo: < > stairs, F fountain, C chest, ^ trap,
        M monsters, B boss; with ``secrets=False`` secret doors show as wall."""
        g = [list(r) for r in self.grid]
        for (x, y) in self.traps:
            g[y][x] = "^"
        for (x, y) in self.chests:
            g[y][x] = "C"
        for (x, y) in self.fountains:
            g[y][x] = "F"
        for p in self.packs.values():
            x, y = self.rooms[p.room].center
            if g[y][x] == FLOOR:
                g[y][x] = "B" if p.kind == BOSS else "M"
        g[self.up[1]][self.up[0]] = "<"
        if self.down:
            g[self.down[1]][self.down[0]] = ">"
        rows = ["".join(r) for r in g]
        return rows if secrets else [r.replace(SECRET, WALL) for r in rows]


SMOTHER_TIER, SMOTHER_SHARE = 8, 0.25               # monster level from which floors smother magic light, and how many


@dataclass
class Dungeon:
    seed: int
    name: str
    theme: str
    surface_level: int
    floors: list
    site_id: int | None = None
    entrance: tuple[int, int] | None = None      # voxel column on the surface
    danger: int = 1                              # danger tier of the land above: how long its bosses stay dead
    trials: dict = field(default_factory=dict)   # tier -> skills it is earned for in the last boss's hall

    @property
    def depth(self) -> int:
        return len(self.floors)

    def floor(self, depth: int) -> Floor:
        return self.floors[depth - 1]

    def smothers(self, depth: int) -> bool:
        """Does this floor smother magic light, so that only fire burns bright? Some deep ones do, never the first."""
        return depth > 1 and self.floor(depth).tier >= SMOTHER_TIER and py_rng("smother", self.seed, depth).random() < SMOTHER_SHARE

    @property
    def recommended_level(self) -> int:
        """Party level for the first floor, see ``recommended``."""
        return self.recommended(1)

    def recommended(self, depth: int) -> int:
        """Party level at which a floor can be cleared without losing more than a member or two.

        The first floor with its small packs is fine at the level of its monsters, the others need a level more. At two
        levels above its floor a rested party with the gear of its level beats a boss about nine times in ten."""
        from ..rpg.rules import DEFAULT_RULES
        return min(DEFAULT_RULES.max_level, self._wanted(depth))

    def _wanted(self, depth: int) -> int:
        f = self.floor(depth)
        return f.tier + (0 if depth == 1 else BOSS_READY if f.boss is not None else 1)

    def recommended_text(self, depth: int) -> str:
        """The same for a sign; "50+" where even the highest level is less than it should be."""
        n = self.recommended(depth)
        return f"{n}+" if self._wanted(depth) > n else str(n)

    @property
    def bosses(self) -> list[Pack]:
        return [f.packs[f.boss] for f in self.floors if f.boss is not None]

    def summary(self) -> dict:
        return {"name": self.name, "theme": self.theme, "surface_level": self.surface_level,
                "recommended_level": self.recommended_level, "floors": self.depth,
                "site_id": self.site_id, "entrance": self.entrance,
                "levels": [{"depth": f.depth, "tier": f.tier, "recommended_level": self.recommended(f.depth), "rooms": len(f.rooms), "traps": len(f.traps),
                            "chests": len(f.chests), "fountains": len(f.fountains),
                            "secret_doors": len(f.secret_doors()),
                            "encounters": [asdict(p) for p in f.packs.values()]} for f in self.floors]}


# ---------------------------------------------------------------- monsters ----
def _species(rng, lo: int, hi: int, theme: str, solo: bool = False):
    """A dweller of the theme whose own level lies in lo..hi. The range is widened downwards until there are a
    few to choose from; where nothing is that weak, the weakest come."""
    pool = THEMES[theme].species
    lo, hi = max(1, lo), max(1, hi)
    below = [c for c in pool if c.level <= hi] or [c for c in pool if c.level == pool[0].level]
    lo = min(lo, sorted((c.level for c in below), reverse=True)[:MIN_CHOICE][-1])
    fit = [c for c in below if c.level >= lo]
    w = [(1.0 + c.level - lo) * ((2.0 if c.group[1] <= 2 else 0.5) if solo else 1.0) for c in fit]
    return rng.choices(fit, w)[0]


def unique_name(rng, species_key: str) -> str:
    syl = ("gor", "mal", "ash", "vek", "dra", "ul", "thu", "zar", "nok", "bel", "ix", "mor", "ka", "ren", "og", "sha")
    name = "".join(rng.choice(syl) for _ in range(rng.randint(2, 3))).capitalize()
    return f"{name} {rng.choice(_EPITHETS)}, {called(species_key)}"


def make_pack(rng, pid: int, room: int, kind: str, tier: int, theme: str, size: float = 1.0) -> Pack:
    """An encounter of one of the three kinds (or a boss) for a floor of the given tier.
    ``size`` scales the number of ordinary monsters; a horde keeps at least ``MIN_HORDE``."""
    tier = max(1, tier)
    if kind == HORDE and tier < 2:
        kind = STANDARD                                  # nothing is lower than level 1
    if kind == STANDARD:
        s = _species(rng, tier - 2, tier, theme)
        return Pack(pid, room, kind, [(s.key, tier, max(1, round(size * rng.randint(s.group[0], min(s.group[1], 6)))))])
    if kind == HORDE:
        s = _species(rng, tier - 4, tier - 1, theme)
        level = min(s.level, tier - 1)
        base = rng.randint(s.group[0], min(s.group[1], 6))
        return Pack(pid, room, kind, [(s.key, level, max(MIN_HORDE, round(size * min(9, base + 2 + base // 2))))])
    if kind == UNIQUE:
        s = _species(rng, tier - 1, tier + 1, theme, solo=True)
        return Pack(pid, room, kind, [(s.key, tier + 1, 1)], unique_name(rng, s.key))
    return make_boss(rng, pid, room, tier, theme)


def boss_edge(tier: float) -> float:
    """The factor of ``BOSS_EDGE`` at a tier, in a straight line from one entry to the next."""
    if tier <= BOSS_EDGE[0][0]:
        return BOSS_EDGE[0][1]
    for (a, x), (b, y) in zip(BOSS_EDGE, BOSS_EDGE[1:]):
        if tier <= b:
            return x + (y - x) * (tier - a) / (b - a)
    return BOSS_EDGE[-1][1]


def make_boss(rng, pid: int, room: int, tier: int, theme: str, variant: str | None = None) -> Pack:
    """The boss of a floor, in one of three variants (``variant`` asks for a certain one):

    - titan: alone, a level higher than the others, with several actions a round and hard to hold.
    - warlord: behind its guards, with one or two lieutenants who have names of their own.
    - queen: behind a swarm of weaker creatures, which she drives on or calls to her.

    Every queen and most warlords know a command that helps their followers, see ``rpg.rally``."""
    t = THEMES[theme]
    variant = variant or rng.choices(list(t.bosses), list(t.bosses.values()))[0]
    s = _species(rng, tier - 1, tier + BOSS_LEVELS_ABOVE, theme, solo=True)
    name = unique_name(rng, s.key)
    early = tier <= EARLY
    might = round(boss_edge(tier) * t.might * min(1.0, EARLY_MIGHT + (1 - EARLY_MIGHT) * (tier - 1) / EARLY), 2)
    if variant == TITAN:
        return Pack(pid, room, BOSS, [(s.key, tier + TITAN_LEVELS_ABOVE, 1)], name, variant,
                    might=round(might * (1 - TITAN_FADE * min(20, max(0, tier - TITAN_FADES_FROM))), 2))
    top = tier + BOSS_LEVELS_ABOVE
    if variant == WARLORD:
        aide = _species(rng, tier - 1, tier + 1, theme, solo=True)
        aides = [(aide.key, max(1, tier + LIEUTENANT_LEVELS - early), 1)] * rng.randint(1, 2)
        guards = [(_species(rng, tier - 2, tier, theme).key, max(1, tier + GUARD_LEVELS - early),
                   max(2, min(7, round(might * rng.randint(*GUARDS)) - 2 * (len(aides) - 1))))]
        gifts = (rng.choice(t.gifts),) if rng.random() < WARLORD_GIFT_CHANCE else ()
        return Pack(pid, room, BOSS, [(s.key, top, 1)] + aides + guards, name, variant, gifts,
                    tuple(unique_name(rng, a[0]) for a in aides), might)
    brood = _species(rng, tier - 4, tier - 1, theme)
    level = max(1, round(tier * SWARM_LEVEL) - tier // 18)
    size = min(18, round(might * rng.randint(*SWARM) * LONERS.get(brood.group[1], 1.0)) + max(0, SMALL_FRY - tier))      # level 1 and 2 only count in numbers
    gifts = ("brood", rng.choice([g for g in t.gifts if g != "mend"]))
    return Pack(pid, room, BOSS, [(s.key, top, 1), (brood.key, level, size - size // 2), (brood.key, level, size // 2)],
                f"{name.split(',')[0]}, {t.ruler} of the {_plural(called(brood.key))}", variant, gifts, might=might)


# ------------------------------------------------------------------- floors ----
def _carve(grid, x, y, t=FLOOR):
    grid[y][x] = t


def _corridor(grid, a, b, rng):
    (x, y), (bx, by) = a, b
    horizontal_first = rng.random() < 0.5
    while (x, y) != (bx, by):
        if (horizontal_first and x != bx) or y == by:
            x += 1 if bx > x else -1
        else:
            y += 1 if by > y else -1
        if grid[y][x] == WALL:
            _carve(grid, x, y)


def _free(grid, x, y, w, h, margin=1) -> bool:
    S = len(grid)
    if x - margin < 1 or y - margin < 1 or x + w + margin > S - 1 or y + h + margin > S - 1:
        return False
    return all(grid[j][i] == WALL for j in range(y - margin, y + h + margin) for i in range(x - margin, x + w + margin))


def _distances(grid, start, through=PASSABLE) -> dict:
    seen = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and 0 <= n[1] < len(grid) and 0 <= n[0] < len(grid) and grid[n[1]][n[0]] in through:
                seen[n] = seen[(x, y)] + 1
                q.append(n)
    return seen


def _doors(grid, room: Rect) -> list:
    """Openings in the wall ring around a room."""
    out = []
    for x in range(room.x - 1, room.x + room.w + 1):
        for y in range(room.y - 1, room.y + room.h + 1):
            if not room.inside(x, y) and grid[y][x] != WALL and (
                    room.x <= x < room.x + room.w or room.y <= y < room.y + room.h):
                out.append((x, y))
    return out


def _secret_room(grid, rooms, rng) -> Rect | None:
    """A room in solid rock with one way in, through a wall that is a door."""
    S = len(grid)
    for _ in range(400):
        w, h = rng.randint(2, 4), rng.randint(2, 4)
        x, y = rng.randint(2, S - w - 2), rng.randint(2, S - h - 2)
        if not _free(grid, x, y, w, h):
            continue
        # dig straight out of one side until open floor is met
        sides = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        rng.shuffle(sides)
        for dx, dy in sides:
            sx = x + w if dx > 0 else x - 1 if dx < 0 else rng.randint(x, x + w - 1)
            sy = y + h if dy > 0 else y - 1 if dy < 0 else rng.randint(y, y + h - 1)
            path, cx, cy = [], sx, sy
            while 1 <= cx < S - 1 and 1 <= cy < S - 1 and grid[cy][cx] == WALL and len(path) < 9:
                path.append((cx, cy))
                cx, cy = cx + dx, cy + dy
            if not path or not (1 <= cx < S - 1 and 1 <= cy < S - 1) or grid[cy][cx] != FLOOR:
                continue
            # the tunnel must not brush past other open tiles, or there would be a second way in
            side = ((0, 1), (0, -1)) if dx else ((1, 0), (-1, 0))
            if any(grid[py + oy][px + ox] != WALL for px, py in path for ox, oy in side):
                continue
            room = Rect(len(rooms), x, y, w, h, "secret")
            for tx, ty in room.tiles():
                _carve(grid, tx, ty)
            for px, py in path[1:]:
                _carve(grid, px, py)
            _carve(grid, path[0][0], path[0][1], SECRET)
            room.doors = [path[0]]
            return room
    return None


def _passes(tiles, solid) -> bool:
    """Whether one can walk between all free tiles of a room and stand next to everything solid in it."""
    free = {t for t in tiles if t not in solid}
    if not free:
        return False
    start = min(free)
    seen, todo = {start}, [start]
    while todo:
        x, y = todo.pop()
        for n in ((x + dx, y + dy) for dx, dy in SIDES):
            if n not in seen and n in free:
                seen.add(n)
                todo.append(n)
    return len(seen) == len(free) and all(any((x + dx, y + dy) in seen for dx, dy in SIDES) for x, y in solid)


def _niche(grid, room: Rect) -> tuple[int, int] | None:
    """A place for a stair in the wall of a room, one tile deep, with rock behind it and on both sides. As near
    to the middle of the wall as possible, and not across the corner from a door."""
    ways = [(x + dx, y + dy) for x, y in _doors(grid, room) for dx, dy in SIDES]
    found = []
    for rank, (dx, dy) in enumerate(SIDES):
        for x, y in room.tiles():
            nx, ny = x + dx, y + dy
            if room.inside(nx, ny) or not (1 <= nx < len(grid) - 1 and 1 <= ny < len(grid) - 1):
                continue
            rock = {(a, b): grid[ny + b * dy + a * dx][nx + b * dx + a * dy] == WALL for a in (-1, 0, 1) for b in (0, 1)}
            if all(rock[k] for k in ((0, 0), (-1, 0), (1, 0), (0, 1))):
                off = abs(x - room.center[0]) if dy else abs(y - room.center[1])
                found.append(((x, y) in ways or not all(rock.values()), rank, off, nx, ny))
    return min(found)[3:] if found else None


def _arrange(floor: Floor, grid, rng) -> None:
    """Give everything on a finished floor a sensible place. Rooms, monsters and what is in the chests stay as
    they are, and ``floor.moved`` remembers where things stood, so older saves find them again.

    Stairs go into niches, a portal, chests and fountains to the walls, all clear of doors and passages (see
    ``Floor.places``). No door opens onto another door, and no trap lies on a threshold."""
    size = len(grid)
    for y in range(size):
        for x in range(size):
            if grid[y][x] == DOOR and any(grid[y + dy][x + dx] in (DOOR, LOCKED, SECRET) for dx, dy in SIDES):
                grid[y][x] = FLOOR
    solid: set = set()
    floor.grid = grid

    def move(old, new):
        floor.moved[old] = new
        solid.add(new)
        return new

    entry, far = floor.rooms[0], next((r for r in floor.rooms if r.center == floor.down), None)
    for room, name in ((entry, "up"), (far, "down")):
        at = _niche(grid, room) if room else None
        if room and not at:                             # corridors on all sides: at least not in the middle
            at = next(iter(floor.places(room, solid, corners=False)), None)
        if at:
            _carve(grid, *at)
            setattr(floor, name, move(getattr(floor, name), at))
    hall = floor.rooms[floor.boss] if floor.down is None else entry if floor.depth % BOSS_EVERY == 1 and floor.depth > 1 else None
    if hall is not None:
        spots = floor.places(hall, solid, corners=False)
        floor.gate = min(spots, key=lambda t: (t[1], abs(t[0] - hall.center[0]), t)) if spots else hall.center
        solid.add(floor.gate)
    for things, corners in ((floor.chests, True), (floor.fountains, False)):
        old = list(things.items())
        things.clear()
        for at, thing in old:
            room = floor.room_at(*at)
            spots = floor.places(room, solid, corners)
            if spots:                                   # a room that is all doors has no place for it
                thing.x, thing.y = new = move(at, rng.choice(spots))
                things[new] = thing
    near_doors = {(x + dx, y + dy) for y in range(size) for x in range(size) if grid[y][x] in (DOOR, LOCKED, SECRET)
                  for dx, dy in ((0, 0), *SIDES)}
    old = list(floor.traps.items())
    floor.traps.clear()
    dist = _distances(grid, floor.up)
    halls = [t for t, n in dist.items() if n > 6 and not floor.room_at(*t) and t != floor.down and t not in near_doors]
    for at, trap in old:
        room = floor.room_at(*at)
        if room is not None:
            ahead = {(x + dx, y + dy) for x, y in _doors(grid, room) for dx, dy in SIDES}
            spots = [t for t in room.tiles() if t not in ahead]
        else:
            spots = halls
        spots = [t for t in spots if t not in solid and t not in floor.traps]
        if spots:
            trap.x, trap.y = new = at if at in spots else rng.choice(spots)
            floor.moved[at] = new
            floor.traps[new] = trap


def build_floor(seed, depth: int, tier: int, theme: str, last: bool, size: int = FLOOR_SIZE) -> Floor:
    rng = py_rng(seed, "dungeon-floor", depth)
    dwellers = py_rng(seed, "dungeon-dwellers", depth)      # their own dice: other monsters move no trap or chest
    grid = [[WALL] * size for _ in range(size)]
    rooms: list[Rect] = []
    for _ in range(200):
        if len(rooms) >= 9 + min(4, depth // 3):
            break
        w, h = rng.randint(3, 6), rng.randint(3, 6)
        x, y = rng.randint(1, size - w - 1), rng.randint(1, size - h - 1)
        if _free(grid, x, y, w, h):
            r = Rect(len(rooms), x, y, w, h)
            rooms.append(r)
            for tx, ty in r.tiles():
                _carve(grid, tx, ty)
    # corridors: every room to its nearest earlier one, plus a few loops
    for i, r in enumerate(rooms[1:], 1):
        near = min(rooms[:i], key=lambda o: abs(o.center[0] - r.center[0]) + abs(o.center[1] - r.center[1]))
        _corridor(grid, r.center, near.center, rng)
    for _ in range(2):
        a, b = rng.sample(rooms, 2)
        _corridor(grid, a.center, b.center, rng)
    for r in rooms:
        r.doors = _doors(grid, r)
    # doors where a corridor meets a room; rooms with a single way in may be locked vaults
    entry = rooms[0]
    entry.kind = "entry"
    dist = _distances(grid, entry.center)
    far = max(rooms[1:], key=lambda r: dist.get(r.center, 0))
    for r in rooms:
        for (x, y) in r.doors:
            narrow = (grid[y][x - 1] == WALL and grid[y][x + 1] == WALL) or (grid[y - 1][x] == WALL and grid[y + 1][x] == WALL)
            if narrow and grid[y][x] == FLOOR and rng.random() < 0.8:
                _carve(grid, x, y, DOOR)
    for r in rooms[1:]:
        if r is not far and len(r.doors) == 1 and grid[r.doors[0][1]][r.doors[0][0]] == DOOR and rng.random() < 0.6:
            r.kind = "vault"
            _carve(grid, r.doors[0][0], r.doors[0][1], LOCKED)
    n_open = len(rooms)
    for _ in range(rng.randint(1, 2) + (depth % BOSS_EVERY == 0)):
        s = _secret_room(grid, rooms, rng)
        if s:
            rooms.append(s)
    up = entry.center
    boss_floor = depth % BOSS_EVERY == 0
    floor = Floor(depth, tier, [], rooms, up, None if last else far.center)
    taken = {up, far.center}

    def spot(room: Rect, corner: bool = False):
        tiles = [t for t in room.tiles() if t not in taken]
        if corner:
            edge = [t for t in tiles if t[0] in (room.x, room.x + room.w - 1) and t[1] in (room.y, room.y + room.h - 1)]
            tiles = edge or tiles
        if not tiles:
            return None
        t = rng.choice(tiles)
        taken.add(t)
        return t

    def chest(room: Rect, level: int, rich: float, trap_chance: float, lock_chance: float):
        t = spot(room, corner=True)
        if t:
            floor.chests[t] = Chest(len(floor.chests), t[0], t[1], level, rich,
                                    rng.choice(list(CHEST_TRAPS)) if rng.random() < trap_chance else None,
                                    rng.random() < lock_chance, 35 + 4 * tier + rng.randint(0, 15))

    # monsters: the three kinds of encounter, one boss on every third floor
    pid = 0
    uniques = 0
    heads = FIRST_FLOOR_PACKS if depth == 1 else 1.0
    if boss_floor:
        far.kind = "boss"
        floor.boss = far.id
        floor.packs[far.id] = make_pack(dwellers, pid, far.id, BOSS, tier, theme)
        pid += 1
        chest(far, tier + 2, 3.0 if last else 2.0, 0.5, 1.0)
    for r in rooms[1:]:
        if r.id in floor.packs or (r.kind not in ("vault", "secret") and rng.random() > ROOM_ENCOUNTER_CHANCE):
            continue
        if r.kind == "secret" and rng.random() < 0.6:
            continue
        kinds = [(k, w) for k, w in ENCOUNTER_KINDS if k != UNIQUE or uniques < MAX_UNIQUES_PER_FLOOR]
        kind = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
        uniques += kind == UNIQUE
        floor.packs[r.id] = make_pack(dwellers, pid, r.id, kind, tier, theme, heads)
        pid += 1
    for i in range(3):
        floor.wandering.append(make_pack(dwellers, 100 + i, -1, HORDE if i == 2 else STANDARD, tier, theme, heads))
    # treasure: vaults and secret rooms always, guarded rooms often
    for r in rooms[1:]:
        if r.kind == "vault":
            chest(r, tier + 1, 1.5, 0.7, 0.6)
        elif r.kind == "secret":
            chest(r, tier + 2, 2.0, 0.4, 0.3)
        elif r.kind == "room" and rng.random() < (0.5 if r.id in floor.packs else 0.15):
            chest(r, tier, 1.0, 0.45, 0.35)
    # fountains
    kinds, weights = list(FOUNTAINS), [w for _, w in FOUNTAINS.values()]
    plain = [r for r in rooms[1:n_open] if r.kind == "room"] or rooms[:1]
    for r in rng.sample(plain, min(len(plain), rng.randint(1, 2))):
        t = spot(r)
        if t:
            floor.fountains[t] = Fountain(len(floor.fountains), t[0], t[1], rng.choices(kinds, weights)[0],
                                          rng.randint(3, 6))
    # traps: in corridors and on thresholds, a few in rooms
    in_room = {t for r in rooms for t in r.tiles()}
    halls = [(x, y) for y in range(size) for x in range(size) if grid[y][x] in (FLOOR, DOOR) and (x, y) not in in_room
             and dist.get((x, y), 0) > 6]
    rng.shuffle(halls)
    for (x, y) in halls[: 3 + depth // 2]:
        kind = rng.choice([k for k in FLOOR_TRAPS if tier >= 3 or k not in ("teleporter", "drain")])
        floor.traps[(x, y)] = Trap(kind, x, y, 35 + 4 * tier + rng.randint(0, 15))
    for r in rooms[1:]:
        if r.kind in ("vault", "boss") and rng.random() < 0.5:
            t = spot(r)
            if t:
                floor.traps[t] = Trap(rng.choice(("dart", "blade", "flame", "gas")), t[0], t[1], 40 + 4 * tier)
    _arrange(floor, grid, py_rng(seed, "dungeon-places", depth))
    floor.grid = ["".join(row) for row in grid]
    return floor


# ------------------------------------------------------------------ dungeon ----
def zone_level(world, site) -> int:
    """Monster level of the land a dungeon lies in, after its danger zone."""
    return max(1, round(float(world.fields["wild_level"][site.y, site.x])))


def site_floors(world, site) -> int:
    """How deep the dungeon of a site goes: a multiple of three, and at most three floors per danger tier.

    The heart of a danger zone has them all. Other ruins and lairs reach at least half as deep, vaults come
    close to the limit. Catacombs under the living have at most nine floors. Worlds without zones go by ``floors_for``."""
    from ..stages.danger import FLOORS_PER_TIER
    living = site.ruined is None and site.kind not in ("precursor_vault", "lair")
    if not world.config.danger_zones:
        return BOSS_EVERY if living else floors_for(site.kind if site.kind == "precursor_vault" else
                                                    site.original_kind or site.kind, site.peak_population)
    tier = int(world.fields["danger"][site.y, site.x])
    if any((x, y) == (site.x, site.y) for x, y, _ in world.hearts):
        return FLOORS_PER_TIER * tier
    rng = py_rng(mix(world.config.seed, "dungeon-depth", site.id))
    if living:
        return FLOORS_PER_TIER * rng.randint(1, min(tier, 3))
    least = max(1, tier - 1) if site.kind == "precursor_vault" else (tier + 1) // 2
    return FLOORS_PER_TIER * rng.randint(least, tier)


def floors_for(kind: str, peak_population: int = 0) -> int:
    """How deep a place goes in a world without danger zones: always a multiple of three."""
    if kind == "precursor_vault" or (kind == "capital" and peak_population >= 1000):
        return 9
    if kind in ("capital", "fortress", "temple", "town", "city", "mine") or peak_population >= 500:
        return 6
    return 3


def generate_dungeon(seed, surface_level: int = 1, floors: int = 3, theme: str = "lair", name: str = "Dungeon",
                     size: int = FLOOR_SIZE) -> Dungeon:
    """A dungeon on its own, without a world. ``floors`` is rounded up to a multiple of three."""
    floors = max(BOSS_EVERY, -(-int(floors) // BOSS_EVERY) * BOSS_EVERY)
    surface_level = max(1, int(surface_level))
    levels = [build_floor(seed, d, surface_level + d, theme, d == floors, size) for d in range(1, floors + 1)]
    return Dungeon(seed if isinstance(seed, int) else 0, name, theme, surface_level, levels)


def has_dungeon(site) -> bool:
    """Ruins, vaults and the lairs of danger zones have one; cities, towns and villages have catacombs."""
    return site.ruined is not None or site.kind in ("ruin", "precursor_vault", "lair") or site.rank in CATACOMBS


def _centre(world, site) -> tuple[int, int]:
    if site.kind == "lair":                               # nothing was ever built there: the middle of the tile
        n = world.config.voxels_per_tile
        return site.x * n + n // 2, site.y * n + n // 2
    plan = world.site_plan(site.id)
    v = world.config.region_tile_voxels
    return plan.region_tile[0] * v + plan.size // 2, plan.region_tile[1] * v + plan.size // 2


def _dry(world, gx: int, gy: int) -> bool:
    from ..data import materials as M
    cfg = world.config
    if cfg.wrap_x:
        gx %= cfg.world_voxels_x
    if not (0 <= gy < cfg.region_height * cfg.region_tile_voxels and 0 <= gx < cfg.region_width * cfg.region_tile_voxels):
        return False
    c = cfg.chunk_size
    ch = world.chunk(gx // c, gy // c)
    lx, ly = gx % c, gy % c
    above = int(ch.surface[lx, ly]) + 1
    return above >= ch.materials.shape[2] or int(ch.materials[lx, ly, above]) != M.mid("water")


def entrance_of(world, site) -> tuple[int, int]:
    """Voxel column of the stair down: in the middle of a ruin or lair, but always on open ground beside the
    buildings, fallen ones included. Always on dry land where there is any near by."""
    if site.id not in world._entrances:
        cx, cy = _centre(world, site)
        blocks = [s for s in world.structures(site.id) if s.level == 0 and s.kind != "yard"] if site.kind != "lair" else []
        found = (cx, cy)
        for r in range(0, ENTRANCE_SEARCH, 3):
            ring = [(0, 0)] if r == 0 else [(r, 0), (0, r), (-r, 0), (0, -r), (r, r), (-r, r), (-r, -r), (r, -r)]
            spot = next(((cx + dx, cy + dy) for dx, dy in ring
                         if not any(b.covers(cx + dx, cy + dy) for b in blocks) and _dry(world, cx + dx, cy + dy)), None)
            if spot:
                found = spot
                break
        cfg = world.config
        world._entrances[site.id] = (found[0] % cfg.world_voxels_x if cfg.wrap_x else found[0], found[1])
    return world._entrances[site.id]


def site_dungeon(world, site, surface_level: int | None = None) -> Dungeon:
    """The dungeon of a site. ``surface_level`` is the monster level of the land above; without it the
    wild level of the tile counts (a game passes the level of its cell, see ``book.py``)."""
    cfg = world.config
    if surface_level is None:
        surface_level = zone_level(world, site)
    theme, floors = theme_of(world, site), site_floors(world, site)
    if site.kind == "lair":
        name = f"The {site.name}"
    elif site.kind == "precursor_vault" or site.ruined is not None:
        name = f"Depths of {site.name}"
    else:
        name = f"Catacombs of {site.name}"
    d = generate_dungeon(mix(cfg.seed, "dungeon", site.id), surface_level, floors, theme, name)
    d.site_id = site.id
    d.danger = int(world.fields["danger"][site.y, site.x]) if cfg.danger_zones else max(1, floors // BOSS_EVERY)
    from .trials import trials
    d.trials = trials(world).get(site.id, {})
    d.entrance = entrance_of(world, site)
    return d


def dungeon_sites(world) -> list:
    return [s for s in world.sites if has_dungeon(s)]


def _gap(world, a, b) -> int:
    dx = abs(a[0] - b[0])
    if world.config.wrap_x:
        dx = min(dx, world.config.world_voxels_x - dx)
    return max(dx, abs(a[1] - b[1]))


def _far(world, site, gx: int, gy: int, reach: int) -> bool:
    """True if the middle of a site is surely more than ``reach`` columns away; needs no plan."""
    cfg, v = world.config, world.config.region_tile_voxels
    n = cfg.voxels_per_tile
    x, y = ((site.rx + site.extent / 2) * v, (site.ry + site.extent / 2) * v) if site.rx >= 0 \
        else ((site.x + 0.5) * n, (site.y + 0.5) * n)
    return _gap(world, (x, y), (gx, gy)) > reach + 2 * v          # the plan sits on whole region tiles


def entrance_site_at(world, gx: int, gy: int, reach: int = 2):
    """The site whose dungeon entrance lies within ``reach`` voxel columns of (gx, gy), or None."""
    for s in dungeon_sites(world):
        if not _far(world, s, gx, gy, ENTRANCE_SEARCH + reach) \
                and _gap(world, _centre(world, s), (gx, gy)) <= ENTRANCE_SEARCH + reach \
                and _gap(world, entrance_of(world, s), (gx, gy)) <= reach:
            return s
    return None


def nearest_entrance(world, gx: int, gy: int):
    """(site, distance in voxel columns) of the nearest dungeon entrance, or (None, None)."""
    near = sorted(dungeon_sites(world), key=lambda s: _gap(world, _centre(world, s), (gx, gy)))[:3]
    if not near:
        return None, None
    return min(((s, _gap(world, entrance_of(world, s), (gx, gy))) for s in near), key=lambda t: t[1])
