"""Portals between the cities.

Every city has a building set aside for a portal (``worldgen.layout``, role
``portal``). A ``PortalNetwork`` is what a game knows about them:

* A portal must be **attuned** before it can be travelled to: the party stands at
  it once (``attune``, free). The portal of the city the game starts in is attuned.
* From a portal the party can step to any attuned portal for a **toll** that grows
  with the distance.
* Each portal also has a few **links** that need no attunement, at twice the toll:
  the capital of its realm, the cities it trades with and the nearest other
  portal. Realms on bad terms keep their portals closed to each other. Arriving
  attunes the far portal, so the network opens up as the party travels.
* A jump takes a few minutes of game time. The party arrives beside the portal
  of the other city; with a ``Frontier`` the cell there is calculated on arrival.

    net = PortalNetwork(world, clock, frontier)
    here = net.near(gx, gy) or net.in_tile(tx, ty)        # the portal the party stands at
    net.attune(here)
    for row in net.destinations(here, party): ...         # name, distance, toll, attuned, affordable
    jump = net.travel(party, here, row["id"])             # Jump: .position, .cost, .crossing, .log
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .clock import GameClock
from .services import CITY, _buildings, settlement_tier
from .shops import ShopError, pay, total_gold


@dataclass(frozen=True)
class PortalRules:
    base_toll: int = 10            # gold for the whole party per jump ...
    toll_per_tile: float = 1.0     # ... plus this much per world tile of distance
    link_factor: float = 2.0       # a jump to a portal the party has not attuned costs this many times the toll
    minutes: int = 10              # game time a jump takes
    reach: int = 3                 # voxels around its building within which the party stands "at" a portal
    hostile_below: int = -50       # realms whose standing with each other is below this close their links
    nearest_links: int = 1         # every portal is linked to this many nearest portals, whoever owns them


PORTAL_RULES = PortalRules()


@dataclass
class Portal:
    id: int                        # id of the city (``world.sites``)
    name: str
    tile: tuple[int, int]          # world tile of the city
    position: tuple[int, int, int] # voxel column of the middle of the portal building, and its floor
    box: tuple[int, int, int, int] | None = None      # voxel rectangle of the building, None if the city has no plan
    civ_id: int | None = None
    attuned: bool = False
    attuned_at: int | None = None  # game minutes

    @property
    def arrival(self) -> tuple[int, int]:
        """Voxel column where a party steps out: in front of the building, on the street."""
        if self.box is None:
            return self.position[0], self.position[1]
        return self.position[0], self.box[3]

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "tile": list(self.tile), "position": list(self.position),
                "civ": self.civ_id, "attuned": self.attuned, "attuned_at": self.attuned_at}


@dataclass
class Jump:
    """One journey through the portals."""
    origin: Portal
    destination: Portal
    cost: int
    minutes: int
    position: tuple[int, int]      # voxel column where the party stands now
    first: bool = False            # the destination was attuned by this jump
    crossing: object = None        # the frontier's ``Crossing`` if the party came into another cell
    log: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"origin": self.origin.id, "destination": self.destination.id, "cost": self.cost,
                "minutes": self.minutes, "position": list(self.position), "first": self.first,
                "crossing": self.crossing.to_dict() if self.crossing is not None else None, "log": list(self.log)}


class PortalNetwork:
    """The portals of one world and what the party has unlocked of them."""

    def __init__(self, world, clock: GameClock | None = None, frontier=None, rules: PortalRules = PORTAL_RULES):
        self.world = world
        self.cfg = world.config
        self.clock = clock
        self.frontier = frontier
        self.rules = rules
        self.portals: dict[int, Portal] = {}
        for s in world.sites:
            if settlement_tier(s) != CITY:
                continue
            built = _buildings(world, s)
            st = built.get("portal")
            if built and st is None:
                continue                       # the settlement stage gave this city no portal building
            if st is not None:
                pos = (st.x + st.w // 2, st.y + st.h // 2, st.level)
                box = (st.x, st.y, st.x + st.w, st.y + st.h)
            else:
                v = self.cfg.voxels_per_tile
                pos, box = (s.x * v + v // 2, s.y * v + v // 2, 0), None
            self.portals[s.id] = Portal(s.id, s.name, (s.x, s.y), pos, box, s.civ_id)
        self._links: dict[int, list[int]] = {}

    def __len__(self) -> int:
        return len(self.portals)

    # ------------------------------------------------------------- finding ----
    def at(self, city) -> Portal | None:
        """The portal of a city (site object, site id or a ``Portal``), or None."""
        if isinstance(city, Portal):
            return city
        return self.portals.get(city if isinstance(city, int) else getattr(city, "id", getattr(city, "settlement", None)))

    def _need(self, city) -> Portal:
        p = self.at(city)
        if p is None:
            raise ShopError("There is no portal here.")
        return p

    def in_tile(self, tx: int, ty: int) -> Portal | None:
        return next((p for p in self.portals.values() if p.tile == (tx, ty)), None)

    def near(self, gx: int, gy: int, reach: int | None = None) -> Portal | None:
        """The portal whose building the voxel column (gx, gy) lies in or next to."""
        reach = self.rules.reach if reach is None else reach
        w = self.cfg.world_voxels_x
        gx = gx % w if self.cfg.wrap_x else gx
        for p in self.portals.values():
            x0, y0, x1, y1 = p.box or (p.position[0], p.position[1], p.position[0] + 1, p.position[1] + 1)
            if x0 - reach <= gx < x1 + reach and y0 - reach <= gy < y1 + reach:
                return p
        return None

    def distance(self, a, b) -> float:
        """World tiles between two portals, the short way around the planet."""
        a, b = self._need(a), self._need(b)
        dx = abs(a.tile[0] - b.tile[0])
        if self.cfg.wrap_x:
            dx = min(dx, self.cfg.width - dx)
        return math.hypot(dx, a.tile[1] - b.tile[1])

    # ----------------------------------------------------------- attunement ----
    def attune(self, city) -> bool:
        """The party touches a portal. Returns True the first time; afterwards it can be travelled to."""
        p = self._need(city)
        if p.attuned:
            return False
        p.attuned = True
        p.attuned_at = int(self.clock.minutes) if self.clock is not None else 0
        return True

    @property
    def attuned(self) -> list[Portal]:
        return sorted((p for p in self.portals.values() if p.attuned), key=lambda p: (p.attuned_at, p.id))

    def _standing(self, a: Portal, b: Portal) -> int:
        if a.civ_id is None or b.civ_id is None or a.civ_id == b.civ_id:
            return 0
        civs = self.world.civilizations
        return int(civs[a.civ_id].relations.get(b.civ_id, 0)) if a.civ_id < len(civs) else 0

    def hostile(self, a, b) -> bool:
        a, b = self._need(a), self._need(b)
        return self._standing(a, b) < self.rules.hostile_below

    def links(self, city) -> list[Portal]:
        """Portals reachable from here without attunement: realm capital, trade partners, nearest neighbour."""
        p = self._need(city)
        if p.id not in self._links:
            found: list[int] = []
            civs = self.world.civilizations
            if p.civ_id is not None and p.civ_id < len(civs):
                found.append(civs[p.civ_id].capital)
            for r in getattr(self.world, "trade_routes", []):
                if r.closed is None and p.id in (r.a, r.b):
                    found.append(r.b if r.a == p.id else r.a)
            others = sorted((q for q in self.portals.values() if q.id != p.id),
                            key=lambda q: (self.distance(p, q), q.id))
            found += [q.id for q in others[:self.rules.nearest_links]]
            keep = []
            for i in found:
                q = self.portals.get(i)
                if q is not None and q.id != p.id and q.id not in keep and not self.hostile(p, q):
                    keep.append(q.id)
            self._links[p.id] = keep
        return [self.portals[i] for i in self._links[p.id]]

    # --------------------------------------------------------------- travel ----
    def toll(self, origin, destination) -> int:
        """Gold the whole party pays for a jump."""
        a, b = self._need(origin), self._need(destination)
        price = self.rules.base_toll + self.rules.toll_per_tile * self.distance(a, b)
        return math.ceil(price * (1.0 if b.attuned else self.rules.link_factor))

    def destinations(self, origin, party=None) -> list[dict]:
        """Where the party can go from a portal, nearest first: one row per destination for a menu."""
        a = self._need(origin)
        linked = {q.id for q in self.links(a)}
        gold = total_gold(party) if party is not None else None
        rows = []
        for q in self.portals.values():
            if q.id == a.id or not (q.attuned or q.id in linked):
                continue
            cost = self.toll(a, q)
            site = self.world.sites[q.id]
            rows.append({"id": q.id, "name": q.name, "tile": q.tile, "distance": round(self.distance(a, q), 1),
                         "toll": cost, "attuned": q.attuned, "linked": q.id in linked,
                         "realm": self._realm(q), "people": getattr(site, "population", 0),
                         "affordable": gold is None or cost <= gold})
        return sorted(rows, key=lambda r: (r["distance"], r["id"]))

    def _realm(self, p: Portal) -> str:
        civs = self.world.civilizations
        return civs[p.civ_id].name if p.civ_id is not None and p.civ_id < len(civs) else ""

    def travel(self, party, origin, destination, payer=None) -> Jump:
        """Step through the portal of ``origin`` to ``destination``. Raises ``ShopError`` if that cannot be.

        Takes the toll, lets the game time pass, attunes the far portal and, with a frontier,
        has the cell there calculated. The caller puts the party at ``jump.position``.
        """
        a, b = self._need(origin), self._need(destination)
        if a.id == b.id:
            raise ShopError("The party is already there.")
        if not b.attuned and b.id not in {q.id for q in self.links(a)}:
            if self.hostile(a, b) and b.id in self._unfiltered_links(a):
                raise ShopError(f"{self._realm(b) or b.name} keeps its portal closed to travellers from {a.name}.")
            raise ShopError(f"The portal of {b.name} does not answer. The party must find it on foot first.")
        cost = self.toll(a, b)
        if cost > total_gold(party):
            raise ShopError(f"The toll to {b.name} is {cost} gold; the party has {total_gold(party)}.")
        pay(party, cost, payer)
        self.attune(a)
        first = self.attune(b)
        if self.clock is not None:
            self.clock.advance(self.rules.minutes)
        pos = b.arrival
        jump = Jump(a, b, cost, self.rules.minutes, pos, first)
        jump.log.append(f"The party pays {cost} gold and steps through the portal of {a.name}.")
        jump.log.append(f"It steps out in {b.name}" + (", whose portal now knows the party." if first else "."))
        if self.frontier is not None:
            jump.crossing = self.frontier.move(pos[0], pos[1], via="portal")
            if jump.crossing is not None and jump.crossing.text:
                jump.log.append(jump.crossing.text)
        return jump

    def _unfiltered_links(self, a: Portal) -> set[int]:
        civs = self.world.civilizations
        out = {civs[a.civ_id].capital} if a.civ_id is not None and a.civ_id < len(civs) else set()
        return out | {r.b if r.a == a.id else r.a for r in getattr(self.world, "trade_routes", [])
                      if r.closed is None and a.id in (r.a, r.b)}

    # ------------------------------------------------------------------ save ----
    def to_dict(self) -> dict:
        return {"attuned": {str(p.id): p.attuned_at for p in self.portals.values() if p.attuned}}

    def load(self, data: dict) -> None:
        for p in self.portals.values():
            p.attuned, p.attuned_at = False, None
        for sid, when in data.get("attuned", {}).items():
            p = self.portals.get(int(sid))
            if p is not None:
                p.attuned, p.attuned_at = True, when
