"""Peoples of the world: Dwarf Fortress civilisations plus the Wizardry races.

``source`` records where a people comes from. Names taken from the Wizardry
games are placeholders for lore work; they are third-party IP and would need
renaming or licensing before any public release.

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
    starfaring: bool = False     # arrived from elsewhere (Wizardry VI-8 cosmology)


_R = Race
RACES: list[Race] = [
    # --- Dwarf Fortress main civilisations ---
    _R("dwarf", "Dwarves", "Dwarf Fortress; Wizardry 1-8", ("mountain", "hills"), 0.4, 0.3, 0.8, underground=True),
    _R("elf", "Elves", "Dwarf Fortress; Wizardry 1-8", ("forest",), 0.45, 0.8, 0.2),
    _R("human", "Humans", "Dwarf Fortress; Wizardry 1-8", ("grassland", "hills", "forest"), 0.5, 0.5, 0.6),
    _R("goblin", "Goblins", "Dwarf Fortress", ("mountain", "tundra", "desert", "hills"), 0.9, 0.4, 0.4),
    _R("kobold", "Kobolds", "Dwarf Fortress", ("hills", "forest"), 0.3, 0.1, 0.2, underground=True),
    # --- Wizardry playable races (I-V: human, elf, dwarf, gnome, hobbit; VI-8 add the rest) ---
    _R("gnome", "Gnomes", "Wizardry 1-8", ("hills", "forest"), 0.2, 0.7, 0.7, underground=True),
    _R("hobbit", "Hobbits", "Wizardry 1-8", ("grassland", "hills"), 0.1, 0.3, 0.3),
    _R("faerie", "Faeries", "Wizardry 6-8", ("forest", "wetland"), 0.2, 1.0, 0.1),
    _R("lizardman", "Lizardmen", "Wizardry 6-8", ("wetland", "desert"), 0.7, 0.1, 0.2),
    _R("dracon", "Dracons", "Wizardry 6-8", ("mountain", "desert"), 0.6, 0.5, 0.4),
    _R("felpurr", "Felpurr", "Wizardry 6-8", ("grassland", "forest"), 0.4, 0.5, 0.3),
    _R("rawulf", "Rawulf", "Wizardry 6-8", ("tundra", "forest", "hills"), 0.3, 0.6, 0.3),
    _R("mook", "Mooks", "Wizardry 6-8", ("tundra", "mountain"), 0.3, 0.7, 0.6, starfaring=True),
    # --- Wizardry VII (Lost Guardia) factions ---
    _R("trang", "T'Rang", "Wizardry 7-8", ("wetland", "desert"), 0.7, 0.3, 1.0, starfaring=True),
    _R("umpani", "Umpani", "Wizardry 7-8", ("grassland", "hills", "mountain"), 0.7, 0.2, 1.0, starfaring=True),
    _R("rattkin", "Rattkin", "Wizardry 7-8", ("forest", "wetland"), 0.6, 0.3, 0.5, underground=True),
    _R("munk", "Munks", "Wizardry 7", ("mountain", "hills"), 0.4, 0.8, 0.2),
    _R("gorn", "Gorn", "Wizardry 7", ("forest", "hills"), 0.6, 0.3, 0.5),
    _R("dane", "Dane", "Wizardry 7", ("hills", "grassland"), 0.5, 0.9, 0.3),
    _R("helazoid", "Helazoid", "Wizardry 7", ("mountain",), 0.5, 0.6, 0.9),
    # --- Wizardry 8 (Dominus) ---
    _R("trynnie", "Trynnie", "Wizardry 8", ("forest",), 0.1, 0.5, 0.3),
    _R("rapax", "Rapax", "Wizardry 8", ("mountain", "desert"), 1.0, 0.7, 0.5),
    # --- Dwarf Fortress non-civilised peoples (kept for the creature stage) ---
    _R("animal_people", "Animal people", "Dwarf Fortress", ("forest", "grassland", "wetland"), 0.3, 0.1, 0.1, civilized=False),
    _R("serpent_man", "Serpent men", "Dwarf Fortress", ("wetland",), 0.6, 0.2, 0.1, civilized=False, underground=True),
    _R("amphibian_man", "Amphibian men", "Dwarf Fortress", ("wetland",), 0.4, 0.1, 0.1, civilized=False, underground=True),
    _R("gorlak", "Gorlaks", "Dwarf Fortress", ("mountain",), 0.1, 0.1, 0.1, civilized=False, underground=True),
    # --- precursors (original): builders of the magitech ruins ---
    _R("ancient", "The Ancients", "original (in the spirit of Wizardry's Cosmic Lords)", ("grassland", "mountain", "hills", "forest", "desert", "tundra", "wetland"),
       0.2, 1.0, 1.0, civilized=False, starfaring=True),
]
RACE_BY_KEY = {r.key: r for r in RACES}
