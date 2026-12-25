"""Which peoples can live in one town.

``compatibility(a, b)`` is a score 0..1 for two race keys of data/races.py.
Peoples at or above ``MIXING`` share towns when they also trade or border each
other and their realms are not enemies (see stages/settlements.py).

The score comes from three sources, strongest first:

* ``FOES``: enmities taken from the games. Umpani against T'Rang and Rattkin
  against Trynnie follow Wizardry 7 and 8; the Rapax tolerate nobody; goblins
  against the settled peoples and kobolds as thieves follow Dwarf Fortress.
  Dane against Munk and Gorn is my reading of the rival orders of Wizardry 7.
* ``FRIENDS``: groups that mix easily. The first group is the party of
  Wizardry 1 to 5 (human, elf, dwarf, gnome, hobbit); Mook with Umpani follows
  the alliance of Wizardry 8. The rest are assumptions from shared habitat and
  temper and are meant to be tuned.
* everything else: a guess from temper. Peaceful trading peoples get along,
  warlike ones keep to themselves.
"""
from __future__ import annotations

from .cultures import CULTURE_BY_RACE
from .races import RACE_BY_KEY

MIXING = 0.55           # from this score on two peoples share a town

FRIENDS: list[tuple[str, ...]] = [
    ("human", "elf", "dwarf", "gnome", "hobbit"),
    ("elf", "faerie", "trynnie"),
    ("human", "hobbit", "felpurr", "rawulf"),
    ("human", "dwarf", "gorn"),
    ("mook", "umpani"),
    ("mook", "gnome", "munk"),
    ("rawulf", "munk"),
    ("lizardman", "dracon"),
    ("goblin", "kobold"),
    ("rattkin", "trang"),
    ("rattkin", "goblin"),
    ("helazoid", "mook"),
]
FOES: list[tuple[str, str]] = [
    ("umpani", "trang"), ("rattkin", "trynnie"), ("dane", "munk"), ("dane", "gorn"),
    ("goblin", "elf"), ("goblin", "dwarf"), ("goblin", "human"), ("goblin", "hobbit"), ("goblin", "gnome"),
    ("kobold", "gnome"), ("kobold", "dwarf"), ("faerie", "trang"), ("lizardman", "hobbit"),
]
HOSTILE_TO_ALL = ("rapax",)
ALOOF = ("kobold", "dane", "helazoid")      # mix only with the friends named above

_FRIEND = {frozenset((a, b)) for group in FRIENDS for a in group for b in group if a != b}
_FOE = {frozenset(p) for p in FOES}


def compatibility(a: str, b: str) -> float:
    if a == b:
        return 1.0
    pair = frozenset((a, b))
    if a in HOSTILE_TO_ALL or b in HOSTILE_TO_ALL or pair in _FOE:
        return 0.0
    if pair in _FRIEND:
        return 0.85
    ra, rb = RACE_BY_KEY.get(a), RACE_BY_KEY.get(b)
    ca, cb = CULTURE_BY_RACE.get(a), CULTURE_BY_RACE.get(b)
    if not (ra and rb and ca and cb and ra.civilized and rb.civilized):
        return 0.0
    if a in ALOOF or b in ALOOF:
        return 0.3
    return round(max(0.0, 0.7 - 0.55 * max(ra.aggression, rb.aggression) + 0.1 * (ca.trade + cb.trade) / 2), 2)


def compatible(a: str, b: str) -> bool:
    return compatibility(a, b) >= MIXING


def partners(a: str) -> list[str]:
    """Peoples that can share a town with ``a``, best first."""
    out = [(compatibility(a, r.key), r.key) for r in RACE_BY_KEY.values() if r.civilized and r.key != a]
    return [k for c, k in sorted(out, key=lambda t: (-t[0], t[1])) if c >= MIXING]
