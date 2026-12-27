"""Weapons, armour, ammunition and usable items.

A catalogue in the style of Wizardry VII. Whether a class may wield a weapon
follows from its skill list: who cannot learn Sword cannot use a sword.
Armour comes in four weights; ``ARMOR_USERS`` says who may wear what.

Every item has a ``kind`` (see ``KINDS``) to filter on, a ``value`` in gold
(the price of one piece) and a ``level`` that says how deep into
the game it belongs: loot tables and shop shelves pick by it. The catalogue goes up to level 20; above that
gear is made, by players or in the hoards of the deep, see ``forge``.

Ammunition and thrown weapons are *stackable*: a character holds a count of
them (``Character.ammo``) instead of single pieces, and shops sell them in
bundles of ``bundle`` pieces. Bows, crossbows, slings and muskets name the
family of ammunition they shoot in ``ammo``; each shot uses one piece up.

Enchanted gear carries a ``bonus`` (+1 to +3: to-hit and damage for weapons,
armour class for armour) and ``mods`` such as ``("str", 2)``,
``("resist_fire", 20)`` or ``("regen", 1)``. Cursed items cannot be taken off
until the curse is lifted.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..data.reagents import MATERIALS
from ..data.trophies import build as build_trophies
from . import bags
from . import rules as R
from .lineage import BLOODLINES, TREASURE_LEVEL
from .monsters import guess_size
from .rules import Dice

SLOTS = ("weapon", "offhand", "head", "torso", "legs", "hands", "feet", "cloak", "accessory", "accessory2")
KINDS = ("weapon", "armor", "shield", "ammo", "accessory", "potion", "bomb", "scroll", "wand", "instrument", "trophy", "material", "supply", "light", "bag", "treasure", "misc")
AMMO_FAMILIES = ("arrow", "bolt", "stone", "shot")
# item level by price, for items that do not state one
_LEVEL_BY_VALUE = ((40, 1), (100, 2), (200, 3), (350, 4), (600, 6), (1000, 8), (1800, 10), (3500, 12),
                   (7000, 15), (15000, 18))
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
    kind: str                       # one of KINDS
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
    # ammunition
    ammo: str | None = None         # launcher: the family it shoots; ammunition: its family (AMMO_FAMILIES)
    bundle: int = 1                 # pieces a shop sells at once; ``value`` is the price of one piece
    # magic
    bonus: int = 0                  # enchantment: +5 % to hit and +1 damage, or +1 armour class, per point
    mods: tuple = ()                # (("str", 1), ("resist_fire", 20), ("resist_all", 5), ("regen", 1)) while worn
    cursed: bool = False            # cannot be taken off until the curse is lifted
    effect: str | None = None       # use effect that is not a spell: "mana" restores 4 * power points per realm, "blood:fox" gives a bloodline
    trade: str | None = None        # trophies and materials: the kind of shop that deals in it besides the general store
    breaks: int = 0                 # percent chance that a reusable item crumbles when used
    level: int = 0                  # 1..20, made gear up to 50: how deep into the game it belongs; 0 = from the price
    base: str = ""                  # enchanted and made gear: key of the plain piece it was made from
    rune: tuple = ()                # the part of ``mods`` that a rune gives; runes of a kind do not add up when worn
    fated: bool = False             # a treasure of fate: grows with its bearer, no craft touches it, see ``treasures``
    dao: str = ""                   # worn: the element whose bonus it gives once more to those who follow it
    # bags
    slots: int = 0                  # slots a spatial bag adds to the pack, see ``bags``
    holds: str = ""                 # ... for this sort of things only (a key of ``bags.SORTS``)

    def __post_init__(self):
        if self.level <= 0:
            lvl = next((l for v, l in _LEVEL_BY_VALUE if self.value * (self.bundle if self.kind == "ammo" else 1) <= v), 20)
            object.__setattr__(self, "level", lvl)

    @property
    def stackable(self) -> bool:
        """Held as a count, not as single pieces: ammunition, thrown weapons, trophies, materials, supplies and torches."""
        return self.kind in ("ammo", "trophy", "material", "supply") or self.skill == "throwing" or self.key == "torch"

    @property
    def magical(self) -> bool:
        return bool(self.bonus or self.mods or self.cursed)

    @property
    def usable(self) -> bool:
        """Can be used from the pack (potion, bomb, scroll, wand, instrument)."""
        return bool(self.spell or self.effect)

    @property
    def usable_in_battle(self) -> bool:
        return self.usable and self.kind != "treasure"

    @property
    def use_target(self) -> str:
        """Whom a use falls on: a spell target word ("ally", "group", ...), "" if not usable."""
        if self.spell:
            from .spells import spell
            return spell(self.spell).target
        return "ally" if self.effect else ""

    @property
    def bundle_value(self) -> int:
        return self.value * self.bundle

    def mod(self, key: str) -> int:
        return sum(v for k, v in self.mods if k == key)

    def usable_by(self, cls, race_profile=None) -> bool:
        """``race_profile``: a character or the profile of a people, anything with ``abilities``."""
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
        if self.kind == "ammo":
            return cls.may_learn({"arrow": "bow", "bolt": "bow", "stone": "sling", "shot": "firearms"}[self.ammo])
        return True


def _w(key, name, skill, dmg, modes, weight, value, to_hit=0, reach="short", hands=1, **kw) -> Item:
    return Item(key, name, "weapon", "weapon", weight, value, skill=skill, damage=Dice.parse(dmg), to_hit=to_hit,
                modes=tuple(modes.split()), hands=hands,
                reach=R.THROWN if skill == "throwing" and reach == "long" else R.RANGE_BY_NAME[reach], **kw)


def _a(key, name, slot, armor, ac, weight, value, **kw) -> Item:
    return Item(key, name, "armor", slot, weight, value, ac=ac, armor=armor, **kw)


def _u(key, name, kind, spell, power, value, weight=0.5, consumable=True, **kw) -> Item:
    return Item(key, name, kind, None, weight, value, spell=spell, power=power, consumable=consumable, **kw)


def _m(key, name, family, value, dmg="0", to_hit=0, bundle=20, weight=0.1, **kw) -> Item:
    """Ammunition: ``dmg`` is added to the launcher's damage, ``value`` is per piece."""
    return Item(key, name, "ammo", None, weight, value, damage=Dice.parse(dmg), to_hit=to_hit, ammo=family,
                bundle=bundle, **kw)


def _j(key, name, value, mods=(), ac=0, weight=0.1, **kw) -> Item:
    """Jewellery for the accessory slots."""
    return Item(key, name, "accessory", "accessory", weight, value, ac=ac, mods=tuple(mods), **kw)


ITEMS: list[Item] = [
    # --- wand & dagger
    _w("dagger", "Dagger", "wand_dagger", "1d4", "thrust throw", 1, 15, to_hit=5),
    _w("dirk", "Dirk", "wand_dagger", "1d5+1", "thrust", 1.5, 60, to_hit=5),
    _w("stiletto", "Stiletto", "wand_dagger", "1d4+2", "thrust", 1, 220, to_hit=10, crit=3),
    # --- sword
    _w("short_sword", "Short Sword", "sword", "1d6", "swing thrust", 3, 40),
    _w("long_sword", "Jian", "sword", "1d8", "swing thrust", 5, 90),
    _w("broadsword", "Broadsword", "sword", "1d9+1", "swing", 6, 250),
    _w("cutlass", "Dao", "sword", "1d7+1", "swing", 4, 120, to_hit=5),
    _w("bastard_sword", "Zhanmadao", "sword", "2d6+1", "swing thrust", 9, 600, hands=2),
    _w("katana", "Miao Dao", "sword", "1d10+2", "swing thrust", 5, 900, to_hit=5, crit=2,
       classes=frozenset({"samurai", "ninja"})),
    _w("wakizashi", "Willow Leaf Dao", "sword", "1d6+1", "swing thrust", 3, 350, to_hit=5,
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
    _w("halberd", "Guandao", "pole_staff", "1d10+2", "swing thrust", 12, 400, reach="extended", hands=2),
    _w("naginata", "Pudao", "pole_staff", "1d9+2", "swing thrust", 8, 550, to_hit=5, reach="extended", hands=2),
    # --- ranged
    # --- ranged: launchers need ammunition of their family
    _w("sling", "Sling", "sling", "1d4+1", "shoot", 0.5, 20, reach="long", ammo="stone"),
    _w("short_bow", "Short Bow", "bow", "1d6", "shoot", 2, 70, reach="long", hands=2, ammo="arrow"),
    _w("long_bow", "Long Bow", "bow", "1d8+1", "shoot", 3, 240, reach="long", hands=2, ammo="arrow"),
    _w("great_bow", "Great Bow", "bow", "2d6+1", "shoot", 4, 900, reach="long", hands=2, ammo="arrow"),
    _w("crossbow", "Light Crossbow", "bow", "1d9+1", "shoot", 6, 320, to_hit=5, reach="long", hands=2, ammo="bolt"),
    _w("arbalest", "Arbalest", "bow", "2d8+1", "shoot", 11, 1400, to_hit=5, reach="long", hands=2, ammo="bolt"),
    _w("musket", "Musket", "firearms", "3d6", "shoot", 10, 1500, to_hit=-10, reach="long", hands=2, ammo="shot",
       description="fire powder and spirit stone, from the workshops of the niumo and tsuchigumo"),
    _w("blunderbuss", "Blunderbuss", "firearms", "4d6+2", "shoot", 12, 4000, to_hit=-15, reach="long", hands=2,
       ammo="shot", description="fire powder and spirit stone, from the workshops of the niumo and tsuchigumo"),
    # --- thrown: carried as a stack, one piece is gone with each throw
    _w("throwing_knife", "Throwing Knife", "throwing", "1d4+1", "throw", 0.5, 4, reach="long", bundle=5),
    _w("shuriken", "Flying Star", "throwing", "1d5+1", "throw", 0.2, 6, to_hit=5, reach="long", bundle=10),
    _w("poison_dart", "Poison Dart", "throwing", "1d3", "throw", 0.1, 10, reach="long",
       condition=R.POISONED, chance=40, bundle=10),
    _w("javelin", "Javelin", "throwing", "1d8+1", "throw", 2, 12, reach="long", bundle=3),
    _w("death_star", "Death Star", "throwing", "2d5+2", "throw", 0.2, 60, to_hit=10, reach="long", bundle=5, crit=3,
       classes=frozenset({"ninja"})),
    # --- ammunition (price per piece, sold in bundles)
    _m("arrow", "Willow Arrow", "arrow", 1),
    _m("barbed_arrow", "Barbed Arrow", "arrow", 4, "2"),
    _m("elven_arrow", "Elven Arrow", "arrow", 10, "1", to_hit=10),
    _m("poison_arrow", "Poison Arrow", "arrow", 14, "1", condition=R.POISONED, chance=50, bundle=10),
    _m("peacemaker", "Peacemaker Arrow", "arrow", 30, "4", to_hit=5, bundle=10),
    _m("mystic_arrow", "Mystic Arrow", "arrow", 80, "6", to_hit=15, bundle=10, bonus=2),
    _m("medusa_arrow", "Petrifying Arrow", "arrow", 150, "2", condition=R.STONED, chance=15, bundle=5),
    _m("quarrel", "Quarrel", "bolt", 2),
    _m("hunter_quarrel", "Hunter Quarrel", "bolt", 6, "2", to_hit=5),
    _m("lightning_bolt", "Lightning Bolt", "bolt", 40, "5", to_hit=10, bundle=10, bonus=1),
    _m("stone", "Bullet Stone", "stone", 1, weight=0.2),
    _m("barbed_stone", "Shrike Stone", "stone", 4, "2", weight=0.2),
    _m("powder_shot", "Powder & Shot", "shot", 8, bundle=10, weight=0.2),
    _m("thunder_shot", "Thunder Shot", "shot", 30, "4", bundle=10, weight=0.2),
    # --- armour
    _a("robes", "Robes", "torso", "cloth", 1, 3, 20),
    _a("cloth_shirt", "Cloth Shirt", "torso", "cloth", 1, 1, 8),
    _a("leather_cuirass", "Leather Cuirass", "torso", "leather", 2, 8, 80),
    _a("chain_hauberk", "Chain Hauberk", "torso", "mail", 4, 25, 400),
    _a("plate_mail", "Plate Mail", "torso", "plate", 6, 40, 1500),
    _a("ninja_garb", "Assassin's Garb", "torso", "cloth", 2, 2, 600, classes=frozenset({"ninja", "monk"})),
    _a("cloth_pants", "Cloth Pants", "legs", "cloth", 1, 1, 8),
    _a("leather_leggings", "Leather Leggings", "legs", "leather", 2, 5, 60),
    _a("chain_hosen", "Chain Hosen", "legs", "mail", 3, 15, 300),
    _a("plate_leggings", "Plate Leggings", "legs", "plate", 4, 22, 900),
    _a("leather_helm", "Leather Helm", "head", "leather", 1, 2, 30),
    _a("steel_helm", "Steel Helm", "head", "mail", 2, 5, 150),
    _a("mage_hat", "Bamboo Hat", "head", "cloth", 1, 0.5, 40),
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
    # --- potions: healing, mana, cures
    _u("heal_potion", "Lesser Healing Pill", "potion", "heal_wounds", 2, 60),
    _u("moderate_heal_potion", "Healing Pill", "potion", "heal_wounds", 4, 180),
    _u("heavy_heal_potion", "Greater Healing Pill", "potion", "heal_wounds", 7, 450),
    Item("mana_potion", "Qi Pill", "potion", None, 0.5, 120, effect="mana", power=2, consumable=True,
         description="restores 8 spell points in every realm"),
    Item("greater_mana_potion", "Greater Qi Pill", "potion", None, 0.5, 400, effect="mana", power=5,
         consumable=True, description="restores 20 spell points in every realm"),
    Item("magic_nectar", "Immortal Nectar", "potion", None, 0.5, 1500, effect="mana", power=15, consumable=True,
         description="restores 60 spell points in every realm"),
    _u("stamina_potion", "Vigour Pill", "potion", "stamina", 2, 40),
    _u("cure_poison_potion", "Poison-Purging Pill", "potion", "cure_poison", 1, 120),
    _u("cure_lesser_potion", "Clear Body Pill", "potion", "cure_lesser_cnd", 2, 90),
    _u("cure_paralysis_potion", "Loosening Pill", "potion", "cure_paralysis", 2, 200),
    _u("cure_disease_potion", "Plague-Purging Pill", "potion", "cure_disease", 3, 600),
    _u("cure_stone_potion", "Stone-Softening Pill", "potion", "cure_stone", 3, 800),
    _u("sane_mind_potion", "Calm Heart Pill", "potion", "sane_mind", 2, 300),
    _u("haste_potion", "Swift Wind Pill", "potion", "haste", 2, 350),
    _u("resurrection_powder", "Soul-Returning Powder", "potion", "resurrection", 3, 2500),
    # strong draughts: mixed, not sold
    _u("superior_heal_potion", "Superior Healing Pill", "potion", "heal_wounds", 11, 900, level=16),
    _u("supreme_heal_potion", "Supreme Healing Pill", "potion", "heal_wounds", 20, 2400, level=28),
    _u("elixir_of_life", "Elixir of Life", "potion", "heal_wounds", 36, 6000, level=42),
    _u("balm_of_the_company", "Balm of the Company", "potion", "healfull", 12, 4000, level=34),
    Item("elixir_of_mana", "Elixir of Boundless Qi", "potion", None, 0.5, 4500, effect="mana", power=30, consumable=True, level=36,
         description="restores 120 spell points in every realm"),
    _u("draught_of_giants", "Giant Strength Pill", "potion", "superman", 3, 700, level=14),
    _u("ironskin_draught", "Golden Bell Pill", "potion", "armorplate", 4, 1100, level=20),
    _u("draught_of_heroes", "Pill of Heroes", "potion", "bless", 5, 2600, level=30),
    # --- bombs and powders
    _u("fire_bomb", "Fire Bomb", "bomb", "fire_bomb", 1, 250),
    _u("stink_bomb", "Stink Bomb", "bomb", "stink_bomb", 1, 150),
    _u("acid_bomb", "Acid Bomb", "bomb", "acid_bomb", 2, 400),
    _u("ice_bomb", "Ice Bomb", "bomb", "iceball", 2, 450),
    _u("sneeze_powder", "Sneeze Powder", "bomb", "itching_skin", 2, 70),
    _u("holy_water", "Blessed Water", "bomb", "dispel_undead", 2, 220),
    _u("dragonfire_bomb", "Dragonfire Bomb", "bomb", "fire_bomb", 6, 1600, level=22),
    _u("stormglass", "Stormglass", "bomb", "whirlwind", 9, 3200, level=34),
    _u("star_bomb", "Star Bomb", "bomb", "nuclear_blast", 7, 7000, level=44),
    # --- scrolls
    _u("scroll_fireball", "Fire Crow Talisman", "scroll", "fireball", 2, 300, weight=0.1),
    _u("scroll_sleep", "Sleep Talisman", "scroll", "sleep", 2, 90, weight=0.1),
    _u("scroll_armor_shield", "Iron Shirt Talisman", "scroll", "armor_shield", 2, 60, weight=0.1),
    _u("scroll_energy_blast", "Flying Spark Talisman", "scroll", "energy_blast", 3, 70, weight=0.1),
    _u("scroll_bless", "Blessing Talisman", "scroll", "bless", 2, 100, weight=0.1),
    _u("scroll_missile_shield", "Arrow Ward Talisman", "scroll", "missile_shield", 2, 110, weight=0.1),
    _u("scroll_web", "Spider Silk Talisman", "scroll", "web", 3, 260, weight=0.1),
    _u("scroll_magic_screen", "Eight Trigrams Talisman", "scroll", "magic_screen", 2, 550, weight=0.1),
    _u("scroll_healfull", "Healing Rain Talisman", "scroll", "healfull", 2, 900, weight=0.1),
    _u("scroll_nuclear_blast", "Nine Suns Talisman", "scroll", "nuclear_blast", 2, 2400, weight=0.1),
    # --- wands and other charged things: reusable, but each use may be the last
    _u("fire_stix", "Flame Fan", "wand", "energy_blast", 3, 500, weight=1, consumable=False, breaks=12),
    _u("icicle_stix", "Frost Fan", "wand", "chilling_touch", 3, 500, weight=1, consumable=False, breaks=12),
    _u("wand_of_charming", "Fox Bell", "wand", "charm", 3, 900, weight=1, consumable=False, breaks=15),
    _u("rod_of_sprites", "Sword Gourd", "wand", "magic_missile", 3, 1400, weight=2, consumable=False, breaks=10),
    _u("rod_of_fire", "Fire Crow Gourd", "wand", "fireball", 3, 3200, weight=2, consumable=False, breaks=10),
    _u("staff_of_healing", "Willow Staff of Healing", "wand", "heal_wounds", 4, 2800, weight=3, consumable=False, breaks=8),
    _u("amulet_of_healing", "Amulet of Healing", "wand", "heal_wounds", 2, 700, weight=0.2, consumable=False, breaks=15),
    _u("lute", "Qin", "instrument", "sleep", 1, 200, weight=2, consumable=False),
    _u("poets_lute", "Poet's Qin", "instrument", "bless", 2, 800, weight=2, consumable=False),
    _u("angels_tongue", "Heavenly Flute", "instrument", "heal_wounds", 2, 1500, weight=1, consumable=False),
]

# --- named weapons and armour (magic; found, rarely sold)
ITEMS += [
    _w("fang", "Fang", "wand_dagger", "1d6+3", "thrust", 1, 1200, to_hit=10, bonus=1, condition=R.POISONED, chance=35),
    _w("thieves_dagger", "Thieves' Dagger", "wand_dagger", "1d5+2", "thrust throw", 1, 700, to_hit=15, crit=4, bonus=1),
    _w("estoc_de_olivia", "Willow Leaf Jian", "sword", "1d8+4", "thrust", 3, 2600, to_hit=15, bonus=2, crit=2),
    _w("the_avenger", "The Avenger", "sword", "2d8+4", "swing thrust", 8, 9000, to_hit=10, bonus=3,
       mods=(("resist_all", 10),)),
    _w("muramasa_blade", "Blood-Drinking Dao", "sword", "3d6+5", "swing thrust", 5, 16000, to_hit=15, bonus=3, crit=6,
       classes=frozenset({"samurai"})),
    _w("bushido_blade", "Sword Saint's Jian", "sword", "2d6+3", "swing thrust", 5, 3800, to_hit=10, bonus=2, crit=4,
       classes=frozenset({"samurai", "ninja"})),
    _w("vulcan_hammer", "Thunder Hammer", "mace_flail", "2d8+3", "bash", 12, 5200, bonus=2,
       mods=(("resist_fire", 30),)),
    _w("diamond_eyes", "Vajra Mace", "mace_flail", "1d10+4", "bash", 6, 3000, to_hit=5, bonus=2,
       condition=R.BLINDED, chance=25),
    _w("axe_of_the_north", "Axe of the North", "axe", "2d7+4", "swing", 9, 3400, bonus=2, mods=(("resist_water", 30),)),
    _w("staff_of_doom", "Staff of the Underworld", "pole_staff", "2d6+3", "swing bash", 4, 4800, to_hit=5, hands=2, bonus=2,
       condition=R.AFRAID, chance=30, mods=(("int", 1),)),
    _w("maenads_lance", "Phoenix Lance", "pole_staff", "2d7+4", "thrust throw", 6, 6500, to_hit=10, reach="extended",
       hands=2, bonus=3, classes=frozenset({"valkyrie"})),
    _w("elven_bow", "Elven Bow", "bow", "1d10+3", "shoot", 2, 3000, to_hit=15, reach="long", hands=2, ammo="arrow",
       bonus=2),
    _w("doubleshot_crossbow", "Doubleshot Crossbow", "bow", "2d6+3", "shoot", 7, 3600, to_hit=10, reach="long",
       hands=2, ammo="bolt", bonus=1),
    _w("sling_of_david", "Giant's Bane Sling", "sling", "1d8+3", "shoot", 0.5, 1600, to_hit=10, reach="long",
       ammo="stone", bonus=2),
    _a("robe_of_enchantment", "Robe of Enchantment", "torso", "cloth", 3, 3, 2400, bonus=1,
       mods=(("resist_all", 15),)),
    _a("elven_chain", "Elven Chain", "torso", "leather", 5, 10, 4200, bonus=2),
    _a("ebony_plate", "Ebony Plate", "torso", "plate", 8, 38, 9500, bonus=2, mods=(("resist_mental", 20),)),
    _a("helm_of_the_mind", "Helm of the Mind", "head", "leather", 2, 2, 1800, bonus=1, mods=(("resist_mental", 30),)),
    _a("mantis_boots", "Mantis Boots", "feet", "cloth", 2, 1, 2200, bonus=1, mods=(("spd", 1),)),
    _a("mantis_gloves", "Mantis Gloves", "hands", "cloth", 2, 0.5, 2200, bonus=1, mods=(("dex", 1),)),
    _a("gauntlets_of_power", "Gauntlets of Power", "hands", "mail", 3, 3, 3000, bonus=1, mods=(("str", 2),)),
    _a("cloak_of_many_colors", "Rainbow Cloak", "cloak", "cloth", 2, 2, 2000, bonus=1,
       mods=(("resist_fire", 15), ("resist_water", 15), ("resist_air", 15), ("resist_earth", 15))),
    _a("displacer_cloak", "Mirage Cloak", "cloak", "cloth", 4, 2, 3600, bonus=2),
    Item("mirrored_shield", "Mirrored Shield", "shield", "offhand", 7, 2800, ac=4, bonus=1,
         mods=(("resist_fire", 20), ("resist_mental", 20))),
    # --- rings and amulets
    _j("ring_of_protection", "Ring of Protection", 900, ac=1),
    _j("ring_of_warding", "Ring of Warding", 2600, ac=2, mods=(("resist_all", 5),)),
    _j("ring_of_regeneration", "Ring of Regeneration", 3500, (("regen", 1),)),
    _j("ring_of_stars", "Ring of Stars", 7000, (("regen", 2), ("resist_all", 10)), ac=1),
    _j("amulet_of_life", "Amulet of Life", 2400, (("vit", 2),)),
    _j("amulet_of_night", "Amulet of Night", 1500, (("resist_mental", 25),)),
    _j("fire_opal", "Fire Opal", 1300, (("resist_fire", 35),)),
    _j("sea_pearl", "Sea Pearl", 1300, (("resist_water", 35),)),
    _j("storm_feather", "Storm Feather", 1300, (("resist_air", 35),)),
    _j("earth_stone", "Earth Stone", 1300, (("resist_earth", 35),)),
    _j("sages_circlet", "Sage's Circlet", 2000, (("int", 2),)),
    _j("holy_talisman", "Holy Talisman", 2000, (("pie", 2), ("resist_divine", 15))),
    _j("lucky_charm", "Lucky Charm", 600, (("kar", 2),)),
    _j("silver_ring", "Silver Ring", 90, level=5),         # plain settings for the enchanter
    _j("gold_amulet", "Gold Amulet", 260, level=10),
    # --- cursed: tempting numbers, a price to pay, and they will not come off
    _w("blade_of_frenzy", "Blade of Frenzy", "sword", "2d8+2", "swing", 6, 400, to_hit=10, bonus=2, cursed=True,
       mods=(("ac", 4), ("resist_mental", -30)), level=7),
    _a("armor_of_burden", "Armor of Burden", "torso", "mail", 7, 60, 300, bonus=1, cursed=True,
       mods=(("spd", -3),), level=6),
    _a("helm_of_dullness", "Helm of Dullness", "head", "mail", 3, 6, 150, cursed=True,
       mods=(("int", -3), ("pie", -3)), level=4),
    _j("ring_of_leeches", "Ring of Leeches", 200, (("regen", -1), ("str", 1)), cursed=True, level=5),
    _j("jinx_stone", "Jinx Stone", 100, (("kar", -4), ("resist_all", -10)), cursed=True, level=3),
]


def _enchanted(base: Item, plus: int) -> Item:
    from dataclasses import replace
    return replace(base, key=f"{base.key}_plus{plus}", name=f"{base.name} +{plus}", bonus=plus,
                   value=base.value * (2 + 2 * plus) + 150 * plus * plus, level=0, base=base.key,
                   description=f"enchanted, +{plus}")


# plain weapons, armour and shields also exist enchanted: long_sword_plus1 ... tower_shield_plus3
ITEMS += [_enchanted(b, n) for b in list(ITEMS) for n in (1, 2, 3)
          if b.kind in ("weapon", "armor", "shield") and not b.magical and not b.stackable]

# --- trophies: one per species that has no purse, only good for selling
TROPHY_OF = {species: Item(t.key, t.name, "trophy", None, t.weight, t.value, level=t.level, trade=t.trade,
                           description="a trophy of the hunt, worth its price to a trader")
             for species, t in build_trophies(guess_size).items()}
ITEMS += TROPHY_OF.values()
# --- materials: ores, hides, herbs, essences; what the crafts are worked with
ITEMS += [Item(m.key, m.name, "material", None, m.weight, m.value, level=m.level, trade=m.trade, bundle=5,
               description=m.text or f"{m.family}, for crafting") for m in MATERIALS]
# --- supplies: one portion is what one sleeper needs for a night outside, see ``play/supplies.py``
ITEMS.append(Item("supplies", "Supplies", "supply", None, 5, 2, bundle=6, level=1,
                  description="food, firewood and salve for one member of the party and one night outside an inn"))
# --- light: a torch burns down, the others never do, see ``play/light.py``
ITEMS += [Item("torch", "Torch", "light", None, 1, 1, bundle=6, level=1, description="burns for an hour; its flame shines where magic light is smothered"),
          Item("glowstone", "Glowstone", "light", None, 1, 180, level=4, description="a dim light that never goes out; some deep floors smother it"),
          Item("magic_lantern", "Spirit Lantern", "light", None, 2, 1600, level=10,
               description="shines further than a torch and never goes out; some deep floors smother it")]
# --- heart blood: gives a human of ``lineage.TREASURE_LEVEL`` a bloodline; only the greatest bosses leave it
ITEMS += [Item(f"heart_blood_{b.key}", f"Heart Blood of the {b.name}", "treasure", None, 0.5, 9000, effect="blood:" + b.key, consumable=True,
               level=45, trade="magic", description=f"gives a human of level {TREASURE_LEVEL} the {b.name} bloodline")
          for b in BLOODLINES]
# --- spatial bags: more room in the pack, for a lot of gold
ITEMS += bags.catalogue(Item)
LISTED = {i.key: i for i in ITEMS}
assert len(LISTED) == len(ITEMS), "duplicate item key"


class _Catalogue(dict):
    """Every item by its key. Made gear (``forge``) and treasures of fate are built when their key is first asked for."""

    def __missing__(self, key):
        if str(key).startswith("fate_"):
            from .treasures import build
        else:
            from .forge import build
        it = self[key] = build(key)
        return it

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key) -> bool:
        try:
            self[key]
        except KeyError:
            return False
        return True


ITEM_BY_KEY = _Catalogue(LISTED)

# stacks handed out with the starting kit (and a sensible first purchase)
STARTING_STACKS = {"arrow": 60, "quarrel": 30, "stone": 40, "powder_shot": 20, "throwing_knife": 8,
                   "shuriken": 15, "poison_dart": 8, "javelin": 4}

# what a new character of each class carries; the first weapon is wielded. Casters start with a sling,
# so that they can fight from the back row, and keep their melee weapon in the pack
STARTING_KIT = {
    "fighter": ("long_sword", "buckler", "leather_cuirass", "leather_leggings", "leather_helm", "leather_boots"),
    "mage": ("sling", "stone", "quarterstaff", "robes", "sandals", "scroll_sleep"),
    "priest": ("sling", "stone", "mace", "buckler", "robes", "leather_boots", "heal_potion"),
    "thief": ("dagger", "leather_cuirass", "cloth_pants", "leather_boots", "throwing_knife"),
    "ranger": ("short_bow", "arrow", "dagger", "leather_cuirass", "leather_leggings", "leather_boots"),
    "alchemist": ("sling", "stone", "dagger", "robes", "sandals", "stink_bomb", "heal_potion"),
    "bard": ("short_sword", "leather_cuirass", "cloth_pants", "leather_boots", "lute"),
    "psionic": ("sling", "stone", "dagger", "robes", "sandals"),
    "valkyrie": ("spear", "leather_cuirass", "leather_leggings", "leather_helm", "leather_boots"),
    "bishop": ("sling", "stone", "quarterstaff", "robes", "sandals", "heal_potion"),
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


def items_of(kind: str | None = None, max_level: int = 20, min_level: int = 1, magical: bool | None = None,
             cursed: bool = False) -> list[Item]:
    """The catalogue filtered: by ``kind`` (one of KINDS or a tuple of them), by level range and
    by whether the item is magical. Cursed items are left out unless asked for (shops do not sell them)."""
    kinds = None if kind is None else (kind,) if isinstance(kind, str) else tuple(kind)
    return [i for i in ITEMS if (kinds is None or i.kind in kinds) and min_level <= i.level <= max_level
            and (magical is None or i.magical == magical) and (cursed or not i.cursed)]
