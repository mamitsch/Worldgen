"""Which inn and which shops a settlement has.

Everything follows from the world seed and the settlement itself, so every
player finds the same inn in the same town. A village has a common room and a
general store, a town adds craftsmen, a city has every shop and a better inn. Each
has a waystone, too, see ``waystones``. The changing part (shelves, purses) lives in the ``Shop``
objects that a ``ServiceBook`` keeps for the length of a game.

Settlements are read by duck typing (``worldgen.model.Site``): ``id``, ``name``,
``rank`` (city | town | village | hamlet) or else ``kind`` and ``population``,
``race``, ``ruined``. Buildings come from ``worldgen.layout.service_buildings``
when the settlement stage is present.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core import mix, py_rng
from ..data.relations import halves_of, quarter_name
from .clock import GameClock
from .rest import REST_RULES, RestResult, RestRules, sleep
from .shops import MARKUP, SHOP_KINDS, Shop, ShopError, pay, total_gold
from ..words import count
from .temple import Temple
from .trainers import School, trainers

VILLAGE, TOWN, CITY = 1, 2, 3
_RANK_TIER = {"city": CITY, "town": TOWN, "village": VILLAGE, "stronghold": TOWN, "hamlet": 0}
_KIND_TIER = {"capital": CITY, "city": CITY, "town": TOWN, "fortress": TOWN, "village": VILLAGE}
SHOPS_BY_TIER = {
    VILLAGE: ("general",),
    TOWN: ("general", "weapons", "armor", "alchemist"),
    CITY: ("general", "weapons", "armor", "alchemist", "fletcher", "magic"),
}
CITY_ROOMS = ("stable", "common", "room", "suite")
ROOMS_BY_TIER = {VILLAGE: CITY_ROOMS[:2], TOWN: CITY_ROOMS[:3], CITY: CITY_ROOMS}


def settlement_tier(settlement) -> int:
    """0 no services (ruin, farm, mine, hamlet), 1 village, 2 town, 3 city."""
    if getattr(settlement, "ruined", None) is not None:
        return 0
    rank = getattr(settlement, "rank", "")
    if rank:
        return _RANK_TIER.get(rank, 0)
    if hasattr(settlement, "rank"):
        return 0                              # the settlement stage ran and gave this site no rank
    return _KIND_TIER.get(getattr(settlement, "kind", ""), 0)


# ---------------------------------------------------------------------- inn
@dataclass(frozen=True)
class Room:
    key: str
    name: str
    price: int                 # gold per head and night, before the markup of the place
    quality: float             # healing multiplier, see ``rest.sleep``; 4 heals fully in a night
    cures: tuple[str, ...] = ()
    description: str = ""


ROOMS = {r.key: r for r in (
    Room("stable", "Stables", 0, 1.0, (), "Straw and a roof. No better than a camp, but nothing will eat you."),
    Room("common", "Common Room", 2, 2.0, (), "A cot by the fire and a bowl of stew."),
    Room("room", "Private Room", 10, 4.0, (), "A real bed. Wounds close overnight."),
    Room("suite", "Royal Suite", 40, 4.0, ("poisoned", "diseased"),
         "Feather beds, a bath and the house healer, who draws out poison and disease."),
)}


@dataclass
class Inn:
    id: str
    name: str
    tier: int = TOWN
    keeper: str = ""
    race: str = ""
    settlement: object = None
    position: tuple | None = None          # global voxel position of its building
    rooms: tuple[str, ...] = ("stable", "common", "room")
    terms: object = None                   # function(inn) -> (factor on prices, ...), see ``reputation``
    free: bool = False                     # the house takes no money from this party, see ``strongholds``

    def price(self, room: str, party) -> int:
        """Gold for the whole party for one night."""
        r = self._room(room)
        if self.free:
            return 0
        heads = len(list(party.members if hasattr(party, "members") else party))
        return math.ceil(r.price * MARKUP_INN[self.tier] * (self.terms(self)[0] if self.terms is not None else 1) - 1e-9) * heads

    def _room(self, room: str) -> Room:
        if room not in self.rooms:
            raise ShopError(f"{self.name} has no {ROOMS[room].name if room in ROOMS else room}.")
        return ROOMS[room]

    def listing(self, party) -> list[dict]:
        gold = total_gold(party)
        return [{"key": r.key, "name": r.name, "price": self.price(r.key, party), "description": r.description,
                 "affordable": self.price(r.key, party) <= gold} for r in (ROOMS[k] for k in self.rooms)]

    def hours(self, clock: GameClock, rules: RestRules = REST_RULES) -> int:
        """A full rest; guests who arrive in the evening sleep on until morning."""
        hours = rules.hours
        if clock.hour >= 17 or clock.hour < rules.morning - 1:
            hours = max(hours, math.ceil(clock.minutes_until(rules.morning) / 60))
        return min(hours, rules.max_hours)

    def wakes_at(self, clock: GameClock, rules: RestRules = REST_RULES) -> int:
        """Hour of the day at which a guest who lies down now wakes."""
        return (clock.hour + self.hours(clock, rules)) % 24

    def stay(self, party, clock: GameClock, room: str = "common", payer=None,
             rules: RestRules = REST_RULES, until_morning: bool = False) -> RestResult:
        """Pay for a night and sleep safely. Raises ``ShopError`` if the party cannot pay. With ``until_morning``
        guests who come early sit by the fire first and wake in the morning."""
        r = self._room(room)
        cost = self.price(room, party)
        if cost > total_gold(party):
            raise ShopError(f"The {r.name} costs {cost} gold; the party has {total_gold(party)}.")
        pay(party, cost, payer)
        cured = []
        for m in (party.members if hasattr(party, "members") else party):
            for cond in r.cures:
                if m.alive and m.conditions.pop(cond, None) is not None:
                    cured.append((m.name, cond))
        hours, evening = self.hours(clock, rules), 0
        if until_morning:
            total = math.ceil(clock.minutes_until(rules.morning) / 60)
            hours = min(rules.max_hours, max(total, 1))
            evening = total - hours
            clock.advance_hours(evening)
        result = sleep(party, clock, hours, safe=True, quality=r.quality, place=room, rules=rules)
        result.cost, result.cured = cost, cured
        result.log.insert(0, f"The party takes the {r.name} at {self.name}" + (f" for {cost} gold." if cost else "."))
        if evening:
            result.log.insert(1, f"The party spends {count(evening, 'hour')} by the fire before it goes to bed.")
        for name, cond in cured:
            result.log.append(f"The house healer cures {name} ({cond}).")
        return result

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "tier": self.tier, "keeper": self.keeper, "race": self.race,
                "settlement": self.settlement, "position": self.position, "rooms": list(self.rooms)}


MARKUP_INN = {VILLAGE: 1.0, TOWN: 1.0, CITY: 1.5}

_ADJ = ("Gilded", "Prancing", "Sleeping", "Drunken", "Silver", "Laughing", "Weary", "Crooked", "Red", "Green",
        "Wandering", "Thirsty", "Black", "Merry", "Old", "Broken", "Golden", "Howling")
_NOUN = ("Stag", "Griffin", "Dragon", "Tankard", "Lantern", "Anvil", "Boar", "Wyvern", "Pilgrim", "Crown",
         "Kettle", "Raven", "Minstrel", "Barrel", "Rapax", "Unicorn", "Wheel", "Giant")


@dataclass
class Services:
    """What one settlement offers."""
    settlement: object                     # its id
    name: str
    tier: int
    inn: Inn | None = None
    shops: list = field(default_factory=list)
    temple: Temple | None = None           # towns and cities; its building has the role "temple"
    school: School | None = None           # masters who teach the Grandmaster tier

    def shop(self, kind: str) -> Shop:
        for s in self.shops:
            if s.kind == kind:
                return s
        raise ShopError(f"{self.name} has no {SHOP_KINDS[kind].name.lower() if kind in SHOP_KINDS else kind}.")

    def at(self, gx: int, gy: int, reach: int = 0):
        """The inn or shop whose building covers the voxel column (gx, gy), or None (temple: ``.temple``)."""
        for s in ([self.inn] if self.inn else []) + self.shops:
            box = getattr(s, "_box", None)
            if box and box[0] - reach <= gx < box[2] + reach and box[1] - reach <= gy < box[3] + reach:
                return s
        return None

    def listing(self) -> list[dict]:
        rows = [{"service": "inn", "id": self.inn.id, "name": self.inn.name, "keeper": self.inn.keeper,
                 "position": self.inn.position}] if self.inn else []
        rows += [{"service": "shop_" + s.kind, "id": s.id, "name": s.name, "keeper": s.keeper,
                  "position": s.position} for s in self.shops]
        if self.temple:
            rows.append({"service": "temple", "id": self.temple.id, "name": self.temple.name,
                         "keeper": self.temple.keeper, "position": self.temple.position})
        if self.school:
            rows.append({"service": "school", "id": self.school.id, "name": self.school.name, "keeper": "", "position": None})
        return rows


def _keeper(world, race: str, rng) -> str:
    try:
        return world.language(race).person(rng)[0] if race else ""
    except Exception:
        return ""


def _buildings(world, settlement) -> dict:
    """{role: structure} from the settlement stage, {} while it is not there."""
    try:
        from .. import layout
    except ImportError:
        return {}
    try:
        return dict(layout.service_buildings(world, settlement.id) or {})
    except Exception:
        return {}


def _place(service, structure) -> None:
    if structure is None:
        return
    x, y, w, h = structure.x, structure.y, getattr(structure, "w", 1), getattr(structure, "h", 1)
    service.position = (x + w // 2, y + h // 2, getattr(structure, "level", 0))
    service._box = (x, y, x + w, y + h)


def services_for(world, settlement, clock: GameClock | None = None) -> Services:
    """Inn and shops of a settlement, freshly stocked. Use ``ServiceBook.at`` to keep them between visits."""
    tier = settlement_tier(settlement)
    sid, name = getattr(settlement, "id", None), getattr(settlement, "name", "?")
    out = Services(sid, name, tier)
    if tier == 0:
        return out
    seed = mix(getattr(getattr(world, "config", None), "seed", 0), "services", sid if sid is not None else name)
    race = getattr(settlement, "race", "") or ""
    built = _buildings(world, settlement)
    rng = py_rng(seed, "inn")
    out.inn = Inn(f"{sid}:inn", f"The {rng.choice(_ADJ)} {rng.choice(_NOUN)}", tier, _keeper(world, race, rng),
                  race, sid, rooms=ROOMS_BY_TIER[tier])
    _place(out.inn, built.get("inn"))
    for kind in SHOPS_BY_TIER[tier]:
        if built and "shop_" + kind not in built:
            continue                           # the settlement stage decided this place has no such building
        rng = py_rng(seed, kind)
        keeper = _keeper(world, race, rng)
        title = f"{keeper}'s {SHOP_KINDS[kind].sign}" if keeper else f"{name} {SHOP_KINDS[kind].name}"
        shop = Shop(f"{sid}:{kind}", kind, title, tier, seed, keeper, race, sid, clock=clock)
        _place(shop, built.get("shop_" + kind))
        out.shops.append(shop)
    if "shop_quarter" in built:                # the half peoples have a market of their own, a poor one where the town looks down on them
        rng = py_rng(seed, "quarter")
        keeper = _keeper(world, race, rng)
        shop = Shop(f"{sid}:quarter", "general", f"{keeper}'s Corner" if keeper else "Corner Market",
                    tier if settlement.quarter == "fair" else max(VILLAGE, tier - 1), seed, keeper,
                    next(iter(halves_of(settlement)), race), sid, clock=clock, quarter=quarter_name(settlement))
        _place(shop, built["shop_quarter"])
        out.shops.append(shop)
    if tier >= TOWN:
        rng = py_rng(seed, "temple")
        out.temple = Temple(f"{sid}:temple", f"the Temple of {name}", tier, _keeper(world, race, rng), race, sid,
                            clock=clock)
        _place(out.temple, built.get("temple"))
    taught = trainers(world).get(sid)
    if taught:
        out.school = School(f"{sid}:school", f"the Masters of {name}", taught, sid)
    return out


class ServiceBook:
    """The inns and shops of a running game: created on first visit, kept with their stock."""

    def __init__(self, world, clock: GameClock | None = None):
        self.world = world
        self.clock = clock or GameClock()
        self._services: dict = {}
        self.terms = None                       # what the party pays here, see ``reputation.Reputation.terms``
        self.last_visit: int | None = None      # id of the settlement the party was in last

    def visit(self, settlement) -> Services:
        """The party is in this settlement now; after a defeat it wakes here. Takes a site, its id or ``Services``."""
        sid = settlement.settlement if isinstance(settlement, Services) else getattr(settlement, "id", settlement)
        services = self.at(sid)
        if services.tier:
            self.last_visit = sid
        return services

    def arrive(self, tx: int, ty: int) -> Services | None:
        """The party has come to a world tile by road or waystone: its largest settlement counts as visited."""
        services = self.in_tile(tx, ty)
        return self.visit(services) if services is not None else None

    def refuge(self, tile: tuple[int, int] | None = None):
        """The site a beaten party is brought to: the last one visited, else the nearest one to ``tile``."""
        if self.last_visit is not None:
            return self.world.sites[self.last_visit]
        living = [s for s in self.world.sites if settlement_tier(s)]
        if not living:
            return None
        if tile is None:
            return max(living, key=settlement_tier)
        cfg = self.world.config

        def distance(s) -> int:
            dx = abs(s.x - tile[0])
            if cfg.wrap_x:
                dx = min(dx, cfg.width - dx)
            return dx * dx + (s.y - tile[1]) ** 2
        return min(living, key=distance)

    def at(self, settlement) -> Services:
        """Services of a settlement (a site object or its id)."""
        if isinstance(settlement, int):
            settlement = self.world.sites[settlement]
        key = getattr(settlement, "id", id(settlement))
        if key not in self._services:
            new = self._services[key] = services_for(self.world, settlement, self.clock)
            if self.terms is not None:
                for s in filter(None, (new.inn, new.school, *new.shops)):
                    s.terms = self.terms
                if new.temple is not None:
                    new.temple.terms_for = self.terms
        return self._services[key]

    def in_tile(self, tx: int, ty: int) -> Services | None:
        """Services of the largest living settlement in a world tile, or None."""
        best = None
        for s in self.world.sites:
            if (s.x, s.y) == (tx, ty) and settlement_tier(s) > 0:
                if best is None or settlement_tier(s) > settlement_tier(best):
                    best = s
        return self.at(best) if best is not None else None

    def at_position(self, gx: int, gy: int, reach: int = 1):
        """The inn or shop standing at a voxel column, among the settlements visited so far or in that tile."""
        cfg = self.world.config
        n = cfg.region_tiles_per_world_tile * cfg.region_tile_voxels if hasattr(cfg, "region_tile_voxels") else None
        if n:
            self.in_tile(gx // n, gy // n)
        for services in self._services.values():
            hit = services.at(gx, gy, reach)
            if hit is not None:
                return hit
        return None

    # ------------------------------------------------------------------ save
    def to_dict(self) -> dict:
        return {"clock": self.clock.to_dict(), "last_visit": self.last_visit,
                "shops": {s.id: s.to_dict() for sv in self._services.values() for s in sv.shops}}

    def load(self, data: dict) -> None:
        """Restore clock and shelves from ``to_dict``; shops are rebuilt from the world first."""
        self.clock.load(data.get("clock", {}))
        self.last_visit = data.get("last_visit")
        for shop_id, state in data.get("shops", {}).items():
            sid = state.get("settlement")
            if isinstance(sid, int) and 0 <= sid < len(self.world.sites):
                try:
                    next(s for s in self.at(sid).shops if s.id == shop_id).load(state)
                except StopIteration:               # the place has no such shop any more
                    pass
