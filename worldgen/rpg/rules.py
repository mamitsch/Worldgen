"""Shared vocabulary of the rules: attributes, realms, conditions, ranges, dice.

All tunable numbers of the system live in ``Rules`` so that balance can be
changed in one place (or per game server) without touching the logic.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

ATTRIBUTES = ("str", "int", "pie", "vit", "dex", "spd", "per", "kar")
ATTRIBUTE_NAMES = {
    "str": "Strength", "int": "Intelligence", "pie": "Piety", "vit": "Vitality",
    "dex": "Dexterity", "spd": "Speed", "per": "Personality", "kar": "Karma",
}
REALMS = ("fire", "water", "air", "earth", "mental", "divine")

# conditions (Wizardry VI/VII set plus the buffs the engine tracks the same way)
ASLEEP, PARALYZED, POISONED, STONED, INSANE = "asleep", "paralyzed", "poisoned", "stoned", "insane"
BLINDED, NAUSEATED, IRRITATED, AFRAID, DISEASED = "blinded", "nauseated", "irritated", "afraid", "diseased"
SILENCED, SLOWED, HASTED, HIDDEN, DEAD = "silenced", "slowed", "hasted", "hidden", "dead"
BLESSED, WEAKENED, CHARMED, BLINKING, DEFENDING = "blessed", "weakened", "charmed", "blinking", "defending"
EMPOWERED, ENCHANTED = "empowered", "enchanted"   # Superman, Enchanted Blade
AILMENTS = (ASLEEP, PARALYZED, POISONED, STONED, INSANE, BLINDED, NAUSEATED, IRRITATED, AFRAID,
            DISEASED, SILENCED, SLOWED, WEAKENED, CHARMED)
HELPLESS = (ASLEEP, PARALYZED, STONED)            # cannot act, is hit automatically
LESSER_CONDITIONS = (ASLEEP, BLINDED, NAUSEATED, IRRITATED, AFRAID, SILENCED, SLOWED, WEAKENED)
PERMANENT = -1                                     # duration of a condition that needs a cure

SHORT, EXTENDED, LONG = 0, 1, 2
RANGE_BY_NAME = {"short": SHORT, "extended": EXTENDED, "long": LONG}
RANGE_NAMES = ("short", "extended", "long")

# attack modes: (to-hit modifier in percent, damage modifier)
ATTACK_MODES = {
    "swing": (0, 0), "thrust": (5, -1), "bash": (-5, 2), "melee": (-10, 0), "throw": (0, 0),
    "shoot": (0, 0), "punch": (0, 0), "kick": (-10, 3), "lash": (0, 0),
    "bite": (0, 0), "claw": (5, 0), "sting": (5, -1), "breath": (0, 0), "touch": (10, 0), "gaze": (0, 0),
}

_DICE = re.compile(r"^\s*(?:(\d+)\s*d\s*(\d+))?\s*([+-]\s*\d+)?\s*$|^\s*(\d+)\s*$")


@dataclass(frozen=True)
class Dice:
    """``n`` dice of ``sides`` plus ``bonus``, written "2d6+1"."""
    n: int = 0
    sides: int = 0
    bonus: int = 0

    @staticmethod
    def parse(text: "str | int | Dice") -> "Dice":
        if isinstance(text, Dice):
            return text
        if isinstance(text, int):
            return Dice(0, 0, text)
        m = _DICE.match(text)
        if not m:
            raise ValueError(f"not a dice expression: {text!r}")
        if m.group(4):
            return Dice(0, 0, int(m.group(4)))
        return Dice(int(m.group(1) or 0), int(m.group(2) or 0), int((m.group(3) or "0").replace(" ", "")))

    def roll(self, rng: random.Random, times: int = 1) -> int:
        return sum(rng.randint(1, self.sides) for _ in range(self.n * times)) + self.bonus * times

    @property
    def minimum(self) -> int:
        return self.n + self.bonus

    @property
    def maximum(self) -> int:
        return self.n * self.sides + self.bonus

    @property
    def mean(self) -> float:
        return self.n * (self.sides + 1) / 2 + self.bonus

    def __str__(self) -> str:
        core = f"{self.n}d{self.sides}" if self.n else ""
        if self.bonus or not core:
            core += (f"{self.bonus:+d}" if core else str(self.bonus))
        return core


def roll(text, rng: random.Random, times: int = 1) -> int:
    return Dice.parse(text).roll(rng, times)


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


@dataclass(frozen=True)
class Rules:
    """Every tunable number. ``DEFAULT_RULES`` is the standard game."""
    attribute_cap: int = 18
    skill_cap: int = 100
    max_level: int = 50
    party_size: int = 6
    front_row: int = 3                      # party slots 0..2 fight in the front row
    monster_row: int = 1                    # monster groups per row: group 0 is the front
    # spell power level n needs this much skill in the spellbook (Wizardry VII)
    power_thresholds: tuple[int, ...] = (0, 18, 36, 54, 72, 90, 98)
    # to-hit
    base_to_hit: int = 45
    to_hit_per_level: float = 2.5
    to_hit_level_cap: int = 20              # base hit chance stops growing here
    to_hit_per_ac: float = 2.5              # each point of armour class below 10
    to_hit_min: int = 5
    to_hit_max: int = 97
    helpless_damage: int = 2                # damage multiplier against sleeping/paralysed targets
    backstab_damage: int = 2                # first strike out of hiding
    # attacks and swings
    max_attacks: int = 4
    max_swings: int = 3
    # stamina
    swing_stamina: int = 1
    cast_stamina: int = 2
    # experience: needed XP doubles up to this level, then grows linearly
    xp_double_until: int = 11
    valkyrie_female_only: bool = True       # Wizardry rule; switch off for a modern server
    # conditions
    poison_tick: str = "1d3"
    wake_chance: int = 25
    flee_base: int = 45
    skill_gain_divisor: int = 6             # chance to learn from use = (100 - skill) / divisor


DEFAULT_RULES = Rules()
