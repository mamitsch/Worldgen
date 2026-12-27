"""The skills of Wizardry VI/VII: weaponry, physical, academic and personal, and the crafts.

How a skill grows inside its tier (see ``tiers``) depends on the skill:

* Weapons, shield, the six spell families and Oratory grow by use only.
* Exploring skills and Music are used rarely, so they grow by use and by study.
* Crafts grow by use and by study; their tiers cost half. See ``crafts``.
* Academic and personal skills, Shadow Arts and Vital Strike grow by study only. The last two
  are too strong to be farmed in easy fights.

Study costs level-up points, each worth ``Rules.study_per_point``.
"""
from __future__ import annotations

from dataclasses import dataclass

from .rules import REALMS


@dataclass(frozen=True)
class Skill:
    key: str
    name: str
    category: str            # weaponry | physical | academic | personal | craft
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
    _S("ninjutsu", "Shadow Arts", "physical", "spd", "hiding in combat; armour class of monks and shadow assassins", False, True),
    _S("swimming", "Swimming", "physical", "vit", "crossing water", by_study=True),
    _S("climbing", "Climbing", "physical", "str", "cliffs and pits", by_study=True),
    _S("artifacts", "Artifacts", "academic", "int", "identifying and invoking magic items", False, True),
    _S("mythology", "Mythology", "academic", "int", "recognising monsters and their weaknesses", False, True),
    _S("mapping", "Mapping", "academic", "int", "drawing maps", False, True),
    _S("scribe", "Scribe", "academic", "int", "casting from scrolls", False, True),
    _S("diplomacy", "Diplomacy", "academic", "per", "dealing with the factions", False, True),
    _S("fire_magic", "Fire Magic", "academic", "int", "fire spells: blasts, light and lightning"),
    _S("water_magic", "Water Magic", "academic", "int", "water spells: cold, haste and slowness, stamina"),
    _S("air_magic", "Air Magic", "academic", "int", "air spells: gases, poisons, wind and silence"),
    _S("earth_magic", "Earth Magic", "academic", "int", "earth spells: acid, stone and armour"),
    _S("mental_magic", "Mental Magic", "academic", "int", "mental spells: sleep, charm, blessing and knowledge"),
    _S("divine_magic", "Divine Magic", "academic", "pie", "holy spells: healing, banishing, death and resurrection"),
    _S("kirijutsu", "Vital Strike", "academic", "dex", "the killing blow", False, True),
    _S("firearms", "Firearms", "personal", "dex", "muskets and blunderbusses", False, True),
    _S("reflexion", "Reflexion", "personal", "spd", "harder to hit", False, True),
    _S("snake_speed", "Snake Speed", "personal", "spd", "acts earlier in the round", False, True),
    _S("eagle_eye", "Eagle Eye", "personal", "dex", "ranged attacks hit more often", False, True),
    _S("power_strike", "Power Strike", "personal", "str", "blows land with full force", False, True),
    _S("mind_control", "Mind Control", "personal", "pie", "resists mental attacks", False, True),
    _S("mining", "Mining", "craft", "str", "finding and digging ore, gems and crystals", by_study=True),
    _S("herbalism", "Herbalism", "craft", "int", "gathering herbs, fungi and fibre", by_study=True),
    _S("smithing", "Blacksmithing", "craft", "str", "weapons, armour and shields of metal, at a forge", by_study=True),
    _S("leatherworking", "Leatherworking", "craft", "dex", "armour of leather and cloth, bows and staves", by_study=True),
    _S("brewing", "Alchemy", "craft", "int", "potions and bombs, turning materials into better ones", by_study=True),
    _S("enchanting", "Enchanting", "craft", "int", "enchanting gear, breaking magic things down", by_study=True),
]
SKILL_BY_KEY = {s.key: s for s in SKILLS}
WEAPON_SKILLS = tuple(s.key for s in SKILLS if s.category == "weaponry")
# one skill per spell family; which spells of it a character can learn is up to the spellbooks of the class
FAMILY_SKILLS = {realm: f"{realm}_magic" for realm in REALMS}
CRAFT_SKILLS = tuple(s.key for s in SKILLS if s.category == "craft")
FAMILIES = tuple(FAMILY_SKILLS.values())
PERSONAL_SKILL_LEVEL = 8        # personal skills can be studied from this character level on
