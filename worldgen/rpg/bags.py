"""How much fits into a pack: slots, stacks, weight, and the spatial bags that make room.

A pack has a few slots, more of them in a small party: three carry as much as six, one or two at least twice as much each. Small things of a kind share one (a **stack**), big pieces of gear take two or three. What is
worn takes none, but it weighs. Nobody can pick up more than the slots hold or more than they can carry at all.

**Spatial bags** add slots, and what is inside weighs nothing. Everybody uses up to ``BAGS_WORN`` of them; a bag in
use takes no slot itself. The plain ones take anything. A bag for herbs, for ore or for monster parts costs the same
and holds ``SPECIAL_FACTOR`` times as much, but only of its own sort. Nobody has to move things about: a pack is
always counted as if its owner had packed it well, special bags first, then the heaviest things into the plain bags.

    room_for(ch, item)      # pieces that still fit
    space(ch)               # Space(used=14, slots=24, ...), for a user interface
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

PACK_SLOTS = 12                                            # of a member of a full party ...
PARTY_SLOTS, MOST_SLOTS = 72, 24                           # ... a small one shares the slots of six, up to so many each
BAGS_WORN = 3
SPECIAL_FACTOR = 2.5
GEAR_SLOTS = {"torso": 3, "legs": 2}                       # other worn pieces take one
STACKS = {"ammo": 60, "material": 5, "supply": 6, "light": 12, "trophy": 2, "potion": 5, "bomb": 5, "scroll": 5}
THROWN_STACK = 20

SORTS = {"herb": "herbs and fibre", "ore": "ore and gems", "part": "monster parts, hides and essences"}
_SORT_OF_FAMILY = {"herb": "herb", "fibre": "herb", "ore": "ore", "gem": "ore", "hide": "part", "essence": "part"}
# size: name, slots, price, item level (which decides how big a town must be to sell it)
SIZES = (("small", "Small", 6, 1_200, 3), ("medium", "", 10, 10_000, 9),
         ("large", "Large", 16, 42_000, 14), ("vast", "Vast", 24, 120_000, 20))
_KINDS = (("", "spatial_bag", "Storage Pouch"), ("herb", "herb_bag", "Herb Storage Pouch"),
          ("ore", "ore_bag", "Ore Storage Pouch"), ("part", "trophy_bag", "Trophy Storage Pouch"))
WEIGHT = 1.0                                               # of a bag, whatever is in it


def catalogue(make) -> list:
    """The bags as items; ``make`` is the ``Item`` class."""
    out = []
    for sort, key, name in _KINDS:
        for size, word, slots, price, level in SIZES:
            n = round(slots * SPECIAL_FACTOR) if sort else slots
            out.append(make(f"{size}_{key}", f"{word} {name}".strip(), "bag", None, WEIGHT, price, level=level, slots=n, holds=sort,
                            description=f"{n} more slots for {SORTS[sort] if sort else 'anything'}; what is inside weighs nothing"))
    return out


def sort_of(it) -> str:
    """The special bag a thing belongs into, "" for none."""
    if it.kind == "trophy":
        return "part"
    if it.kind == "material":
        from ..data.reagents import FAMILY_OF
        return _SORT_OF_FAMILY.get(FAMILY_OF.get(it.key, ""), "")
    return ""


def stack_of(it) -> int:
    """Pieces that share a slot."""
    return THROWN_STACK if it.skill == "throwing" else STACKS.get(it.kind, 1)


def slots_each(it) -> int:
    """Slots that one stack takes."""
    if it.kind == "weapon":
        return it.hands
    if it.kind == "shield":
        return 2
    return GEAR_SLOTS.get(it.slot, 1) if it.kind == "armor" else 1


@dataclass(frozen=True)
class Space:
    """What is in a pack and what it could hold."""
    used: int                       # slots taken outside the special bags
    slots: int                      # ... of so many: the pack and the plain bags
    special: tuple = ()             # (sort, used, slots) of every sort the owner has a bag for
    light: float = 0.0              # weight of what lies in bags and is not felt

    @property
    def free(self) -> int:
        return max(0, self.slots - self.used)


def pack_slots(members: int) -> int:
    """Slots of a pack without bags in a party of so many, the fallen included."""
    return max(PACK_SLOTS, min(MOST_SLOTS, round(PARTY_SLOTS / max(1, members))))


def carried(ch) -> dict:
    """key -> (item, count) of everything not worn, bags included."""
    from .items import ITEM_BY_KEY
    out = {k: (ITEM_BY_KEY[k], n) for k, n in ch.ammo.items() if n > 0}
    for it in ch.inventory:
        out[it.key] = (it, out[it.key][1] + 1 if it.key in out else 1)
    return out


def worn(ch) -> list:
    """The bags in use: the roomiest first, if somebody holds more than they can use."""
    return sorted((it for it in ch.inventory if it.kind == "bag"), key=lambda b: (-b.slots, b.key))[:BAGS_WORN]


def pack(things, bags, own: int = PACK_SLOTS) -> Space:
    """Count things into the slots of a pack with these bags and ``own`` slots besides."""
    room: Counter = Counter()
    for b in bags:
        room[b.holds] += b.slots
    in_use = Counter(b.key for b in bags)
    inside: Counter = Counter()
    rows, used, light = [], 0, 0.0
    for it, n in things:
        if it.kind == "bag":
            n -= in_use[it.key]
        if n <= 0:
            continue
        need = -(-n // stack_of(it)) * slots_each(it)
        rows.append((it.weight * n / need, need, sort_of(it) if it.kind != "bag" else ""))
    for heavy, need, sort in sorted(rows, key=lambda r: -r[0]):
        if sort and room[sort] > inside[sort]:
            n = min(need, room[sort] - inside[sort])
            inside[sort] += n
            light += heavy * n
            need -= n
        n = min(need, max(0, room[""] - used))             # the first things counted lie in the plain bags
        light += heavy * n
        used += need
    return Space(used, own + room[""], tuple((s, inside[s], room[s]) for s in SORTS if room[s]), light)


def space(ch) -> Space:
    return pack(carried(ch).values(), worn(ch), pack_slots(ch.party_of))


def can_spare(ch, bag) -> bool:
    """Whether what a character carries still fits, by slots and by weight, once this bag is gone."""
    if sum(i.kind == "bag" for i in ch.inventory) > BAGS_WORN:
        return True
    things, bags = carried(ch), worn(ch)
    if bag not in bags:
        return True
    bags.remove(bag)
    it, n = things[bag.key]
    things[bag.key] = it, n - 1
    s = pack(things.values(), bags, pack_slots(ch.party_of))
    weight = ch.worn_weight + sum(i.weight * k for i, k in things.values()) - s.light
    return s.used <= s.slots and weight <= ch.carrying_capacity


def room_for(ch, it, most: int = 999) -> int:
    """How many more pieces of a thing fit into a pack, by slots and by weight."""
    if it.kind == "bag":                                   # a bag is for use, not for storing
        return max(0, BAGS_WORN - sum(i.kind == "bag" for i in ch.inventory))
    things, bags = carried(ch), worn(ch)
    had = things[it.key][1] if it.key in things else 0
    total = ch.worn_weight + sum(i.weight * n for i, n in things.values())
    own = pack_slots(ch.party_of)
    before = pack(things.values(), bags, own)

    def fits(k: int) -> bool:
        s = pack({**things, it.key: (it, had + k)}.values(), bags, own)
        if s.used > max(s.slots, before.used):             # an overfull pack still takes what needs no slot
            return False
        return total + it.weight * k - s.light <= max(ch.carrying_capacity, total - before.light) + 1e-6

    low, high = 0, most + 1
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if fits(mid) else (low, mid)
    return low
