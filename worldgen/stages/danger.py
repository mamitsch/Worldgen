"""Danger zones: where the world is tame, where it is deadly, and where a party can begin.

Every world tile has a danger tier from 1 (farmland, where a new party starts) to 9 (land that only the
strongest ever leave). The tier sets two things for its tile:

* the monsters. ``LEVELS`` gives the monster level of the land, ``HEADS`` the usual size of its packs. The
  steps are chosen so that the ``threat`` of a pack (hit points times damage of all its heads) a little more than
  doubles from one tier to the next: the danger grows exponentially. Levels alone could not carry that to tier 9,
  because the floors below still have to fit under the highest level a character can reach.
* the dungeons. A dungeon in a zone of tier t has at most 3 * t floors.

The map is laid out like mountains. Each *heart* is a peak of danger with a dungeon of full depth under it, and
the tier falls off around it, so the way in always leads through weaker land first. High hearts are rare,
middling ones common. Hearts keep their distance from the settlements, and around a number of settlements with an
inn (the *starts*) the land is held at tier 1. ``check`` tells after generation whether a world has what a game
needs; ``run`` lays the zones out again, tamer or bolder after what was wrong, until it does.

    world.fields["danger"]        # tier 1..9 per tile
    world.starts                  # (x, y) tiles a new party can begin in, best first
    check(world)                  # {"ok": True, "tiles": {1: 171, 2: 88, ...}, "starts": 9, ...}
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core import grid_fbm, mix, normalize, np_rng
from ..model import Site, World, WATER_LAKE
from .biomes import Biome

TIERS = 9
LEVELS = (2.0, 3.0, 5.0, 7.0, 10.0, 13.0, 17.0, 20.0, 23.0)     # monster level of the land per tier
HEADS = (3.0, 3.0, 3.0, 3.0, 3.0, 3.5, 4.0, 5.0, 6.5)           # and the heads of its packs; loners band together, see ``heads_of``
HEADS_FROM = 3                      # below this tier a loner stays alone: new parties meet it
FLOORS_PER_TIER = 3
WORDS = ("peaceful", "watchful", "restless", "dangerous", "perilous", "deadly", "dreadful", "nightmarish", "apocalyptic")
REACH = 9                           # tiles: beyond this the settlements and hearts have no say
LAIR = "lair"                       # Site.kind of a dungeon entrance in the wilds that belongs to no settlement
_LAIR_NAMES = (("Black", "Howling", "Drowned", "Ashen", "Hungry", "Silent", "Broken", "Crimson", "Blind", "Weeping",
                "Thorned", "Hollow", "Pale", "Rusted", "Shivering", "Gnawed", "Sunken", "Nameless", "Burning", "Moonless"),
               ("Maw", "Pit", "Chasm", "Throat", "Barrow", "Gullet", "Rift", "Den", "Sink", "Stair", "Well", "Cleft"))


@dataclass(frozen=True)
class DangerRules:
    # hearts per 400 tiles of land that can be reached, by tier; where there is room for it a world always gets one of tier 9
    # and of tier 8, so that the climb has no hole near its top
    hearts: tuple[tuple[int, float], ...] = ((9, 1.0), (8, 1.0), (7, 2.0), (6, 3.0), (5, 6.0), (4, 7.0), (3, 5.0))
    great: int = 7                  # hearts from this tier on keep away from each other, so that no corner has them all
    slope: tuple[tuple[int, float], ...] = ((8, 2.0), (6, 1.6), (1, 1.4))       # tiers lost per tile, from this tier up
    ragged: float = 0.35            # how uneven the outline of a zone is
    calm: float = 0.62              # share of the land that is tier 1 before hearts are set; the wildest of the rest ...
    wild: float = 0.10              # ... this share is tier 3
    start_share: float = 1 / 45     # tame starts per tile of land that can be reached, at least ``min_starts``
    min_starts: int = 4
    start_radius: float = 1.5       # tiles around a start that stay at tier 1 ...
    start_slope: float = 1.5        # ... beyond that the danger may rise by this much per tile
    # highest tier at a living place and its rise per tile around it: city, town, village, farm or mine
    settled: tuple[tuple[str, int], ...] = (("city", 2), ("town", 2), ("village", 3), ("hamlet", 4))
    settled_slope: float = 2.0
    inn_distance: float = 4.0       # a small world has farms everywhere: its highest heart only keeps this far from inns
    rest_slope: tuple[int, int] = (2, 4)        # highest tier within one and two tiles of a start that is not held tame
    rest_distance: float = 3.0      # tiles between such a start and every other one
    grow_within: int = 4            # tiles on foot from a start to land of tier 2 or more
    summit: int = 7                 # a world with ``summit_area`` tiles of land needs a heart of this tier
    summit_area: int = 60


DANGER_RULES = DangerRules()


def level_of(tier: int) -> float:
    """Monster level of the land in a zone of the given tier."""
    return LEVELS[max(1, min(TIERS, int(tier))) - 1]


def tier_of(level: float) -> int:
    """The tier whose monster level is nearest to ``level``."""
    return 1 + min(range(TIERS), key=lambda i: abs(LEVELS[i] - level))


def heads_of(level: float) -> float:
    """Heads a hostile pack has at least, on average, in land of this monster level; 0 where packs stay as they are."""
    return float(np.interp(level, LEVELS, HEADS)) if level >= LEVELS[HEADS_FROM - 1] else 0.0


def threat(tier: int) -> float:
    """Strength of an ordinary pack of a zone, tier 1 = 1: heads times hit points, times heads times damage."""
    from ..rpg.monsters import DMG_BASE, DMG_PER_LEVEL, HP_BASE, HP_PER_LEVEL

    def one(t):
        n = level_of(t) - 1
        return (HP_BASE + HP_PER_LEVEL * n * (1 + (n + 1) / 80)) * (DMG_BASE + DMG_PER_LEVEL * n) * HEADS[t - 1] ** 2
    return one(max(1, min(TIERS, int(tier)))) / one(1)


def max_floors(tier: int) -> int:
    return FLOORS_PER_TIER * max(1, min(TIERS, int(tier)))


def run(world: World) -> None:
    """World stage: danger tiers, the lairs under their hearts, and the starts."""
    cfg = world.config
    f = world.fields
    if not cfg.danger_zones:                              # worlds of older saves keep the land they had
        f["danger"] = np.array([[tier_of(v) for v in row] for row in f["wild_level"]], dtype=np.int8)
        return
    wildness = f["wild_level"]                            # as the fauna stage found it: savagery, magic, evil
    tame = bold = rough = 0
    best = None
    for _ in range(6):
        f["danger"], world.hearts, world.starts = laid = _lay_out(world, wildness, DANGER_RULES, tame, bold, rough)
        faults = _faults(world)
        if best is None or len(faults) < best[0]:
            best = len(faults), laid
        if not faults:
            break
        tame += "wild" in faults                          # fewer hearts
        rough += "starts" in faults                       # more land of tier 2, so that more places have something to grow on
        bold += "low" in faults or "gap" in faults        # more hearts, fewer places held tame
    f["danger"], world.hearts, world.starts = best[1]
    f["wild_level"] = np.asarray(LEVELS, dtype=float)[f["danger"].astype(int) - 1]
    _dig_lairs(world)


# -------------------------------------------------------------- layout ----
def dry_land(world: World) -> np.ndarray:
    return ~world.fields["ocean"].astype(bool) & (world.fields["water"] != WATER_LAKE)


def reachable(world: World) -> np.ndarray:
    """Land a party can get to: the waystones of the cities know each other, and from there or from a start it goes on foot."""
    dry = dry_land(world)
    out = np.zeros_like(dry)
    H, W = dry.shape
    todo = [(s.x, s.y) for s in world.sites if s.ruined is None and s.rank == "city" and dry[s.y, s.x]]
    if not todo:                                          # no city at all: the landmass with the most places to start
        best: list = []
        for s in world.sites:
            if _has_inn(s) and dry[s.y, s.x] and not out[s.y, s.x]:
                part = landmass(world, dry, [(s.x, s.y)], out)
                n = sum(_has_inn(o) and part[o.y, o.x] for o in world.sites)
                best = max(best, [n, int(part.sum()), part], key=lambda t: t[:2]) if best else [n, int(part.sum()), part]
        return best[2] if best else dry
    return landmass(world, dry, todo, out)


def landmass(world: World, dry: np.ndarray, todo: list, seen: np.ndarray) -> np.ndarray:
    """All dry land that can be walked to from the given tiles; it is marked in ``seen``, too."""
    H, W = dry.shape
    part = np.zeros_like(dry)
    for x, y in todo:
        part[y, x] = True
    todo = list(todo)
    while todo:
        x, y = todo.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = (x + dx) % W if world.config.wrap_x else x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and dry[ny, nx] and not part[ny, nx]:
                part[ny, nx] = True
                todo.append((nx, ny))
    seen |= part
    return part


def _has_inn(site) -> bool:
    return site.ruined is None and site.rank in ("city", "town", "village")


def _around(world: World, x: int, y: int) -> tuple:
    """(rows, columns, distances) of the tiles within ``REACH`` of a tile. No rule looks farther than that."""
    H, W = world.shape
    ys = np.arange(max(0, y - REACH), min(H, y + REACH + 1))
    if world.config.wrap_x:
        dx = np.arange(-min(REACH, (W - 1) // 2), min(REACH, W // 2) + 1)
        xs = (x + dx) % W
    else:
        xs = np.arange(max(0, x - REACH), min(W, x + REACH + 1))
        dx = xs - x
    return *np.ix_(ys, xs), np.hypot(dx[None, :], (ys - y)[:, None])


def _noise(world: World, name: str, tiles: float) -> np.ndarray:
    """Noise from 0 to 1 with features of about ``tiles`` tiles, whatever the size of the world."""
    H, W = world.shape
    return normalize(grid_fbm(H, W, mix(world.config.seed, name), max(H, W) / tiles, 2, world.config.wrap_x))


def _pick_starts(world: World, reach: np.ndarray, wildness: np.ndarray, rules: DangerRules, bold: int = 0) -> list:
    """Settlements with an inn in mild, tame country, spread over the world. Best first."""
    f = world.fields
    harsh = {int(Biome.MOUNTAIN), int(Biome.GLACIER), int(Biome.TUNDRA)}
    size = {"city": 0.0, "town": 0.6, "village": 1.6}
    homes = [s for s in world.sites if _has_inn(s) and reach[s.y, s.x]]
    cost = {s.id: size[s.rank] + 1.5 * (int(f["biome"][s.y, s.x]) in harsh) + 0.5 * float(wildness[s.y, s.x])
            + abs(float(f["temperature"][s.y, s.x]) - 13.0) / 12.0 for s in homes}
    want = max(rules.min_starts, round(float(reach.sum()) * rules.start_share))
    want = max(2, want - bold)
    chosen: list = []
    near = {s.id: np.inf for s in homes}
    while homes and len(chosen) < want:
        best = min(homes, key=lambda s: (cost[s.id] + 4.0 * max(0.0, 1.0 - near[s.id] / 6.0), s.id))    # not all in one valley
        homes.remove(best)
        chosen.append(best)
        for s in homes:
            near[s.id] = min(near[s.id], _apart(world, (s.x, s.y), (best.x, best.y)))
    return chosen


def _slope(tier: int, rules: DangerRules) -> float:
    return next(s for top, s in rules.slope if tier >= top)


def _lay_out(world: World, wildness: np.ndarray, rules: DangerRules, tame: int, bold: int = 0, rough: int = 0) -> tuple:
    cfg = world.config
    H, W = world.shape
    dry, reach = dry_land(world), reachable(world)
    rng = np_rng(cfg.seed, "danger", tame, *([bold, rough] if bold or rough else []))
    area = int(reach.sum())
    homes = _pick_starts(world, reach, wildness, rules, bold)

    # how high the danger may rise at most: low at the settlements, climbing with the distance
    lid, bare = np.full((H, W), float(TIERS)), np.full((H, W), float(TIERS))       # ``bare``: only inns and starts count
    settled = dict(rules.settled)
    for s in world.sites:
        if s.ruined is None and s.rank in settled:
            ys, xs, d = _around(world, s.x, s.y)
            lid[ys, xs] = np.minimum(lid[ys, xs], settled[s.rank] + rules.settled_slope * d)
        if _has_inn(s):
            ys, xs, d = _around(world, s.x, s.y)
            bare[ys, xs] = np.where(d < rules.inn_distance, np.minimum(bare[ys, xs], lid[ys, xs]), bare[ys, xs])
    for s in homes:
        ys, xs, d = _around(world, s.x, s.y)
        held = 1.0 + rules.start_slope * np.maximum(0.0, d - rules.start_radius)
        lid[ys, xs], bare[ys, xs] = np.minimum(lid[ys, xs], held), np.minimum(bare[ys, xs], held)

    # the ground everything stands on: tiers 1 to 3 after the wildness of the land
    zones = np.ones((H, W))
    if dry.any():
        wilds = normalize(wildness) + 0.4 * _noise(world, "danger-ground", 6.0)      # some wild patches everywhere
        lo, hi = np.quantile(wilds[dry], [rules.calm * 0.7 ** rough, 1.0 - rules.wild])
        zones += (wilds > lo).astype(float) + (wilds > hi)

    # hearts, highest first
    free, old = reach.copy(), np.zeros((H, W))            # a heart lies in the wilds, or better under an old ruin or vault
    for s in world.sites:
        lived_in = s.ruined is None and s.kind != "precursor_vault"
        free[s.y, s.x] &= not lived_in
        old[s.y, s.x] = not lived_in
    lust = normalize(wildness) + 0.35 * _noise(world, "danger-hearts", 4.0) + 0.5 * old
    ragged = 1.0 + rules.ragged * (2.0 * _noise(world, "danger-edge", 2.4) - 1.0)
    hearts: list[tuple[int, int, int]] = []
    fame = np.zeros((H, W))                               # near a great heart: the next one lies elsewhere
    for tier, share in rules.hearts if homes else ():     # nobody lives here who could go there
        n = share * area / 400.0 * 0.75 ** tame * 1.3 ** bold
        n = max(int(n) + (rng.random() < n % 1), int(tier >= TIERS - 1))
        for _ in range(n):
            height = np.where(free, np.minimum(tier, np.floor(lid + 0.25)), 0)
            top = int(height.max())
            doomed = not hearts and top < tier            # no such wilds here: the farms around the highest heart are lost
            if doomed:
                height = np.where(free, np.minimum(tier, np.floor(bare + 0.25)), 0)
                top = int(height.max())
                if top < tier and cfg.courts:             # an inn at every corner: a small, steep zone, its rim still under the lid
                    height = np.where(free, np.minimum(tier, np.floor(bare + 2.25)), 0)
                    top = int(height.max())
            if top < 3:
                break
            y, x = np.unravel_index(int(np.where(height == top, lust - fame * (top >= rules.great) + 0.35 * rng.random((H, W)), -9.0).argmax()), (H, W))
            hearts.append((int(x), int(y), top))
            slope = _slope(top, rules)
            ys, xs, d = _around(world, int(x), int(y))
            if doomed:
                lid[ys, xs] = np.where(d <= (top - 1) / slope, bare[ys, xs], lid[ys, xs])
            if top >= rules.great:
                fame[ys, xs] = np.maximum(fame[ys, xs], 1.5 * np.maximum(0.0, 1.0 - d / REACH))
            free[ys, xs] &= d >= max(1.5, 0.7 * (top - 1) / slope)      # hearts do not crowd each other
            zones[ys, xs] = np.maximum(zones[ys, xs], top - slope * np.maximum(0.0, d - 0.3) * np.where(d > 0, ragged[ys, xs], 1.0))
    zones = np.clip(np.rint(np.minimum(zones, lid)), 1, TIERS).astype(np.int8)
    for x, y, tier in hearts:
        zones[y, x] = tier
    homes.sort(key=lambda s: s.rank == "village")         # best a town: a village has no beds but the common room
    ok = [(s.x, s.y) for s in homes if zones[s.y, s.x] == 1]
    walk = _steps_to(world, dry, zones >= 2, rules.grow_within)       # no use to start where there is nothing to grow on
    starts = [t for t in dict.fromkeys(ok) if walk[t[1], t[0]] <= rules.grow_within]
    near, far = rules.rest_slope                          # more places turned out mild: those with room and quiet neighbours
    for s in sorted(world.sites, key=lambda s: (s.rank == "village", s.id)):
        if not (_has_inn(s) and reach[s.y, s.x] and zones[s.y, s.x] == 1 and walk[s.y, s.x] <= rules.grow_within):
            continue
        ys, xs, d = _around(world, s.x, s.y)
        land = np.where(dry[ys, xs], zones[ys, xs], 0)
        if land[d < 1.5].max() > near or land[d < 2.5].max() > far:
            continue
        if all(_apart(world, (s.x, s.y), t) >= rules.rest_distance for t in starts):
            starts.append((s.x, s.y))
    return zones, hearts, starts


def _apart(world: World, a: tuple, b: tuple) -> float:
    dx, W = abs(a[0] - b[0]), world.config.width
    return float(np.hypot(min(dx, W - dx) if world.config.wrap_x else dx, a[1] - b[1]))


def _dig_lairs(world: World) -> None:
    """A dungeon entrance under every heart that has no ruin or vault of its own."""
    rng = np_rng(world.config.seed, "lairs")
    sites = {(s.x, s.y): s for s in world.sites}
    names = {s.name for s in world.sites}
    for x, y, tier in world.hearts:
        if (x, y) in sites:
            continue
        for _ in range(50):
            name = " ".join(words[int(rng.integers(len(words)))] for words in _LAIR_NAMES)
            if name not in names:
                break
        names.add(name)
        world.sites.append(Site(len(world.sites), name, LAIR, x, y, None, 0, notes=f"heart of a zone of danger {tier}"))


# --------------------------------------------------------------- check ----
def _steps_to(world: World, dry: np.ndarray, goal: np.ndarray, most: int) -> np.ndarray:
    """Tiles to walk over land to the nearest tile of ``goal``; ``most`` + 1 where it is farther."""
    out = np.where(goal & dry, 0, most + 1)
    for n in range(1, most + 1):
        there = out == n - 1
        step = np.zeros_like(there)
        step[1:] |= there[:-1]
        step[:-1] |= there[1:]
        step[:, 1:] |= there[:, :-1]
        step[:, :-1] |= there[:, 1:]
        if world.config.wrap_x:
            step[:, 0] |= there[:, -1]
            step[:, -1] |= there[:, 0]
        out[step & dry & (out > n)] = n
    return out


def _tiles(world: World, reach: np.ndarray) -> dict:
    zones = world.fields["danger"]
    return {t: int(((zones == t) & reach).sum()) for t in range(1, TIERS + 1)}


def _faults(world: World) -> dict:
    """What a world lacks for a game: key -> text."""
    rules = DANGER_RULES
    reach = reachable(world)
    zones, tiles = world.fields["danger"], _tiles(world, reach)
    out = {}
    need = max(1, min(rules.min_starts - 1, sum(_has_inn(s) and bool(reach[s.y, s.x]) for s in world.sites)))
    if len(world.starts) < need:
        out["starts"] = f"only {len(world.starts)} places to start with something to grow on in reach, {need} wanted"
    area = max(1, sum(tiles.values()))
    if tiles[1] + tiles[2] < 0.35 * area:
        out["wild"] = "too little tame land"
    if tiles[8] + tiles[9] > 0.08 * area:
        out["wild"] = "too much land of the highest tiers"
    tops = sorted(h[2] for h in world.hearts)
    summit = TIERS if world.config.courts else rules.summit      # goblin and kobold realms crowd the land: ask again for the highest
    if area >= rules.summit_area and (not tops or tops[-1] < summit):
        out["low"] = f"no heart of tier {summit} or more"
    level = LEVELS[1] + FLOORS_PER_TIER                   # what the catacombs of the starts and their surroundings teach
    for t in tops:
        if level_of(t) > level + 1:
            out["gap"] = f"no dungeon has floors of level {level + 1:.0f} to {level_of(t):.0f}"
        level = max(level, level_of(t) + max_floors(t))
    return out


def check(world: World) -> dict:
    """What a world has to offer: tiles and hearts per tier, starts, and whether that is enough for a game.

    ``problems`` names what is missing: starts (each has land to grow on within a walk), tame land, a high goal, or dungeon floors of some level on the way there."""
    reach = reachable(world)
    faults = _faults(world)
    hearts = {t: sum(h[2] == t for h in world.hearts) for t in range(1, TIERS + 1)}
    return {"ok": not faults, "problems": list(faults.values()), "tiles": _tiles(world, reach), "hearts": hearts,
            "starts": len(world.starts), "highest": int(world.fields["danger"][reach].max()) if reach.any() else 1}
