"""The Dao of a character: an element, joined by a path, later extended to a higher Dao.

* Roots are a character's affinity to two elements, rolled at creation. The strong root doubles the
  bonus of its element, the weak root halves the practice gained while following it.
* The element (level 4) gives a slight lasting bonus and colours the wound a killing blow leaves on a boss.
* The path (level 8, at a temple) names the skills that come easier and may pass Grandmaster.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules as R

ELEMENT_LEVEL, PATH_LEVEL = 4, 8
CHANGE_PRICE = 10               # skill points to turn to another element or path
PATH_DISCOUNT = 0.8             # price of the tiers of path skills
PATH_PRACTICE = 1.5             # practice in path skills
WEAK_ROOT_PRACTICE = 0.5


@dataclass(frozen=True)
class Element:
    """``mods``: attributes, ``resist_<realm>`` and what combat reads: ``guard`` (damage off every blow),
    ``ranged`` (to hit), ``pierce`` (to penetrate), ``hide`` (percent)."""
    key: str
    name: str
    text: str
    wound: str                  # condition a grievous wound leaves
    opposed: str
    mods: dict = field(default_factory=dict)


_E = Element
ELEMENTS: tuple[Element, ...] = (
    _E("lightning", "Lightning", "Speed +1, Intelligence +1", R.SLOWED, "earth", {"spd": 1, "int": 1}),
    _E("earth", "Earth", "Vitality +1, every blow does 1 damage less", R.WEAKENED, "lightning", {"vit": 1, "guard": 1}),
    _E("fire", "Fire", "Strength +1, fire resistance +10", R.AFRAID, "water", {"str": 1, "resist_fire": 10}),
    _E("water", "Water", "Piety +1, water resistance +10", R.NAUSEATED, "fire", {"pie": 1, "resist_water": 10}),
    _E("wind", "Wind", "Dexterity +1, ranged attacks +5 % to hit", R.IRRITATED, "metal", {"dex": 1, "ranged": 5}),
    _E("metal", "Metal", "Strength +1, 5 % fewer glancing blows", R.WEAKENED, "wind", {"str": 1, "pierce": 5}),
    _E("shadow", "Shadow", "Speed +1, hiding +5 %", R.BLINDED, "light", {"spd": 1, "hide": 5}),
    _E("light", "Light", "Personality +1, mental resistance +10", R.BLINDED, "shadow", {"per": 1, "resist_mental": 10}),
)
ELEMENT_BY_KEY = {e.key: e for e in ELEMENTS}


@dataclass(frozen=True)
class Path:
    key: str
    name: str
    skills: tuple[str, ...]
    compatible: tuple[str, ...]     # paths a follower may turn to


_P = Path
PATHS: tuple[Path, ...] = (
    _P("blade", "Blade", ("sword", "axe", "power_strike", "shield"), ("edge", "body")),
    _P("edge", "Severing Edge", ("kirijutsu", "wand_dagger", "pole_staff", "snake_speed"), ("blade",)),
    _P("shadow", "Shadow", ("ninjutsu", "skulduggery", "legerdemain", "throwing"), ("wind",)),
    _P("body", "Iron Body", ("hands_feet", "reflexion", "mace_flail", "climbing", "swimming"), ("blade",)),
    _P("wind", "Wind", ("bow", "sling", "eagle_eye", "scouting", "mapping"), ("shadow", "machine")),
    _P("flame", "Flame", ("thaumaturgy", "scribe", "mythology"), ("heaven", "mind", "machine")),
    _P("heaven", "Heaven", ("theology", "oratory", "diplomacy"), ("flame", "mind")),
    _P("mind", "Mind", ("theosophy", "mind_control", "music"), ("flame", "heaven")),
    _P("machine", "Machine", ("alchemy", "artifacts", "firearms"), ("wind", "flame")),
)
PATH_BY_KEY = {p.key: p for p in PATHS}

# what a people leans to; everybody else rolls evenly
_PEOPLES = {
    "dwarf": ("earth", "metal"), "elf": ("wind", "light"), "gnome": ("metal", "lightning"), "hobbit": ("earth", "water"),
    "faerie": ("wind", "light"), "lizardman": ("water", "fire"), "dracon": ("fire", "metal"), "felpurr": ("wind", "shadow"),
    "rawulf": ("light", "earth"), "mook": ("lightning", "light"), "goblin": ("shadow", "fire"), "kobold": ("shadow", "earth"),
    "trang": ("metal", "shadow"), "umpani": ("metal", "earth"), "rattkin": ("shadow", "wind"), "munk": ("light", "wind"),
    "gorn": ("earth", "fire"), "dane": ("shadow", "lightning"), "helazoid": ("lightning", "wind"),
    "trynnie": ("wind", "water"), "rapax": ("fire", "shadow"),
}


def roll_roots(rng, race: str, attributes: dict) -> tuple[str, str]:
    """(strong, weak): weighted by the people and by the attributes each element favours."""
    weights = []
    for e in ELEMENTS:
        favoured = [attributes.get(a, 10) for a in e.mods if a in R.ATTRIBUTES]
        weights.append(1 + max(0, max(favoured, default=10) - 9) + (6 if e.key in _PEOPLES.get(race, ()) else 0))
    strong = rng.choices(ELEMENTS, weights)[0]
    rest = [(e, w) for e, w in zip(ELEMENTS, weights) if e is not strong]
    top = max(w for _, w in rest) + 1
    weak = rng.choices([e for e, _ in rest], [top - w for _, w in rest])[0]
    return strong.key, weak.key


@dataclass(frozen=True)
class HigherDao:
    """What the right element and path grow into once a skill of the path is Legendary."""
    key: str
    name: str
    element: str
    path: str
    text: str


_H = HigherDao
HIGHER_DAOS: tuple[HigherDao, ...] = (
    _H("sharpness", "Sharpness", "metal", "blade", "blows ignore a third of the armour"),
    _H("silent_lightning", "Silent Lightning", "lightning", "edge", "acts first in the first round of a fight"),
    _H("night", "Night", "shadow", "shadow", "a strike out of hiding often leaves them hidden"),
    _H("mountain", "Mountain", "earth", "body", "cannot be paralysed or slowed"),
    _H("storm", "Storm", "wind", "wind", "once a round a second shot flies at another foe"),
    _H("sun", "Sun", "fire", "flame", "fire spells ignore half of the resistance"),
    _H("dawn", "Dawn", "light", "heaven", "healing also lifts an ailment"),
    _H("still_water", "Still Water", "water", "mind", "lesser foes cannot resist mental spells"),
    _H("living_metal", "Living Metal", "metal", "machine", "wands never crumble and shots from firearms never glance off"),
)
