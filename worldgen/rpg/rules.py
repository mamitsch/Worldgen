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

# weapon ranges of the Wizardry VII manual: short, extended, thrown, long
SHORT, EXTENDED, THROWN, LONG = 0, 1, 2, 3
RANGE_BY_NAME = {"short": SHORT, "extended": EXTENDED, "thrown": THROWN, "long": LONG}
RANGE_NAMES = ("short", "extended", "thrown", "long")

# Attack modes relative to Swing, from the Wizardry VII manual (p. 60):
# (to hit, to penetrate, damage). One step is five percent on the hit and penetration rolls.
# Melee does double damage; Bash and Kick add the strength bonus a second time.
ATTACK_MODES = {
    "swing": (0, 0, 0), "thrust": (-2, 2, 1), "bash": (0, -1, 0), "melee": (-4, -4, 0), "throw": (-1, 1, 0),
    "punch": (1, -1, 0), "kick": (-2, 0, 2), "lash": (2, -2, 0), "shoot": (0, 2, 0),
    # monster attacks (not in the manual)
    "bite": (0, 0, 0), "claw": (1, -1, 0), "sting": (1, 1, -1), "breath": (0, 0, 0), "touch": (2, 0, 0),
    "gaze": (0, 0, 0),
}
MODE_DOUBLE = frozenset({"melee"})
MODE_STRENGTH = frozenset({"bash", "kick"})
MODE_STEP = 5


def stat_bonus(value: int) -> int:
    """Bonus of a high attribute: +1 at 15 and 16, +2 at 17 and 18. (The sources agree that the
    bonuses begin at 15 or 16 and reach +2 at 18, not on the exact steps.)"""
    return max(0, (value - 13) // 2)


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
    # spells of level n need this much skill in their family (Wizardry VI/VII: in the spellbook)
    spell_level_thresholds: tuple[int, ...] = (0, 18, 36, 54, 72, 90, 98)
    max_power: int = 7
    # to-hit. A character's miss chance starts at 100 and falls by a class die per level up to
    # level 20 (Wizardry VI/VII). How the games turn it into a roll is not known; here every
    # point below 100 is worth ``to_hit_per_miss_point`` percent on top of ``base_to_hit``.
    base_to_hit: int = 45
    to_hit_per_miss_point: float = 0.7
    to_hit_per_level: float = 2.5           # monsters
    to_hit_level_cap: int = 20              # hit chance stops growing here
    to_hit_per_ac: float = 1.5              # each point of the target's armour class below 10
    # to penetrate: the second roll of every swing (formula is this engine's own)
    penetrate_per_ac: float = 1.5
    penetrate_min: int = 35
    armour_full: int = 50                   # points of armour (10 minus armour class) that count in full; beyond, half:
    #                                         no gear makes a target untouchable
    sex_modifiers: bool = False             # Wizardry VI/VII: women -2 strength, +1 personality, +1 karma; off by choice
    to_hit_min: int = 5
    to_hit_max: int = 97
    helpless_damage: int = 2                # damage multiplier against sleeping/paralysed targets
    backstab_damage: int = 2                # first strike out of hiding
    vanish_penalty: int = 30                # to striking and hiding in one move (Shadow Arts Grandmaster)
    # monsters with a keen sense may find a hidden character at the end of a round (percent)
    notice_base: int = 20
    notice_boss: int = 20
    notice_per_level: int = 3               # for each level the monster is above the hider
    # attacks and swings
    max_attacks: int = 2                    # primary attacks; the manual allows two more with a second weapon
    max_secondary: int = 2
    max_swings: int = 3
    # hit points
    starting_hp_bonus: int = 6              # once, at creation: keeps the first fights survivable (not Wizardry)
    # stamina
    swing_stamina: int = 1
    cast_stamina: int = 2
    # experience: needed XP doubles up to this level, then grows linearly
    xp_double_until: int = 11
    # below that level a weaker monster already brings half as much per level it is behind. Above it, where every
    # monster would be worth the same, the gap to the member's own level decides instead (see ``xp_share``)
    xp_gap_free: int = 2                    # levels a monster may be behind and still bring all of its experience
    xp_gap_halves: float = 2.0              # each further so many levels behind halve it
    xp_daring: float = 0.10                 # more for every level a monster is ahead, for at most ...
    xp_daring_max: int = 5                  # ... this many levels
    valkyrie_female_only: bool = False      # Wizardry rule; off by choice: every class is open to everyone
    # conditions
    poison_tick: str = "1d3"
    wake_chance: int = 25
    # running away: one try per round for the whole party, see ``Encounter.flee_chance``
    flee_let_go: int = 90                   # percent when nobody follows
    flee_followed: int = 50                 # percent against normal and territorial foes that follow
    flee_hunted: int = 30                   # percent against hunters
    follow_fit: float = 0.5                 # a normal foe follows with at least this share of its pack's hit points ...
    follow_low: float = 0.6                 # ... if the party is down to this share of its own, the fallen counted as 0
    territory_fit: float = 0.4              # a territorial foe follows with at least this share
    timid_flight: tuple = (20, 60)          # percent per turn that a timid creature runs: unhurt, hurt
    flee_speed: int = 4                     # percent per point of speed between the party and its pursuers
    flee_level: int = 3                     # percent per level between them
    flee_outnumbered: int = 2               # percent per pursuer beyond the size of the party
    flee_again: int = 10                    # percent more for every try that failed: the party gains ground
    flee_rearguard: int = 8                 # percent less for everyone who fights on instead of running
    skill_gain_divisor: int = 6             # chance to learn from use = (100 - skill) / divisor
    study_per_point: int = 3                # a level-up point spent on study raises a skill this much
    worthy_levels: int = 2                  # practice counts against foes at most this many levels below the party's average
    lessons_spell: int = 2                  # a spell teaches twice: casters divide their practice among the families
    family_price: float = 0.5               # and pay this share for the tiers of a family
    family_lag: int = 2                     # a family is at most this many spell levels behind the caster's best
    lessons_exploring: int = 2              # locks, traps and climbs are rare: each success teaches twice
    # a killing blow or a deadly spell only wounds a boss or a unique monster
    wound_damage: int = 3                   # the blow counts this many times
    wound_share: float = 0.2                # share of its full hit points a deadly spell takes instead
    wound_turns: int = 2                    # how long the wound hampers it, plus one per 25 Vital Strike


def xp_share(level: int, foe: int, rules: "Rules | None" = None) -> float:
    """What part of a monster's experience a character of ``level`` gets: danger pays, bullying does not."""
    r = rules or DEFAULT_RULES
    k = r.xp_double_until
    gap = level - foe
    if gap > 0:
        built_in = max(0, min(level, k - 1) - min(foe, k - 1))       # halvings the monster's own value already holds
        return 0.5 ** max(0.0, (gap - r.xp_gap_free) / r.xp_gap_halves - built_in) if gap > r.xp_gap_free else 1.0
    return 1.0 + r.xp_daring * min(r.xp_daring_max, max(0, foe - max(level, k)))


DEFAULT_RULES = Rules()
