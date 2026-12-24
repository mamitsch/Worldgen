"""The party as the UI shows it.

The rules live in ``worldgen.rpg``. The sheets only read the plain objects below, which
``view`` fills from ``Character.sheet()``; nothing in here rolls dice.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from worldgen import rpg

ATTRIBUTE_NAMES = {"str": "Strength", "int": "Intelligence", "pie": "Piety", "vit": "Vitality", "dex": "Dexterity",
                   "spd": "Speed", "per": "Personality", "kar": "Karma"}
ATTRIBUTES = tuple(ATTRIBUTE_NAMES[k] for k in rpg.ATTRIBUTES)
REALMS = tuple(r.capitalize() for r in rpg.REALMS)
SKILL_CATEGORIES = ("Weaponry", "Physical", "Academic", "Personal")
EQUIP_SLOTS = ("Weapon", "Offhand", "Head", "Torso", "Legs", "Hands", "Feet", "Cloak", "Accessory")
DEFAULT_PARTY = [("Thorgrim", "dwarf", "fighter"), ("Sylwen", "elf", "ranger"), ("Skrit", "rattkin", "thief"),
                 ("Oomra", "mook", "psionic"), ("Lirael", "faerie", "mage"), ("Aldous", "human", "priest")]


def nice(key: str) -> str:
    return key.replace("_", " ")


@dataclass
class Item:
    name: str
    kind: str                       # weapon | armor | shield | potion | scroll | instrument | plant
    slot: str = ""                  # where it is worn, empty if it cannot be
    qty: int = 1
    weight: float = 1.0
    equipped: bool = False
    description: str = ""
    key: str = ""                   # key of the rules item; empty for things the rules do not know (gathered plants)


@dataclass
class Spell:
    name: str
    realm: str
    level: int
    cost: int                       # spell points per power level
    description: str = ""
    key: str = ""
    max_power: int = 1
    target: str = ""


@dataclass
class Skill:
    name: str
    category: str
    value: int
    key: str = ""
    trainable: bool = False


@dataclass
class Character:
    name: str
    race: str
    profession: str
    level: int
    hp: int
    hp_max: int
    stamina: int
    stamina_max: int
    xp: int = 0
    xp_next: int = 1000
    armor_class: int = 10
    gold: int = 0
    load: float = 0.0
    capacity: float = 0.0
    attributes: dict[str, int] = field(default_factory=dict)
    spell_points: dict[str, list[int]] = field(default_factory=dict)   # realm -> [current, maximum]
    skills: list[Skill] = field(default_factory=list)
    spells: list[Spell] = field(default_factory=list)
    inventory: list[Item] = field(default_factory=list)
    equipment: dict[str, str] = field(default_factory=dict)            # slot -> item name
    conditions: list[str] = field(default_factory=list)
    attacks: list[str] = field(default_factory=list)
    skill_points: int = 0
    spell_picks: int = 0
    can_level_up: bool = False

    @property
    def alive(self) -> bool:
        return self.hp > 0

    @property
    def owes_choices(self) -> bool:
        """A level is waiting, or points from the last one are unspent."""
        return self.alive and (self.can_level_up or self.skill_points > 0 or self.spell_picks > 0)


def view(ch: "rpg.Character", extra: list[Item] | None = None) -> Character:
    """What the sheets show of one rules character. ``extra``: party things the rules do not track."""
    s = ch.sheet()
    worn = {k.capitalize(): rpg.ITEM_BY_KEY[v].name for k, v in s["equipment"].items() if v}
    items = [Item(i["name"], i["kind"], (i["slot"] or "").capitalize(), 1, i["weight"], i["equipped"],
                  describe_item(rpg.ITEM_BY_KEY[i["key"]]), i["key"]) for i in s["inventory"]]
    return Character(
        s["name"], nice(s["race"]).title(), s["class_name"], s["level"], s["hp"], s["hp_max"], s["stamina"],
        s["stamina_max"], s["xp"], s["xp_next"], s["armor_class"], s["gold"], s["load"], s["carrying_capacity"],
        {ATTRIBUTE_NAMES[k]: v for k, v in s["attributes"].items()},
        {k.capitalize(): list(v) for k, v in s["spell_points"].items()},
        [Skill(k["name"], k["category"].capitalize(), k["value"], k["key"], ch.may_learn(k["key"])) for k in s["skills"]],
        [Spell(p["name"], p["realm"].capitalize(), p["level"], p["cost"], p["description"], p["key"], p["max_power"],
               p["target"]) for p in s["spells"]],
        items + list(extra or []), worn, [nice(c) for c in s["conditions"]],
        [f"{a['name']} {a['damage']}, {a['to_hit']}% to hit" + (f", {a['attacks']} attacks" if a["attacks"] > 1 else "")
         for a in s["attacks"]],
        s["skill_points"], s["spell_picks"], s["can_level_up"])


def describe_item(it) -> str:
    parts = []
    if it.damage is not None:
        parts.append(f"Damage {it.damage}" + (f", {it.hands}-handed" if it.hands == 2 else ""))
    if it.to_hit:
        parts.append(f"{it.to_hit:+d}% to hit")
    if it.ac:
        parts.append(f"armor class {-it.ac:+d}")
    if it.spell:
        parts.append(f"releases {rpg.SPELL_BY_KEY[it.spell].name} at power {it.power}")
    if it.value:
        parts.append(f"worth {it.value} gold")
    return (", ".join(parts) or "Nothing special").capitalize() + "."


def default_party(seed: int = 0) -> "rpg.Party":
    return rpg.create_party(DEFAULT_PARTY, seed=seed)
