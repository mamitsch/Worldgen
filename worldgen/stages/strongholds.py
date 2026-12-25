"""Strongholds: the last walls before the worst land.

Settlements end where the danger does, at tier 3 or 4. The hearts beyond that lie days away from any bed or healer. So
the realms keep a garrison near every heart from tier ``RULES.heart`` on: a walled place with an inn, shops,
a temple and a waystone, in land of tier 4 or more. Hearts close to each other share one, and a heart of tier 5
that lies among farms and villages has none: the towns are near enough.

Runs last. Its sites come after all others and nothing else of the world depends on them, so the ids of the other
sites, and with them older saves, stay as they were. What happens at a stronghold during a game is the matter of
``worldgen.play.strongholds``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core import py_rng
from ..data.cultures import CULTURE_BY_RACE
from ..model import Site, World
from .biomes import CATEGORY, Biome
from .danger import _apart, _around, dry_land, reachable
from .settlements import _ground, plan_tiles

STRONGHOLD = "stronghold"           # Site.kind and Site.rank
OPEN_STYLES = ("grove", "tower")    # families of floor plans without a wall, see history/ruins.py


@dataclass(frozen=True)
class StrongholdPlaces:
    heart: int = 5                  # hearts of this tier or more get a stronghold
    lowest: int = 4                 # tier of the land it may stand in, at least ...
    below: int = 2                  # ... and if possible this much below its heart
    near: float = 3.0               # tiles from its heart at most
    share: float = 3.5              # a heart with a stronghold within this distance needs none of its own
    people: tuple[int, int] = (500, 1100)
    age: tuple[int, int] = (5, 80)  # years since it was built


RULES = StrongholdPlaces()


def strongholds(world: World) -> list[Site]:
    return [s for s in world.sites if s.kind == STRONGHOLD and s.ruined is None]


def run(world: World) -> None:
    if not world.config.danger_zones or not world.hearts:
        return
    realms = [s for s in world.sites if s.ruined is None and s.civ_id is not None and s.rank in ("city", "town")] \
        or [s for s in world.sites if s.ruined is None and s.civ_id is not None and s.rank]
    if not realms:
        return
    rng, rules = py_rng(world.config.seed, "strongholds"), RULES
    zones = world.fields["danger"]
    free = dry_land(world) & reachable(world) & (zones >= rules.lowest)
    icy = world.fields["biome"] == int(Biome.GLACIER)     # only where there is nothing else
    for s in world.sites:
        free[s.y, s.x] = False
    built: list[Site] = []
    for x, y, tier in sorted(world.hearts, key=lambda h: (-h[2], h[1], h[0])):
        if tier < rules.heart or any(_apart(world, (x, y), (s.x, s.y)) <= rules.share for s in built):
            continue
        ys, xs, d = _around(world, x, y)
        # near the heart, but on the milder side of it, where the party comes from
        cost = np.where(free[ys, xs] & (d <= rules.near),
                        d + 0.8 * np.maximum(0, zones[ys, xs].astype(int) - max(rules.lowest, tier - rules.below))
                        + 3.0 * icy[ys, xs], np.inf)
        j, i = np.unravel_index(int(cost.argmin()), cost.shape)
        if not np.isfinite(cost[j, i]):
            continue                                      # a heart on a rock in the sea, or among villages
        tx, ty = int(np.broadcast_to(xs, d.shape)[j, i]), int(np.broadcast_to(ys, d.shape)[j, i])
        built.append(_build(world, rng, tx, ty, min(realms, key=lambda s: (_apart(world, (tx, ty), (s.x, s.y)), s.id))))
        free[ty, tx] = False


def _build(world: World, rng, x: int, y: int, home: Site) -> Site:
    """The garrison of the nearest realm."""
    civ = world.civilizations[home.civ_id]
    years, people = world.config.history_years, rng.randint(*RULES.people)
    founded = max(home.founded, civ.founded, years - rng.randint(*RULES.age))
    name, meaning = world.language(civ.race).place(rng, CATEGORY[Biome(int(world.fields["biome"][y, x]))], "fortress")
    style = CULTURE_BY_RACE[civ.race].architecture
    if style in OPEN_STYLES:                              # out here even the elves wall themselves in
        style = "walled"
    site = Site(len(world.sites), name, STRONGHOLD, x, y, civ.id, founded, None, people, f"holds the land for {civ.name}",
                meaning=meaning, race=civ.race, style=style, original_kind="fortress",
                peak_population=people, defenses=3, religion=home.religion, owners=[(founded, civ.id)], rank=STRONGHOLD,
                residents={civ.race: people})
    _ground(world, site, plan_tiles(site))
    world.sites.append(site)
    civ.sites.append(site.id)
    if home.religion is not None:
        world.religions[home.religion].sites += 1
    civ.population += people
    civ.peak_population = max(civ.peak_population, civ.population)
    return site
