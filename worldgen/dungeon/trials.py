"""Trials: where a skill becomes Legendary and Divine.

    place = trial_site(world, "sword", "legendary", (x, y))      # the nearest settlement or ruin whose dungeon holds the trial
    delve.actions()                                      # has "meditate" in the hall of the last boss

Every skill that knows the two tiers has a dungeon for each of them, in every world with a dungeon: Legendary
in one whose last floor is made for a grandmaster (``BANDS``), Divine in one for a legend, but never in the very
worst places. On the largest maps several dungeons hold the same trial (``copies``), so that none is farther away than on a
medium one. A world without such dungeons takes the harder half and the hardest quarter of those it has. The hall of the last boss is the
place. Once the boss is slain, a grandmaster finds the Legendary insight there by meditating. A legend who
meditates calls up the spirit of the boss, three levels above them, with lesser echoes at its side, and has to beat it.
Bosses slain long ago count, so nobody can spoil a trial by coming too early.
"""
from __future__ import annotations

from ..core import mix, py_rng, wrap_delta
from ..rpg.legends import LEGENDS
from .gen import dungeon_sites, site_floors

SPIRIT_LEVELS_ABOVE = 3
BANDS = {"legendary": (16, 30), "divine": (29, 45)}      # monster level of the last floor
MIN_HOMES = 3                       # fewer dungeons than this in a band: the hardest ones serve instead
MAP = 129 * 129                     # tiles of a map for each further dungeon with the same trial
# theme -> (echoes beside the spirit, at the level of the party; might of the spirit, which fights like a titan). An echo of
# a giant or a machine is worth several outlaws. With these numbers about half the parties win, whatever the dungeon.
SPIRITS = {"hive": (3, 1.05), "crypt": (2, 0.75), "warren": (3, 1.0), "dragon": (1, 0.95), "magma": (1, 0.8), "frost": (1, 0.65),
           "stone": (1, 0.65), "storm": (2, 0.75), "vault": (1, 0.6), "rift": (3, 0.55), "den": (3, 1.15), "lair": (3, 1.0)}



def _hardness(world, site) -> float:
    """Level of the last boss, near enough, without building the dungeon."""
    return site_floors(world, site) + float(world.fields["wild_level"][site.y, site.x])


def trials(world) -> dict[int, dict[str, tuple[str, ...]]]:
    """{site id: {"legendary": skills, "divine": skills}}, worked out once per world from its seed."""
    known = getattr(world, "_trials", None)
    if known is not None:
        return known
    sites = sorted(dungeon_sites(world), key=lambda s: (-_hardness(world, s), s.id))
    out: dict[int, dict[str, tuple[str, ...]]] = {}
    for tier, share in (("legendary", 2), ("divine", 4)):
        lo, hi = BANDS[tier]
        homes = [s for s in sites if lo <= _hardness(world, s) <= hi]
        if len(homes) < MIN_HOMES or not world.config.danger_zones:
            homes = sites[: max(1, len(sites) // share)] if sites else []
        rng = py_rng(mix(world.config.seed, "trials", tier))
        keys = sorted(LEGENDS)
        rng.shuffle(keys)
        rng.shuffle(homes)
        for i, key in enumerate(keys * copies(world) if homes else ()):
            place = out.setdefault(homes[i % len(homes)].id, {})
            if key not in place.get(tier, ()):
                place[tier] = place.get(tier, ()) + (key,)
    world._trials = out
    return out


def copies(world) -> int:
    """How many dungeons hold the same trial."""
    return max(1, round(world.config.width * world.config.height / MAP))


def trial_site(world, skill: str, tier: str, near: tuple[int, int] | None = None):
    """The site whose dungeon holds the trial of a skill, the one nearest to the world tile ``near`` if there are
    several; None in a world without dungeons."""
    found = [world.sites[sid] for sid, t in trials(world).items() if skill in t.get(tier, ())]
    if near is None or not found:
        return found[0] if found else None
    cfg = world.config
    return min(found, key=lambda s: (wrap_delta(s.x - near[0], cfg.width, cfg.wrap_x) ** 2 + (s.y - near[1]) ** 2, s.id))
