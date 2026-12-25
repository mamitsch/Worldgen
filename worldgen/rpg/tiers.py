"""Skill tiers: practice fills a tier, level-up points open the next.

A skill is a number from 0 to 100. The tier a character has opened in it caps that number. Once the
skill is full and the character experienced enough, ``Character.open_tier`` buys the next tier.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tier:
    key: str
    name: str
    cap: int                # the skill cannot rise above this
    price: int              # level-up points to open the tier
    level: int              # lowest character level (the highest ever reached counts)


TIERS: tuple[Tier, ...] = (
    Tier("basic", "Basic", 25, 0, 1),
    Tier("expert", "Expert", 50, 5, 3),
    Tier("master", "Master", 75, 10, 6),
    Tier("grandmaster", "Grandmaster", 100, 20, 12),
)
BASIC, EXPERT, MASTER, GRANDMASTER = range(4)


def tier_for(value: int) -> int:
    """The lowest tier that allows a skill of this value."""
    return next((i for i, t in enumerate(TIERS) if value <= t.cap), len(TIERS) - 1)
