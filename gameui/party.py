"""View model of the party as the UI shows it.

The sheets, tabs and actions only read these plain objects. The rules engine
(characters, combat) is built elsewhere; until it is merged ``demo_party`` supplies
placeholder data, afterwards an adapter fills the same classes from the real objects.
"""
from __future__ import annotations

from dataclasses import dataclass, field

ATTRIBUTES = ("Strength", "Intelligence", "Piety", "Vitality", "Dexterity", "Speed", "Personality", "Karma")
REALMS = ("Fire", "Water", "Air", "Earth", "Mental", "Divine")
SKILL_CATEGORIES = ("Weaponry", "Physical", "Academia")
EQUIP_SLOTS = ("Weapon", "Offhand", "Head", "Torso", "Legs", "Feet", "Hands", "Misc")


@dataclass
class Item:
    name: str
    kind: str                       # weapon | armor | potion | scroll | food | plant | misc
    slot: str = ""                  # one of EQUIP_SLOTS, empty if it cannot be worn
    qty: int = 1
    weight: float = 1.0
    equipped: bool = False
    description: str = ""
    heal: int = 0                   # hit points restored when used


@dataclass
class Spell:
    name: str
    realm: str                      # one of REALMS
    level: int
    cost: int                       # spell points of its realm
    description: str = ""
    heal: int = 0


@dataclass
class Skill:
    name: str
    category: str                   # one of SKILL_CATEGORIES
    value: int                      # 0..100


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
    attributes: dict[str, int] = field(default_factory=dict)
    spell_points: dict[str, list[int]] = field(default_factory=dict)   # realm -> [current, maximum]
    skills: list[Skill] = field(default_factory=list)
    spells: list[Spell] = field(default_factory=list)
    inventory: list[Item] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def equipment(self) -> dict[str, Item | None]:
        worn = {slot: None for slot in EQUIP_SLOTS}
        for item in self.inventory:
            if item.equipped and item.slot in worn:
                worn[item.slot] = item
        return worn

    def carried_weight(self) -> float:
        return sum(i.weight * i.qty for i in self.inventory)

    def add_item(self, item: Item) -> None:
        for own in self.inventory:
            if own.name == item.name and own.kind == item.kind and not own.equipped and not own.slot:
                own.qty += item.qty
                return
        self.inventory.append(item)

    def rest(self) -> None:
        self.hp, self.stamina = self.hp_max, self.stamina_max
        for pool in self.spell_points.values():
            pool[0] = pool[1]


def _attrs(*values: int) -> dict[str, int]:
    return dict(zip(ATTRIBUTES, values))


def _sp(**pools: int) -> dict[str, list[int]]:
    return {realm: [pools.get(realm.lower(), 0)] * 2 for realm in REALMS}


def _skills(weaponry: dict, physical: dict, academia: dict) -> list[Skill]:
    out = []
    for cat, values in zip(SKILL_CATEGORIES, (weaponry, physical, academia)):
        out += [Skill(n, cat, v) for n, v in values.items()]
    return out


def demo_party() -> list[Character]:
    """Six placeholder characters in the style of Wizardry 7."""
    I, S = Item, Spell
    potion = lambda n=1: I("Cure Light Potion", "potion", qty=n, weight=0.3, description="Restores a little health.", heal=12)
    ration = lambda n=3: I("Travel Ration", "food", qty=n, weight=0.5, description="Dried meat and hard bread.", heal=2)
    return [
        Character("Thorgrim", "Dwarf", "Fighter", 4, 46, 52, 60, 70, 5200, 8000, 3, 85,
                  _attrs(17, 8, 9, 18, 11, 9, 8, 10), _sp(),
                  _skills({"Axe": 42, "Shield": 30, "Mace & Flail": 12}, {"Scouting": 8, "Climbing": 14, "Swimming": 5},
                          {"Artifacts": 4, "Mythology": 6}),
                  [],
                  [I("Battle Axe", "weapon", "Weapon", weight=9, equipped=True, description="Damage 3-12, two-handed swing."),
                   I("Round Shield", "armor", "Offhand", weight=6, equipped=True, description="Armor class -2."),
                   I("Chain Hauberk", "armor", "Torso", weight=25, equipped=True, description="Armor class -4."),
                   I("Steel Helm", "armor", "Head", weight=4, equipped=True, description="Armor class -1."),
                   I("Hand Axe", "weapon", "Weapon", weight=4, description="Damage 1-6, can be thrown."), potion(2), ration(4)]),
        Character("Sylwen", "Elf", "Ranger", 4, 31, 34, 48, 55, 5600, 8000, 6, 40,
                  _attrs(11, 14, 10, 10, 16, 15, 12, 11), _sp(earth=8, water=4),
                  _skills({"Bow": 46, "Sword": 18}, {"Scouting": 38, "Climbing": 16, "Swimming": 20, "Ninjutsu": 6},
                          {"Alchemy": 14, "Mapping": 22}),
                  [S("Heal Wounds", "Earth", 1, 4, "Closes cuts and restores health to one ally.", heal=10),
                   S("Stamina", "Water", 1, 2, "Restores stamina to one ally.")],
                  [I("Long Bow", "weapon", "Weapon", weight=3, equipped=True, description="Damage 2-9, ranged."),
                   I("Elm Arrows", "misc", qty=40, weight=0.05, description="Plain hunting arrows."),
                   I("Leather Cuirass", "armor", "Torso", weight=8, equipped=True, description="Armor class -2."),
                   I("Short Sword", "weapon", "Weapon", weight=4, description="Damage 1-7."), ration(3)]),
        Character("Skrit", "Rattkin", "Thief", 4, 24, 28, 44, 50, 4900, 7000, 7, 210,
                  _attrs(9, 12, 6, 9, 18, 17, 8, 14), _sp(),
                  _skills({"Dagger": 40, "Sling": 22}, {"Skulduggery": 48, "Scouting": 20, "Legerdemain": 30, "Climbing": 26},
                          {"Artifacts": 16, "Mapping": 10}),
                  [],
                  [I("Stiletto", "weapon", "Weapon", weight=1, equipped=True, description="Damage 1-5, can backstab."),
                   I("Suede Doublet", "armor", "Torso", weight=4, equipped=True, description="Armor class -1."),
                   I("Lockpicks", "misc", weight=0.2, description="A roll of fine picks."), potion(1)]),
        Character("Oomra", "Mook", "Psionic", 3, 19, 22, 30, 36, 3100, 4500, 9, 25,
                  _attrs(10, 17, 9, 11, 10, 10, 15, 12), _sp(mental=14, divine=5),
                  _skills({"Staff": 14}, {"Oratory": 32, "Scouting": 6}, {"Theosophy": 28, "Mythology": 18, "Diplomacy": 12}),
                  [S("Mental Attack", "Mental", 1, 3, "A lance of thought that wounds one mind."),
                   S("Sleep", "Mental", 1, 3, "Puts a group of foes to sleep."),
                   S("Detect Secret", "Mental", 2, 5, "Reveals hidden things nearby."),
                   S("Heal Wounds", "Divine", 1, 4, "Restores health to one ally.", heal=10)],
                  [I("Quarterstaff", "weapon", "Weapon", weight=4, equipped=True, description="Damage 1-6."),
                   I("Robes", "armor", "Torso", weight=3, equipped=True, description="Armor class -1."), ration(2)]),
        Character("Lirael", "Faerie", "Mage", 4, 14, 17, 26, 30, 5900, 8000, 8, 60,
                  _attrs(6, 18, 9, 7, 16, 18, 14, 13), _sp(fire=16, air=10, earth=6, water=6),
                  _skills({"Wand & Dagger": 12}, {"Oratory": 36}, {"Thaumaturgy": 44, "Artifacts": 20, "Mythology": 10}),
                  [S("Energy Blast", "Fire", 1, 2, "A jolt of raw energy against one foe."),
                   S("Fire Bomb", "Fire", 2, 6, "Bursts among a group of foes."),
                   S("Missile Shield", "Air", 2, 5, "Deflects arrows and stones from the party."),
                   S("Poison", "Air", 1, 2, "Poisons one foe."),
                   S("Direction", "Earth", 1, 3, "Shows true north for a while."),
                   S("Chilling Touch", "Water", 1, 2, "Freezing damage to one foe.")],
                  [I("Faerie Stick", "weapon", "Weapon", weight=0.5, equipped=True, description="Damage 1-4."),
                   I("Scroll of Knock-Knock", "scroll", weight=0.1, description="Opens one lock."), potion(1)]),
        Character("Brother Aldous", "Human", "Priest", 4, 27, 30, 40, 46, 5000, 7500, 5, 55,
                  _attrs(12, 11, 17, 13, 9, 9, 13, 15), _sp(divine=18, earth=6, air=4),
                  _skills({"Mace & Flail": 30, "Shield": 16}, {"Oratory": 30}, {"Theology": 42, "Mythology": 24, "Diplomacy": 18}),
                  [S("Heal Wounds", "Divine", 1, 4, "Restores health to one ally.", heal=10),
                   S("Bless", "Divine", 1, 3, "Improves the party's defence for a fight."),
                   S("Make Wounds", "Divine", 1, 3, "Tears open wounds on one foe."),
                   S("Cure Poison", "Divine", 2, 6, "Removes poison from one ally."),
                   S("Armorplate", "Earth", 2, 5, "Hardens the party's armor.")],
                  [I("Morning Star", "weapon", "Weapon", weight=7, equipped=True, description="Damage 2-8."),
                   I("Scale Mail", "armor", "Torso", weight=20, equipped=True, description="Armor class -3."),
                   I("Holy Symbol", "misc", "Misc", weight=0.3, equipped=True, description="Worn at the neck."), potion(2), ration(3)]),
    ]
