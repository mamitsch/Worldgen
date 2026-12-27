"""Game state behind the UI: where the party stands, what it can do there. No pygame in here."""
from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass
from typing import Callable

import numpy as np

from worldgen import World
from worldgen.data import fauna as fauna_data
from worldgen.data import materials as M
from worldgen.data.aspects import BY_ASPECT
from worldgen.data.factions import FACTION_BY_KEY
from worldgen.data.lore import about, called
from worldgen.data.races import RACE_BY_KEY
from worldgen.data.relations import halves_of, quarter_name
from worldgen.stages import danger
from worldgen.stages.biomes import Biome
from worldgen.words import a, count, listing

from . import combat
from worldgen import rpg
from worldgen.play import light
from worldgen.play import (ROOMS, Frontier, GameClock, Guards, Journey, Piles, Reputation, ServiceBook, ShopError, Strongholds, TravelError,
                           Waystone, Waystones, ailing, ailment_text, teachers_of, camp, fade_poison, gather, halls, hand_gold, plan_route, supplies, total_gold)
from worldgen.quests import CULL, GOODS, HUNT, LETTER, ORE, PLANTS, RESCUE, STRAY, QuestBook
from worldgen.sim import LifeSim
from worldgen.dungeon import BOSS, DungeonBook, dungeon_sites, trial_site

from .creation import Creation
from .workshop import Workshop
from .party import Character, Item, default_party, view

_WATER, _ICE = M.mid("water"), M.mid("ice")
_RESOURCE_CLASSES = (M.ORE, M.GEM, M.MINERAL, M.ARCANE)
_COMPASS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")
PREPARE_WITHIN = 72                      # steps from a cell border at which the land beyond is calculated ahead
TOWN_REACH = 30                          # steps from the nearest building within which the town screen opens
MINUTES_PER_STEP = 1
GUARDS_SEE = 12                          # voxels from the party at which the guards of a town notice who follows it ...
WALL_WATCH = 4                           # ... and from the town itself
ACTIVE_CELLS = 9                        # cells the simulation keeps running around the party
MAX_SIM_MINUTES = 15                    # of each stretch of time the creatures live through at most this much
LOG_LIMIT = 200
HERBS_WITHIN = gather.PICK_RADIUS         # steps


def nice(key: str) -> str:
    return key.replace("_", " ")


def direction(dx: float, dy: float) -> str:
    return _COMPASS[int(round(np.arctan2(dy, dx) / (np.pi / 4))) % 8]


@dataclass
class Ground:
    """Top view of one chunk: what lies at the surface of each column ([x, y] like the chunk itself)."""
    top: np.ndarray                 # material id of the topmost solid voxel
    surface: np.ndarray             # its z
    water: np.ndarray               # bool: open water above it
    ice: np.ndarray                 # bool: ice above it
    plants: dict                    # (local x, local y) -> Plant standing on the surface
    level: np.ndarray               # z of what is seen from above: the water or ice where there is any, else the ground


@dataclass
class Action:
    id: str
    label: str
    hotkey: str                     # pygame key name, shown on the button
    run: Callable[["Game"], None]
    hint: str = ""                   # shown under the label instead of the hotkey


def _sentence(err) -> str:
    text = str(err)
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")


class Game:
    def __init__(self, world: World, party: "rpg.Party | None" = None, start_tile: tuple[int, int] | None = None,
                 create: bool = False, place: bool = True):
        """``party``: the rules party to play. ``create``: start on the character creation screen instead.
        ``place``: False for a loaded game, which says itself where the party is."""
        self.world = world
        self.cfg = world.config
        self.rpg = party if party is not None else (rpg.Party([]) if create else default_party(world.config.seed))
        if party is None and not create:
            supplies.outfit(self.rpg)
            light.outfit(self.rpg)
        self.creation: Creation | None = Creation(world.config.seed) if create and party is None else None
        self.choosing = False                             # the party is made and picks on the world map where to begin
        self._fixed_start = start_tile is not None        # the start was given: nothing to choose
        self.levelup: tuple[int, object] | None = None    # (member, what the new level brought) while that screen is open
        self.forage: dict[str, int] = {}                  # plants gathered, carried by the party as a whole
        self.party: list[Character] = []                  # what the sheets show; rebuilt by refresh()
        self.active = 0                                   # index of the character whose sheet is open
        self._picked: dict[tuple, tuple] = {}             # (member, "item" or "spell") -> (what, row): everybody keeps their own choice
        self.mode = "local"                               # "local" or "world" map
        self.clock = GameClock()                          # day 1, 08:00; everything that depends on time hangs on it
        self.piles = Piles(self.clock)                    # what lies on the ground because no pack had room for it
        self.book = ServiceBook(world, self.clock)        # inns and shops of the settlements
        self.town = None                                  # the settlement's services while the town screen is open
        self.town_service = "inn"                         # "inn", "quests", "stone", "temple", "school" or the id of a shop
        self.town_selling = False
        self.siege: int | None = None                     # the stronghold on whose walls the party fights right now
        self.stone: Waystone | None = None                # the stone in the wild whose screen is open
        self.log: list[str] = []
        self.cursor: tuple[int, int] | None = None        # voxel column last looked at
        self.world_cursor: tuple[int, int] | None = None  # world tile picked on the world map
        self.gathered: set[tuple[int, int]] = set()
        self.mined: set[tuple] = set()                    # seams dug out: (patch x, patch y, mineral)
        self.workshop: Workshop | None = None             # set while the crafting screen is open
        self.revision = 0                                 # bumped when the ground changes, so views redraw
        self._ground: dict[tuple[int, int], Ground] = {}
        self._structures: dict[tuple[int, int], list] = {}
        self._grounds: dict[int, tuple | None] = {}      # site -> the box around everything that is built there
        self._rings: dict[int, tuple | None] = {}        # site -> the box of its wall and the gates in it
        self.inside = None                               # the service building the party stands in
        self._new_land()
        self.clock.subscribe(lambda c, m: self.sim.advance(m, night=c.is_night, max_ticks=60 if self.sim.followers() else MAX_SIM_MINUTES))
        self.clock.subscribe(lambda c, m: self.keep_news(tick=True))
        self.clock.subscribe(lambda c, m: self.call_guards())
        self.delve = None                                 # the dungeon the party is in; the surface waits meanwhile
        self._delve_site = None
        self.journey: Journey | None = None               # on the road between two world tiles; no local map then
        self._route_note: tuple = (None, None)            # the last answer of ``route_note``
        self.delve_ask: str | None = None                 # a dungeon action that waits for who is to try it
        self._entrance: tuple = (None, None)              # (position, site) of the last look for an entrance
        self._nearest: tuple = (None, None)
        self._dungeon_tiles: dict | None = None
        self._announced: int | None = None
        self._scouted: set = set()                        # hunts whose den has been pointed out
        self._hummed: set[str] = set()                    # stones whose hum has been noticed
        self._town_gap: tuple = (None, None)
        self._awake: list = []
        self._by_cell: dict[tuple[int, int], dict] | None = None   # surface creatures by cell and column; None = stale
        self.battle: combat.Battle | None = None          # set while a fight is on; the map gives way to it
        self.encounters = 0
        self.grace = 0                                    # steps during which nothing pounces
        self.game_id = uuid.uuid4().hex                   # tells the saves of different parties apart
        self.has_save = False                             # a save of this party is on disk
        self._prepared: tuple | None = None               # where ``prepare`` last found nothing left to do
        self.on_wait = None                               # called with a line of text before a long calculation; set by the window
        self.fallen: str | None = None                    # when and where the whole party was beaten; the game is over then
        self.x, self.y = 0, 0
        if not place:
            return
        tx, ty = start_tile if start_tile is not None else self.pick_start_tile()
        self._set_out(tx, ty)
        self.refresh()
        if self.creation is None:
            self.say(f"The party sets out in {self.place_name()}.")
        else:
            self.say("Create your party: up to six characters.")

    def _new_land(self) -> None:
        """Nobody has been anywhere yet: no cell calculated, no waystone touched, no dungeon entered."""
        self.sim = LifeSim(self.world)                    # where the creatures are now; the generator only says who lives here
        self.frontier = Frontier(self.world, self.sim, self.clock)     # which cells are calculated, awake, and how dangerous
        self.stones = Waystones(self.world, self.clock, self.frontier)
        self.dungeons = DungeonBook(self.world, self.frontier, self.clock)
        self.quests = QuestBook(self.world, self.dungeons, self.clock)    # what the boards offer and the party has taken
        self.quests.subscribe(self.quest_news)
        self.keeps = Strongholds(self.world, self.clock)
        self.keeps.quests = self.quests                   # a promise to defend one is a quest
        self.guards = Guards(self.world, self.clock, self.keeps)     # who meets the monsters that follow the party into a town
        self.reputation = Reputation(self.world, self.clock, self.guards, lambda: self.rpg.members)    # what everybody thinks of the party
        self.stones.discount = self.reputation.toll
        self.book.terms = lambda service: self.reputation.terms(service)

    def _set_out(self, tx: int, ty: int) -> None:
        """Begin the game in a world tile."""
        self.place_in_tile(tx, ty)
        self.frontier.start(self.x, self.y)                    # the home cell is the tame one
        town = self.town_here()
        if town is not None:
            self.book.visit(town)
        home = self.stones.in_tile(*self.tile_xy)
        if home is not None:
            self.stones.touch(home)                            # the party grew up with this one

    # ------------------------------------------------------------ world ----
    def refresh(self) -> None:
        """Rebuild what the sheets show from the rules objects. Called after everything that changes them."""
        members = self.creation.members if self.creation is not None else self.rpg.members
        self.active = max(0, min(self.active, len(members) - 1))
        if self.creation is None:
            self.piles.collect(self.rpg, self.spot)
        self.party = [view(m, self._forage_items() if i == self.active else None, members) for i, m in enumerate(members)]

    @property
    def spot(self) -> tuple:
        """What counts as one place for things on the ground: a dungeon floor, or a tile of the world."""
        if self.delve is None:
            return "land", *self.tile_xy
        return self._delve_site.id if self._delve_site is not None else -1, self.delve.depth

    def on_ground(self) -> list:
        """(item, count) of what lies here, the dearest first."""
        return self.piles.here(self.spot)

    def pick_up(self, key: str | None = None) -> None:
        """Take what lies here, all of it or one kind, as far as the packs have room."""
        if self.battle is not None or self.over or self.creation is not None:
            return
        self.say(self.piles.take(self.rpg, self.spot, key))
        self.refresh()

    def _forage_items(self) -> list[Item]:
        return [Item(name, "plant", qty=n, weight=0.2, description="Gathered on the way. Nobody knows a use for it yet.")
                for name, n in self.forage.items()]

    @property
    def character(self) -> Character | None:
        return self.party[self.active] if self.party else None

    @property
    def leader(self) -> Character | None:
        """Who is drawn for the party on the map: the active hero, else the first, a beast only if nobody else is left."""
        up = [c for c in [self.character, *self.party] if c is not None and c.alive and c.look]
        return next((c for c in up if not c.beast), up[0] if up else None)

    @property
    def member(self) -> "rpg.Character | None":
        members = self.creation.members if self.creation is not None else self.rpg.members
        return members[self.active] if members else None

    def _choice(self, what: str, rows: list, name) -> int:
        """Row of the thing the active character has picked: where that thing is now, else the nearest row to where it was."""
        thing, row = self._picked.get((id(self.member), what), (None, 0))
        same = next((i for i, r in enumerate(rows) if name(r) == thing), None)
        if same is None and what == "item" and thing:     # put on or taken off since then
            same = next((i for i, r in enumerate(rows) if r.key == thing[0]), None)
        return max(0, min(row, len(rows) - 1)) if same is None else same

    def _choose(self, what: str, rows: list, name, row: int) -> None:
        if rows:
            row = max(0, min(row, len(rows) - 1))
            self._picked[id(self.member), what] = name(rows[row]), row

    @property
    def selected_item(self) -> int:
        """Row picked in the pack of the active character."""
        return self._choice("item", self.character.inventory, lambda it: (it.key, it.equipped, it.name)) if self.party else 0

    @selected_item.setter
    def selected_item(self, row: int) -> None:
        self._choose("item", self.character.inventory, lambda it: (it.key, it.equipped, it.name), row)

    @property
    def selected_spell(self) -> int:
        """Row picked in the spellbook of the active character."""
        return self._choice("spell", self.character.spells, lambda s: s.key) if self.party else 0

    @selected_spell.setter
    def selected_spell(self, row: int) -> None:
        self._choose("spell", self.character.spells, lambda s: s.key, row)

    @property
    def can_sort_packs(self) -> bool:
        """Things can be handed over and left behind, everywhere but in a fight."""
        return self.battle is None and self.creation is None and self.levelup is None and not self.choosing and not self.over

    def _pieces(self, key: str) -> list[tuple]:
        """(item, count) of what a row of the active pack stands for; the row of all materials has no ``key``."""
        if key:
            worn = [it for it in self.member.equipment.values() if it is not None and it.key == key and not it.stackable]
            return [(rpg.ITEM_BY_KEY[key], self.member.count(key) + len(worn))]
        return [(rpg.ITEM_BY_KEY[k], n) for it in self.character.inventory for k, _name, n in it.parts]

    def give_to(self, taker: int, key: str, n: int | None = None) -> bool:
        """The active character hands ``n`` pieces (None: all) of a thing to another. An empty ``key``: all materials."""
        return self._part_with(key, n, self.rpg.members[taker])

    def drop(self, key: str, n: int | None = None) -> bool:
        """The active character puts ``n`` pieces (None: all) of a thing on the ground."""
        return self._part_with(key, n, None)

    def _part_with(self, key: str, n: int | None, to) -> bool:
        if not self.can_sort_packs:
            return False
        m, went = self.member, []
        try:
            for it, have in self._pieces(key):
                done = rpg.hand_over(m, it, to, have if n is None else min(n, have))
                went.append(rpg.stack_name(it, done))
                if to is None:
                    self.piles.lay(self.spot, it.key, done)
        except ValueError as err:                         # cursed things stay on
            self.say(_sentence(err))
        if went:
            what = ", ".join(went) if len(went) < 4 else "all crafting materials"
            self.say(f"{m.name} gives {what} to {to.name}." if to is not None else f"{m.name} leaves {what} on the ground.")
        self.refresh()
        return bool(went)

    def craft_for(self, taker: int | None = None, hired: bool = False) -> None:
        """Make what is picked in the crafting screen. ``taker``: who gets it; None: whoever it suits best."""
        self.workshop.make(hired, None if taker is None else self.rpg.members[taker])

    @property
    def busy(self) -> bool:
        """No walking and no map actions: a screen has taken the place of the map, or the party is on the road."""
        return self.occupied or self.journey is not None or self.choosing

    @property
    def occupied(self) -> bool:
        """A screen has taken the place of the map."""
        return self.battle is not None or self.creation is not None or self.levelup is not None or self.town is not None \
            or self.stone is not None or self.workshop is not None or self.over

    @property
    def over(self) -> bool:
        """Nobody is left to play on. Such a game is never saved."""
        return self.creation is None and (self.fallen is not None
                                          or bool(self.rpg.members) and not any(m.alive for m in self.rpg.members))

    @property
    def settled(self) -> bool:
        """The party is made, up, and neither fights nor travels: a state that a save can hold."""
        return self.battle is None and self.creation is None and self.journey is None and not self.choosing \
            and bool(self.rpg.members) and not self.over

    @property
    def can_save(self) -> bool:
        """The rule of the game: it is saved at waystones only, so every way out into the wild is a decision."""
        return self.settled and self.stone_here() is not None

    @property
    def can_pause(self) -> bool:
        """Leaving the game keeps the exact place, once. A fight has to be fought out."""
        return self.settled or self.journey is not None and self.battle is None and not self.over

    def begin_adventure(self) -> bool:
        """Leave the creation screen with the party made there. Next it picks its starting place, see ``settle``."""
        c = self.creation
        if c is None or not c.members:
            if c is not None:
                c.message = "Create at least one character first."
            return False
        self.rpg = rpg.Party(c.members)
        supplies.outfit(self.rpg)
        light.outfit(self.rpg)
        self.creation = None
        self.active = 0
        self.refresh()
        if self.world.starts and not self._fixed_start:
            self.choosing, self.mode, self.world_cursor = True, "world", self.tile_xy
            self.say("Where does the story begin? Every starred town lies in a peaceful zone.")
        else:
            self.say(f"The party sets out in {self.place_name()}.")
        return True

    def can_start_in(self, tile: tuple[int, int] | None) -> bool:
        return tile is not None and tuple(tile) in self.world.starts

    def next_start(self, step: int = 1) -> None:
        """Move the choice to the next starting place, best first."""
        starts = self.world.starts
        if self.choosing and starts:
            i = starts.index(self.world_cursor) + step if self.world_cursor in starts else 0
            self.look_world(*starts[i % len(starts)])

    def settle(self) -> bool:
        """Begin the game in the starting place picked on the world map."""
        if not self.choosing:
            return False
        if not self.can_start_in(self.world_cursor):
            self.say("No party of beginners would live long there. Pick one of the starred towns.")
            return False
        if self.world_cursor != self.tile_xy:
            if self.on_wait is not None:
                self.on_wait("The land takes shape ...")
            self._new_land()
            self._set_out(*self.world_cursor)
            self._by_cell, self._prepared = None, None
            self._awake = []
            self.revision += 1
        self.choosing, self.mode, self.world_cursor = False, "local", None
        self.refresh()
        self.say(f"The party sets out in {self.place_name()}.")
        return True

    @property
    def tile_xy(self) -> tuple[int, int]:
        if self.journey is not None:
            return self.journey.tile
        v = self.cfg.voxels_per_tile
        return self.x // v, self.y // v

    @property
    def max_y(self) -> int:
        return self.cfg.height * self.cfg.voxels_per_tile - 1

    def wrap(self, gx: int) -> int | None:
        """Voxel x inside the world, or None if it lies beyond an open edge."""
        if self.cfg.wrap_x:
            return gx % self.cfg.world_voxels_x
        return gx if 0 <= gx < self.cfg.world_voxels_x else None

    def ground(self, cx: int, cy: int) -> Ground | None:
        """Surface of chunk (cx, cy); None outside the world."""
        if not 0 <= cy < self.cfg.region_height:
            return None
        if self.cfg.wrap_x:
            cx %= self.cfg.region_width
        elif not 0 <= cx < self.cfg.region_width:
            return None
        key = (cx, cy)
        g = self._ground.get(key)
        if g is None:
            ch = self.world.chunk(cx, cy)
            zmax = ch.materials.shape[2] - 1
            surf = ch.surface.astype(np.intp)
            top = np.take_along_axis(ch.materials, surf[:, :, None], axis=2)[:, :, 0]
            above = np.take_along_axis(ch.materials, np.minimum(surf + 1, zmax)[:, :, None], axis=2)[:, :, 0]
            ox, oy = ch.origin
            plants = {(p.x - ox, p.y - oy): p for p in ch.plants if p.layer == 0}
            wet = (above == _WATER) | (above == _ICE)
            level = ch.surface.copy()
            if wet.any():
                deep = ch.materials[wet]
                level[wet] = zmax - ((deep == _WATER) | (deep == _ICE))[:, ::-1].argmax(1)
            g = Ground(top, ch.surface, above == _WATER, above == _ICE, plants, level)
            if len(self._ground) > 80:
                self._ground.pop(next(iter(self._ground)))
            self._ground[key] = g
        return g

    def structures(self, cx: int, cy: int) -> list:
        """What the living places put on the ground of chunk (cx, cy): streets, buildings, walls, fields, ponds."""
        if not 0 <= cy < self.cfg.region_height:
            return []
        if self.cfg.wrap_x:
            cx %= self.cfg.region_width
        found = self._structures.get((cx, cy))
        if found is None:
            s = self.cfg.chunk_size
            found = self.world.structures_in(cx * s, cy * s, (cx + 1) * s, (cy + 1) * s, level=0)
            if len(self._structures) > 200:
                self._structures.pop(next(iter(self._structures)))
            self._structures[cx, cy] = found
        return found

    def building_at(self, gx: int, gy: int):
        """The building or field covering a voxel column; buildings win over the yard they stand in."""
        gx = self.wrap(gx)
        if gx is None:
            return None
        s = self.cfg.chunk_size
        here = [st for st in self.structures(gx // s, gy // s) if st.covers(gx, gy)]
        order = {"building": 0, "entrance": 0, "wall": 1, "gate": 1, "pond": 2, "field": 3, "yard": 4}
        return min(here, key=lambda st: order.get(st.kind, 9), default=None)

    def service_at(self, gx: int, gy: int):
        """(town, service id) of the inn, shop or temple whose building covers the column, or None."""
        st = self.building_at(gx, gy)
        if st is None or not st.role or st.ruined:
            return None
        town = self.book.at(st.site_id)
        if st.role == "temple":
            return (town, "temple") if town.temple else None
        hit = town.at(gx, gy)
        return (town, "inn" if hit is town.inn else hit.id) if hit is not None else None

    def column(self, gx: int, gy: int):
        """(Ground, local x, local y) of a voxel column, or None outside the world."""
        gx = self.wrap(gx)
        if gx is None or not 0 <= gy <= self.max_y:
            return None
        s = self.cfg.chunk_size
        g = self.ground(gx // s, gy // s)
        return g, gx % s, gy % s

    def walkable(self, gx: int, gy: int) -> bool:
        col = self.column(gx, gy)
        return col is not None and not col[0].water[col[1], col[2]] and not self.walled(gx, gy)

    def walled(self, gx: int, gy: int) -> bool:
        """An intact wall of a town stands on the column. Houses and the rubble of ruins let the party through."""
        st = self.building_at(gx, gy)
        return st is not None and st.kind == "wall" and not st.ruined

    def gate_ahead(self, site_id: int) -> tuple[int, int, int] | None:
        """(steps, dx, dy) to the nearest gate of a walled place while the party is outside its wall, else None."""
        if site_id not in self._rings:
            sts = self.world.structures(site_id)
            wall = [st for st in sts if st.kind == "wall" and not st.ruined]
            self._rings[site_id] = (min(st.x for st in wall), min(st.y for st in wall), max(st.x + st.w for st in wall),
                                    max(st.y + st.h for st in wall), [st for st in sts if st.kind == "gate"]) if wall else None
        if self._rings[site_id] is None:
            return None
        x0, y0, x1, y1, gates = self._rings[site_id]
        w = self.cfg.world_voxels_x
        near = lambda x: self.x + (x - self.x + w // 2) % w - w // 2 if self.cfg.wrap_x else x
        if near(x0) <= self.x < near(x0) + x1 - x0 and y0 <= self.y < y1:
            return None
        ways = [(near(st.x + st.w // 2) - self.x, st.y + st.h // 2 - self.y) for st in gates]
        return min((max(abs(dx), abs(dy)), dx, dy) for dx, dy in ways)

    def plant_at(self, gx: int, gy: int):
        col = self.column(gx, gy)
        if col is None or (self.wrap(gx), gy) in self.gathered:
            return None
        return col[0].plants.get((col[1], col[2]))

    # --------------------------------------------------------- creatures ----
    def cell_of(self, gx: int, gy: int) -> tuple[int, int]:
        """The cell (a start area of ``embark_size`` region tiles) a voxel column lies in."""
        side = self.cfg.embark_size * self.cfg.chunk_size
        return gx // side, gy // side

    def _wake_cell(self, cell: tuple[int, int]) -> tuple[int, int] | None:
        """Have the frontier calculate and run a cell. Returns the cell with x wrapped, or None outside the world."""
        cx, cy = cell
        if self.cfg.wrap_x:
            cx %= self.cfg.region_width // self.cfg.embark_size
        if not self.frontier.inside((cx, cy)):
            return None
        if self.frontier.wake((cx, cy)):
            self._by_cell = None
        elif self._awake != list(self.frontier.awake):
            self._by_cell = None
        self._awake = list(self.frontier.awake)
        return cx, cy

    @property
    def cell_levels(self) -> dict:
        """Monster level of every cell calculated so far."""
        return {r.cell: r.level for r in self.frontier.known}

    # ---------------------------------------------------- land ahead ----
    def _missing(self, cell: tuple[int, int]) -> list[tuple[int, int]]:
        """Chunks of a cell that are not calculated yet."""
        rx, ry = self.frontier.region(cell)
        e = self.cfg.embark_size
        return [(rx + i, ry + j) for j in range(e) for i in range(e) if not self.world.has_chunk(rx + i, ry + j)]

    def prepare(self) -> bool:
        """Calculate one chunk of a cell the party may soon walk into, so that crossing over does not stop the game.

        The window calls this between frames. It only fills the world's store of chunks: no cell is
        recorded or woken by it, and chunks are the same in whatever order they are made. Returns
        False when there is nothing to prepare."""
        f = self.frontier
        if f.here is None or self.delve is not None or self.journey is not None or self.creation is not None:
            return False
        if self._prepared == (f.here, self.x // 8, self.y // 8):
            return False
        x0, y0, x1, y1 = f.rect(f.here)
        x, near = x0 + self.x % f.side, []
        for cell in f.neighbours(f.here):
            step = [(cell[k] - f.here[k] + n // 2) % n - n // 2 if k == 0 and self.cfg.wrap_x else cell[k] - f.here[k]
                    for k, n in enumerate((f.cells_x, f.cells_y))]
            gap = max({-1: x - x0, 0: 0, 1: x1 - x}[step[0]], {-1: self.y - y0, 0: 0, 1: y1 - self.y}[step[1]])
            if gap <= PREPARE_WITHIN and not f.is_awake(cell):
                near.append((gap, cell))
        for _gap, cell in sorted(near):
            missing = self._missing(cell)
            if missing:
                self.world.chunk(*missing[0])
                return True
        self._prepared = (f.here, self.x // 8, self.y // 8)       # look again some steps further on
        return False

    def crossed(self, via: str = "walk") -> None:
        """Tell the frontier where the party is now; a new cell is calculated and announced."""
        cell = self.frontier.cell_of(self.x, self.y)
        if self.on_wait is not None and not self.frontier.is_awake(cell) and len(self._missing(cell)) > 2:
            self.on_wait("The land ahead takes shape ...")
        crossing = self.frontier.move(self.x, self.y, via=via)
        self._by_cell = None if crossing else self._by_cell
        if crossing is not None and crossing.text:
            self.say(crossing.text)
        for q in self.quests.dens(self.tile_xy):
            if q.id not in self._scouted:
                self._scouted.add(q.id)
                steps, dx, dy = self.quests.gap(q, self.x, self.y)
                what = f"to the den of {q.name}" if q.kind == HUNT else f"after {q.name}"
                self.say(f"Tracks lead {what}, {count(steps, 'step')} {direction(dx, dy)}.")
        self.keep_news()

    def creatures_in_cell(self, cell: tuple[int, int]) -> dict:
        """Animals and monsters on the surface of a cell right now, by voxel column."""
        cell = self._wake_cell(cell)
        if cell is None:
            return {}
        if self._by_cell is None:
            self._by_cell = {}
            for (gx, gy), c in self.sim.positions(layer=0).items():
                self._by_cell.setdefault(self.cell_of(gx, gy), {})[(gx, gy)] = c
        return self._by_cell.get(cell, {})

    def pass_time(self, minutes: int) -> None:
        """Game time passes, and the creatures of the active cells live through it."""
        self.sim.set_actors([(self.x, self.y, 0)] if self.journey is None else [])
        able = [m for m in self.rpg.members if m.can_act]
        self.sim.party_speed = sum(m.attr("spd") for m in able) / len(able) if able else 1.0
        self.sim.party_level = self.party_level()
        before = self.clock.minutes
        self.clock.advance(minutes)
        self._by_cell = None
        if self.clock.is_dark and self.journey is None and self.town_here() is None:
            for line in light.burn(self.rpg, minutes):
                self.say(line)
        cured = fade_poison(self.rpg, before, self.clock.minutes)
        if cured:
            self.refresh()
            self.say(f"The poison has left {', '.join(cured)}.")

    # --------------------------------------------------------- strongholds ----
    def keep_news(self, tick: bool = False) -> None:
        """Tell what the strongholds have to say: riders, sieges, broken words."""
        if self.creation is None and not self.choosing:
            self.keeps.arrive(self.tile_xy)
        if tick:
            self.keeps.tick()
        for line in self.keeps.news():
            self.say(line)
        self.repute_news()

    @property
    def keep(self) -> dict | None:
        """The report of the stronghold whose town screen is open, or None in any other place."""
        return self.keeps.report(self.town.settlement) if self.town is not None and self.town.settlement in self.keeps.sites else None

    def _served(self) -> None:
        """A service of the open town was used: in a stronghold that is a promise."""
        self.keeps.used(self.town.settlement)
        self.keep_news()

    def defend(self) -> None:
        """Climb the walls of the open stronghold and meet the next wave."""
        if self.town is None or self.battle is not None or not self.keeps.can_fight(self.town.settlement):
            return
        if not any(m.can_act for m in self.rpg.members):
            self.say("Nobody can fight.")
            return
        self.siege, self.town = self.town.settlement, None
        fight = self.keeps.wave(self.siege, self.rpg)
        self.keep_news()
        self.encounters += 1
        self.battle = combat.Battle.of(self.rpg, fight, indoors=False)
        self.battle_events(self.battle.opening())

    # --------------------------------------------------------- reputation ----
    def repute_news(self) -> None:
        """Tell how the standings of the party have moved."""
        for line in self.reputation.news():
            self.say(line)

    def town_halls(self) -> tuple[str, ...]:
        """The sects and organizations with a hall in the open town."""
        return halls(self.world).get(self.town.settlement, ()) if self.town is not None else ()

    def hall(self) -> str | None:
        """The sect or organization whose hall is open on the town screen."""
        key = self.town_service.removeprefix("hall:")
        return key if self.town is not None and key != self.town_service and key in self.town_halls() else None

    def hall_work(self) -> list:
        """What the open hall wants done."""
        key = self.hall()
        return self.quests.work(self.town.settlement, key, self.rpg) if key else []

    def desk(self, q) -> str:
        """The entry of the town screen where a quest is paid."""
        return f"hall:{q.faction}" if q.faction and q.kind != LETTER else "people" if q.person else "quests"

    def join_faction(self) -> None:
        """Join the sect or organization of the open hall, or collect the wage of a member."""
        key = self.hall()
        if key is None:
            return
        try:
            (self.reputation.take_wage if self.reputation.rank(key) else self.reputation.join)(key)
        except ShopError as err:
            self.say(str(err))
        self.repute_news()
        self.refresh()

    def leave_faction(self) -> None:
        if self.hall() is not None:
            self.reputation.leave(self.hall())
            self.repute_news()

    # ------------------------------------------------------------- guards ----
    def _on_ground_of(self, site_id: int, gx: int, gy: int, margin: int = 0) -> bool:
        """Whether a voxel column lies within a settlement: between its walls, or its outermost buildings."""
        if site_id not in self._grounds:
            sts = [st for st in self.world.structures(site_id) if st.kind in ("building", "wall", "gate", "entrance")]
            self._grounds[site_id] = (min(st.x for st in sts), min(st.y for st in sts), max(st.x + st.w for st in sts),
                                      max(st.y + st.h for st in sts)) if sts else None
        if self._grounds[site_id] is None:
            return False
        x0, y0, x1, y1 = self._grounds[site_id]
        dx = gx - x0 + margin
        if self.cfg.wrap_x:
            dx %= self.cfg.world_voxels_x
        return 0 <= dx < x1 - x0 + 2 * margin and y0 - margin <= gy < y1 + margin

    def town_around(self):
        """The settlement whose guards look after the party: the one whose screen is open, or in which it stands."""
        if self.town is not None:
            return self.town
        town = self.town_here()
        return town if town is not None and self._on_ground_of(town.settlement, self.x, self.y) else None

    def call_guards(self) -> None:
        """The guards of the town around the party attack every pack that has followed it there."""
        if self.creation is not None or self.choosing or self.delve is not None or self.journey is not None \
                or self.battle is not None or self.siege is not None:
            return
        trail = self.sim.followers()
        town = self.town_around() if trail else None
        if town is None:
            return
        for pack in trail:
            if pack.distance > GUARDS_SEE and not any(self._on_ground_of(town.settlement, c.x, c.y, WALL_WATCH) for c in pack.creatures):
                continue
            clash = self.guards.meet(town.settlement, pack.creatures)
            if clash is None:
                break                                     # nobody is left to stand up to them
            for c in clash.slain:
                self.sim.remove(c.uid)
            for uid, hurt in clash.hurt.items():
                self.sim.wound(uid, hurt)
            self.sim.forget([c.uid for c in clash.fled])
            self._by_cell = None
            for line in clash.log:
                self.say(line)
            self.repute_news()

    @property
    def minutes(self) -> int:
        return int(self.clock.minutes)

    @property
    def night(self) -> bool:
        return self.clock.is_night

    def creature_at(self, gx: int, gy: int):
        gx = self.wrap(gx)
        if gx is None or not 0 <= gy <= self.max_y:
            return None
        return self.creatures_in_cell(self.cell_of(gx, gy)).get((gx, gy))

    def creatures_near(self, radius: int) -> list[tuple[float, int, int, object]]:
        """(distance, dx, dy, creature) around the party, nearest first."""
        out = []
        w = self.cfg.world_voxels_x
        c0, c1 = self.cell_of(self.x - radius, self.y - radius), self.cell_of(self.x + radius, self.y + radius)
        for cy in range(c0[1], c1[1] + 1):
            for cx in range(c0[0], c1[0] + 1):
                for (gx, gy), c in self.creatures_in_cell((cx, cy)).items():
                    dx, dy = gx - self.x, gy - self.y
                    if self.cfg.wrap_x:
                        dx = (dx + w // 2) % w - w // 2
                    if abs(dx) <= radius and abs(dy) <= radius:
                        out.append((float(np.hypot(dx, dy)), dx, dy, c))
        return sorted(out, key=lambda t: t[0])

    @staticmethod
    def hostile(creature) -> bool:
        """Whether it attacks on sight. The simulation knows each creature's temper, wounds and whom it follows."""
        attacks = getattr(creature, "attacks", None)
        if attacks is not None:
            return attacks
        species = fauna_data.BY_KEY.get(creature.species)
        return species is None or not species.benign

    def start_battle(self, creature) -> None:
        """Fight a creature together with its pack and the nearest other hostile pack close by.

        No more than ``join_packs`` packs and ``join_foes`` creatures come (see ``SimConfig``). Whoever else stands
        there keeps out of it and leaves the party alone for a while."""
        rules, uid = self.sim.config, getattr(creature, "uid", None)
        near = [c for d, _dx, _dy, c in self.creatures_near(8) if c.group == creature.group or (d <= 3 and self.hostile(c))]
        near = [c for c in near if c is not creature and (uid is None or getattr(c, "uid", None) != uid)]
        packs = list(dict.fromkeys([creature.group] + [c.group for c in near]))[:rules.join_packs]
        foes = sorted((c for c in near if c.group in packs), key=lambda c: packs.index(c.group))[:max(0, rules.join_foes - 1)]
        out = [c.uid for c in near if c not in foes and getattr(c, "uid", None) is not None]
        if out:
            self.sim.forget(out)
        self.fight([creature] + foes)

    # ------------------------------------------------------------ dungeons ----
    def entrance_here(self):
        """The site whose dungeon can be entered from where the party stands, or None."""
        if self._entrance[0] != (self.x, self.y):
            self._entrance = ((self.x, self.y), self.dungeons.at(self.x, self.y))
        return self._entrance[1]

    def nearest_dungeon(self):
        """(site, dx, dy) of the nearest entrance, or None."""
        if self._nearest[0] != (self.x, self.y):
            site, _gap = self.dungeons.nearest(self.x, self.y)
            found = None
            if site is not None:
                gx, gy = self.dungeons.entrance(site)
                w = self.cfg.world_voxels_x
                dx = (gx - self.x + w // 2) % w - w // 2 if self.cfg.wrap_x else gx - self.x
                found = (site, dx, gy - self.y)
            self._nearest = ((self.x, self.y), found)
        return self._nearest[1]

    def entrances_in(self, tiles: set) -> list[tuple[int, int]]:
        """Voxel columns of the dungeon entrances of the given world tiles."""
        if self._dungeon_tiles is None:
            self._dungeon_tiles = {}
            for s in dungeon_sites(self.world):
                self._dungeon_tiles.setdefault((s.x, s.y), []).append(s)
        return [self.dungeons.entrance(s) for t in tiles for s in self._dungeon_tiles.get(t, ())]

    def entrance_sign(self) -> dict | None:
        """What is known of the dungeon whose entrance the party stands at: text, ready, recommended level."""
        site = self.entrance_here()
        return self.dungeons.sign(site, self.rpg) if site is not None else None

    def enter_dungeon(self) -> None:
        if self.busy or self.delve is not None or self.mode != "local":
            return
        site = self.entrance_here()
        if site is None:
            near = self.nearest_dungeon()
            self.say("There is no way down here." + (
                f" The nearest is {count(round(float(np.hypot(*near[1:]))), 'step')} {direction(*near[1:])}, at {near[0].name}." if near else ""))
            return
        self.sim.set_actors([])                           # nobody is up here to be hunted
        self._delve_site = site
        self.delve, notes = self.dungeons.enter(site, self.rpg)
        self.cursor = None
        self.delve_notes(notes)

    def delve_notes(self, notes: list) -> None:
        """Log what happened below, and follow it: into a fight, or back to the surface."""
        self.delve_ask = None
        for n in notes + (self.delve.glow() if self.delve is not None else []):
            if n.text and n.kind != "wall":
                self.say(n.text)
            if n.kind == "gather":
                self.quests.gathered([(key, pieces) for key, pieces, _who in n.data["items"]])
        self.quests.check()
        d = self.delve
        if d is None:
            return
        if d.fight is not None and self.battle is None and d.fight.winner is None:
            self.encounters += 1
            self.battle = combat.Battle.of(self.rpg, d.fight)
            self.battle_events(self.battle.opening())
        elif d.over is not None:
            if d.over == "defeat":
                self.fall()
                return
            self.x, self.y = self.dungeons.entrance(self._delve_site)
            self.delve = self._delve_site = None
            self._by_cell = None
            self.grace = 6                                # a few steps to look around in the daylight
            self.crossed()
        self.refresh()

    def delve_do(self, action: str) -> None:
        """An action of the dungeon. If it takes skill, the player is asked who should try it."""
        if self.busy or self.delve is None or action not in self.delve.actions():
            return
        if len(self.delve.odds(action)) > 1:
            self.delve_ask = action
            return
        m = self.member
        self.delve_notes(self.delve.do(action, m if action == "drink" and m is not None and m.alive else None))

    def delve_try(self, name: str) -> None:
        """The member picked for the waiting action tries it."""
        action, self.delve_ask = self.delve_ask, None
        who = next((m for m in self.rpg.members if m.name == name and m.alive), None)
        if action is not None and self.delve is not None and not self.busy:
            self.delve_notes(self.delve.do(action, who))

    def delve_spell(self, row: dict) -> None:
        """Cast one of the spells made for dungeons; ``row`` as in ``Delve.spells``."""
        who = next((m for m in self.rpg.members if m.name == row["who"] and m.alive), None)
        if who is None or self.busy or self.delve is None:
            return
        try:
            notes = self.delve.cast(who, row["spell"])
        except ValueError as err:
            self.say(_sentence(err))
            return
        self.delve_notes(notes)

    def delve_walk(self, x: int, y: int) -> None:
        """Walk to a known tile, and stop as soon as something happens."""
        if self.busy or self.delve is None:
            return
        self.delve_ask = None
        d = self.delve
        st = d.here
        for dx, dy in d.path_to((x, y)):
            self.quests.check()
            to = (d.pos[0] + dx, d.pos[1] + dy)
            if to in st.known_traps and to not in st.spent_traps:
                self.say("A known trap lies in the way. Disarm it, or step on it yourself.")
                return
            notes = d.move(dx, dy)
            if notes or d.fight is not None or d.over is not None or d.pos != to:
                self.delve_notes(notes)
                return
        self.refresh()

    def fall(self) -> None:
        """The whole party is beaten, and with it the game is lost: only an older save goes on."""
        self.fallen = f"{self.clock.label()}, {self.place_name()}"
        self.sim.set_actors([])
        if self.journey is not None:
            self.journey.stop()
            self.journey = None
        self.say("The party has fallen. Its story ends here.")
        self.refresh()

    def fight(self, foes: list, intro: str = "An encounter!", surprised: bool = False) -> None:
        self.encounters += 1
        self.battle = combat.Battle(self.rpg, foes, seed=hash((self.cfg.seed, self.x, self.y, self.encounters)) & 0x7FFFFFFF,
                                    dark=self.clock.darkness, surprised=surprised)
        self.say(f"{intro} " + ", ".join(g.name for g in self.battle.groups) + ".")
        self.battle_events(self.battle.opening())

    def battle_events(self, events: list[str]) -> None:
        """Log what a battle call returned and settle the fight once it is over."""
        b = self.battle
        for e in events:
            self.say(e)
        if b is None:
            return
        if b.state == combat.ONGOING:
            if b.current is None:                         # nobody can take an order: the round plays itself
                events = b.play()
                self.refresh()
                return self.battle_events(events)
            self.active = b.current
            self.refresh()
            return
        if getattr(b, "settled", False):
            return
        b.settled = True
        if not b.indoors:                                 # a dungeon keeps its own time
            self.pass_time(b.round)
        for c in b.slain():
            self.sim.remove(getattr(c, "uid", -1))
        self._after_them(b)
        fallen = b.fallen()
        if not b.indoors:
            for q in self.quests.slain(self.tile_xy, fallen):
                if not q.done:
                    self.say(f"{q.title}: {q.progress} of {q.count}.")
        if b.quest is not None and (b.state == combat.WON or any(m.name == b.quest.name for m in fallen)):
            self.quests.beaten(b.quest)
        self._by_cell = None
        if b.state == combat.WON:
            for m in self.rpg.members:
                if m.alive:
                    m.gain_xp(b.enc.result.shares.get(m.uid, 0), auto=False)      # the level itself is taken on the level-up screen
            self._tell_levels()
            if self.siege is None:                        # it thins out what gathers around a stronghold nearby
                kind = "land" if not b.indoors else "boss" if self.delve is not None and self.delve.fight_pack is not None \
                    and self.delve.fight_pack.kind == BOSS else "dungeon"
                self.keeps.beaten(self.tile_xy, kind)
        elif b.state == combat.LOST and not b.indoors:
            self.fall()
        if self.siege is not None and not self.over:
            self.keeps.after_wave(self.siege, self.rpg, b.state == combat.WON)
        self.keep_news()
        if b.indoors and self.delve is not None:
            self.delve_notes(self.delve.after_fight())
        self.refresh()

    def followers(self) -> list:
        """The packs on the trail of the party right now, the nearest first, see ``LifeSim.followers``."""
        return self.sim.followers()

    def _after_them(self, b) -> None:
        """Those who live keep their wounds. After a flight some go after the party, the others let it be."""
        chase, rest = [], []
        for c, hurt, follows in b.survivors():
            if getattr(c, "uid", None) is not None:
                self.sim.wound(c.uid, hurt)
                (chase if follows else rest).append(c)
        if b.state != combat.FLED:
            return
        self.sim.forget([c.uid for c in rest])
        self.sim.follow([c.uid for c in chase])
        if chase:
            hunts = any(c.nature == "hunter" for c in chase)
            names = ", ".join(sorted({called(c.species, c.aspect) for c in chase if not hunts or c.nature == "hunter"}))
            self.say(f"Hunters are on your trail: {names}. They will find any camp." if hunts else f"Still after you: {names}.")

    def _tell_levels(self) -> None:
        for m in self.rpg.members:
            if m.is_beast:                                # it has grown already
                for up in m.new_levels:
                    self.say(f"{m.name} grows: {up.text()}.")
                if m.new_levels and m.open_arts:
                    self.say(f"{m.name} can learn an art. Open Level.")
                m.new_levels.clear()
            elif m.alive and m.can_level_up:
                self.say(f"{m.name} can reach level {m.level + 1}. Open Level up.")

    # ------------------------------------------------------ spirit beasts ----
    @property
    def has_beasts(self) -> bool:
        return bool(self.rpg.pouch) or any(m.is_beast for m in self.rpg.members)

    @property
    def can_change_places(self) -> bool:
        """Beasts are let out and called back in peace, on the road or in town."""
        return self.creation is None and self.battle is None and self.levelup is None and self.journey is None and self.delve is None \
            and not self.choosing and not self.over

    def _change(self, run, words: str) -> bool:
        """Change who walks with the party, at an inn or with the beast pouch."""
        if not self.can_change_places:
            return False
        try:
            run()
        except ValueError as err:
            self.say(_sentence(err))
            return False
        self.say(words)
        self.refresh()
        return True

    def let_out(self, beast, instead=None) -> bool:
        return self._change(lambda: self.rpg.call(beast, instead), f"{beast.name} leaps out of the beast pouch" + (
            f", {instead.name} goes in to rest." if instead is not None else "."))

    def call_back(self, beast) -> bool:
        return self._change(lambda: self.rpg.send_to_rest(beast), f"{beast.name} rests in the beast pouch.")

    def set_free(self, beast) -> bool:
        return self._change(lambda: self.rpg.set_free(beast), f"{beast.name} looks back once, and is gone.")

    def rename_beast(self, beast) -> bool:
        """Another name by chance."""
        old, beast.name = beast.name, rpg.beast_name(random.Random(f"{beast.name}{self.minutes}{beast.uid}"))
        return self._change(lambda: None, f"{old} answers to {beast.name} from now on.")

    @property
    def can_teach(self) -> bool:
        """Beasts are taught and fed whenever nothing else is going on, in a dungeon or by the road, too."""
        return self.can_change_places or not self.occupied and not self.choosing and self.delve_ask is None

    def teach_beast(self, beast, art: str | None = None) -> bool:
        """The next depth of an art. ``art`` None: the beast spends all its points as it likes."""
        if not self.can_teach:
            return False
        try:
            if art is None:
                self.say(f"{beast.name} follows its instinct: {', '.join(beast.follow_instinct())}.")
            else:
                self.say(f"{beast.name} learns {rpg.ART_BY_KEY[art].name}: {beast.learn_art(art)}.")
        except ValueError as err:
            self.say(_sentence(err))
            return False
        self.refresh()
        return True

    def feed_beast(self, beast) -> bool:
        """Essence from the packs refines the core of a beast."""
        if not self.can_teach:
            return False
        try:
            beast.feed(self.rpg.members)
        except ValueError as err:
            self.say(_sentence(err))
            return False
        self.say(f"{beast.name} takes in the essence, its core shines in grade {beast.core}: {beast.core_words()}.")
        self.refresh()
        return True

    def tell_beasts(self) -> None:
        """The window opens a list instead, see ``App.ask_beasts``."""
        beasts = [m for m in self.rpg.members if m.is_beast] + self.rpg.pouch
        self.say("Spirit beasts: " + ", ".join(f"{b.name}, {b.age} {b.kind.name}, level {b.level}" for b in beasts) + "." if beasts else
                 "No spirit beast follows the party. A wounded wild beast can be tamed in a fight.")

    @property
    def at_inn(self) -> bool:
        return self.town is not None and self.town.inn is not None and self.town_service == "inn"

    def leave_behind(self, hero) -> bool:
        return self.at_inn and self._change(lambda: self.rpg.leave_behind(hero), f"{hero.name} stays behind and will be found at any inn.")

    def fetch(self, hero) -> bool:
        return self.at_inn and self._change(lambda: self.rpg.fetch(hero), f"{hero.name} joins the party again.")

    def end_battle(self) -> None:
        """Leave the combat screen once the fight is decided."""
        if self.battle is not None and self.battle.state != combat.ONGOING:
            away = self.battle.state != combat.WON
            self.battle = None
            self.rpg.prune_made(self.piles.counts())                         # arrows shot and potions drunk
            self.grace = 6 if away else 0                 # a few steps before the same pack can pounce again
            if self.siege is not None:                    # back to the yard, where the next wave can be met
                self.town, self.siege = self.book.at(self.siege), None
                self._show_keep()
            self.refresh()
            if self.journey is not None:
                self.mode, self.world_cursor = "world", self.journey.route.path[-1]
                self.say("Travel (T) goes on, Stop here (X) leaves the road.")

    # ----------------------------------------------------------- level up ----
    def open_levelup(self) -> None:
        """Take the waiting level of the active character, or go back to spending what is left of the last."""
        if self.occupied:
            return
        m = self.member
        if m is None or not m.alive:
            return
        if m.is_beast:                                    # it levels by itself, the window opens its arts, see ``App.ask_arts``
            self.say(f"{m.name} can learn an art." if m.open_arts else f"{m.name} grows by itself.")
            return
        if m.can_level_up:
            gained = m.level_up(auto_train=False, auto_spells=False)
            realm = rpg.realm_title(gained.level)
            new = realm.split(",")[0] if realm.split(",")[0] != rpg.realm_title(gained.level - 1).split(",")[0] else ""
            self.say(f"{m.name} reaches level {gained.level}: {gained.hp:+d} hit points." + (f" A breakthrough to {new}!" if new else "")
                     + "".join(f" The {name} grows with {m.name}." for name in gained.grown))
        elif m.skill_points > 0 or m.spell_picks > 0 or self.character.owes_choices:
            gained = None
        elif m.level >= m.rules.max_level:
            self.say(f"{m.name} has reached the highest level.")
            return
        else:
            self.say(f"{m.name} needs {max(0, m.xp_next - m.xp)} more experience for level {m.level + 1}.")
            return
        self.levelup = (self.active, gained)
        self.refresh()
        if self.character.path_waits:
            self.say(f"{m.name} is ready for a path. The temples of towns and cities show it.")

    def train(self, skill: str) -> None:
        """Open the next tier of a full skill, or spend a point on studying it."""
        m = self.member
        if self.levelup is not None and m.skill_points > 0:
            try:
                if m.tier_obstacle(skill) is None:
                    before, tier = m.higher_dao, m.open_tier(skill)
                    effect = f": {rpg.LEGENDS[skill][m.legend(skill) - 1]}" if m.legend(skill) else ""
                    self.say(f"{m.name} is now {tier.name} in {rpg.SKILL_BY_KEY[skill].name}{effect}.")
                    if m.higher_dao != before:
                        self.say(f"{m.name}'s element and path become one. {m.sheet()['higher_dao']['text'].capitalize()}.")
                else:
                    m.train(skill, 1)
            except ValueError as err:
                self.say(str(err).capitalize() + ".")
            self.refresh()

    def train_body(self, key: str) -> None:
        """Take the next step of the body: the blood of the active member, or a technique."""
        m = self.member
        if self.levelup is not None:
            try:
                self.say(f"{m.name} breaks through. {m.train_body(key, self.rpg.members)}.")
            except ValueError as err:
                self.say(_sentence(err))
            self.refresh()

    def choose_branch(self, key: str) -> None:
        """Pick a version of a skill that has reached Master."""
        m = self.member
        if self.levelup is not None:
            b = m.choose_branch(key)
            self.say(f"{m.name} becomes {a(b.name)} in {rpg.SKILL_BY_KEY[b.skill].name}: {b.text}.")
            self.refresh()

    def follow(self, kind: str, key: str) -> None:
        """Choose or change the Dao of the active member: ``kind`` "element" or "path"."""
        m = self.member
        try:
            if kind == "element":
                e = m.choose_element(key)
                self.say(f"{m.name} follows the Dao of {e.name}: {e.text}.")
            else:
                self.say(f"{m.name} joins it with the path of {m.choose_path(key).name}.")
        except ValueError as err:
            text = str(err)
            self.say(text[:1].upper() + text[1:] + ".")
        self.refresh()

    def learn(self, spell: str) -> None:
        m = self.member
        if self.levelup is not None and m.spell_picks > 0:
            try:
                learned = m.learn_spell(spell)
                self.say(f"{m.name} learns {learned.name}.")
            except ValueError as err:
                self.say(str(err).capitalize() + ".")
            self.refresh()

    def close_levelup(self) -> None:
        self.levelup = None
        self.refresh()

    def _hostile_near(self, gx: int, gy: int):
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c = self.creature_at(gx + dx, gy + dy)
                if c is not None and self.hostile(c):
                    return c
        return None

    def danger_level(self) -> float:
        """Monster level of the ground the party stands on."""
        return float(self.frontier.danger_at(self.x, self.y))

    def pick_start_tile(self) -> tuple[int, int]:
        """The best starting place of the world; in a world without danger zones a living settlement in a mild
        biome if there is one, otherwise the most temperate piece of land."""
        if self.world.starts:
            return self.world.starts[0]
        ocean = self.world.fields["ocean"]
        biome = self.world.fields["biome"]
        harsh = (int(Biome.MOUNTAIN), int(Biome.GLACIER), int(Biome.TUNDRA))
        order = ("capital", "town", "fortress")
        homes = [s for s in self.world.sites if s.kind in order and s.ruined is None and not ocean[s.y, s.x]]
        if homes:
            best = min(homes, key=lambda s: (int(biome[s.y, s.x]) in harsh, order.index(s.kind), s.id))
            return best.x, best.y
        f = self.world.fields
        score = np.where(ocean | (f["water"] != 0), 1e9, np.abs(f["temperature"] - 14.0) + f["elevation"] / 400.0)
        y, x = np.unravel_index(int(np.argmin(score)), score.shape)
        return int(x), int(y)

    def place_in_tile(self, tx: int, ty: int) -> bool:
        """Put the party on dry ground in the middle of a cell near the centre of a world tile."""
        v = self.cfg.voxels_per_tile
        side = self.cfg.embark_size * self.cfg.chunk_size
        cx, cy = tx * v + v // 2, ty * v + v // 2
        cx, cy = cx // side * side + side // 2, cy // side * side + side // 2     # the middle of a cell, where it is tamest
        for r in range(0, v // 2, 3):
            for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r), (r, r), (-r, -r), (r, -r), (-r, r)):
                if self.walkable(cx + dx, cy + dy):
                    self.x, self.y = self.wrap(cx + dx), cy + dy
                    self._to_street(tx, ty)
                    return True
        return False

    def _to_street(self, tx: int, ty: int) -> None:
        """If the tile holds a living place, start in the open next to its inn, or among the buildings of a farm or mine."""
        town = self.book.in_tile(tx, ty)
        spot = town and (town.inn.position if town.inn and town.inn.position else None)
        if not spot:
            site = self.site_here(tx, ty)
            houses = [st for st in self.world.structures(site.id) if st.kind == "building" and st.level == 0] \
                if site is not None and site.ruined is None else []
            if not houses:
                return
            x, y = (sum(q) / len(houses) for q in zip(*((st.x + st.w / 2, st.y + st.h / 2) for st in houses)))
            mid = min(houses, key=lambda st: (st.x + st.w / 2 - x) ** 2 + (st.y + st.h / 2 - y) ** 2)
            spot = mid.x + mid.w // 2, mid.y + mid.h // 2
        for r in range(4, 40):
            for dx, dy in ((0, r), (r, 0), (-r, 0), (0, -r)):
                x, y = spot[0] + dx, spot[1] + dy
                st = self.building_at(x, y)
                if self.walkable(x, y) and (st is None or st.kind == "yard"):
                    self.x, self.y = self.wrap(x), y
                    return

    def site_here(self, tx: int, ty: int):
        return next((s for s in self.world.sites if (s.x, s.y) == (tx, ty)), None)

    def place_name(self, tile: tuple[int, int] | None = None) -> str:
        tx, ty = tile or self.tile_xy
        site = self.site_here(tx, ty)
        rid = int(self.world.fields["region"][ty, tx])
        region = self.world.regions[rid].name if 0 <= rid < len(self.world.regions) else "the wilds"
        return f"{site.name} ({nice(site.kind)}), {region}" if site else region

    def biome_name(self, tile: tuple[int, int] | None = None) -> str:
        tx, ty = tile or self.tile_xy
        return nice(Biome(int(self.world.fields["biome"][ty, tx])).name.lower())



    def clock_label(self) -> str:
        return f"{self.clock.label()}, {'moonless night' if self.clock.is_moonless and self.clock.is_night else self.clock.phase}"

    @property
    def light_hint(self) -> str:
        """Under the button: the key, and what burns."""
        p = self.rpg
        if not p.lit:
            return "0 · out"
        return "0 · lit" if p.lamp is None else f"0 · {p.fuel}'" if p.lamp == light.TORCH else "0 · stone" if p.lamp == light.GLOWSTONE else "0 · lamp"

    def light_text(self) -> str:
        return light.text(self.rpg)

    def toggle_light(self) -> None:
        """Put the light out, or kindle the best there is for this place."""
        party, below = self.rpg, self.delve is not None and self.delve.smothered
        if party.lit:
            party.lit = False
            dark = 2 if self.delve is not None else 1
            if party.sees_in(dark):
                self.say("The party puts out its light. Everybody sees well enough, and foes may be taken unawares.")
            else:
                blind = [m.name for m in party.members if m.alive and rpg.BLINDNESS[m.sight][dark]]
                self.say(f"The party puts out its light. {listing(blind)} can hardly see.")
        else:
            self._kindle(None, below)
        self._light_changed()

    def _kindle(self, key: str | None, smothered: bool) -> None:
        party = self.rpg
        if not light.kindle(party, key, smothered):
            self.say("The party has nothing to light. General stores sell torches.")
        elif light.faint(party, smothered):
            self.say(f"The {rpg.ITEM_BY_KEY[party.lamp].name.lower()} only glimmers here. A torch would burn.")
        else:
            self.say({None: "The party lights its torches.", light.TORCH: f"The party lights a torch. It has {party.fuel} minutes left."}.get(
                party.lamp, f"The {rpg.ITEM_BY_KEY[party.lamp].name.lower() if party.lamp else ''} shines."))

    def _light_changed(self) -> None:
        if self.delve is not None:
            self.delve.look()
        self.refresh()

    def say(self, text: str) -> None:
        self.log.append(text)
        del self.log[:-LOG_LIMIT]

    # ---------------------------------------------------------- actions ----
    def move(self, dx: int, dy: int) -> bool:
        if self.delve is not None and not self.busy:
            before = self.delve.pos
            self.delve_notes(self.delve.move(dx, dy))
            return self.delve is None or self.delve.pos != before
        if self.mode != "local" or self.busy:
            return False
        nx, ny = self.x + dx, self.y + dy
        col = self.column(nx, ny)
        if col is None:
            self.say("The world ends here.")
            return False
        g, lx, ly = col
        if g.water[lx, ly]:
            self.say("Deep water blocks the way.")
            return False
        if self.walled(nx, ny):
            gate = self.gate_ahead(self.building_at(nx, ny).site_id)
            self.say("A wall blocks the way." + (f" The nearest gate is {gate[0]} steps {direction(*gate[1:])}." if gate else ""))
            return False
        blocker = self.creature_at(nx, ny)
        if blocker is not None:
            if self.hostile(blocker):
                self.start_battle(blocker)
            else:
                self.say(f"{a(called(blocker.species, blocker.aspect)).capitalize()} is in the way.")
            return False
        before = self.tile_xy
        self.x, self.y = self.wrap(nx), ny
        self.pass_time(MINUTES_PER_STEP)
        self.crossed()
        if self.tile_xy != before and self.place_name() != self.place_name(before):
            self.say(f"The party enters {self.place_name()}.")
        self.grace = max(0, self.grace - 1)
        door = self.service_at(self.x, self.y)
        if door is not None and door[1] != self.inside:
            self.inside = door[1]
            self.enter(*door)
            return True
        if door is None:
            self.inside = None
        self.feel_stones()
        site = self.entrance_here()
        if site is not None and site.id != self._announced:
            sign = self.entrance_sign()
            self.say(f"{sign['text']} Enter (E) goes in.")
            if not sign["ready"]:
                self.say("The party is not that far yet. It will be hard down there.")
        self._announced = site.id if site is not None else None
        hunt = None if self.grace else self.quests.near(self.x, self.y)
        if hunt is not None:
            self.meet(hunt)
            return True
        foe = None if self.grace else self._hostile_near(self.x, self.y)
        if foe is not None:
            self.start_battle(foe)
        return True

    def describe(self, gx: int, gy: int) -> str:
        col = self.column(gx, gy)
        if col is None:
            return "Nothing but the edge of the world."
        g, lx, ly = col
        mat = M.BY_ID[int(g.top[lx, ly])]
        if g.water[lx, ly]:
            ground = f"Water over {nice(mat.key)}"
        elif g.ice[lx, ly]:
            ground = f"Ice over {nice(mat.key)}"
        else:
            ground = nice(mat.key).capitalize()
            if mat.cls in _RESOURCE_CLASSES:
                ground += f" ({nice(mat.cls)}) crops out"
        plant = self.plant_at(gx, gy)
        if plant is not None:
            ground += f", with {a(nice(plant.species))} ({nice(plant.kind)})"
        text = f"{ground}. Height {int(g.surface[lx, ly]) - self.cfg.z_sea:+d} levels from the sea."
        st = self.building_at(gx, gy)
        if st is not None:
            door = self.service_at(gx, gy)
            if door is not None:
                town, sid = door
                text += f" {(lambda n: n[:1].upper() + n[1:])(self.service_name(town, sid))} stands here."
            elif st.kind == "building":
                text += f" {a(('ruined ' if st.ruined else '') + nice(st.label)).capitalize()} of {self.world.sites[st.site_id].name}."
            elif st.kind == "entrance":
                text += f" A stair leads down to {a(nice(st.label))} of {self.world.sites[st.site_id].name}."
            elif st.kind == "gate":
                text += f" A {'broken ' if st.ruined else ''}gate of {self.world.sites[st.site_id].name}."
            elif st.kind == "yard":
                text += f" A street of {self.world.sites[st.site_id].name}."
            else:
                text += f" {nice(st.label).capitalize()} ({st.kind}) of {self.world.sites[st.site_id].name}."
            if st.quarter:
                text += f" It is part of the {quarter_name(self.world.sites[st.site_id])}{', the poor end of the town' if self.world.sites[st.site_id].quarter == 'low' else ''}."
        w = self.wrap(gx)
        if (w, gy) in self.entrances_in({(w // self.cfg.voxels_per_tile, gy // self.cfg.voxels_per_tile)}):
            text += " A stair leads down into the dark."
        stone = self.stones.near(w, gy, 0)
        if stone is not None:
            text += f" {stone.name} stands here."
        creature = self.creature_at(gx, gy)
        if creature is not None:
            what = "; ".join(t for t in (about(creature.species), BY_ASPECT[creature.aspect].about if creature.aspect else "") if t)
            text += f" {a(called(creature.species, creature.aspect)).capitalize()} is here ({nice(creature.kind)}, level {creature.level})" + (f": {what}." if what else ".")
        return text

    def look(self, gx: int | None = None, gy: int | None = None) -> None:
        if gx is None:
            gx, gy = self.x, self.y
        self.cursor = (self.wrap(gx), gy) if self.wrap(gx) is not None else None
        here = (self.wrap(gx), gy) == (self.x, self.y)
        self.say(("Here: " if here else "There: ") + self.describe(gx, gy))
        if here:
            self.say(f"{self.place_name()}, {self.biome_name()}.")

    def look_world(self, tx: int, ty: int) -> None:
        self.world_cursor = (tx, ty)
        t = self.world.tile(tx, ty)
        self.say(f"{self.place_name((tx, ty))}: {nice(t.biome)}, {t.elevation_m:.0f} m, {t.temperature_c:.0f} °C, "
                 f"{t.rainfall_mm:.0f} mm rain, {t.alignment}. {self.zone_note((tx, ty))[0]}")

    def party_level(self) -> float:
        """Mean level of the living."""
        levels = [m.level for m in self.rpg.members if m.alive]
        return sum(levels) / len(levels) if levels else 1.0

    def zone_note(self, tile: tuple[int, int]) -> tuple[str, bool]:
        """What the danger zone of a world tile means, and whether the party is up to it."""
        x, y = tile
        if self.world.fields["ocean"][y, x]:
            return "Open sea.", True
        tier, level = int(self.world.fields["danger"][y, x]), float(self.world.fields["wild_level"][y, x])
        text = f"Danger {tier} of {danger.TIERS}, {danger.WORDS[tier - 1]}: monsters around level {level:.0f}"
        text += f", dungeons up to {danger.max_floors(tier)} floors." if self.cfg.danger_zones else "."
        here = [s for s in dungeon_sites(self.world) if (s.x, s.y) == (x, y)]
        if here:
            sign = self.dungeons.sign(here[0])
            text += f" {sign['name']}: {sign['floors']} floors, levels {sign['levels'][0]} to {sign['levels'][-1]}."
        site = self.site_here(x, y)
        if site is not None and site.id in self.keeps.holds:
            text += " " + self.keeps.report(site.id)["text"]
        return text, level <= self.party_level() + 2

    def search(self, radius: int = 10) -> None:
        if self.busy:
            return
        if self.delve is not None:
            self.delve_do("search")
            return
        self.pass_time(10)
        found: dict[str, tuple[float, int, int]] = {}
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                col = self.column(self.x + dx, self.y + dy)
                if col is None:
                    continue
                g, lx, ly = col
                mat = M.BY_ID[int(g.top[lx, ly])]
                if mat.cls in _RESOURCE_CLASSES or mat.key in ("clay", "peat"):
                    d = float(np.hypot(dx, dy))
                    if mat.key not in found or d < found[mat.key][0]:
                        found[mat.key] = (d, dx, dy)
        seen: dict[str, tuple[float, int, int, object]] = {}
        for t in self.creatures_near(radius * 3):
            seen.setdefault((t[3].species, t[3].aspect), t)
        for (species, aspect), (d, dx, dy, c) in list(seen.items())[:4]:
            where = "right here" if d < 1 else f"{count(round(d), 'step')} to the {direction(dx, dy)}"
            self.say(f"Tracks of {a(called(species, aspect))} (level {c.level}) {where}.")
        below = gather.seams(self.world, self.x, self.y, gather.reach(self.rpg), 2, self.mined)
        told: dict = {}
        for q in below:
            told.setdefault(q.mineral, q)
        for q in list(told.values())[:5]:
            where = "right here" if not (q.dx or q.dy) else f"{count(max(abs(q.dx), abs(q.dy)), 'step')} to the {direction(q.dx, q.dy)}"
            self.say(f"Signs of {gather.signs_of(q.mineral)} {where}, " + (f"{count(q.depth, 'level')} down." if q.depth > 1 else "close to the surface."))
        herbs: dict = {}
        for hx, hy, species in self._herbs_near(radius):
            herbs.setdefault(species, (hx - self.x, hy - self.y))
        for species, (dx, dy) in list(herbs.items())[:3]:
            where = "right here" if not (dx or dy) else f"{count(max(abs(dx), abs(dy)), 'step')} to the {direction(dx, dy)}"
            self.say(f"{nice(species).capitalize()} grows {where}: {rpg.ITEM_BY_KEY[gather.material_of(species)].name}.")
        told.update(herbs)
        if not found:
            if not seen and not told:
                self.say("The party searches the ground and finds nothing of value.")
            return
        for key, (d, dx, dy) in sorted(found.items(), key=lambda kv: kv[1][0]):
            where = "underfoot" if d < 1 else f"{count(round(d), 'step')} to the {direction(dx, dy)}"
            self.say(f"Found {nice(key)} {where}.")

    def gather(self) -> None:
        if self.busy or self.delve is not None:
            return
        plant = self.plant_at(self.x, self.y)
        if plant is None or gather.material_of(plant.species) is None and not supplies.edible(plant.species):
            near = self._herbs_near()
            if near:                                      # a step or two aside, with the hands on the ground
                self._gathered(gather.pick(self.rpg, near, self.danger_level(), self.cfg.seed, self.clock))
                return
        if plant is None:
            self.say("Nothing grows here that could be gathered. Dig (B) looks for ore below.")
        elif plant.kind in ("tree", "fungus_tree") and gather.material_of(plant.species):
            self._gathered(gather.fell(self.rpg, (self.x, self.y), plant.species, self.cfg.seed, self.clock))
        elif gather.material_of(plant.species):
            self._gathered(gather.pick(self.rpg, self._herbs_near(), self.danger_level(), self.cfg.seed, self.clock))
        elif plant.kind in ("tree", "fungus_tree") and not supplies.edible(plant.species):
            self.say(f"The {nice(plant.species)} is of no use to the party.")
        elif supplies.edible(plant.species):
            before = supplies.portions(self.rpg)
            self.sim.set_actors([(self.x, self.y, 0)])
            self.say(supplies.forage(self.rpg, self.clock))
            self._by_cell = None
            if supplies.portions(self.rpg) > before:
                self.gathered.add((self.x, self.y))
                self.revision += 1
            self.refresh()
        else:
            self.gathered.add((self.x, self.y))
            self.revision += 1
            self.pass_time(5)
            name = nice(plant.species).title()
            self.forage[name] = self.forage.get(name, 0) + 1
            self.refresh()
            self.say(f"{self.character.name} gathers {nice(plant.species)}.")

    def _herbs_near(self, r: int = HERBS_WITHIN) -> list:
        """(x, y, species) of herbs and fibre plants within a few steps, the nearest first."""
        out = []
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                p = self.plant_at(self.x + dx, self.y + dy)
                if p is not None and p.kind not in ("tree", "fungus_tree") and gather.material_of(p.species):
                    out.append((dx * dx + dy * dy, self.wrap(self.x + dx), self.y + dy, p.species))
        return [t[1:] for t in sorted(out)]

    def _gathered(self, take) -> None:
        self.gathered.update(take.used)
        self.quests.gathered([(it.key, n) for it, n, _who in take.items])
        self.revision += 1
        self.pass_time(take.minutes)
        self.refresh()
        self.say(take.text)

    def dig(self) -> None:
        """Mine the ground under the party."""
        if self.busy or self.delve is not None:
            return
        if self.building_at(self.x, self.y) is not None:
            self.say("Nobody digs inside a building or in the street.")
            return
        take = gather.mine(self.rpg, self.world, self.x, self.y, self.mined, self.clock)
        self.mined.update(take.used)
        self.quests.gathered([(it.key, n) for it, n, _who in take.items])
        self.pass_time(take.minutes or 5)
        self.refresh()
        self.say(take.text)

    def open_workshop(self) -> None:
        if self.busy or self.delve is not None:
            return
        self.workshop = Workshop(self)

    def close_workshop(self) -> None:
        self.workshop = None

    def rest(self) -> None:
        """Sleep in the open. Monsters may find the camp."""
        if self.busy:
            return
        if self.delve is not None:
            self.delve_do("camp")
            return
        self.sim.set_actors([(self.x, self.y, 0)])
        night = camp(self.rpg, self.clock, world=self.world, tile=self.tile_xy, danger=self.danger_level(),
                     sim=self.sim, position=(self.x, self.y))
        self._by_cell = None
        for line in night.log:
            self.say(line)
        self.refresh()
        if night.ambush:
            self.fight(list(night.ambush.creatures), "Ambush in the night!" if night.hours else "To arms!", surprised=bool(night.hours))

    # --------------------------------------------------------------- town ----
    def town_here(self):
        return self.book.in_tile(*self.tile_xy)

    def town_distance(self) -> tuple[int, int, int] | None:
        """(steps, dx, dy) to the nearest building of the settlement in this world tile, or None without one."""
        town = self.town_here()
        if town is None:
            return None
        key = (self.x, self.y)
        if self._town_gap[0] != key:                      # a settlement without a layout is reached from anywhere
            self._town_gap = (key, self._gap_to(town.settlement) or (0, 0, 0))
        return self._town_gap[1]

    def _gap_to(self, site_id: int) -> tuple[int, int, int] | None:
        """(steps, dx, dy) from the party to the nearest building of a site; None if it has none."""
        w, best = self.cfg.world_voxels_x, None
        # buildings below the ground count too: some peoples build their inn there
        for st in self.world.structures(site_id):
            if st.kind != "building":
                continue
            x = self.x + (st.x - self.x + w // 2) % w - w // 2 if self.cfg.wrap_x else st.x
            dx = max(x - self.x, 0) + min(x + st.w - 1 - self.x, 0)
            dy = max(st.y - self.y, 0) + min(st.y + st.h - 1 - self.y, 0)
            gap = (max(abs(dx), abs(dy)), dx, dy)
            best = gap if best is None else min(best, gap)
        return best

    def buildings_gap(self) -> tuple | None:
        """(site, steps, dx, dy) to the nearest building of a living place without services in this tile, such as a farm."""
        site = self.site_here(*self.tile_xy)
        if site is None or site.ruined is not None or self.town_here() is not None:
            return None
        gap = self._gap_to(site.id)
        return (site, *gap) if gap is not None else None

    @property
    def town_in_reach(self) -> bool:
        gap = self.town_distance()
        return gap is not None and gap[0] <= TOWN_REACH and self.gate_ahead(self.town_here().settlement) is None

    def shelf(self) -> list[dict]:
        """What the open shop sells. The party pools its gold, so that is what counts as affordable."""
        shop = self.town_shop()
        return shop.listing(self.member, self.rpg) if shop is not None else []

    def open_town(self) -> None:
        if self.busy or self.delve is not None:
            return
        town = self.town_here()
        if town is None:
            gap = self.buildings_gap()
            if gap is None:
                self.say("There is no settlement here. The Journal lists the nearest.")
            else:                                         # a farm or a mine: people, but nothing to buy
                site, steps, dx, dy = gap
                self.say(f"{site.name} is {a(nice(site.kind))} without inn or shops. " + (
                    f"Its buildings are {count(steps, 'step')} {direction(dx, dy)}." if steps > 1 else "Its buildings are right here."))
            return
        steps, dx, dy = self.town_distance()
        if steps > TOWN_REACH:
            self.say(f"{town.name} is too far away: {count(steps, 'step')} {direction(dx, dy)}.")
            return
        gate = self.gate_ahead(town.settlement)
        if gate is not None:
            self.say(f"{town.name} lies behind its wall. The nearest gate is {gate[0]} steps {direction(*gate[1:])}.")
            return
        self.town, self.town_service, self.town_selling = town, "inn" if town.inn else town.shops[0].id, False
        self.book.visit(town)
        self._show_keep()
        self.say(f"The party enters {town.name}.")
        self._look_at_board()

    def _show_keep(self, service: str = "keep") -> None:
        """In a stronghold the yard comes first, where the party hears how things stand; an open door it walked through does, too."""
        if self.keep is not None:
            self.keep_news()
            self.town.inn.free = self.keeps.honoured(self.town.settlement)
            if service != "stone" and (service == "keep" or self.keep["refusal"]):
                self.town_service = "keep"

    def enter(self, town, service: str) -> None:
        """Walk into an inn, a shop or a temple, or step up to the waystone: the town screen opens on that service."""
        self.town, self.town_service, self.town_selling = town, service, False
        self.book.visit(town)
        self._show_keep(service)
        if service == "stone":
            self.open_stone()
            return
        self.say(f"The party enters {self.service_name(town, service)}.")
        self._look_at_board()

    @staticmethod
    def service_name(town, service: str) -> str:
        if service in ("inn", "temple", "school"):
            return getattr(town, service).name
        return next(sh.name for sh in town.shops if sh.id == service)

    # ------------------------------------------------------------- quests ----
    def quest_news(self, q, what: str) -> None:
        """The quest book tells what became of a quest."""
        if what == "paid" and q.kind != "defend":         # what a defence is worth the stronghold has said itself
            self.reputation.paid(q)
        elif what in ("failed", "dropped"):
            self.reputation.lost(q)
        if what == "done" and q.kind != "defend":         # the garrison pays on the walls, and says so
            self.say(f"{q.title}: done. {self.payer_name(q)} pays for it.")
        elif what == "found":
            self.say(f"The party finds {q.name} and three friends, starved but alive. Now lead them out.")
        elif what == "failed":
            self.say(f"{q.title}: too late. The quest is lost.")

    def payer_name(self, q) -> str:
        where = self.world.sites[q.payer].name
        if q.faction in FACTION_BY_KEY and q.kind != LETTER:
            return f"{FACTION_BY_KEY[q.faction].name} in {where}"
        return f"{q.person.split(',')[0]} in {where}" if q.person else \
            f"The garrison of {where}" if q.kind == "defend" else f"The mission hall of {where}"

    def _look_at_board(self) -> None:
        due = self.quests.due(self.town.settlement, self.rpg)
        if due:
            self.say(f"A reward is waiting here: {', '.join(q.title for q in due)}.")
        elif self.callers():
            self.say("Somebody here is looking for help.")

    def notices(self) -> list:
        """What hangs on the board of the open town."""
        return self.quests.board(self.town.settlement, self.rpg) if self.town is not None else []

    def callers(self) -> list:
        """What the people of the open town ask for."""
        return self.quests.people(self.town.settlement, self.rpg) if self.town is not None else []

    def take_quest(self, quest_id) -> None:
        if self.town is None:
            return
        try:
            self.keeps.admit(self.town.settlement)        # any other place gives work to those it does not serve, too
            q = self.quests.take(quest_id)
        except ShopError as err:
            self.say(str(err))
            return
        self.say(f"The party takes a quest: {q.title}." + (f" {count(q.days, 'day')} {'is' if q.days == 1 else 'are'} left for it." if q.days else ""))

    def claim_quest(self, quest_id) -> None:
        """Collect the reward at the board of the open town."""
        if self.town is None:
            return
        q = self.quests.get(quest_id)
        more = self.reputation.bounty(q) if q is not None else 0
        try:
            for line in self.quests.claim(quest_id, self.town.settlement, self.rpg):
                self.say(line)
        except ShopError as err:
            self.say(str(err))
            return
        if more:
            hand_gold(self.rpg, more)
            self.say(f"As a member the party gets {more} gold on top.")
        self.repute_news()
        self._tell_levels()
        self.refresh()

    def drop_quest(self, quest_id) -> None:
        q = self.quests.drop(quest_id)
        if q is not None:
            self.say(f"The party gives up a quest: {q.title}.")
            self.repute_news()

    def meet(self, q) -> None:
        """The party has come to the den of a monster it hunts, or to an animal it looks for."""
        if q.kind == STRAY and not q.species:
            self.say(f"{q.name} sits there, frightened but unhurt, and comes along.")
            self.quests.beaten(q)
            return
        self.encounters += 1
        seed = hash((self.cfg.seed, self.x, self.y, self.encounters)) & 0x7FFFFFFF
        self.battle = combat.Battle.of(self.rpg, self.quests.encounter(q, self.rpg, seed, self.clock.darkness), indoors=False)
        self.battle.quest = q
        self.say(f"{q.name} comes out of its den!" if q.kind == HUNT else f"{q.name} is there, and something has cornered it!")
        self.battle_events(self.battle.opening())

    def quest_state(self, q) -> str:
        """Where a quest stands and where to go next, in one line."""
        payer = self.world.sites[q.payer]
        if q.kind == "defend" and q.giver in self.keeps.holds:
            way = self.quests.way(self.tile_xy, q.tile)
            return self.keeps.report(q.giver)["text"] + (f" Go {way}." if way else " The party is there.")
        have = self.quests.carried(q, self.rpg) if q.kind in GOODS else 0
        if q.kind != LETTER and self.quests.ready(q, self.rpg):
            return ("Done. " if q.done else f"The party has all {q.count}. ") + "Collect the reward " + (
                f"from {q.person.split(',')[0]} in" if q.person else f"at the hall of {FACTION_BY_KEY[q.faction].called} in"
                if q.faction in FACTION_BY_KEY and q.kind != LETTER else "at the mission hall of") + f" {self._whereabouts(payer)}."
        text = f"{have} of {q.count} {'gathered' if q.kind in (ORE, PLANTS) else 'in the packs'}. " if q.kind in GOODS else "Found. Lead them out. " if q.kind == RESCUE and q.progress \
            else f"{q.progress} of {q.count} {'slain' if q.kind == CULL else 'done'}. " if q.count > 1 and q.kind != RESCUE else ""
        if q.kind in (ORE, PLANTS) and q.tile == self.tile_xy:
            return text + ("Search (F) shows where to dig (B)." if q.kind == ORE else "Search (F) shows what grows here, Gather (G) picks it.")
        if q.kind in (HUNT, STRAY) and q.tile == self.tile_xy and self.delve is None and self.journey is None:
            steps, dx, dy = self.quests.gap(q, self.x, self.y)
            text += f"{'The den' if q.kind == HUNT else q.name} is {count(steps, 'step')} {direction(dx, dy)}."
        elif q.dungeon is not None and q.tile == self.tile_xy:
            near = self.dungeons.entrance(self.world.sites[q.dungeon])
            w = self.cfg.world_voxels_x
            dx = (near[0] - self.x + w // 2) % w - w // 2 if self.cfg.wrap_x else near[0] - self.x
            dy = near[1] - self.y
            text += ("" if q.progress else f"Look on floor {q.depth}.") if self.delve is not None else f"The entrance is {count(max(abs(dx), abs(dy)), 'step')} {direction(dx, dy)}."
        else:
            way = self.quests.way(self.tile_xy, q.tile)
            text += f"Go {way}." if way else "Hand it in at the mission hall." if q.kind == LETTER else "The party is there."
        return text

    def raise_dead(self, index: int) -> None:
        """Have the priests of the open town call a fallen member back to life."""
        if self.town is None or self.town.temple is None:
            return
        try:
            self.reputation.admit(self.town.temple)
            self.say(self.town.temple.raise_dead(self.rpg, self.rpg.members[index]).text)
            self._served()
        except ShopError as err:
            self.say(str(err))
        self.refresh()

    def lesson(self, skill: str) -> None:
        """A master of the open town teaches the active member."""
        if self.town is None or self.town.school is None or self.member is None:
            return
        try:
            self.reputation.admit(self.town.school)
            self.say(self.town.school.teach(self.rpg, self.member, skill).text)
        except ShopError as err:
            self.say(str(err))
        self.refresh()

    def trainer_hint(self, skill: str) -> str:
        """Where the nearest master of a skill lives."""
        tx, ty = self.tile_xy
        found = teachers_of(self.world, skill, (tx, ty))
        if not found:
            return "nobody in this world teaches it"
        return self._whereabouts(found[0])

    def trial_hint(self, skill: str) -> str:
        """Where the next tier above Grandmaster is earned, and how."""
        t = self.member.next_tier(skill)
        site = trial_site(self.world, skill, t.key, self.tile_xy)
        if site is None:
            return "this world holds no trial for it"
        deed = "slay the last boss and meditate in its hall" if t.key == "legendary" \
            else "meditate in the hall of the last boss and beat its spirit"
        return f"{deed}. Dungeon of {self._whereabouts(site)}"

    def tiles_to(self, s) -> int:
        """World tiles from the party to a site."""
        dx = abs(s.x - self.tile_xy[0])
        return max(min(dx, self.cfg.width - dx) if self.cfg.wrap_x else dx, abs(s.y - self.tile_xy[1]))

    def _whereabouts(self, s) -> str:
        tx, ty = self.tile_xy
        dx = s.x - tx
        if self.cfg.wrap_x:
            dx = (dx + self.cfg.width // 2) % self.cfg.width - self.cfg.width // 2
        far = max(abs(dx), abs(s.y - ty))
        return f"{s.name}, " + (f"{count(far, 'tile')} {direction(dx, s.y - ty)}" if far else "right here")

    # ---------------------------------------------------------- waystones ----
    def stone_here(self) -> Waystone | None:
        """The waystone the party can lay hands on: that of the open town, or the one it stands at."""
        if self.stone is not None:
            return self.stone
        if self.town is not None:
            return self.stones.of(self.town.settlement)
        if self.delve is not None or self.journey is not None or self.creation is not None:
            return None
        return self.stones.near(self.x, self.y)

    def feel_stones(self) -> None:
        """Touch a stone the party has come close to, or feel the hum of one in the wild."""
        stone = self.stones.near(self.x, self.y)
        if stone is not None:
            self._touch(stone)
            return
        hum = self.stones.sense(self.x, self.y)
        if hum is not None and hum[0].id not in self._hummed:
            self._hummed.add(hum[0].id)
            self.say(f"A low hum hangs in the air. It comes from the {direction(*hum[2:])}, about {count(hum[1], 'step')} away.")

    def _touch(self, stone: Waystone) -> None:
        if self.stones.touch(stone):
            self.say(f"The party touches {stone.called}. From now on it can come back here from any array stone.")

    def step_up(self) -> None:
        """The Enter key: to the waystone within reach, or else down into the dungeon."""
        if self.busy or self.delve is not None or self.mode != "local":
            return
        stone = self.stones.near(self.x, self.y)
        if stone is None:
            self.enter_dungeon()
        elif stone.wild:
            self.stone = stone
            self._touch(stone)
        else:
            self.enter(self.book.at(stone.site), "stone")

    def open_stone(self) -> None:
        """Walk up to the stone of the open town."""
        stone = self.stones.of(self.town.settlement) if self.town is not None else None
        if stone is not None:
            self.town_service = "stone"
            self._touch(stone)

    def leave_stone(self) -> None:
        self.stone = None

    def stone_rows(self) -> list[dict]:
        """Where the party can go from the stone it stands at."""
        here = self.stone_here()
        return self.stones.destinations(here, self.rpg) if here is not None else []

    def leap(self, stone_id: str) -> None:
        """Pay the toll and go to another stone."""
        here = self.stone_here()
        if here is None or not self.settled:
            return
        b = self.stones.by_id(stone_id)
        if b is not None and self.on_wait is not None and len(self._missing(self.frontier.cell_of(*b.position))) > 2:
            self.on_wait("The land ahead takes shape ...")
        try:
            leap = self.stones.travel(self.rpg, here, stone_id)
        except ShopError as err:
            self.say(str(err))
            return
        self.x, self.y = leap.position
        self.town = self.stone = self.inside = self.cursor = None
        self.mode = "local"
        self.book.arrive(*self.tile_xy)
        self._by_cell = None
        self.grace = 6
        for line in leap.log:
            self.say(line)
        self.keep_news()
        self.refresh()

    def leave_town(self) -> None:
        if self.town is not None:
            self.say(f"The party leaves {self.town.name}.")
            self.town = None
            self._by_cell = None
            self.refresh()

    def town_shop(self):
        return next((sh for sh in self.town.shops if sh.id == self.town_service), None) if self.town else None

    def wakes_in_the_dark(self) -> int | None:
        """Hour at which a guest who lies down now would wake, if that is no hour to set out; else None."""
        hour = self.town.inn.wakes_at(self.clock) if self.town is not None else 12
        return hour if hour >= 20 or hour < 5 else None

    def ailments(self, room: str = "") -> list[str]:
        """Whom a rest will not heal, and why; a room of the inn may cure it first."""
        return [ailment_text(m, c) for m, c in ailing(self.rpg, ROOMS[room].cures if room else ()) if m.hp < m.max_hp]

    def stay(self, room: str, until_morning: bool = False) -> None:
        """Take a room at the inn for the night."""
        if self.town is None:
            return
        try:
            self.reputation.admit(self.town.inn)
            if self.town.inn.price(room, self.rpg) <= self.party_gold():
                self._served()                            # before the night, in which a rider may come
            night = self.town.inn.stay(self.rpg, self.clock, room, until_morning=until_morning)
        except (ShopError, ValueError) as err:
            self.say(str(err))
            return
        for line in night.log:
            self.say(line)
        self.refresh()

    def quarter_line(self, site_id: int) -> str:
        """Who lives in the quarter of the half peoples of a town, and how the town treats them."""
        s = self.world.sites[site_id]
        who = listing([f"{n} {RACE_BY_KEY[r].name}" for r, n in halves_of(s).items()])
        return f"{who} live here, " + ("looked down on by the rest of the town." if s.quarter == "low" else "on good terms with the rest of the town.") \
            + f" Reputation here: {round(self.reputation.quarter(site_id)):+d}."

    @property
    def in_quarter(self) -> bool:
        """The party stands in a house of the half peoples' quarter, or trades at its market."""
        shop = self.town_shop()
        if shop is not None:
            return bool(shop.quarter)
        st = self.building_at(self.x, self.y) if self.town is None and self.delve is None else None
        return st is not None and st.quarter

    def trade(self, key: str) -> None:
        """Buy from the open shop, or sell to it, for the active character."""
        shop = self.town_shop()
        if shop is None:
            return
        try:
            self.reputation.admit(shop)
            deal = shop.sell if self.town_selling else shop.buy
            self.say(deal(self.rpg, self.member, key).text)
            self._served()
        except ShopError as err:
            self.say(str(err))
        self.refresh()

    @property
    def has_trophies(self) -> bool:
        return any(row["kind"] == "trophy" for m in self.rpg.members for row in m.sheet()["inventory"])

    def sell_trophies(self) -> None:
        """Sell every pelt, fang and shell of the whole party to the open shop."""
        shop = self.town_shop()
        if shop is None:
            return
        try:
            self.reputation.admit(shop)
            for receipt in shop.sell_trophies(self.rpg, self.quests.wanted()):
                self.say(receipt.text)
            self._served()
        except ShopError as err:
            self.say(str(err))
        self.refresh()

    def supplies_text(self) -> str:
        """What the packs hold for nights outside, such as "12 portions, 2 nights"."""
        return supplies.text(self.rpg)

    def camp_hint(self) -> str:
        """For the camp button: how many nights the supplies last."""
        if self.delve is None and self.followers():
            return "hunted"
        n = math.floor(supplies.nights(self.rpg))
        return f"R · {n}x" if n else "R · short" if supplies.portions(self.rpg) else "R · none"

    def party_gold(self) -> int:
        return total_gold(self.rpg)

    def wait(self) -> None:
        if self.busy or self.delve is not None:
            return
        self.pass_time(10)
        self.say("The party waits a while.")

    def attack(self) -> None:
        if self.busy or self.delve is not None or self.mode != "local":
            return
        near = [t for t in self.creatures_near(1) if t[0] > 0] or self.creatures_near(0)
        if not near:
            self.say("No creature within reach. Step next to one first.")
            return
        self.start_battle(near[0][3])

    @property
    def hands_free(self) -> bool:
        """Outside a fight, on the map or while the town or waystone screen is open: time for a spell or a potion."""
        return not self.occupied or not self.over and self.battle is None and (self.town is not None or self.stone is not None)

    def cast(self) -> None:
        """Cast the spell picked in the Spellbook tab, outside a fight."""
        if not self.hands_free:
            return
        c, m = self.character, self.member
        if not c.spells:
            self.say(f"{c.name} knows no spells.")
            return
        chosen = c.spells[min(self.selected_spell, len(c.spells) - 1)]
        spell = rpg.SPELL_BY_KEY[chosen.key]
        if spell.hostile:
            self.say(f"{spell.name} can only be cast in battle.")
            return
        if m.spell_points(spell.realm) < spell.cost:
            self.say(f"{c.name} lacks the {spell.realm} points for {spell.name}.")
            return
        hurt = min((p for p in self.rpg.members if p.alive), key=lambda p: p.hp / max(1, p.max_hp), default=m)
        if self.delve is not None:                        # below, some spells act on the dungeon itself
            try:
                notes = self.delve.cast(m, spell.key, 1, hurt)
            except ValueError as err:
                self.say(_sentence(err))
                return
            self.delve_notes(notes)
            return
        try:
            events = rpg.cast_outside_combat(m, spell, 1, target=hurt, party=self.rpg)
        except ValueError as err:
            self.say(str(err).capitalize() + ".")
            return
        self.pass_time(1)
        for e in events:
            if e.kind == "utility":
                self.say(f"{chosen.description.capitalize()}.")
            elif e.text:
                self.say(e.text)
        self.refresh()

    def use(self) -> None:
        """Equip or put away the item picked in the Inventory tab, or use it up (potions, scrolls)."""
        if not self.hands_free:
            return
        c, m = self.character, self.member
        if not c.inventory:
            self.say(f"{c.name} carries nothing.")
            return
        item = c.inventory[min(self.selected_item, len(c.inventory) - 1)]
        if not item.key:
            self.say(f"{c.name} turns the {item.name} over. Nothing happens.")
        elif item.kind == "ammo":
            try:
                m.load_ammo(item.key)
                self.say(f"{c.name} will shoot the {item.name} from now on.")
            except ValueError as err:
                self.say(_sentence(err))
        elif item.equipped:
            try:
                m.unequip(item.slot.lower())
                self.say(f"{c.name} puts away the {item.name}.")
            except ValueError as err:                    # cursed things stay on
                self.say(_sentence(err))
        elif item.slot:
            try:
                m.equip(item.key)
                self.say(f"{c.name} equips the {item.name}.")
            except ValueError as err:
                self.say(_sentence(err))
        elif item.kind == light.KIND:                     # this one, not the best one
            self._kindle(item.key, self.delve is not None and self.delve.smothered)
            self._light_changed()
        elif not item.usable:
            self.say(f"{c.name} cannot do anything with the {item.name} here.")
        else:
            alive = [p for p in self.rpg.members if p.alive]
            if rpg.ITEM_BY_KEY[item.key].effect == "mana":      # the drinker, if a caster; else whoever is driest
                pool = {id(p): [sum(v[k] for v in self.party[n].spell_points.values()) for k in (0, 1)]
                        for n, p in enumerate(self.rpg.members)}
                casters = [p for p in alive if pool[id(p)][1] > 0]
                to = m if m in casters else min(casters, key=lambda p: pool[id(p)][0] / pool[id(p)][1], default=m)
            elif item.kind == "treasure":                       # the bearer decides by carrying it
                to = m
            else:
                to = min(alive, key=lambda p: p.hp / max(1, p.max_hp), default=m)
            if self.delve is not None:
                try:
                    notes = self.delve.use_item(m, item.key, to)
                except ValueError as err:
                    self.say(_sentence(err))
                    return
                self.say(f"{c.name} uses the {item.name}.")
                self.delve_notes(notes)
                return
            try:
                events = rpg.use_item(m, item.key, target=to, party=self.rpg)
            except ValueError as err:
                self.say(_sentence(err))
            else:
                self.pass_time(1)
                self.say(f"{c.name} uses the {item.name}.")
                for e in events:
                    if e.text:
                        self.say(e.text)
        self.refresh()

    def toggle_map(self) -> None:
        if self.busy or self.delve is not None:
            return
        self.mode = "world" if self.mode == "local" else "local"
        if self.mode == "world":
            self.world_cursor = self.tile_xy
            self.say("World map. Click a tile to inspect it, then Travel to go there.")

    def travel(self) -> None:
        """Set out for the tile picked on the world map, or walk on after a halt on the road."""
        if self.journey is not None:
            if not self.occupied:
                self._walk_on()
            return
        if self.busy or self.delve is not None:
            return
        if self.mode != "world" or self.world_cursor is None:
            self.say("Open the world map and pick a destination first.")
            return
        try:
            route = plan_route(self.world, self.tile_xy, self.world_cursor, level=self.party_level())
        except TravelError as err:
            self.say(str(err))
            return
        if not route.legs:
            self.mode = "local"
            self.say("The party is there already.")
            return
        if not any(m.can_act for m in self.rpg.members):
            self.say("Nobody can walk.")
            return
        fast = [f for f in self.followers() if f.nature == "hunter" and f.pace >= 1]
        if fast:                                          # the road does not shake off who is as fast as the party
            self.mode = "local"
            self.fight(fast[0].creatures, "Before the party is on the road, its hunters catch up!")
            return
        self.say(f"The party sets out for {self.place_name(self.world_cursor)}: {route.describe(self.clock)}.")
        self.sim.set_actors([])
        self.journey = Journey(self.world, self.rpg, self.clock, route, self.frontier)
        self._walk_on()

    def _walk_on(self) -> None:
        """On along the road, until the party arrives or something stops it."""
        stop = self.journey.go()
        self._by_cell = None
        for line in stop.log:
            self.say(line)
        self.refresh()
        if stop.kind == "encounter":
            self.fight(stop.creatures, "The camp is raided!" if stop.at_night else "To arms!",
                       surprised=stop.at_night)
        else:
            self._leave_road(stop.tile)

    def halt(self) -> None:
        """End the journey where the party stands now."""
        if self.journey is not None and not self.occupied:
            self.say("The party leaves the road here.")
            self._leave_road(self.journey.stop().tile)

    def _leave_road(self, tile: tuple[int, int]) -> None:
        journey, self.journey = self.journey, None
        path = journey.route.path
        # where a tile has no dry ground near its middle, the party stays in the last one on the way that has
        for t in reversed(path[:path.index(tile) + 1]):
            if self.place_in_tile(*t):
                break
        self.mode, self.cursor, self.world_cursor = "local", None, None
        self.crossed("travel")
        self.book.arrive(*self.tile_xy)                   # counts as a visit
        self.refresh()
        self.say(f"The party is in {self.place_name()}.")
        self.feel_stones()

    def route_note(self) -> tuple[str, bool] | None:
        """For the world map: the way to the picked tile in words, and whether there is one."""
        if self.journey is not None:
            return f"On the road: {count(math.ceil(self.journey.remaining), 'hour')} to go.", True
        if self.world_cursor is None or self.world_cursor == self.tile_xy:
            return None
        key = (self.tile_xy, self.world_cursor, round(self.party_level()))
        if self._route_note[0] != key:
            try:
                route = plan_route(self.world, *key[:2], level=self.party_level())
                worst = max(route.path[1:], key=lambda t: self.world.fields["wild_level"][t[1], t[0]], default=self.tile_xy)
                tier, fine = int(self.world.fields["danger"][worst[1], worst[0]]), self.zone_note(worst)[1]
                note = f", through danger {tier} at worst.", fine, route
            except TravelError as err:
                note = str(err), False, None
            self._route_note = key, note
        words, fine, route = self._route_note[1]
        if route is not None:                             # the nights depend on the hour, so they are not kept with the note
            words = route.describe(self.clock).capitalize() + words
        need, have = (route.supplies(self.rpg, self.clock), supplies.portions(self.rpg)) if route is not None else (0, 0)
        if need:                                          # not kept with the note: the packs change
            words += f" The nights take {need} supplies, the party has {have}."
        return words, fine and have >= need


# action of a dungeon -> (button, hotkey)
DELVE_ACTIONS = {"search": ("Search", "f"), "camp": ("Camp", "r"), "inspect chest": ("Inspect", "i"), "open chest": ("Open", "o"),
                 "disarm chest": ("Disarm", "x"), "pick lock": ("Pick lock", "p"), "force lock": ("Force lock", "b"),
                 "drink": ("Drink", "q"), "disarm trap": ("Clear trap", "z"), "pick door": ("Pick door", "j"),
                 "force door": ("Force door", "h"), "meditate": ("Meditate", "m"), "harvest": ("Gather", "n"),
                 "portal": ("Portal out", "g"), "ascend": ("Stairs up", "e"), "descend": ("Go down", "e")}


# spell made for dungeons -> (button, hotkey)
DELVE_SPELLS = {"detect_secret": ("Detect", "t"), "knock_knock": ("Knock", "k"), "divine_trap": ("Divine", "y"),
                "levitate": ("Levitate", "l")}


def road_actions() -> list[Action]:
    """The buttons during a halt on a journey."""
    return [Action("travel", "Travel on", "t", Game.travel), Action("halt", "Stop here", "x", Game.halt),
            Action("cast", "Cast", "c", Game.cast), Action("use", "Use", "u", Game.use),
            Action("level", "Level up", "v", Game.open_levelup), Action("take", "Pick up", ",", Game.pick_up)]


def delve_actions(game: Game) -> list[Action]:
    """The buttons in a dungeon: what can be done on this spot, then what the characters can always do."""
    if game.delve_ask is not None:                        # who should try? best first
        rows = game.delve.odds(game.delve_ask)
        return [Action("who", r["who"], str(k + 1), lambda g, n=r["who"]: g.delve_try(n), f"{k + 1}: {r['chance']} %")
                for k, r in enumerate(rows)] + [Action("back", "Back", "backspace", lambda g: setattr(g, "delve_ask", None), "BKSP")]
    out = []
    for key in game.delve.actions():
        label, hotkey = DELVE_ACTIONS.get(key, (key.capitalize(), ""))
        out.append(Action(key, label, hotkey, lambda g, key=key: g.delve_do(key), game.camp_hint() if key == "camp" else ""))
    best: dict[str, dict] = {}                            # the spells that help here, each by its strongest caster
    for row in game.delve.spells():
        if row["useful"] and row["power"] > best.get(row["spell"], {"power": 0})["power"]:
            best[row["spell"]] = row
    out += [Action("spell", *DELVE_SPELLS.get(r["spell"], (r["name"], "")), lambda g, r=r: g.delve_spell(r),
                   " · ".join(t for t in (DELVE_SPELLS.get(r["spell"], ("", ""))[1].upper(), r["who"]) if t))
            for r in best.values()]
    if game.on_ground():
        out.append(Action("take", "Pick up", ",", Game.pick_up))
    return out + [Action("cast", "Cast", "c", Game.cast), Action("use", "Use", "u", Game.use),
                  Action("level", "Level", "v", Game.open_levelup), Action("light", "Light", "0", Game.toggle_light, game.light_hint)]


def default_actions() -> list[Action]:
    """The buttons of the action panel, in display order."""
    A = Action
    return [A("look", "Look", "l", Game.look), A("search", "Search", "f", Game.search),
            A("gather", "Gather", "g", Game.gather), A("dig", "Dig", "b", Game.dig), A("rest", "Camp", "r", Game.rest),
            A("attack", "Attack", "k", Game.attack), A("cast", "Cast", "c", Game.cast),
            A("use", "Use", "u", Game.use), A("wait", "Wait", ".", Game.wait),
            A("map", "World", "m", Game.toggle_map), A("travel", "Travel", "t", Game.travel),
            A("enter", "Enter", "e", Game.step_up),
            A("level", "Level", "v", Game.open_levelup), A("town", "Town", "n", Game.open_town), A("craft", "Craft", "h", Game.open_workshop), A("light", "Light", "0", Game.toggle_light),
            A("take", "Pick up", ",", Game.pick_up), A("beasts", "Beasts", "p", Game.tell_beasts)]
