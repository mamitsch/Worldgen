"""Supplies: what a night outside an inn costs.

One portion of supplies (food, firewood, salve) keeps one living member of the
party through one full rest. Portions are ordinary items of the kind "supply" in
the packs, bought in every general store, and heavy enough that a party carries
only so many nights. ``rest.sleep`` uses them up; a party that has none still
sleeps, but recovers only up to a part of its strength (see ``RestRules``).
"""
from __future__ import annotations

import math

from ..data import flora
from ..rpg import items as catalogue

KIND = "supply"
STAPLE = "supplies"                 # key of the ordinary portion
FORAGE_MINUTES = 30                 # to gather and prepare one portion from edible plants
FOOD = ("food", "berries", "fruit", "nuts", "grain")       # plant products that make a portion
PRICE_CURVE = 200                   # the price rises with the level, and faster once level squared nears this, see ``value``
START_NIGHTS = 2                    # what a new party sets out with


def _members(party) -> list:
    return list(party.members if hasattr(party, "members") else party)


def _packed(ch) -> list:
    """(item, count) of the supplies in one pack, heaviest first."""
    rows = [(it, n) for it, n in ch.stacks() if it.kind == KIND] if hasattr(ch, "stacks") else []
    return sorted(rows, key=lambda r: -r[0].weight)


def portions(party) -> int:
    """Portions of supplies in all packs, those of the fallen included."""
    return sum(n for m in _members(party) for _, n in _packed(m))


def nights(party, count: int | None = None) -> float:
    """Full rests that ``count`` portions (default: all in the packs) last for the living."""
    return (portions(party) if count is None else count) / max(1, sum(1 for m in _members(party) if m.alive))


def value(party) -> int:
    """Gold a portion is worth to this party before markup: 2 at level 1, 11 at 5, 30 at 10, 120 at 20, 330 at 30.

    It follows what a fight brings in: seasoned parties eat better and need more salve and lamp oil."""
    members = _members(party)
    level = max(1, round(sum(m.level for m in members) / max(1, len(members))))
    return round(catalogue.item(STAPLE).value * level * (1 + level * level / PRICE_CURVE))


def text(party) -> str:
    """"12 portions, 2 nights" for a user interface."""
    n, last = portions(party), math.floor(nights(party))
    if not n:
        return "none"
    return f"{n} portion{'s' if n != 1 else ''}, {last or 'not a full'} night{'s' if last > 1 else ''}"


def eat(party, count: int) -> int:
    """Use up to ``count`` portions, always from the pack that is the most loaded. Returns how many were there."""
    eaten = 0
    while eaten < count:
        full = [m for m in _members(party) if _packed(m)]
        if not full:
            break
        ch = max(full, key=lambda m: m.load / max(1.0, m.carrying_capacity))
        ch.take(_packed(ch)[0][0], 1)
        eaten += 1
    return eaten


def room(party, it=None) -> int:
    """Portions that still fit into the packs of the living, up to their full carrying capacity."""
    weight = (it or catalogue.item(STAPLE)).weight
    return sum(max(0, int((m.carrying_capacity - m.load) / weight + 1e-9)) for m in _members(party) if m.alive)


def stow(party, it, count: int) -> int:
    """Spread portions over the packs of the living, each to the one with the lightest burden.
    Returns how many fitted."""
    for done in range(count):
        free = [m for m in _members(party) if m.alive and m.load + it.weight <= m.carrying_capacity + 1e-9]
        if not free:
            return done
        min(free, key=lambda m: (m.load + it.weight) / max(1.0, m.carrying_capacity)).give(it)
    return count


def edible(species: str) -> bool:
    """Whether a plant of this species makes a portion."""
    plant = flora.BY_KEY.get(species)
    return plant is not None and any(p in FOOD for p in plant.products)


def forage(party, clock) -> str:
    """Turn an edible plant the party found into a portion of supplies. Takes half an hour; returns a line for the log."""
    if not stow(party, catalogue.item(STAPLE), 1):
        return "There is food here, but the packs are full."
    clock.advance(FORAGE_MINUTES)
    return f"The party gathers food: one more portion of supplies ({text(party)})."


def outfit(party, full_rests: int = START_NIGHTS) -> int:
    """Give a party that sets out supplies for some nights. Returns the portions packed."""
    return stow(party, catalogue.item(STAPLE), full_rests * sum(1 for m in _members(party) if m.alive))
