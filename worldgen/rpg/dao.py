"""The Dao of a character: an element, joined by a path, later extended to a higher Dao.

* Roots are a character's affinity to elements, given by ancestry or bloodline (see ``lineage``). The strong root doubles the
  bonus of its element. The weak roots are the opposed elements: closed to dwarves, elves and Yao, while the halves gain half
  the practice from them. Humans have no roots and may follow everything.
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
    _P("wind", "Wind", ("bow", "sling", "eagle_eye", "scouting", "mapping", "air_magic"), ("shadow", "machine")),
    _P("flame", "Flame", ("fire_magic", "scribe", "mythology"), ("heaven", "mind", "machine")),
    _P("heaven", "Heaven", ("divine_magic", "oratory", "diplomacy"), ("flame", "mind")),
    _P("mind", "Mind", ("mental_magic", "water_magic", "mind_control", "music"), ("flame", "heaven")),
    _P("machine", "Machine", ("earth_magic", "air_magic", "artifacts", "firearms"), ("wind", "flame")),
)
PATH_BY_KEY = {p.key: p for p in PATHS}

# what the older peoples lean to, whose roots are rolled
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
    """What the right element and path grow into once a skill of the path is Legendary.

    Most are plain numbers. ``mods`` adds to those of the element and knows a few more keys: ``damage``
    (percent, weapons), ``ac``, ``regen`` (hit points a round), ``crit`` (killing blow, percent), ``swings``.
    ``strike``: condition and chance a weapon leaves on a foe it hits. ``families`` and ``spell_mods``:
    spells changed as by a version of the family, see ``branches``. The rest are read by key in ``combat``,
    ``magic`` and ``character``."""
    key: str
    name: str
    element: str
    path: str
    text: str
    mods: dict = field(default_factory=dict)
    strike: tuple = (None, 0)
    families: tuple[str, ...] = ()
    spell_mods: dict = field(default_factory=dict)


_H = HigherDao
HIGHER_DAOS: tuple[HigherDao, ...] = (
    _H("sharpness", "Sharpness", "metal", "blade", "blows ignore a third of the armour"),
    _H("wildfire", "Wildfire", "fire", "blade", "weapons do a fifth more damage", {"damage": 20}),
    _H("rampart", "Rampart", "earth", "blade", "every blow taken does 4 damage less", {"guard": 4}),
    _H("silent_lightning", "Silent Lightning", "lightning", "edge", "acts first in the first round of a fight"),
    _H("severance", "Severance", "metal", "edge", "killing blows come 4 % more often", {"crit": 4}),
    _H("eclipse", "Eclipse", "shadow", "edge", "one hit in eight blinds", strike=(R.BLINDED, 12)),
    _H("night", "Night", "shadow", "shadow", "a strike out of hiding often leaves them hidden"),
    _H("mirage", "Mirage", "wind", "shadow", "armour class 4 better", {"ac": 4}),
    _H("venom", "Venom", "water", "shadow", "one hit in four poisons", strike=(R.POISONED, 25)),
    _H("mountain", "Mountain", "earth", "body", "cannot be paralysed or slowed"),
    _H("river", "Flowing River", "water", "body", "closes 4 hit points of wounds every round", {"regen": 4}),
    _H("whirling_leaf", "Whirling Leaf", "wind", "body", "every attack gets one more swing", {"swings": 1}),
    _H("storm", "Storm", "wind", "wind", "once a round a second shot flies at another foe"),
    _H("thunderbolt", "Thunderbolt", "lightning", "wind", "one hit in five slows", strike=(R.SLOWED, 20)),
    _H("falling_star", "Falling Star", "light", "wind", "shots hit 10 % more often, and what hits glances off 15 % less often",
       {"ranged": 10, "pierce": 15}),
    _H("sun", "Sun", "fire", "flame", "fire spells ignore half of the resistance"),
    _H("firestorm", "Firestorm", "wind", "flame", "fire that burns a group reaches the next one at three quarters strength",
       families=("fire_magic",), spell_mods={"splash": 0.75}),
    _H("white_flame", "White Flame", "lightning", "flame", "fire spells do a quarter more damage",
       families=("fire_magic",), spell_mods={"damage": 1.25}),
    _H("dawn", "Dawn", "light", "heaven", "healing also lifts an ailment"),
    _H("judgement", "Judgement", "fire", "heaven", "holy spells do a third more damage",
       families=("divine_magic",), spell_mods={"damage": 1.33}),
    _H("grace", "Grace", "water", "heaven", "healing is two fifths stronger",
       families=("divine_magic",), spell_mods={"heal": 1.4}),
    _H("still_water", "Still Water", "water", "mind", "lesser foes cannot resist mental spells"),
    _H("clear_thought", "Clear Thought", "lightning", "mind", "harm to the mind or by water is hard to resist and lasts two rounds longer",
       families=("mental_magic", "water_magic"), spell_mods={"condition": 10, "turns": 2}),
    _H("nightmare", "Nightmare", "shadow", "mind", "mental damage frightens four times in ten",
       families=("mental_magic",), spell_mods={"leaves": (R.AFRAID, 40)}),
    _H("living_metal", "Living Metal", "metal", "machine", "wands never crumble and shots from firearms never glance off"),
    _H("crucible", "Crucible", "fire", "machine", "earth and air spells do a quarter more damage",
       families=("earth_magic", "air_magic"), spell_mods={"damage": 1.25}),
    _H("quicksilver", "Quicksilver", "water", "machine", "clouds last three rounds longer, gases and acids leave their harm more often",
       families=("earth_magic", "air_magic"), spell_mods={"cloud": 3, "chance": 25}),
)
HIGHER_BY_PAIR = {(h.element, h.path): h for h in HIGHER_DAOS}


def merge_mods(a: dict, b: dict) -> dict:
    """Two sets of spell modifiers together: strengths multiply, the better spread and pierce count, the rest adds up."""
    out = dict(a)
    for k, v in b.items():
        if k not in out:
            out[k] = v
        elif k in ("damage", "heal", "single"):
            out[k] *= v
        elif k == "splash":
            out[k] = max(out[k], v)
        elif k == "pierce":
            out[k] = min(out[k], v)
        elif k == "leaves":
            out[k] = max(out[k], v, key=lambda x: x[1])
        else:
            out[k] += v
    return out
