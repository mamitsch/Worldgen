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
    trainer: bool = False   # only a master can open it, see ``worldgen.play.trainers``
    insight: bool = False   # only for skills of the character's path, after a trial, see ``dungeon.trials``


TIERS: tuple[Tier, ...] = (
    Tier("basic", "Basic", 25, 0, 1),
    Tier("expert", "Expert", 50, 5, 3),
    Tier("master", "Master", 75, 10, 6),
    Tier("grandmaster", "Grandmaster", 100, 20, 12, True),
    Tier("legendary", "Legendary", 100, 30, 20, insight=True),
    Tier("divine", "Divine", 100, 40, 30, insight=True),
)
BASIC, EXPERT, MASTER, GRANDMASTER, LEGENDARY, DIVINE = range(6)


# Shadow Arts ladder: what a tier lets a hider do. A class can start further up (``STEALTH_START``),
# but only the tiers themselves lead beyond hiding in combat.
IN_DARKNESS, BEFORE_COMBAT, IN_COMBAT, HIDE_AND_STRIKE = range(4)
STEALTH_START = {"ninja": 2, "thief": 1}


def tier_for(value: int) -> int:
    """The lowest tier that allows a skill of this value."""
    return next((i for i, t in enumerate(TIERS) if value <= t.cap), len(TIERS) - 1)
