"""Weapons, armour and usable items.

A starter catalogue in the style of Wizardry VII. Whether a class may wield a
weapon follows from its skill list: who cannot learn Sword cannot use a sword.
Armour comes in four weights; ``ARMOR_USERS`` says who may wear what.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import rules as R
from .rules import Dice

SLOTS = ("weapon", "offhand", "head", "torso", "legs", "hands", "feet", "cloak", "accessory")
_CASTERS = {"mage", "alchemist", "psionic", "bishop"}
_ALL = {"fighter", "mage", "priest", "thief", "ranger", "alchemist", "bard", "psionic", "valkyrie",
        "bishop", "lord", "samurai", "monk", "ninja"}
ARMOR_USERS = {
    "cloth": _ALL,
    "leather": _ALL - {"mage", "psionic"},
    "mail": {"fighter", "priest", "ranger", "valkyrie", "lord", "samurai", "bard", "bishop"},
    "plate": {"fighter", "valkyrie", "lord", "priest"},
}
SHIELD_USERS = {"fighter", "priest", "thief", "ranger", "bard", "valkyrie", "lord"}


@dataclass(frozen=True)
class Item:
    key: str
    name: str
    kind: str                       # weapon | armor | shield | potion | scroll | instrument | misc
    slot: str | None = None
    weight: float = 1.0             # pounds
    value: int = 0                  # gold
    # weapon
    skill: str | None = None
    damage: Dice | None = None
    to_hit: int = 0                 # percent
    modes: tuple[str, ...] = ()
    reach: int = R.SHORT
    hands: int = 1
    crit: int = 0
    condition: str | None = None
    chance: int = 0
    # armour
    ac: int = 0
    armor: str | None = None        # cloth | leather | mail | plate
    # use
    spell: str | None = None        # spell released when used
    power: int = 1
    consumable: bool = False
    classes: frozenset | None = None  # None: decided by skill and armour weight
    description: str = ""

    def usable_by(self, cls, race_profile=None) -> bool:
        if self.classes is not None and cls.key not in self.classes:
            return False
        if self.kind == "weapon":
            if race_profile is not None and self.hands == 2 and "small_frame" in race_profile.abilities \
                    and self.skill not in ("bow", "sling"):
                return False
            return cls.may_learn(self.skill)
        if self.kind == "shield":
            return cls.key in SHIELD_USERS
        if self.kind == "armor":
            if race_profile is not None and "flying" in race_profile.abilities and self.armor in ("mail", "plate"):
                return False
            return cls.key in ARMOR_USERS[self.armor or "cloth"]
        if self.kind == "instrument":
            return "songs" in cls.abilities
        return True


def _w(key, name, skill, dmg, modes, weight, value, to_hit=0, reach="short", hands=1, **kw) -> Item:
    return Item(key, name, "weapon", "weapon", weight, value, skill=skill, damage=Dice.parse(dmg), to_hit=to_hit,
                modes=tuple(modes.split()), reach=R.RANGE_BY_NAME[reach], hands=hands, **kw)


def _a(key, name, slot, armor, ac, weight, value, **kw) -> Item:
    return Item(key, name, "armor", slot, weight, value, ac=ac, armor=armor, **kw)


def _u(key, name, kind, spell, power, value, weight=0.5, consumable=True, **kw) -> Item:
    return Item(key, name, kind, None, weight, value, spell=spell, power=power, consumable=consumable, **kw)


ITEMS: list[Item] = [
    # --- wand & dagger
    _w("dagger", "Dagger", "wand_dagger", "1d4", "thrust throw", 1, 15, to_hit=5),
    _w("dirk", "Dirk", "wand_dagger", "1d5+1", "thrust", 1.5, 60, to_hit=5),
    _w("stiletto", "Stiletto", "wand_dagger", "1d4+2", "thrust", 1, 220, to_hit=10, crit=3),
    # --- sword
    _w("short_sword", "Short Sword", "sword", "1d6", "swing thrust", 3, 40),
    _w("long_sword", "Long Sword", "sword", "1d8", "swing thrust", 5, 90),
    _w("broadsword", "Broadsword", "sword", "1d9+1", "swing", 6, 250),
    _w("cutlass", "Cutlass", "sword", "1d7+1", "swing", 4, 120, to_hit=5),
    _w("bastard_sword", "Bastard Sword", "sword", "2d6+1", "swing thrust", 9, 600, hands=2),
    _w("katana", "Katana", "sword", "1d10+2", "swing thrust", 5, 900, to_hit=5, crit=2,
       classes=frozenset({"samurai", "ninja"})),
    _w("wakizashi", "Wakizashi", "sword", "1d6+1", "swing thrust", 3, 350, to_hit=5,
       classes=frozenset({"samurai", "ninja"})),
    # --- axe
    _w("hand_axe", "Hand Axe", "axe", "1d6+1", "swing throw", 4, 50),
    _w("battle_axe", "Battle Axe", "axe", "1d10+1", "swing", 8, 200, to_hit=-5),
    _w("great_axe", "Great Axe", "axe", "2d7+2", "swing", 14, 700, to_hit=-5, hands=2),
    # --- mace & flail
    _w("cudgel", "Cudgel", "mace_flail", "1d4+1", "bash", 3, 10),
    _w("mace", "Mace", "mace_flail", "1d7+1", "bash", 6, 80),
    _w("flail", "Flail", "mace_flail", "1d8+1", "bash swing", 7, 160, to_hit=-5),
    _w("war_hammer", "War Hammer", "mace_flail", "1d9+2", "bash", 9, 300),
    # --- pole & staff
    _w("quarterstaff", "Quarterstaff", "pole_staff", "1d5", "swing bash", 4, 12, hands=2),
    _w("bo", "Bo", "pole_staff", "1d7+1", "swing thrust", 3, 150, to_hit=5, reach="extended", hands=2),
    _w("spear", "Spear", "pole_staff", "1d7", "thrust throw", 5, 45, reach="extended", hands=2),
    _w("halberd", "Halberd", "pole_staff", "1d10+2", "swing thrust", 12, 400, reach="extended", hands=2),
    _w("naginata", "Naginata", "pole_staff", "1d9+2", "swing thrust", 8, 550, to_hit=5, reach="extended", hands=2),
    # --- ranged
    _w("sling", "Sling", "sling", "1d4+1", "shoot", 0.5, 20, reach="long"),
    _w("short_bow", "Short Bow", "bow", "1d6", "shoot", 2, 70, reach="long", hands=2),
    _w("long_bow", "Long Bow", "bow", "1d8+1", "shoot", 3, 240, reach="long", hands=2),
    _w("crossbow", "Light Crossbow", "bow", "1d9+1", "shoot", 6, 320, to_hit=5, reach="long", hands=2),
    _w("musket", "Musket", "firearms", "3d6", "shoot", 10, 1500, to_hit=-10, reach="long", hands=2,
       description="Umpani and T'Rang magitech"),
    _w("shuriken", "Shuriken", "throwing", "1d5+1", "throw", 0.2, 35, to_hit=5, reach="long"),
    _w("throwing_knife", "Throwing Knife", "throwing", "1d4+1", "throw", 0.5, 20, reach="long"),
    _w("poison_dart", "Poison Dart", "throwing", "1d3", "throw", 0.1, 60, reach="long",
       condition=R.POISONED, chance=40),
    # --- armour
    _a("robes", "Robes", "torso", "cloth", 1, 3, 20),
    _a("cloth_shirt", "Cloth Shirt", "torso", "cloth", 1, 1, 8),
    _a("leather_cuirass", "Leather Cuirass", "torso", "leather", 2, 8, 80),
    _a("chain_hauberk", "Chain Hauberk", "torso", "mail", 4, 25, 400),
    _a("plate_mail", "Plate Mail", "torso", "plate", 6, 40, 1500),
    _a("ninja_garb", "Ninja Garb", "torso", "cloth", 2, 2, 600, classes=frozenset({"ninja", "monk"})),
    _a("cloth_pants", "Cloth Pants", "legs", "cloth", 1, 1, 8),
    _a("leather_leggings", "Leather Leggings", "legs", "leather", 2, 5, 60),
    _a("chain_hosen", "Chain Hosen", "legs", "mail", 3, 15, 300),
    _a("plate_leggings", "Plate Leggings", "legs", "plate", 4, 22, 900),
    _a("leather_helm", "Leather Helm", "head", "leather", 1, 2, 30),
    _a("steel_helm", "Steel Helm", "head", "mail", 2, 5, 150),
    _a("mage_hat", "Pointed Hat", "head", "cloth", 1, 0.5, 40),
    _a("leather_gloves", "Leather Gloves", "hands", "leather", 1, 1, 25),
    _a("mail_gauntlets", "Mail Gauntlets", "hands", "mail", 2, 3, 180),
    _a("sandals", "Sandals", "feet", "cloth", 0, 0.5, 5),
    _a("leather_boots", "Leather Boots", "feet", "leather", 1, 2, 30),
    _a("steel_sabatons", "Steel Sabatons", "feet", "plate", 2, 6, 260),
    _a("cloak", "Travelling Cloak", "cloak", "cloth", 1, 2, 50),
    Item("buckler", "Buckler", "shield", "offhand", 3, 40, ac=1),
    Item("heater_shield", "Heater Shield", "shield", "offhand", 8, 200, ac=2),
    Item("tower_shield", "Tower Shield", "shield", "offhand", 16, 600, ac=4),
    # --- potions, scrolls, bombs, instruments
    _u("heal_potion", "Light Heal Potion", "potion", "heal_wounds", 2, 60),
    _u("stamina_potion", "Stamina Potion", "potion", "stamina", 2, 40),
    _u("cure_poison_potion", "Cure Poison Potion", "potion", "cure_poison", 1, 120),
    _u("fire_bomb", "Fire Bomb", "potion", "fire_bomb", 1, 250),
    _u("stink_bomb", "Stink Bomb", "potion", "stink_bomb", 1, 150),
    _u("scroll_fireball", "Scroll of Fireball", "scroll", "fireball", 2, 300, weight=0.1),
    _u("scroll_sleep", "Scroll of Sleep", "scroll", "sleep", 2, 90, weight=0.1),
    _u("scroll_armor_shield", "Scroll of Armor Shield", "scroll", "armor_shield", 2, 60, weight=0.1),
    _u("lute", "Lute", "instrument", "sleep", 1, 200, weight=2, consumable=False),
    _u("poets_lute", "Poet's Lute", "instrument", "bless", 2, 800, weight=2, consumable=False),
    _u("angels_tongue", "Angel's Tongue", "instrument", "heal_wounds", 2, 1500, weight=1, consumable=False),
]
ITEM_BY_KEY = {i.key: i for i in ITEMS}

# what a new character of each class carries
STARTING_KIT = {
    "fighter": ("long_sword", "buckler", "leather_cuirass", "leather_leggings", "leather_helm", "leather_boots"),
    "mage": ("quarterstaff", "robes", "sandals", "scroll_sleep"),
    "priest": ("mace", "buckler", "robes", "leather_boots", "heal_potion"),
    "thief": ("dagger", "leather_cuirass", "cloth_pants", "leather_boots", "throwing_knife"),
    "ranger": ("short_bow", "leather_cuirass", "leather_leggings", "leather_boots"),
    "alchemist": ("dagger", "robes", "sandals", "stink_bomb", "heal_potion"),
    "bard": ("short_sword", "leather_cuirass", "cloth_pants", "leather_boots", "lute"),
    "psionic": ("dagger", "robes", "sandals"),
    "valkyrie": ("spear", "leather_cuirass", "leather_leggings", "leather_helm", "leather_boots"),
    "bishop": ("quarterstaff", "robes", "sandals", "heal_potion"),
    "lord": ("broadsword", "heater_shield", "chain_hauberk", "leather_leggings", "leather_boots"),
    "samurai": ("katana", "wakizashi", "robes", "cloth_pants", "sandals"),
    "monk": ("robes", "cloth_pants", "sandals"),
    "ninja": ("ninja_garb", "cloth_pants", "sandals", "shuriken"),
}


def item(key: str) -> Item:
    try:
        return ITEM_BY_KEY[key]
    except KeyError:
        raise KeyError(f"unknown item {key!r}") from None
