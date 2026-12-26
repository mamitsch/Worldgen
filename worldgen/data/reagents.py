"""What players gather and work with: ores, hides, herbs, essences, gems, wood and fibre.

``MATERIALS`` is the table of things; ``rpg.items`` makes an ``Item`` of kind "material" from each. The maps below
tie them to the world: which mineral of ``data/materials`` gives which ore, which plant of ``data/flora`` gives which herb.

Gear comes in six *grades*. The first is the plain gear of the catalogue; each further one has a level and, for every
stuff gear is made of, a name and a material. Monsters, dungeon floors and dangerous lands of about that level
yield the material, so better gear follows the party into more dangerous places.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Reagent:
    key: str
    name: str
    level: int                  # where in the game it belongs; how hard it is to gather and to work
    value: int                  # gold for one piece
    trade: str                  # kind of shop that deals in it
    family: str                 # ore | hide | herb | essence | gem | wood | fibre
    weight: float = 0.1
    text: str = ""


_R = Reagent
MATERIALS: tuple[Reagent, ...] = (
    # --- ores
    _R("copper_ore", "Copper Ore", 1, 4, "weapons", "ore", 0.3),
    _R("iron_ore", "Iron Ore", 1, 8, "weapons", "ore", 0.3),
    _R("coal", "Coal", 1, 3, "weapons", "ore", 0.2, "turns iron into steel"),
    _R("tin_ore", "Tin Ore", 2, 5, "weapons", "ore", 0.3),
    _R("lead_ore", "Lead Ore", 2, 4, "weapons", "ore", 0.4),
    _R("white_ore", "White Ore", 2, 5, "weapons", "ore", 0.3, "zinc, nickel, bismuth or aluminium"),
    _R("brimstone", "Brimstone", 3, 9, "alchemist", "ore", 0.1),
    _R("saltpeter", "Saltpeter", 3, 9, "alchemist", "ore", 0.1),
    _R("silver_ore", "Silver Ore", 8, 30, "weapons", "ore", 0.3),
    _R("gold_ore", "Gold Ore", 10, 60, "weapons", "ore", 0.3),
    _R("platinum_ore", "Platinum Ore", 16, 110, "weapons", "ore", 0.3),
    _R("star_iron_ore", "Star Iron Ore", 24, 160, "weapons", "ore", 0.3),
    _R("sun_or_void", "Rune Stone", 32, 260, "magic", "ore", 0.2, "sunstone or void glass: light or darkness set in stone"),
    _R("adamantine_ore", "Adamantine Ore", 40, 420, "weapons", "ore", 0.3),
    _R("aether_crystal", "Aether Crystal", 48, 700, "magic", "ore", 0.1),
    # --- hides
    _R("hide", "Hide", 1, 6, "armor", "hide", 0.3),
    _R("thick_hide", "Thick Hide", 16, 50, "armor", "hide", 0.3),
    _R("drake_hide", "Jiao Hide", 24, 110, "armor", "hide", 0.3),
    _R("wyrm_hide", "Dragon Hide", 32, 200, "armor", "hide", 0.3),
    _R("titan_hide", "Titan Hide", 40, 340, "armor", "hide", 0.3),
    _R("abyss_hide", "Abyssal Hide", 48, 560, "armor", "hide", 0.3),
    # --- herbs
    _R("healing_herb", "Healing Herb", 1, 6, "alchemist", "herb"),
    _R("mana_root", "Qi Root", 5, 18, "alchemist", "herb"),
    _R("ghost_orchid", "Ghost Orchid", 16, 45, "alchemist", "herb"),
    _R("ember_moss", "Ember Moss", 24, 90, "alchemist", "herb"),
    _R("sun_moss", "Sun Moss", 32, 160, "alchemist", "herb"),
    _R("blood_thorn", "Blood Thorn", 40, 270, "alchemist", "herb"),
    _R("aether_bloom", "Aether Bloom", 48, 440, "alchemist", "herb"),
    # --- essences
    _R("arcane_dust", "Spirit Dust", 1, 14, "magic", "essence", 0.05),
    _R("bright_dust", "Bright Dust", 16, 60, "magic", "essence", 0.05),
    _R("astral_essence", "Astral Essence", 24, 120, "magic", "essence", 0.05),
    _R("runic_essence", "Runic Essence", 32, 220, "magic", "essence", 0.05),
    _R("eternal_essence", "Eternal Essence", 40, 370, "magic", "essence", 0.05),
    _R("primal_essence", "Primal Essence", 48, 600, "magic", "essence", 0.05),
    # --- gems, wood, fibre
    _R("gemstone", "Gemstone", 5, 40, "magic", "gem", 0.05, "rock crystal, amethyst, opal, garnet or jade"),
    _R("precious_gem", "Precious Gem", 20, 180, "magic", "gem", 0.05, "topaz, emerald, ruby, sapphire or diamond"),
    _R("wood", "Wood", 1, 2, "general", "wood", 0.4),
    _R("fibre", "Plant Fibre", 1, 3, "general", "fibre"),
)
FAMILY_OF = {m.key: m.family for m in MATERIALS}
BY_KEY = {m.key: m for m in MATERIALS}

# mineral in the ground -> what the miner carries off, and how many pieces a good seam has more or less than usual
ORE_OF: dict[str, tuple[str, ...]] = {
    "hematite": ("iron_ore",), "limonite": ("iron_ore",), "magnetite": ("iron_ore",), "native_copper": ("copper_ore",),
    "malachite": ("copper_ore",), "tetrahedrite": ("copper_ore", "silver_ore"), "cassiterite": ("tin_ore",),
    "galena": ("lead_ore", "silver_ore"), "sphalerite": ("white_ore",), "garnierite": ("white_ore",),
    "bismuthinite": ("white_ore",), "bauxite": ("white_ore",), "native_gold": ("gold_ore",),
    "native_silver": ("silver_ore",), "native_platinum": ("platinum_ore",), "lignite": ("coal",),
    "bituminous_coal": ("coal",), "saltpeter": ("saltpeter",), "brimstone": ("brimstone",),
    **{g: ("gemstone",) for g in ("rock_crystal", "amethyst", "opal", "garnet", "jade")},
    **{g: ("precious_gem",) for g in ("topaz", "emerald", "ruby", "sapphire", "diamond")},
    "mana_salt": ("arcane_dust",), "star_iron": ("star_iron_ore",), "void_glass": ("sun_or_void",),
    "sunstone": ("sun_or_void",), "adamantine": ("adamantine_ore",), "aether_crystal": ("aether_crystal",),
}

# product of a plant (``Species.products``) -> material; the first that matches counts. Plants with none of
# these are food or weeds
HERB_OF: tuple[tuple[str, str], ...] = (
    ("aether", "mana_root"), ("mana", "mana_root"), ("void_essence", "ghost_orchid"), ("radiance", "ghost_orchid"),
    ("heat", "ember_moss"), ("medicine", "healing_herb"), ("fibre", "fibre"),
)
# plants without a use of their own that a herbalist knows better, so every kind of land has some
FOLK_HERBS = {**{k: "healing_herb" for k in ("sagebrush", "heather", "dwarf_willow", "blade_weed")},
              "silver_barb": "mana_root"}


@dataclass(frozen=True)
class Grade:
    level: int
    metal: str                  # what gear of this grade is called, by the stuff it is made of
    leather: str
    cloth: str
    wood: str
    ore: str                    # the materials of this grade, one per family
    hide: str
    herb: str
    essence: str


GRADES: tuple[Grade, ...] = (
    Grade(1, "", "", "", "", "iron_ore", "hide", "healing_herb", "arcane_dust"),
    Grade(16, "Silversteel", "Thickhide", "Moonweave", "Moonwood", "silver_ore", "thick_hide", "ghost_orchid", "bright_dust"),
    Grade(24, "Star Iron", "Jiaohide", "Starweave", "Starwood", "star_iron_ore", "drake_hide", "ember_moss", "astral_essence"),
    Grade(32, "Runesteel", "Dragonhide", "Runeweave", "Runewood", "sun_or_void", "wyrm_hide", "sun_moss", "runic_essence"),
    Grade(40, "Adamantine", "Titanhide", "Titanweave", "Titanwood", "adamantine_ore", "titan_hide", "blood_thorn", "eternal_essence"),
    Grade(48, "Aethersteel", "Abysshide", "Aetherweave", "Aetherwood", "aether_crystal", "abyss_hide", "aether_bloom", "primal_essence"),
)
TOP_GRADE = len(GRADES)
REACH = 2                       # a place or monster yields the grade up to this many levels above its own


def grade_at(level: float) -> int:
    """The best grade (1 .. 6) that a place or monster of this level yields."""
    return max(i for i, g in enumerate(GRADES, 1) if i == 1 or g.level <= level + REACH)


def of_grade(family: str, grade: int) -> str:
    """Key of the material of a family ("ore", "hide", "herb", "essence") in a grade 1 .. 6."""
    return getattr(GRADES[max(1, min(TOP_GRADE, grade)) - 1], family)


def pick_grade(level: float, rng) -> int:
    """Grade of one find: mostly the best the level allows, else the one before."""
    top = grade_at(level)
    return top if top == 1 or rng.random() < 0.7 else top - 1
