"""What the fallen leave behind, and what lies in chests.

As in Wizardry, loot follows the level of what was beaten: animals and beasts
leave a trophy that shops pay for (a pelt, a venom gland, see ``data/trophies``),
kobolds a few coins and now and then a potion or a handful of arrows, a demon
may drop an enchanted blade, and a dragon sleeps on a hoard. Every item has a
``level`` (see ``items``); a drop is picked near the monster's level, with a
small chance of something well above it, and a smaller one of a cursed piece.

    drop = roll_loot(fallen_monsters, rng)      # Loot(gold, [(Item, count), ...])
    chest = treasure_chest(level=6, rng=rng)
    item, count = random_item(level=4, rng=rng, kinds=("potion",))
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..data.trophies import carries_purse
from .items import ITEMS, TROPHY_OF, Item

# how often each kind of item turns up
KIND_WEIGHTS = {"potion": 28, "ammo": 14, "weapon": 14, "armor": 12, "scroll": 10, "bomb": 8, "accessory": 4,
                "shield": 3, "wand": 3, "instrument": 1}
ITEM_CHANCE_BASE, ITEM_CHANCE_PER_LEVEL, ITEM_CHANCE_MAX = 15, 2, 50   # percent per fallen carrier
MAX_ITEMS_PER_FIGHT = 4                                                # a dragon's hoard comes on top
JACKPOT_CHANCE = 0.05                                                  # a find 3 to 6 levels above its place
TROPHY_CHANCE = 80                                                     # percent per fallen beast; else it is spoilt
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
    """One find suited to ``level`` (1..20): the item and how many pieces of it.

    ``kinds`` limits the choice (a tuple of item kinds); ``cursed=False`` leaves cursed things out."""
    level = max(1, int(level))
    target = level + rng.choice((-3, -2, -1, -1, 0, 0, 0, 1, 1, 2))
    if rng.random() < JACKPOT_CHANCE:
        target = level + rng.randint(3, 6)
    target = max(1, min(20, target))
    weights = {k: w for k, w in KIND_WEIGHTS.items() if kinds is None or k in kinds}
    if not weights:
        raise ValueError(f"no such item kinds: {kinds!r}")
    for _ in range(8):
        kind = rng.choices(list(weights), list(weights.values()))[0]
        # gear far below the level is junk nobody picks up; potions and ammunition stay welcome
        floor = 1 if kind in ("potion", "ammo", "bomb", "scroll") else max(1, target - 6)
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
    return Loot(gold, _merge(found + trophies))


def treasure_chest(level: int, rng, rich: float = 1.0) -> Loot:
    """A chest for a place of the given level: coins and two to four items, one of them
    better than what the monsters around carry. ``rich`` scales the coins."""
    gold = int(level * rng.randint(15, 40) * rich)
    items = [random_item(level, rng) for _ in range(rng.randint(1, 3))]
    items.append(random_item(level + 2, rng, kinds=("weapon", "armor", "shield", "accessory", "wand"), cursed=False))
    return Loot(gold, _merge(items))


def hand_out(members, it: Item, n: int = 1):
    """Give found items to the member who can best use and carry them. Returns that member."""
    def fits(m) -> int:
        if it.kind == "ammo":
            w = m.equipment.get("weapon")
            if w is not None and w.ammo == it.ammo:
                return 2
            return 1 if any(i.ammo == it.ammo for i in m.inventory if i.kind == "weapon") else 0
        if it.kind == "potion" and it.effect == "mana":
            return 2 if m.spells else 0
        return 1 if m.can_use(it) else 0
    who = max(members, key=lambda m: (fits(m), -(m.load + it.weight * n) / max(1.0, m.carrying_capacity)))
    who.give(it, n)
    return who
