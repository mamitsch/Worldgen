"""Waystones: where a game is saved, and a way to travel for those who have found them.

Every village, town and city has one, in the open near its inn. So has every
dungeon in the heart of a danger zone from tier 4 on, beside its stairs. A few more stand in the wild, and none
inside a dungeon. Which tiles have one, and where it stands there, follows from the seed.

* The party **touches** a stone by coming close to it. From then on it can be travelled to.
* From any stone the party can go to any other it has touched, for a **toll** that grows with the distance.
* The stone of a **city** also reaches a few stones the party has only been told of there, at twice the toll: the
  capital of the realm, the cities it trades with and the nearest other city. Realms on bad terms keep theirs to
  themselves. Without ships this is the only way to another landmass, so from every landmass with a city one of them
  tells of a city across the sea, whatever the realms think of each other. Arriving touches the far stone.
* Whether a game may be saved is for the game to decide; the rule is "at a waystone" (``near``).

    stones = Waystones(world, clock, frontier)
    here = stones.near(gx, gy)                            # the stone within reach, or None
    stones.touch(here)
    for row in stones.destinations(here, party): ...      # id, name, distance, toll, known, affordable
    leap = stones.travel(party, here, row["id"])          # Leap: .position, .cost, .log
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from ..core import py_rng
from ..data import materials as M
from ..layout import service_buildings
from ..model import WATER_LAKE
from ..stages.biomes import Biome
from ..stages.danger import dry_land, landmass
from .clock import GameClock
from .services import CITY, settlement_tier
from .shops import ShopError, pay, total_gold


@dataclass(frozen=True)
class WaystoneRules:
    wild_chance: float = 0.05      # share of the land tiles without a village, town or city that have a stone
    dungeon_danger: int = 4        # hearts of danger zones from this tier on have a stone at their dungeon
    base_toll: int = 10            # gold for the whole party per journey ...
    toll_per_tile: float = 1.0     # ... plus this much per world tile of distance
    told_factor: float = 2.0       # times that to a stone the party has only been told of
    told_nearest: int = 1          # a city tells of this many nearest cities, besides its capital and trade partners
    hostile_below: int = -50       # realms whose standing with each other is below this tell nothing
    minutes: int = 10              # game time a journey takes
    reach: int = 2                 # steps from which the party can touch a stone
    sense: int = 300               # steps from which the hum of an untouched stone in the wild is felt


WAYSTONE_RULES = WaystoneRules()
_HOW = ("Leaning", "Grey", "Singing", "Mossy", "Hollow", "Broken", "Old", "Silent", "Weeping", "Crowned")
_WHAT = ("Stone", "Pillar", "Finger", "Watcher", "Tooth")
_CLEAR = 6                          # steps a stone keeps from buildings of the wild and from dungeon stairs


@dataclass(frozen=True)
class Waystone:
    id: str
    name: str
    tile: tuple[int, int]
    position: tuple[int, int]      # voxel column
    site: int | None = None        # id of its settlement; None in the wild
    danger: int | None = None      # tier of the zone whose dungeon it stands at

    @property
    def wild(self) -> bool:
        return self.site is None

    @property
    def called(self) -> str:
        """The name within a sentence."""
        return self.name[:1].lower() + self.name[1:] if self.wild else f"the {self.name}"


@dataclass
class Leap:
    """One journey from stone to stone."""
    origin: Waystone
    destination: Waystone
    cost: int
    position: tuple[int, int]
    first: bool = False            # the destination was touched for the first time
    crossing: object = None
    log: list[str] = field(default_factory=list)


def _dry(world, gx: int, gy: int) -> bool:
    cfg = world.config
    if cfg.wrap_x:
        gx %= cfg.world_voxels_x
    if not (0 <= gx < cfg.world_voxels_x and 0 <= gy < cfg.height * cfg.voxels_per_tile):
        return False
    c = cfg.chunk_size
    ch = world.chunk(gx // c, gy // c)
    lx, ly = gx % c, gy % c
    above = int(ch.surface[lx, ly]) + 1
    return above >= ch.materials.shape[2] or int(ch.materials[lx, ly, above]) != M.mid("water")


class Waystones:
    """The stones of one world, and which of them the party has touched."""

    def __init__(self, world, clock: GameClock | None = None, frontier=None, rules: WaystoneRules = WAYSTONE_RULES):
        self.world, self.cfg, self.clock, self.frontier, self.rules = world, world.config, clock, frontier, rules
        self.touched: dict[str, int] = {}                  # id -> game minutes of the first touch
        self._homes: dict[tuple[int, int], object] = {}    # tile -> its largest settlement
        for s in world.sites:
            tier = settlement_tier(s)
            if tier > 0 and tier > settlement_tier(self._homes.get((s.x, s.y))):
                self._homes[s.x, s.y] = s
        from ..dungeon.gen import dungeon_sites            # the dungeons import this package

        lairs = {(s.x, s.y): s for s in dungeon_sites(world)}
        self._deeps = {(x, y): (lairs[x, y], tier) for x, y, tier in world.hearts        # tile -> (dungeon site, tier)
                       if tier >= rules.dungeon_danger and (x, y) in lairs and (x, y) not in self._homes}
        self._stones: dict[tuple[int, int], Waystone | None] = {}
        self._told: dict[int, list[int]] = {}
        self.discount = lambda: 1.0                        # factor on every toll, see ``reputation.Reputation.toll``

    # ------------------------------------------------------------- where ----
    def has_stone(self, tx: int, ty: int) -> bool:
        """Whether a tile is meant to have a stone; quick, looks at no ground."""
        if (tx, ty) in self._homes or (tx, ty) in self._deeps:
            return True
        f = self.world.fields
        if bool(f["ocean"][ty, tx]) or int(f["water"][ty, tx]) == WATER_LAKE or int(f["biome"][ty, tx]) == Biome.GLACIER:
            return False
        return py_rng(self.cfg.seed, "waystone", tx, ty).random() < self.rules.wild_chance

    def in_tile(self, tx: int, ty: int) -> Waystone | None:
        """The stone of a world tile. The first look works out where it stands."""
        if (tx, ty) not in self._stones:
            self._stones[tx, ty] = self._raise(tx, ty) if self.has_stone(tx, ty) else None
        return self._stones[tx, ty]

    def of(self, settlement) -> Waystone | None:
        """The stone of a settlement (a site or its id)."""
        s = self.world.sites[settlement] if isinstance(settlement, int) else settlement
        return self.in_tile(s.x, s.y)

    def _raise(self, tx: int, ty: int) -> Waystone | None:
        from ..dungeon.gen import entrance_of

        v = self.cfg.voxels_per_tile
        rng = py_rng(self.cfg.seed, "waystone-place", tx, ty)
        site, (deep, danger) = self._homes.get((tx, ty)), self._deeps.get((tx, ty), (None, None))
        if site is not None:
            inn = service_buildings(self.world, site.id).get("inn")
            around = (inn.x + inn.w // 2, inn.y + inn.h // 2) if inn else (tx * v + v // 2, ty * v + v // 2)
            sid, name, rings = f"s{site.id}", f"Array Stone of {site.name}", range(6, 120, 2)
        elif deep is not None:                             # in sight of the stairs, but out of reach of them
            around, rings = entrance_of(self.world, deep), range(_CLEAR + 2, 120, 2)
            sid, name = f"w{tx},{ty}", f"The Array Stone at {deep.name}"
        else:
            around = tuple(t * v + v // 2 + rng.randint(-v // 4, v // 4) for t in (tx, ty))
            sid, name, rings = f"w{tx},{ty}", f"The {rng.choice(_HOW)} {rng.choice(_WHAT)}", range(0, v // 4, 6)
        for r in rings:
            for dx, dy in ((r, 0), (0, r), (-r, 0), (0, -r), (r, r), (-r, r), (r, -r), (-r, -r)) if r else ((0, 0),):
                x, y = around[0] + dx, around[1] + dy
                if self._free(x, y, 1 if site is not None or deep is not None else _CLEAR):
                    return Waystone(sid, name, (tx, ty), (x % self.cfg.world_voxels_x if self.cfg.wrap_x else x, y),
                                    site.id if site is not None else None, danger)
        return None                                        # nothing but water and roofs

    def _free(self, x: int, y: int, gap: int) -> bool:
        from ..dungeon.gen import entrance_site_at         # the dungeons import this package

        if not _dry(self.world, x, y):
            return False
        near = self.world.structures_in(x - gap, y - gap, x + gap + 1, y + gap + 1, level=0)
        return all(st.kind == "yard" for st in near) and entrance_site_at(self.world, x, y, _CLEAR) is None

    # ------------------------------------------------------------- near ----
    def _gap(self, stone: Waystone, gx: int, gy: int) -> tuple[int, int, int]:
        """(steps, dx, dy) from a voxel column to a stone."""
        w = self.cfg.world_voxels_x
        dx = stone.position[0] - gx
        if self.cfg.wrap_x:
            dx = (dx + w // 2) % w - w // 2
        dy = stone.position[1] - gy
        return max(abs(dx), abs(dy)), dx, dy

    def _tile(self, gx: int, gy: int) -> tuple[int, int]:
        v = self.cfg.voxels_per_tile
        return (gx % self.cfg.world_voxels_x if self.cfg.wrap_x else gx) // v, gy // v

    def near(self, gx: int, gy: int, reach: int | None = None) -> Waystone | None:
        """The stone the party can touch from a voxel column."""
        reach = self.rules.reach if reach is None else reach
        for tile in {self._tile(gx + a, gy + b) for a in (-reach, reach) for b in (-reach, reach)}:
            if 0 <= tile[0] < self.cfg.width and 0 <= tile[1] < self.cfg.height:
                stone = self.in_tile(*tile)
                if stone is not None and self._gap(stone, gx, gy)[0] <= reach:
                    return stone
        return None

    def sense(self, gx: int, gy: int) -> tuple[Waystone, int, int, int] | None:
        """(stone, steps, dx, dy) of an untouched stone in the wild of this tile whose hum can be felt."""
        stone = self.in_tile(*self._tile(gx, gy))
        if stone is None or not stone.wild or stone.id in self.touched:
            return None
        gap = self._gap(stone, gx, gy)
        return (stone, *gap) if gap[0] <= self.rules.sense else None

    # ----------------------------------------------------------- touching ----
    def touch(self, stone: Waystone) -> bool:
        """The party lays hands on a stone. True the first time; from then on it can be travelled to."""
        if stone.id in self.touched:
            return False
        self.touched[stone.id] = int(self.clock.minutes) if self.clock is not None else 0
        return True

    def by_id(self, stone_id: str) -> Waystone | None:
        if stone_id.startswith("w"):
            tx, ty = (int(n) for n in stone_id[1:].split(","))
            return self.in_tile(tx, ty)
        site = int(stone_id[1:])
        return self.of(site) if 0 <= site < len(self.world.sites) else None

    @property
    def known(self) -> list[Waystone]:
        """The stones the party has touched, oldest first."""
        return [s for s in map(self.by_id, self.touched) if s is not None]

    # ------------------------------------------------------------- travel ----
    def distance(self, a: Waystone, b: Waystone) -> float:
        """World tiles between two stones, the short way around the planet."""
        dx = abs(a.tile[0] - b.tile[0])
        if self.cfg.wrap_x:
            dx = min(dx, self.cfg.width - dx)
        return math.hypot(dx, a.tile[1] - b.tile[1])

    def hostile(self, a, b) -> bool:
        """Whether the realms of two sites are on such bad terms that they hide their stones from each other."""
        if a.civ_id is None or b.civ_id is None or a.civ_id == b.civ_id:
            return False
        return int(self.world.civilizations[a.civ_id].relations.get(b.civ_id, 0)) < self.rules.hostile_below

    @property
    def _cities(self) -> list:
        return [s for s in self._homes.values() if settlement_tier(s) == CITY]

    def _apart(self, a, b) -> int:
        """Squared distance of two sites, the short way around the planet."""
        dx = abs(a.x - b.x)
        return (min(dx, self.cfg.width - dx) if self.cfg.wrap_x else dx) ** 2 + (a.y - b.y) ** 2

    @cached_property
    def _crossings(self) -> dict[int, list[int]]:
        """City -> cities on other landmasses it always tells of: the shortest hops that join all land with a city."""
        dry = dry_land(self.world)
        lands, seen = [], np.zeros_like(dry)
        for s in self._cities:
            if not seen[s.y, s.x]:
                part = landmass(self.world, dry, [(s.x, s.y)], seen)
                lands.append([c for c in self._cities if part[c.y, c.x]])
        out: dict[int, list[int]] = {}
        while len(lands) > 1:
            _gap, a, b, i, j = min((self._apart(a, b), a.id, b.id, i, j) for i, one in enumerate(lands)
                                   for j, other in enumerate(lands[:i]) for a in one for b in other)
            out.setdefault(a, []).append(b)
            out.setdefault(b, []).append(a)
            lands[j] += lands.pop(i)
        return out

    def told(self, stone: Waystone) -> list[Waystone]:
        """The stones a party hears of at this one; nothing outside the cities."""
        site = self.world.sites[stone.site] if stone.site is not None else None
        if site is None or settlement_tier(site) != CITY:
            return []
        if site.id not in self._told:
            cities = {s.id: s for s in self._cities if s.id != site.id}
            away = lambda s: (self._apart(s, site), s.id)
            found = [self.world.civilizations[site.civ_id].capital] if site.civ_id is not None else []
            found += [r.b if r.a == site.id else r.a for r in self.world.trade_routes if r.closed is None and site.id in (r.a, r.b)]
            found += [s.id for s in sorted(cities.values(), key=away)[:self.rules.told_nearest]]
            found = [i for i in found if i in cities and not self.hostile(site, cities[i])]
            self._told[site.id] = list(dict.fromkeys(found + self._crossings.get(site.id, [])))
        return [s for s in map(self.of, self._told[site.id]) if s is not None]

    def toll(self, a: Waystone, b: Waystone) -> int:
        """Gold the whole party pays."""
        price = (self.rules.base_toll + self.rules.toll_per_tile * self.distance(a, b)) * self.discount()
        return math.ceil(price * (1.0 if b.id in self.touched else self.rules.told_factor))

    def destinations(self, origin: Waystone, party=None) -> list[dict]:
        """Where the party can go from a stone, nearest first: one row per destination for a menu."""
        gold = total_gold(party) if party is not None else None
        rows = [{"id": s.id, "name": s.name, "tile": s.tile, "wild": s.wild, "danger": s.danger, "known": s.id in self.touched,
                 "distance": round(self.distance(origin, s), 1), "toll": self.toll(origin, s)}
                for s in {s.id: s for s in self.known + self.told(origin)}.values() if s.id != origin.id]
        for r in rows:
            r["affordable"] = gold is None or r["toll"] <= gold
        return sorted(rows, key=lambda r: (r["distance"], r["id"]))

    def travel(self, party, origin: Waystone, destination: str) -> Leap:
        """Go from a stone to another one the party has touched or been told of. Raises ``ShopError`` if that cannot be.

        Takes the toll and the time. The caller puts the party at ``leap.position``."""
        b = next((s for s in self.told(origin) if s.id == destination), None) if destination not in self.touched \
            else self.by_id(destination)
        if b is None:
            raise ShopError("That stone does not answer. The party must find and touch it first.")
        if b.id == origin.id:
            raise ShopError("The party is already there.")
        cost = self.toll(origin, b)
        if cost > total_gold(party):
            raise ShopError(f"The toll to {b.called} is {cost} gold; the party has {total_gold(party)}.")
        pay(party, cost)
        self.touch(origin)
        first = self.touch(b)
        if self.clock is not None:
            self.clock.advance(self.rules.minutes)
        leap = Leap(origin, b, cost, b.position, first)
        leap.log.append(f"The party leaves {cost} gold at the stone, and the world turns. It stands at {b.called}.")
        if self.frontier is not None:
            leap.crossing = self.frontier.move(*b.position, via="stone")
            if leap.crossing is not None and leap.crossing.text:
                leap.log.append(leap.crossing.text)
        return leap

    # --------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        return {"touched": dict(self.touched)}

    def load(self, data: dict) -> None:
        self.touched = {}
        for k, v in data.get("touched", {}).items():
            if k.startswith("w"):                          # a stone of the wild around which a stronghold has been built since
                home = self._homes.get(tuple(int(n) for n in k[1:].split(",")))
                k = f"s{home.id}" if home is not None else k
            self.touched.setdefault(str(k), int(v))
