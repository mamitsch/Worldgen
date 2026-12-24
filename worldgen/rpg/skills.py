"""The skills of Wizardry VI/VII: weaponry, physical, academic and personal.

Weaponry and physical skills grow by use, academic skills only by study
(points at level-up). Personal skills (Wizardry VII) open up late and are
bought with level-up points.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    key: str
    name: str
    category: str            # weaponry | physical | academic | personal
    attribute: str           # the attribute that helps to learn it
    use: str
    by_use: bool = True      # grows when it is used


_S = Skill
SKILLS: list[Skill] = [
    _S("wand_dagger", "Wand & Dagger", "weaponry", "dex", "daggers, wands and other short blades"),
    _S("sword", "Sword", "weaponry", "str", "all swords"),
    _S("axe", "Axe", "weaponry", "str", "axes"),
    _S("mace_flail", "Mace & Flail", "weaponry", "str", "maces, hammers and flails"),
    _S("pole_staff", "Pole & Staff", "weaponry", "str", "staves, spears and halberds (extended range)"),
    _S("throwing", "Throwing", "weaponry", "dex", "thrown weapons and flasks"),
    _S("sling", "Sling", "weaponry", "dex", "slings"),
    _S("bow", "Bow", "weaponry", "dex", "bows and crossbows"),
    _S("shield", "Shield", "weaponry", "dex", "blocking with a shield"),
    _S("hands_feet", "Hands & Feet", "weaponry", "dex", "unarmed fighting, punch and kick"),
    _S("scouting", "Scouting", "physical", "int", "finding hidden things, avoiding ambushes"),
    _S("music", "Music", "physical", "per", "playing enchanted instruments"),
    _S("oratory", "Oratory", "physical", "per", "speaking a spell correctly under pressure"),
    _S("legerdemain", "Legerdemain", "physical", "dex", "picking pockets"),
    _S("skulduggery", "Skulduggery", "physical", "dex", "locks and traps"),
    _S("ninjutsu", "Ninjutsu", "physical", "spd", "hiding in combat; armour class of monks and ninja"),
    _S("swimming", "Swimming", "physical", "vit", "crossing water"),
    _S("climbing", "Climbing", "physical", "str", "cliffs and pits"),
    _S("artifacts", "Artifacts", "academic", "int", "identifying and invoking magic items", False),
    _S("mythology", "Mythology", "academic", "int", "recognising monsters and their weaknesses", False),
    _S("mapping", "Mapping", "academic", "int", "drawing maps", False),
    _S("scribe", "Scribe", "academic", "int", "casting from scrolls", False),
    _S("diplomacy", "Diplomacy", "academic", "per", "dealing with the factions", False),
    _S("alchemy", "Alchemy", "academic", "int", "the alchemist's spellbook", False),
    _S("theology", "Theology", "academic", "pie", "the priest's spellbook", False),
    _S("theosophy", "Theosophy", "academic", "pie", "the psionic's spellbook", False),
    _S("thaumaturgy", "Thaumaturgy", "academic", "int", "the mage's spellbook", False),
    _S("kirijutsu", "Kirijutsu", "academic", "dex", "the killing blow", False),
    _S("firearms", "Firearms", "personal", "dex", "muskets and blunderbusses", False),
    _S("reflexion", "Reflexion", "personal", "spd", "harder to hit", False),
    _S("snake_speed", "Snake Speed", "personal", "spd", "acts earlier in the round", False),
    _S("eagle_eye", "Eagle Eye", "personal", "dex", "ranged attacks hit more often", False),
    _S("power_strike", "Power Strike", "personal", "str", "blows land with full force", False),
    _S("mind_control", "Mind Control", "personal", "pie", "resists mental attacks", False),
]
SKILL_BY_KEY = {s.key: s for s in SKILLS}
WEAPON_SKILLS = tuple(s.key for s in SKILLS if s.category == "weaponry")
SPELLBOOKS = ("thaumaturgy", "theology", "alchemy", "theosophy")
PERSONAL_SKILL_LEVEL = 8        # personal skills can be studied from this character level on
