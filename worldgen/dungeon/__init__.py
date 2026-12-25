"""Dungeons under ruins, precursor vaults and towns (logic only, no rendering).

    from worldgen.dungeon import Delve, generate_dungeon

    dungeon = world.dungeon(site_id)            # or generate_dungeon(seed, surface_level=2, floors=3)
    delve = Delve(dungeon, party, clock=clock)
    notes = delve.move(1, 0)
    if delve.fight:                             # worldgen.rpg.Encounter
        delve.fight.run()
        notes = delve.after_fight()

In a game, ``DungeonBook(world, frontier, clock)`` keeps the delves of all dungeons and the level above them.

See ``gen.py`` for the rules of depth and ``delve.py`` for what a party can do.
"""
from .auto import autoplay
from .book import DungeonBook
from .delve import DIRECTIONS, Delve, Note, monster_template, spawn_pack
from .gen import (BOSS, BOSS_EVERY, CHEST_TRAPS, DOOR, FLOOR, FLOOR_TRAPS, FOUNTAINS, HORDE, LOCKED, SECRET, STANDARD,
                  UNIQUE, WALL, Chest, Dungeon, Floor, Fountain, Pack, Rect, Trap, build_floor, dungeon_sites,
                  entrance_of, entrance_site_at, floors_for, generate_dungeon, has_dungeon,
                  make_boss, make_pack, nearest_entrance, site_dungeon)
from .themes import QUEEN, THEMES, TITAN, WARLORD, Theme, theme_of
from .trials import trial_site, trials

__all__ = [n for n in dir() if not n.startswith("_")]
