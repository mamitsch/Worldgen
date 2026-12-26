"""What the fallen leave behind, and what lies in chests.

As in Wizardry, loot follows the level of what was beaten: animals and beasts
leave a trophy that shops pay for (a pelt, a venom gland, see ``data/trophies``),
kobolds a few coins and now and then a potion or a handful of arrows, a demon
may drop an enchanted blade, and a dragon sleeps on a hoard. Every item has a
``level`` (see ``items``); a drop is picked near the monster's level, with a
small chance of something well above it, and a smaller one of a cursed piece.
Above level 20, where the catalogue ends, weapons and armour are made pieces (see ``forge``).
Beasts also leave hides and creatures of magic essence, the materials of the crafts.

    drop = roll_loot(fallen_monsters, rng)      # Loot(gold, [(Item, count), ...])
    chest = treasure_chest(level=6, rng=rng)
    item, count = random_item(level=4, rng=rng, kinds=("potion",))
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..data.reagents import GRADES, grade_at, of_grade, pick_grade
from ..data.trophies import carries_purse
from . import bags
from .forge import find_gear, find_jewel
from .lineage import BLOODLINES
from .items import ITEM_BY_KEY, ITEMS, TROPHY_OF, Item

# how often each kind of item turns up
KIND_WEIGHTS = {"potion": 28, "ammo": 14, "weapon": 14, "armor": 12, "scroll": 10, "bomb": 8, "accessory": 4,
                "shield": 3, "wand": 3, "instrument": 1}
ITEM_CHANCE_BASE, ITEM_CHANCE_PER_LEVEL, ITEM_CHANCE_MAX = 15, 2, 50   # percent per fallen carrier
MAX_ITEMS_PER_FIGHT = 4                                                # a dragon's hoard comes on top
JACKPOT_CHANCE = 0.05                                                  # a find 3 to 6 levels above its place
TROPHY_CHANCE = 80                                                     # percent per fallen beast; else it is spoilt
TOP_LEVEL = 50                                                         # highest level of a find
MADE_FROM, MADE_SHARE = 21, 0.25                                       # so many finds of this level and more are made pieces: most the party makes itself
RUNED_SHARE = 0.5                                                      # ... rings and amulets this often carry a rune
HEART_BLOOD_LEVEL, HEART_BLOOD_CHANCE = 40, 5                          # percent per fallen boss from this level on
HIDE_CHANCE, ESSENCE_CHANCE = 20, 25                                   # percent per fallen creature that has it
_ESSENCE_KINDS = frozenset({"undead", "demon", "elemental", "construct", "illusion", "dragon"})
CURSED_WEIGHT = 0.4                                                    # cursed pieces are rarer than honest ones


@dataclass
class Loot:
    gold: int = 0
    items: list = field(default_factory=list)       # (Item, count)

    def __bool__(self) -> bool:
        return bool(self.gold or self.items)

    def describe(self) -> str:
        parts = ([f"{self.gold} gold"] if self.gold else []) + [stack_name(it, n) for it, n in self.items]
        return ", ".join(parts) or "nothing"


def stack_name(it: Item, n: int = 1) -> str:
    return f"{n} x {it.name}" if n != 1 else it.name


def random_item(level: int, rng, kinds=None, cursed: bool = True) -> tuple[Item, int]:
    """One find suited to ``level`` (1..50): the item and how many pieces of it.

    ``kinds`` limits the choice (a tuple of item kinds); ``cursed=False`` leaves cursed things out."""
    level = max(1, int(level))
    target = level + rng.choice((-3, -2, -1, -1, 0, 0, 0, 1, 1, 2))
    if rng.random() < JACKPOT_CHANCE:
        target = level + rng.randint(3, 6)
    target = max(1, min(TOP_LEVEL, target))
    weights = {k: w for k, w in KIND_WEIGHTS.items() if kinds is None or k in kinds}
    if not weights:
        raise ValueError(f"no such item kinds: {kinds!r}")
    for _ in range(8):
        kind = rng.choices(list(weights), list(weights.values()))[0]
        if target >= MADE_FROM:
            if kind in ("weapon", "armor", "shield") and rng.random() < MADE_SHARE:
                return find_gear(target, rng, (kind,)), 1
            if kind == "accessory" and rng.random() < RUNED_SHARE:
                return find_jewel(target, rng), 1
        # gear far below the level is junk nobody picks up; potions and ammunition stay welcome
        floor = 1 if kind in ("potion", "ammo", "bomb", "scroll") else max(1, min(20, target) - 6)
        pool = [i for i in ITEMS if i.kind == kind and floor <= i.level <= target and (cursed or not i.cursed)]
        if pool:
            break
    else:
        pool = [i for i in ITEMS if i.kind in weights and i.level <= max(target, 2) and not i.cursed] \
            or [i for i in ITEMS if i.kind in weights]
    w = [(CURSED_WEIGHT if i.cursed else 1.0) / (1 + target - min(i.level, target)) ** 1.5 for i in pool]
    it = rng.choices(pool, w)[0]
    if it.kind == "ammo":
        n = rng.randint(max(1, it.bundle // 2), it.bundle + it.bundle // 2)
    elif it.stackable:
        n = rng.randint(1, it.bundle)
    else:
        n = 1
    return it, n


def _merge(items: list) -> list:
    out: dict[str, list] = {}
    for it, n in items:
        if it.key in out:
            out[it.key][1] += n
        else:
            out[it.key] = [it, n]
    return [(it, n) for it, n in out.values()]


def roll_loot(fallen, rng, items: bool = True) -> Loot:
    """Coins, items and trophies of defeated monsters (anything with ``kinds``, ``level`` and,
    for trophies, ``key`` or a ``template`` with one). ``items=False``: coins only."""
    gold = 0
    carriers, trophies = [], []
    for m in fallen:
        key = getattr(getattr(m, "template", m), "key", "")
        if items and key in TROPHY_OF and rng.randint(1, 100) <= TROPHY_CHANCE:
            trophies.append((TROPHY_OF[key], 1))
        if carries_purse(key, m.kinds):
            gold += m.level * rng.randint(2, 12) * (10 if "dragon" in m.kinds else 1)
            carriers.append(m)
    found = []
    if items:
        hoard = []
        for m in carriers:
            if "dragon" in m.kinds:
                for _ in range(3 + m.level // 5):
                    hoard.append(random_item(m.level + 2, rng, kinds=("weapon", "armor", "shield", "accessory",
                                                                       "wand", "potion", "scroll")))
            elif len(found) < MAX_ITEMS_PER_FIGHT and rng.randint(1, 100) <= min(
                    ITEM_CHANCE_MAX, ITEM_CHANCE_BASE + ITEM_CHANCE_PER_LEVEL * m.level):
                found.append(random_item(m.level, rng))
        found += hoard
        found += _materials(fallen, rng)
    return Loot(gold, _merge(found + trophies))


def _materials(fallen, rng) -> list:
    """Hides of beasts and the essence of magic creatures, of the grade of their level. Bosses leave more."""
    out = []
    for m in fallen:
        trophy = TROPHY_OF.get(getattr(getattr(m, "template", m), "key", ""))
        great = 3 if getattr(m, "deathless", False) else 1
        dragon = "dragon" in m.kinds
        if great > 1 and m.level >= HEART_BLOOD_LEVEL and rng.randint(1, 100) <= HEART_BLOOD_CHANCE:
            out.append((ITEM_BY_KEY[f"heart_blood_{rng.choice(BLOODLINES).key}"], 1))
        if (dragon or trophy is not None and trophy.trade == "armor") and rng.randint(1, 100) <= HIDE_CHANCE * great:
            out.append((ITEM_BY_KEY[of_grade("hide", pick_grade(m.level, rng))], great + 2 * dragon))
        if (great > 1 or _ESSENCE_KINDS & set(m.kinds) or trophy is not None and trophy.trade == "magic") \
                and rng.randint(1, 100) <= ESSENCE_CHANCE * great:
            out.append((ITEM_BY_KEY[of_grade("essence", pick_grade(m.level, rng))], great + dragon))
    return out


def random_material(level: int, rng, families=("ore", "hide", "herb", "essence", "gem")) -> tuple[Item, int]:
    """A few pieces of a material that a place of this level holds."""
    family = rng.choice(families)
    if family == "gem":
        return ITEM_BY_KEY["precious_gem" if level >= 20 and rng.random() < 0.5 else "gemstone"], rng.randint(1, 2)
    grade = pick_grade(level, rng)
    if family == "ore" and rng.random() < 0.35:                 # what the better metals are worked with
        extra = [k for k in ("coal", "iron_ore", "silver_ore", "gold_ore", "brimstone", "saltpeter", "star_iron_ore", "adamantine_ore")
                 if ITEM_BY_KEY[k].level < max(4, GRADES[grade_at(level) - 1].level)]
        return ITEM_BY_KEY[rng.choice(extra)], rng.randint(2, 5)
    return ITEM_BY_KEY[of_grade(family, grade)], rng.randint(2, 4)


def treasure_chest(level: int, rng, rich: float = 1.0) -> Loot:
    """A chest for a place of the given level: coins and two to four items, one of them
    better than what the monsters around carry. ``rich`` scales the coins."""
    gold = int(level * rng.randint(15, 40) * rich)
    items = [random_item(level, rng) for _ in range(rng.randint(1, 3))]
    items.append(random_item(level + 2, rng, kinds=("weapon", "armor", "shield", "accessory", "wand"), cursed=False))
    items.append(random_material(level, rng))
    return Loot(gold, _merge(items))


def hand_over(giver, it: Item, to=None, n: int = 1) -> int:
    """One member hands ``n`` pieces to another, or with ``to=None`` puts them down. What is worn
    comes off first when the pack does not hold enough. Returns how many went, which is no more than the taker has
    room for. ValueError when it cannot be done."""
    if to is giver:
        raise ValueError(f"{giver.name} has it already")
    if to is not None and not to.alive:
        raise ValueError(f"{to.name} cannot take anything")
    if it.kind == "bag" and not bags.can_spare(giver, it):
        raise ValueError(f"{giver.name} needs the {it.name} for what is in it")
    if to is not None:
        n = min(n, to.room_for(it))
        if n < 1:
            raise ValueError(f"{to.name} {'already uses ' + str(bags.BAGS_WORN) + ' bags' if it.kind == 'bag' else 'has no room for ' + it.name}")
    if giver.count(it) < n and not it.stackable:
        slot = next((s for s, worn in giver.equipment.items() if worn is not None and worn.key == it.key), None)
        if slot is not None:
            giver.unequip(slot)                            # a cursed piece stays on: ValueError
    went = giver.take(it, n)
    if not went:
        raise ValueError(f"{giver.name} has no {it.name}")
    if to is not None:
        to.give(it, went)
    return went


def hand_out(members, it: Item, n: int = 1, leave: bool = True) -> list[tuple]:
    """Give found items to the members who can best use and carry them, as many as fit into their packs.

    Returns (member, count) for everybody who took some. What nobody has room for comes last as (None, count) and
    waits in ``Character.left`` of the first member until the game lays it on the ground (not with ``leave=False``)."""
    def wants(m) -> int:
        if it.kind == "ammo":
            w = m.equipment.get("weapon")
            if w is not None and w.ammo == it.ammo:
                return 2
            return 1 if any(i.ammo == it.ammo for i in m.inventory if i.kind == "weapon") else 0
        if it.kind == "potion" and it.effect == "mana":
            return 2 if m.spells else 0
        if it.kind == "treasure":
            return 1 if m.race == "human" and not m.blood else 0
        return 1 if m.can_use(it) else 0

    def order(m):
        s = m.space
        own_bag = any(sort == bags.sort_of(it) and used < slots for sort, used, slots in s.special)
        return wants(m), own_bag, -max((m.load + it.weight * n) / max(1.0, m.carrying_capacity), s.used / s.slots)

    out, left = [], n
    for m in sorted(members, key=order, reverse=True):
        k = min(left, m.room_for(it))
        if k > 0:
            m.give(it, k)
            out.append((m, k))
            left -= k
        if not left:
            return out
    if leave:
        members[0].left[it.key] = members[0].left.get(it.key, 0) + left
    return out + [(None, left)]


def handed_text(it: Item, shares: list[tuple], verb: str = "takes") -> str:
    """"Skrit takes 3 x Coal. There is no room for 2 x Coal." for what ``hand_out`` returns."""
    return " ".join(f"{m.name} {verb} {stack_name(it, n)}." if m is not None else f"There is no room for {stack_name(it, n)}."
                    for m, n in shares)
