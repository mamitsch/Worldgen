"""The skills of Wizardry VI/VII: weaponry, physical, academic and personal.

How a skill grows inside its tier (see ``tiers``) depends on the skill:

* Weapons, shield, spellbooks and Oratory grow by use only.
* Exploring skills and Music are used rarely, so they grow by use and by study.
* Academic and personal skills, Ninjutsu and Kirijutsu grow by study only. The last two
  are too strong to be farmed in easy fights.

Study costs level-up points, each worth ``Rules.study_per_point``.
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
    by_study: bool = False   # grows with level-up points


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
    _S("scouting", "Scouting", "physical", "int", "finding hidden things, avoiding ambushes", by_study=True),
    _S("music", "Music", "physical", "per", "playing enchanted instruments", by_study=True),
    _S("oratory", "Oratory", "physical", "per", "speaking a spell correctly under pressure"),
    _S("legerdemain", "Legerdemain", "physical", "dex", "picking pockets", by_study=True),
    _S("skulduggery", "Skulduggery", "physical", "dex", "locks and traps", by_study=True),
    _S("ninjutsu", "Ninjutsu", "physical", "spd", "hiding in combat; armour class of monks and ninja", False, True),
    _S("swimming", "Swimming", "physical", "vit", "crossing water", by_study=True),
    _S("climbing", "Climbing", "physical", "str", "cliffs and pits", by_study=True),
    _S("artifacts", "Artifacts", "academic", "int", "identifying and invoking magic items", False, True),
    _S("mythology", "Mythology", "academic", "int", "recognising monsters and their weaknesses", False, True),
    _S("mapping", "Mapping", "academic", "int", "drawing maps", False, True),
    _S("scribe", "Scribe", "academic", "int", "casting from scrolls", False, True),
    _S("diplomacy", "Diplomacy", "academic", "per", "dealing with the factions", False, True),
    _S("alchemy", "Alchemy", "academic", "int", "the alchemist's spellbook"),
    _S("theology", "Theology", "academic", "pie", "the priest's spellbook"),
    _S("theosophy", "Theosophy", "academic", "pie", "the psionic's spellbook"),
    _S("thaumaturgy", "Thaumaturgy", "academic", "int", "the mage's spellbook"),
    _S("kirijutsu", "Kirijutsu", "academic", "dex", "the killing blow", False, True),
    _S("firearms", "Firearms", "personal", "dex", "muskets and blunderbusses", False, True),
    _S("reflexion", "Reflexion", "personal", "spd", "harder to hit", False, True),
    _S("snake_speed", "Snake Speed", "personal", "spd", "acts earlier in the round", False, True),
    _S("eagle_eye", "Eagle Eye", "personal", "dex", "ranged attacks hit more often", False, True),
    _S("power_strike", "Power Strike", "personal", "str", "blows land with full force", False, True),
    _S("mind_control", "Mind Control", "personal", "pie", "resists mental attacks", False, True),
]
SKILL_BY_KEY = {s.key: s for s in SKILLS}
WEAPON_SKILLS = tuple(s.key for s in SKILLS if s.category == "weaponry")
SPELLBOOKS = ("thaumaturgy", "theology", "alchemy", "theosophy")
PERSONAL_SKILL_LEVEL = 8        # personal skills can be studied from this character level on
