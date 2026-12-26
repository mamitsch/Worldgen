"""Aspects: the same monster steeped in something, such as a flame qiongqi or a venom bashe.

Any creature of legend can have one. A pack shares it, and it depends only on the seed and the name of the pack, so
nothing has to be saved and no other dice are touched:

    aspect_of(seed, pack, "griffon", 12)      # "flame", or "" for none
    lore.called("griffon", "flame")           # "flame qiongqi"

``rpg.monsters.varied`` turns the numbers below into combat values.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core import py_rng
from .fauna import BY_KEY
from .lore import CREATURES

FROM_LEVEL = 3                      # weaker creatures have no aspects: new parties meet them
CHANCE, PER_LEVEL, MOST = 25, 1, 45       # percent of the packs of level 3, more for every level above it, at most


@dataclass(frozen=True)
class Aspect:
    key: str                        # also the word before the name
    about: str
    tint: tuple[int, int, int]      # what its picture is washed with
    resist: dict = field(default_factory=dict)      # added to the resistances, in percent
    condition: str | None = None    # what its blows leave behind, ``chance`` times in a hundred
    chance: int = 0
    realm: str | None = None        # the resistance that guards against that; with ``breath`` also what it breathes
    breath: bool = False            # those that live alone breathe it
    hp: float = 1.0
    damage: float = 1.0
    ac: int = 0                     # better armour is positive here
    speed: int = 0
    xp: float = 1.2
    level: int = FROM_LEVEL         # not below this level
    weight: float = 1.0

    @property
    def weakness(self) -> str:
        """The realm whose spells harm it most, "" for none."""
        realm = min(self.resist, key=self.resist.get, default="")
        return realm if realm and self.resist[realm] < 0 else ""


ASPECTS = (
    Aspect("flame", "steeped in fire qi: fire hardly harms it, water does", (240, 168, 120), {"fire": 60, "water": -40}, realm="fire",
           breath=True, damage=1.15),
    Aspect("frost", "steeped in ice qi: its blows slow, and it fears fire", (176, 208, 236), {"water": 25, "fire": -40}, "slowed", 20,
           "water", breath=True),
    Aspect("thunder", "it has swallowed lightning: quick, and its blows can paralyse", (226, 206, 130), {"air": 60, "earth": -40},
           "paralyzed", 6, "air", breath=True, speed=3),
    Aspect("venom", "it has fed on poison all its life", (168, 200, 130), {"earth": 40, "fire": -30}, "poisoned", 30, "air"),
    Aspect("iron", "it has tempered its body: hard to wound, but slow", (164, 168, 180), {"earth": 40, "air": -40}, ac=4, speed=-2),
    Aspect("yin", "it lives on the breath of graves and drains strength", (160, 148, 190), {"mental": 40, "divine": -40}, "weakened", 25,
           "mental"),
    Aspect("blood", "it feeds on blood: fierce and careless", (208, 120, 116), {"mental": -30}, damage=1.25, ac=-2, speed=2),
    Aspect("ancient", "the blood of the first beasts runs in it", (222, 190, 120), {r: 10 for r in ("fire", "water", "air", "earth", "mental", "divine")},
           hp=1.3, damage=1.1, xp=1.45, level=8, weight=0.6),
)
BY_ASPECT = {a.key: a for a in ASPECTS}

# creatures whose name already says what they are made of
_MADE = ("frost", "fire", "ice", "magma", "lava", "storm", "thunder", "snow", "ghost fire", "plague", "miasma", "marsh", "bronze",
         "red dragon", "blood", "stone", "spark", "yin", "bone", "moon")


def _can_have(species: str) -> bool:
    c = BY_KEY.get(species)
    if c is None or species not in CREATURES or c.benign or c.element or c.kind in ("outlaw", "elemental", "slime"):
        return False
    return not any(w in CREATURES[species][0].split() or w == CREATURES[species][0] for w in _MADE)


STEEPED = frozenset(k for k in CREATURES if _can_have(k))       # the species that can have an aspect


def aspect_of(seed: int, pack, species: str, level: int) -> str:
    """The aspect of a pack, "" for none."""
    if level < FROM_LEVEL or species not in STEEPED:
        return ""
    rng = py_rng("aspect", seed, pack)
    if rng.random() * 100 >= min(MOST, CHANCE + PER_LEVEL * (level - FROM_LEVEL)):
        return ""
    pool = [a for a in ASPECTS if level >= a.level]
    return rng.choices(pool, [a.weight for a in pool])[0].key
