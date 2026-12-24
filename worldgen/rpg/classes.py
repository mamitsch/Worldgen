"""The fourteen professions of Wizardry VI/VII.

Requirements, spellbooks and skill lists follow the games (as remembered
from the manuals; verify before relying on exact fidelity). Hit dice,
attack rates and experience bases are this engine's own numbers, chosen so
that the classes keep their Wizardry character: fighters level fast and hit
often, the elite classes (Lord, Samurai, Monk, Ninja, Bishop) need high
attributes and far more experience.
"""
from __future__ import annotations

from dataclasses import dataclass

from .rules import DEFAULT_RULES, Rules
from .skills import SKILL_BY_KEY, WEAPON_SKILLS

_ALL_WEAPONS = WEAPON_SKILLS
_COMMON = ("scouting", "swimming", "climbing", "artifacts", "mythology", "mapping", "scribe", "diplomacy",
           "firearms", "reflexion", "snake_speed", "eagle_eye", "power_strike", "mind_control")


@dataclass(frozen=True)
class CharacterClass:
    key: str
    name: str
    requirements: dict                  # minimum attributes
    hit_die: int
    xp_base: int                        # experience for level 2
    attack_rate: int                    # one extra attack every this many levels
    fighting: float                     # share of the full to-hit growth per level
    spellbooks: tuple[str, ...] = ()
    spell_start: int = 1                # first level with spells
    skills: tuple[str, ...] = ()        # skills the class may learn (besides the common ones)
    primary: tuple[str, ...] = ()       # attributes that grow fastest, skills trained first
    abilities: tuple[str, ...] = ()
    sex: str | None = None              # Wizardry's Valkyrie is female only
    # abilities understood by the engine:
    #   critical      can kill with one blow (Kirijutsu)
    #   hide          can hide in combat (Ninjutsu) and strike from the shadows
    #   unarmed       martial artist: Hands & Feet damage grows with level
    #   ninja_ac      armour class improves with level and Ninjutsu when unarmoured
    #   dispel        can turn undead without a spell
    #   cheat_death   Valkyrie: may survive a killing blow
    #   berserk       Fighter: can go berserk (double damage, worse armour class)
    #   lightning     Samurai: chance of an extra lightning strike
    #   songs         Bard: plays instruments without spell points

    def may_learn(self, skill: str) -> bool:
        return skill in self.skills or skill in _COMMON

    def xp_for_level(self, level: int, rules: Rules = DEFAULT_RULES) -> int:
        """Total experience needed to reach ``level``."""
        if level <= 1:
            return 0
        k = rules.xp_double_until
        if level <= k:
            return self.xp_base * 2 ** (level - 2)
        top = self.xp_base * 2 ** (k - 2)
        return top + (level - k) * top // 2

    def level_for_xp(self, xp: int, rules: Rules = DEFAULT_RULES) -> int:
        level = 1
        while level < rules.max_level and xp >= self.xp_for_level(level + 1, rules):
            level += 1
        return level

    def spell_level(self, level: int) -> int:
        """Highest spell level (1..7) the class may learn at a character level, 0 for none."""
        if not self.spellbooks or level < self.spell_start:
            return 0
        caster = level - self.spell_start + 1
        step = 3 if len(self.spellbooks) > 1 else 2      # the Bishop studies two books, slower
        return min(7, 1 + (caster - 1) // step)


def _c(key, name, req, hit_die, xp, rate, fighting, books=(), start=1, skills=(), primary=(), abilities=(), sex=None):
    req = dict(zip(("str", "int", "pie", "vit", "dex", "spd", "per"), req))
    req = {k: v for k, v in req.items() if v}
    skills = tuple(skills) + tuple(books)
    for s in skills:
        assert s in SKILL_BY_KEY, s
    return CharacterClass(key, name, req, hit_die, xp, rate, fighting, tuple(books), start, skills,
                          tuple(primary), tuple(abilities), sex)


_W = _ALL_WEAPONS
CLASSES: list[CharacterClass] = [
    #   key, name, (str int pie vit dex spd per), hit die, xp base, attack rate, fighting
    _c("fighter", "Fighter", (12, 0, 0, 0, 0, 0, 0), 10, 1000, 4, 1.0,
       skills=_W, primary=("str", "vit", "sword", "shield"), abilities=("berserk",)),
    _c("mage", "Mage", (0, 12, 0, 0, 0, 0, 0), 4, 1250, 10, 0.4, ("thaumaturgy",),
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "oratory"),
       primary=("int", "spd", "thaumaturgy", "oratory")),
    _c("priest", "Priest", (0, 0, 12, 0, 0, 0, 8), 7, 1050, 8, 0.6, ("theology",),
       skills=("mace_flail", "pole_staff", "sling", "shield", "oratory"),
       primary=("pie", "vit", "theology", "oratory"), abilities=("dispel",)),
    _c("thief", "Thief", (0, 0, 0, 0, 12, 8, 0), 6, 900, 7, 0.7,
       skills=("wand_dagger", "sword", "throwing", "sling", "bow", "shield", "legerdemain", "skulduggery", "ninjutsu"),
       primary=("dex", "spd", "skulduggery", "wand_dagger"), abilities=("hide",)),
    _c("ranger", "Ranger", (10, 8, 8, 11, 10, 8, 0), 8, 1250, 5, 0.9, ("alchemy",), 3,
       skills=_W + ("oratory",), primary=("dex", "str", "bow", "scouting")),
    _c("alchemist", "Alchemist", (0, 13, 0, 0, 13, 0, 0), 5, 1250, 10, 0.4, ("alchemy",),
       skills=("wand_dagger", "pole_staff", "throwing", "sling"),
       primary=("int", "dex", "alchemy", "throwing")),      # alchemy needs no oratory: it cannot be silenced
    _c("bard", "Bard", (0, 10, 0, 0, 12, 8, 12), 6, 1250, 7, 0.7, ("thaumaturgy",), 3,
       skills=("wand_dagger", "sword", "throwing", "sling", "bow", "shield", "music", "oratory", "legerdemain", "skulduggery"),
       primary=("per", "dex", "music", "sword"), abilities=("songs",)),
    _c("psionic", "Psionic", (10, 14, 0, 14, 0, 0, 10), 5, 1250, 10, 0.4, ("theosophy",),
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "oratory"),
       primary=("int", "vit", "theosophy", "oratory")),
    _c("valkyrie", "Valkyrie", (10, 0, 11, 11, 10, 11, 8), 10, 1100, 5, 0.95, ("theology",), 3,
       skills=_W + ("oratory",), primary=("str", "vit", "pole_staff", "theology"),
       abilities=("cheat_death",), sex="female"),
    _c("bishop", "Bishop", (0, 15, 15, 0, 0, 0, 8), 5, 1500, 10, 0.45, ("thaumaturgy", "theology"),
       skills=("mace_flail", "pole_staff", "sling", "oratory"),
       primary=("int", "pie", "thaumaturgy", "theology", "oratory"), abilities=("dispel",)),
    _c("lord", "Lord", (12, 9, 12, 12, 9, 9, 14), 10, 1400, 5, 0.95, ("theology",), 3,
       skills=_W + ("oratory",), primary=("str", "pie", "sword", "shield", "theology"), abilities=("dispel",)),
    _c("samurai", "Samurai", (12, 11, 0, 9, 12, 14, 8), 9, 1400, 4, 1.0, ("thaumaturgy",), 3,
       skills=("wand_dagger", "sword", "pole_staff", "throwing", "bow", "hands_feet", "oratory", "kirijutsu"),
       primary=("str", "spd", "sword", "kirijutsu"), abilities=("critical", "lightning")),
    _c("monk", "Monk", (13, 8, 13, 0, 10, 13, 8), 8, 1400, 4, 0.95, ("theosophy",), 3,
       skills=("wand_dagger", "pole_staff", "throwing", "sling", "hands_feet", "oratory", "ninjutsu", "kirijutsu"),
       primary=("spd", "str", "hands_feet", "ninjutsu", "kirijutsu"),
       abilities=("critical", "unarmed", "ninja_ac", "hide")),
    _c("ninja", "Ninja", (12, 10, 10, 12, 12, 12, 0), 7, 1500, 4, 0.95, ("alchemy",), 3,
       skills=_W + ("legerdemain", "skulduggery", "ninjutsu", "kirijutsu"),
       primary=("dex", "spd", "hands_feet", "ninjutsu", "kirijutsu"),
       abilities=("critical", "unarmed", "ninja_ac", "hide")),
]
CLASS_BY_KEY = {c.key: c for c in CLASSES}


def character_class(key: str) -> CharacterClass:
    try:
        return CLASS_BY_KEY[key]
    except KeyError:
        raise KeyError(f"unknown class {key!r}; classes: {', '.join(CLASS_BY_KEY)}") from None
