"""What the world thinks of the party: peoples, settlements, sects and organizations.

Every standing runs from -100 to 100 and has two parts:

* **Blood.** Peoples like or dislike each other from birth (``BLOOD``). In a mixed party the mean over its members counts.
* **Deeds.** What the party has done for or against somebody.

A people has a standing of its own. Settlements, sects and organizations are aligned with a people: what that people
thinks of the party counts there as well, on top of the deeds for the place itself.

**Side effects.** A deed for one of them is told among its people, for a part of its worth. From there it spreads: friends
of the people like it, foes resent it (``ECHO``). Help the elves, and dwarves think less of the party. Rival sects resent it
directly. Side effects alone never move a standing further than ``aside_most``.

**What it does.** Prices follow the standing with whoever serves, at ``closed`` and below nobody does. Work stays open to
everybody, so there is always a way back, and a bad name fades with time.

**Membership.** A party can join one sect and one organization. Its rank follows from standing and level, and gives a
benefit (``data.factions``) and a wage for every week in which it did some work.

The deeds for a settlement are kept by ``Guards`` and ``Strongholds``; the rest is here.

    rep = Reputation(world, clock, guards, lambda: party.members)
    rep.people("elf"), rep.town(site_id), rep.faction("cloud_sword")       # standings
    rep.paid(quest)                                 # a quest was paid: all its effects
    rep.terms(shop)                                 # (factor on prices, factor on what it pays)
    rep.join("cloud_sword"); rep.rank("cloud_sword")
    for line in rep.news(): ...
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from ..core import py_rng
from ..data.factions import FACTION_BY_KEY, FACTIONS, RANKS, Faction
from ..data.races import RACE_BY_KEY
from ..data.relations import ACCEPTED, DISTRUSTED, HALVES, HATED, NEUTRAL, REGARD, great
from ..rpg.rules import clamp
from .clock import MINUTES_PER_DAY, GameClock
from .services import CITY, TOWN, VILLAGE, settlement_tier
from .shops import ShopError, hand_gold
from .standing import CLOSED

HALF = "half"                                   # half-elves, half-dwarves and half-Yao hold together
PEOPLES = {"human": "Humans", "dwarf": "Dwarves", "elf": "Elves", "yao": "Yao", HALF: "Half people",
           "goblin": "Goblins", "kobold": "Kobolds"}

# what one people thinks of another, before anybody has done anything. Not named: 0.
_POINTS = {HATED: -40, DISTRUSTED: -10, NEUTRAL: 0, ACCEPTED: 10}
_MUTUAL = {tuple(pair): _POINTS[how] for pair, how in REGARD.items()}
BLOOD: dict[tuple[str, str], int] = {**_MUTUAL, **{(b, a): v for (a, b), v in _MUTUAL.items()}}
BLOOD |= {(p, p): 10 for p in PEOPLES} | {(p, HALF): -20 for p in PEOPLES} | {(HALF, p): -20 for p in PEOPLES}
BLOOD |= {("goblin", p): -20 for p in PEOPLES if p != "goblin"} | {("kobold", p): -10 for p in PEOPLES if p != "kobold"}
BLOOD[HALF, HALF] = 20

# share of what a people comes to think of the party that spreads to another one
_ECHO = {("dwarf", "elf"): -0.6, ("human", "yao"): -0.15, ("elf", "yao"): 0.3, ("human", "dwarf"): 0.3}
ECHO: dict[tuple[str, str], float] = {**_ECHO, **{(b, a): v for (a, b), v in _ECHO.items()}}
ECHO |= {(HALF, p): -0.15 for p in ("human", "dwarf", "elf", "yao")}
ECHO |= {("goblin", p): -0.6 for p in ("human", "dwarf", "elf")} | {(p, "goblin"): -0.3 for p in ("human", "dwarf", "elf")}
ECHO |= {("kobold", "dwarf"): -0.3, ("dwarf", "kobold"): -0.3}


@dataclass(frozen=True)
class ReputationRules:
    """Every tunable number."""
    told: float = 0.3                       # share of a deed for a place or a faction that its people credits
    aside_most: float = 40.0                # side effects alone move no standing beyond this, either way
    fades: float = 0.25                     # by which a bad name with a people or a faction gets better in a day
    quarter_fades: float = 1.0              # ... and in a half people quarter, as in towns
    fair: float = 0.5                       # share of the bad blood of half people in a town that treats its own fairly
    closed: int = CLOSED                    # at this standing and below nobody serves the party
    dearer: float = 0.005                   # prices rise by this share for each point below 0 ...
    cheaper: float = 0.002                  # ... and fall by this for each point above
    pays_less: float = 0.004                # shops pay less for each point below 0 ...
    pays_more: float = 0.001                # ... and more for each point above
    cheapest: float = 0.75                  # least factor on a price and ...
    pays_most: float = 1.25                 # ... most on what a shop pays, benefits included; trading in circles never pays
    task: int = 6                           # for work done for a faction ...
    task_town: int = 3                      # ... and with the town whose hall gave it
    failed: int = -5                        # work for a faction not done
    rival: float = -0.5                     # share of a deed for a faction that its rival takes amiss
    join: int = 25                          # standing it takes to join
    ranks: tuple[tuple[int, int], ...] = ((0, 1), (50, 8), (75, 16), (95, 25))      # (standing, party level) of each rank
    joined_rival: int = -20                 # with the rival of a faction the party joins
    left: int = -30                         # with a faction it leaves
    perk: float = 0.05                      # benefit for each rank ...
    trust: float = 0.15                     # ... and the share of bad blood that is forgiven
    wage: int = 20                          # gold for each rank and party level, for a week with work done
    halls: tuple[tuple[int, int], ...] = ((TOWN, 1), (CITY, 2))      # by the tier of a settlement; a capital has one more


REPUTATION_RULES = ReputationRules()
_WEEK = 7 * MINUTES_PER_DAY


def people_of(race: str) -> str:
    """The people of ``PEOPLES`` a race key belongs to. Races of older worlds are peoples of their own."""
    return HALF if race in HALVES else great(race)


def name_of(people: str) -> str:
    return PEOPLES.get(people) or (RACE_BY_KEY[people].name if people in RACE_BY_KEY else people)


# ------------------------------------------------------------------ halls ----
def halls(world) -> dict[int, tuple[str, ...]]:
    """{settlement id: keys of the factions that keep a hall there}. Follows from the world; worked out once.

    A faction settles where its people live, and never beside its rival. Every one has a hall somewhere if there is room."""
    known = getattr(world, "_halls", None)
    if known is not None:
        return known
    places = [(settlement_tier(s), s) for s in world.sites if s.kind != "stronghold"]
    homes = [(t, s) for t, s in places if t >= TOWN]
    if len(homes) < len(FACTIONS) // 2:                   # a world with few towns: its villages have halls, too
        homes += [(t, s) for t, s in places if t == VILLAGE]
    rng, slots = py_rng(world.config.seed, "faction-halls"), dict(REPUTATION_RULES.halls)
    here: dict[int, list[str]] = {}
    count: Counter = Counter()

    def pull(f: Faction, s) -> float:
        """How well a faction fits a place, 0 where it cannot be."""
        if f.key in here.get(s.id, ()) or f.rival and f.rival in here.get(s.id, ()):
            return 0.0
        own, everybody = people_of(s.race), max(1, sum((s.residents or {}).values()))
        share = sum(n for r, n in (s.residents or {}).items() if people_of(r) == f.people) / everybody
        likes = BLOOD.get((own, f.people), 0)
        if own == f.people:
            return 4.0
        return 1.0 + 3.0 * share if share else 0.0 if likes <= -40 else 0.5 if f.people == HALF else 0.4 + likes / 50 if likes >= 0 else 0.15

    for tier, s in sorted(homes, key=lambda p: (-p[0], p[1].id)):
        for _ in range(slots.get(tier, 1) + (s.kind == "capital" and tier >= TOWN)):
            fits = [(f.key, pull(f, s) / (1 + count[f.key])) for f in FACTIONS]
            fits = [(k, w) for k, w in fits if w > 0]
            if not fits:
                break
            key = rng.choices([k for k, _ in fits], [w for _, w in fits])[0]
            here.setdefault(s.id, []).append(key)
            count[key] += 1
    for f in FACTIONS:                                    # those nobody has drawn
        if not count[f.key]:
            best = max(homes, key=lambda p: (pull(f, p[1]), -len(here.get(p[1].id, ())), p[0], -p[1].id), default=None)
            if best is not None and pull(f, best[1]) > 0:
                here.setdefault(best[1].id, []).append(f.key)
                count[f.key] += 1
    world._halls = {k: tuple(v) for k, v in here.items()}
    return world._halls


class Reputation:
    """The standings of one party."""

    def __init__(self, world, clock: GameClock | None = None, guards=None, members=lambda: (), rules: ReputationRules = REPUTATION_RULES):
        self.world, self.clock, self.guards, self.members, self.rules = world, clock or GameClock(), guards, members, rules
        self.peoples: dict[str, float] = {}               # deeds, by people ...
        self.factions: dict[str, float] = {}              # ... by faction ...
        self.quarters: dict[int, float] = {}              # ... and in the half people quarter of a settlement
        self.joined: dict[str, str] = {}                  # kind of faction -> the one the party belongs to
        self.worked: dict[str, int] = {}                  # faction -> pieces of work done
        self.wages: dict[str, int] = {}                   # faction -> week for which the wage has been earned and not paid
        self.last_wage: dict[str, int] = {}               # faction -> week of the last wage
        self._there = {people_of(s.race) for s in getattr(world, "sites", ()) if s.race and settlement_tier(s)} | {HALF, "human", "dwarf", "elf", "yao"}
        self.seen = self.clock.minutes
        self._news: list[str] = []
        self._moved: dict[str, float] | None = None       # while a deed is worked out: name -> change
        for keeper in filter(None, (guards, getattr(guards, "keeps", None))):
            keeper.regard, keeper.heard = self.regard_in, self._heard

    # ---------------------------------------------------------- standings ----
    def born(self, people: str, fair: bool = False) -> float:
        """What a people thinks of the party for its birth alone. ``fair``: in a town that treats half people better than most."""
        who = [people_of(m.race) for m in self.members() if not getattr(m, "is_beast", False)]
        if not who:
            return 0.0
        return sum(BLOOD.get((people, w), 10 if w == people else 0) * (self.rules.fair if fair and w == HALF else 1) for w in who) / len(who)

    def blood(self, people: str, fair: bool = False) -> float:
        """The same after what the envoys of a faction have done about it, see ``perk`` "trust"."""
        likes = self.born(people, fair)
        return likes * (1 - self.rules.trust * self.perk_rank("trust")) if likes < 0 else likes

    def people(self, people: str) -> float:
        self._fade()
        return _bound(self.blood(people) + self.peoples.get(people, 0.0))

    def regard_in(self, site: int) -> float:
        """What the people of a settlement brings to its standing."""
        s = self.world.sites[site]
        if not s.race:
            return 0.0
        self._fade()
        people = people_of(s.race)
        return _bound(self.blood(people, s.quarter == "fair" and people != HALF) + self.peoples.get(people, 0.0))

    def town(self, site: int) -> float:
        return self.guards.standing(site) if self.guards is not None else _bound(self.regard_in(site))

    def quarter(self, site: int) -> float:
        """The standing in the half people quarter of a settlement."""
        self._fade()
        return _bound(self.people(HALF) + self.quarters.get(site, 0.0))

    def faction(self, key: str) -> float:
        self._fade()
        return _bound(self.people(FACTION_BY_KEY[key].people) + self.factions.get(key, 0.0))

    def in_quarter(self, service) -> bool:
        """Whether an inn, a shop or a temple belongs to half people in a town of others."""
        site = getattr(service, "settlement", None)
        return isinstance(site, int) and people_of(getattr(service, "race", "") or "") == HALF != people_of(self.world.sites[site].race)

    def with_service(self, service) -> float:
        """The standing with whoever runs an inn, a shop, a temple or a school."""
        return self.quarter(service.settlement) if self.in_quarter(service) else self.town(service.settlement)

    # -------------------------------------------------------- what it does ----
    def refusal(self, service) -> str | None:
        """Why this service is closed to the party, or None."""
        if not self.in_quarter(service):
            return self.guards.refusal(service.settlement)
        return f"The half people of {self.world.sites[service.settlement].name} want nothing to do with the party. Work for them may mend that." \
            if self.quarter(service.settlement) <= self.rules.closed else None

    def admit(self, service) -> None:
        """Raises ``ShopError`` if the party gets nothing here."""
        why = self.refusal(service)
        if why is not None:
            raise ShopError(why)

    def factors(self, standing: float) -> tuple[float, float]:
        """(factor on prices, factor on what shops pay) that a standing makes, without benefits."""
        r = self.rules
        return (1 - standing * (r.dearer if standing < 0 else r.cheaper), 1 + standing * (r.pays_less if standing < 0 else r.pays_more))

    def terms(self, service) -> tuple[float, float]:
        """(factor on prices, factor on what it pays) for the party at an inn, a shop, a temple or a school."""
        r = self.rules
        buy, sell = self.factors(self.with_service(service))
        kind = getattr(service, "kind", None) or type(service).__name__.lower()
        buy *= 1 - r.perk * self.perk_rank(kind)
        sell *= 1 + r.perk * self.perk_rank("sell")
        return max(r.cheapest, buy), min(r.pays_most, sell)

    def toll(self) -> float:
        """Factor on the tolls of array stones."""
        return 1 - self.rules.perk * self.perk_rank("stone")

    def bounty(self, q) -> int:
        """Gold a member gets on top for a quest of this kind, from its own faction."""
        ranks = sum(self.rank(k) for k in self.joined.values() if FACTION_BY_KEY[k].perk == "bounty" and q.kind in FACTION_BY_KEY[k].work)
        return round(q.gold * self.rules.perk * ranks)

    # ------------------------------------------------------------- deeds ----
    def _heard(self, site: int, by: float) -> None:
        """``Guards`` or ``Strongholds`` have changed a standing: its people hears of it."""
        with _Deed(self):
            self._note(self.world.sites[site].name, by)
            race = self.world.sites[site].race
            if race:
                self._tell_people(people_of(race), by * self.rules.told)

    def _tell_people(self, people: str, by: float) -> None:
        before = self.peoples.get(people, 0.0)
        self.peoples[people] = _bound(before + by)
        self._note(name_of(people), self.peoples[people] - before)
        for (a, other), share in ECHO.items():
            if a == people and other in self._there:
                self._aside(self.peoples, other, by * share, name_of(other))

    def _aside(self, book: dict, key: str, by: float, name: str) -> None:
        before, most = book.get(key, 0.0), self.rules.aside_most
        after = max(before + by, min(before, -most)) if by < 0 else min(before + by, max(before, most))
        book[key] = after
        self._note(name, after - before)

    def change_people(self, people: str, by: float) -> None:
        with _Deed(self):
            self._fade()
            self._tell_people(people, by)

    def change_faction(self, key: str, by: float) -> None:
        """The party has pleased or angered a faction; its people and its rival hear of it."""
        f = FACTION_BY_KEY[key]
        with _Deed(self):
            self._fade()
            before = self.factions.get(key, 0.0)
            self.factions[key] = _bound(before + by)
            self._note(f.name, self.factions[key] - before)
            if f.rival:
                self._aside(self.factions, f.rival, by * self.rules.rival, FACTION_BY_KEY[f.rival].name)
            self._tell_people(f.people, by * self.rules.told)
        self._expel()

    def change_quarter(self, site: int, by: float) -> None:
        with _Deed(self):
            self._fade()
            before = self.quarters.get(site, 0.0)
            self.quarters[site] = _bound(before + by)
            self._note(f"Half people of {self.world.sites[site].name}", self.quarters[site] - before)
            self._tell_people(HALF, by * self.rules.told)

    def paid(self, q) -> None:
        """A quest has been done and paid."""
        with _Deed(self):
            if q.faction in FACTION_BY_KEY:
                self.worked[q.faction] = self.worked.get(q.faction, 0) + 1
                self.wages[q.faction] = self.week
                self.change_faction(q.faction, self.rules.task)
                if self.guards.full(q.giver):
                    self.guards.change(q.giver, self.rules.task_town)
            elif people_of(q.data.get("people", "")) == HALF:
                self.change_quarter(q.payer, self.guards.rules.helped)
            else:
                self.guards.helped(q.payer)

    def lost(self, q) -> None:
        """Work for a faction was given up or came too late."""
        if q.faction in FACTION_BY_KEY:
            self.change_faction(q.faction, self.rules.failed)

    # -------------------------------------------------------- membership ----
    @property
    def week(self) -> int:
        return int(self.clock.minutes) // _WEEK

    def level(self) -> float:
        alive = [m.level for m in self.members() if m.alive]
        return sum(alive) / len(alive) if alive else 1.0

    def rank(self, key: str) -> int:
        """1 .. 4 for a member, 0 for everybody else. It follows standing and level, up and down."""
        if key not in self.joined.values():
            return 0
        # what blood and people think of the party must not count through "trust" here: that would ask for this very rank
        standing, level = self._plain(key), self.level()
        return 1 + sum(standing >= s and level >= lv for s, lv in self.rules.ranks[1:])

    def _plain(self, key: str) -> float:
        """The standing with a faction without the "trust" of a membership."""
        f = FACTION_BY_KEY[key]
        return _bound(_bound(self.born(f.people) + self.peoples.get(f.people, 0.0)) + self.factions.get(key, 0.0))

    def perk_rank(self, perk: str) -> int:
        """The rank in a joined faction that gives this benefit, else 0."""
        return sum(self.rank(k) for k in self.joined.values() if FACTION_BY_KEY[k].perk == perk)

    def title(self, key: str) -> str:
        n = self.rank(key)
        return RANKS[FACTION_BY_KEY[key].kind][n - 1] if n else ""

    def obstacle(self, key: str) -> str | None:
        """Why the party cannot join a faction now, or None."""
        f = FACTION_BY_KEY[key]
        if key in self.joined.values():
            return "The party is a member."
        if f.kind in self.joined:
            return f"The party already belongs to {FACTION_BY_KEY[self.joined[f.kind]].called}."
        if self._plain(key) < self.rules.join:
            return f"It takes a standing of {self.rules.join} to join. Work for the hall raises it."
        return None

    def join(self, key: str) -> None:
        """Raises ``ShopError`` if the faction does not take the party."""
        why = self.obstacle(key)
        if why is not None:
            raise ShopError(why)
        f = FACTION_BY_KEY[key]
        self.joined[f.kind] = key
        self._news.append(f"The party joins {f.called}. Its rank is {self.title(key)}.")
        if f.rival:
            with _Deed(self):
                self._aside(self.factions, f.rival, self.rules.joined_rival, FACTION_BY_KEY[f.rival].name)
            self._expel()

    def leave(self, key: str) -> None:
        f = FACTION_BY_KEY[key]
        if self.joined.get(f.kind) == key:
            del self.joined[f.kind]
            self._news.append(f"The party leaves {f.called}.")
            self.change_faction(key, self.rules.left)

    def _expel(self) -> None:
        for kind, key in list(self.joined.items()):
            if self._plain(key) < 0:
                del self.joined[kind]
                self._news.append(f"{FACTION_BY_KEY[key].name} casts the party out.")

    def wage(self, key: str) -> int:
        """Gold that waits for a member at a hall of its faction: one wage a week, if it has worked since the last."""
        due = self.rank(key) and key in self.wages and self.last_wage.get(key, -1) < self.week
        return round(self.rules.wage * self.rank(key) * self.level()) if due else 0

    def take_wage(self, key: str) -> int:
        gold = self.wage(key)
        if not gold:
            raise ShopError("No wage waits here. It is paid once a week to members who have done some work.")
        hand_gold(self.members(), gold)
        self.last_wage[key] = self.week
        del self.wages[key]
        self._news.append(f"{FACTION_BY_KEY[key].name} pays the party a wage of {gold} gold.")
        return gold

    def benefit(self, key: str, rank: int | None = None) -> str:
        """What a rank gives, in words. Without a rank: that of the party, or of the first rank for others."""
        f = FACTION_BY_KEY[key]
        n = rank or self.rank(key) or 1
        share = f"{round(self.rules.perk * n * 100)} %"
        cheaper = {"inn": "inns", "temple": "temples", "school": "lessons", "general": "general stores", "weapons": "weaponsmiths",
                   "armor": "armourers", "alchemist": "alchemists", "magic": "talisman pavilions"}
        if f.perk in cheaper:
            return f"{cheaper[f.perk]} are {share} cheaper"
        return {"sell": f"shops pay {share} more", "stone": f"tolls at array stones are {share} lower",
                "bounty": f"{share} more gold for {' and '.join(_WORK[w] for w in f.work)}, whoever pays",
                "trust": f"bad blood counts {round(self.rules.trust * n * 100)} % less everywhere"}[f.perk]

    # ------------------------------------------------------------ reports ----
    def known_peoples(self) -> list[str]:
        """The peoples worth a line: those who have towns in this world or have an opinion."""
        return [p for p in PEOPLES if p in self._there] + sorted(p for p in self._there - set(PEOPLES) if self.peoples.get(p))

    def halls_of(self, key: str) -> list:
        """The settlements where a faction keeps a hall."""
        return [self.world.sites[i] for i, keys in halls(self.world).items() if key in keys]

    def news(self) -> list[str]:
        out, self._news = self._news, []
        return out

    def _note(self, name: str, by: float) -> None:
        if self._moved is not None:
            self._moved[name] = self._moved.get(name, 0.0) + by

    # --------------------------------------------------------------- time ----
    def _fade(self) -> None:
        now = self.clock.minutes
        if now <= self.seen:
            return
        days, self.seen = (now - self.seen) / MINUTES_PER_DAY, now
        for book, rate in ((self.peoples, self.rules.fades), (self.factions, self.rules.fades), (self.quarters, self.rules.quarter_fades)):
            for k, v in book.items():
                if v < 0:
                    book[k] = min(0.0, v + days * rate)

    # --------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        self._fade()
        return {"peoples": self.peoples, "factions": self.factions, "quarters": {str(k): v for k, v in self.quarters.items()},
                "joined": self.joined, "worked": self.worked, "wages": self.wages, "last_wage": self.last_wage, "seen": self.seen}

    def load(self, data: dict) -> None:
        """From ``to_dict``; an empty one is a save from before there was any of this."""
        self.peoples = dict(data.get("peoples", {}))
        self.factions = {k: v for k, v in data.get("factions", {}).items() if k in FACTION_BY_KEY}
        self.quarters = {int(k): v for k, v in data.get("quarters", {}).items()}
        self.joined = {k: v for k, v in data.get("joined", {}).items() if v in FACTION_BY_KEY}
        self.worked, self.wages, self.last_wage = (dict(data.get(k, {})) for k in ("worked", "wages", "last_wage"))
        self.seen = data.get("seen", self.clock.minutes)


_WORK = {"hunt": "hunts", "cull": "thinning out monsters", "letter": "letters", "relic": "lost relics", "clear": "clearing dungeons", "fetch": "monster parts",
         "ore": "ore", "plants": "plants"}


class _Deed:
    """Collects all the changes one deed makes and tells them in one line. Deeds within deeds join the outer one."""

    def __init__(self, rep: Reputation):
        self.rep, self.outer = rep, rep._moved is None

    def __enter__(self):
        if self.outer:
            self.rep._moved = {}

    def __exit__(self, *_):
        if self.outer:
            moved, self.rep._moved = self.rep._moved, None
            shown = [f"{name} {by:+.0f}" for name, by in moved.items() if abs(by) >= 0.5]
            if shown:
                self.rep._news.append(f"Reputation: {', '.join(shown)}.")


def _bound(v: float) -> float:
    return clamp(v, -100.0, 100.0)
