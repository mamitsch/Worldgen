"""Trials: where a skill becomes Legendary and Divine.

    place = trial_site(world, "sword", "legendary")     # the settlement or ruin whose dungeon holds the trial
    delve.actions()                                      # has "meditate" in the hall of the last boss

Every skill that knows the two tiers has a dungeon for each of them, in every world with a dungeon: Legendary
among the harder half of the dungeons, Divine among the hardest quarter. The hall of the last boss is the
place. Once the boss is slain, a grandmaster finds the Legendary insight there by meditating. A legend who
meditates calls up the spirit of the boss, three levels above them, with lesser echoes at its side, and has to beat it.
Bosses slain long ago count, so nobody can spoil a trial by coming too early.
"""
from __future__ import annotations

from ..core import mix, py_rng
from ..rpg.legends import LEGENDS
from .gen import BOSS_EVERY, dungeon_sites, floors_for

SPIRIT_LEVELS_ABOVE = 3
ECHOES = 3                          # beside the spirit, at the level of the party: alone it would be no trial
SPIRIT_MIGHT = 0.7                  # it fights like a titan, but its echoes make up for the rest: about half the parties win


def _hardness(world, site) -> float:
    """Level of the last boss, near enough, without building the dungeon."""
    floors = floors_for("precursor_vault") if site.kind == "precursor_vault" else \
        floors_for(site.original_kind or site.kind, site.peak_population) if site.ruined is not None else BOSS_EVERY
    return floors + float(world.fields["wild_level"][site.y, site.x])


def trials(world) -> dict[int, dict[str, tuple[str, ...]]]:
    """{site id: {"legendary": skills, "divine": skills}}, worked out once per world from its seed."""
    known = getattr(world, "_trials", None)
    if known is not None:
        return known
    sites = sorted(dungeon_sites(world), key=lambda s: (-_hardness(world, s), s.id))
    out: dict[int, dict[str, tuple[str, ...]]] = {}
    for tier, share in (("legendary", 2), ("divine", 4)):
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
