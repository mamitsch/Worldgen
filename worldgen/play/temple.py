"""Death and defeat: temples that raise the dead, and the way home after a lost fight.

Towns and cities have a temple that calls a fallen character back for a fee that
grows with the character's level. When the whole party falls, it wakes in the last
settlement it visited, with half of its gold gone. That is never a dead end: the
healers patch everybody up to half their hit points, and the stables of every inn
are free. As in Wizardry, each return from death costs a point of Vitality.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..rpg import rules as R
from .shops import Receipt, ShopError, pay, shares_text, total_gold

_BATTLE_ONLY = ("armormelt",)


@dataclass(frozen=True)
class TempleRules:
    """Every tunable number of death and defeat."""
    raise_per_level: int = 100          # gold per character level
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
    rules: TempleRules = TEMPLE_RULES

    def price(self, ch) -> int:
        """Gold to raise a character."""
        return self.rules.raise_per_level * max(1, ch.level)

    def listing(self, party) -> list[dict]:
        """The fallen of the party; ``affordable`` counts the gold of the whole party."""
        gold = total_gold(party)
        return [{"index": i, "name": m.name, "level": m.level, "price": self.price(m),
                 "affordable": self.price(m) <= gold}
                for i, m in enumerate(_members(party)) if not m.alive]

    def raise_dead(self, party, ch) -> Receipt:
        """Call a fallen character back to life. It always succeeds. Raises ``ShopError`` if it cannot be paid."""
        if ch.alive:
            raise ShopError(f"{ch.name} is alive and needs no raising.")
        cost, have = self.price(ch), total_gold(party)
        if cost > have:
            raise ShopError(f"Raising {ch.name} costs {cost} gold; the party has {have}.")
        shares = pay(party, cost)
        ch.revive(_share_hp(ch, self.rules.raised_hp))
        return Receipt("service", "raise_dead", "Raise Dead", 1, cost, ch.name,
                       f"The priests of {self.name} call {ch.name} back to life for {cost} gold"
                       f"{shares_text(shares, None)}.", shares)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "tier": self.tier, "keeper": self.keeper, "race": self.race,
                "settlement": self.settlement, "position": self.position}


@dataclass
class Defeat:
    """Where and how a beaten party wakes."""
    services: object | None                # ``Services`` of the settlement, None in a world without one
    tile: tuple[int, int] | None           # its world tile
    gold_lost: int
    raised: list = field(default_factory=list)     # names of those who had died
    hours: int = 0
    log: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"settlement": getattr(self.services, "settlement", None), "tile": self.tile,
                "gold_lost": self.gold_lost, "raised": list(self.raised), "hours": self.hours, "log": list(self.log)}


def defeat(party, book, tile: tuple[int, int] | None = None, rules: TempleRules = TEMPLE_RULES) -> Defeat:
    """The whole party has fallen: it wakes in the last settlement it visited, for half its gold.

    ``book`` is the game's ``ServiceBook`` (it knows the last visit and holds the clock), ``tile`` the
    world tile of the battle, used to find the nearest settlement if the party never visited one.
    The caller moves the party to ``result.tile``.
    """
    site = book.refuge(tile)
    services = book.at(site) if site is not None else None
    lost, raised = 0, []
    for m in _members(party):
        part = int(m.gold * rules.defeat_gold)
        m.gold -= part
        lost += part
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
    return Defeat(services, (site.x, site.y) if site is not None else None, lost, raised, rules.defeat_hours, log)
