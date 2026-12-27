"""Stage 9 - the living world: cities, towns, villages, farms and mines.

History leaves every surviving realm with a handful of large sites. This stage
turns them into a settled land:

* every living site gets a ``rank`` by its people (city, town, village) and a
  history "town" is renamed to city or village where its size says so;
* each realm claims the land around its sites (field ``territory``);
* every town is given its countryside: villages on the land the people like to
  live on, farms where the climate feeds them and mines where the rock of the
  tile really carries ore (the same host rules the voxel stage places deposits
  with). What is grown and dug depends on the people as well as on the land:
  dwarves raise cave fungus under the mountain, elves keep forest gardens;
* towns that trade with, border or were taken from a compatible people house
  some of them (``Site.residents``, ``Site.mixed``), see data/relations.py;
* where humans live with or near dwarves, elves or Yao, their half children have a quarter
  of their own (``Site.quarter``), mostly looked down on by the rest of the town;
* every site is given its ground (``rx``, ``ry``, ``extent`` in region tiles),
  off the river, so that layout.py can put its buildings and fields into the
  detailed areas.

Like history it is a pure function of the seed: one generator seeded with
(seed, "settlements") and loops in a fixed order.
"""
from __future__ import annotations

import math

import numpy as np

from ..core import py_rng, wrap_delta
from ..data import materials as M
from ..data.cultures import CULTURE_BY_RACE
from ..data.races import RACE_BY_KEY
from ..data.relations import HALVES, MIXING, compatibility, great
from ..model import Site, World
from .biomes import Biome, CATEGORY

_NO_LAND = ("ocean", "lake", "glacier")
_RANK_REACH = {"village": 2.2, "town": 3.2, "city": 4.6}
_GROVE = ("elf", "faerie", "trynnie")
_HAS_FIELDS = {"grain farm", "cattle ranch", "horse pasture", "vineyard", "sheep pasture", "orchard", "rice paddies",
               "oasis gardens", "reindeer herd", "goat pasture", "goat herd", "forest garden", "pipeweed farm",
               "sky terraces", "terraced fields", "monastery garden", "thrall farm", "fungus caverns", "brood pools",
               "spawning pools", "reed and eel farm"}
PONDS = {"brood pools", "spawning pools", "reed and eel farm", "rice paddies"}
PASTURES = {"cattle ranch", "horse pasture", "sheep pasture", "reindeer herd", "goat pasture", "goat herd"}
_VILLAGE = {"forest": "woodcutters' village", "hills": "herders' village", "mountain": "mountain village",
            "wetland": "marsh village", "desert": "caravan village", "tundra": "hunters' village",
            "grassland": "farming village"}
_VILLAGE_GOODS = {"woodcutters' village": ("timber", "charcoal"), "herders' village": ("wool", "cheese"),
                  "mountain village": ("stone", "goats"), "marsh village": ("reeds", "peat"),
                  "caravan village": ("salt", "dates"), "hunters' village": ("furs", "meat"),
                  "farming village": ("grain", "vegetables"), "fishing village": ("fish", "salt")}
_COAL = {"lignite", "bituminous_coal"}
_QUARRY = {"marble", "granite", "limestone", "sandstone", "slate", "basalt", "obsidian", "diorite", "gabbro", "dolomite"}


class _Land:
    """Tile data the stage looks at, as plain lists."""

    def __init__(self, world: World):
        f, cfg = world.fields, world.config
        self.w, self.cfg = world, cfg
        self.H, self.W = world.shape
        self.cat = [[CATEGORY[Biome(int(b))] for b in row] for row in f["biome"]]
        self.river = (f["water"] == 3).tolist()
        self.temp = f["temperature"].tolist()
        self.rain = f["rainfall"].tolist()
        self.flux = f["arcane_flux"].tolist()
        self.sav = f["savagery"].tolist()
        self.align = f["alignment"].tolist()
        self.volc = f["volcanism"].tolist()
        self.stress = f["stress"].tolist()

    def around(self, x, y):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if self.cfg.wrap_x:
                nx %= self.W
            if 0 <= nx < self.W and 0 <= ny < self.H:
                yield nx, ny

    def coastal(self, x, y):
        return any(self.cat[ny][nx] in ("ocean", "lake") for nx, ny in self.around(x, y))

    def dist(self, ax, ay, bx, by):
        return math.hypot(wrap_delta(ax - bx, self.W, self.cfg.wrap_x), ay - by)


# ---------------------------------------------------------------- ground ----
def plan_tiles(site) -> int:
    """Side of a site's floor plan in region tiles (see history/ruins.py)."""
    return 2 if site.peak_population >= 1500 and site.style != "vault" else 1


def _ground(world: World, site: Site, extent: int) -> None:
    """Pick the region tiles a site stands on: as central in its world tile as the rivers allow."""
    cfg = world.config
    n, S, vpt = cfg.region_tiles_per_world_tile, cfg.region_tile_voxels, cfg.voxels_per_tile
    half = extent * S / 2
    # sea and lake: the middle and the four corners of the ground have to lie above the water
    from ..voxel import owning_tile, surface_z
    k = n - extent + 1
    ax_, ay_ = np.meshgrid(np.arange(k), np.arange(k))
    cxs, cys = site.x * vpt + ax_ * S + half, site.y * vpt + ay_ * S + half
    flooded = np.zeros((k, k), dtype=bool)
    H, W = world.shape
    ys = slice(max(0, site.y - 1), min(H, site.y + 2))
    xs = [(site.x + d) % W if cfg.wrap_x else min(W - 1, max(0, site.x + d)) for d in (-1, 0, 1)]
    near_water = bool(world.fields["ocean"][ys, xs].any() or (world.fields["lake"][ys, xs] >= 0).any())
    for dx, dy in ((0, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)) if near_water else ():
        px, py = cxs + dx * (half - 1), cys + dy * (half - 1)
        tx, ty = owning_tile(world, px, py)
        flooded |= (surface_z(world, px, py) <= cfg.z_sea) | (world.fields["lake"][ty, tx] >= 0)
    best, spot = None, (0, 0)
    for ay in range(k):
        for ax in range(k):
            cx, cy = float(cxs[ay, ax]), float(cys[ay, ax])
            off = math.hypot(cx - (site.x + 0.5) * vpt, cy - (site.y + 0.5) * vpt)
            wet = 0.0
            for x0, y0, x1, y1, q, _, _ in world.river_segments.get((site.x, site.y), ()):
                x0 += wrap_delta(site.x + 0.5 - x0, cfg.width, cfg.wrap_x) - (site.x + 0.5 - x0)   # same side of the date line
                x1 += wrap_delta(site.x + 0.5 - x1, cfg.width, cfg.wrap_x) - (site.x + 0.5 - x1)
                ax0, ay0, bx, by = x0 * vpt, y0 * vpt, x1 * vpt, y1 * vpt
                t = ((cx - ax0) * (bx - ax0) + (cy - ay0) * (by - ay0)) / max(1e-9, (bx - ax0) ** 2 + (by - ay0) ** 2)
                t = min(1.0, max(0.0, t))
                d = math.hypot(cx - ax0 - t * (bx - ax0), cy - ay0 - t * (by - ay0))
                need = half * 1.42 + min(40.0, max(3.0, 1.6 * math.sqrt(q))) / 2 + 30 + 14     # bank, meander, valley side
                wet = max(wet, need - d)
            key = (bool(flooded[ay, ax]), max(0.0, wet), off, ay, ax)
            if best is None or key < best:
                best, spot = key, (ax, ay)
    site.rx, site.ry, site.extent = site.x * n + spot[0], site.y * n + spot[1], extent


# ------------------------------------------------------------- territory ----
def _territory(land: _Land, majors: list[Site]) -> tuple[np.ndarray, np.ndarray]:
    H, W = land.H, land.W
    score = np.full((H, W), np.inf)
    owner = np.full((H, W), -1, dtype=np.int32)
    ys, xs = np.mgrid[0:H, 0:W]
    for s in majors:
        reach = _RANK_REACH[s.rank] + (1.0 if s.kind == "capital" else 0.0)
        dx = np.abs(xs - s.x)
        if land.cfg.wrap_x:
            dx = np.minimum(dx, W - dx)
        d = np.hypot(dx, ys - s.y)
        rel = d / reach
        take = (rel <= 1.0) & (rel < score)
        score[take], owner[take] = rel[take], s.id
    return owner, score


# ------------------------------------------------------------------ farms ----
def farm_options(land: _Land, race_key: str, x: int, y: int) -> list[tuple[float, str, tuple[str, ...]]]:
    """What can be grown or kept on a tile by a people: (score, kind of farm, goods)."""
    race = RACE_BY_KEY[race_key]
    cat, t, rain, river = land.cat[y][x], land.temp[y][x], land.rain[y][x], land.river[y][x]
    watered = rain >= 450 or river
    out: list[tuple[float, str, tuple[str, ...]]] = []
    if cat == "grassland":
        if watered and t > 4:
            out.append((1.0 + 0.3 * river, "grain farm", ("grain", "vegetables")))
        out.append((0.7, "cattle ranch" if t > 10 else "horse pasture", ("livestock", "hides")))
    elif cat == "hills":
        if t > 12 and rain < 1100:
            out.append((0.85, "vineyard", ("wine", "fruit")))
        out.append((0.7, "sheep pasture", ("wool", "cheese")))
    elif cat == "forest":
        out.append((0.6, "orchard", ("fruit", "honey")))
    elif cat == "wetland":
        out.append((0.85, "rice paddies", ("rice", "fish")) if t > 18 else (0.5, "reed and eel farm", ("fish", "reeds")))
    elif cat == "desert":
        out.append((0.9, "oasis gardens", ("dates", "grain")) if river else (0.25, "goat herd", ("goats", "hides")))
    elif cat == "tundra":
        out.append((0.5, "reindeer herd", ("meat", "furs")))
    elif cat == "mountain":
        out.append((0.35, "goat pasture", ("goats", "cheese")))
    if land.coastal(x, y):
        out.append((0.6, "fishery", ("fish", "salt")))
    # what a people does its own way
    if race.underground:
        out.append((0.75 if cat in ("mountain", "hills") else 0.65, "fungus caverns", ("cave fungus", "cave wheat")))
    if race_key in _GROVE and cat == "forest":
        out.append((1.1, "forest garden", ("fruit", "herbs", "honey")))
    if race_key in ("lizardman", "trang") and cat == "wetland":
        out.append((1.1, "spawning pools" if race_key == "lizardman" else "brood pools", ("fish", "eggs")))
    if race_key == "hobbit" and cat in ("grassland", "hills") and t > 6:
        out.append((1.2, "pipeweed farm", ("pipeweed", "vegetables")))
    if race_key == "helazoid" and cat in ("mountain", "hills"):
        out.append((0.8, "sky terraces", ("grain", "herbs")))
    if race_key == "dracon" and cat in ("mountain", "desert", "hills"):
        out.append((0.7, "terraced fields", ("grain", "peppers")))
    if race_key in ("munk", "dane") and cat in ("mountain", "hills", "grassland"):
        out.append((0.8, "monastery garden", ("herbs", "incense")))
    if race.aggression >= 0.9 and cat in ("grassland", "hills") and t > 4:
        out.append((0.9, "thrall farm", ("grain", "livestock")))
    return out


# ------------------------------------------------------------------ mines ----
def mine_options(world: World, land: _Land, x: int, y: int) -> list[tuple[float, str, tuple[str, ...]]]:
    """What the rock of a tile carries: (score, kind of mine, goods).

    Reads the strata column of the tile and the host rules of data/materials.py,
    so a mine only stands where the voxel stage can place that mineral.
    """
    col = world.column(x, y)
    flux, align = land.flux[y][x], land.align[y][x]
    volc, stress = land.volc[y][x] / 100.0, min(1.0, max(0.0, land.stress[y][x]))
    setting = {"volcanic": volc, "orogenic": stress, "tectonic": max(volc, stress)}
    found: dict[str, tuple[float, tuple[str, ...]]] = {}
    depth = 0.0
    for i, layer in enumerate(col.layers):
        rock = M.BY_KEY[layer.material]
        shallow = max(0.25, 1.0 - 1.2 * depth)              # ore near the surface is found and dug first
        for m in M.DEPOSIT_MATERIALS:
            occs = [o for o in m.occurrences if o.form in M.UNDERGROUND_FORMS and M.host_matches(o.host, rock)]
            if not occs or flux < m.min_flux or (m.alignment is not None and m.alignment != align):
                continue
            lo, hi = m.depth
            mid = depth + layer.fraction / 2
            if mid < lo - 0.15 or mid > hi + 0.15:
                continue
            w = max(o.weight for o in occs) / 10.0 * (0.4 + 0.25 * math.log1p(m.value)) * shallow * layer.fraction ** 0.5
            w *= min(1.0, m.abundance) ** 0.5                 # rare minerals are rarely worth a mine of their own
            if m.affinity:
                w *= 0.3 + 1.6 * setting[m.affinity]
            if m.key in _COAL:
                name, goods = "coal mine", ("coal",)
            elif m.cls == M.GEM:
                name, goods = "gem mine", (m.key.replace("_", " "),)
            elif m.cls == M.ARCANE:
                name, goods = f"{m.key.replace('_', ' ')} mine", (m.key.replace("_", " "), *m.yields[:1])
            elif m.yields:
                name, goods = f"{m.yields[0]} mine", tuple(m.yields)
            else:
                name, goods = f"{m.key.replace('_', ' ')} pit", (m.key.replace("_", " "),)
            old = found.get(name)
            found[name] = (max(w, old[0]) if old else w, tuple(dict.fromkeys((old[1] if old else ()) + goods)))
        if i == 0 and layer.material in _QUARRY:
            found[f"{layer.material} quarry"] = (0.35, (layer.material,))
        depth += layer.fraction
    return sorted(((w, name, goods) for name, (w, goods) in found.items()), key=lambda t: (-t[0], t[1]))


# -------------------------------------------------------------- residents ----
def _residents(world: World, land: _Land, rng, site: Site, majors: list[Site], routes: dict[int, list]) -> None:
    cfg = world.config
    civ = world.civilizations[site.civ_id]
    own = civ.race
    cul = CULTURE_BY_RACE[own]
    site.residents = {own: site.population}
    if site.rank not in ("city", "town") or site.population < 200:
        return
    pull: dict[str, float] = {}

    def offer(race: str, other_civ: int | None, weight: float):
        c = compatibility(own, race, cfg.halves)
        if race == own or c <= 0.0:
            return
        if other_civ is not None and other_civ != civ.id:
            standing = civ.relations.get(other_civ, 0)
            if standing <= -20 or any(w.end is None and {w.attacker, w.defender} == {civ.id, other_civ} for w in world.wars):
                return
            c += min(0.3, standing / 400.0) if standing > 0 else standing / 150.0     # generations of trade bring peoples together
        if c >= MIXING:
            pull[race] = max(pull.get(race, 0.0), weight * (min(1.0, c) - 0.2))

    if site.race != own:                                    # taken from another people; those who could stay did
        offer(site.race, None, 0.6)
    for other in routes.get(site.id, ()):                   # trade partners keep a quarter in town
        offer(world.civilizations[other.civ_id].race, other.civ_id, 0.32)
    for other in majors:                                    # neighbours across a border
        if other.civ_id != civ.id and land.dist(site.x, site.y, other.x, other.y) <= 6:
            offer(world.civilizations[other.civ_id].race, other.civ_id, 0.2)
    if not pull:
        return
    open_town = (0.5 + cul.trade) * cfg.mixing * (1.2 if site.rank == "city" else 0.8)
    left = site.population
    for race in sorted(pull, key=lambda r: (-pull[r], r))[:3]:
        share = min(0.4, pull[race] * open_town * rng.uniform(0.7, 1.3))
        people = int(site.population * share)
        if people >= 10 and left - people >= site.population * 0.5:
            site.residents[race] = people
            left -= people
    site.residents[own] = left
    site.mixed = left <= site.population * 0.9


def _halves(world: World, land: _Land, site: Site, majors: list[Site], routes: dict[int, list]) -> None:
    """The half peoples of a town: often where both parents live, sometimes where only trade or a border brings them together."""
    own = world.civilizations[site.civ_id].race
    if site.rank not in ("city", "town") or site.population < 200:
        return
    rng = py_rng(world.config.seed, "halves", site.id)
    here = {great(r): r for r in site.residents}
    near = {great(world.civilizations[o.civ_id].race) for o in routes.get(site.id, ())}
    near |= {great(world.civilizations[o.civ_id].race) for o in majors if land.dist(site.x, site.y, o.x, o.y) <= 6}
    for half, parent in HALVES.items():
        if great(own) not in ("human", parent):
            continue
        both = "human" in here and parent in here
        lucky, share = rng.random(), rng.uniform(0.04, 0.09) if both else rng.uniform(0.02, 0.05)
        if not both and ({"human", parent} - {great(own)}).isdisjoint(near) or lucky >= (0.9 if both else 0.5) * world.config.mixing:
            continue
        people = max(20, int(site.population * share))
        spare = max(0, site.residents[own] - math.ceil(site.population * 0.5))      # the people of the realm stay half of the town
        if spare < people:
            continue
        site.residents[own] -= people
        site.residents[half] = people
        site.quarter = site.quarter or ("low" if rng.random() < 0.75 else "fair")
    site.mixed = site.residents[own] <= site.population * 0.9


# ------------------------------------------------------------------- run ----
def run(world: World) -> None:
    cfg = world.config
    rng = py_rng(cfg.seed, "settlements")
    land = _Land(world)
    years = cfg.history_years
    majors = [s for s in world.sites if s.ruined is None and s.civ_id is not None]

    # --- rank and ground of what history left ------------------------------
    for s in world.sites:
        _ground(world, s, plan_tiles(s))
    for s in majors:
        s.rank = ("city" if s.population >= cfg.city_population else
                  "town" if s.population >= cfg.town_population else "village")
        if s.kind == "town" and s.rank != "town":
            s.kind = s.rank

    # --- land of each realm ------------------------------------------------
    owner, _ = _territory(land, majors)
    habitable = np.array([[c not in _NO_LAND for c in row] for row in land.cat])
    territory = np.full(world.shape, -1, dtype=np.int16)
    held = (owner >= 0) & habitable
    territory[held] = np.array([s.civ_id if s.civ_id is not None else -1 for s in world.sites], dtype=np.int16)[owner[held]]
    world.fields["territory"] = territory

    # --- countryside -------------------------------------------------------
    occupied = {(s.x, s.y) for s in world.sites}
    claims: dict[int, list[tuple[int, int]]] = {}
    for y, x in zip(*np.nonzero(held)):
        claims.setdefault(int(owner[y, x]), []).append((int(x), int(y)))

    def add(parent: Site, kind: str, subtype: str, x: int, y: int, people: int, goods, rank: str, extent: int) -> Site:
        civ = world.civilizations[parent.civ_id]
        cul = CULTURE_BY_RACE[civ.race]
        name, meaning = world.language(civ.race).place(rng, land.cat[y][x], kind)
        first = min(years, max(parent.founded, civ.founded) + 1)
        founded = rng.randint(first, years)
        s = Site(len(world.sites), name, kind, x, y, civ.id, founded, None, people, "", meaning=meaning, race=civ.race,
                 style=cul.architecture, original_kind=kind, peak_population=people,
                 defenses=1 if kind == "mine" and "masonry" in civ.techs else 0, resources=list(goods),
                 religion=parent.religion, owners=[(founded, civ.id)], rank=rank, subtype=subtype, parent=parent.id,
                 residents={civ.race: people})
        _ground(world, s, extent)
        world.sites.append(s)
        civ.sites.append(s.id)
        occupied.add((x, y))
        return s

    for town in majors:
        civ = world.civilizations[town.civ_id]
        race, cul = RACE_BY_KEY[civ.race], CULTURE_BY_RACE[civ.race]
        free = [t for t in claims.get(town.id, ()) if t not in occupied]
        if not free:
            continue
        size = {"village": 0.6, "town": 1.5, "city": 2.6}[town.rank] * cfg.settlement_density
        away = {t: land.dist(town.x, town.y, *t) for t in free}
        dug: set[str] = set()
        grown: list[str] = []

        def take(n: float, options) -> list:
            """The ``n`` best free tiles by ``options(tile) -> (score, ...)``; a fraction is a chance of one more."""
            n = int(n) + (rng.random() < n - int(n))
            picked = []
            for _ in range(n):
                scored = [(o[0] + rng.random() * 0.15, t, o) for t in free if t not in occupied for o in [options(t)] if o]
                if not scored:
                    break
                _, t, o = max(scored, key=lambda v: (v[0], v[1]))
                occupied.add(t)
                picked.append((t, o))
            return picked

        def farm(t):
            opts = farm_options(land, civ.race, *t)
            if not opts:
                return None
            s, kind, goods = max((o[0] * 0.75 ** grown.count(o[1]), o[1], o[2]) for o in opts)     # not one crop only
            fertile = 0.6 + 0.4 * min(1.0, land.rain[t[1]][t[0]] / 900.0) if kind not in ("fungus caverns", "fishery") else 1.0
            return s * fertile - 0.18 * away[t], kind, goods

        def mine(t):
            cat = land.cat[t[1]][t[0]]
            if cat not in ("mountain", "hills") and not race.underground:
                return None
            opts = mine_options(world, land, *t)
            if not opts:
                return None
            w, kind, goods = max(opts, key=lambda o: o[0] * (0.4 if o[1] in dug else 1.0))     # a town wants more than one ore
            return (w * (0.4 if kind in dug else 1.0) * (1.0 if cat in ("mountain", "hills") else 0.6) - 0.05 * away[t],
                    kind, goods)

        def village(t):
            x, y = t
            cat = land.cat[y][x]
            if away[t] < 1.5:
                return None
            s = (1.5 if cat in race.habitats else 0.3) + 0.5 * land.river[y][x] - land.sav[y][x] / 200.0
            kind = "fishing village" if land.coastal(x, y) else _VILLAGE.get(cat, "village")
            return s + (0.3 if kind == "fishing village" else 0.0), kind, _VILLAGE_GOODS.get(kind, ())

        n_farms = max(1.0, size * 1.6)
        for _ in range(int(n_farms) + (rng.random() < n_farms % 1)):
            for (x, y), (_, kind, goods) in take(1, farm):
                grown.append(kind)
                add(town, "farm", kind, x, y, rng.randint(12, 60), goods, "hamlet", 3 if kind in _HAS_FIELDS else 1)
        keen = (race.tech + cul.craft) / 2 + (0.35 if race.underground else 0.0)
        for _ in range(int(size * keen) + (rng.random() < size * keen % 1)):
            for (x, y), (_, kind, goods) in take(1, mine):
                add(town, "mine", kind, x, y, rng.randint(25, 140), goods, "hamlet", 1)
                dug.add(kind)
        for (x, y), (_, kind, goods) in take(size * 0.9, village):
            people = min(rng.randint(80, 420), max(60, town.population // 2))
            add(town, "village", kind, x, y, people, goods, "village", 1)

    # --- who lives there ---------------------------------------------------
    routes: dict[int, list] = {}
    for r in world.trade_routes:
        if r.closed is None:
            a, b = world.sites[r.a], world.sites[r.b]
            if a.civ_id is not None and b.civ_id is not None and a.civ_id != b.civ_id:
                routes.setdefault(a.id, []).append(b)
                routes.setdefault(b.id, []).append(a)
    for s in majors:
        _residents(world, land, rng, s, majors, routes)
    if cfg.halves:
        for s in majors:
            _halves(world, land, s, majors, routes)

    # --- totals ------------------------------------------------------------
    for civ in world.civilizations:
        civ.population = sum(world.sites[s].population for s in civ.sites)
        civ.peak_population = max(civ.peak_population, civ.population)
    for r in world.religions:
        r.sites = sum(1 for s in world.sites if s.ruined is None and s.religion == r.id)
