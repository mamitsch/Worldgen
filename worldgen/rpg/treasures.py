"""Treasures of fate: what a rolled character may be born with, see ``fate``.

They grow with whoever carries them, at the levels of ``GROWTH``. Nobody buys, enchants or takes them apart, and they
are in no loot table and on no shelf. Like made gear (``forge``) they are built from their key when it is asked for:

    fate_sword_fire_3       a weapon with the mark of an element, in its third shape
    fate_pearl_wind_1       a Dao pearl: its element counts as a strong root for whoever follows it
    fate_ring_1             a spatial ring, used like a storage pouch
    fate_blood_fox          heart blood that waits for a human of ``lineage.TREASURE_LEVEL``
"""
from __future__ import annotations

from dataclasses import replace

from . import forge, items as catalogue
from .dao import ELEMENT_BY_KEY
from .items import Item
from .lineage import BLOODLINES, REALM_OF, TREASURE_LEVEL

GROWTH = (1, 8, 16, 24, 32, 40, 48)                 # level at which each shape is reached
WEAPONS = {"sword": "long_sword", "sabre": "cutlass", "axe": "battle_axe", "mace": "mace", "dagger": "dirk",
           "spear": "spear", "staff": "quarterstaff", "bow": "long_bow"}
PLUS = (1, 2, 2, 3, 4, 4, 5)                         # enchantment of a weapon, by shape
SPELL_POWER = (4, 6, 8, 10, 12, 15, 18)             # percent, of the staff
WARD = (5, 8, 11, 14, 17, 20, 25)                   # resistance of a weapon to the realm of its element
PEARL_WARD = (10, 13, 16, 20, 25, 30, 40)
RING_SLOTS = (6, 8, 10, 12, 15, 18, 22)
_MARKS = {"lightning": "Purple Thunder", "earth": "Yellow Mountain", "fire": "Red Ember", "water": "Autumn Water",
          "wind": "Wandering Wind", "metal": "Cold Star", "shadow": "Night Rain", "light": "Morning Sun"}
_BLOODS = {b.key for b in BLOODLINES}


def _growing(stage: int) -> str:
    return f"grows with its bearer, next at level {GROWTH[stage]}" if stage < len(GROWTH) else "fully grown"


def _weapon(key: str, sort: str, element: str, stage: int) -> Item:
    level = GROWTH[stage - 1]
    grade = max(i for i, g in enumerate(forge.GRADES, 1) if g.level <= level)
    base = catalogue.ITEM_BY_KEY[WEAPONS[sort]]
    mods = (("resist_" + REALM_OF[element], WARD[stage - 1]),) + ((("spell_power", SPELL_POWER[stage - 1]),) if sort == "staff" else ())
    return replace(forge.make(base, grade, plus=PLUS[stage - 1]), key=key, name=f"{_MARKS[element]} {base.name}", value=0, level=level,
                   base=base.key, mods=mods, fated=True, description=_growing(stage))


def build(key: str) -> Item:
    """The treasure a key stands for. KeyError when there is none."""
    try:
        _, sort, *rest = key.split("_")
        if sort == "blood":
            blood, = rest
            if blood not in _BLOODS:
                raise KeyError(key)
            return replace(catalogue.LISTED["heart_blood_" + blood], key=key, value=0, fated=True, base="heart_blood_" + blood,
                           name=f"Sealed {catalogue.LISTED['heart_blood_' + blood].name}",
                           description=f"sealed until its bearer, a human, reaches level {TREASURE_LEVEL}; then it gives the bloodline")
        stage = int(rest[-1])
        if not 1 <= stage <= len(GROWTH) or key != "_".join(["fate", sort, *rest[:-1], str(stage)]):
            raise KeyError(key)
        if sort == "ring" and len(rest) == 1:
            n = RING_SLOTS[stage - 1]
            return Item(key, "Spatial Ring", "bag", None, 0.1, 0, level=GROWTH[stage - 1], slots=n, base="silver_ring", fated=True,
                        description=f"{n} more slots for anything; what is inside weighs nothing; {_growing(stage)}")
        element, _ = rest
        if sort == "pearl":
            e = ELEMENT_BY_KEY[element]
            return Item(key, f"{e.name} Dao Pearl", "accessory", "accessory", 0.1, 0, level=GROWTH[stage - 1], base="sea_pearl",
                        mods=(("resist_" + REALM_OF[element], PEARL_WARD[stage - 1]),), dao=element, fated=True,
                        description=f"worn on the Dao of {e.name} it gives the bonus of that Dao once more; {_growing(stage)}")
        if element not in _MARKS:
            raise KeyError(key)
        return _weapon(key, sort, element, stage)
    except (ValueError, IndexError):
        raise KeyError(key) from None


def grown(it: Item, level: int) -> Item:
    """The shape a treasure has for a bearer of this level. It never shrinks."""
    stem, _, stage = it.key.rpartition("_")
    if not it.fated or not stage.isdigit():
        return it
    now = sum(level >= need for need in GROWTH)
    return catalogue.ITEM_BY_KEY[f"{stem}_{now}"] if now > int(stage) else it


def grow(ch) -> list[str]:
    """Bring the treasures a character carries to their level. Returns the names of those that grew."""
    names = []
    for slot, it in ch.equipment.items():
        if it is not None and (new := grown(it, ch.level)) is not it:
            ch.equipment[slot] = new
            names.append(new.name)
    for i, it in enumerate(ch.inventory):
        if (new := grown(it, ch.level)) is not it:
            ch.inventory[i] = new
            names.append(new.name)
    return names
