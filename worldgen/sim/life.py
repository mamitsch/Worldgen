"""Life simulation of the active cells: grazing herds, hunting predators, roaming monsters.

The generator answers "who lives here?" and is a pure function of the seed.
This module answers "where are they now?". It owns everything that changes
and never writes to the world or to an area, so a cell can be regenerated at
any time and still looks as it did on day one.

Two layers work together:

* a **cellular automaton** on a coarse grid (one sim cell = ``GRID`` voxels a
  side) that covers all active cells. It carries three fields. *Forage* grows
  back towards what the vegetation of the land allows and spreads from grown
  neighbours into bare ground. *Prey scent* and *threat scent* are laid by
  the animals, spread to the neighbouring sim cells and fade.
* the **creatures** themselves. Each tick every creature looks at the nine
  voxel columns around it and takes the best one: grazers walk up the forage
  and down the threat scent, hunters walk up the prey scent, everything stays
  within its roam range around its home, packs hold together, and whoever
  notices the party flees from it or comes for it, as its temper says.

"Cell" here means what it means everywhere in this project: a start area.
Only activated cells are simulated. Creatures walk freely between active
cells that touch; the border to an inactive cell is a wall for them. A cell
that is deactivated falls asleep with everything that is in it at that
moment and wakes up unchanged.

Nothing is random in the usual sense: every decision is a hash of (seed,
creature, tick), so the same calls give the same world on any machine.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from heapq import heappop, heappush

import numpy as np

from ..core import _lattice, mix
from ..data import behavior as B
from ..data import fauna as A
from ..data.aspects import aspect_of
from ..model import Creature, World

GRID = 4                                   # voxels per side of one automaton cell
LAND, WATER, AIR = 0, 1, 2                 # domains; 3, 4, 5 = floor of cavern layer 1, 2, 3
N_DOMAINS = 6
_DX = np.array([0, 1, 1, 0, -1, -1, -1, 0, 1])     # stay, then the eight neighbours clockwise from east
_DY = np.array([0, 0, 1, 1, 1, 0, -1, -1, -1])
_STEP = np.hypot(_DX, _DY)
_DIET = {B.NONE: 0, B.GRAZER: 1, B.HUNTER: 2}
_TEMPER = {B.NEUTRAL: 0, B.SHY: 1, B.HOSTILE: 2}
MOODS = ("rest", "wander", "graze", "flee", "hunt", "chase", "return")
_REST, _WANDER, _GRAZE, _FLEE, _HUNT, _CHASE, _RETURN = range(7)


@dataclass(frozen=True)
class SimConfig:
    """Knobs of the life simulation. The per-creature numbers live in ``data/behavior.py``."""
    seed: int | None = None             # None = the seed of the world
    # --- how much creatures roam ---
    roam_scale: float = 1.0             # multiplies the roam range of every creature
    monster_roam_scale: float = 1.0     # multiplies the roam range of everything that is not ordinary wildlife
    pace_scale: float = 1.0             # multiplies how often creatures move
    overrides: dict = field(default_factory=dict)   # species or kind -> Behavior, or -> roam range in voxels
    minutes_per_tick: float = 1.0       # game time one tick stands for, see ``LifeSim.advance``
    off_hours_pace: float = 0.25        # pace of a day creature at night and of a night creature by day, times this
    off_hours_senses: float = 0.5       # how far it notices the party outside its hours, times this
    climb: int = 2                      # z-levels a walking creature can step up or down
    # --- the automaton ---
    forage_growth: float = 0.02         # share of the missing forage that grows back per tick
    forage_bite: float = 0.12           # forage a grazer eats per tick
    forage_relief: float = 0.03         # hunger a full bite takes away
    scent_spread: float = 0.6           # share of a scent that moves to the neighbouring sim cells per tick
    scent_fade: float = 0.94            # share of a scent that is left after a tick
    # --- needs ---
    hunger_rate: float = 0.004          # hunger gained per tick (0 = full, 1 = starving)
    predation: bool = True              # hunters kill grazers
    hunt_hunger: float = 0.5            # hunger at which a hunter starts to hunt
    hunt_success: float = 0.5           # chance per tick that a hunter next to its prey kills it
    breeding: bool = True               # well-fed grazers refill their pack up to the size it was generated with
    respawn_days: float = 3.0           # days after its last loss until a beaten pack is back (0 = never)
    respawn_days_start: float = 1.0     # the same in a start cell, where a new party lives on the weak packs
    respawn_distance: float = 30.0      # voxels from every actor a pack must be to come back: out of sight
    birth_rate: float = 0.006           # chance per tick for a well-fed grazer in a pack below full size
    # --- on the trail of the party ---
    hunt_minutes: float = 1440.0        # game time a hunter stays on the trail
    follow_minutes: float = 60.0        # the same for normal and territorial creatures, which also keep to their range
    head_start: float = 6.0             # minutes the party has before followers set out
    lost_at: float = 60.0               # voxels between them at which a hunter has lost the trail
    pace_per_speed: float = 0.06        # steps per minute a hunter is faster for every point of speed above the party's
    calm_minutes: float = 120.0         # how long a creature that let the party go leaves it alone
    heal_hours: float = 12.0            # hours in which the worst wound closes
    unfit: dict = field(default_factory=lambda: {B.NORMAL: 0.5, B.TERRITORIAL: 0.6, B.TIMID: 0.0, B.STALKER: 2.0})
    # ^ how badly hurt a creature may be and still go for the party, by nature
    overawed_levels: int = B.OVERAWED_LEVELS     # monsters other than hunters this far below the party start no fight; 0 = off
    # --- who joins a fight ---
    join_packs: int = 2                 # most packs in one fight on open land; the others stay and leave the party alone
    join_foes: int = 12                 # most creatures in it


@dataclass
class LiveCreature(Creature):
    """A creature as the simulation sees it now. Same fields as the generator's, plus its state."""
    uid: int = 0                        # stable identity for the lifetime of the creature
    home: tuple[int, int] = (0, 0)      # global voxel column it roams around
    roam: int = 0                       # voxels it strays from home
    hunger: float = 0.0
    mood: str = "rest"                  # rest | wander | graze | flee | hunt | chase | return
    temper: str = B.NEUTRAL             # shy | neutral | hostile
    active: str = B.ANY                 # day | night | any
    awake: bool = True                  # False outside its hours
    nature: str = B.NORMAL              # timid | normal | hunter | territorial
    hurt: float = 0.0                   # 0 = healthy, 1 = almost dead
    follows: bool = False               # it is on the trail of the party
    attacks: bool = False               # it goes for the party where it meets it


@dataclass
class Followers:
    """A pack on the trail of the party, see ``LifeSim.followers``."""
    group: str
    nature: str
    distance: float                     # voxels from the party to the nearest of them
    pace: float                         # steps per minute: 1 is as fast as the party
    creatures: list

    @property
    def uids(self) -> list[int]:
        return [c.uid for c in self.creatures]


@dataclass
class _Cell:
    key: tuple[int, int, int, int]      # region tiles: rx, ry, width, height
    level: float
    x0: int                             # global voxel origin (x not wrapped into the map, as the area gave it)
    y0: int
    stand: np.ndarray                   # (6, nx, ny) z a creature of that domain is at in a column, -1 = cannot be there
    depth: np.ndarray                   # (nx, ny) water voxels above the bed
    capacity: np.ndarray                # automaton grid: forage the land can carry
    fields: dict                        # automaton fields of this cell while it is not on the canvas
    haven: object = None                # tame land the area was calculated with (stages.fauna.Haven)
    wall: np.ndarray | None = None      # (nx, ny) an intact town wall stands here: nothing on foot steps onto it
    lx: int = 0                         # origin on the canvas
    ly: int = 0


@dataclass
class _Asleep:
    """A sleeping cell of a loaded game. Its ground is worked out again when it wakes, not before."""
    key: tuple[int, int, int, int]
    level: float
    fields: dict
    haven: object = None


_AGENT_FIELDS = (("uid", np.int64), ("sp", np.int32), ("gx", np.int64), ("gy", np.int64), ("uz", np.float64),
                 ("dom", np.int8), ("lift", np.int8), ("hx", np.int64), ("hy", np.int64), ("hunger", np.float64),
                 ("heading", np.int8), ("pack", np.int32), ("mood", np.int8), ("slot", np.int64),
                 ("lv", np.int16),           # lv: level of a creature that is not of its species' level, else 0
                 ("hurt", np.float64), ("calm", np.float64), ("trail", np.float64))   # wounds; times until which it
#                                              leaves the party alone, and is on its trail
_SPEED: dict[str, int] = {}                # species -> speed in a fight
_DAY = 24 * 60
_DETOUR = 64                               # voxels beside the straight way home that are searched for a way around a wall
_RESPAWN_CHECK = 30                        # game minutes between two looks for packs that are due


def _empty_agents() -> dict:
    return {k: np.zeros(0, dtype=t) for k, t in _AGENT_FIELDS}


class LifeSim:
    """The moving state of the active cells of one world.

    >>> sim = LifeSim(world)
    >>> cell = sim.activate(rx, ry, 4, 4, level=1)     # same arguments as world.area
    >>> sim.set_actors([(party_x, party_y, 0)])
    >>> events = sim.step()
    >>> sim.creatures()                                # where everything is now
    """

    def __init__(self, world: World, config: SimConfig | None = None):
        self.world = world
        self.config = config or SimConfig()
        self.seed = mix(world.config.seed if self.config.seed is None else self.config.seed, "life")
        self.tick = 0
        self.night = False                 # set by ``set_night`` or ``advance``; night creatures wake, day creatures rest
        self._minutes = 0.0
        self.time = 0.0                    # game minutes lived through, also those not simulated tick by tick
        self._origin: dict[tuple, dict] = {}      # cell -> its creatures as generated: what a beaten pack comes back as
        self._losses: dict[int, float] = {}       # pack -> time of its last loss, while members are missing
        self.cells: dict[tuple, _Cell] = {}
        self.dormant: dict[tuple, tuple[_Cell, dict]] = {}
        self.actors: list[tuple[int, int, int]] = []
        self.party_speed = 10.0            # of the actors, for hunters on their trail
        self.party_level = 1.0             # ... for monsters that know better than to attack them
        self._a = _empty_agents()
        self._packs: list[str] = []
        self._aspects: dict[tuple[str, str], str] = {}
        self._pack_size: list[int] = []            # members the generator gave each pack: births refill up to this
        self._pack_ix: dict[str, int] = {}
        self._species = [c.key for c in A.FAUNA]
        self._sp_ix = {k: i for i, k in enumerate(self._species)}
        self._tables()
        self._canvas(())

    # ------------------------------------------------------------ config ----
    def behavior(self, species: str) -> B.Behavior:
        """Behaviour of a species after the overrides and scales of the config."""
        cfg, c = self.config, A.BY_KEY[species]
        b = B.behavior_of(species)
        o = cfg.overrides.get(species, cfg.overrides.get(c.kind))
        if isinstance(o, B.Behavior):
            b = o
        elif o is not None:
            b = B.replace(b, roam=int(o))
        scale = cfg.roam_scale * (1.0 if c.benign else cfg.monster_roam_scale)
        return B.replace(b, roam=int(round(b.roam * scale)), pace=min(1.0, b.pace * cfg.pace_scale))

    def _tables(self) -> None:
        bs = self._behaviors = [self.behavior(k) for k in self._species]
        self._t_level = np.array([A.BY_KEY[k].level for k in self._species], dtype=np.float64)
        self._t_roam = np.array([b.roam for b in bs], dtype=np.float64)
        self._t_pace = np.array([b.pace for b in bs])
        self._t_diet = np.array([_DIET[b.diet] for b in bs])
        self._t_temper = np.array([_TEMPER[b.temper] for b in bs])
        self._t_senses = np.array([b.senses for b in bs], dtype=np.float64)
        self._t_chase = np.array([b.chase for b in bs], dtype=np.float64)
        self._t_herd = np.array([b.herd for b in bs])
        self._t_nature = np.array([B.nature_of(k) for k in self._species])
        self._t_unfit = np.array([self.config.unfit[k] for k in self._t_nature.tolist()])
        self._t_active = np.array([{B.ANY: 0, B.DAY: 1, B.NIGHT: 2}[b.active] for b in bs])

    def configure(self, config: SimConfig) -> None:
        """Change the knobs of a running simulation, for example how far monsters roam."""
        self.config = config
        self._tables()

    # ------------------------------------------------------------- cells ----
    def activate(self, rx: int, ry: int, width: int | None = None, height: int | None = None,
                 level: float | None = None, area=None) -> tuple:
        """Start simulating a cell. Arguments as for ``world.area``; pass ``area`` if it is already computed.

        Returns the key of the cell. A cell that was active before wakes up as it fell asleep.
        """
        wc = self.world.config
        if area is not None:
            rx, ry, width, height = area.rx, area.ry, area.width, area.height
        width = width or wc.embark_size
        height = height or width
        key = (rx % wc.region_width if wc.wrap_x else rx, ry, width, height)
        if key in self.cells:
            return key
        for other in list(self.cells) + list(self.dormant):
            if other != key and _overlap(other, key, wc):
                raise ValueError(f"cell {key} overlaps the cell {other}")
        self._stash()
        if key in self.dormant:
            cell, agents = self.dormant[key]
            if isinstance(cell, _Asleep):
                fields, area = cell.fields, self.world.area(*key, level=cell.level, haven=cell.haven)
                cell = self._derive(key, area)
                cell.fields = fields
                self._recall(key, cell, area)
            del self.dormant[key]
        else:
            area = area if area is not None else self.world.area(rx, ry, width, height, level)
            cell = self._derive(key, area)
            agents = self._adopt(cell, area)
            self._origin[key] = {k: v.copy() for k, v in agents.items()}
        self.cells[key] = cell
        self._canvas(self.cells.values())
        self._add(agents)
        return key

    def deactivate(self, key: tuple) -> None:
        """Stop simulating a cell. Everything in it sleeps until the cell is activated again."""
        cell = self.cells[key]
        self._stash()
        a = self._a
        lx, ly = self._local(a["gx"], a["gy"])
        nx, ny = cell.depth.shape
        inside = (lx >= cell.lx) & (lx < cell.lx + nx) & (ly >= cell.ly) & (ly < cell.ly + ny)
        a["trail"][inside] = 0.0                               # the party is out of reach
        self.dormant[key] = (cell, {k: v[inside] for k, v in a.items()})
        self._a = {k: v[~inside] for k, v in a.items()}
        del self.cells[key]
        self._canvas(self.cells.values())

    def _recall(self, key: tuple, cell: _Cell, area) -> None:
        """Work out again who was generated in a cell of a loaded game, without counting the packs twice."""
        sizes = list(self._pack_size)
        self._origin[key] = self._adopt(cell, area)
        self._pack_size[:len(sizes)] = sizes

    def _derive(self, key: tuple, area) -> _Cell:
        """Everything the simulation needs to know about the ground of a cell."""
        from ..stages import fauna
        from ..voxel import _AIR, _FLUIDS, _WATER, _bilinear
        wc = self.world.config
        mat, surf = area.materials, area.surface
        nx, ny, Z = mat.shape
        ii = np.arange(nx)[:, None], np.arange(ny)[None, :]
        above = mat[ii[0], ii[1], np.minimum(surf + 1, Z - 1)]
        ground = mat[ii[0], ii[1], surf]
        stands = (above == _AIR) & ~np.isin(ground, _FLUIDS) & (area.river_level < 0)
        swims = above == _WATER
        depth = np.zeros((nx, ny), dtype=np.int16)
        wet = swims.copy()
        k = 1
        while wet.any() and k < Z:
            depth += wet
            k += 1
            wet &= mat[ii[0], ii[1], np.minimum(surf + k, Z - 1)] == _WATER
        stand = np.full((N_DOMAINS, nx, ny), -1, dtype=np.int16)
        stand[LAND] = np.where(stands, surf + 1, -1)
        stand[WATER] = np.where(swims, surf + 1, -1)
        stand[AIR] = surf
        for layer, floor in (area.cavern_floors or fauna._cavern_floors(self.world, mat, surf)).items():
            if 1 <= layer <= 3:
                stand[2 + layer] = floor
        x0, y0 = area.origin
        bx = x0 + (np.arange(nx // GRID)[:, None] + 0.5) * GRID + np.zeros((1, ny // GRID))
        by = y0 + (np.arange(ny // GRID)[None, :] + 0.5) * GRID + np.zeros((nx // GRID, 1))
        veg = _bilinear(self.world.fields["vegetation"], bx, by, wc.voxels_per_tile, wc.wrap_x) / 100.0
        open_ground = stands.reshape(nx // GRID, GRID, ny // GRID, GRID).mean(axis=(1, 3))
        capacity = (0.15 + 0.85 * veg) * open_ground
        zero = np.zeros_like(capacity)
        wall = np.zeros((nx, ny), dtype=bool)
        for st in area.structures or ():
            if st.kind == "wall" and st.level == 0 and not st.ruined:
                x = (st.x - x0 + st.w) % wc.world_voxels_x - st.w if wc.wrap_x else st.x - x0
                wall[max(0, x):max(0, x + st.w), max(0, st.y - y0):max(0, st.y + st.h - y0)] = True
        return _Cell(key, float(area.level), x0, y0, stand, depth, capacity,
                     {"forage": capacity.copy(), "prey": zero.copy(), "threat": zero.copy()}, haven=area.haven, wall=wall)

    def _adopt(self, cell: _Cell, area) -> dict:
        """The generated creatures of an area as simulation state."""
        cs = area.creatures
        n = len(cs)
        a = {k: np.zeros(n, dtype=t) for k, t in _AGENT_FIELDS}
        wv = self.world.config.world_voxels_x
        for i, c in enumerate(cs):
            sp = A.BY_KEY[c.species]
            lx, ly = (c.x - cell.x0) % wv, c.y - cell.y0
            if c.layer:
                dom = 2 + c.layer
                a["lift"][i] = max(0, min(1, c.z - int(cell.stand[dom, lx, ly])))
            elif sp.medium == A.WATER:
                dom = WATER
                a["uz"][i] = (c.z - int(cell.stand[WATER, lx, ly]) + 0.5) / max(1, int(cell.depth[lx, ly]))
            elif sp.medium == A.AIR:
                dom = AIR
                a["uz"][i] = (c.z - int(cell.stand[AIR, lx, ly]) - 3 + 0.5) / 8.0
            else:
                dom = LAND
            a["dom"][i] = dom
            a["sp"][i] = self._sp_ix[c.species]
            a["lv"][i] = c.level if c.level != sp.level else 0
            a["gx"][i], a["gy"][i] = c.x, c.y
            a["uid"][i] = mix(self.seed, c.species, c.x, c.y, c.z) >> 1
            a["pack"][i] = self._pack(c.group)
        a["uz"] = np.clip(a["uz"], 0.0, 0.999)
        a["hx"], a["hy"] = a["gx"].copy(), a["gy"].copy()
        a["slot"] = a["uid"].copy()                            # the generated creature it is, or stands in for
        u = _lattice(a["uid"], np.zeros(n, dtype=np.int64), np.full(n, 99), self.seed)
        a["hunger"] = 0.6 * u                                  # they do not all get hungry in the same tick
        return a

    def _pack(self, name: str) -> int:
        if name not in self._pack_ix:
            self._pack_ix[name] = len(self._packs)
            self._packs.append(name)
            self._pack_size.append(0)
        self._pack_size[self._pack_ix[name]] += 1
        return self._pack_ix[name]

    def _add(self, agents: dict) -> None:
        a = {k: np.concatenate([self._a[k], agents[k]]) for k, _ in _AGENT_FIELDS}
        order = np.argsort(a["uid"], kind="stable")
        self._a = {k: v[order] for k, v in a.items()}

    # ------------------------------------------------------------ canvas ----
    def _canvas(self, cells) -> None:
        """One grid over all active cells. Ground that belongs to no active cell is closed."""
        cells = list(cells)
        wc = self.world.config
        wv = wc.world_voxels_x
        if not cells:
            self._ox = self._oy = 0
            self._size = (GRID, GRID)
        else:
            ref = cells[0].x0
            off = [((c.x0 - ref + wv // 2) % wv - wv // 2) if wc.wrap_x else c.x0 - ref for c in cells]
            self._ox, self._oy = ref + min(off), min(c.y0 for c in cells)
            for c, o in zip(cells, off):
                c.lx, c.ly = o - min(off), c.y0 - self._oy
            self._size = (max(c.lx + c.depth.shape[0] for c in cells), max(c.ly + c.depth.shape[1] for c in cells))
            if wc.wrap_x and self._size[0] > wv:
                raise ValueError("the active cells span more than the planet is wide")
        W, H = self._size
        self._stand = np.full((N_DOMAINS, W, H), -1, dtype=np.int16)
        self._depth = np.zeros((W, H), dtype=np.int16)
        self._wall = np.zeros((W, H), dtype=bool)
        self._ways: dict[tuple, tuple] = {}                    # home -> steps to it around the walls, see ``_way_home``
        self._capacity = np.zeros((W // GRID, H // GRID))
        self._f = {k: np.zeros((W // GRID, H // GRID)) for k in ("forage", "prey", "threat")}
        for c in cells:
            nx, ny = c.depth.shape
            self._stand[:, c.lx:c.lx + nx, c.ly:c.ly + ny] = c.stand
            self._depth[c.lx:c.lx + nx, c.ly:c.ly + ny] = c.depth
            self._wall[c.lx:c.lx + nx, c.ly:c.ly + ny] = c.wall
            sl = _grid_slice(c)
            self._capacity[sl] = c.capacity
            for k, v in c.fields.items():
                self._f[k][sl] = v

    def _stash(self) -> None:
        """Copy the automaton fields from the canvas back into their cells before the canvas changes."""
        for c in self.cells.values():
            c.fields = {k: v[_grid_slice(c)].copy() for k, v in self._f.items()}

    def _local(self, gx, gy):
        d = np.asarray(gx) - self._ox
        if self.world.config.wrap_x:
            d = d % self.world.config.world_voxels_x
        return d, np.asarray(gy) - self._oy

    def _global_x(self, lx):
        gx = lx + self._ox
        return gx % self.world.config.world_voxels_x if self.world.config.wrap_x else gx

    def _dx(self, d):
        """Shortest signed x-distance, around the planet if it wraps."""
        if self.world.config.wrap_x:
            wv = self.world.config.world_voxels_x
            return (d + wv // 2) % wv - wv // 2
        return d

    # -------------------------------------------------------------- party ----
    def set_actors(self, actors) -> None:
        """Where the party (or any other intruder) stands: (gx, gy) or (gx, gy, layer) each.

        Shy creatures flee from actors, hostile ones come for them, and nothing steps onto their column.
        """
        self.actors = [(int(t[0]), int(t[1]), int(t[2]) if len(t) > 2 else 0) for t in actors]

    def set_night(self, night: bool) -> None:
        """Tell the simulation whether it is night. Without a clock it is always day."""
        self.night = bool(night)

    def advance(self, minutes: float, night: bool | None = None, max_ticks: int | None = None) -> list[dict]:
        """Let game time pass: ``minutes / config.minutes_per_tick`` ticks, fractions carried over.

        Made to hang on a game clock: ``clock.subscribe(lambda c, m: sim.advance(m, c.is_night))``.
        ``max_ticks`` cuts a long stretch (a night's sleep, a journey) short: the creatures move
        only that many ticks, but the time counts in full towards the return of beaten packs.
        """
        if night is not None:
            self.night = bool(night)
        self._minutes += minutes
        ticks = int(self._minutes // self.config.minutes_per_tick)
        self._minutes -= ticks * self.config.minutes_per_tick
        run = ticks if max_ticks is None else min(ticks, max_ticks)
        events = self.step(run)
        if ticks > run:
            events += self._pass(ticks - run)
        return events

    def _awake(self, sp):
        return self._t_active[sp] != (1 if self.night else 2)

    def hostiles_near(self, gx: int, gy: int, radius: float, layer: int = 0) -> list[LiveCreature]:
        """Creatures that would attack within ``radius`` voxels of a column right now, nearest first.

        For ambushes on a resting party. Each has ``awake``: a sleeping monster is less of a threat.
        """
        out = []
        for c in self.creatures(layer=layer):
            if c.attacks:
                d = float(np.hypot(self._dx(c.x - gx), c.y - gy))
                if d <= radius:
                    out.append((d, c))
        return [c for _, c in sorted(out, key=lambda t: (t[0], t[1].uid))]

    # -------------------------------------------------- on the trail ----
    def _overawed(self, a) -> np.ndarray:
        """Who is too far below the party to attack it by itself, see ``behavior.overawed``."""
        most = self.party_level - self.config.overawed_levels
        level = np.where(a["lv"] > 0, a["lv"], self._t_level[a["sp"]])
        return (self.config.overawed_levels > 0) & (level <= most) & (self._t_nature[a["sp"]] != B.STALKER)

    def _pick(self, uids):
        return np.isin(self._a["uid"], np.fromiter((int(u) for u in uids), dtype=np.int64))

    def wound(self, uid: int, hurt: float) -> None:
        """Leave a creature hurt: 0 = healthy, 1 = almost dead. It heals with time."""
        self._a["hurt"][self._pick([uid])] = min(1.0, max(0.0, hurt))

    def follow(self, uids) -> None:
        """The party got away from these, and they go after it: hunters wherever it goes, others within their range."""
        i, cfg = self._pick(uids), self.config
        stalks = self._t_nature[self._a["sp"][i]] == B.STALKER
        self._a["trail"][i] = self.time + np.where(stalks, cfg.hunt_minutes, cfg.follow_minutes)
        self._a["calm"][i] = self.time + cfg.head_start

    def forget(self, uids) -> None:
        """These let the party go: they are off its trail and leave it alone for a while."""
        i = self._pick(uids)
        self._a["trail"][i] = 0.0
        self._a["calm"][i] = self.time + self.config.calm_minutes

    def followers(self) -> list[Followers]:
        """The packs on the trail of the party right now, the nearest first."""
        if not self.actors or not (self._a["trail"] > self.time).any():
            return []
        packs: dict[str, list] = {}
        for c in self.creatures():
            if c.follows:
                packs.setdefault(c.group, []).append(c)
        out = []
        for group, cs in packs.items():
            gap = min(float(np.hypot(self._dx(c.x - ax), c.y - ay)) for c in cs for ax, ay, _ in self.actors)
            if gap <= self.config.lost_at:
                out.append(Followers(group, cs[0].nature, gap, self._stride(cs[0].species), cs))
        return sorted(out, key=lambda f: (f.distance, f.group))

    def _stride(self, species: str) -> float:
        """Steps per minute of a hunter on the trail; the party makes one."""
        from ..rpg.monsters import MonsterTemplate
        if species not in _SPEED:
            _SPEED[species] = MonsterTemplate.from_creature(A.BY_KEY[species]).speed
        return min(1.6, max(0.6, 1.0 + self.config.pace_per_speed * (_SPEED[species] - self.party_speed)))

    def _track(self) -> None:
        """Hunters on the trail walk the shortest way to the party, around walls and through gates."""
        a = self._a
        on = np.nonzero((a["trail"] > self.time) & (a["calm"] <= self.time) & (self._t_nature[a["sp"]] == B.STALKER))[0]
        if not len(on) or not self.actors:
            return
        lx, ly = self._local(a["gx"], a["gy"])
        busy = set(zip(a["dom"].tolist(), lx.tolist(), ly.tolist()))
        u = self._u(4)
        for i in on.tolist():
            dom, at = int(a["dom"][i]), (int(lx[i]), int(ly[i]))
            layer = 0 if dom <= AIR else dom - 2
            goals = [tuple(int(v) for v in self._local(ax, ay)) for ax, ay, al in self.actors if al == layer]
            if not goals:
                continue
            goal = min(goals, key=lambda g: np.hypot(g[0] - at[0], g[1] - at[1]))
            if np.hypot(goal[0] - at[0], goal[1] - at[1]) > self.config.lost_at:
                a["trail"][i] = 0.0
                continue
            stride = self._stride(self._species[a["sp"][i]])
            steps = int(stride) + (u[i] < stride % 1)
            busy.discard((dom, *at))
            way = self._way(dom, at, goal, busy)[:steps] if steps else []
            if way:
                at = way[-1]
                a["gx"][i], a["gy"][i] = self._global_x(at[0]), at[1] + self._oy
            busy.add((dom, *at))
            a["mood"][i] = _CHASE

    def _way(self, dom: int, start: tuple, goal: tuple, busy: set, limit: int = 4000) -> list[tuple[int, int]]:
        """Columns to walk from ``start`` until next to ``goal``; empty when there or when there is no way."""
        W, H = self._size
        stand, wall = self._stand[dom], self._wall
        climb = 10 ** 6 if dom in (WATER, AIR) else self.config.climb

        def gap(p):
            return max(abs(p[0] - goal[0]), abs(p[1] - goal[1]))
        came, cost, edge = {start: None}, {start: 0}, [(gap(start), 0, start)]
        while edge and len(came) < limit:
            _, _, p = heappop(edge)
            if gap(p) <= 1:
                way = []
                while came[p] is not None:
                    way.append(p)
                    p = came[p]
                return way[::-1]
            for k in range(1, 9):
                q = p[0] + int(_DX[k]), p[1] + int(_DY[k])
                if not (0 <= q[0] < W and 0 <= q[1] < H) or stand[q] < 0 or (dom, *q) in busy or q == goal:
                    continue
                if abs(int(stand[q]) - int(stand[p])) > climb and stand[p] >= 0 or dom == LAND and wall[q]:
                    continue
                c = cost[p] + 1
                if c < cost.get(q, 1 << 30):
                    cost[q], came[q] = c, p
                    heappush(edge, (c + gap(q), abs(q[0] - goal[0]) + abs(q[1] - goal[1]), q))
        return []

    # --------------------------------------------------------------- step ----
    def step(self, ticks: int = 1) -> list[dict]:
        """Advance the simulation. Returns what happened: kills, births."""
        events: list[dict] = []
        for _ in range(ticks):
            if len(self._a["uid"]):
                self._tick(events)
            else:
                self._grow()
            self.tick += 1
            events += self._pass(1)
        return events

    # ------------------------------------------------------------ return ----
    def _pass(self, ticks: int) -> list[dict]:
        """Let the time of some ticks go by and bring back the packs that are due."""
        before = self.time
        self.time += ticks * self.config.minutes_per_tick
        np.maximum(0.0, self._a["hurt"] - ticks * self.config.minutes_per_tick / (60 * self.config.heal_hours), out=self._a["hurt"])
        if self._losses and self.time // _RESPAWN_CHECK > before // _RESPAWN_CHECK:
            return self._return_packs()
        return []

    def _return_packs(self) -> list[dict]:
        """Refill packs whose last loss is long enough ago, at their old homes and out of sight.

        Herds of grazers make up small losses by births and only come back when none is left;
        every other pack gets its missing members back. Creatures of a sleeping cell return
        after it wakes.
        """
        cfg, events = self.config, []
        start = self._start_packs()
        due = []
        for p, t in self._losses.items():
            days = cfg.respawn_days_start if p in start else cfg.respawn_days
            if days > 0 and self.time - t >= days * _DAY:
                due.append(p)
        if not due:
            return events
        sleeping = [a for _, a in self.dormant.values()]
        packs = np.concatenate([self._a["pack"]] + [a["pack"] for a in sleeping])
        slots = np.concatenate([self._a["slot"]] + [a["slot"] for a in sleeping])
        unknown = any(key not in self._origin for key in self.dormant)        # cells of a loaded game, not yet woken
        occ = np.zeros((N_DOMAINS, *self._size), dtype=bool)
        lx, ly = self._local(self._a["gx"], self._a["gy"])
        occ[self._a["dom"].astype(np.intp), lx, ly] = True
        for p in sorted(due):
            alive = slots[packs == p]
            complete, back = not unknown, []
            for key, o in self._origin.items():
                mine = np.nonzero((o["pack"] == p) & ~np.isin(o["slot"], alive))[0]
                if not len(mine):
                    continue
                if (o["dom"][mine[0]] == LAND and self._t_diet[o["sp"][mine[0]]] == 1 and cfg.breeding and len(alive)):
                    continue                              # the herd refills itself
                if key in self.cells:
                    back += [(o, i) for i in mine.tolist()]
                else:
                    complete = False
            if any(self._in_sight(o, i) for o, i in back):
                continue
            young = {k: [] for k, _ in _AGENT_FIELDS}
            for o, i in back:
                spot = self._free_spot(occ, o, i)
                if spot is None:
                    complete = False
                    continue
                for k in young:
                    young[k].append(o[k][i])
                young["gx"][-1], young["gy"][-1] = spot
                young["uid"][-1] = mix(int(o["slot"][i]), int(self.time), "return") >> 1
            if young["uid"]:
                self._add({k: np.array(young[k], dtype=t) for k, t in _AGENT_FIELDS})
                events.append({"tick": self.tick, "type": "return", "species": self._species[young["sp"][0]],
                               "pack": self._packs[p], "count": len(young["uid"]),
                               "x": int(young["gx"][0]), "y": int(young["gy"][0])})
            if complete:
                del self._losses[p]
        return events

    def _start_packs(self) -> set[int]:
        """Packs with a member that was generated in a start cell (see ``stages.fauna.starter_packs``)."""
        from ..stages.fauna import STARTER_CELL_LEVEL, WILD
        out: set[int] = set()
        for key, o in self._origin.items():
            cell = self.cells.get(key) or self.dormant[key][0]
            if cell.level != WILD and cell.level <= STARTER_CELL_LEVEL:
                out.update(np.unique(o["pack"]).tolist())
        return out

    def _in_sight(self, o: dict, i: int) -> bool:
        layer = max(0, int(o["dom"][i]) - 2)
        return any(layer == al and np.hypot(self._dx(int(o["hx"][i]) - ax), int(o["hy"][i]) - ay)
                   < self.config.respawn_distance for ax, ay, al in self.actors)

    def _free_spot(self, occ: np.ndarray, o: dict, i: int) -> tuple[int, int] | None:
        """The home of a creature, or the nearest free column to it; marks it as taken."""
        dom = int(o["dom"][i])
        lx, ly = (int(v) for v in self._local(o["hx"][i], o["hy"][i]))
        W, H = self._size
        for r in range(7):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    x, y = lx + dx, ly + dy
                    if (max(abs(dx), abs(dy)) == r and 0 <= x < W and 0 <= y < H
                            and self._stand[dom, x, y] >= 0 and not occ[dom, x, y] and not (dom == LAND and self._wall[x, y])):
                        occ[dom, x, y] = True
                        return int(self._global_x(x)), y + self._oy
        return None

    def _u(self, salt: int, uid=None):
        """One hash-random number in [0, 1) per creature for this tick."""
        uid = self._a["uid"] if uid is None else uid
        n = len(uid)
        return _lattice(uid, np.full(n, self.tick, dtype=np.int64), np.full(n, salt, dtype=np.int64), self.seed)

    def _grow(self, graze=None, emit=None) -> None:
        """One generation of the automaton."""
        cfg, f, cap = self.config, self._f, self._capacity
        if graze is not None:
            f["forage"] -= graze
        grown = _neighbour_mean(f["forage"]) / np.maximum(cap, 1e-6)
        f["forage"] += cfg.forage_growth * (cap - f["forage"]) * (0.25 + 0.75 * np.clip(grown, 0, 1))
        np.clip(f["forage"], 0.0, cap, out=f["forage"])
        for k in ("prey", "threat"):
            s = f[k]
            s += cfg.scent_spread * (_neighbour_mean(s) - s)
            s *= cfg.scent_fade
            if emit is not None:
                s += emit[k]

    def _sample(self, name: str, lx, ly):
        """Automaton field at voxel columns, blended between the four nearest sim cells."""
        f = self._f[name]
        W, H = f.shape
        u = np.clip((lx + 0.5) / GRID - 0.5, 0, W - 1)
        v = np.clip((ly + 0.5) / GRID - 0.5, 0, H - 1)
        x0, y0 = np.minimum(u.astype(int), max(W - 2, 0)), np.minimum(v.astype(int), max(H - 2, 0))
        x1, y1 = np.minimum(x0 + 1, W - 1), np.minimum(y0 + 1, H - 1)
        fx, fy = u - x0, v - y0
        return (f[x0, y0] * (1 - fx) * (1 - fy) + f[x1, y0] * fx * (1 - fy)
                + f[x0, y1] * (1 - fx) * fy + f[x1, y1] * fx * fy)

    def _tick(self, events: list) -> None:
        cfg, a = self.config, self._a
        W, H = self._size
        n = len(a["uid"])
        sp, dom = a["sp"], a["dom"].astype(np.intp)
        lx, ly = self._local(a["gx"], a["gy"])
        level, diet, temper = self._t_level[sp], self._t_diet[sp], self._t_temper[sp]
        surface = dom == LAND
        grazer, hunter = surface & (diet == 1), surface & (diet == 2)
        bx, by = lx // GRID, ly // GRID

        # --- needs: grazers eat where they stand, everything gets hungrier ---
        a["hunger"] = np.where(grazer | hunter, np.minimum(1.0, a["hunger"] + cfg.hunger_rate), 0.0)
        graze = np.zeros_like(self._capacity)
        eats = grazer & (a["hunger"] > 0.05)
        if eats.any():
            want = np.zeros_like(graze)
            np.add.at(want, (bx[eats], by[eats]), cfg.forage_bite)
            share = np.minimum(1.0, self._f["forage"] / np.maximum(want, 1e-9))      # a crowded patch is shared
            got = cfg.forage_bite * share[bx[eats], by[eats]]
            np.add.at(graze, (bx[eats], by[eats]), got)
            a["hunger"][eats] = np.maximum(0.0, a["hunger"][eats] - cfg.forage_relief * got / cfg.forage_bite)
        emit = {"prey": np.zeros_like(graze), "threat": np.zeros_like(graze)}
        np.add.at(emit["prey"], (bx[grazer], by[grazer]), 0.2)
        np.add.at(emit["threat"], (bx[hunter], by[hunter]), 0.1 * level[hunter])
        self._grow(graze, emit)

        # --- hunters next to prey kill it ---
        dead = np.zeros(n, dtype=bool)
        if cfg.predation and hunter.any() and grazer.any():
            who = np.full((W, H), -1, dtype=np.int64)
            gi = np.nonzero(grazer)[0]
            who[lx[gi], ly[gi]] = gi
            hi = np.nonzero(hunter & (a["hunger"] >= cfg.hunt_hunger) & (self._u(1) < cfg.hunt_success))[0]
            if len(hi):
                cx = np.clip(lx[hi, None] + _DX[None, 1:], 0, W - 1)
                cy = np.clip(ly[hi, None] + _DY[None, 1:], 0, H - 1)
                prey = who[cx, cy]
                fair = (prey >= 0) & (level[np.maximum(prey, 0)] <= level[hi, None])
                has = fair.any(axis=1)
                victim = prey[np.arange(len(hi)), fair.argmax(axis=1)][has]
                killer = hi[has]
                victim, first = np.unique(victim, return_index=True)
                killer = killer[first]
                dead[victim] = True
                self._losses.update((p, self.time) for p in a["pack"][victim].tolist())
                a["hunger"][killer] = 0.0
                for k, v in zip(killer.tolist(), victim.tolist()):
                    events.append({"tick": self.tick, "type": "kill", "hunter": self._species[sp[k]],
                                   "prey": self._species[sp[v]], "x": int(a["gx"][v]), "y": int(a["gy"][v]),
                                   "hunter_uid": int(a["uid"][k]), "prey_uid": int(a["uid"][v])})

        # --- movement: every creature rates the nine columns around it ---
        occ = np.zeros((N_DOMAINS, W, H), dtype=bool)
        alive = ~dead
        occ[dom[alive], lx[alive], ly[alive]] = True
        for ax, ay, layer in self.actors:
            px, py = self._local(ax, ay)
            if 0 <= px < W and 0 <= py < H:
                occ[LAND if layer == 0 else 2 + layer, px, py] = True
        tx, ty = lx[:, None] + _DX[None, :], ly[:, None] + _DY[None, :]
        inb = (tx >= 0) & (tx < W) & (ty >= 0) & (ty < H)
        cx, cy = np.clip(tx, 0, W - 1), np.clip(ty, 0, H - 1)
        here = self._stand[dom, lx, ly].astype(np.int32)
        there = self._stand[dom[:, None], cx, cy].astype(np.int32)
        climb = np.where((dom == WATER) | (dom == AIR), 10 ** 6, cfg.climb)
        ok = inb & (there >= 0) & ((np.abs(there - here[:, None]) <= climb[:, None]) | (here[:, None] < 0))
        ok &= ~occ[dom[:, None], cx, cy]
        ok &= ~(surface[:, None] & self._wall[cx, cy])                 # who stands on a wall may still climb down
        ok[:, 0] = True

        uid9 = np.repeat(a["uid"], 9)
        salt = np.tile(np.arange(9, dtype=np.int64) + 10, n)
        score = _lattice(uid9, np.full(n * 9, self.tick, dtype=np.int64), salt, self.seed).reshape(n, 9)
        mood = np.full(n, _WANDER, dtype=np.int8)
        # keep walking the way you were going: a walk, not a jitter
        turn = np.abs((np.arange(9)[None, :] - a["heading"][:, None] + 4) % 8 - 4)
        going = a["heading"][:, None] > 0
        score[:, 1:] += np.where(going, 0.5 - 0.25 * turn, 0.0)[:, 1:]
        score[:, 0] += 0.3

        # the land: forage and scents
        hungry = a["hunger"][:, None]
        if grazer.any():
            g = np.nonzero(grazer)[0]
            forage = self._sample("forage", tx[g], ty[g])
            threat = self._sample("threat", tx[g], ty[g]) / level[g, None]
            score[g] += 14.0 * hungry[g] * (forage - forage[:, :1]) - 30.0 * (threat - threat[:, :1])
            score[g, 0] += 1.5 * hungry[g, 0] * forage[:, 0]              # good grass: stay and eat
            mood[g] = np.where(threat[:, 0] > 0.05, _FLEE, np.where(a["hunger"][g] > 0.1, _GRAZE, _WANDER))
        if hunter.any():
            h = np.nonzero(hunter)[0]
            prey = self._sample("prey", tx[h], ty[h])
            keen = np.clip((a["hunger"][h] - cfg.hunt_hunger) / max(1e-6, 1 - cfg.hunt_hunger), 0, 1)[:, None]
            score[h] += 40.0 * keen * (prey - prey[:, :1])
            score[h, 0] += 0.6 * (1 - np.ceil(keen[:, 0]))                # a full hunter lies around
            mood[h] = np.where(keen[:, 0] > 0, _HUNT, _REST)

        # the party: flee from it or come for it
        roam = self._t_roam[sp].copy()
        chasing = np.zeros(n, dtype=bool)
        awake = self._awake(sp)
        pace = self._t_pace[sp] * np.where(awake, 1.0, cfg.off_hours_pace)
        if self.actors:
            layer_of = np.where(dom <= AIR, 0, dom - 2)
            near = np.full(n, np.inf)
            near9 = np.zeros((n, 9))
            for ax, ay, layer in self.actors:
                px, py = self._local(ax, ay)
                d9 = np.hypot(self._dx(tx - px), ty - py)
                closer = (layer_of == layer) & (d9[:, 0] < near)
                near = np.where(closer, d9[:, 0], near)
                near9 = np.where(closer[:, None], d9, near9)
            noticed = near <= self._t_senses[sp] * np.where(awake, 1.0, cfg.off_hours_senses)
            nature = self._t_nature[sp]
            calm = a["calm"] > self.time
            follows = (a["trail"] > self.time) & ~calm
            territorial = (temper == 2) & (nature == B.TERRITORIAL) & awake
            for ax, ay, layer in self.actors:                          # its whole territory is watched, not only what is near
                away = np.hypot(self._dx(a["hx"] - ax), a["hy"] - ay)
                noticed |= territorial & (layer_of == layer) & (away <= roam + self._t_chase[sp])
            shy = noticed & (temper == 1)
            hostile = noticed & (temper == 2) & ~calm & (a["hurt"] <= self._t_unfit[sp]) & ~self._overawed(a) | follows & np.isfinite(near)
            found = hostile & awake & (nature == B.STALKER) & ~follows
            a["trail"][found] = self.time + cfg.hunt_minutes           # a hunter that has seen the party does not let up
            score[shy] += 3.0 * (near9[shy] - near9[shy][:, :1])
            score[hostile] += 3.0 * (near9[hostile][:, :1] - near9[hostile])
            score[shy | hostile, 0] -= 1.0
            chasing = hostile
            roam[hostile] += np.where(follows, np.maximum(self._t_chase[sp], 10), self._t_chase[sp])[hostile]
            pace[shy | hostile] = np.maximum(pace[shy | hostile], 0.9)
            mood[shy], mood[hostile] = _FLEE, _CHASE
            pace[(a["trail"] > self.time) & (nature == B.STALKER) & np.isfinite(near)] = 0.0      # they move in ``_track``

        # home and pack
        hdx = self._dx(a["gx"][:, None] + _DX[None, :] - a["hx"][:, None])
        home = np.hypot(hdx, a["gy"][:, None] + _DY[None, :] - a["hy"][:, None])
        if self._wall.any():                                           # a wall between it and its home: around it, through a gate
            for i in np.nonzero(surface & (home[:, 0] > roam) & ~chasing)[0].tolist():
                steps = self._way_home(i, int(lx[i]), int(ly[i]), cx[i], cy[i])
                if steps is not None:
                    home[i] = roam[i] + steps
        score -= 2.5 * np.maximum(0.0, home - roam[:, None])
        ok[:, 1:] &= ~((home > roam[:, None]) & (home > home[:, :1]))[:, 1:]     # the range is a leash, not a wish
        mood[home[:, 0] > roam + 1] = _RETURN
        herd = self._t_herd[sp]
        if (herd > 0).any():
            npk = len(self._packs)
            size = np.maximum(1, np.bincount(a["pack"], minlength=npk))
            mx = np.bincount(a["pack"], weights=lx, minlength=npk) / size
            my = np.bincount(a["pack"], weights=ly, minlength=npk) / size
            apart = np.hypot(tx - mx[a["pack"]][:, None], ty - my[a["pack"]][:, None])
            score -= herd[:, None] * np.maximum(0.0, apart - 4.0)

        score[~ok] = -np.inf
        idle = (self._u(2) >= pace) | dead
        choice = np.where(idle, 0, score.argmax(axis=1))
        mood[(choice == 0) & (mood == _WANDER)] = _REST
        movers = np.nonzero(choice > 0)[0]
        if len(movers):
            mx_, my_ = tx[movers, choice[movers]], ty[movers, choice[movers]]
            target = (dom[movers].astype(np.int64) * W + mx_) * H + my_
            _, first = np.unique(target, return_index=True)               # two want one column: the first gets it
            win = movers[first]
            a["gx"][win] = self._global_x(mx_[first])
            a["gy"][win] = my_[first] + self._oy
            lose = np.setdiff1d(movers, win)
            choice[lose] = 0
        a["heading"] = np.where(choice > 0, choice, np.where(idle, a["heading"], 0)).astype(np.int8)
        a["mood"] = mood

        # --- births: well-fed grazers refill their pack ---
        born = []
        if cfg.breeding:
            sizes = np.bincount(a["pack"][alive], minlength=len(self._packs))
            full = np.array(self._pack_size)
            fertile = np.nonzero(alive & grazer & (a["hunger"] < 0.35) & (sizes[a["pack"]] < full[a["pack"]])
                                 & (self._u(3) < cfg.birth_rate))[0]
            if len(fertile):
                lx2, ly2 = self._local(a["gx"], a["gy"])
                taken = {(int(x), int(y)) for x, y in zip(lx2[surface & alive].tolist(), ly2[surface & alive].tolist())}
                grown = dict(zip(*np.unique(a["pack"][alive], return_counts=True)))
                for i in fertile.tolist():
                    if grown[a["pack"][i]] >= full[a["pack"][i]]:
                        continue
                    for k in range(1, 9):
                        x, y = int(lx2[i]) + int(_DX[k]), int(ly2[i]) + int(_DY[k])
                        if (0 <= x < W and 0 <= y < H and self._stand[LAND, x, y] >= 0 and (x, y) not in taken and not self._wall[x, y]
                                and abs(int(self._stand[LAND, x, y]) - int(self._stand[LAND, lx2[i], ly2[i]])) <= cfg.climb):
                            taken.add((x, y))
                            grown[a["pack"][i]] += 1
                            born.append((i, x, y))
                            break
        keep = {k: v[alive] for k, v in a.items()}
        if born:
            young = {k: np.zeros(len(born), dtype=t) for k, t in _AGENT_FIELDS}
            for j, (i, x, y) in enumerate(born):
                for k in ("sp", "dom", "hx", "hy", "pack"):
                    young[k][j] = a[k][i]
                young["uid"][j] = mix(int(a["uid"][i]), self.tick, "young") >> 1
                young["gx"][j], young["gy"][j] = self._global_x(x), y + self._oy
                young["hunger"][j] = 0.3
                a["hunger"][i] = keep["hunger"][np.searchsorted(keep["uid"], a["uid"][i])] = 0.5
                events.append({"tick": self.tick, "type": "birth", "species": self._species[sp[i]],
                               "x": int(young["gx"][j]), "y": int(young["gy"][j]), "uid": int(young["uid"][j])})
            keep = {k: np.concatenate([keep[k], young[k]]) for k in keep}
            order = np.argsort(keep["uid"], kind="stable")
            keep = {k: v[order] for k, v in keep.items()}
        self._a = keep
        self._track()

    def _way_home(self, i: int, lx: int, ly: int, cx: np.ndarray, cy: np.ndarray) -> np.ndarray | None:
        """Steps home from the nine columns around a creature, if a wall lies between it and its home, else None."""
        hx, hy = (int(v) for v in self._local(self._a["hx"][i], self._a["hy"][i]))
        W, H = self._size
        if not (0 <= hx < W and 0 <= hy < H):
            return None
        x0, x1, y0, y1 = min(hx, lx), max(hx, lx) + 1, min(hy, ly), max(hy, ly) + 1
        if not self._wall[x0:x1, y0:y1].any() and (hx, hy) not in self._ways:
            return None
        kept = self._ways.get((hx, hy))
        if kept is None or not (kept[0] < lx < kept[0] + kept[2].shape[0] - 1 and kept[1] < ly < kept[1] + kept[2].shape[1] - 1):
            x0, x1, y0, y1 = max(0, x0 - _DETOUR), min(W, x1 + _DETOUR), max(0, y0 - _DETOUR), min(H, y1 + _DETOUR)
            z = np.where(self._wall[x0:x1, y0:y1], -1, self._stand[LAND, x0:x1, y0:y1]).tolist()
            far = np.full((x1 - x0, y1 - y0), np.inf)
            far[hx - x0, hy - y0] = 0
            edge, steps = [(hx - x0, hy - y0)], 0
            while edge:                                                # rings of columns, each one step farther
                steps += 1
                ring = []
                for x, y in edge:
                    for k in range(1, 9):
                        u, v = x + int(_DX[k]), y + int(_DY[k])
                        if (0 <= u < x1 - x0 and 0 <= v < y1 - y0 and z[u][v] >= 0 and far[u, v] == np.inf
                                and abs(z[u][v] - z[x][y]) <= self.config.climb):
                            far[u, v] = steps
                            ring.append((u, v))
                edge = ring
            kept = self._ways[hx, hy] = x0, y0, far
        x, y = np.clip(cx - kept[0], 0, kept[2].shape[0] - 1), np.clip(cy - kept[1], 0, kept[2].shape[1] - 1)
        steps = kept[2][x, y]
        return steps if np.isfinite(steps).any() and np.isfinite(steps[0]) or self._wall[lx, ly] and np.isfinite(steps).any() else None

    # ---------------------------------------------------------- read out ----
    def __len__(self) -> int:
        return len(self._a["uid"])

    def _z(self, i=None):
        a = self._a
        i = np.arange(len(a["uid"])) if i is None else i
        dom = a["dom"][i].astype(np.intp)
        lx, ly = self._local(a["gx"][i], a["gy"][i])
        base = self._stand[dom, lx, ly].astype(np.int64)
        swim = (a["uz"][i] * np.maximum(1, self._depth[lx, ly])).astype(np.int64)
        fly = np.minimum(self.world.config.world_z - 1, base + 3 + (a["uz"][i] * 8).astype(np.int64))
        return np.where(dom == WATER, base + swim, np.where(dom == AIR, fly, base + a["lift"][i]))

    def creatures(self, cell: tuple | None = None, layer: int | None = None) -> list[LiveCreature]:
        """Every creature where it is now, optionally only those inside one active cell or on one layer."""
        a = self._a
        pick = np.ones(len(a["uid"]), dtype=bool)
        if cell is not None:
            c = self.cells[cell]
            lx, ly = self._local(a["gx"], a["gy"])
            nx, ny = c.depth.shape
            pick &= (lx >= c.lx) & (lx < c.lx + nx) & (ly >= c.ly) & (ly < c.ly + ny)
        layers = np.where(a["dom"] <= AIR, 0, a["dom"] - 2)
        if layer is not None:
            pick &= layers == layer
        idx = np.nonzero(pick)[0]
        zs = self._z(idx)
        awed = self._overawed(a)
        out = []
        for i, z in zip(idx.tolist(), zs.tolist()):
            key = self._species[a["sp"][i]]
            s = A.BY_KEY[key]
            b = self._behaviors[a["sp"][i]]
            out.append(LiveCreature(key, s.kind, int(a["lv"][i]) or s.level, int(a["gx"][i]), int(a["gy"][i]), int(z), int(layers[i]),
                                    self._packs[a["pack"][i]], s.source, self._aspect(int(a["pack"][i]), key), int(a["uid"][i]),
                                    (int(a["hx"][i]), int(a["hy"][i])), b.roam, round(float(a["hunger"][i]), 3),
                                    MOODS[a["mood"][i]], b.temper, b.active,
                                    b.active != (B.DAY if self.night else B.NIGHT), str(self._t_nature[a["sp"][i]]),
                                    round(float(a["hurt"][i]), 3), bool(a["trail"][i] > self.time),
                                    bool(a["calm"][i] <= self.time and (a["trail"][i] > self.time or b.temper == B.HOSTILE
                                                                        and not awed[i] and a["hurt"][i] <= self._t_unfit[a["sp"][i]]))))
        out.sort(key=lambda c: (c.x, c.y, c.z))
        return out

    def _aspect(self, pack: int, species: str) -> str:
        """The aspect of a pack. It goes by the level of the species, so that all of the pack have the same."""
        at = (self._packs[pack], species)
        if at not in self._aspects:
            self._aspects[at] = aspect_of(self.world.config.seed, at[0], species, A.BY_KEY[species].level)
        return self._aspects[at]

    def positions(self, layer: int = 0) -> dict[tuple[int, int], LiveCreature]:
        """Creatures of one layer by voxel column, for a map. Where a bird flies over a deer, the walker is listed."""
        out: dict[tuple[int, int], LiveCreature] = {}
        land = {k for k, c in A.BY_KEY.items() if c.medium == A.LAND}
        for c in self.creatures(layer=layer):
            if (c.x, c.y) not in out or c.species in land:
                out[(c.x, c.y)] = c
        return out

    def remove(self, uid: int) -> bool:
        """Take a creature out of the world, for example because the party killed it."""
        hit = self._a["uid"] == uid
        self._losses.update((p, self.time) for p in self._a["pack"][hit].tolist())
        self._a = {k: v[~hit] for k, v in self._a.items()}
        return bool(hit.any())

    def field(self, name: str) -> np.ndarray:
        """An automaton field ("forage", "prey", "threat", "capacity") over the canvas, GRID voxels per entry."""
        return self._capacity if name == "capacity" else self._f[name]

    @property
    def origin(self) -> tuple[int, int]:
        """Global voxel coordinates of the canvas corner the fields start at."""
        return self._ox, self._oy

    def stats(self) -> dict:
        a = self._a
        moods = np.bincount(a["mood"], minlength=len(MOODS))
        cap = float(self._capacity.sum())
        land, diet = a["dom"] == LAND, self._t_diet[a["sp"]]
        eaters = land & (diet > 0)
        return {"tick": self.tick, "night": self.night, "cells": len(self.cells), "dormant_cells": len(self.dormant), "creatures": len(self),
                "grazers": int((land & (diet == 1)).sum()), "hunters": int((land & (diet == 2)).sum()),
                "forage": round(float(self._f["forage"].sum()) / cap, 3) if cap else 0.0,
                "mean_hunger": round(float(a["hunger"][eaters].mean()), 3) if eaters.any() else 0.0,
                "moods": {MOODS[i]: int(v) for i, v in enumerate(moods) if v}}

    # ---------------------------------------------------------- save/load ----
    def state(self) -> dict:
        """Everything that changed since generation, as plain lists. The ground is not stored: it is the seed's."""
        self._stash()

        def agents(a):
            return {k: v.tolist() for k, v in a.items()}

        def cell(c):
            return {"key": list(c.key), "level": c.level, "haven": asdict(c.haven) if c.haven else None,
                    "fields": {k: v.round(4).tolist() for k, v in c.fields.items()}}
        return {"tick": self.tick, "night": self.night, "minutes": self._minutes, "time": self.time,
                "party_speed": self.party_speed, "party_level": self.party_level, "losses": [[p, t] for p, t in sorted(self._losses.items())], "packs": list(self._packs), "pack_size": list(self._pack_size), "actors": [list(t) for t in self.actors],
                "agents": agents(self._a), "cells": [cell(c) for c in self.cells.values()],
                "dormant": [dict(cell(c), agents=agents(a)) for c, a in self.dormant.values()]}

    @classmethod
    def restore(cls, world: World, state: dict, config: SimConfig | None = None, awake=None) -> "LifeSim":
        """The simulation as ``state()`` gave it. Working out the ground of a cell takes seconds, so sleeping
        cells are only put down as such. ``awake``: keys of the cells that go on at once, the other active
        ones fall asleep too; None keeps them all active."""
        from ..stages.fauna import Haven
        sim = cls(world, config)
        wc = world.config

        def agents(d):
            old = {"slot": d["uid"], **{k: [0] * len(d["uid"]) for k in ("lv", "hurt", "calm", "trail")}}     # saves from before these fields
            return {k: np.array(d[k] if k in d else old[k], dtype=t) for k, t in _AGENT_FIELDS}

        def haven(d):
            return Haven(**d["haven"]) if d.get("haven") else None

        def cell(d):
            key = tuple(d["key"])
            area = world.area(*key, level=d["level"], haven=haven(d))
            c = sim._derive(key, area)
            sim._recall(key, c, area)
            c.fields = {k: np.array(v) for k, v in d["fields"].items()}
            return c
        sim.tick, sim.night, sim._minutes = state["tick"], state.get("night", False), state.get("minutes", 0.0)
        sim._packs, sim._pack_size = list(state["packs"]), list(state["pack_size"])
        sim._pack_ix = {k: i for i, k in enumerate(sim._packs)}
        sim.actors = [tuple(t) for t in state["actors"]]
        sim.time = state.get("time", float(sim.tick))
        sim.party_speed = state.get("party_speed", 10.0)
        sim.party_level = state.get("party_level", 1.0)
        sim._losses = {int(p): t for p, t in state.get("losses", [])}

        def asleep(d):
            return _Asleep(tuple(d["key"]), d["level"], {k: np.array(v) for k, v in d["fields"].items()}, haven(d))
        a = agents(state["agents"])
        for d in state["cells"]:
            key = tuple(d["key"])
            if awake is None or key in awake:
                sim.cells[key] = cell(d)
                continue
            S = wc.region_tile_voxels
            dx, dy = a["gx"] - key[0] * S, a["gy"] - key[1] * S
            if wc.wrap_x:
                dx = dx % wc.world_voxels_x
            inside = (dx >= 0) & (dx < key[2] * S) & (dy >= 0) & (dy < key[3] * S)
            sim.dormant[key] = (asleep(d), {k: v[inside] for k, v in a.items()})
            a = {k: v[~inside] for k, v in a.items()}
        for d in state["dormant"]:
            sim.dormant[tuple(d["key"])] = (asleep(d), agents(d["agents"]))
        sim._canvas(sim.cells.values())
        sim._a = a
        return sim


def _grid_slice(c: _Cell):
    nx, ny = c.depth.shape
    return slice(c.lx // GRID, (c.lx + nx) // GRID), slice(c.ly // GRID, (c.ly + ny) // GRID)


def _neighbour_mean(f: np.ndarray) -> np.ndarray:
    """Mean of the four neighbours of every automaton cell; the canvas edge mirrors."""
    p = np.pad(f, 1, mode="edge")
    return (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4.0


def _overlap(a: tuple, b: tuple, wc) -> bool:
    if a[1] >= b[1] + b[3] or b[1] >= a[1] + a[3]:
        return False
    d = (b[0] - a[0]) % wc.region_width if wc.wrap_x else b[0] - a[0]
    if wc.wrap_x:
        return d < a[2] or d > wc.region_width - b[2]
    return -b[2] < d < a[2]
