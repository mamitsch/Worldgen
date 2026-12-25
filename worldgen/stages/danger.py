"""Danger zones: where the world is tame, where it is deadly, and where a party can begin.

Every world tile has a danger tier from 1 (farmland, where a new party starts) to 9 (land that only the
strongest ever leave). The tier sets two things for its tile:

* the monsters. ``LEVELS`` gives the monster level of the land, ``PACKS`` how much larger its packs are. The
  steps are chosen so that the ``threat`` of a pack (hit points times damage of all its heads) a little more than
  doubles from one tier to the next: the danger grows exponentially. Levels alone could not carry that to tier 9,
  because the floors below still have to fit under the highest level a character can reach.
* the dungeons. A dungeon in a zone of tier t has at most 3 * t floors.

The map is laid out like mountains. Each *heart* is a peak of danger with a dungeon of full depth under it, and
the tier falls off around it, so the way in always leads through weaker land first. High hearts are rare,
middling ones common. Hearts keep their distance from the settlements, and around a number of settlements with an
inn (the *starts*) the land is held at tier 1. ``check`` tells after generation whether a world has what a game
needs; ``run`` lays the zones out again, tamer, until it does.

    world.fields["danger"]        # tier 1..9 per tile
    world.starts                  # (x, y) tiles a new party can begin in, best first
    check(world)                  # {"ok": True, "tiles": {1: 171, 2: 88, ...}, "starts": 9, ...}
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core import distance_to, grid_fbm, mix, normalize, np_rng
from ..model import Site, World, WATER_LAKE
from .biomes import Biome

TIERS = 9
LEVELS = (2.0, 3.0, 5.0, 7.0, 10.0, 13.0, 17.0, 20.0, 23.0)     # monster level of the land per tier
PACKS = (1.0, 1.0, 1.0, 1.0, 1.0, 1.1, 1.3, 1.7, 2.2)           # and how many more heads its packs have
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


DANGER_RULES = DangerRules()


def level_of(tier: int) -> float:
    """Monster level of the land in a zone of the given tier."""
    return LEVELS[max(1, min(TIERS, int(tier))) - 1]


def tier_of(level: float) -> int:
    """The tier whose monster level is nearest to ``level``."""
    return 1 + min(range(TIERS), key=lambda i: abs(LEVELS[i] - level))


def pack_factor(level: float) -> float:
    """How many times the usual heads a hostile pack has in land of this monster level."""
    return float(np.interp(level, LEVELS, PACKS))


def threat(tier: int) -> float:
    """Strength of an ordinary pack of a zone, tier 1 = 1: heads times hit points, times heads times damage."""
    from ..rpg.monsters import DMG_BASE, DMG_PER_LEVEL, HP_BASE, HP_PER_LEVEL

    def one(t):
        n = level_of(t) - 1
        return (HP_BASE + HP_PER_LEVEL * n * (1 + (n + 1) / 80)) * (DMG_BASE + DMG_PER_LEVEL * n) * PACKS[t - 1] ** 2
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
    for tame in range(4):                                 # each further try has fewer and lower hearts
        zones, hearts, starts = _lay_out(world, wildness, DANGER_RULES, tame)
        f["danger"], world.hearts, world.starts = zones, hearts, starts
        if check(world)["ok"]:
            break
    f["wild_level"] = np.asarray(LEVELS, dtype=float)[f["danger"].astype(int) - 1]
    _dig_lairs(world)


# -------------------------------------------------------------- layout ----
def _dry(world: World) -> np.ndarray:
    return ~world.fields["ocean"].astype(bool) & (world.fields["water"] != WATER_LAKE)


def reachable(world: World) -> np.ndarray:
    """Land a party can get to: a city has a portal, and from there or from a start it goes on foot."""
    dry = _dry(world)
    out = np.zeros_like(dry)
    H, W = dry.shape
    todo = [(s.x, s.y) for s in world.sites if s.ruined is None and s.rank == "city" and dry[s.y, s.x]]
    if not todo:                                          # no portals at all: the landmass with the most places to start
        best: list = []
        for s in world.sites:
            if _has_inn(s) and dry[s.y, s.x] and not out[s.y, s.x]:
                part = _flood(world, dry, [(s.x, s.y)], out)
                n = sum(_has_inn(o) and part[o.y, o.x] for o in world.sites)
                best = max(best, [n, int(part.sum()), part], key=lambda t: t[:2]) if best else [n, int(part.sum()), part]
        return best[2] if best else dry
    return _flood(world, dry, todo, out)


def _flood(world: World, dry: np.ndarray, todo: list, seen: np.ndarray) -> np.ndarray:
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


def _pick_starts(world: World, reach: np.ndarray, wildness: np.ndarray, rules: DangerRules) -> list:
    """Settlements with an inn in mild, tame country, spread over the world. Best first."""
    f = world.fields
    harsh = {int(Biome.MOUNTAIN), int(Biome.GLACIER), int(Biome.TUNDRA)}
    size = {"city": 0.0, "town": 0.6, "village": 1.6}
    homes = [s for s in world.sites if _has_inn(s) and reach[s.y, s.x]]
    cost = {s.id: size[s.rank] + 1.5 * (int(f["biome"][s.y, s.x]) in harsh) + 0.5 * float(wildness[s.y, s.x])
            + abs(float(f["temperature"][s.y, s.x]) - 13.0) / 12.0 for s in homes}
    want = max(rules.min_starts, round(float(reach.sum()) * rules.start_share))
    chosen: list = []
    near = {s.id: np.inf for s in homes}
    W = world.config.width
    while homes and len(chosen) < want:
        best = min(homes, key=lambda s: (cost[s.id] + 4.0 * max(0.0, 1.0 - near[s.id] / 6.0), s.id))    # not all in one valley
        homes.remove(best)
        chosen.append(best)
        for s in homes:
            dx = abs(s.x - best.x)
            near[s.id] = min(near[s.id], float(np.hypot(min(dx, W - dx) if world.config.wrap_x else dx, s.y - best.y)))
    return chosen


def _slope(tier: int, rules: DangerRules) -> float:
    return next(s for top, s in rules.slope if tier >= top)


def _lay_out(world: World, wildness: np.ndarray, rules: DangerRules, tame: int) -> tuple:
    cfg = world.config
    H, W = world.shape
    dry, reach = _dry(world), reachable(world)
    rng = np_rng(cfg.seed, "danger", tame)
    area = int(reach.sum())
    homes = _pick_starts(world, reach, wildness, rules)

    # how high the danger may rise at most: low at the settlements, climbing with the distance
    lid = np.full((H, W), float(TIERS))
    settled = dict(rules.settled)
    for s in world.sites:
        if s.ruined is None and s.rank in settled:
            ys, xs, d = _around(world, s.x, s.y)
            lid[ys, xs] = np.minimum(lid[ys, xs], settled[s.rank] + rules.settled_slope * d)
    for s in homes:
        ys, xs, d = _around(world, s.x, s.y)
        lid[ys, xs] = np.minimum(lid[ys, xs], 1.0 + rules.start_slope * np.maximum(0.0, d - rules.start_radius))

    # the ground everything stands on: tiers 1 to 3 after the wildness of the land
    zones = np.ones((H, W))
    if dry.any():
        rough = normalize(wildness) + 0.4 * _noise(world, "danger-ground", 6.0)      # some wild patches everywhere
        lo, hi = np.quantile(rough[dry], [rules.calm, 1.0 - rules.wild])
        zones += (rough > lo).astype(float) + (rough > hi)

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
    for tier, share in rules.hearts:
        n = share * area / 400.0 * 0.75 ** tame
        n = max(int(n) + (rng.random() < n % 1), int(tier == TIERS))
        for _ in range(n):
            height = np.where(free, np.minimum(tier, np.floor(lid + 0.25)), 0)
            top = int(height.max())
            if top < 3:
                break
            y, x = np.unravel_index(int(np.where(height == top, lust - fame * (top >= rules.great) + 0.35 * rng.random((H, W)), -9.0).argmax()), (H, W))
            hearts.append((int(x), int(y), top))
            slope = _slope(top, rules)
            ys, xs, d = _around(world, int(x), int(y))
            if top >= rules.great:
                fame[ys, xs] = np.maximum(fame[ys, xs], 1.5 * np.maximum(0.0, 1.0 - d / REACH))
            free[ys, xs] &= d >= max(1.5, 0.7 * (top - 1) / slope)      # hearts do not crowd each other
            zones[ys, xs] = np.maximum(zones[ys, xs], top - slope * np.maximum(0.0, d - 0.3) * np.where(d > 0, ragged[ys, xs], 1.0))
    zones = np.clip(np.rint(np.minimum(zones, lid)), 1, TIERS).astype(np.int8)
    for x, y, tier in hearts:
        zones[y, x] = tier
    homes.sort(key=lambda s: s.rank == "village")         # best a town: a village has no beds but the common room
    ok = [(s.x, s.y) for s in homes if zones[s.y, s.x] == 1]
    rest = [(s.x, s.y) for s in world.sites if _has_inn(s) and dry[s.y, s.x] and zones[s.y, s.x] == 1]
    starts = ok + [t for t in rest if t not in ok]
    return zones, hearts, list(dict.fromkeys(starts))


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
def check(world: World) -> dict:
    """What a world has to offer: tiles and hearts per tier, starts, and whether that is enough for a game.

    ``problems`` names what is missing: starts, a tier of the lower half, or a way to grow, that is land of
    tier 2 or 3 within three tiles of every start."""
    f, rules = world.fields, DANGER_RULES
    reach = reachable(world)
    zones = f["danger"]
    tiles = {t: int(((zones == t) & reach).sum()) for t in range(1, TIERS + 1)}
    inns = sum(_has_inn(s) and bool(reach[s.y, s.x]) for s in world.sites)
    problems = []
    need = min(rules.min_starts, inns)
    if len(world.starts) < need or not world.starts:
        problems.append(f"only {len(world.starts)} places to start, {max(1, need)} wanted")
    area = max(1, sum(tiles.values()))
    if tiles[1] + tiles[2] < 0.35 * area:
        problems.append("too little tame land")
    if tiles[8] + tiles[9] > 0.08 * area:
        problems.append("too much land of the highest tiers")
    more = distance_to(reach & (zones >= 2), world.config.wrap_x)
    stuck = [t for t in world.starts if more[t[1], t[0]] > 4]
    if len(stuck) > len(world.starts) // 2:
        problems.append("nothing to grow on near most starts")
    hearts = {t: sum(h[2] == t for h in world.hearts) for t in range(1, TIERS + 1)}
    return {"ok": not problems, "problems": problems, "tiles": tiles, "hearts": hearts, "starts": len(world.starts),
            "highest": int(zones[reach].max()) if reach.any() else 1}
