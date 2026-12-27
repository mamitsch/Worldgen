"""Death and defeat: temples that raise the dead, and the way home after a lost fight.

Towns and cities have a temple that calls a fallen character back for a fee that
grows with the character's level. A party that cannot pay gets one of its dead back
for whatever it has, every few days. When the whole party falls, it wakes in the last
settlement it visited, with half of its gold gone; who was dead before that fight
stays dead. That is never a dead end: the healers patch everybody up to half their
hit points, and the stables of every inn are free. As in Wizardry, each return from death costs a point of Vitality.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..rpg import rules as R
from .clock import MINUTES_PER_DAY
from .shops import Receipt, ShopError, pay, shares_text, total_gold

_BATTLE_ONLY = ("armormelt",)


@dataclass(frozen=True)
class TempleRules:
    """Every tunable number of death and defeat."""
    novice_per_level: int = 40          # gold per character level up to ``novice_level``, about five fights' income ...
    novice_level: int = 5
    raise_per_level: int = 100          # ... and this much for every level above it
    charity_days: int = 3               # a party that cannot pay is helped for all it has, this often
    raised_hp: float = 0.5              # share of max hit points after being raised
    defeat_gold: float = 0.5            # share of its gold a beaten party loses
    defeat_hp: float = 0.5              # share of max hit points everybody wakes with
    defeat_hours: int = 8               # until the party comes to
    grace_hours: int = 24               # no camp is ambushed for this long after a defeat


TEMPLE_RULES = TempleRules()


def _members(party) -> list:
    return list(party.members if hasattr(party, "members") else party)


def _share_hp(ch, share: float) -> int:
    return max(1, int(ch.max_hp * share + 0.5))


@dataclass
class Temple:
    id: str
    name: str
    tier: int = 2
    keeper: str = ""
    race: str = ""
    settlement: object = None
    position: tuple | None = None          # global voxel position of its building
    clock: object = None                   # GameClock; remembers when the priests last worked for alms
    rules: TempleRules = TEMPLE_RULES
    terms_for: object = None               # function(temple) -> (factor on prices, ...), see ``reputation``

    def price(self, ch) -> int:
        """Gold to raise a character."""
        level, r = max(1, ch.level), self.rules
        above = max(0, level - r.novice_level)
        full = (level - above) * r.novice_per_level + above * r.raise_per_level
        return full if self.terms_for is None else math.ceil(full * self.terms_for(self)[0] - 1e-9)

    def charity_wait(self) -> int:
        """Minutes until the priests raise somebody for less than the price again; 0 = now."""
        return max(0, self.clock.alms_after - self.clock.minutes) if self.clock is not None else 0

    @property
    def terms(self) -> str:
        """The prices in one sentence, for a user interface."""
        r = self.rules
        return (f"The priests raise the dead for {r.novice_per_level} gold a level up to level {r.novice_level} "
                f"and {r.raise_per_level} more for each level above. Every {r.charity_days} days they help a party that cannot pay "
                f"for whatever it has.")

    def listing(self, party) -> list[dict]:
        """The fallen of the party; ``affordable`` counts the gold of the whole party.

        ``charity``: the party cannot pay ``full_price``, but the priests would take ``price``, all it has."""
        gold, helps = total_gold(party), self.charity_wait() == 0
        rows = []
        for i, m in enumerate(_members(party)):
            if not m.alive:
                full = self.price(m)
                alms = full > gold and helps
                rows.append({"index": i, "name": m.name, "level": m.level, "price": gold if alms else full,
                             "full_price": full, "affordable": alms or full <= gold, "charity": alms})
        return rows

    def raise_dead(self, party, ch) -> Receipt:
        """Call a fallen character back to life. It always succeeds.

        A party that cannot pay gives all it has, once every ``charity_days``; in between ``ShopError`` is raised."""
        if ch.alive:
            raise ShopError(f"{ch.name} is alive and needs no raising.")
        cost, have = self.price(ch), total_gold(party)
        alms = cost > have
        if alms:
            wait = self.charity_wait()
            if wait:
                days = -(-wait // MINUTES_PER_DAY)
                raise ShopError(f"Raising {ch.name} costs {cost} gold; the party has {have}. The priests will help "
                                f"for less again in {days} day{'s' if days != 1 else ''}.")
            cost = have
            if self.clock is not None:
                self.clock.alms_after = self.clock.minutes + self.rules.charity_days * MINUTES_PER_DAY
        shares = pay(party, cost)
        ch.revive(_share_hp(ch, self.rules.raised_hp))
        return Receipt("service", "raise_dead", "Raise Dead", 1, cost, ch.name,
                       (f"The priests of {self.name} take pity and call {ch.name} back to life for "
                        f"{f'the last {cost} gold' if cost else 'nothing'}." if alms else
                        f"The priests of {self.name} call {ch.name} back to life for {cost} gold"
                        f"{shares_text(shares, None)}."), shares)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "tier": self.tier, "keeper": self.keeper, "race": self.race,
                "settlement": self.settlement, "position": self.position}


@dataclass
class Defeat:
    """Where and how a beaten party wakes."""
    services: object | None                # ``Services`` of the settlement, None in a world without one
    tile: tuple[int, int] | None           # its world tile
    gold_lost: int
    raised: list = field(default_factory=list)     # names of those who died in the lost fight
    still_dead: list = field(default_factory=list)     # names of those who were dead before; only a temple helps
    hours: int = 0
    log: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"settlement": getattr(self.services, "settlement", None), "tile": self.tile,
                "gold_lost": self.gold_lost, "raised": list(self.raised), "still_dead": list(self.still_dead), "hours": self.hours, "log": list(self.log)}


def defeat(party, book, tile: tuple[int, int] | None = None, rules: TempleRules = TEMPLE_RULES) -> Defeat:
    """The whole party has fallen: it wakes in the last settlement it visited, for half its gold.

    ``book`` is the game's ``ServiceBook`` (it knows the last visit and holds the clock), ``tile`` the
    world tile of the battle, used to find the nearest settlement if the party never visited one.
    Members who were dead when the fight began (``long_dead``, set by ``Encounter``) stay dead.
    The caller moves the party to ``result.tile``.
    """
    site = book.refuge(tile)
    services = book.at(site) if site is not None else None
    lost, raised, still_dead = 0, [], []
    members = _members(party)
    gone = [m for m in members if not m.alive and getattr(m, "long_dead", False)]
    if len(gone) == len(members):
        gone = []                                # nobody else left to carry on
    for m in members:
        part = int(m.gold * rules.defeat_gold)
        m.gold -= part
        lost += part
        if m in gone:
            still_dead.append(m.name)
            continue
        if not m.alive:
            raised.append(m.name)
            m.revive(1)
        for cond in R.AILMENTS + _BATTLE_ONLY:
            m.conditions.pop(cond, None)
        m.hp = max(m.hp, _share_hp(m, rules.defeat_hp))
        m.stamina = max(m.stamina, m.max_stamina // 2)
    book.clock.advance_hours(rules.defeat_hours)
    book.clock.keep_quiet(rules.grace_hours)
    if services is not None:
        book.visit(site)
        where = services.temple.name if services.temple else f"the healer's house of {services.name}"
        log = [f"Travellers carry the fallen to {services.name}. The party wakes in {where}."]
    else:
        log = ["Hours later the party comes to where it fell."]
    if lost:
        log.append(f"Half of its gold is gone ({lost}).")
    if still_dead:
        log.append(f"{', '.join(still_dead)} had fallen before and still need{'s' if len(still_dead) == 1 else ''} a temple.")
    return Defeat(services, (site.x, site.y) if site is not None else None, lost, raised, still_dead,
                  rules.defeat_hours, log)
