"""Quest boards: small jobs a settlement pays for, generated from the land around it.

Every living place with an inn has a board. Its notices are drawn from what is really there: the danger zones,
the creatures of the land, the dungeons and the other settlements within reach on foot. The board has the everyday kinds:

* ``hunt``: a monster with a name of its own has its den in a world tile; find it and slay it,
* ``cull``: slay a number of monsters in and around a world tile,
* ``clear``: beat the next boss of a dungeon, and with it the three floors above,
* ``letter``: carry a letter to another settlement, which pays on arrival,
* ``fetch``: bring so many pieces of an item, such as pelts or venom glands,
* ``ore`` and ``plants``: dig up ore or gems, gather herbs or fibre. Shops sell these as well, so only what the party
  gathers itself after it took the quest counts (``gathered``),
* ``relic``: bring back a thing that lies in a chest of a dungeon.

Now and then somebody in a settlement needs help as well (``people``). They ask for what no board would print:

* ``stray``: find an animal that ran away, and drive off what has cornered it,
* ``rescue``: find a party that is lost in a dungeon, and bring it out,
* or a ``hunt``, for a reason of their own.

Sects and organizations with a hall in a settlement have work of their own (``work``), of the kinds they care for.

The targets follow the level of the party that reads the board, the rewards follow the level of the target.
Experience is shared among the living as after a fight, so a small party gets more of it each.

    quests = QuestBook(world, dungeons, clock)
    for q in quests.board(site, party): print(q.title, q.text)
    quests.take(q.id)
    ...                                        # play; see ``near``, ``slain``, ``beaten`` and ``check``
    if quests.fulfilled(q, site): quests.claim(q.id, site, party)

What is on a board and what the party has taken is state of the game (``to_dict`` and ``load``): nothing of it is
worked out again after loading. New notices go up every week. Most quests can wait forever; an urgent one pays more and
has to be done within a number of days, counted from the day it is taken. The clock settles that by itself.

Quests need not come from a board. Any part of the game can hand one to the party and drive it:

    q = quests.give("defend", site, title="Hold the wall", text="...", level=12, gold=500, xp=9000, days=5,
                    can_drop=False, data={"wave": 1})
    quests.subscribe(lambda q, what: ...)      # what: "taken", "done", "paid", "failed" (out of time) or "dropped"
    quests.advance(q)                          # one step further; done when ``progress`` reaches ``count``
    quests.finish(q.id, party)                 # or: done and paid at once, wherever the party is
    quests.fail(q.id)                          # or: lost
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from .core import py_rng
from .data import fauna
from .data.factions import FACTION_BY_KEY
from .data.lore import called, folk
from .data.races import COURTS
from .data.relations import halves_of
from .data.reagents import BY_KEY as MATERIAL
from .dungeon.delve import monster_template, pack_scale, party_level
from .dungeon.gen import BOSS_EVERY, BOSS_READY, dungeon_sites, site_floors, unique_name
from .play import gather
from .play.clock import GameClock
from .play.services import settlement_tier
from .play.shops import ShopError
from .play.travel import TravelError, plan_route
from .play.waystones import _dry
from .rpg.beasts import heroes
from .rpg.combat import Encounter
from .rpg.items import ITEM_BY_KEY, TROPHY_OF
from .rpg.loot import hand_out, handed_text, random_item, stack_name
from .rpg.monsters import MonsterTemplate
from .rpg.rules import xp_share
from .stages.danger import HEADS, dry_land, heads_of, landmass
from .words import a as _a, count as counted

HUNT, CULL, CLEAR, LETTER, FETCH, RELIC, ORE, PLANTS = BOARD_KINDS = ("hunt", "cull", "clear", "letter", "fetch", "relic", "ore", "plants")
GOODS = (FETCH, ORE, PLANTS)                     # quests that ask for pieces of an item
_CRAFT = {ORE: ("mining", ("ore", "gem")), PLANTS: ("herbalism", ("herb", "fibre"))}       # skill it takes, families of material
STRAY, RESCUE = "stray", "rescue"
PEOPLE_KINDS = (STRAY, RESCUE, HUNT)
_PETS = (("dog", "attack_dog", ("Bramble", "Rusk", "Old Tom", "Button", "Ash")), ("goat", "mountain_goat", ("Clover", "Thistle", "Butter", "Nettle")),
         ("horse", "horse", ("Chestnut", "Barley", "Swift", "Duchess")))       # what it is, its picture, names
_FOLK = ("a farmer", "a widow", "a tanner", "a baker's child", "an old soldier", "a midwife", "a pedlar", "a miller", "a ferryman", "a novice of the temple")
_RELICS = ("silver chalice", "signet ring", "prayer book", "bronze mask", "marriage crown", "ledger", "ivory flute", "map case", "funeral urn", "seal of office")
_COMPASS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")
_WEEK = 7 * 24 * 60


@dataclass(frozen=True)
class QuestRules:
    notices: tuple[int, ...] = (0, 3, 4, 6)      # on the board of a hamlet (none), village, town, city
    callers: tuple[float, ...] = (0, 0.6, 1.0, 1.6)     # people who need help in a week, on average, in the same places
    work: int = 2                                # pieces of work in the hall of a sect or an organization
    max_open: int = 8                            # quests a party can carry at once
    level_share: float = 0.4                     # most of a level that one quest pays a member
    reach: int = 25                              # world tiles within which a board looks for work
    # which target a board prefers: the lowest sum of these wins
    per_level: float = 1.5                       # per level between target and party
    per_level_above: float = 3.0                 # more for each level the target is more than one above the party
    per_tile: float = 0.35                       # per world tile of distance
    whim: float = 3.0                            # up to this much by chance, so that boards differ
    guards: int = 2                              # least number of its kind around a hunted monster
    den: tuple[int, int] = (30, 70)              # steps from the middle of its tile to the den of a hunted monster
    den_reach: int = 3                           # steps from the den at which it attacks
    cull: tuple[int, int] = (6, 9)               # monsters to slay, more where packs are larger
    cull_around: int = 1                         # tiles around the target tile that count as well
    # rewards: gold = base + per level; experience in ordinary monsters of the quest's level
    gold: tuple[tuple[str, int, int], ...] = ((HUNT, 40, 25), (CULL, 30, 20), (CLEAR, 80, 50), (LETTER, 15, 5),
                                                 (FETCH, 20, 5), (ORE, 20, 8), (PLANTS, 20, 8), (RELIC, 60, 35), (STRAY, 20, 15), (RESCUE, 80, 45))
    goods_price: float = 1.2                     # of the value of the goods, on top; a shop pays half of it
    fetch: tuple[int, int] = (3, 6)              # pieces
    gather: tuple[int, int] = (6, 10)            # pieces of ore or plants; half of it for things worth more than ``dear``
    dear: int = 25
    common: float = 0.1                          # least share of a material among what its skill finds in the target tile
    prospects: int = 3                           # tiles a board looks at for ore or plants; each takes a moment
    gold_per_hour: float = 2.0                   # of the way a letter goes
    monsters: tuple[tuple[str, int], ...] = ((HUNT, 8), (CULL, 6), (CLEAR, 15), (LETTER, 3),
                                                (FETCH, 4), (ORE, 4), (PLANTS, 4), (RELIC, 10), (STRAY, 5), (RESCUE, 13))
    # urgent quests, by kind: chance; the days follow the distance (``QuestBook._days``), and the gold is better
    urgent: tuple[tuple[str, float], ...] = ((HUNT, 0.4), (CULL, 0.4), (CLEAR, 0.0), (LETTER, 0.6),
                                              (FETCH, 0.3), (ORE, 0.3), (PLANTS, 0.3), (RELIC, 0.0), (STRAY, 0.5), (RESCUE, 0.5))
    urgent_days: int = 5
    urgent_gold: float = 1.5
    item_chance: tuple[tuple[str, float], ...] = ((HUNT, 0.35), (CULL, 0.0), (CLEAR, 1.0), (LETTER, 0.0),
                                                   (FETCH, 0.0), (ORE, 0.0), (PLANTS, 0.0), (RELIC, 0.5), (STRAY, 0.0), (RESCUE, 0.6))


QUEST_RULES = QuestRules()


@dataclass
class Quest:
    id: int | str                      # a number, or the name its giver chose
    kind: str
    giver: int                         # id of the settlement whose board it hung on
    payer: int                         # id of the settlement that pays: the giver, or where the letter goes
    title: str
    text: str
    level: int                         # party level it suits
    gold: int
    xp: int                            # for the whole party, see ``QuestBook.shares``
    item: tuple[str, int] | None = None            # (item key, pieces) on top
    tile: tuple[int, int] = (0, 0)     # world tile to go to
    person: str = ""                   # who asks for it, where it is not the board
    species: str = ""                  # hunt: what the monster is; stray: what has cornered the animal
    name: str = ""                     # what the monster, the animal or the leader of the lost party is called
    look: str = ""                     # stray: species whose picture the animal has
    goods: str = ""                    # fetch, ore, plants: key of the item
    foe_level: int = 0
    guards: int = 0                    # how many of its kind are with it
    den: tuple[int, int] | None = None             # voxel column of the den, once the party has been near
    count: int = 1                     # what has to be done ...
    progress: int = 0                  # ... and what is
    dungeon: int | None = None         # clear, relic, rescue: site of the dungeon
    depth: int = 0                     # and the floor: of the boss, the chest or the lost party
    room: int = 0                      # relic: id of the chest; rescue: id of the room
    days: int | None = None            # urgent: days the party has once it takes the quest
    deadline: int | None = None        # and the minute of the clock at which they are over
    can_drop: bool = True              # whether the party may give it up
    faction: str = ""                  # the sect or organization whose hall gave it out, see ``data.factions``
    data: dict = field(default_factory=dict)       # whatever a giver other than a board needs to remember (JSON values)

    @property
    def done(self) -> bool:
        """The deed is done; only letters and goods are never done before they are handed over."""
        return self.kind not in (LETTER, *GOODS) and self.progress >= self.count


@dataclass
class _Board:
    week: int
    notices: list = field(default_factory=list)


class QuestBook:
    """The boards of one game and the quests its party has taken."""

    def __init__(self, world, dungeons, clock: GameClock | None = None, rules: QuestRules = QUEST_RULES):
        self.world, self.cfg, self.dungeons, self.rules = world, world.config, dungeons, rules
        self.clock = clock or GameClock()
        self.boards: dict[int, _Board] = {}
        self.callers: dict[int, _Board] = {}             # the people who need help, by settlement
        self.halls: dict[str, _Board] = {}               # the work of sects and organizations, by "site:faction"
        self.open: list[Quest] = []                      # taken and not paid yet, oldest first
        self.finished = 0                                # how many the party has been paid for
        self._next = 1
        self._listeners: list = []
        self.clock.subscribe(lambda _clock, _minutes: self.expire())

    # ------------------------------------------------------------- board ----
    @property
    def week(self) -> int:
        return int(self.clock.minutes) // _WEEK

    @property
    def days_left(self) -> int:
        """Days until new notices go up."""
        return math.ceil((_WEEK - self.clock.minutes % _WEEK) / (24 * 60))

    def has_board(self, site) -> bool:
        return self.rules.notices[settlement_tier(self._site(site))] > 0

    def _site(self, site):
        return self.world.sites[site] if isinstance(site, int) else site

    def board(self, site, party) -> list[Quest]:
        """The notices of a settlement. They are written when the party first reads them in a week."""
        site = self._site(site)
        b = self.boards.get(site.id)
        if b is None or b.week != self.week:
            b = self.boards[site.id] = _Board(self.week)          # empty while it is written, see ``_busy``
            rng = py_rng(self.cfg.seed, "quest-board", site.id, self.week)
            b.notices = self._write(site, party, rng, self._board_kinds(rng), self.rules.notices[settlement_tier(site)])
        return b.notices

    def people(self, site, party) -> list[Quest]:
        """What the people of a settlement ask for this week; often nothing."""
        site = self._site(site)
        b = self.callers.get(site.id)
        if b is None or b.week != self.week:
            b = self.callers[site.id] = _Board(self.week)
            rng = py_rng(self.cfg.seed, "quest-people", site.id, self.week)
            mean = self.rules.callers[settlement_tier(site)]
            n = int(mean) + (rng.random() < mean % 1)
            b.notices = self._write(site, party, rng, rng.sample(PEOPLE_KINDS, len(PEOPLE_KINDS)), n) if n else []
            language = self.world.language(site.race) if site.race else None
            for q, who in zip(b.notices, rng.sample(_FOLK, len(b.notices))):
                q.person = f"{language.person(rng)[0]}, {who}" if language is not None else who
                half = self._half_blood(site)
                if half and q.id % 3 == 0:                        # no draw: the quests stay the same
                    q.person += f", half {half}"
                    if self.cfg.halves:                           # whoever counts reputation credits the quarter, not the town
                        q.data["people"] = next(iter(halves_of(site)))
                if q.kind == HUNT:
                    q.text += " " + rng.choice(("It killed my brother.", "It took my child's father. I want to hear that it is dead.",
                                                "The watch does nothing. I pay out of my own pocket."))
        return b.notices

    def work(self, site, faction: str, party) -> list[Quest]:
        """What the hall of a sect or an organization in a settlement wants done this week."""
        site, f = self._site(site), FACTION_BY_KEY[faction]
        key = f"{site.id}:{faction}"
        b = self.halls.get(key)
        if b is None or b.week != self.week:
            b = self.halls[key] = _Board(self.week)
            rng = py_rng(self.cfg.seed, "quest-hall", site.id, faction, self.week)
            b.notices = self._write(site, party, rng, [*f.work, CULL], self.rules.work)
            for q in b.notices:
                q.faction = faction
        return b.notices

    def _half_blood(self, site) -> str:
        """The other parent of the half peoples in a town where humans live beside dwarves, elves or Yao, else ""."""
        if self.cfg.halves:                                       # those who live in the town
            return next((folk(r).removeprefix("half-") for r in halves_of(site)), "")
        if not self.cfg.courts or not site.residents.get("human"):
            return ""
        others = {r: n for r, n in site.residents.items() if n and r in ("dwarf", "elf", *COURTS)}
        return folk(max(others, key=lambda r: (others[r], r))) if others else ""

    def _board_kinds(self, rng) -> list[str]:
        first = rng.choice((HUNT, CULL))                          # something to fight close by comes first
        rest = [k for k in BOARD_KINDS if k != first]
        rng.shuffle(rest)
        return [first] + rest

    def _write(self, site, party, rng, order: list[str], wanted: int) -> list[Quest]:
        level = party_level(party) or 1.0
        dry = dry_land(self.world)
        land = landmass(self.world, dry, [(site.x, site.y)], np.zeros_like(dry))
        out: list[Quest] = []
        for k in range(2 * wanted):                               # where one kind finds nothing the next takes its place
            if len(out) == wanted:
                break
            quest = getattr(self, "_" + order[k % len(order)])(site, party, level, land, rng, out)
            if quest is not None:
                out.append(quest)
        return out

    def _busy(self, notices: list[Quest]) -> list[Quest]:
        """All quests that already have a target: taken, on other boards, or written a moment ago."""
        return self.open + [q for b in self._lists() if b.week == self.week for q in b.notices] + notices

    def _lists(self) -> list[_Board]:
        return [*self.boards.values(), *self.callers.values(), *self.halls.values()]

    # ------------------------------------------------------ where to go ----
    def _offset(self, a: tuple[int, int], b: tuple[int, int]) -> tuple[int, int]:
        """World tiles from a to b, the short way around the planet."""
        dx = b[0] - a[0]
        if self.cfg.wrap_x:
            dx = (dx + self.cfg.width // 2) % self.cfg.width - self.cfg.width // 2
        return dx, b[1] - a[1]

    def way(self, a: tuple[int, int], b: tuple[int, int]) -> str:
        """"4 tiles north-east", or "" for the same tile."""
        dx, dy = self._offset(a, b)
        n = max(abs(dx), abs(dy))
        return f"{counted(n, 'tile')} {_COMPASS[round(math.atan2(dy, dx) / (math.pi / 4)) % 8]}" if n else ""

    def _cost(self, site, tile, target: float, level: float, rng) -> float:
        r = self.rules
        return r.per_level * abs(target - level) + r.per_level_above * max(0.0, target - level - 1) \
            + r.per_tile * math.hypot(*self._offset((site.x, site.y), tile)) + rng.random() * r.whim

    def _wilds(self, site, level: float, land, rng, notices, above: int) -> list[tuple[int, int]]:
        """Wild tiles within reach on foot, the best target first. ``above``: levels of the foe above the land."""
        lived_in = {(s.x, s.y) for s in self.world.sites if settlement_tier(s)}
        taken = {q.tile for q in self._busy(notices) if q.kind in (HUNT, CULL, STRAY)}
        wild, found = self.world.fields["wild_level"], []
        for y, x in np.argwhere(land).tolist():
            if (x, y) in lived_in or (x, y) in taken or math.hypot(*self._offset((site.x, site.y), (x, y))) > self.rules.reach:
                continue
            found.append((self._cost(site, (x, y), float(wild[y, x]) + above, level, rng), x, y))
        return [(x, y) for _cost, x, y in sorted(found)]

    def _region(self, tile: tuple[int, int]) -> str:
        rid = int(self.world.fields["region"][tile[1], tile[0]])
        name = self.world.regions[rid].name if 0 <= rid < len(self.world.regions) else "the wilds"
        return name[:1].lower() + name[1:] if name.startswith("The ") else name

    def _hostile(self, tile: tuple[int, int], land: float) -> list[tuple]:
        """(species, share) of what attacks people in a tile."""
        found = self.world.fauna(*tile, level=max(1.0, land)).get("land", [])
        return [(fauna.BY_KEY[k], share) for k, share in found if not fauna.BY_KEY[k].benign]

    # ----------------------------------------------------------- the kinds ----
    def _quest(self, kind: str, site, level: int, party, rng, *, gold: int = 0, payer: int | None = None,
               days: int | None = None, **more) -> Quest:
        r = self.rules
        base, per_level = next(g[1:] for g in r.gold if g[0] == kind)
        if rng.random() < dict(r.urgent)[kind]:
            days = days or self._days((site.x, site.y), more["tile"])
            more["text"] += f" It cannot wait longer than {counted(days, 'day')}."
        else:
            days = None
        gold = int(round((base + per_level * level + gold) * rng.uniform(0.9, 1.1) * (r.urgent_gold if days else 1.0), -1))
        item = None
        if rng.random() < dict(r.item_chance)[kind]:
            for _ in range(6):                           # better something that somebody in the party can use
                it, n = random_item(level + 1, rng, kinds=("weapon", "armor", "shield", "accessory", "wand"), cursed=False)
                item = (it.key, n)
                if any(m.can_use(it) for m in party.members):
                    break
        q = Quest(self._next, kind, site.id, site.id if payer is None else payer, level=level, gold=gold,
                  xp=dict(r.monsters)[kind] * MonsterTemplate.derive("quest", level, group=(2, 3)).xp, item=item, days=days, **more)
        self._next += 1
        return q

    def _days(self, a: tuple[int, int], b: tuple[int, int]) -> int:
        """A generous time for the way there and back: two days for each tile between, and some to spare."""
        return self.rules.urgent_days + math.ceil(2 * math.hypot(*self._offset(a, b)))

    def _hunt(self, site, party, level, land, rng, notices) -> Quest | None:
        for tile in self._wilds(site, level, land, rng, notices, above=1)[:8]:
            wild = float(self.world.fields["wild_level"][tile[1], tile[0]])
            pool = self._hostile(tile, wild)
            if not pool:
                continue
            species = rng.choices([s for s, _ in pool], [share * s.level for s, share in pool])[0]
            name, foe = unique_name(rng, species.key).split(",")[0], max(1, round(wild)) + 1
            guards = max(self.rules.guards, round(heads_of(wild) - HEADS[0]))
            kin = called(species.key)
            text = f"{_a(kin).capitalize()} called {name} has its den in {self._region(tile)}, " \
                   f"{self.way((site.x, site.y), tile)} of here. It does not live alone. " + rng.choice((
                       "Nobody who went there alone has come back.", "It has taken cattle all season, and now it takes people.",
                       "The road past it is no longer safe.", "The hunters of the village refuse to go near it."
                       if settlement_tier(site) == 1 else "The watch has put a price on its head."))
            return self._quest(HUNT, site, foe, party, rng, title=f"Slay {name}", text=text, tile=tile, species=species.key,
                               name=name, foe_level=foe, guards=guards)
        return None

    def _cull(self, site, party, level, land, rng, notices) -> Quest | None:
        named = {q.title for q in self._busy(notices)}
        for tile in self._wilds(site, level, land, rng, notices, above=0)[:40]:
            title = f"Thin out the monsters of {self._region(tile)}"
            if title in named:
                continue
            wild = float(self.world.fields["wild_level"][tile[1], tile[0]])
            pool = self._hostile(tile, wild)
            if not pool:
                continue
            count = round(rng.randint(*self.rules.cull) * max(1.0, heads_of(wild) / HEADS[0]))
            common = [called(s.key) for s, _ in sorted(pool, key=lambda p: -p[1])[:2]]
            text = f"Monsters roam {self._region(tile)}, {self.way((site.x, site.y), tile)} of here: " \
                   f"{' and '.join(common)}, and worse. Slay {count} of any kind, there or in the land right around it."
            return self._quest(CULL, site, max(1, round(wild)), party, rng, title=title, text=text,
                               tile=tile, count=count)
        return None

    def _clear(self, site, party, level, land, rng, notices) -> Quest | None:
        taken = {q.dungeon for q in self._busy(notices) if q.kind == CLEAR}
        found = []
        for s in dungeon_sites(self.world):
            if s.id in taken or not land[s.y, s.x] or math.hypot(*self._offset((site.x, site.y), (s.x, s.y))) > self.rules.reach:
                continue
            depth = self._beaten(s.id) + BOSS_EVERY
            if depth > site_floors(self.world, s):
                continue                                          # nothing left to do down there
            wanted = self.dungeons.surface_level(s) + depth + BOSS_READY   # as ``Dungeon.recommended``, without building it
            found.append((self._cost(site, (s.x, s.y), wanted, level, rng), s.id, depth))
        if not found:
            return None
        _cost, sid, depth = min(found)
        s, d = self.world.sites[sid], self.dungeons.dungeon(self.world.sites[sid])
        floor = d.floor(depth)
        boss = floor.packs[floor.boss].name.split(",")[0]
        name = self._where(site, s, d)
        text = f"{boss} rules floor {depth} of {name}. Clear the way down and slay it."
        return self._quest(CLEAR, site, d.recommended(depth), party, rng, title=f"Clear {name.rsplit(', ', 1)[0]}", text=text, tile=(s.x, s.y),
                           name=boss, dungeon=sid, depth=depth)

    def _letter(self, site, party, level, land, rng, notices) -> Quest | None:
        taken = {q.payer for q in self._busy(notices) if q.kind == LETTER}
        wild, found = self.world.fields["wild_level"], []
        for s in self.world.sites:
            if s.id in taken or (s.x, s.y) == (site.x, site.y) or not self.has_board(s) or not land[s.y, s.x]:
                continue
            if math.hypot(*self._offset((site.x, site.y), (s.x, s.y))) <= self.rules.reach:
                found.append((self._cost(site, (s.x, s.y), level, level, rng), s.id))
        for _cost, sid in sorted(found)[:4]:
            s = self.world.sites[sid]
            try:
                route = plan_route(self.world, (site.x, site.y), (s.x, s.y), level=level)
            except TravelError:
                continue
            worst = max(1, round(max(float(wild[y, x]) for x, y in route.path)))
            what = rng.choice(("A sealed letter", "A small locked box", "A bundle of contracts", "A letter with a black seal",
                               "A physician's parcel"))
            text = f"{what} must reach {s.name}, {self.way((site.x, site.y), (s.x, s.y))} of here, {route.text}. " \
                   f"The board there pays on delivery."
            return self._quest(LETTER, site, worst, party, rng, gold=round(self.rules.gold_per_hour * route.hours), payer=sid,
                               days=self.rules.urgent_days + math.ceil(route.hours / 12),
                               title=f"Carry a letter to {s.name}", text=text, tile=(s.x, s.y))
        return None

    def _fetch(self, site, party, level, land, rng, notices) -> Quest | None:
        taken = {q.goods for q in self._busy(notices) if q.kind == FETCH}
        for tile in self._wilds(site, level, land, rng, notices, above=0)[:8]:
            wild = float(self.world.fields["wild_level"][tile[1], tile[0]])
            found = self.world.fauna(*tile, level=max(1.0, wild)).get("land", [])
            pool = [(fauna.BY_KEY[k], share) for k, share in found if k in TROPHY_OF and TROPHY_OF[k].key not in taken]
            if not pool:
                continue
            species = rng.choices([s for s, _ in pool], [share * s.level for s, share in pool])[0]
            item, count = TROPHY_OF[species.key], rng.randint(*self.rules.fetch)
            text = f"{rng.choice(('A trader', 'The armourer', 'An alchemist', 'A collector'))} needs {count} pieces of {item.name.lower()}. " \
                   f"Look for the {called(species.key)} in {self._region(tile)}, {self.way((site.x, site.y), tile)} of here. " \
                   f"Where they come from does not matter."
            return self._quest(FETCH, site, max(1, round(wild)), party, rng, gold=round(self.rules.goods_price * item.value * count),
                               title=f"Bring {count} x {item.name}", text=text, tile=tile, goods=item.key, count=count)
        return None

    def _ore(self, site, party, level, land, rng, notices) -> Quest | None:
        return self._material(ORE, site, party, level, land, rng, notices)

    def _plants(self, site, party, level, land, rng, notices) -> Quest | None:
        return self._material(PLANTS, site, party, level, land, rng, notices)

    def _material(self, kind: str, site, party, level, land, rng, notices) -> Quest | None:
        """Something that lies or grows in a tile nearby and that the best gatherer of the party is up to."""
        r, (skill, families) = self.rules, _CRAFT[kind]
        living = [m for m in party.members if m.alive]
        if not living:
            return None
        who, taken = gather.best_crafter(living, skill), {q.goods for q in self.open + notices}
        for tile in self._wilds(site, level, land, rng, notices, above=0)[:r.prospects]:
            found = [(MATERIAL[k], share) for k, share, _skill in gather.found_in(self.world, *tile, gather.reach(living))
                     if MATERIAL[k].family in families]
            total = sum(share for _, share in found)
            pool = [m for m, share in found if share >= r.common * total and m.key not in taken and not gather.too_hard(who, skill, m.level)]
            if not pool:
                continue
            m = rng.choice(pool)
            count = rng.randint(*r.gather)
            count = count if m.value <= r.dear else (count + 1) // 2
            wild = float(self.world.fields["wild_level"][tile[1], tile[0]])
            who_asks = rng.choice(("The smith", "A caravan", "The masons' guild") if kind == ORE else ("The apothecary", "The temple", "A healer") if m.family == "herb"
                                  else ("A weaver", "A rope maker", "A caravan"))
            ores = f" ({' or '.join(gather.minerals_of(m.key))})" if kind == ORE and gather.minerals_of(m.key) != (m.name.lower(),) else ""
            text = f"{who_asks} needs {count} pieces of {m.name.lower()}{ores}. {'It lies in the ground of' if kind == ORE else 'It grows in'} " \
                   f"{self._region(tile)}, {self.way((site.x, site.y), tile)} of here, but any other place will do. " \
                   f"The party has to {'dig it up' if kind == ORE else 'gather it'} itself. Goods from a shop do not count."
            return self._quest(kind, site, max(1, round(wild)), party, rng, gold=round(r.goods_price * m.value * count),
                               title=f"{'Dig up' if kind == ORE else 'Gather'} {count} x {m.name}", text=text, tile=tile, goods=m.key, count=count)
        return None

    def _below(self, site, level, land, rng, notices, kind: str, pick):
        """The best dungeon whose next three floors hold something for ``pick(floor, state)``: (site, dungeon, floor, picked)."""
        taken = {q.dungeon for q in self._busy(notices) if q.kind == kind}
        found = []
        for s in dungeon_sites(self.world):
            if s.id in taken or not land[s.y, s.x] or math.hypot(*self._offset((site.x, site.y), (s.x, s.y))) > self.rules.reach:
                continue
            top = self._beaten(s.id) + 1
            if top < site_floors(self.world, s):
                found.append((self._cost(site, (s.x, s.y), self.dungeons.surface_level(s) + top + 1, level, rng), s.id, top))
        for _cost, sid, top in sorted(found)[:4]:
            s = self.world.sites[sid]
            d, delve = self.dungeons.dungeon(s), self.dungeons.delves.get(sid)
            for depth in rng.sample((top, top + 1), 2):          # above the floor of the boss
                options = pick(d.floor(depth), delve.state[depth] if delve is not None else None)
                if options:
                    return s, d, depth, rng.choice(options)
        return None

    def _where(self, site, s, d) -> str:
        """A dungeon within a sentence, with the way there."""
        way = self.way((site.x, site.y), (s.x, s.y))
        name = d.name[:1].lower() + d.name[1:] if d.name.startswith("The ") else f"the {d.name}"
        return f"{name}, " + (f"{way} of here" if way else "right below this town" if s.id == site.id else "close by")

    def _relic(self, site, party, level, land, rng, notices) -> Quest | None:
        def chests(floor, state):
            hidden = [r for r in floor.rooms if r.kind == "secret"]
            return [c.id for c in floor.chests.values() if (state is None or c.id not in state.opened)
                    and not any(r.inside(c.x, c.y) for r in hidden)]
        hit = self._below(site, level, land, rng, notices, RELIC, chests)
        if hit is None:
            return None
        s, d, depth, chest = hit
        what = rng.choice(_RELICS)
        text = f"{_a(what).capitalize()} was lost in {self._where(site, s, d)}. It lies in a chest on floor {depth}, " \
               f"unless the master of the place has taken it for its hoard."
        return self._quest(RELIC, site, d.recommended(depth), party, rng, title=f"Bring back the {what}", text=text,
                           tile=(s.x, s.y), name=what, dungeon=s.id, depth=depth, room=chest)

    # ---------------------------------------------------------- the people ----
    def _stray(self, site, party, level, land, rng, notices) -> Quest | None:
        what, look, names = rng.choice(_PETS)
        for tile in self._wilds(site, level, land, rng, notices, above=0)[:8]:
            wild, name = max(1, round(float(self.world.fields["wild_level"][tile[1], tile[0]]))), rng.choice(names)
            pool = self._hostile(tile, wild) if rng.random() < 0.7 else []         # else it is only frightened
            foe = rng.choices([s for s, _ in pool], [share for _, share in pool])[0].key if pool else ""
            text = f"My {what} {name} has run away. Somebody saw {name} in {self._region(tile)}, " \
                   f"{self.way((site.x, site.y), tile)} of here. Please bring {name} home."
            return self._quest(STRAY, site, wild, party, rng, title=f"Find {name}, a lost {what}", text=text, tile=tile,
                               name=name, look=look, species=foe, foe_level=wild, guards=rng.randint(2, 4) if foe else 0)
        return None

    def _rescue(self, site, party, level, land, rng, notices) -> Quest | None:
        hit = self._below(site, level, land, rng, notices, RESCUE, lambda floor, state: [r.id for r in floor.rooms if r.kind == "room"])
        if hit is None:
            return None
        s, d, depth, room = hit
        name = self.world.language(site.race).person(rng)[0] if site.race else "Aldric"
        text = f"{name} went down into {self._where(site, s, d)}, with three friends, and has not come back. " \
               f"They wanted to reach floor {depth}. Find them and lead them out."
        return self._quest(RESCUE, site, d.recommended(depth), party, rng, title=f"Rescue the party of {name}", text=text,
                           tile=(s.x, s.y), name=name, dungeon=s.id, depth=depth, room=room, count=2)

    # -------------------------------------------------------------- taking ----
    def get(self, quest_id: int | str) -> Quest | None:
        """A quest the party has taken."""
        return next((q for q in self.open if q.id == quest_id), None)

    def take(self, quest_id: int | str) -> Quest:
        """Take a notice off its board, or promise somebody to help. Raises ``ShopError`` if the party has its hands full."""
        for b in self._lists():
            for q in b.notices:
                if q.id == quest_id:
                    if len(self.open) >= self.rules.max_open:
                        raise ShopError(f"The party already has {self.rules.max_open} quests. Finish or drop one first.")
                    b.notices.remove(q)
                    self._accept(q)
                    self.check()                         # its dungeon may have been cleared meanwhile
                    return q
        raise ShopError("That notice is gone.")

    def _accept(self, q: Quest) -> Quest:
        if q.days is not None:
            q.deadline = int(self.clock.minutes) + q.days * 24 * 60
        self.open.append(q)
        self._tell(q, "taken")
        return q

    def give(self, kind: str, giver, *, title: str, text: str, level: int, gold: int = 0, xp: int = 0,
             payer=None, id: str | None = None, **more) -> Quest:
        """Hand the party a quest that hangs on no board. ``kind`` may be a new one: its giver then moves it with
        ``advance``. It is taken however many the party has. ``payer``: the settlement that pays, if not the giver. ``id``: a name
        of its own to find it by. ``more``: any field of ``Quest``, such as ``days`` or a ``deadline`` by the clock."""
        if id is not None and self.get(id) is not None:
            raise ValueError(f"the party already has the quest {id}")
        site = self._site(giver)
        q = Quest(self._next if id is None else id, kind, site.id, site.id if payer is None else self._site(payer).id, title=title, text=text,
                  level=level, gold=gold, xp=xp, **{"tile": (site.x, site.y), **more})
        self._next += 1
        return self._accept(q)

    def drop(self, quest_id: int | str) -> Quest | None:
        """Give a quest up. It does not go back on the board. None if that cannot be."""
        q = self.get(quest_id)
        if q is None or not q.can_drop:
            return None
        self.open.remove(q)
        self._tell(q, "dropped")
        return q

    def fail(self, quest_id: int | str) -> Quest | None:
        """A quest is lost. Nothing else happens here: what it costs is for the giver to say."""
        q = self.get(quest_id)
        if q is not None:
            self.open.remove(q)
            self._tell(q, "failed")
        return q

    def subscribe(self, listener) -> None:
        """``listener(quest, what)`` hears of every quest "taken", "found" (a lost party), "done", "paid", "failed" or "dropped".
        Listeners are not saved: whoever listens subscribes again after loading."""
        self._listeners.append(listener)

    def _tell(self, q: Quest, what: str) -> None:
        for listener in list(self._listeners):
            listener(q, what)

    # ------------------------------------------------------------ progress ----
    def _beaten(self, site_id: int) -> int:
        delve = self.dungeons.delves.get(site_id)
        return delve.beaten if delve is not None else 0

    def advance(self, q: Quest, steps: int = 1) -> None:
        """The party has come further with a quest."""
        was, before, q.progress = q.done, q.progress, min(q.count, q.progress + steps)
        if q.done and not was:
            self._tell(q, "done")
        elif q.kind == RESCUE and q.progress > before:
            self._tell(q, "found")

    def hours_left(self, q: Quest) -> int | None:
        """Hours until an urgent quest is lost; None if it can wait, or if it only waits to be paid."""
        return None if q.deadline is None or q.done else max(0, math.ceil((q.deadline - self.clock.minutes) / 60))

    def expire(self) -> list[Quest]:
        """Drop the quests that are out of time. The clock calls this; what is done stays done."""
        late = [q for q in self.open if q.deadline is not None and not q.done and self.clock.minutes >= q.deadline]
        for q in late:
            self.fail(q.id)
        return late

    def check(self) -> list[Quest]:
        """Look at the dungeons. Returns the quests that are done since the last look."""
        new = []
        for q in list(self.open):
            if q.kind in (CLEAR, RELIC, RESCUE) and not q.done:
                self.advance(q, self._progress_below(q) - q.progress)
                if q.done:
                    new.append(q)
        return new

    def _progress_below(self, q: Quest) -> int:
        """How far a quest in a dungeon has come. Once the boss below the floor is dead, what was looked for turns up
        in its hall: the way back up is closed then."""
        delve = self.dungeons.delves.get(q.dungeon)
        if delve is None:
            return q.progress
        free = delve.beaten >= -(-q.depth // BOSS_EVERY) * BOSS_EVERY
        if q.kind == CLEAR:
            return q.count if free else 0
        if q.kind == RELIC:
            return q.count if free or q.room in delve.state[q.depth].opened else 0
        if q.progress == 0 and (free or delve.over is None and delve.fight is None and delve.depth == q.depth
                                and delve.floor.rooms[q.room].inside(*delve.pos)):
            return 1
        return 2 if q.progress and delve.over == "left" else q.progress

    def slain(self, tile: tuple[int, int], monsters) -> list[Quest]:
        """Monsters have fallen in a world tile, on the surface. Returns the quests this brought further."""
        n = 0
        for m in monsters:
            species = fauna.BY_KEY.get(m.template.key)
            n += species is None or not species.benign
        out = []
        for q in self.open if n else ():
            if q.kind == CULL and not q.done and max(map(abs, self._offset(q.tile, tile))) <= self.rules.cull_around:
                self.advance(q, n)
                out.append(q)
        return out

    def den_of(self, q: Quest) -> tuple[int, int]:
        """Voxel column of the den of a hunted monster. The first call looks at the ground and settles it."""
        if q.den is None:
            q.den = self._dig(q)
        return q.den

    def _dig(self, q: Quest) -> tuple[int, int]:
        """A dry spot that can be reached in a straight line from the dry middle of the tile, where travellers arrive."""
        v, w = self.cfg.voxels_per_tile, self.cfg.world_voxels_x
        rng = py_rng(self.cfg.seed, "quest-den", q.id, *q.tile)
        side = self.cfg.embark_size * self.cfg.chunk_size
        cx, cy = ((t * v + v // 2) // side * side + side // 2 for t in q.tile)      # the middle of a cell, as for travellers
        steps = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1))
        middle = next(((cx + r * dx, cy + r * dy) for r in range(0, v // 2, 6) for dx, dy in steps
                       if _dry(self.world, cx + r * dx, cy + r * dy)), (cx, cy))
        best, best_far = middle, 0
        turn = rng.random() * 2 * math.pi
        for k in range(8):
            a, goal = turn + k * math.pi / 4, rng.randint(*self.rules.den)
            far = 0
            while far < goal and _dry(self.world, *self._ray(middle, a, far + 1)):
                far += 1
            if far > best_far:
                best, best_far = self._ray(middle, a, far), far
            if far == goal:
                break
        return (best[0] % w if self.cfg.wrap_x else best[0]), best[1]

    @staticmethod
    def _ray(start: tuple[int, int], angle: float, far: int) -> tuple[int, int]:
        return start[0] + round(far * math.cos(angle)), start[1] + round(far * math.sin(angle))

    def dens(self, tile: tuple[int, int]) -> list[Quest]:
        """The hunts whose monster is still alive in a world tile, and the animals lost there."""
        return [q for q in self.open if q.kind in (HUNT, STRAY) and not q.done and q.tile == tuple(tile)]

    def gap(self, q: Quest, gx: int, gy: int) -> tuple[int, int, int]:
        """(steps, dx, dy) from a voxel column to the den of a hunted monster."""
        (x, y), w = self.den_of(q), self.cfg.world_voxels_x
        dx, dy = x - gx, y - gy
        if self.cfg.wrap_x:
            dx = (dx + w // 2) % w - w // 2
        return max(abs(dx), abs(dy)), dx, dy

    def near(self, gx: int, gy: int) -> Quest | None:
        """The hunt whose monster notices a party at this voxel column, or the lost animal that does."""
        v = self.cfg.voxels_per_tile
        return next((q for q in self.dens((gx // v, gy // v)) if self.gap(q, gx, gy)[0] <= self.rules.den_reach), None)

    def encounter(self, q: Quest, party, seed: int = 0, dark: bool = False) -> Encounter:
        """The fight against a hunted monster and whatever keeps it company, sized for the party as in a dungeon."""
        rng = py_rng("quest-fight", seed)
        scale = pack_scale(sum(m.alive for m in party.members), len(party.members))
        if q.kind == STRAY:                              # only what has cornered it; it fights with nobody
            pack = monster_template(q.species, q.foe_level).spawn_group(rng, max(1, round(q.guards * scale)))
            return Encounter(party, [pack], seed=seed, award_xp=False, dark=dark)
        beast = monster_template(q.species, q.foe_level, True, q.name, might=scale ** 0.5)
        heads = round(q.guards * scale)
        groups = [monster_template(q.species, max(1, q.foe_level - 1)).spawn_group(rng, heads)] if heads else []
        return Encounter(party, groups + [beast.spawn_group(rng, 1)], seed=seed, award_xp=False, dark=dark)

    def beaten(self, q: Quest) -> None:
        """The hunted monster is dead, or the lost animal safe."""
        self.advance(q, q.count)

    # -------------------------------------------------------------- reward ----
    @staticmethod
    def carried(q: Quest, party) -> int:
        """Pieces of the wanted goods that the living carry and do not wear. Of ore and plants only what they gathered for it."""
        n = sum(m.count(q.goods) for m in party.members if m.alive)
        return min(n, q.progress) if q.kind in _CRAFT else n

    def gathered(self, items) -> None:
        """The party has dug or picked something. ``items``: (item key, pieces). A piece counts for one quest, the oldest first."""
        for key, n in items:
            for q in self.open:
                if q.kind in _CRAFT and q.goods == key:
                    used = min(n, q.count - q.progress)
                    q.progress, n = q.progress + used, n - used

    def ready(self, q: Quest, party) -> bool:
        """Whether only the way to the one who pays is left."""
        return q.done or q.kind == LETTER or q.kind in GOODS and self.carried(q, party) >= q.count

    def fulfilled(self, q: Quest, site, party) -> bool:
        """Whether this settlement pays for the quest now."""
        return q.payer == self._site(site).id and self.ready(q, party)

    def due(self, site, party) -> list[Quest]:
        return [q for q in self.open if self.fulfilled(q, site, party)]

    def wanted(self) -> dict[str, int]:
        """Item key -> pieces that quests ask for, so that nobody sells them by accident."""
        out: dict[str, int] = {}
        for q in self.open:
            if q.kind in GOODS:
                out[q.goods] = out.get(q.goods, 0) + q.count
        return out

    @staticmethod
    def shares(q: Quest, party) -> dict:
        """Experience for each living member (by ``uid``), by the rules of a fight: divided by their number.

        One quest never pays more than ``level_share`` of the way from a member's level to the next, however few
        share it and however far above them it is."""
        alive = [m for m in party.members if m.alive]

        def most(m) -> float:
            return QUEST_RULES.level_share * (m.cls.xp_for_level(m.level + 1, m.rules) - m.cls.xp_for_level(m.level, m.rules))
        return {m.uid: int(min(q.xp * xp_share(m.level, q.level, m.rules) / len(alive), most(m))) for m in alive}

    def reward(self, q: Quest, party) -> str:
        """The reward in words: "120 gold, 85 experience each, Long Sword"."""
        shares = self.shares(q, party).values()
        parts = [f"{q.gold} gold"] + ([f"{round(sum(shares) / max(1, len(shares)))} experience each"] if q.xp else [])
        item = ITEM_BY_KEY.get(q.item[0]) if q.item else None
        return ", ".join(parts + ([stack_name(item, q.item[1])] if item is not None else []))

    def claim(self, quest_id: int | str, site, party) -> list[str]:
        """Collect the reward. Returns what happened, line by line. The level itself is taken by the caller."""
        q = self.get(quest_id)
        if q is None or not self.fulfilled(q, site, party):
            raise ShopError("There is nothing to collect for that here.")
        return self._pay(q, party)

    def finish(self, quest_id: int | str, party) -> list[str]:
        """The deed is done and the reward is paid on the spot. Returns what happened, line by line."""
        q = self.get(quest_id)
        if q is None:
            raise ShopError("The party has no such quest.")
        self.advance(q, q.count)
        return self._pay(q, party)

    def _pay(self, q: Quest, party) -> list[str]:
        alive = [m for m in party.members if m.alive]
        if not alive:
            raise ShopError("Nobody is left to take the reward.")
        left = q.count if q.kind in GOODS else 0
        for m in alive if left else ():
            left -= m.take(q.goods, left) if left else 0
        log = [f"{q.title}: done. The party receives {self.reward(q, party)}."]
        for uid, xp in self.shares(q, party).items():
            next(m for m in alive if m.uid == uid).gain_xp(xp, auto=False)
        purses = heroes(alive)
        for i, m in enumerate(purses):
            m.gold += q.gold // len(purses) + (i < q.gold % len(purses))
        item = ITEM_BY_KEY.get(q.item[0]) if q.item else None        # None: gone from the catalogue since
        if item is not None:
            log.append(handed_text(item, hand_out(alive, item, q.item[1])))
        self.open.remove(q)
        self.finished += 1
        self._tell(q, "paid")
        return log

    # ---------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        def boards(d: dict) -> dict:
            return {str(k): {"week": b.week, "notices": [asdict(q) for q in b.notices]} for k, b in d.items() if b.week == self.week}
        return {"next": self._next, "finished": self.finished, "open": [asdict(q) for q in self.open],
                "boards": boards(self.boards), "callers": boards(self.callers), "halls": boards(self.halls)}

    def load(self, data: dict) -> None:
        def quest(d: dict) -> Quest:
            pairs = {k: tuple(d[k]) if d.get(k) is not None else None for k in ("item", "tile", "den")}
            return Quest(**{**d, **pairs})
        self._next, self.finished = data["next"], data["finished"]
        self.open = [quest(d) for d in data["open"]]
        def boards(name: str, key) -> dict:
            return {key(k): _Board(b["week"], [quest(d) for d in b["notices"]]) for k, b in data.get(name, {}).items()}
        self.boards, self.callers, self.halls = boards("boards", int), boards("callers", int), boards("halls", str)

