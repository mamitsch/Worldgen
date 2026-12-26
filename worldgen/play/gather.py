"""Gathering: ore from the ground, herbs and wood from the land, and what grows in dungeons.

    seams(world, x, y, reach(party), around=2)          # what a search of the ground finds, nearest first
    mine(party, world, x, y, mined, clock)              # dig where the party stands
    pick(party, plants, danger, x, y, clock)            # herbs around the party
    nodes(seed, depth, floor)                           # veins, fungi and crystals of a dungeon floor

The ore is the real one: a miner takes what the voxels below hold. The ground is worked in patches of six by six
steps, and each mineral of a patch can be taken once. The best gatherer of the party does the work; skill reaches
deeper, brings more and is needed for the rarer materials. Every function returns a ``Take``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..core import py_rng
from ..data import flora
from ..data import materials as M
from ..data.reagents import FOLK_HERBS, HERB_OF, ORE_OF, grade_at, of_grade, pick_grade
from ..rpg.crafts import ATTEMPT_BELOW, MASTERY, ability, best_crafter, chance_of, difficulty, practise
from ..rpg.items import ITEM_BY_KEY
from ..rpg.loot import hand_out, stack_name

PATCH = 6
SHALLOW = 8                             # levels below the ground that anybody can dig; half a level more per point of Mining
DIG_MINUTES, MINUTES_PER_LEVEL = 20, 3
PICK_RADIUS, PICK_MINUTES = 3, 5
FELL_MINUTES = 30
RARE_HERB = 25                          # percent per herb picked in dangerous land to be one of a higher grade
NODES_PER_FLOOR = (1, 3)
NODE_MINUTES = 20
NODE_DAYS = 7                           # after which a worked node has grown again
_MINERAL = {M.mid(k): k for k in ORE_OF if k in M.BY_KEY}
_MINERAL_IDS = np.array(sorted(_MINERAL))
NODE_KINDS = {"ore": ("mining", "a vein of ore"), "crystal": ("mining", "a cluster of crystals"), "fungus": ("herbalism", "a patch of rare growth")}


@dataclass
class Take:
    """What came of it. ``items``: (Item, pieces, who carries it)."""
    text: str
    minutes: int = 0
    items: list = field(default_factory=list)
    used: list = field(default_factory=list)            # patches or plants that are gone now


@dataclass(frozen=True)
class Seam:
    patch: tuple[int, int]
    mineral: str
    depth: int                          # levels below the surface
    volume: int                         # voxels within reach
    dx: int                             # steps from where the search was made
    dy: int

    @property
    def id(self) -> tuple:
        return (*self.patch, self.mineral)


def reach(party) -> int:
    """How deep the best miner of the party can dig."""
    return SHALLOW + best_crafter(party, "mining").skill("mining") // 2


def seams(world, x: int, y: int, deep: int, around: int = 0, mined=()) -> list[Seam]:
    """Minerals within ``deep`` levels under the patch of a column and ``around`` patches on every side."""
    cfg, s = world.config, world.config.chunk_size
    out = []
    for j in range(-around, around + 1):
        for i in range(-around, around + 1):
            px, py = x // PATCH + i, y // PATCH + j
            gx, gy = px * PATCH, py * PATCH
            if cfg.wrap_x:
                gx %= cfg.world_voxels_x
            if not (0 <= gx < cfg.world_voxels_x and 0 <= gy < cfg.region_height * s):
                continue
            c = world.chunk(gx // s, gy // s)
            lx, ly = gx % s, gy % s
            box, top = c.materials[lx:lx + PATCH, ly:ly + PATCH], c.surface[lx:lx + PATCH, ly:ly + PATCH]
            low = max(0, int(top.min()) - deep)
            part = box[:, :, low:int(top.max()) + 1]
            mask = np.isin(part, _MINERAL_IDS)
            if not mask.any():
                continue
            ax, ay, az = np.nonzero(mask)
            depth = top[ax, ay] - (az + low)
            ids = part[ax, ay, az]
            for m in np.unique(ids):
                d = depth[(ids == m) & (depth >= 0) & (depth <= deep)]
                seam = Seam((gx // PATCH, py), _MINERAL[int(m)], int(d.min()) if len(d) else 0, len(d),
                            0 if not i else i * PATCH + PATCH // 2 - x % PATCH, 0 if not j else j * PATCH + PATCH // 2 - y % PATCH)
                if len(d) and seam.id not in mined:
                    out.append(seam)
    return sorted(out, key=lambda q: (max(abs(q.dx), abs(q.dy)), q.depth, q.mineral))


def too_hard(who, skill: str, level: int) -> bool:
    """Whether something of this level is beyond a gatherer."""
    return level > who.level + MASTERY or not chance_of(ability(who, skill), difficulty(level))


def _share(party, found: list) -> list:
    living = [m for m in party if m.alive]
    return [(ITEM_BY_KEY[k], part, m) for k, n in found if n > 0 for m, part in hand_out(living, ITEM_BY_KEY[k], n)]


def _names(items: list) -> str:
    return ", ".join(f"{stack_name(it, n)} ({who.name if who is not None else 'left on the ground'})" for it, n, who in items)


def mine(party, world, x: int, y: int, mined, clock) -> Take:
    """Dig for the nearest mineral under the party that the miner is up to. ``mined``: ids of the seams already taken."""
    who = best_crafter(party, "mining")
    here = seams(world, x, y, reach(party), 0, mined)
    if not here:
        return Take("There is no ore within reach under this ground. Search (F) tells where to dig.")
    seam = next((q for q in here if not too_hard(who, "mining", ITEM_BY_KEY[ORE_OF[q.mineral][0]].level)), None)
    if seam is None:
        return Take(f"There is {signs_of(here[0].mineral)} below, but it is beyond the skill of {who.name}.")
    rng = py_rng("mine", world.config.seed, *seam.id, clock.minutes)
    main, *more = ORE_OF[seam.mineral]
    level = ITEM_BY_KEY[main].level
    n = 1 + min(5, seam.volume // 8) + rng.randint(0, 1 + who.skill("mining") // 25)
    well = rng.randint(1, 100) <= chance_of(ability(who, "mining"), difficulty(level))
    n = n if well else n // 2
    found = [(main, n)] + [(k, n // 3) for k in more if not too_hard(who, "mining", ITEM_BY_KEY[k].level)]
    learned = practise(who, "mining", level, rng)
    minutes = DIG_MINUTES + MINUTES_PER_LEVEL * seam.depth
    items = _share(party, found)
    what = seam.mineral.replace("_", " ")
    deep = "at the surface" if seam.depth == 0 else f"{seam.depth} level{'s' * (seam.depth > 1)} down"
    text = f"{who.name} digs out {what} {deep}: {_names(items)}." if items else f"{who.name} digs for {what} {deep}, but the seam crumbles to dust."
    return Take(text + (f" {who.name} improves in Mining." if learned else ""), minutes, items, [seam.id])


# ------------------------------------------------------------------- plants
def minerals_of(key: str) -> tuple[str, ...]:
    """Names of the minerals that hold an ore, as ``seams`` and Search call them."""
    return tuple(mineral.replace("_", " ") for mineral, ores in ORE_OF.items() if ores[0] == key)


def signs_of(mineral: str) -> str:
    """"hematite (Iron Ore)": a mineral with the name of what it gives, where the two differ."""
    name, ore = mineral.replace("_", " "), ITEM_BY_KEY[ORE_OF[mineral][0]].name
    return name if ore.lower() == name else f"{name} ({ore})"


def material_of(species: str) -> str | None:
    """The material a plant gives, None for food and weeds."""
    plant = flora.BY_KEY.get(species)
    if plant is None or plant.kind in ("tree", "fungus_tree"):
        return "wood" if plant is not None and "wood" in plant.products else None
    return next((m for product, m in HERB_OF if product in plant.products), FOLK_HERBS.get(species))


def pick(party, plants: list, danger: float, seed: int, clock) -> Take:
    """Pick herbs. ``plants``: (x, y, species) around the party, the nearest first; the first says what is looked for."""
    want = material_of(plants[0][2])
    who = best_crafter(party, "herbalism")
    level = ITEM_BY_KEY[want].level
    if too_hard(who, "herbalism", level):
        return Take(f"{ITEM_BY_KEY[want].name} grows here, but {who.name} does not know how to gather it. It takes more Herbalism.")
    rng = py_rng("pick", seed, *plants[0][:2], clock.minutes)
    spots = [p for p in plants if material_of(p[2]) == want][:1 + who.skill("herbalism") // 20]
    chance = chance_of(ability(who, "herbalism"), difficulty(level))
    found: dict[str, int] = {}
    for _ in spots:
        key = want
        if want != "fibre" and grade_at(danger) > 1 and rng.randint(1, 100) <= RARE_HERB:
            rare = of_grade("herb", pick_grade(danger, rng))
            key = want if too_hard(who, "herbalism", ITEM_BY_KEY[rare].level) else rare
        found[key] = found.get(key, 0) + (rng.randint(1, 100) <= chance)
    learned = practise(who, "herbalism", max((ITEM_BY_KEY[k].level for k in found)), rng)
    items = _share(party, list(found.items()))
    name = plants[0][2].replace("_", " ")
    text = f"{who.name} gathers {name}: {_names(items)}." if items else f"{who.name} gathers {name}, but spoils it."
    return Take(text + (f" {who.name} improves in Herbalism." if learned else ""), PICK_MINUTES * len(spots), items, [p[:2] for p in spots])


def fell(party, at: tuple[int, int], species: str, seed: int, clock) -> Take:
    """Cut wood from a tree."""
    rng = py_rng("fell", seed, *at)
    items = _share(party, [("wood", rng.randint(3, 6))])
    return Take(f"The party fells the {species.replace('_', ' ')}: {_names(items)}.", FELL_MINUTES, items, [at])


def found_in(world, tx: int, ty: int, deep: int = 20) -> list[tuple[str, float, int]]:
    """What a party can gather in a world tile: (material, share of all finds, skill it takes at least), the most
    common first. It looks at a few spots of the tile, so rare things may be missing; ores deeper than ``deep``
    levels do not count. Mining gets the ores and gems, Herbalism the herbs and fibre."""
    cfg = world.config
    n = cfg.region_tiles_per_world_tile
    count: dict[str, int] = {}
    for i, j in ((n // 4, n // 4), (3 * n // 4, n // 4), (n // 4, 3 * n // 4), (3 * n // 4, 3 * n // 4)):
        c = world.chunk(tx * n + i, ty * n + j)
        for q in seams(world, *(o + cfg.chunk_size // 2 for o in c.origin), deep, cfg.chunk_size // PATCH // 2 - 1):
            key = ORE_OF[q.mineral][0]
            count[key] = count.get(key, 0) + 1
        for p in c.plants:
            key = material_of(p.species) if p.layer == 0 else None
            if key and key != "wood":
                count[key] = count.get(key, 0) + 1
    total = sum(count.values())
    return [(k, v / total, max(0, difficulty(ITEM_BY_KEY[k].level) - ATTEMPT_BELOW)) for k, v in sorted(count.items(), key=lambda t: (-t[1], t[0]))]


# ----------------------------------------------------------------- dungeons
@dataclass(frozen=True)
class Node:
    """Something to gather on a dungeon floor."""
    id: int
    kind: str                           # key of ``NODE_KINDS``
    material: str
    count: int

    @property
    def skill(self) -> str:
        return NODE_KINDS[self.kind][0]


def nodes(seed: int, depth: int, floor) -> dict[tuple[int, int], Node]:
    """What can be gathered on a floor, by place. Worked out on its own, so the floor itself stays as it is."""
    rng = py_rng("nodes", seed, depth)
    solid = {floor.up, floor.down, floor.gate, *floor.traps, *floor.chests, *floor.fountains} - {None}
    out = {}
    places = {r.id: floor.places(r, solid, corners=False) for r in floor.rooms}
    for i in range(rng.randint(*NODES_PER_FLOOR)):
        free = [t for spots in places.values() for t in spots]          # veins and growth sit at the walls
        if not free:
            break
        at = rng.choice(free)
        solid.add(at)
        room = floor.room_at(*at)
        places[room.id] = floor.places(room, solid, corners=False)
        kind = rng.choices(("ore", "fungus", "crystal"), (4, 3, 3))[0]
        grade = pick_grade(floor.tier, rng)
        if kind == "crystal":
            key = of_grade("essence", grade) if rng.random() < 0.6 else "precious_gem" if floor.tier >= 20 else "gemstone"
        else:
            key = of_grade("ore" if kind == "ore" else "herb", grade)
        out[at] = Node(i, kind, key, rng.randint(1, 2) if "gem" in key else rng.randint(2, 4))
    return out


def work_node(party, node: Node, rng) -> tuple[Take, bool]:
    """Gather from a node. (what came of it, whether it is used up): beyond the gatherer it stays."""
    who = best_crafter(party, node.skill)
    it = ITEM_BY_KEY[node.material]
    if too_hard(who, node.skill, it.level):
        return Take(f"{it.name}. It is beyond the skill of {who.name}: it takes {'Mining' if node.skill == 'mining' else 'Herbalism'} "
                    f"{max(0, difficulty(it.level) - 20)} and level {it.level - MASTERY}."), False
    well = rng.randint(1, 100) <= chance_of(ability(who, node.skill), difficulty(it.level))
    n = node.count + who.skill(node.skill) // 50 if well else max(1, node.count // 2)
    learned = practise(who, node.skill, it.level, rng)
    items = _share(party, [(it.key, n)])
    text = f"{who.name} gathers {_names(items)}." + ("" if well else " Much of it is spoiled.")
    if learned:
        text += f" {who.name} improves in {'Mining' if node.skill == 'mining' else 'Herbalism'}."
    return Take(text, NODE_MINUTES, items), True
