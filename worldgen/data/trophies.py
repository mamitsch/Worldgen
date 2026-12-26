"""What a hunter takes from a slain creature: hides, fangs, venom glands, shells.

``TROPHIES`` maps a species of ``data/fauna.py`` to its trophy. Creatures that
carry coins and gear (``PURSES``, ``PURSE_KINDS``) have none, except dragons,
who have both. Ghosts leave nothing but what they carried in life.

A trophy has no use but its price. The value of one piece grows with the level
and size of the creature (``VALUE_PER_LEVEL``); shops pay about half of it.
``trade`` names the shop that pays the better price besides the general store:
``armor`` wants hides and shells, ``alchemist`` glands and slime, ``magic``
cores, dust and other strange matter, ``general`` food and feathers.
"""
from __future__ import annotations

from dataclasses import dataclass

from .fauna import FAUNA
from .lore import called

VALUE_PER_LEVEL = 12
SIZE_VALUE = {"tiny": 0.5, "small": 0.75, "medium": 1.0, "large": 1.25, "huge": 1.6}
SIZE_WEIGHT = {"tiny": 0.2, "small": 0.5, "medium": 1.5, "large": 4.0, "huge": 8.0}      # pounds

# who has pockets: coins and gear instead of a hide
PURSE_KINDS = frozenset({"humanoid", "outlaw", "animal_person", "undead", "demon", "dragon"})
PURSES = frozenset({"satyr", "ogre", "ogre_lord", "blind_cave_ogre", "troll", "minotaur", "giant", "cyclops", "ettin",
                    "fire_giant", "frost_giant", "earth_giant", "poison_giant", "molemarian", "gorgon", "cave_troll", "war_troll", "stone_troll",
                    "troll_berserker", "troll_king", "storm_giant"})

# part -> (shop that pays best, words in a species key it belongs to). The first match counts.
_PARTS = (
    ("Tusks", "general", ("boar", "elephant", "walrus", "warthog", "narwhal")),
    ("Horn", "magic", ("unicorn", "rhinoceros", "draltha")),
    ("Antlers", "general", ("deer", "elk", "moose")),
    ("Venom Gland", "alchemist", ("rattlesnake", "gila", "scorpion", "spider", "medusalizard", "toad")),
    ("Shell", "armor", ("tortoise", "turtle", "crab", "snapping", "crundle")),
    ("Carapace", "armor", ("beetle", "roach", "crawler", "dragon_fly", "seeker", "reacher", "hogar")),
    ("Skin", "armor", ("python", "crocodile", "alligator", "olm", "lizard", "basilisk", "salamander", "leech", "hydra", "swallower", "pond_grabber", "shark")),
    ("Feathers", "general", ("raven", "owl", "falcon", "eagle", "vulture", "parrot", "heron", "albatross", "penguin",
                             "ostrich", "harpy", "griffon", "roc", "hawk", "picus", "apus")),
    ("Wing", "alchemist", ("bat", "gargoyle")),
    ("Dust", "magic", ("pixie",)),
    ("Eye", "magic", ("gaze_hound", "hungry_head", "flack")),
    ("Bulb", "alchemist", ("strangler", "devourer", "cap_hopper")),
    ("Bladder", "alchemist", ("cave_floater", "gas_cloud", "blood_man", "flesh_ball")),
    ("Scales", "armor", ("dragon", "wyvern", "wyrm", "drake", "sea_monster")),
    ("Claw", "general", ("mole_", "_mole", "manera", "jabberer", "grimeling", "foul_blendec", "bleeb",
                         "fire_imp", "forgotten_beast", "depth_dweller")),
    ("Ink Sac", "alchemist", ("squid",)),
    ("Oil", "alchemist", ("whale", "orca", "seal")),
)
# otherwise by kind and medium
_BY_KIND = {"insect": ("Carapace", "armor"), "slime": ("Residue", "alchemist"), "construct": ("Core", "magic"), "elemental": ("Ember", "magic")}
_FISH, _FUR = ("Fillet", "general"), ("Pelt", "armor")
# where the words above would mislead, or the name would stutter: species -> (full name, trade)
_NAMED = {"river_otter": ("River Otter Pelt", "armor"), "elk_bird": ("Elk Bird Feathers", "general"),
          "creeping_eye": ("Creeping Eye Lens", "magic"), "nightwing": ("Nightwing Membrane", "alchemist"),
          "will_o_wisp": ("Ghost Fire Dust", "magic"), "chimera": ("Taotie Gall", "alchemist"),
          "sea_serpent": ("Sea Jiao Scales", "armor"), "rutherer": ("Rutherer Pelt", "armor"),
          "bronze_colossus": ("Bronze Colossus Heart", "magic"), "creeping_coin": ("Coin Spirit Metal", "magic"),
          "gargoyle": ("Chiwen Horn", "alchemist"), "seeker": ("Yellow Weasel Pelt", "armor"), "apus": ("Yayu Pelt", "general"),
          "hogar": ("Boar Yaoguai Tusks", "armor"), "flack": ("Hundun Skin", "magic"), "bleeb": ("Shuihu Scales", "general"),
          "gaze_hound": ("Tiangou Fang", "magic"), "depth_dweller": ("Shrimp Soldier Shell", "general"),
          "stone_basilisk": ("Bixi Shell", "armor"), "thunder_basilisk": ("Kui Drum Hide", "armor"), "fire_salamander": ("Fire Rat Pelt", "armor"),
          "sea_monster": ("Kun Pearl", "armor"), "lightning_lizard": ("Thunder Beast Pelt", "armor"), "magma_basilisk": ("Suanni Mane", "armor"),
          "dread_widow": ("Demoness Silk", "armor")}


@dataclass(frozen=True)
class Trophy:
    key: str                    # item key: "wolf_trophy"
    name: str                   # "Wolf Pelt"
    species: str
    trade: str                  # kind of shop that deals in it
    level: int
    value: int                  # gold for one piece
    weight: float               # pounds


def carries_purse(key: str, kinds) -> bool:
    """Whether a creature carries coins and gear."""
    return key in PURSES or bool(PURSE_KINDS & set(kinds))


def part_of(creature) -> tuple[str, str] | None:
    """(part, trade) for a species; None for those that only carry a purse."""
    if carries_purse(creature.key, (creature.kind,)) and creature.kind != "dragon":
        return None
    if creature.kind == "elemental" and creature.element not in (None, "fire"):
        return "Shard", "magic"
    if creature.kind in _BY_KIND:
        return _BY_KIND[creature.kind]
    for part, trade, words in _PARTS:
        if any(w in creature.key for w in words):
            return part, trade
    return _FISH if creature.medium == "water" else _FUR


def build(size_of) -> dict[str, Trophy]:
    """Species key -> trophy. ``size_of(key, kinds, level)`` names the size of a species."""
    out = {}
    for c in FAUNA:
        part = part_of(c)
        if part is None:
            continue
        size = size_of(c.key, (c.kind,), c.level)
        name, trade = _NAMED.get(c.key, (f"{called(c.key).title()} {part[0]}", part[1]))
        out[c.key] = Trophy(f"{c.key}_trophy", name, c.key, trade, c.level,
                            max(2, round(VALUE_PER_LEVEL * c.level * SIZE_VALUE[size])), SIZE_WEIGHT[size])
    return out
