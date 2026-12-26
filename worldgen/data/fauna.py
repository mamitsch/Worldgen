"""Creature registry: the wildlife of Dwarf Fortress plus monsters from the Wizardry games.

Every creature has a ``level`` from 1 (a hare, a Bubbly Slime) to 20 (a bronze
colossus). The level of a place decides which creatures can live there, see
``stages/fauna.py``. The Dwarf Fortress animals carry the low levels and the
everyday wildlife; most Wizardry monsters sit higher, so they show up where
the level of a start area rises towards its edge.

``habitats`` are biome names (lower case) for creatures on land and in the
air, ``river`` / ``lake`` / ``ocean`` for swimmers and ``cavern1`` ..
``cavern3`` for the underworld. ``min_savagery`` follows Dwarf Fortress:
giant animals and animal people only live in savage country. Numeric ids are
fixed so that saved areas stay valid when the table grows.

Names taken from the Wizardry games are placeholders for lore work; they are
third-party IP and would need renaming or licensing before any public release.
The levels are this project's own scale, not the hit dice of either game.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

LAND, WATER, AIR = "land", "water", "air"
MAX_LEVEL = 20
DF, WIZ1, WIZ6, WIZ7, WIZ8 = "Dwarf Fortress", "Wizardry 1", "Wizardry 6", "Wizardry 7", "Wizardry 8"
BOTH = "Dwarf Fortress; Wizardry 1"
OWN = "own"

_BROAD, _CONIFER, _TAIGA, _JUNGLE = "forest_broadleaf", "forest_conifer", "taiga", "jungle"
_TEMP_FOREST = (_BROAD, _CONIFER)
_FOREST = (_BROAD, _CONIFER, _TAIGA, _JUNGLE)
_OPEN = ("grassland", "savanna", "shrubland", "hills")
_WET = ("marsh", "swamp", "mangrove")
_DESERT = ("desert_sand", "desert_rock", "badlands")
_COLD = ("tundra", "glacier", "taiga")
_HIGH = ("mountain", "hills")
_ANY_LAND = _FOREST + _OPEN + _WET + _DESERT + ("tundra", "mountain", "glacier")
_FRESH = ("river", "lake")
_CAV12, _CAV23 = ("cavern1", "cavern2"), ("cavern2", "cavern3")
_CAVES = ("cavern1", "cavern2", "cavern3")


@dataclass(frozen=True)
class Creature:
    id: int
    key: str
    kind: str                            # animal | giant | animal_person | humanoid | outlaw | monster | slime | undead
    #                                      | construct | elemental | demon | dragon | insect
    source: str                          # which game the creature comes from
    level: int                           # 1 .. MAX_LEVEL
    habitats: tuple[str, ...]
    medium: str = LAND                   # land | water | air
    group: tuple[int, int] = (1, 1)      # smallest and largest pack
    weight: float = 1.0                  # relative abundance inside its habitats
    temp: tuple[float, float] = (-60.0, 60.0)   # mean annual temperature range (deg C); ignored underground
    alignment: int | None = None         # -1 evil lands only, +1 good lands only, None anywhere
    min_flux: int = 0                    # arcane flux (0-100) required at the site
    min_savagery: int = 0                # savagery (0-100) required on the surface
    benign: bool = False                 # ordinary wildlife: stays around however dangerous the land is
    element: str | None = None           # fire | frost | stone | storm: made of it, and hurt by its opposite
    size: str | None = None              # tiny | small | medium | large | huge; None: guessed from the name

    @property
    def wizardry(self) -> bool:
        return "Wizardry" in self.source


def _c(id, key, kind, source, level, habitats, medium=LAND, group=(1, 1), weight=1.0, temp=(-60, 60),
       align=None, flux=0, sav=0, benign=False) -> Creature:
    return Creature(id, key, kind, source, level, tuple(habitats), medium, group, weight, temp, align, flux, sav, benign)


def _wild(id, key, level, habitats, group=(1, 1), weight=2.0, temp=(-60, 60), medium=LAND, source=DF) -> Creature:
    """Ordinary Dwarf Fortress wildlife."""
    return _c(id, key, "animal", source, level, habitats, medium, group, weight, temp, benign=True)


def _giant(id, key, level, habitats, group=(1, 1), temp=(-60, 60), medium=LAND) -> Creature:
    return _c(id, key, "giant", DF, level, habitats, medium, group, 1.0, temp, sav=66)


def _folk(id, key, level, habitats, group=(2, 5), temp=(-60, 60), medium=LAND) -> Creature:
    return _c(id, key, "animal_person", DF, level, habitats, medium, group, 0.8, temp, sav=66)


def _deep(id, key, kind, level, group=(1, 1), medium=LAND, element=None, size=None, habitats=()) -> Creature:
    """A creature of the dungeons, see ``dungeon/themes.py``. ``habitats``: where a few of them also live above ground,
    because hardly anything else of their level does."""
    return Creature(id, key, kind, OWN, level, habitats, medium, group, element=element, size=size)


# creatures of the old games that are made of an element
_ELEMENTS = {
    "fire": ("fire_imp", "magma_crab", "fire_man", "fire_elemental", "magma_man", "lava_lord", "fire_giant", "fire_dragon"),
    "frost": ("ice_wolf", "blizzard_man", "yeti", "frost_giant"),
    "stone": ("gabbro_man", "amethyst_man", "earth_giant"),
}

FAUNA: list[Creature] = [
    # === Dwarf Fortress wildlife: land =========================================================
    _wild(1, "hare", 1, _TEMP_FOREST + _OPEN + ("tundra", _TAIGA), (1, 3), 3, (-14, 22)),
    _wild(2, "deer", 1, _TEMP_FOREST + ("hills", "shrubland", "grassland"), (2, 6), 3, (0, 22)),
    _wild(3, "red_squirrel", 1, _TEMP_FOREST + (_TAIGA,), (1, 2), 2, (-8, 20)),
    _wild(4, "fox", 1, _TEMP_FOREST + _OPEN, (1, 2), 2, (-4, 24)),
    _wild(5, "raccoon", 1, _TEMP_FOREST + ("swamp", "marsh"), (1, 3), 1.5, (2, 24)),
    _wild(6, "groundhog", 1, ("grassland", "hills", _BROAD), (1, 4), 1.5, (0, 20)),
    _wild(7, "badger", 2, _TEMP_FOREST + ("hills", "grassland"), (1, 2), 1.5, (0, 22)),
    _wild(8, "wild_boar", 2, _TEMP_FOREST + ("shrubland", "swamp", _JUNGLE), (2, 5), 2, (2, 60)),
    _wild(9, "elk", 2, _TEMP_FOREST + (_TAIGA, "hills", "grassland"), (2, 6), 2, (-8, 16)),
    _wild(10, "lynx", 2, _TEMP_FOREST + (_TAIGA, "mountain"), (1, 1), 1, (-12, 16)),
    _wild(11, "moose", 3, (_TAIGA, _CONIFER, "marsh", "swamp"), (1, 2), 1.5, (-12, 10)),
    _wild(12, "wolf", 3, _TEMP_FOREST + (_TAIGA, "tundra", "hills", "grassland"), (3, 7), 1.5, (-16, 18)),
    _wild(13, "coyote", 1, ("grassland", "shrubland", "hills") + _DESERT, (1, 3), 1.5, (4, 60), source=BOTH),
    _wild(14, "black_bear", 4, _TEMP_FOREST + (_TAIGA, "hills"), (1, 1), 1.2, (-6, 20)),
    _wild(15, "cougar", 4, ("mountain", "hills", _CONIFER, "shrubland", "badlands"), (1, 1), 1, (0, 26)),
    _wild(16, "grizzly_bear", 5, (_TAIGA, _CONIFER, "mountain", "tundra"), (1, 1), 1, (-12, 14)),
    _wild(17, "wolverine", 3, (_TAIGA, "tundra", "mountain"), (1, 1), 1, (-18, 6)),
    _wild(18, "reindeer", 1, ("tundra", _TAIGA), (4, 10), 3, (-20, 4)),
    _wild(19, "musk_ox", 2, ("tundra",), (3, 8), 2, (-24, 0)),
    _wild(20, "arctic_fox", 1, ("tundra", "glacier"), (1, 2), 2, (-30, 2)),
    _wild(21, "polar_bear", 6, ("tundra", "glacier"), (1, 1), 1, (-30, 0)),
    _wild(22, "penguin", 1, ("glacier", "tundra"), (4, 12), 1.5, (-30, 2)),
    _wild(23, "horse", 1, ("grassland", "savanna", "shrubland"), (3, 8), 2, (2, 26)),
    _wild(24, "bison", 2, ("grassland", "shrubland"), (4, 10), 2, (0, 22)),
    _wild(25, "gazelle", 1, ("savanna", "grassland", "shrubland"), (4, 10), 3, (16, 60)),
    _wild(26, "zebra", 1, ("savanna", "grassland"), (4, 10), 2, (18, 60)),
    _wild(27, "warthog", 2, ("savanna", "shrubland"), (2, 5), 2, (18, 60)),
    _wild(28, "ostrich", 2, ("savanna", "shrubland", "desert_rock"), (1, 4), 1.5, (16, 60)),
    _wild(29, "kangaroo", 1, ("savanna", "shrubland", "badlands"), (2, 6), 1.5, (14, 60)),
    _wild(30, "giraffe", 2, ("savanna",), (2, 5), 1.5, (18, 60)),
    _wild(31, "hyena", 3, ("savanna", "shrubland", "badlands"), (3, 6), 1.5, (16, 60)),
    _wild(32, "cheetah", 3, ("savanna", "grassland"), (1, 2), 1, (18, 60)),
    _wild(33, "honey_badger", 3, ("savanna", "shrubland", "desert_rock"), (1, 1), 1, (16, 60)),
    _wild(34, "lion", 5, ("savanna", "grassland"), (2, 5), 1, (18, 60)),
    _wild(35, "rhinoceros", 5, ("savanna", "shrubland"), (1, 2), 1, (18, 60)),
    _wild(36, "elephant", 5, ("savanna", _JUNGLE, "shrubland"), (3, 7), 1, (18, 60)),
    _wild(37, "camel", 1, _DESERT, (2, 6), 2, (10, 60)),
    _wild(38, "desert_tortoise", 1, _DESERT, (1, 2), 1.5, (14, 60)),
    _wild(39, "dingo", 2, _DESERT + ("savanna", "shrubland"), (2, 5), 1.5, (14, 60)),
    _wild(40, "rattlesnake", 2, _DESERT + ("shrubland",), (1, 1), 1.5, (10, 60)),
    _wild(41, "gila_monster", 2, _DESERT, (1, 1), 1, (14, 60)),
    _wild(42, "capuchin", 1, (_JUNGLE, "mangrove"), (3, 8), 3, (20, 60)),
    _wild(43, "tapir", 1, (_JUNGLE, "swamp"), (1, 2), 2, (20, 60)),
    _wild(44, "python", 3, (_JUNGLE, "swamp", "mangrove"), (1, 1), 1.5, (20, 60)),
    _wild(45, "leopard", 4, (_JUNGLE, "savanna"), (1, 1), 1, (18, 60)),
    _wild(46, "gorilla", 4, (_JUNGLE,), (2, 5), 1, (20, 60)),
    _wild(47, "jaguar", 4, (_JUNGLE, "swamp", "mangrove"), (1, 1), 1, (20, 60)),
    _wild(48, "tiger", 5, (_JUNGLE, _TAIGA, "swamp"), (1, 1), 1, (-10, 60)),
    _wild(49, "capybara", 1, _WET + (_JUNGLE,), (2, 6), 2, (16, 60), source=BOTH),
    _wild(50, "beaver", 1, ("marsh", "swamp", _BROAD, _CONIFER, _TAIGA), (1, 3), 1.5, (-8, 18)),
    _wild(51, "snapping_turtle", 2, _WET, (1, 1), 1.5, (6, 60)),
    _wild(52, "giant_toad", 2, _WET + ("cavern1",), (1, 3), 1.5, (6, 60), source=BOTH),
    _wild(53, "alligator", 4, ("swamp", "marsh", "mangrove"), (1, 3), 1.2, (16, 60)),
    _wild(54, "saltwater_crocodile", 5, ("mangrove", "swamp"), (1, 2), 1, (20, 60)),
    _wild(55, "hippo", 5, ("marsh", "swamp", "savanna"), (2, 5), 1, (20, 60)),
    _wild(56, "mountain_goat", 1, ("mountain", "hills"), (2, 6), 3, (-16, 12)),
    _wild(57, "marmot", 1, ("mountain", "hills", "tundra"), (2, 5), 2, (-14, 10)),
    _wild(58, "ibex", 1, ("mountain",), (2, 6), 2, (-12, 14)),
    _wild(59, "yak", 2, ("mountain", "tundra"), (2, 6), 1.5, (-20, 6)),
    # === Dwarf Fortress wildlife: air ==========================================================
    _wild(70, "raven", 1, _TEMP_FOREST + (_TAIGA, "hills", "mountain", "tundra"), (1, 4), 2, (-20, 20), AIR),
    _wild(71, "barn_owl", 1, _TEMP_FOREST + ("grassland", "hills"), (1, 1), 1.5, (0, 24), AIR),
    _wild(72, "peregrine_falcon", 1, _OPEN + ("mountain", "tundra"), (1, 1), 1.5, (-16, 26), AIR),
    _wild(73, "eagle", 2, ("mountain", "hills", _CONIFER, _TAIGA), (1, 2), 1.5, (-16, 20), AIR),
    _wild(74, "vulture", 1, _DESERT + ("savanna", "shrubland"), (2, 5), 2, (14, 60), AIR),
    _wild(75, "parrot", 1, (_JUNGLE, "mangrove"), (2, 6), 2, (20, 60), AIR),
    _wild(76, "heron", 1, _WET, (1, 2), 2, (2, 60), AIR),
    _wild(77, "snowy_owl", 1, ("tundra", "glacier", _TAIGA), (1, 1), 1.5, (-30, 2), AIR),
    _wild(78, "albatross", 1, ("ocean",), (1, 3), 1, (-20, 60), AIR),
    # === Dwarf Fortress wildlife: water ========================================================
    _wild(90, "carp", 1, _FRESH, (2, 6), 3, (2, 60), WATER),
    _wild(91, "brook_trout", 1, _FRESH, (2, 6), 3, (-10, 16), WATER),
    _wild(92, "salmon", 1, ("river",), (3, 8), 2, (-12, 14), WATER),
    _wild(93, "pike", 2, _FRESH, (1, 1), 2, (-8, 20), WATER),
    _wild(94, "sturgeon", 2, _FRESH, (1, 2), 1, (-6, 22), WATER),
    _wild(95, "longnose_gar", 2, _FRESH, (1, 2), 1.5, (14, 60), WATER),
    _wild(96, "river_otter", 1, _FRESH, (1, 3), 1.5, (-8, 26), WATER),
    _wild(97, "cod", 1, ("ocean",), (4, 10), 3, (-10, 14), WATER),
    _wild(98, "tuna", 1, ("ocean",), (3, 8), 2, (10, 60), WATER),
    _wild(99, "harbor_seal", 1, ("ocean",), (2, 6), 2, (-20, 14), WATER),
    _wild(100, "sea_turtle", 1, ("ocean",), (1, 2), 1.5, (16, 60), WATER),
    _wild(101, "narwhal", 2, ("ocean",), (2, 5), 1, (-30, 0), WATER),
    _wild(102, "walrus", 3, ("ocean",), (2, 6), 1, (-30, 2), WATER),
    _wild(103, "bull_shark", 4, ("ocean", "river"), (1, 2), 1, (16, 60), WATER),
    _wild(104, "great_white_shark", 6, ("ocean",), (1, 1), 0.8, (6, 26), WATER),
    _wild(105, "giant_squid", 6, ("ocean",), (1, 1), 0.6, (-10, 60), WATER),
    _wild(106, "orca", 7, ("ocean",), (2, 5), 0.6, (-30, 16), WATER),
    _wild(107, "sperm_whale", 8, ("ocean",), (1, 3), 0.5, (-10, 60), WATER),
    # === Dwarf Fortress: giant animals and animal people of savage lands =========================
    _giant(120, "giant_hare", 3, _TEMP_FOREST + _OPEN, (1, 3), (-14, 22)),
    _giant(121, "giant_badger", 5, _TEMP_FOREST + ("hills", "grassland"), (1, 2), (0, 22)),
    _giant(122, "giant_wild_boar", 5, _TEMP_FOREST + ("shrubland", "swamp", _JUNGLE), (1, 3), (2, 60)),
    _giant(123, "giant_wolf", 6, _TEMP_FOREST + (_TAIGA, "tundra", "hills"), (2, 5), (-16, 18)),
    _giant(124, "giant_moose", 6, (_TAIGA, _CONIFER, "marsh"), (1, 2), (-12, 10)),
    _giant(125, "giant_rattlesnake", 5, _DESERT + ("shrubland",), (1, 1), (10, 60)),
    _giant(126, "giant_desert_scorpion", 7, _DESERT, (1, 2), (14, 60)),
    _giant(127, "giant_python", 7, (_JUNGLE, "swamp", "mangrove"), (1, 1), (20, 60)),
    _giant(128, "giant_jaguar", 8, (_JUNGLE, "swamp"), (1, 1), (20, 60)),
    _giant(129, "giant_alligator", 8, ("swamp", "marsh", "mangrove"), (1, 2), (16, 60)),
    _giant(130, "giant_grizzly_bear", 9, (_TAIGA, _CONIFER, "mountain", "tundra"), (1, 1), (-12, 14)),
    _giant(131, "giant_lion", 9, ("savanna", "grassland"), (1, 3), (18, 60)),
    _giant(132, "giant_tiger", 9, (_JUNGLE, _TAIGA, "swamp"), (1, 1), (-10, 60)),
    _giant(133, "giant_polar_bear", 10, ("tundra", "glacier"), (1, 1), (-30, 0)),
    _giant(134, "giant_elephant", 12, ("savanna", _JUNGLE), (1, 3), (18, 60)),
    _giant(135, "giant_eagle", 6, ("mountain", "hills", _CONIFER, _TAIGA), (1, 2), (-16, 20), AIR),
    _giant(136, "giant_vulture", 4, _DESERT + ("savanna",), (1, 3), (14, 60), AIR),
    _giant(137, "giant_bat", 3, _FOREST + _CAV12, (2, 5), (4, 60), AIR),
    _folk(140, "hare_man", 1, _TEMP_FOREST + _OPEN, (2, 6), (-14, 22)),
    _folk(141, "wolf_man", 3, _TEMP_FOREST + (_TAIGA, "tundra", "hills"), (2, 5), (-16, 18)),
    _folk(142, "bear_man", 4, _TEMP_FOREST + (_TAIGA, "mountain"), (1, 3), (-12, 20)),
    _folk(143, "python_man", 3, (_JUNGLE, "swamp", "mangrove"), (2, 4), (20, 60)),
    _folk(144, "alligator_man", 5, ("swamp", "marsh", "mangrove"), (2, 4), (16, 60)),
    _folk(145, "tiger_man", 5, (_JUNGLE, _TAIGA), (1, 3), (-10, 60)),
    _folk(146, "elephant_man", 5, ("savanna", _JUNGLE), (2, 4), (18, 60)),
    _folk(147, "scorpion_man", 4, _DESERT, (2, 4), (14, 60)),
    _folk(148, "eagle_man", 3, ("mountain", "hills"), (2, 4), (-16, 20), AIR),
    _folk(149, "walrus_man", 3, ("tundra", "glacier"), (2, 5), (-30, 2)),
    # === Dwarf Fortress: monsters of the surface ===================================================
    _c(160, "kobold", "humanoid", BOTH, 1, _TEMP_FOREST + ("hills", "cavern1"), LAND, (2, 5), 1.0, (-6, 24)),
    _c(161, "pixie", "monster", DF, 1, _FOREST + ("grassland",), AIR, (2, 6), 2.0, align=1),
    _c(162, "satyr", "monster", DF, 3, _TEMP_FOREST + (_JUNGLE, "shrubland"), LAND, (1, 4), 1.5, align=1),
    _c(163, "unicorn", "monster", DF, 6, _FOREST + _OPEN, LAND, (1, 4), 1.5, align=1),
    _c(164, "harpy", "monster", DF, 3, _HIGH + _OPEN + _DESERT, AIR, (2, 6), 1.5, align=-1),
    _c(165, "ice_wolf", "monster", DF, 4, ("tundra", "glacier", _TAIGA), LAND, (2, 5), 1.5, align=-1),
    _c(166, "foul_blendec", "monster", DF, 4, _DESERT + ("savanna", "shrubland"), LAND, (2, 5), 1.5, align=-1),
    _c(167, "strangler", "monster", DF, 4, (_JUNGLE, "swamp", "mangrove"), LAND, (2, 4), 1.5, align=-1),
    _c(168, "grimeling", "monster", DF, 5, _WET, LAND, (1, 1), 1.5, align=-1),
    _c(169, "blizzard_man", "monster", DF, 6, ("tundra", "glacier"), LAND, (1, 3), 1.5, align=-1),
    _c(170, "nightwing", "monster", DF, 7, _ANY_LAND, AIR, (2, 5), 1.0, align=-1),
    _c(171, "ogre", "monster", BOTH, 8, _OPEN + _TEMP_FOREST + ("badlands", "mountain"), LAND, (1, 3), 1.0),
    _c(172, "troll", "monster", BOTH, 8, _HIGH + _WET + (_TAIGA, "cavern1", "cavern2"), LAND, (1, 3), 1.0),
    _c(173, "yeti", "monster", DF, 7, ("glacier", "mountain", "tundra"), LAND, (1, 2), 1.0, (-40, 0)),
    _c(174, "sasquatch", "monster", DF, 7, _TEMP_FOREST + (_TAIGA,), LAND, (1, 2), 0.8, (-10, 16)),
    _c(175, "griffon", "monster", DF, 8, _HIGH + ("badlands", "grassland"), AIR, (1, 3), 0.8),
    _c(176, "werewolf", "monster", BOTH, 7, _TEMP_FOREST + (_TAIGA, "hills", "grassland"), LAND, (1, 2), 1.0),
    _c(177, "minotaur", "monster", DF, 11, _HIGH + ("badlands", "shrubland"), LAND, (1, 1), 0.6),
    _c(178, "giant", "monster", DF, 12, _HIGH + _OPEN + (_TAIGA,), LAND, (1, 1), 0.6),
    _c(179, "cyclops", "monster", DF, 13, _HIGH + ("badlands", "shrubland"), LAND, (1, 1), 0.5),
    _c(180, "ettin", "monster", DF, 13, _HIGH + _OPEN + _TEMP_FOREST, LAND, (1, 1), 0.5),
    _c(181, "roc", "monster", DF, 16, ("mountain", "hills", "badlands", "desert_rock"), AIR, (1, 1), 0.4),
    _c(182, "hydra", "monster", DF, 18, _WET + (_JUNGLE, "badlands"), LAND, (1, 1), 0.3),
    _c(183, "dragon", "dragon", DF, 18, _HIGH + _DESERT + _FOREST, LAND, (1, 1), 0.3),
    _c(184, "bronze_colossus", "construct", DF, 20, _HIGH + _DESERT + _OPEN, LAND, (1, 1), 0.2),
    _c(185, "merperson", "humanoid", DF, 2, ("ocean",), WATER, (2, 6), 1.0),
    _c(186, "sea_serpent", "monster", DF, 12, ("ocean", "lake"), WATER, (1, 1), 0.4),
    _c(187, "sea_monster", "monster", DF, 14, ("ocean",), WATER, (1, 1), 0.3),
    # === Dwarf Fortress: the caverns ===============================================================
    _c(200, "large_rat", "animal", DF, 1, _CAV12, LAND, (2, 6), 3.0, benign=True),
    _c(201, "cap_hopper", "animal", DF, 1, _CAV12, LAND, (2, 6), 2.0, benign=True),
    _c(202, "plump_helmet_man", "humanoid", DF, 1, _CAV12, LAND, (2, 5), 1.5, benign=True),
    _c(203, "giant_rat", "animal", DF, 2, _CAV12, LAND, (2, 5), 2.0),
    _c(204, "crundle", "monster", DF, 2, _CAV12, LAND, (3, 8), 2.5),
    _c(205, "troglodyte", "humanoid", DF, 2, _CAV12, LAND, (2, 6), 2.0),
    _c(206, "gorlak", "humanoid", DF, 2, _CAVES, LAND, (1, 3), 1.0, benign=True),
    _c(207, "naked_mole_dog", "animal", DF, 2, _CAV12, LAND, (2, 5), 1.5),
    _c(208, "elk_bird", "animal", DF, 2, _CAV12, LAND, (2, 5), 1.5, benign=True),
    _c(209, "hungry_head", "monster", DF, 2, _CAV12, AIR, (2, 5), 1.0),
    _c(210, "amphibian_man", "humanoid", DF, 2, _CAVES, LAND, (2, 5), 1.0),
    _c(211, "rodent_man", "humanoid", DF, 2, _CAV12, LAND, (2, 5), 1.0),
    _c(212, "giant_olm", "animal", DF, 3, _CAV12, LAND, (1, 2), 1.5),
    _c(213, "giant_mole", "animal", DF, 3, _CAV12, LAND, (1, 2), 1.5),
    _c(214, "serpent_man", "humanoid", DF, 3, _CAVES, LAND, (2, 5), 1.0),
    _c(215, "reacher", "monster", DF, 3, _CAV12, LAND, (1, 3), 1.0),
    _c(216, "pond_grabber", "monster", DF, 3, _CAVES, LAND, (1, 2), 1.0),
    _c(217, "cave_floater", "monster", DF, 3, ("cavern2",), AIR, (1, 3), 1.0),
    _c(218, "molemarian", "monster", DF, 4, _CAV23, LAND, (2, 4), 1.5),
    _c(219, "manera", "monster", DF, 3, _CAV23, LAND, (1, 3), 1.0),
    _c(220, "draltha", "monster", DF, 5, _CAV12, LAND, (1, 3), 1.5),
    _c(221, "green_devourer", "monster", DF, 5, ("cavern2",), LAND, (1, 2), 1.0),
    _c(222, "cave_crocodile", "animal", DF, 6, _CAVES, LAND, (1, 2), 1.5),
    _c(223, "blind_cave_bear", "animal", DF, 6, ("cavern2",), LAND, (1, 1), 1.0),
    _c(224, "jabberer", "monster", DF, 6, _CAV23, LAND, (1, 3), 1.5),
    _c(225, "rutherer", "monster", DF, 6, _CAV23, LAND, (1, 3), 1.5),
    _c(226, "voracious_cave_crawler", "monster", DF, 7, _CAV23, LAND, (1, 2), 1.5),
    _c(227, "creeping_eye", "monster", DF, 4, ("cavern3",), LAND, (1, 2), 1.0),
    _c(228, "flesh_ball", "monster", DF, 2, ("cavern3",), LAND, (1, 3), 1.0),
    _c(229, "blood_man", "monster", DF, 6, ("cavern3",), LAND, (1, 2), 1.0),
    _c(230, "fire_imp", "monster", DF, 5, ("cavern3",), LAND, (1, 3), 1.5),
    _c(231, "magma_crab", "monster", DF, 6, ("cavern3",), LAND, (1, 3), 1.5),
    _c(232, "gabbro_man", "construct", DF, 7, ("cavern3",), LAND, (1, 1), 1.0),
    _c(233, "amethyst_man", "construct", DF, 7, _CAV23, LAND, (1, 1), 0.8),
    _c(234, "iron_man", "construct", DF, 8, ("cavern3",), LAND, (1, 1), 0.8),
    _c(235, "fire_man", "elemental", DF, 8, ("cavern3",), LAND, (1, 2), 1.0),
    _c(236, "magma_man", "elemental", DF, 9, ("cavern3",), LAND, (1, 1), 1.0),
    _c(237, "giant_cave_spider", "monster", DF, 9, _CAVES, LAND, (1, 1), 1.0),
    _c(238, "blind_cave_ogre", "monster", DF, 9, _CAV23, LAND, (1, 2), 1.0),
    _c(239, "cave_dragon", "dragon", DF, 14, _CAV23, LAND, (1, 1), 0.5),
    _c(240, "forgotten_beast", "monster", DF, 18, _CAVES, LAND, (1, 1), 0.3),
    # === Dwarf Fortress: the undead of evil lands ==================================================
    _c(250, "zombie", "undead", BOTH, 3, _ANY_LAND + _CAV12, LAND, (2, 6), 2.0, align=-1),
    _c(251, "skeleton", "undead", DF, 3, _ANY_LAND + _CAVES, LAND, (2, 6), 2.0, align=-1),
    _c(252, "ghoul", "undead", DF, 5, _ANY_LAND + _CAVES, LAND, (1, 4), 1.5, align=-1),
    _c(253, "bogeyman", "undead", DF, 6, _ANY_LAND, LAND, (2, 5), 1.0, align=-1),

    # === Wizardry 1: Proving Grounds of the Mad Overlord ============================================
    _c(300, "bubbly_slime", "slime", WIZ1, 1, _WET + _CAV12, LAND, (2, 5), 1.5),
    _c(301, "bushwacker", "outlaw", WIZ1, 1, _TEMP_FOREST + _OPEN, LAND, (2, 4), 0.8),
    _c(302, "orc", "humanoid", WIZ1, 2, _HIGH + _TEMP_FOREST + ("badlands", "cavern1"), LAND, (2, 6), 1.5),
    _c(303, "undead_kobold", "undead", WIZ1, 2, _TEMP_FOREST + ("hills",) + _CAV12, LAND, (2, 6), 2.0, align=-1),
    _c(304, "creeping_crud", "slime", WIZ1, 2, _CAVES + ("swamp",), LAND, (2, 5), 1.5),
    _c(305, "creeping_coin", "monster", WIZ1, 2, _CAVES, LAND, (3, 8), 1.0, flux=20),
    _c(306, "rogue", "outlaw", WIZ1, 2, _TEMP_FOREST + _OPEN + ("badlands",), LAND, (2, 5), 1.0),
    _c(307, "gas_cloud", "monster", WIZ1, 3, _CAVES + ("swamp", "marsh"), AIR, (1, 4), 1.5),
    _c(308, "vorpal_bunny", "monster", WIZ1, 3, _TEMP_FOREST + _OPEN, LAND, (2, 6), 2.0),
    _c(309, "huge_spider", "monster", WIZ1, 3, _FOREST + _CAV12, LAND, (2, 5), 2.0),
    _c(310, "attack_dog", "animal", WIZ1, 3, _OPEN + _TEMP_FOREST, LAND, (2, 5), 1.5),
    _c(311, "rotting_corpse", "undead", WIZ1, 4, _ANY_LAND + _CAV12, LAND, (2, 5), 2.0, align=-1),
    _c(312, "wererat", "monster", WIZ1, 4, _WET + _TEMP_FOREST + _CAV12, LAND, (2, 5), 1.5),
    _c(313, "shade", "undead", WIZ1, 4, _ANY_LAND + _CAVES, AIR, (1, 4), 1.5, align=-1),
    _c(314, "highwayman", "outlaw", WIZ1, 4, _OPEN + _TEMP_FOREST + ("badlands",), LAND, (2, 5), 1.0),
    _c(315, "boring_beetle", "monster", WIZ1, 4, _FOREST + _CAVES, LAND, (2, 5), 2.0),
    _c(316, "dragon_fly", "monster", WIZ1, 4, _WET + (_JUNGLE, "grassland"), AIR, (2, 5), 2.0),
    _c(317, "giant_spider", "monster", WIZ1, 5, _FOREST + _CAVES, LAND, (1, 4), 1.5),
    _c(318, "medusalizard", "monster", WIZ1, 5, _DESERT + ("shrubland", "savanna"), LAND, (1, 3), 2.0),
    _c(319, "grave_mist", "undead", WIZ1, 5, _ANY_LAND + _CAVES, AIR, (1, 4), 1.5, align=-1),
    _c(320, "killer_wolf", "animal", WIZ1, 5, _TEMP_FOREST + (_TAIGA, "tundra", "hills", "grassland"), LAND, (3, 6), 2.0),
    _c(321, "gaze_hound", "monster", WIZ1, 6, _OPEN + _DESERT + _CAV12, LAND, (1, 4), 1.5),
    _c(322, "spirit", "undead", WIZ1, 6, _ANY_LAND + _CAVES, AIR, (1, 3), 1.5, align=-1),
    _c(323, "murphys_ghost", "undead", WIZ1, 6, _ANY_LAND + _CAVES, AIR, (1, 1), 0.6, flux=30),
    _c(324, "dragon_puppy", "dragon", WIZ1, 7, _HIGH + _DESERT + _CAV12, LAND, (1, 3), 1.5),
    _c(325, "were_bear", "monster", WIZ1, 8, _TEMP_FOREST + (_TAIGA, "mountain"), LAND, (1, 2), 1.5),
    _c(326, "gargoyle", "monster", WIZ1, 8, _HIGH + ("badlands",) + _CAVES, AIR, (1, 4), 1.5),
    _c(327, "nightstalker", "undead", WIZ1, 8, _ANY_LAND + _CAVES, LAND, (1, 3), 1.5, align=-1),
    _c(328, "weretiger", "monster", WIZ1, 9, (_JUNGLE, _TAIGA, "swamp", "savanna"), LAND, (1, 2), 1.5),
    _c(329, "wyvern", "dragon", WIZ1, 9, _HIGH + ("badlands", "desert_rock"), AIR, (1, 3), 1.5),
    _c(330, "bleeb", "monster", WIZ1, 9, _WET + _OPEN + _CAV23, LAND, (2, 5), 1.5),
    _c(331, "ogre_lord", "monster", WIZ1, 10, _OPEN + ("badlands", "mountain", "cavern2"), LAND, (1, 2), 1.0),
    _c(332, "gorgon", "monster", WIZ1, 10, _OPEN + _DESERT, LAND, (1, 2), 1.2),
    _c(333, "chimera", "monster", WIZ1, 10, _HIGH + _DESERT + _FOREST + ("savanna",), LAND, (1, 2), 1.2),
    _c(334, "lifestealer", "undead", WIZ1, 11, _ANY_LAND + _CAVES, AIR, (1, 2), 1.2, align=-1),
    _c(335, "vampire", "undead", WIZ1, 12, _ANY_LAND + _CAVES, LAND, (1, 2), 1.0, align=-1),
    _c(336, "gas_dragon", "dragon", WIZ1, 12, _WET + _CAV23 + ("badlands",), LAND, (1, 2), 1.0),
    _c(337, "will_o_wisp", "elemental", WIZ1, 12, _WET + _CAVES, AIR, (1, 4), 1.2, flux=25),
    _c(338, "fire_giant", "monster", WIZ1, 13, ("mountain", "badlands", "desert_rock", "cavern3"), LAND, (1, 2), 1.0),
    _c(339, "frost_giant", "monster", WIZ1, 13, ("glacier", "tundra", "mountain", _TAIGA), LAND, (1, 2), 1.0, (-60, 2)),
    _c(340, "lesser_demon", "demon", WIZ1, 13, _ANY_LAND + _CAVES, LAND, (1, 3), 1.0, flux=40),
    _c(341, "earth_giant", "monster", WIZ1, 14, _HIGH + _FOREST + ("badlands", "cavern2"), LAND, (1, 2), 1.0),
    _c(342, "poison_giant", "monster", WIZ1, 15, _WET + (_JUNGLE, "cavern3"), LAND, (1, 2), 1.0),
    _c(343, "dragon_zombie", "undead", WIZ1, 15, _ANY_LAND + _CAV23, LAND, (1, 1), 0.8, align=-1),
    _c(344, "fire_dragon", "dragon", WIZ1, 16, _HIGH + _DESERT + ("cavern3",), LAND, (1, 1), 0.8),
    _c(345, "vampire_lord", "undead", WIZ1, 16, _ANY_LAND + _CAVES, LAND, (1, 1), 0.6, align=-1),
    _c(346, "flack", "monster", WIZ1, 17, _ANY_LAND + _CAV23, LAND, (1, 1), 0.6, flux=35),
    _c(347, "greater_demon", "demon", WIZ1, 17, _ANY_LAND + _CAVES, LAND, (1, 2), 0.6, flux=50),
    _c(348, "maelific", "undead", WIZ1, 18, _ANY_LAND + _CAV23, AIR, (1, 1), 0.5, align=-1),
    # === Wizardry 6 to 8 =============================================================================
    _c(360, "noxious_slime", "slime", WIZ8, 2, _WET + _CAVES, LAND, (2, 5), 1.5),
    _c(361, "giant_roach", "monster", WIZ8, 2, _WET + _CAV12 + (_JUNGLE,), LAND, (2, 6), 1.5),
    _c(362, "picus", "monster", WIZ8, 3, _FOREST, AIR, (2, 5), 2.0),
    _c(363, "seeker", "monster", WIZ8, 3, _OPEN + _DESERT + ("cavern1",), LAND, (2, 5), 2.0),
    _c(364, "hogar", "monster", WIZ8, 5, _TEMP_FOREST + ("hills", "mountain", "swamp"), LAND, (1, 3), 1.5),
    _c(365, "depth_dweller", "monster", WIZ8, 5, _WET + ("river", "lake", "ocean"), WATER, (2, 4), 2.0),
    _c(366, "apus", "monster", WIZ8, 6, _DESERT + _OPEN + _CAV12, LAND, (2, 4), 1.5),
    _c(367, "rynjin", "humanoid", WIZ8, 6, ("ocean", "lake", "river"), WATER, (2, 5), 2.0),
    _c(368, "swallower", "monster", WIZ8, 7, _WET + _CAV23, LAND, (1, 2), 1.2),
    _c(369, "defender", "construct", WIZ6, 7, _ANY_LAND + _CAVES, LAND, (1, 3), 1.0, flux=45),
    _c(370, "savant_guard", "construct", WIZ7, 8, _ANY_LAND, LAND, (2, 4), 1.0, flux=50),
    _c(371, "psi_shark", "monster", WIZ8, 8, ("ocean", "lake"), WATER, (1, 3), 1.5, flux=20),
    _c(372, "dark_crusader", "undead", WIZ6, 9, _ANY_LAND + _CAV12, LAND, (1, 3), 1.2, align=-1),
    _c(373, "fire_elemental", "elemental", WIZ8, 9, _DESERT + ("mountain", "cavern3"), LAND, (1, 2), 1.2, flux=35),
    _c(374, "golem", "construct", WIZ8, 10, _ANY_LAND + _CAVES, LAND, (1, 2), 1.0, flux=45),
    _c(375, "savant_trooper", "construct", WIZ7, 10, _ANY_LAND, LAND, (2, 4), 1.0, flux=55),
    _c(376, "savant_henchman", "construct", WIZ8, 11, _ANY_LAND + _CAV12, LAND, (1, 3), 1.0, flux=55),
    _c(377, "lesser_devil", "demon", WIZ6, 12, _ANY_LAND + _CAVES, LAND, (1, 3), 1.0, flux=40),
    _c(378, "juggernaut", "construct", WIZ8, 13, _ANY_LAND, LAND, (1, 1), 0.8, flux=60),
    _c(379, "lava_lord", "elemental", WIZ8, 14, ("cavern3", "badlands"), LAND, (1, 1), 1.0),
    _c(380, "death_lord", "undead", WIZ8, 16, _ANY_LAND + _CAVES, LAND, (1, 1), 0.6, align=-1),
    # === Dungeon dwellers: not from the old games, and with no habitat, so they live in no wilderness ====
    # hives
    _deep(400, "hive_drone", "insect", 1, (3, 6), size="small"),
    _deep(401, "hive_soldier", "insect", 6, (2, 5)),
    _deep(402, "acid_beetle", "insect", 8, (1, 4), size="medium"),
    _deep(403, "mantis_stalker", "insect", 10, (1, 2)),
    _deep(404, "hive_guardian", "insect", 11, (2, 4)),
    _deep(405, "phase_spider", "insect", 13, (1, 3)),
    _deep(406, "hive_champion", "insect", 14, (1, 3)),
    _deep(407, "emperor_scorpion", "insect", 16, (1, 2)),
    _deep(408, "dread_widow", "insect", 18, (1, 2)),
    _deep(409, "hive_tyrant", "insect", 20),
    # crypts
    _deep(415, "bone_rat", "undead", 1, (3, 6), size="small"),
    _deep(416, "tomb_mummy", "undead", 10, (1, 4)),
    _deep(417, "crypt_wraith", "undead", 14, (1, 3), AIR),
    _deep(418, "ancient_lich", "undead", 20),
    # goblins and trolls
    _deep(425, "goblin", "humanoid", 1, (3, 6), size="small"),
    _deep(426, "hobgoblin", "humanoid", 3, (2, 5)),
    _deep(427, "goblin_wolf_rider", "humanoid", 4, (2, 4)),
    _deep(428, "bugbear", "humanoid", 5, (2, 4)),
    _deep(429, "hobgoblin_captain", "humanoid", 6, (1, 3)),
    _deep(430, "cave_troll", "monster", 7, (1, 3)),
    _deep(431, "war_troll", "monster", 12, (1, 3)),
    _deep(432, "stone_troll", "monster", 15, (1, 2), element="stone"),
    _deep(433, "troll_berserker", "monster", 17, (1, 3), habitats=_FOREST + _OPEN + ("tundra", "glacier")),
    _deep(434, "goblin_warlord", "humanoid", 18, (1, 2)),
    _deep(435, "troll_king", "monster", 20),
    # kobolds and dragons
    _deep(440, "kobold_trapper", "humanoid", 3, (2, 5)),
    _deep(441, "drake_hatchling", "dragon", 4, (2, 4), size="small"),
    _deep(442, "kobold_dragonguard", "humanoid", 5, (2, 5), size="small"),
    _deep(443, "draconian", "humanoid", 8, (2, 4)),
    _deep(444, "draconian_champion", "humanoid", 11, (1, 3)),
    _deep(445, "draconian_overlord", "humanoid", 17, (1, 2)),
    _deep(446, "elder_wyrm", "dragon", 20),
    # magma
    _deep(450, "ember_beetle", "insect", 1, (2, 6), element="fire", size="small"),
    _deep(451, "magma_lizard", "monster", 2, (2, 5), element="fire"),
    _deep(452, "fire_salamander", "monster", 4, (2, 4), element="fire"),
    _deep(453, "magma_basilisk", "monster", 7, (1, 3), element="fire"),
    _deep(454, "hell_hound", "monster", 10, (2, 4), element="fire"),
    _deep(455, "magma_elemental", "elemental", 12, (1, 3), element="fire"),
    _deep(456, "phoenix", "elemental", 18, (1, 1), AIR, element="fire"),
    _deep(457, "magma_colossus", "elemental", 20, element="fire"),
    # frost
    _deep(460, "frost_mite", "insect", 1, (3, 6), element="frost", size="small"),
    _deep(461, "ice_lizard", "monster", 2, (2, 5), element="frost"),
    _deep(462, "frost_sprite", "elemental", 3, (2, 5), AIR, element="frost"),
    _deep(463, "ice_basilisk", "monster", 8, (1, 3), element="frost"),
    _deep(464, "frost_elemental", "elemental", 10, (1, 3), element="frost", habitats=("glacier", "tundra")),
    _deep(465, "ice_golem", "construct", 12, (1, 2), element="frost"),
    _deep(466, "frost_wraith", "undead", 15, (1, 3), AIR, element="frost"),
    _deep(467, "frost_wyrm", "dragon", 17, element="frost", habitats=("glacier", "tundra", "mountain", _TAIGA)),
    _deep(468, "glacier_colossus", "elemental", 20, element="frost", habitats=("glacier", "tundra")),
    # stone
    _deep(470, "pebble_crawler", "insect", 1, (3, 6), element="stone", size="small"),
    _deep(471, "stone_lizard", "monster", 2, (2, 5), element="stone"),
    _deep(472, "clay_man", "construct", 4, (2, 4), element="stone"),
    _deep(473, "stone_basilisk", "monster", 9, (1, 3), element="stone"),
    _deep(474, "earth_elemental", "elemental", 12, (1, 3), element="stone"),
    _deep(475, "crystal_golem", "construct", 16, (1, 2), element="stone"),
    _deep(476, "stone_colossus", "elemental", 19, element="stone"),
    # storm
    _deep(480, "spark_wisp", "elemental", 1, (2, 6), AIR, element="storm", size="tiny"),
    _deep(481, "thunder_bat", "animal", 3, (2, 6), AIR, element="storm"),
    _deep(482, "storm_hawk", "monster", 5, (2, 4), AIR, element="storm"),
    _deep(483, "storm_harpy", "monster", 7, (2, 5), AIR, element="storm"),
    _deep(484, "lightning_lizard", "monster", 8, (1, 3), element="storm"),
    _deep(485, "wind_elemental", "elemental", 10, (1, 3), AIR, element="storm"),
    _deep(486, "thunder_basilisk", "monster", 12, (1, 2), element="storm"),
    _deep(487, "storm_elemental", "elemental", 14, (1, 3), AIR, element="storm"),
    _deep(488, "storm_giant", "monster", 15, (1, 2), element="storm", habitats=_HIGH + _OPEN + ("tundra",)),
    _deep(489, "storm_dragon", "dragon", 18, (1, 1), AIR, element="storm"),
    _deep(490, "tempest_lord", "elemental", 20, (1, 1), AIR, element="storm"),
    # machines of the precursors
    _deep(500, "clockwork_beetle", "construct", 1, (2, 5), size="small"),
    _deep(501, "brass_hound", "construct", 5, (2, 4)),
    _deep(502, "brass_sentinel", "construct", 15, (1, 3)),
    _deep(503, "war_engine", "construct", 18, (1, 2)),
    # rifts
    _deep(510, "hell_leech", "monster", 1, (2, 6)),
    _deep(511, "ash_fiend", "demon", 3, (2, 5)),
    _deep(512, "horned_fiend", "demon", 8, (1, 4)),
    _deep(513, "pit_fiend", "demon", 15, (1, 2)),
    _deep(514, "demon_prince", "demon", 20),
    # outlaws
    _deep(520, "cutthroat", "outlaw", 5, (2, 5)),
    _deep(521, "renegade_soldier", "outlaw", 7, (2, 5)),
    _deep(522, "master_thief", "outlaw", 9, (1, 3)),
    _deep(523, "blackguard", "outlaw", 11, (2, 4)),
    _deep(524, "assassin_adept", "outlaw", 13, (1, 3)),
    _deep(525, "fallen_knight", "outlaw", 15, (1, 3)),
    _deep(526, "outlaw_marshal", "outlaw", 17, (1, 2)),
    _deep(527, "bandit_lord", "outlaw", 19, (1, 2)),
]

for _el, _keys in _ELEMENTS.items():
    FAUNA = [replace(c, element=_el) if c.key in _keys else c for c in FAUNA]

BY_KEY: dict[str, Creature] = {c.key: c for c in FAUNA}
BY_ID: dict[int, Creature] = {c.id: c for c in FAUNA}
assert len(BY_KEY) == len(FAUNA) == len(BY_ID)
assert all(1 <= c.level <= MAX_LEVEL and c.group[0] <= c.group[1] for c in FAUNA)


def eligible(c: Creature, flux: float, alignment: int, savagery: float = 100.0) -> bool:
    return (flux >= c.min_flux and savagery >= c.min_savagery
            and (c.alignment is None or c.alignment == alignment))


def level_weight(c: Creature, level: float) -> float:
    """How well a creature fits a place of the given level (0 = it does not live there).

    Nothing stronger than one level above the place appears. Below that, the
    closer a creature's level is to the level of the place, the more common it is.
    """
    d = c.level - level
    if d > 1.0:
        return 0.0
    if d > 0.0:
        return 1.0 - 0.6 * d
    return float(2.718281828 ** (-(d / 3.0) ** 2)) + 1e-9


def wildlife_share(level: float) -> float:
    """Share of ordinary wildlife among the creatures of a place.

    A level 1 place is nearly all wildlife. The share falls as the level rises
    but never reaches zero, so that a deadly forest still has deer in it.
    """
    return min(0.9, max(0.15, 0.9 - 0.11 * (level - 1.0)))
