"""Light: what the party sees by, and how long it lasts.

Three things give light. A *torch* burns down fast and is used up. A *glowstone* never goes out, but is dim. A *magic
lantern* never goes out and shines furthest. On some deep floors of dungeons magic light is smothered
(``Dungeon.smothers``): glowstones and lanterns only glimmer there, while the flame of a torch burns as ever.

``Party.lit`` says whether the light is on, ``Party.lamp`` what it comes from and ``Party.fuel`` how many minutes the
burning torch has left. A party whose ``lamp`` is None (simulations, tests) has a light that is not counted: it shines
like a torch and never ends. ``outfit`` gives a party its first torches and starts the counting.

Torches burn while the party walks a dungeon, or the wilds after dark. By day, in a settlement and in camp they rest.
"""
from __future__ import annotations

from ..rpg import items as catalogue
from ..words import count as counted
from . import supplies

KIND = "light"
TORCH, GLOWSTONE, LANTERN = "torch", "glowstone", "magic_lantern"
TORCH_MINUTES = 60                                          # a step takes one, a search ten
WARN_AT = 5                                                 # minutes before the last torch goes out
REACH = {TORCH: 4, GLOWSTONE: 3, LANTERN: 6}                # tiles seen along a passage of a dungeon
GLIMMER, BLIND = 2, 1                                       # ... by magic light on a smothered floor, and without any
START_TORCHES = 12                                          # what a new party sets out with
BEST = (LANTERN, GLOWSTONE, TORCH)
BEST_SMOTHERED = (TORCH, LANTERN, GLOWSTONE)


def _members(party) -> list:
    return list(party.members if hasattr(party, "members") else party)


def have(party, key: str) -> int:
    """How many of a light the party carries."""
    return sum(m.count(key) for m in _members(party))


def tracked(party) -> bool:
    return getattr(party, "lamp", None) is not None


def reach(party, smothered: bool = False) -> int:
    """Tiles the party's own light shows along a passage; ``BLIND`` without one."""
    if not getattr(party, "lit", True):
        return BLIND
    lamp = getattr(party, "lamp", None) or TORCH
    return GLIMMER if smothered and lamp != TORCH else REACH[lamp]


def faint(party, smothered: bool) -> bool:
    """Is the light on, but smothered?"""
    return reach(party, smothered) == GLIMMER


def kindle(party, key: str | None = None, smothered: bool = False) -> bool:
    """Light something: ``key``, or the best the party has for this place. False, and dark, when there is nothing."""
    if not tracked(party):
        party.lit = True
        return True
    for lamp in (key,) if key else BEST_SMOTHERED if smothered else BEST:
        if (party.fuel > 0 or _take_torch(party)) if lamp == TORCH else have(party, lamp):
            party.lit, party.lamp = True, lamp
            return True
    if key is None:
        party.lit = False
    return False


def _take_torch(party) -> bool:
    bearer = next((m for m in _members(party) if m.count(TORCH)), None)
    if bearer is None:
        return False
    bearer.take(TORCH, 1)
    party.fuel = TORCH_MINUTES
    return True


def burn(party, minutes: int, smothered: bool = False) -> list[str]:
    """Time passes by this light. A torch that burns down is followed by the next, or by what else there is.
    Returns what the player should hear."""
    if not tracked(party) or not party.lit:
        return []
    if party.lamp != TORCH:                                 # sold or lost since
        return [] if have(party, party.lamp) or kindle(party, None, smothered) else ["The party has no light left."]
    before, party.fuel = party.fuel, party.fuel - minutes
    while party.fuel <= 0:
        rest = party.fuel
        if not _take_torch(party):
            party.fuel = 0
            if kindle(party, None, smothered):
                return [f"The last torch burns out. The {catalogue.item(party.lamp).name.lower()} has to do."]
            return ["The last torch burns out. It is dark."]
        party.fuel += rest
        if party.fuel > 0:
            n = have(party, TORCH)
            return [f"A torch burns out, the next one is lit. {counted(n, 'torch') if n else 'None'} left."]
    if before > WARN_AT >= party.fuel and not have(party, TORCH) and not any(have(party, k) for k in (GLOWSTONE, LANTERN)):
        return ["The last torch flickers."]
    return []


def text(party) -> str:
    """"torch, 32 min, 11 more" for a user interface."""
    if not tracked(party):
        return "lit" if party.lit else "out"
    n = have(party, TORCH)
    if party.lit and party.lamp == TORCH:
        return f"torch, {party.fuel} min, {n} more"
    word = catalogue.item(party.lamp).name.lower() if party.lit else "out"
    return f"{word}, {counted(n, 'torch')} packed"


def outfit(party, torches: int = START_TORCHES) -> int:
    """Give a party that sets out its torches and light the first one. Returns how many it carries."""
    packed = supplies.stow(party, catalogue.item(TORCH), torches)
    party.lamp, party.fuel = TORCH, 0
    kindle(party)
    return packed
