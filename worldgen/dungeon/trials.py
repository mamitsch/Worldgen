"""Trials: where a skill becomes Legendary and Divine.

    place = trial_site(world, "sword", "legendary")     # the settlement or ruin whose dungeon holds the trial
    delve.actions()                                      # has "meditate" in the hall of the last boss

Every skill that knows the two tiers has a dungeon for each of them, in every world with a dungeon: Legendary
in one whose last floor is made for a grandmaster (``BANDS``), Divine in one for a legend, but never in the very
worst places. A world without such dungeons takes the harder half and the hardest quarter of those it has. The hall of the last boss is the
place. Once the boss is slain, a grandmaster finds the Legendary insight there by meditating. A legend who
meditates calls up the spirit of the boss, three levels above them, with lesser echoes at its side, and has to beat it.
Bosses slain long ago count, so nobody can spoil a trial by coming too early.
"""
from __future__ import annotations

from ..core import mix, py_rng
from ..rpg.legends import LEGENDS
from .gen import dungeon_sites, site_floors

SPIRIT_LEVELS_ABOVE = 3
BANDS = {"legendary": (16, 30), "divine": (29, 45)}      # monster level of the last floor
MIN_HOMES = 3                       # fewer dungeons than this in a band: the hardest ones serve instead
ECHOES = 3                          # beside the spirit, at the level of the party: alone it would be no trial
SPIRIT_MIGHT = 0.7                  # it fights like a titan, but its echoes make up for the rest: about half the parties win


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
        for i, key in enumerate(keys if homes else ()):
            place = out.setdefault(homes[i % len(homes)].id, {})
            place[tier] = place.get(tier, ()) + (key,)
    world._trials = out
    return out


def trial_site(world, skill: str, tier: str):
    """The site whose dungeon holds the trial of a skill, None in a world without dungeons."""
    return next((world.sites[sid] for sid, t in trials(world).items() if skill in t.get(tier, ())), None)
