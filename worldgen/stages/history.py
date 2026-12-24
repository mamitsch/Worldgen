"""Stage 8 (preliminary) - precursors, civilisations and their fall.

A deliberately small simulation that proves the data flow for the later
history work: sites are placed from the finished geography, years are played
out as events (founding, war, conquest, calamity), and whatever is destroyed
stays in the world as a ruin with a dated cause.
"""
from __future__ import annotations

import numpy as np

from ..core import py_rng, wrap_delta
from ..data.races import RACES, RACE_BY_KEY
from ..model import Civilization, HistoricalEvent, Site, World
from ..names import make_name
from .biomes import Biome, CATEGORY

_UNINHABITABLE = {"ocean", "lake", "glacier"}


def run(world: World) -> None:
    cfg = world.config
    H, W = world.shape
    f = world.fields
    rng = py_rng(cfg.seed, "history")
    category = [[CATEGORY[Biome(int(b))] for b in row] for row in f["biome"]]
    occupied: dict[tuple[int, int], int] = {}

    def dist2(ax, ay, bx, by):
        return wrap_delta(ax - bx, W, cfg.wrap_x) ** 2 + (ay - by) ** 2

    def event(year, kind, text, civ=None, site=None):
        world.events.append(HistoricalEvent(year, kind, text, civ, site))

    def add_site(name, kind, x, y, civ, year, pop=0, notes=""):
        s = Site(len(world.sites), name, kind, x, y, civ, year, None, pop, notes)
        world.sites.append(s)
        occupied[(x, y)] = s.id
        return s

    # --- the Ancients: magitech vaults on the strongest ley points, long fallen ---
    flux = f["arcane_flux"]
    candidates = sorted(((float(flux[y, x]), x, y) for y in range(H) for x in range(W)
                         if category[y][x] not in _UNINHABITABLE), reverse=True)
    vaults = []
    for fl, x, y in candidates:
        if len(vaults) >= cfg.n_precursor_sites:
            break
        if all(dist2(x, y, v.x, v.y) >= (W / 10) ** 2 for v in vaults):
            built = -rng.randint(2500, 4000)
            v = add_site(make_name(rng) + " Vault", "precursor_vault", x, y, None, built,
                         notes=f"arcane flux {fl:.0f}")
            vaults.append(v)
    cataclysm = -rng.randint(1200, 2000)
    for v in vaults:
        v.ruined = cataclysm + rng.randint(0, 40)
    if vaults:
        event(cataclysm, "cataclysm", f"The ley network overloads; {len(vaults)} vaults of the Ancients fall silent.")

    # --- founding ----------------------------------------------------------------
    def suitability(race, x, y):
        cat = category[y][x]
        if cat in _UNINHABITABLE or (x, y) in occupied:
            return -1.0
        score = 2.0 if cat in race.habitats else 0.2
        score += 0.6 if f["water"][y, x] == 3 else 0.0
        score += race.magic * float(flux[y, x]) / 100.0
        score -= float(f["savagery"][y, x]) / 200.0
        return score

    races = [r for r in RACES if r.civilized]
    rng.shuffle(races)
    for race in races[:cfg.n_civilizations]:
        best, spot = -1.0, None
        for _ in range(500):
            x, y = rng.randrange(W), rng.randrange(H)
            s = suitability(race, x, y)
            if world.civilizations:
                near = min(dist2(x, y, c.x, c.y) for c in world.sites if c.kind == "capital") if any(
                    c.kind == "capital" for c in world.sites) else 1e9
                s -= 3.0 if near < (W / 9) ** 2 else 0.0
            if s > best:
                best, spot = s, (x, y)
        if spot is None or best <= 0:
            continue
        civ = Civilization(len(world.civilizations), f"The {make_name(rng)} {race.name}", race.key, 1)
        cap = add_site(make_name(rng), "capital", spot[0], spot[1], civ.id, 1, pop=rng.randint(200, 500))
        civ.capital, civ.sites = cap.id, [cap.id]
        world.civilizations.append(civ)
        event(1, "founding", f"{civ.name} found their capital {cap.name}.", civ.id, cap.id)

    def ruin(site, year, cause):
        site.ruined, site.kind, site.population = year, "ruin", 0
        site.notes = (site.notes + "; " if site.notes else "") + cause
        occupied.pop((site.x, site.y), None)
        civ = world.civilizations[site.civ_id]
        civ.sites.remove(site.id)
        if not civ.sites and civ.fallen is None:
            civ.fallen = year
            event(year, "fall", f"{civ.name} are no more.", civ.id, site.id)

    # --- the years -------------------------------------------------------------
    for year in range(2, cfg.history_years + 1):
        for civ in world.civilizations:
            if civ.fallen is not None:
                continue
            race = RACE_BY_KEY[civ.race]
            for sid in civ.sites:
                s = world.sites[sid]
                s.population = int(s.population * 1.012) + 1
            # expansion
            if rng.random() < 0.07:
                home = world.sites[rng.choice(civ.sites)]
                options = []
                for _ in range(30):
                    x, y = home.x + rng.randint(-6, 6), home.y + rng.randint(-6, 6)
                    if cfg.wrap_x:
                        x %= W
                    if 0 <= x < W and 0 <= y < H:
                        options.append((suitability(race, x, y), x, y))
                if options:
                    s, x, y = max(options)
                    if s > 1.0:
                        kind = "fortress" if category[y][x] in ("mountain", "hills") else "town"
                        site = add_site(make_name(rng), kind, x, y, civ.id, year, pop=rng.randint(30, 90))
                        civ.sites.append(site.id)
                        event(year, "settlement", f"{civ.name} found the {kind} {site.name}.", civ.id, site.id)
            # war
            if rng.random() < 0.05 * race.aggression:
                mine = world.sites[rng.choice(civ.sites)]
                targets = [t for t in world.sites if t.civ_id not in (None, civ.id) and t.ruined is None
                           and dist2(t.x, t.y, mine.x, mine.y) <= 14 ** 2]
                if targets:
                    target = rng.choice(targets)
                    other = world.civilizations[target.civ_id]
                    if mine.population * rng.uniform(0.5, 1.5) > target.population * rng.uniform(0.6, 1.6):
                        if rng.random() < 0.5:
                            event(year, "razing", f"{civ.name} raze {target.name} of {other.name}.", civ.id, target.id)
                            ruin(target, year, f"razed by {civ.name}")
                        else:
                            other.sites.remove(target.id)
                            civ.sites.append(target.id)
                            target.civ_id = civ.id
                            target.population //= 2
                            event(year, "conquest", f"{civ.name} take {target.name} from {other.name}.", civ.id, target.id)
                            if not other.sites:
                                other.fallen = year
                                event(year, "fall", f"{other.name} are conquered.", other.id, target.id)
                    else:
                        mine.population = int(mine.population * 0.7)
                        event(year, "battle", f"{civ.name} attack {target.name} and are driven off.", civ.id, target.id)
            # arcane calamity: living on a ley line has a price
            if civ.sites and rng.random() < 0.012:
                s = world.sites[rng.choice(civ.sites)]
                if flux[s.y, s.x] > 45:
                    event(year, "calamity", f"A surge of wild magic destroys {s.name}.", civ.id, s.id)
                    ruin(s, year, "destroyed by an arcane surge")
        for civ in world.civilizations:
            civ.population = sum(world.sites[s].population for s in civ.sites)
    world.events.sort(key=lambda e: e.year)
