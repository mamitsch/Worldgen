"""Cultures: how each people rules itself, builds, believes and lives.

One entry per civilised race of data/races.py plus the Ancients. The history
stage reads these to decide succession, religion, crafts and trade; the ruin
planner reads ``architecture`` and ``material`` for the floor plan of a site.

government   who rules and how the next ruler is found
               monarchy, clan, hive   hereditary (a dynasty)
               council, theocracy, magocracy, warband, syndicate   chosen from the notable
architecture layout family of a site, see history/ruins.py
scores 0..1  piety, scholarship, trade, craft
"""
from __future__ import annotations

from dataclasses import dataclass

HEREDITARY = {"monarchy", "clan", "hive"}


@dataclass(frozen=True)
class Culture:
    race: str
    government: str
    ruler_title: str
    lifespan: int                 # years of a natural life
    adult: int
    architecture: str             # walled | hall | grove | tower | warren | pyramid | grid | vault
    material: str                 # what they build with
    spheres: tuple[str, ...]      # what their gods tend to stand for
    piety: float
    scholarship: float
    trade: float
    craft: float
    crafts: tuple[str, ...]       # goods the people make wherever they live
    artifact_kinds: tuple[str, ...]


_C = Culture
CULTURES: list[Culture] = [
    _C("dwarf", "monarchy", "High Thane", 160, 20, "hall", "stone", ("earth", "forge", "trade", "death"),
       0.5, 0.5, 0.7, 1.0, ("steel goods", "stonework"), ("weapon", "armor", "regalia", "jewel")),
    _C("elf", "council", "Archon", 700, 60, "grove", "wood", ("nature", "moon", "stars", "dreams"),
       0.7, 0.7, 0.3, 0.6, ("wood carvings", "wine"), ("instrument", "jewel", "weapon")),
    _C("human", "monarchy", "Sovereign", 70, 16, "walled", "stone", ("sun", "war", "harvest", "law", "trade"),
       0.6, 0.6, 0.8, 0.6, ("cloth", "ale"), ("weapon", "regalia", "relic", "armor")),
    _C("goblin", "warband", "Overlord", 300, 14, "tower", "stone", ("night", "war", "trickery", "death"),
       0.3, 0.1, 0.2, 0.3, ("slaves", "crude iron"), ("weapon", "statue")),
    _C("kobold", "clan", "Chief", 30, 6, "warren", "earth", ("trickery", "night", "hunt"),
       0.3, 0.0, 0.2, 0.2, ("trinkets",), ("jewel",)),
    _C("gnome", "council", "Elder", 250, 30, "hall", "stone", ("knowledge", "machines", "earth", "trickery"),
       0.3, 0.9, 0.6, 0.9, ("clockwork", "lucky clubs"), ("device", "jewel", "instrument")),
    _C("hobbit", "council", "Village Elder", 95, 22, "warren", "earth", ("harvest", "healing", "trade"),
       0.4, 0.4, 0.7, 0.5, ("rice wine", "sweet cakes"), ("instrument", "jewel")),
    _C("faerie", "magocracy", "First Blossom", 500, 12, "grove", "crystal", ("dreams", "nature", "stars", "trickery"),
       0.6, 0.6, 0.2, 0.5, ("flower honey",), ("jewel", "instrument", "device")),
    _C("lizardman", "clan", "River Lord", 60, 10, "pyramid", "stone", ("sun", "hunt", "war", "sea"),
       0.7, 0.1, 0.2, 0.3, ("hides", "obsidian blades"), ("weapon", "statue", "relic")),
    _C("dracon", "monarchy", "Dragon Lord", 110, 18, "pyramid", "stone", ("sky", "forge", "war", "law"),
       0.6, 0.5, 0.4, 0.6, ("scalemail",), ("weapon", "armor", "regalia")),
    _C("felpurr", "clan", "Matriarch", 75, 14, "walled", "wood", ("moon", "hunt", "trickery", "dreams"),
       0.5, 0.4, 0.5, 0.5, ("silk", "perfume"), ("jewel", "weapon", "instrument")),
    _C("rawulf", "theocracy", "Pack Elder", 80, 14, "walled", "wood", ("healing", "moon", "hunt", "law"),
       0.9, 0.5, 0.4, 0.4, ("furs", "healing salves"), ("relic", "instrument", "armor")),
    _C("mook", "magocracy", "Keeper of Names", 180, 25, "tower", "stone", ("knowledge", "stars", "dreams"),
       0.4, 1.0, 0.5, 0.7, ("star charts",), ("device", "relic", "jewel")),
    _C("trang", "hive", "Queen", 90, 8, "grid", "metal", ("machines", "trade", "night", "trickery"),
       0.2, 0.7, 0.9, 0.8, ("machine parts", "venom"), ("device", "weapon")),
    _C("umpani", "warband", "Marshal", 85, 16, "grid", "metal", ("war", "law", "machines", "trade"),
       0.2, 0.5, 0.8, 0.8, ("firearms", "rations"), ("weapon", "device", "armor")),
    _C("rattkin", "syndicate", "Ring Master", 45, 10, "warren", "wood", ("trickery", "trade", "night"),
       0.2, 0.3, 0.9, 0.5, ("contraband",), ("jewel", "weapon")),
    _C("munk", "theocracy", "Abbot", 85, 18, "tower", "stone", ("knowledge", "law", "sky", "healing"),
       1.0, 0.9, 0.2, 0.5, ("incense", "manuscripts"), ("relic", "instrument")),
    _C("gorn", "monarchy", "Yaksha King", 75, 16, "walled", "stone", ("war", "earth", "law", "harvest"),
       0.5, 0.3, 0.5, 0.6, ("arms",), ("weapon", "armor", "regalia")),
    _C("dane", "theocracy", "Nine-Tails", 80, 18, "tower", "stone", ("night", "knowledge", "death", "stars"),
       0.9, 0.8, 0.3, 0.5, ("ritual wares",), ("relic", "device", "statue")),
    _C("helazoid", "monarchy", "Sky Sovereign", 100, 18, "tower", "crystal", ("sky", "stars", "machines", "war"),
       0.5, 0.6, 0.3, 0.8, ("sky lances",), ("device", "weapon", "regalia")),
    _C("trynnie", "council", "Oldest Tree", 60, 12, "grove", "wood", ("nature", "harvest", "trickery"),
       0.5, 0.3, 0.5, 0.5, ("tree sap", "baskets"), ("instrument", "jewel")),
    _C("rapax", "monarchy", "Oni King", 120, 16, "tower", "stone", ("war", "forge", "night", "death"),
       0.7, 0.4, 0.1, 0.6, ("war gear",), ("weapon", "armor", "statue")),
    _C("ancient", "council", "Architect", 1000, 40, "vault", "metal", ("machines", "stars", "knowledge"),
       0.2, 1.0, 0.5, 1.0, ("machines",), ("device",)),
]
CULTURE_BY_RACE = {c.race: c for c in CULTURES}
