"""Material registry: rocks, soils, ores, gems and arcane minerals.

Layer stones and ore/host rules are modelled on Dwarf Fortress' geology
(sedimentary / igneous extrusive / igneous intrusive / metamorphic layers,
minerals bound to host rocks as veins or clusters). The arcane minerals are
original inventions for this world. Numeric ids are assigned explicitly so
that saved chunks stay valid when the table grows.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# material classes
AIR, FLUID, SOIL, SEDIMENTARY, EXTRUSIVE, INTRUSIVE, METAMORPHIC, ORE, GEM, MINERAL, ARCANE, SPECIAL = (
    "air", "fluid", "soil", "sedimentary", "igneous_extrusive", "igneous_intrusive",
    "metamorphic", "ore", "gem", "mineral", "arcane", "special")
LAYER_CLASSES = (SEDIMENTARY, EXTRUSIVE, INTRUSIVE, METAMORPHIC)

# deposit forms
VEIN, CLUSTER, CLUSTER_SMALL, SPIRE = "vein", "cluster", "cluster_small", "spire"
LENS, PLACER = "lens", "placer"      # at the surface: a sheet draped over the ground / gravel in a river bed
UNDERGROUND_FORMS = (VEIN, CLUSTER, CLUSTER_SMALL)


@dataclass(frozen=True)
class Occurrence:
    host: str            # a material class, "igneous_all", "all_stone" or a specific rock key
    form: str
    weight: float


@dataclass(frozen=True)
class Material:
    id: int
    key: str
    cls: str
    value: int = 1                       # relative worth
    yields: tuple[str, ...] = ()         # metals / products when processed
    occurrences: tuple[Occurrence, ...] = ()
    min_flux: int = 0                    # arcane flux (0-100) required at the site
    alignment: int | None = None         # -1 evil only, +1 good only, None anywhere
    tags: tuple[str, ...] = ()
    abundance: float = 0.0               # intended share among all underground deposits (relative units)
    depth: tuple[float, float] = (0.0, 1.0)   # preferred normalised depth in the rock column
    affinity: str = ""                   # "volcanic" | "orogenic" | "tectonic": setting that enriches it


def _occ(*triples) -> tuple[Occurrence, ...]:
    return tuple(Occurrence(*t) for t in triples)


_M = Material
MATERIALS: list[Material] = [
    _M(0, "air", AIR, 0), _M(1, "water", FLUID, 0), _M(2, "ice", FLUID, 0), _M(3, "magma", FLUID, 0),
    _M(4, "semi_molten_rock", SPECIAL, 0),
    # soils
    _M(10, "loam", SOIL), _M(11, "sand", SOIL), _M(12, "clay", SOIL, 2, ("pottery",), _occ((SOIL, LENS, 6))), _M(13, "silt", SOIL),
    _M(14, "peat", SOIL, 2, ("fuel",), _occ((SOIL, LENS, 5))),
    _M(15, "gravel", SOIL), _M(16, "frozen_soil", SOIL), _M(17, "pelagic_ooze", SOIL), _M(18, "volcanic_ash", SOIL),
    # sedimentary layers
    _M(30, "sandstone", SEDIMENTARY), _M(31, "siltstone", SEDIMENTARY), _M(32, "mudstone", SEDIMENTARY),
    _M(33, "shale", SEDIMENTARY), _M(34, "claystone", SEDIMENTARY), _M(35, "limestone", SEDIMENTARY, 2, tags=("flux",)),
    _M(36, "dolomite", SEDIMENTARY, 2, tags=("flux",)), _M(37, "conglomerate", SEDIMENTARY),
    _M(38, "chalk", SEDIMENTARY, 2, tags=("flux",)), _M(39, "chert", SEDIMENTARY),
    _M(40, "rock_salt", SEDIMENTARY, 2, ("salt",), _occ((SOIL, LENS, 5))),
    # igneous extrusive layers
    _M(50, "basalt", EXTRUSIVE), _M(51, "andesite", EXTRUSIVE), _M(52, "rhyolite", EXTRUSIVE),
    _M(53, "dacite", EXTRUSIVE), _M(54, "obsidian", EXTRUSIVE, 3, (), _occ((SOIL, LENS, 3))),
    # metamorphic layers
    _M(60, "slate", METAMORPHIC), _M(61, "phyllite", METAMORPHIC), _M(62, "schist", METAMORPHIC),
    _M(63, "gneiss", METAMORPHIC), _M(64, "quartzite", METAMORPHIC), _M(65, "marble", METAMORPHIC, 2, tags=("flux",)),
    # igneous intrusive layers
    _M(70, "granite", INTRUSIVE), _M(71, "diorite", INTRUSIVE), _M(72, "gabbro", INTRUSIVE),
    # ores: abundance = intended share among all deposits (relative units), depth = preferred part of the
    # rock column (0 = top of rock, 1 = magma sea), affinity = tectonic setting that concentrates the mineral
    _M(100, "hematite", ORE, 8, ("iron",), _occ((SEDIMENTARY, VEIN, 10), (EXTRUSIVE, VEIN, 7)), abundance=6),
    _M(101, "limonite", ORE, 8, ("iron",), _occ((SEDIMENTARY, VEIN, 8), (SOIL, LENS, 5)), abundance=4, depth=(0, 0.3)),
    _M(102, "magnetite", ORE, 8, ("iron",), _occ((SEDIMENTARY, CLUSTER, 5)), abundance=2.5),
    _M(103, "native_copper", ORE, 6, ("copper",), _occ(("igneous_all", VEIN, 6)), abundance=5, affinity="volcanic"),
    _M(104, "malachite", ORE, 6, ("copper",), _occ(("limestone", VEIN, 8), ("marble", VEIN, 8)), abundance=2.5, depth=(0, 0.45)),
    _M(105, "tetrahedrite", ORE, 7, ("copper", "silver"), _occ(("all_stone", VEIN, 4)), abundance=4, affinity="orogenic"),
    _M(106, "cassiterite", ORE, 9, ("tin",), _occ(("granite", VEIN, 6), (SOIL, PLACER, 4)), abundance=2.5, depth=(0.3, 1)),
    _M(107, "galena", ORE, 7, ("lead", "silver"), _occ(("igneous_all", VEIN, 3), (METAMORPHIC, VEIN, 4), ("limestone", VEIN, 4)),
       abundance=3, affinity="orogenic"),
    _M(108, "sphalerite", ORE, 6, ("zinc",), _occ((METAMORPHIC, VEIN, 5), ("dolomite", VEIN, 6)), abundance=3, affinity="orogenic"),
    _M(109, "garnierite", ORE, 7, ("nickel",), _occ(("gabbro", VEIN, 6)), abundance=1.2, depth=(0.25, 0.8)),
    _M(110, "native_gold", ORE, 40, ("gold",), _occ(("igneous_all", VEIN, 1.5), (SOIL, PLACER, 3)), abundance=0.8, affinity="tectonic"),
    _M(111, "native_silver", ORE, 20, ("silver",), _occ(("granite", VEIN, 3), ("gneiss", VEIN, 3)), abundance=1.5, affinity="orogenic"),
    _M(112, "bismuthinite", ORE, 6, ("bismuth",), _occ(("granite", VEIN, 2.5)), abundance=1.2),
    _M(113, "native_platinum", ORE, 60, ("platinum",), _occ(("gabbro", CLUSTER_SMALL, 1), (SOIL, PLACER, 1)), abundance=0.25, depth=(0.5, 1)),
    _M(114, "bauxite", ORE, 5, ("aluminium",), _occ((SEDIMENTARY, CLUSTER, 3), (SOIL, LENS, 3)), abundance=2, depth=(0, 0.25)),
    # fuels and industrial minerals
    _M(130, "lignite", MINERAL, 3, ("coke",), _occ((SEDIMENTARY, VEIN, 5)), abundance=4, depth=(0, 0.2)),
    _M(131, "bituminous_coal", MINERAL, 4, ("coke",), _occ((SEDIMENTARY, VEIN, 5)), abundance=4, depth=(0.08, 0.5)),
    _M(132, "gypsum", MINERAL, 2, ("plaster",), _occ((SEDIMENTARY, CLUSTER, 4)), abundance=2.5, depth=(0, 0.3)),
    _M(133, "saltpeter", MINERAL, 3, (), _occ((SEDIMENTARY, CLUSTER_SMALL, 2), (SOIL, LENS, 2)), abundance=1.5, depth=(0, 0.3)),
    _M(134, "brimstone", MINERAL, 3, ("sulfur",), _occ((EXTRUSIVE, CLUSTER, 4), (SOIL, LENS, 4)), abundance=1.5, affinity="volcanic"),
    _M(135, "kaolinite", MINERAL, 3, ("porcelain",), _occ((SEDIMENTARY, CLUSTER, 3), (SOIL, LENS, 3)), abundance=2, depth=(0, 0.3)),
    # gems
    _M(150, "rock_crystal", GEM, 10, (), _occ(("all_stone", CLUSTER_SMALL, 3), (SOIL, PLACER, 2)), abundance=2.5),
    _M(151, "amethyst", GEM, 20, (), _occ(("igneous_all", CLUSTER_SMALL, 2.5)), abundance=1.5, affinity="volcanic"),
    _M(152, "opal", GEM, 30, (), _occ((SEDIMENTARY, CLUSTER_SMALL, 1.5), (EXTRUSIVE, CLUSTER_SMALL, 2)), abundance=1, depth=(0, 0.4)),
    _M(153, "garnet", GEM, 20, (), _occ((METAMORPHIC, CLUSTER_SMALL, 3), (SOIL, PLACER, 2)), abundance=1.5),
    _M(154, "jade", GEM, 30, (), _occ((METAMORPHIC, CLUSTER_SMALL, 1.5)), abundance=0.8, affinity="orogenic"),
    _M(155, "topaz", GEM, 40, (), _occ((INTRUSIVE, CLUSTER_SMALL, 2)), abundance=0.7, depth=(0.3, 1)),
    _M(156, "emerald", GEM, 50, (), _occ((METAMORPHIC, CLUSTER_SMALL, 1)), abundance=0.35, depth=(0.3, 1), affinity="orogenic"),
    _M(157, "ruby", GEM, 60, (), _occ((METAMORPHIC, CLUSTER_SMALL, 1)), abundance=0.3, depth=(0.3, 1), affinity="orogenic"),
    _M(158, "sapphire", GEM, 60, (), _occ((METAMORPHIC, CLUSTER_SMALL, 1), (SOIL, PLACER, 0.5)), abundance=0.3, depth=(0.3, 1)),
    _M(159, "diamond", GEM, 100, (), _occ(("gabbro", CLUSTER_SMALL, 0.8)), abundance=0.15, depth=(0.6, 1)),
    # arcane minerals (original to this world; tied to ley-line flux and alignment)
    _M(200, "aether_crystal", ARCANE, 80, ("aether",), _occ(("all_stone", CLUSTER_SMALL, 6)), min_flux=55,
       tags=("power_source",), abundance=0.4),
    _M(201, "mana_salt", ARCANE, 30, ("mana",), _occ((SEDIMENTARY, CLUSTER, 6)), min_flux=40, tags=("reagent",), abundance=0.5),
    _M(202, "star_iron", ARCANE, 120, ("star_metal",), _occ((INTRUSIVE, VEIN, 4)), min_flux=60, tags=("magitech_alloy",),
       abundance=0.2, depth=(0.4, 1)),
    _M(203, "void_glass", ARCANE, 90, ("void_essence",), _occ((EXTRUSIVE, CLUSTER_SMALL, 6), (METAMORPHIC, CLUSTER_SMALL, 3)),
       min_flux=35, alignment=-1, tags=("cursed",), abundance=0.3),
    _M(204, "sunstone", ARCANE, 90, ("radiance",), _occ((METAMORPHIC, CLUSTER_SMALL, 5), (SEDIMENTARY, CLUSTER_SMALL, 3)),
       min_flux=35, alignment=1, tags=("blessed",), abundance=0.3),
    _M(205, "adamantine", ARCANE, 300, ("adamantine",), _occ(("deep", SPIRE, 1)), tags=("deep_spire",)),
]

BY_KEY: dict[str, Material] = {m.key: m for m in MATERIALS}
BY_ID: dict[int, Material] = {m.id: m for m in MATERIALS}
assert len(BY_KEY) == len(MATERIALS) == len(BY_ID)
MAX_ID = max(BY_ID)


def mid(key: str) -> int:
    return BY_KEY[key].id


def host_matches(host: str, rock: Material) -> bool:
    """Does an occurrence rule's host spec accept this layer rock?"""
    if host == rock.key or host == rock.cls:
        return True
    if host == "igneous_all":
        return rock.cls in (EXTRUSIVE, INTRUSIVE)
    if host == "all_stone":
        return rock.cls in LAYER_CLASSES
    return False


DEPOSIT_MATERIALS = [m for m in MATERIALS if m.abundance > 0]

# Water-bearing ground: share of open pore space that lets groundwater through (0 = aquitard).
POROSITY: dict[str, float] = {
    "gravel": 1.0, "sand": 0.9, "loam": 0.5, "volcanic_ash": 0.5, "silt": 0.3,
    "conglomerate": 0.9, "sandstone": 0.8, "chalk": 0.5, "limestone": 0.5, "dolomite": 0.4,
}

# Surface resources. A lens is a thin sheet in the soil: (mineral, where, weight). ``where`` is a biome
# category or one of "arid" (hot desert), "tropical", "volcanic", "riverside", "cold".
SURFACE_LENSES: list[tuple[str, str, float]] = [
    ("clay", "riverside", 6), ("clay", "wetland", 3), ("clay", "grassland", 1.5), ("clay", "forest", 1),
    ("peat", "tundra", 4), ("peat", "cold", 3), ("limonite", "wetland", 5),            # bog iron
    ("rock_salt", "arid", 6), ("saltpeter", "arid", 3), ("saltpeter", "desert", 1.5),
    ("brimstone", "volcanic", 6), ("obsidian", "volcanic", 4),
    ("bauxite", "tropical", 4), ("kaolinite", "tropical", 3), ("kaolinite", "hills", 1),
]
# River placers: heavy minerals washed out of the rocks upstream: (mineral, source rock or class, weight).
PLACERS: list[tuple[str, str, float]] = [
    ("native_gold", "igneous_all", 3), ("cassiterite", "granite", 4), ("native_platinum", "gabbro", 1.5),
    ("garnet", METAMORPHIC, 2), ("sapphire", METAMORPHIC, 0.5), ("rock_crystal", "all_stone", 1.5),
]

# rock pools used by the geology stage
SEDIMENTARY_CONTINENTAL = ["sandstone", "siltstone", "mudstone", "shale", "claystone", "limestone", "dolomite",
                           "conglomerate", "chalk", "chert", "rock_salt"]
SEDIMENTARY_OCEANIC = ["chalk", "claystone", "chert", "limestone", "mudstone"]
EXTRUSIVE_ROCKS = ["basalt", "andesite", "rhyolite", "dacite", "obsidian"]
METAMORPHIC_ROCKS = ["slate", "phyllite", "schist", "gneiss", "quartzite", "marble"]
INTRUSIVE_ROCKS = ["granite", "diorite", "gabbro"]
