"""Gear that is made: a piece of the catalogue in a better stuff, of better work, enchanted and with a rune.

A made piece has no entry of its own in the catalogue. Its key says how it was made,

    long_sword~g3~q2~e4~rmight2        Superior Star Iron Long Sword +4 of Might II

and ``ITEM_BY_KEY`` builds the item from the key when it is asked for, so saves, shops and packs hold it like
any other. ``make`` puts one together, ``parts`` takes one apart.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from ..data.reagents import GRADES, TOP_GRADE
from . import items as catalogue
from .items import Item
from .rules import Dice

QUALITIES = ("", "Fine", "Superior", "Masterwork")
QUALITY_LEVELS = 2                      # each step of quality counts as so many item levels
MAX_PLUS = 5
PLUS_LEVEL = (0, 5, 12, 20, 32, 44)     # item level of an enchantment, by plus
RUNE_LEVEL = (0, 10, 26, 42)            # and of a rune, by rank
RANKS = ("", "", " II", " III")
_FORGED = ("weapon", "armor", "shield")
_WOODEN = ("quarterstaff", "bo", "short_bow", "long_bow", "great_bow", "sling")


@dataclass(frozen=True)
class Rune:
    key: str
    name: str                           # "of Might"
    mods: tuple                         # one tuple of (modifier, value) per rank
    on: tuple[str, ...]                 # item kinds that take it
    text: str
    gem: str = "gemstone"               # what carries it, besides the essence


def _ranks(*pairs) -> tuple:
    """(key, (v1, v2, v3)) ... as one tuple of mods per rank."""
    return tuple(tuple((k, vs[i]) for k, vs in pairs) for i in range(3))


_ANY = ("weapon", "armor", "shield", "accessory")
_WORN = ("armor", "shield", "accessory")
RUNES: tuple[Rune, ...] = (
    Rune("might", "of Might", _ranks(("str", (1, 2, 3))), _ANY, "Strength"),
    Rune("grace", "of Grace", _ranks(("dex", (1, 2, 3))), _ANY, "Dexterity"),
    Rune("haste", "of Haste", _ranks(("spd", (1, 2, 3))), _ANY, "Speed"),
    Rune("health", "of Health", _ranks(("vit", (1, 2, 3))), _WORN, "Vitality"),
    Rune("wit", "of Wit", _ranks(("int", (1, 2, 3))), _ANY, "Intelligence"),
    Rune("faith", "of Faith", _ranks(("pie", (1, 2, 3))), _ANY, "Piety"),
    Rune("power", "of Power", _ranks(("spell_power", (6, 12, 18))), _ANY, "percent more damage and healing from spells"),
    Rune("edge", "of the Edge", _ranks(("crit", (3, 6, 9))), ("weapon",), "percent chance of a deadly blow", "precious_gem"),
    Rune("flame", "of Flame Ward", _ranks(("resist_fire", (15, 25, 40))), _WORN, "fire resistance"),
    Rune("frost", "of Frost Ward", _ranks(("resist_water", (15, 25, 40))), _WORN, "water resistance"),
    Rune("storm", "of Storm Ward", _ranks(("resist_air", (15, 25, 40))), _WORN, "air resistance"),
    Rune("stone", "of Stone Ward", _ranks(("resist_earth", (15, 25, 40))), _WORN, "earth resistance"),
    Rune("mind", "of Mind Ward", _ranks(("resist_mental", (15, 25, 40))), _WORN, "mental resistance"),
    Rune("warding", "of Warding", _ranks(("resist_all", (5, 10, 15))), _WORN, "resistance to all magic", "precious_gem"),
    Rune("mending", "of Mending", _ranks(("regen", (1, 2, 3))), _WORN, "hit points back every round", "precious_gem"),
)
RUNE_BY_KEY = {r.key: r for r in RUNES}


@dataclass(frozen=True)
class Parts:
    base: str                   # key of the catalogue item
    grade: int = 1
    quality: int = 0
    plus: int = 0
    rune: str = ""
    rank: int = 0


def stuff_of(it: Item) -> str:
    """What a piece is made of: "metal", "leather", "cloth" or "wood"."""
    if it.kind == "armor" and it.armor in ("leather", "cloth"):
        return it.armor
    return "wood" if (it.base or it.key).split("_plus")[0] in _WOODEN else "metal"


def forgeable(it: Item) -> bool:
    """Whether the plain piece can be made of better stuff: weapons, armour and shields without magic."""
    return it.kind in _FORGED and not it.stackable and not it.magical and not it.base


def parts(it: Item) -> Parts:
    """How an item was made. Pieces of the catalogue are of the first grade."""
    base, *rest = it.key.split("~")
    known = catalogue.ITEM_BY_KEY[base]
    p = {"base": base, "plus": known.bonus}
    if known.base:                                     # long_sword_plus2
        p["base"] = known.base
    for word in rest:
        kind, value = word[0], word[1:]
        if kind == "r":
            p["rune"], p["rank"] = value[:-1], int(value[-1])
        else:
            p[{"g": "grade", "q": "quality", "e": "plus"}[kind]] = int(value)
    return Parts(**p)


def key_of(p: Parts) -> str:
    base = catalogue.ITEM_BY_KEY[p.base]
    if p.grade == 1 and not p.quality and not p.rune:
        if p.plus == base.bonus:
            return p.base
        if f"{p.base}_plus{p.plus}" in catalogue.LISTED:
            return f"{p.base}_plus{p.plus}"
    return p.base + (f"~g{p.grade}" if p.grade > 1 else "") + (f"~q{p.quality}" if p.quality else "") \
        + (f"~e{p.plus}" if p.plus != base.bonus else "") + (f"~r{p.rune}{p.rank}" if p.rune else "")


def make(base: "Item | str", grade: int = 1, quality: int = 0, plus: int | None = None, rune: str = "", rank: int = 0) -> Item:
    """The piece ``base`` in the given make. ``plus`` None keeps the enchantment of the catalogue item."""
    key = base.key if isinstance(base, Item) else base
    p = parts(catalogue.ITEM_BY_KEY[key])
    return catalogue.ITEM_BY_KEY[key_of(Parts(p.base, grade, quality, p.plus if plus is None else plus, rune, rank))]


def remake(it: Item, **changes) -> Item:
    """The same piece with some of its ``Parts`` changed."""
    return catalogue.ITEM_BY_KEY[key_of(replace(parts(it), **changes))]


def build(key: str) -> Item:
    """The item a composed key stands for. KeyError when it is not one that can be made."""
    base, sep, _ = key.partition("~")
    if not sep or base not in catalogue.LISTED:
        raise KeyError(key)
    it = catalogue.LISTED[base]
    try:
        p = parts(replace(it, key=key))
        rune = RUNE_BY_KEY[p.rune] if p.rune else None
    except (ValueError, IndexError, KeyError, TypeError):
        raise KeyError(key) from None
    sound = (1 <= p.grade <= TOP_GRADE and 0 <= p.quality < len(QUALITIES) and it.bonus <= p.plus <= MAX_PLUS
             and (not p.rune or 1 <= p.rank <= 3 and it.kind in rune.on) and not it.cursed and not it.stackable
             and (p.grade == 1 and not p.quality or forgeable(it)) and it.kind in _FORGED + ("accessory",)
             and (it.kind != "accessory" or not p.plus))
    if not sound or key_of(p) != key:
        raise KeyError(key)
    return _build(key, it, p, rune)


def _build(key: str, it: Item, p: Parts, rune: Rune | None) -> Item:
    up = p.grade - 1
    fields: dict = {"key": key, "base": p.base, "bonus": p.plus}
    if it.kind == "weapon":
        more = round(up * (1.2 + 0.2 * it.damage.mean)) + p.quality
        fields["damage"] = Dice(it.damage.n, it.damage.sides, it.damage.bonus + more)
        fields["to_hit"] = it.to_hit + 2 * up + 2 * p.quality
    elif it.kind in ("armor", "shield"):
        body = it.slot == "torso"
        fields["ac"] = it.ac + (up if body else p.grade // 2) + ((p.quality + body) // 2)
    fields["weight"] = round(it.weight * (1 - 0.1 * p.quality), 1)
    if rune:
        gain = rune.mods[p.rank - 1]
        fields["mods"] = it.mods + tuple(m for m in gain if m[0] != "crit")
        fields["rune"] = tuple(m for m in gain if m[0] != "crit")
        fields["crit"] = it.crit + sum(v for k, v in gain if k == "crit")
    fields["level"] = max(it.level, GRADES[up].level if up else 1, PLUS_LEVEL[p.plus] if p.plus > it.bonus else 1,
                          RUNE_LEVEL[p.rank]) + QUALITY_LEVELS * p.quality
    fields["level"] = min(50, fields["level"])
    fields["value"] = _value(it, p)
    fields["name"] = _name(it, p, rune)
    return replace(it, **fields)


def _value(it: Item, p: Parts) -> int:
    """Gold for a made piece: the base in better stuff, then the enchantments on top."""
    v = it.value * (1 + 0.25 * p.quality)
    if p.grade > 1:
        v += (0.5 + 0.5 * it.hands if it.kind == "weapon" else 1.6 if it.slot == "torso" else 0.8) \
            * 5 * GRADES[p.grade - 1].level ** 1.8 * (1 + 0.25 * p.quality)
    if p.plus > it.bonus:
        v = v * (1 + 0.3 * p.plus) + 150 * p.plus ** 2.3
    return math.ceil(v + (300 * p.rank ** 2.2 if p.rune else 0))


def _name(it: Item, p: Parts, rune: Rune | None) -> str:
    name = it.name
    if p.grade > 1:
        stuff = stuff_of(it)
        for word in {"leather": ("Leather ",), "cloth": ("Cloth ",), "metal": ("Steel ",)}.get(stuff, ()):
            name = name.removeprefix(word)
        name = f"{getattr(GRADES[p.grade - 1], stuff)} {name}"
    if p.quality:
        name = f"{QUALITIES[p.quality]} {name}"
    if p.plus and p.plus != it.bonus:
        name += f" +{p.plus}"
    return name + (f" {rune.name}{RANKS[p.rank]}" if rune else "")


# ---------------------------------------------------------------- finds
def find_gear(level: int, rng, kinds=("weapon", "armor", "shield")) -> Item:
    """A made piece as it turns up in hoards of a level above what the catalogue holds: of the grade of the
    level, now and then well worked, usually enchanted a little. What a crafter makes is better."""
    grade = max(i for i, g in enumerate(GRADES, 1) if g.level <= max(1, level))
    pool = [i for i in catalogue.ITEMS if i.kind in kinds and forgeable(i) and i.level >= (4 if i.kind == "weapon" else 2)] \
        or [i for i in catalogue.ITEMS if forgeable(i)]
    base = rng.choice(pool)
    best = max(i for i, l in enumerate(PLUS_LEVEL) if l <= level)
    plus = max(0, best - rng.choice((1, 1, 2, 2, 3)))
    quality = rng.choice((0, 0, 0, 0, 1, 1, 2))
    fits = [r for r in RUNES if base.kind in r.on]
    ranks = [i for i, l in enumerate(RUNE_LEVEL) if i and l <= level - 4]
    if ranks and rng.random() < 0.25:
        return make(base, grade, quality, plus, rng.choice(fits).key, max(1, ranks[-1] - rng.randint(0, 1)))
    return make(base, grade, quality, plus)


def find_jewel(level: int, rng) -> Item:
    """A ring or an amulet with a rune."""
    ranks = [i for i, l in enumerate(RUNE_LEVEL) if i and l <= level]
    rune = rng.choice([r for r in RUNES if "accessory" in r.on])
    return make(rng.choice(("silver_ring", "gold_amulet")), rune=rune.key, rank=ranks[-1])
