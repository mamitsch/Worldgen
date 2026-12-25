"""Versions of a skill: at Master a character picks one of two, and the other stays closed.

The numbers are read where they apply: ``combat`` for weapons, hiding and killing blows, ``magic.cast``
for the spellbooks. Skills without an entry here stay linear.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Branch:
    key: str
    name: str
    skill: str
    text: str
    mods: dict = field(default_factory=dict)


_B = Branch
BRANCHES: tuple[Branch, ...] = (
    _B("duelist", "Duelist", "sword", "once a round, strikes back at a foe whose blow misses"),
    _B("cleaver", "Cleaver", "sword", "a blow that fells a foe carries on into another"),
    _B("assassin", "Assassin", "ninjutsu", "the strike out of hiding does triple damage instead of double"),
    _B("ghost", "Ghost", "ninjutsu", "hides an ally as well, and the party escapes more easily"),
    _B("headsman", "Headsman", "kirijutsu", "killing blows come more often against badly hurt foes"),
    _B("nerve_strike", "Nerve Strike", "kirijutsu", "a killing blow that just fails may paralyse the foe"),
    _B("blast", "Blast", "thaumaturgy", "damage to a group spreads to the next group at half strength", {"splash": 0.5}),
    _B("lance", "Lance", "thaumaturgy", "damage to a single foe is a third stronger and hard to resist",
       {"single": 1.33, "pierce": 0.5}),
    _B("mercy", "Mercy", "theology", "healing is half again as strong", {"heal": 1.5}),
    _B("wrath", "Wrath", "theology", "damage is a quarter stronger, deadly prayers are harder to resist",
       {"damage": 1.25, "kill": 10}),
    _B("lingering", "Lingering", "alchemy", "clouds last two rounds longer", {"cloud": 2}),
    _B("caustic", "Caustic", "alchemy", "damage is a fifth stronger and leaves its harm more often",
       {"damage": 1.2, "chance": 20}),
    _B("dominion", "Dominion", "theosophy", "harmful conditions are harder to resist and last a round longer",
       {"condition": 15, "turns": 1}),
    _B("mindblade", "Mindblade", "theosophy", "damage is a quarter stronger and hard to resist",
       {"damage": 1.25, "pierce": 0.5}),
)
BRANCH_BY_KEY = {b.key: b for b in BRANCHES}


def branches_of(skill: str) -> tuple[Branch, ...]:
    return tuple(b for b in BRANCHES if b.skill == skill)
