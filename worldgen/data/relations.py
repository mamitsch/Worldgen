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

In worlds with half peoples (``WorldConfig.halves``) the four great peoples follow ``REGARD`` instead: dwarves and
elves hate each other, elves accept Yao, dwarves accept humans, humans and Yao distrust each other a little. The
same table says what a town thinks of a character (``regard``), together with the lot of the half peoples: looked
down on in every town, at home in their own quarter, where everybody else is a stranger.
"""
from __future__ import annotations

from .cultures import CULTURE_BY_RACE
from .lore import folk
from .races import COURTS, RACE_BY_KEY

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


HALVES = {"half_dwarf": "dwarf", "half_elf": "elf", "half_yao": "yao"}      # and the parent who is not human
HATED, DISTRUSTED, NEUTRAL, ACCEPTED = "hated", "distrusted", "neutral", "accepted"
REGARD: dict[frozenset, str] = {frozenset(pair): how for *pair, how in (
    ("dwarf", "elf", HATED), ("human", "yao", DISTRUSTED), ("elf", "yao", ACCEPTED), ("human", "dwarf", ACCEPTED),
    ("human", "elf", NEUTRAL), ("dwarf", "yao", NEUTRAL))}
REPUTATION = {HATED: -30, DISTRUSTED: -5, NEUTRAL: 0, ACCEPTED: 5}         # of one character in a town of the other people ...
KIN = 10                                    # ... in one of the own people ...
HALF = {"low": -15, "fair": -8, "": -15}    # ... of a half in any town, by ``Site.quarter`` ...
QUARTER_KIN, QUARTER_STRANGER = 15, -10     # ... and in the quarter of the half peoples
RELATIONS = {HATED: -40, DISTRUSTED: -5, NEUTRAL: 0, ACCEPTED: 25}         # of two realms when they first meet
_SHARE = {HATED: 0.0, DISTRUSTED: 0.6, NEUTRAL: 0.65, ACCEPTED: 0.85}       # see ``compatibility``


def great(race: str) -> str:
    """The great people a people belongs to: "yao" for all courts, the people itself for any other."""
    return "yao" if race in COURTS else race


def between(a: str, b: str) -> str | None:
    """How two different great peoples look at each other; None for any other pair."""
    return REGARD.get(frozenset((great(a), great(b))))


def relations_at_first(a: str, b: str) -> int:
    how = between(a, b)
    return RELATIONS[how] if how else 0


def regard(host: str, guest: str, quarter: str = "") -> int:
    """Reputation a character of the people ``guest`` has from birth in a town of the people ``host``."""
    if guest in HALVES:
        return HALF[quarter]
    if great(host) == great(guest):
        return KIN
    how = between(host, guest)
    return REPUTATION[how] if how else 0


def regard_in_quarter(guest: str) -> int:
    return QUARTER_KIN if guest in HALVES else QUARTER_STRANGER


def halves_of(site) -> dict[str, int]:
    """The half peoples among the residents of a place, the most numerous first."""
    return dict(sorted(((r, n) for r, n in site.residents.items() if r in HALVES), key=lambda t: (-t[1], t[0])))


def quarter_name(site) -> str:
    """"half-elf quarter", or "quarter of the halves" where several kinds live; "" without one."""
    kinds = list(halves_of(site)) if site.quarter else []
    return "" if not kinds else f"{folk(kinds[0])} quarter" if len(kinds) == 1 else "quarter of the halves"


def compatibility(a: str, b: str, halves: bool = True) -> float:
    """``halves``: False in worlds made before the half peoples lived in towns."""
    if a == b:
        return 1.0
    pair = frozenset((a, b))
    if halves and between(a, b):
        return _SHARE[between(a, b)]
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
