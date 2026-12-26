"""Peoples of the world: five from Dwarf Fortress, the others from the folklore of Asia.

``source`` records where a people comes from. The keys are older than the names
("dane" are the Fox Yao) and never change, since saved games and pictures go
by them; the word for one member of a people is in ``lore.folk``.

habitats use biome categories (see stages/biomes.py). Scores 0..1:
aggression (war-proneness), magic, tech (magitech affinity).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Race:
    key: str
    name: str
    source: str
    habitats: tuple[str, ...]
    aggression: float
    magic: float
    tech: float
    civilized: bool = True       # founds civilisations in the history stage
    underground: bool = False
    starfaring: bool = False     # came down from the heavens


_R = Race
RACES: list[Race] = [
    # --- Dwarf Fortress main civilisations ---
    _R("dwarf", "Dwarves", "Dwarf Fortress", ("mountain", "hills"), 0.4, 0.3, 0.8, underground=True),
    _R("elf", "Elves", "Dwarf Fortress", ("forest",), 0.45, 0.8, 0.2),
    _R("human", "Humans", "Dwarf Fortress", ("grassland", "hills", "forest"), 0.5, 0.5, 0.6),
    _R("goblin", "Goblins", "Dwarf Fortress", ("mountain", "tundra", "desert", "hills"), 0.9, 0.4, 0.4),
    _R("kobold", "Kobolds", "Dwarf Fortress", ("hills", "forest"), 0.3, 0.1, 0.2, underground=True),
    # --- from folklore: easy company ---
    _R("gnome", "Dokkaebi", "Korean folklore", ("hills", "forest"), 0.2, 0.7, 0.7, underground=True),
    _R("hobbit", "Tanuki", "Japanese folklore", ("grassland", "hills"), 0.1, 0.3, 0.3),
    _R("faerie", "Flower Spirits", "Chinese folklore (huaxian)", ("forest", "wetland"), 0.2, 1.0, 0.1),
    _R("lizardman", "Kappa", "Japanese folklore", ("wetland", "desert"), 0.7, 0.1, 0.2),
    _R("dracon", "Dragon Yao", "Chinese myth", ("mountain", "desert"), 0.6, 0.5, 0.4),
    _R("felpurr", "Tiger Yao", "Chinese folklore", ("grassland", "forest"), 0.4, 0.5, 0.3),
    _R("rawulf", "Wolf Yao", "Chinese folklore", ("tundra", "forest", "hills"), 0.3, 0.6, 0.3),
    _R("mook", "Bai Ze", "Chinese myth", ("tundra", "mountain"), 0.3, 0.7, 0.6, starfaring=True),
    # --- from folklore: orders, regiments and rings ---
    _R("trang", "Tsuchigumo", "Japanese folklore", ("wetland", "desert"), 0.7, 0.3, 1.0, starfaring=True),
    _R("umpani", "Niumo", "Chinese myth", ("grassland", "hills", "mountain"), 0.7, 0.2, 1.0, starfaring=True),
    _R("rattkin", "Nezumi", "Japanese folklore", ("forest", "wetland"), 0.6, 0.3, 0.5, underground=True),
    _R("munk", "Tengu", "Japanese folklore", ("mountain", "hills"), 0.4, 0.8, 0.2),
    _R("gorn", "Yaksha", "Indian and Buddhist myth", ("forest", "hills"), 0.6, 0.3, 0.5),
    _R("dane", "Fox Yao", "Chinese folklore", ("hills", "grassland"), 0.5, 0.9, 0.3),
    _R("helazoid", "Peng Yao", "Chinese myth", ("mountain",), 0.5, 0.6, 0.9),
    # --- from folklore: the forest and the fire ---
    _R("trynnie", "Kodama", "Japanese folklore", ("forest",), 0.1, 0.5, 0.3),
    _R("rapax", "Oni", "Japanese folklore", ("mountain", "desert"), 1.0, 0.7, 0.5),
    # --- Dwarf Fortress non-civilised peoples (kept for the creature stage) ---
    _R("animal_people", "Animal people", "Dwarf Fortress", ("forest", "grassland", "wetland"), 0.3, 0.1, 0.1, civilized=False),
    _R("serpent_man", "Serpent men", "Dwarf Fortress", ("wetland",), 0.6, 0.2, 0.1, civilized=False, underground=True),
    _R("amphibian_man", "Amphibian men", "Dwarf Fortress", ("wetland",), 0.4, 0.1, 0.1, civilized=False, underground=True),
    _R("gorlak", "Gorlaks", "Dwarf Fortress", ("mountain",), 0.1, 0.1, 0.1, civilized=False, underground=True),
    # --- peoples of characters that found no realms of their own: Yao live in the courts of their blood, halves with a parent
    _R("yao", "Yao", "Chinese folklore", ("forest", "mountain", "hills"), 0.4, 0.6, 0.3, civilized=False),
    _R("half_dwarf", "Half-Dwarves", "original", ("mountain", "hills"), 0.4, 0.4, 0.7, civilized=False),
    _R("half_elf", "Half-Elves", "original", ("forest", "grassland"), 0.4, 0.6, 0.4, civilized=False),
    _R("half_yao", "Half-Yao", "Chinese folklore", ("forest", "hills"), 0.4, 0.5, 0.4, civilized=False),
    # --- precursors (original): builders of the puppets, arrays and vaults ---
    _R("ancient", "The Ancients", "original: immortals who ascended and shut the gate of heaven", ("grassland", "mountain", "hills", "forest", "desert", "tundra", "wetland"),
       0.2, 1.0, 1.0, civilized=False, starfaring=True),
]
# Peoples that have left the world. Worlds made before (``WorldConfig.retired_peoples``) still have them, and so do the
# characters of saved games; nobody new can be one.
RETIRED = frozenset({"trang", "umpani", "lizardman", "munk"})
# Who founds realms in new worlds: the peoples of Dwarf Fortress and five courts of Yao, each of one bloodline.
COURTS = {"dracon": "dragon", "dane": "fox", "rawulf": "wolf", "felpurr": "tiger", "helazoid": "peng"}
REALM_FOUNDERS = ("human", "dwarf", "elf", "goblin", "kobold", *COURTS)
RACE_BY_KEY = {r.key: r for r in RACES}
