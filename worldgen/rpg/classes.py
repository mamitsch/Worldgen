"""The fourteen professions: the rules of Wizardry VI/VII, under names of the eastern world.

Requirements, hit points per level, the dice that lower the miss chance and
the experience tables follow Stephen S. Lee's Wizardry VI FAQ, which draws on
the Cosmic Forge editor. Skill lists are from memory of the manual. Attack
rates are this engine's own.
"""
from __future__ import annotations

from dataclasses import dataclass

from .rules import DEFAULT_RULES, Rules
from .skills import CRAFT_SKILLS, SKILL_BY_KEY, WEAPON_SKILLS
from .spells import families_of

_ALL_WEAPONS = WEAPON_SKILLS
_COMMON = ("scouting", "swimming", "climbing", "artifacts", "mythology", "mapping", "scribe", "diplomacy",
           "firearms", "reflexion", "snake_speed", "eagle_eye", "power_strike", "mind_control", *CRAFT_SKILLS)
# what a new character already knows of the crafts, by people and by class
CRAFT_TALENTS = {
    "dwarf": {"mining": 12, "smithing": 12}, "gnome": {"mining": 8, "enchanting": 8}, "elf": {"herbalism": 8, "leatherworking": 8},
    "hobbit": {"herbalism": 10}, "faerie": {"enchanting": 10}, "kobold": {"mining": 10}, "trynnie": {"herbalism": 8, "brewing": 6},
    "lizardman": {"leatherworking": 8}, "umpani": {"smithing": 8}, "trang": {"brewing": 8},
    "fighter": {"smithing": 8}, "lord": {"smithing": 5}, "samurai": {"smithing": 5}, "ranger": {"herbalism": 8, "leatherworking": 8},
    "thief": {"leatherworking": 5}, "alchemist": {"brewing": 15, "herbalism": 10}, "mage": {"enchanting": 10},
    "bishop": {"enchanting": 8}, "psionic": {"enchanting": 6}, "priest": {"herbalism": 8}, "ninja": {"brewing": 5},
}


@dataclass(frozen=True)
class CharacterClass:
    key: str
    name: str
    requirements: dict                  # minimum attributes
    hp_start: str                       # hit points at creation
    hp_level: str                       # hit points per level
    miss_die: str                       # the miss chance falls by this much per level, up to level 20
    xp_base: int                        # experience for level 2; doubles up to level 11
    xp_step: int                        # experience per level from level 12 on
    attack_rate: int                    # the second attack comes after this many levels
    fighting: float                     # 1.0 for warriors: decides who prefers spells to blows
    spellbooks: tuple[str, ...] = ()
    spell_start: int = 1                # first level with spells
    skills: tuple[str, ...] = ()        # skills the class may learn (besides the common ones)
    primary: tuple[str, ...] = ()       # attributes that grow fastest, skills trained first
    abilities: tuple[str, ...] = ()
    sex: str | None = None              # Wizardry's Valkyrie is female only; applies when Rules.valkyrie_female_only
    # abilities understood by the engine:
    #   critical      can kill with one blow (Vital Strike)
    #   hide          can hide in combat (Shadow Arts) and strike from the shadows
    #   unarmed       martial artist: Hands & Feet damage grows with level
    #   ninja_ac      armour class improves with level and Shadow Arts when unarmoured
    #   dispel        can turn undead without a spell
    #   cheat_death   Valkyrie: may survive a killing blow
    #   berserk       Fighter: can go berserk (double damage, worse armour class)
    #   lightning     Sword Cultivator: chance of an extra lightning strike
    #   songs         Bard: plays instruments without spell points
    #   ninja_crit    Shadow Assassin: five percent more chance of a killing blow

    def may_learn(self, skill: str) -> bool:
        return skill in self.skills or skill in _COMMON

    @property
    def hit_die(self) -> int:
        """Most hit points a level can bring, before the vitality bonus."""
        from .rules import Dice
        return Dice.parse(self.hp_level).maximum

    def xp_for_level(self, level: int, rules: Rules = DEFAULT_RULES) -> int:
        """Total experience needed to reach ``level``: doubling up to level 11, then a fixed step."""
        if level <= 1:
            return 0
        k = rules.xp_double_until
        if level <= k:
            return self.xp_base * 2 ** (level - 2)
        return self.xp_base * 2 ** (k - 2) + (level - k) * self.xp_step

    def level_for_xp(self, xp: int, rules: Rules = DEFAULT_RULES) -> int:
        level = 1
        while level < rules.max_level and xp >= self.xp_for_level(level + 1, rules):
            level += 1
        return level

    def spell_level(self, level: int) -> int:
        """Highest spell level (1..7) the class may learn at a character level, 0 for none.
        Pure casters are limited by their skill in the spell families only, see ``Character``."""
        if not self.spellbooks or level < self.spell_start:
            return 0
        if self.spell_start == 1:
            return 7
        return min(7, 1 + (level - self.spell_start) // 2)


def _c(key, name, req, hp, miss, xp, rate, fighting, books=(), start=1, skills=(), primary=(), abilities=(), sex=None):
    req = dict(zip(("str", "int", "pie", "vit", "dex", "spd", "per"), req))
    req = {k: v for k, v in req.items() if v}
    skills = tuple(skills) + tuple(dict.fromkeys(f for b in books for f in families_of(b)))
    for s in skills:
        assert s in SKILL_BY_KEY, s
    hp_start, hp_level = hp if isinstance(hp, tuple) else (hp, hp)
    return CharacterClass(key, name, req, hp_start, hp_level, miss, xp[0], xp[1], rate, fighting, tuple(books),
                          start, skills, tuple(primary), tuple(abilities), sex)


_W = _ALL_WEAPONS
# Requirements, hit points, miss chance dice and experience after Stephen S. Lee's Wizardry VI FAQ.
CLASSES: list[CharacterClass] = [
    #   key, name, (str int pie vit dex spd per), hit points (start, per level), miss die,
    #   (experience for level 2, per level from 12), attack rate, fighting
    _c("fighter", "Warrior", (12, 0, 0, 0, 0, 0, 0), "1d5+5", "1d4+1", (1000, 256000), 4, 1.0,
       skills=_W, primary=("str", "vit", "sword", "shield"), abilities=("berserk",)),
    _c("mage", "Talisman Master", (0, 12, 0, 0, 0, 0, 0), "1d3+1", "1d3", (1250, 375000), 10, 0.4, ("thaumaturgy",),
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "oratory"),
       primary=("int", "spd", "fire_magic", "oratory")),
    _c("priest", "Daoist Priest", (0, 0, 12, 0, 0, 0, 8), "1d4+3", "1d4", (1250, 375000), 8, 0.6, ("theology",),
       skills=("mace_flail", "pole_staff", "sling", "shield", "oratory"),
       primary=("pie", "vit", "divine_magic", "oratory"), abilities=("dispel",)),
    _c("thief", "Shadow Hand", (0, 0, 0, 0, 12, 8, 0), "1d4+2", "1d4", (900, 225000), 7, 0.7,
       skills=("wand_dagger", "sword", "throwing", "sling", "bow", "shield", "legerdemain", "skulduggery", "ninjutsu"),
       primary=("dex", "spd", "skulduggery", "wand_dagger"), abilities=("hide",)),
    _c("ranger", "Hunter", (10, 8, 8, 11, 10, 8, 8), ("2d4+5", "1d5+5"), "1d4+1", (1400, 415000), 5, 0.9,
       ("alchemy",), 3, skills=_W + ("oratory",), primary=("dex", "str", "bow", "scouting")),
    _c("alchemist", "Pill Alchemist", (0, 13, 0, 0, 13, 0, 0), ("1d4+2", "1d4+3"), "1d3", (1100, 312000), 10, 0.4,
       ("alchemy",), skills=("wand_dagger", "pole_staff", "throwing", "sling"),
       primary=("int", "dex", "air_magic", "throwing")),      # alchemy needs no oratory: it cannot be silenced
    _c("bard", "Qin Player", (0, 10, 0, 0, 12, 8, 12), ("1d4+1", "1d3+2"), "1d4", (1250, 375000), 7, 0.7,
       ("thaumaturgy",), 3,
       skills=("wand_dagger", "sword", "throwing", "sling", "bow", "shield", "music", "oratory", "legerdemain", "skulduggery"),
       primary=("per", "dex", "music", "sword"), abilities=("songs",)),
    _c("psionic", "Soul Cultivator", (10, 14, 0, 14, 0, 0, 10), "1d3+2", "1d3", (1250, 375000), 10, 0.4, ("theosophy",),
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "oratory"),
       primary=("int", "vit", "mental_magic", "oratory")),
    _c("valkyrie", "Heavenly Guard", (10, 0, 11, 11, 10, 11, 8), "1d5+4", "1d4+1", (1100, 312000), 5, 0.95,
       ("theology",), 3, skills=_W + ("oratory",), primary=("str", "vit", "pole_staff", "divine_magic"),
       abilities=("cheat_death",), sex="female"),
    _c("bishop", "Celestial Master", (0, 15, 15, 0, 0, 0, 8), ("1d4+2", "1d3+2"), "1d3", (1500, 445000), 10, 0.45,
       ("thaumaturgy", "theology"), skills=("mace_flail", "pole_staff", "sling", "oratory"),
       primary=("int", "pie", "divine_magic", "fire_magic", "oratory"), abilities=("dispel",)),
    _c("lord", "Xia", (12, 9, 12, 12, 9, 9, 14), ("1d7+7", "1d5+5"), "1d4+1", (1400, 415000), 5, 0.95,
       ("theology",), 3, skills=_W + ("oratory",), primary=("str", "pie", "sword", "shield", "divine_magic"),
       abilities=("dispel",)),
    _c("samurai", "Sword Cultivator", (12, 11, 0, 9, 12, 14, 8), ("2d4+5", "1d5+4"), "1d4+2", (1400, 415000), 4, 1.0,
       ("thaumaturgy",), 3,
       skills=("wand_dagger", "sword", "pole_staff", "throwing", "bow", "hands_feet", "oratory", "kirijutsu"),
       primary=("str", "spd", "sword", "kirijutsu"), abilities=("critical", "lightning")),
    _c("monk", "Monk", (13, 8, 13, 0, 10, 13, 8), "1d4+3", "1d4+1", (1400, 415000), 4, 0.95, ("theosophy",), 3,
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "hands_feet", "oratory", "ninjutsu", "kirijutsu"),
       primary=("spd", "str", "hands_feet", "ninjutsu", "kirijutsu"),
       abilities=("critical", "unarmed", "ninja_ac", "hide")),
    _c("ninja", "Shadow Assassin", (12, 10, 10, 12, 12, 12, 0), "1d5+3", "1d4+2", (1500, 475000), 4, 0.95, ("alchemy",), 5,
       skills=_W + ("legerdemain", "skulduggery", "ninjutsu", "kirijutsu"),
       primary=("dex", "spd", "hands_feet", "ninjutsu", "kirijutsu"),
       abilities=("critical", "unarmed", "ninja_ac", "hide", "ninja_crit")),
]
CLASS_BY_KEY = {c.key: c for c in CLASSES}


def character_class(key: str) -> CharacterClass:
    try:
        return CLASS_BY_KEY[key]
    except KeyError:
        raise KeyError(f"unknown class {key!r}; classes: {', '.join(CLASS_BY_KEY)}") from None
