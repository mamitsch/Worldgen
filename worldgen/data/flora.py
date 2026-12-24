"""Plant registry: surface vegetation per biome and the fungal flora of the caverns.

Surface species are ordinary trees and herbs sorted by biome and temperature.
The cavern species follow Dwarf Fortress' three cavern layers (tower-caps near
the surface, nether-caps and blood thorns in the deep). Species bound to an
alignment or to arcane flux are the magical layer of this world. Numeric ids
are fixed so that saved areas stay valid when the table grows.
"""
from __future__ import annotations

from dataclasses import dataclass

TREE, SHRUB, HERB, MOSS, FUNGUS_TREE, FUNGUS = "tree", "shrub", "herb", "moss", "fungus_tree", "fungus"
TREE_KINDS = (TREE, FUNGUS_TREE)
CAVERN_HABITATS = ("cavern1", "cavern2", "cavern3")

_FOREST = ("forest_broadleaf", "forest_conifer", "taiga", "jungle")
_OPEN = ("grassland", "savanna", "shrubland", "hills")
_WET = ("marsh", "swamp", "mangrove")
_ANY_LAND = _FOREST + _OPEN + _WET + ("tundra", "mountain", "badlands", "desert_sand", "desert_rock")


@dataclass(frozen=True)
class Species:
    id: int
    key: str
    kind: str
    habitats: tuple[str, ...]            # biome names (lower case) or "cavern1" .. "cavern3"
    weight: float = 1.0                  # relative abundance inside its habitats
    temp: tuple[float, float] = (-60.0, 60.0)   # mean annual temperature range (deg C); ignored underground
    alignment: int | None = None         # -1 evil lands only, +1 good lands only, None anywhere
    min_flux: int = 0                    # arcane flux (0-100) required at the site
    products: tuple[str, ...] = ()


_S = Species
FLORA: list[Species] = [
    # --- trees ---------------------------------------------------------------
    _S(1, "oak", TREE, ("forest_broadleaf", "hills", "shrubland"), 4, (2, 22), products=("wood", "acorns")),
    _S(2, "maple", TREE, ("forest_broadleaf", "hills"), 3, (0, 18), products=("wood", "syrup")),
    _S(3, "beech", TREE, ("forest_broadleaf",), 3, (3, 16), products=("wood", "nuts")),
    _S(4, "birch", TREE, ("forest_broadleaf", "forest_conifer", "taiga"), 2.5, (-8, 14), products=("wood", "bark")),
    _S(5, "willow", TREE, _WET + ("grassland",), 2, (0, 24), products=("wood", "withies")),
    _S(6, "alder", TREE, ("swamp", "marsh"), 2, (-2, 18), products=("wood",)),
    _S(7, "pine", TREE, ("forest_conifer", "taiga", "hills", "mountain"), 4, (-8, 20), products=("wood", "resin")),
    _S(8, "spruce", TREE, ("taiga", "forest_conifer", "mountain"), 4, (-12, 10), products=("wood",)),
    _S(9, "larch", TREE, ("taiga", "tundra", "mountain"), 2, (-16, 6), products=("wood",)),
    _S(10, "cedar", TREE, ("forest_conifer", "hills", "shrubland"), 2, (8, 24), products=("wood", "incense")),
    _S(11, "mahogany", TREE, ("jungle",), 3, (20, 60), products=("wood",)),
    _S(12, "kapok", TREE, ("jungle",), 3, (20, 60), products=("wood", "fibre")),
    _S(13, "rubber_tree", TREE, ("jungle", "swamp"), 2, (22, 60), products=("wood", "latex")),
    _S(14, "mangrove_tree", TREE, ("mangrove",), 6, (16, 60), products=("wood", "tannin")),
    _S(15, "bald_cypress", TREE, ("swamp", "mangrove"), 3, (12, 60), products=("wood",)),
    _S(16, "acacia", TREE, ("savanna", "shrubland", "badlands"), 3, (16, 60), products=("wood", "gum")),
    _S(17, "baobab", TREE, ("savanna",), 1.5, (20, 60), products=("wood", "fruit")),
    _S(18, "date_palm", TREE, ("desert_sand", "savanna", "mangrove", "jungle"), 1.5, (18, 60), products=("wood", "fruit")),
    _S(19, "olive", TREE, ("shrubland", "hills"), 2, (12, 24), products=("wood", "oil")),
    _S(20, "saguaro", TREE, ("desert_rock", "desert_sand", "badlands"), 2, (14, 60), products=("fruit",)),
    _S(21, "apple", TREE, ("forest_broadleaf", "grassland", "hills"), 1, (4, 18), products=("wood", "fruit")),
    _S(22, "feather_tree", TREE, _FOREST + _OPEN, 3, alignment=1, products=("wood", "eggs")),
    _S(23, "silverbark", TREE, _FOREST + ("hills",), 2, alignment=1, products=("wood", "radiance")),
    _S(24, "glumprong", TREE, _FOREST + _OPEN + _WET, 3, alignment=-1, products=("wood",)),
    _S(25, "gallows_oak", TREE, _FOREST + ("hills", "swamp"), 2, alignment=-1, products=("wood", "void_essence")),
    _S(26, "aetherwood", TREE, _FOREST + _OPEN, 3, min_flux=60, products=("wood", "aether")),
    _S(27, "chestnut", TREE, ("forest_broadleaf", "hills"), 2, (4, 18), products=("wood", "nuts")),
    _S(28, "ash", TREE, ("forest_broadleaf", "swamp"), 2, (2, 18), products=("wood",)),
    _S(29, "highwood", TREE, ("forest_broadleaf", "forest_conifer", "jungle"), 1, (4, 60), products=("wood",)),
    _S(30, "cacao", TREE, ("jungle",), 1.5, (22, 60), products=("wood", "fruit")),
    _S(31, "banana", TREE, ("jungle", "swamp"), 1.5, (22, 60), products=("fruit",)),
    _S(32, "ginkgo", TREE, ("forest_broadleaf",), 1, (8, 20), products=("wood", "nuts")),
    # --- shrubs and herbs ------------------------------------------------------
    _S(40, "hazel", SHRUB, ("forest_broadleaf", "hills"), 2, (2, 18), products=("nuts",)),
    _S(41, "juniper", SHRUB, ("hills", "mountain", "forest_conifer", "shrubland"), 2, (-6, 20), products=("berries",)),
    _S(42, "heather", SHRUB, ("tundra", "hills", "mountain"), 3, (-14, 12)),
    _S(43, "blueberry", SHRUB, ("taiga", "forest_conifer", "tundra"), 2, (-12, 12), products=("berries",)),
    _S(44, "sagebrush", SHRUB, ("badlands", "shrubland", "desert_rock"), 3, (4, 60)),
    _S(45, "thornbush", SHRUB, ("savanna", "shrubland", "badlands"), 3, (14, 60)),
    _S(46, "bamboo", SHRUB, ("jungle", "swamp"), 3, (18, 60), products=("cane",)),
    _S(47, "fern", HERB, _FOREST + ("swamp",), 3, (0, 60)),
    _S(48, "reed", HERB, _WET, 4, (-4, 60), products=("thatch", "paper")),
    _S(49, "cattail", HERB, ("marsh", "swamp"), 2, (-4, 30), products=("food",)),
    _S(50, "wild_wheat", HERB, ("grassland", "savanna"), 3, (4, 26), products=("grain",)),
    _S(51, "wild_flax", HERB, ("grassland", "hills"), 2, (2, 22), products=("fibre", "oil")),
    _S(52, "hemp", HERB, ("grassland", "savanna", "shrubland"), 2, (8, 30), products=("fibre",)),
    _S(53, "cotton", SHRUB, ("savanna", "shrubland"), 1.5, (18, 60), products=("fibre",)),
    _S(54, "wild_strawberry", HERB, ("grassland", "forest_broadleaf", "hills"), 2, (2, 20), products=("berries",)),
    _S(55, "prickle_berry", SHRUB, ("hills", "shrubland", "grassland", "forest_broadleaf"), 2, (0, 24), products=("berries",)),
    _S(56, "lichen", MOSS, ("tundra", "mountain", "glacier", "taiga", "badlands", "desert_rock"), 4),
    _S(57, "edelweiss", HERB, ("mountain",), 1, (-10, 8), products=("medicine",)),
    _S(58, "prickly_pear", SHRUB, ("desert_rock", "desert_sand", "badlands"), 2, (12, 60), products=("fruit",)),
    _S(59, "aloe", HERB, ("desert_sand", "desert_rock", "savanna"), 1.5, (16, 60), products=("medicine",)),
    _S(60, "dwarf_willow", SHRUB, ("tundra",), 2, (-20, 4)),
    _S(61, "longland_grass", HERB, ("grassland", "savanna", "hills", "shrubland"), 3, (0, 60), products=("thatch", "beer")),
    _S(62, "sun_berry", SHRUB, _FOREST + _OPEN, 3, alignment=1, products=("berries", "wine")),
    _S(63, "sliver_barb", SHRUB, _ANY_LAND, 3, alignment=-1, products=("dye",)),
    _S(64, "mana_root", HERB, _ANY_LAND, 3, min_flux=45, products=("mana",)),
    _S(65, "aether_bloom", HERB, _FOREST + _OPEN + _WET, 2.5, min_flux=62, products=("aether",)),
    _S(66, "rat_weed", HERB, ("grassland", "savanna", "shrubland", "hills", "marsh"), 2, (0, 60), products=("sewer_brew",)),
    _S(67, "fisher_berry", SHRUB, ("forest_broadleaf", "forest_conifer", "taiga", "hills"), 2, (-4, 18), products=("berries", "wine")),
    _S(68, "rope_reed", HERB, ("marsh", "swamp", "mangrove", "jungle"), 2, (8, 60), products=("fibre", "river_spirits")),
    _S(69, "blade_weed", HERB, ("grassland", "savanna", "shrubland", "badlands"), 2, (6, 60), products=("dye",)),
    _S(70, "hide_root", HERB, ("grassland", "savanna", "shrubland", "desert_rock"), 1.5, (10, 60), products=("dye",)),
    _S(71, "muck_root", HERB, ("marsh", "swamp"), 2, (0, 60), products=("food", "swamp_whiskey")),
    _S(72, "bloated_tuber", HERB, ("grassland", "tundra", "hills"), 1.5, (-12, 14), products=("food", "tuber_beer")),
    _S(73, "valley_herb", HERB, ("hills", "mountain", "forest_conifer"), 1, (-6, 14), products=("medicine",)),
    _S(74, "kobold_bulb", HERB, ("forest_broadleaf", "hills", "shrubland"), 1, (2, 20), products=("medicine",)),
    _S(75, "whip_vine", HERB, _FOREST + _OPEN, 2, alignment=1, products=("grain", "whip_wine")),
    _S(76, "bog_cotton", HERB, ("tundra", "marsh", "taiga"), 2, (-16, 8), products=("fibre",)),
    _S(77, "cranberry", SHRUB, ("marsh", "taiga", "tundra"), 1.5, (-12, 10), products=("berries",)),
    _S(78, "silver_barb", SHRUB, _ANY_LAND, 2, alignment=-1, products=("dye", "gutter_cruor")),
    _S(79, "ghost_orchid", HERB, _WET + ("jungle", "forest_broadleaf"), 2, alignment=-1, min_flux=30, products=("void_essence",)),
    _S(80, "moon_lily", HERB, _WET + _OPEN, 2, alignment=1, min_flux=30, products=("radiance", "medicine")),
    # --- caverns -----------------------------------------------------------------
    _S(100, "tower_cap", FUNGUS_TREE, ("cavern1", "cavern2"), 5, products=("wood",)),
    _S(101, "fungiwood", FUNGUS_TREE, ("cavern1", "cavern2"), 4, products=("wood",)),
    _S(102, "goblin_cap", FUNGUS_TREE, ("cavern2",), 3, products=("wood",)),
    _S(103, "spore_tree", FUNGUS_TREE, ("cavern2",), 3, products=("wood", "spores")),
    _S(104, "tunnel_tube", FUNGUS_TREE, ("cavern2", "cavern3"), 3, products=("wood",)),
    _S(105, "nether_cap", FUNGUS_TREE, ("cavern3",), 4, products=("wood", "cold")),
    _S(106, "blood_thorn", FUNGUS_TREE, ("cavern3",), 3, products=("wood",)),
    _S(107, "black_cap", FUNGUS_TREE, ("cavern3",), 3, products=("wood",)),
    _S(110, "plump_helmet", FUNGUS, ("cavern1", "cavern2"), 5, products=("food", "wine")),
    _S(111, "cave_wheat", FUNGUS, ("cavern1", "cavern2"), 3, products=("grain", "beer")),
    _S(112, "pig_tail", FUNGUS, ("cavern1", "cavern2"), 3, products=("fibre", "ale")),
    _S(113, "dimple_cup", FUNGUS, ("cavern1", "cavern2"), 2, products=("dye",)),
    _S(114, "sweet_pod", FUNGUS, ("cavern2",), 2, products=("syrup", "rum")),
    _S(115, "quarry_bush", FUNGUS, ("cavern2", "cavern3"), 2, products=("leaves", "oil")),
    _S(116, "cave_moss", MOSS, ("cavern1", "cavern2"), 6),
    _S(117, "floor_fungus", MOSS, CAVERN_HABITATS, 5),
    _S(118, "lantern_shroom", FUNGUS, ("cavern2", "cavern3"), 2, products=("light",)),
    _S(119, "ember_moss", MOSS, ("cavern3",), 4, products=("heat",)),
    _S(120, "aether_cap", FUNGUS_TREE, CAVERN_HABITATS, 4, min_flux=55, products=("wood", "aether")),
    _S(121, "void_lichen", MOSS, CAVERN_HABITATS, 5, alignment=-1, products=("void_essence",)),
    _S(122, "sun_moss", MOSS, CAVERN_HABITATS, 5, alignment=1, products=("radiance",)),
]

BY_KEY: dict[str, Species] = {s.key: s for s in FLORA}
BY_ID: dict[int, Species] = {s.id: s for s in FLORA}
assert len(BY_KEY) == len(FLORA) == len(BY_ID)


def eligible(s: Species, flux: float, alignment: int) -> bool:
    return flux >= s.min_flux and (s.alignment is None or s.alignment == alignment)


def cavern_species(layer: int) -> list[Species]:
    return [s for s in FLORA if f"cavern{layer}" in s.habitats]
