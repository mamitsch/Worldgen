"""Character statistics of the peoples.

The peoples themselves (habitats, culture, history) live in
``worldgen.data.races``; this table adds what a *character* of that people
starts with. Every civilised race there has a profile here, keyed the same.

New characters are of one of the peoples of ``lineage.PEOPLE``, measured against a human. The profiles below are those
of the older peoples, for characters of saved games and for whoever is made of them on purpose.

The eleven playable Wizardry VI/VII races carry the base attributes and the
resistances of those games, after Stephen S. Lee's Wizardry VI FAQ (which
draws on the Cosmic Forge editor). The games know twelve kinds of resistance;
here they are folded into the six realms: cold and paralysis into water,
poison into air, acid into earth, psionic and hypnosis into mental, magic and
lifeforce into divine. The other peoples are not playable in Wizardry, their profiles are
original and tuned to sit in the same range (attribute sum 55 to 64).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..data.races import RACE_BY_KEY
from .lineage import PEOPLE
from .rules import ATTRIBUTES, REALMS


@dataclass(frozen=True)
class RaceProfile:
    key: str
    attributes: dict            # base str int pie vit dex spd per (karma is rolled)
    resist: dict                # percent per realm
    size: str = "medium"        # tiny | small | medium | large
    natural_ac: int = 0         # bonus (subtracted from armour class)
    abilities: tuple[str, ...] = ()
    playable_in_wizardry: bool = False
    # abilities understood by the engine:
    #   breath_acid   Dracon: breathes acid on a group, costs stamina
    #   flying        harder to hit, cannot wear heavy armour
    #   regeneration  +1 hit point per round
    #   infravision   no penalty in darkness
    #   natural_weapons   claws/bite: unarmed damage 1d4 better
    #   four_arms     one extra attack with a secondary weapon
    #   small_frame   cannot use two-handed weapons except bows made for them

    @property
    def name(self) -> str:
        return RACE_BY_KEY[self.key].name


def _p(key, s, i, p, v, d, sp, pe, resist=None, **kw) -> RaceProfile:
    res = {r: 0 for r in REALMS}
    res.update(resist or {})
    return RaceProfile(key, dict(zip(ATTRIBUTES, (s, i, p, v, d, sp, pe))), res, **kw)


PROFILES: list[RaceProfile] = [
    # --- Wizardry VI/VII playable races: attributes and resistances after S. S. Lee's FAQ ---
    _p("human", 9, 8, 8, 9, 9, 8, 8, {"divine": 20}, playable_in_wizardry=True),
    _p("elf", 7, 10, 10, 7, 9, 9, 8, {"mental": 20}, playable_in_wizardry=True),
    _p("dwarf", 11, 6, 10, 12, 7, 7, 7, {"air": 20, "divine": 15},
       abilities=("infravision",), playable_in_wizardry=True),
    _p("gnome", 10, 7, 13, 10, 8, 6, 6, {"divine": 15}, size="small",
       abilities=("infravision",), playable_in_wizardry=True),
    _p("hobbit", 8, 7, 6, 9, 10, 7, 13, {"air": 10, "divine": 10}, size="small",
       playable_in_wizardry=True),
    _p("faerie", 5, 11, 6, 6, 10, 14, 12, {"water": 10, "mental": 25, "divine": 25}, size="tiny", natural_ac=1,
       abilities=("flying", "small_frame"), playable_in_wizardry=True),
    _p("lizardman", 12, 5, 5, 14, 8, 10, 3, {"water": -20, "earth": 10, "mental": 25},
       natural_ac=1, abilities=("natural_weapons",), playable_in_wizardry=True),
    _p("dracon", 10, 7, 6, 12, 10, 8, 6, {"water": -20, "earth": 10, "mental": 25},
       abilities=("breath_acid",), playable_in_wizardry=True),
    _p("felpurr", 7, 10, 7, 7, 10, 12, 10, {"water": 20},
       abilities=("natural_weapons", "infravision"), playable_in_wizardry=True),
    _p("rawulf", 8, 6, 12, 10, 8, 8, 10, {"water": 20}, playable_in_wizardry=True),
    _p("mook", 10, 10, 6, 10, 7, 7, 9, {"water": 15, "divine": 25}, size="large",
       playable_in_wizardry=True),
    # --- Dwarf Fortress peoples (original profiles) ---
    _p("goblin", 10, 7, 4, 10, 10, 10, 5, {"fire": 5, "mental": 5}, abilities=("infravision",)),
    _p("kobold", 5, 7, 5, 7, 13, 13, 6, {"earth": 10, "air": 5}, size="small",
       abilities=("infravision", "small_frame")),
    # --- Wizardry VII and 8 peoples (original profiles) ---
    _p("trang", 9, 11, 4, 9, 12, 10, 4, {"air": 20, "earth": 10, "mental": 10}, natural_ac=1,
       abilities=("four_arms", "infravision")),
    _p("umpani", 13, 7, 6, 14, 7, 6, 7, {"earth": 10, "fire": 10}, size="large", natural_ac=2),
    _p("rattkin", 7, 9, 4, 8, 13, 12, 6, {"air": 15, "earth": 5}, size="small",
       abilities=("infravision", "natural_weapons")),
    _p("munk", 8, 9, 14, 9, 8, 7, 7, {"mental": 20, "divine": 15}),
    _p("gorn", 12, 8, 8, 12, 8, 7, 7, {"earth": 10, "water": 5}),
    _p("dane", 7, 12, 12, 7, 8, 7, 8, {"divine": 15, "mental": 15, "fire": 5}),
    _p("helazoid", 9, 10, 8, 8, 10, 10, 8, {"air": 20, "fire": 5}),
    _p("trynnie", 6, 9, 7, 7, 12, 13, 12, {"air": 10, "earth": 10, "mental": 5}, size="small",
       abilities=("small_frame",)),
    _p("rapax", 13, 8, 7, 13, 9, 9, 3, {"fire": 30, "water": -15, "mental": 5}, size="large",
       abilities=("natural_weapons",)),
]
# characters of saved games from before the bloodlines keep the profiles above, whatever their people is now
OLD_PROFILES = {p.key: p for p in PROFILES}
_HUMAN = dict(zip(ATTRIBUTES, (9, 8, 8, 9, 9, 8, 8)))
PROFILE_BY_KEY = {**OLD_PROFILES,
                  **{k: RaceProfile(k, {a: v + p.attributes.get(a, 0) for a, v in _HUMAN.items()}, {r: 0 for r in REALMS})
                     for k, p in PEOPLE.items()}}
PLAYABLE = tuple(PEOPLE)            # what a new character can be; the others live in the world


def profile(race: str, old: bool = False) -> RaceProfile:
    try:
        return (OLD_PROFILES if old else PROFILE_BY_KEY)[race]
    except KeyError:
        raise KeyError(f"no character profile for race {race!r}; playable: {', '.join(PLAYABLE)}") from None
