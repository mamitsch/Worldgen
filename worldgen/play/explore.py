"""Exploring the world cell by cell.

A cell is a start area: ``embark_size`` x ``embark_size`` region tiles on a fixed
grid over the whole planet. Only the cells the party has come near are ever
calculated. A ``Frontier`` keeps the record of them: when the party steps over
the edge of its cell, the next one is calculated (``world.area``), handed to the
creature simulation and becomes the party's cell; the cells left behind fall
asleep after a while and wake exactly as they were.

The ground of a cell is a pure function of the world seed, so a new cell joins
every neighbour that exists without a seam, whichever was calculated first. What
a ``Frontier`` adds is the part that is *not* given by the seed: the monster
level each cell was given when it was first calculated, the tame land around the
start, and when the party found a cell. All are kept, so a cell is the same on every later visit.

    frontier = Frontier(world, sim, clock)
    frontier.start(gx, gy)                 # the home cell, at the start level
    crossing = frontier.move(gx, gy)       # after every step; None while the party stays in its cell
    if crossing and crossing.new:
        log(crossing.text)
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np

from .clock import GameClock

WILD = 0.0


@dataclass(frozen=True)
class ExploreRules:
    level_step: float = 1.5        # only in worlds without danger zones: monster level a cell gains per cell of distance from home ...
    #                                ... until that reaches the wild level of the land; from there on cells are wild
    active_cells: int = 9          # cells the simulation keeps awake around the party
    sleep_beyond: int = 4          # cells from the party at which a cell falls asleep in any case
    haven_radius: float = 48.0     # voxels around the inn of the start town that have the start level at least ...
    haven_margin: float = 12.0     # ... and this far beyond its farthest shop
    haven_fade: float = 64.0       # voxels over which the level then climbs to that of the land
    wake_neighbours: bool = False  # also calculate the eight cells around a cell the party enters


EXPLORE_RULES = ExploreRules()


@dataclass
class CellRecord:
    """What a game remembers about one calculated cell. The ground itself is the seed's."""
    cell: tuple[int, int]
    level: float                   # level given to ``world.area`` (0 = the wild level of the land)
    danger: float                  # monster level in the middle of the cell
    ring: int                      # distance from the home cell, in cells
    found: int                     # game minutes when it was first calculated
    entered: int | None = None     # game minutes when the party first set foot in it
    visits: int = 0
    via: str = "sight"             # start | walk | stone | travel | sight: how it came to be calculated

    @property
    def explored(self) -> bool:
        return self.entered is not None

    def to_dict(self) -> dict:
        return {"cell": list(self.cell), "level": self.level, "danger": self.danger, "ring": self.ring,
                "found": self.found, "entered": self.entered, "visits": self.visits, "via": self.via}


@dataclass
class Crossing:
    """The party has come into another cell."""
    origin: tuple[int, int] | None
    cell: tuple[int, int]
    record: CellRecord
    new: bool                      # the party has never been in this cell before
    calculated: bool               # the cell was calculated just now
    via: str = "walk"
    direction: str = ""            # north, south-east ...; empty for waystones and the start
    places: list[str] = field(default_factory=list)    # settlements and ruins whose ground touches the cell
    text: str = ""

    def to_dict(self) -> dict:
        return {"origin": list(self.origin) if self.origin else None, "cell": list(self.cell), "new": self.new,
                "calculated": self.calculated, "via": self.via, "direction": self.direction,
                "places": list(self.places), "level": self.record.level, "danger": self.record.danger,
                "text": self.text}


def _danger_word(danger: float) -> str:
    from ..stages.danger import WORDS, tier_of
    return WORDS[tier_of(danger) - 1]


class Frontier:
    """The cells of one game: which are calculated, which the party has explored, and where it is now."""

    def __init__(self, world, sim=None, clock: GameClock | None = None, rules: ExploreRules = EXPLORE_RULES):
        self.world = world
        self.cfg = world.config
        self.sim = sim                      # worldgen.sim.LifeSim or None: cells are then only recorded
        self.clock = clock
        self.rules = rules
        self.side = self.cfg.embark_size * self.cfg.chunk_size          # voxels per cell side
        self.cells_x = self.cfg.region_width // self.cfg.embark_size
        self.cells_y = self.cfg.region_height // self.cfg.embark_size
        self.records: dict[tuple[int, int], CellRecord] = {}
        self.home: tuple[int, int] | None = None
        self.haven = None                   # stages.fauna.Haven: the tame land around the start, set by ``start``
        self.here: tuple[int, int] | None = None
        self._awake: dict[tuple[int, int], tuple] = {}                  # cell -> simulation key, least recently used first
        self.revision = 0                                               # bumped whenever the set of awake cells changes

    # ----------------------------------------------------------- geometry ----
    def cell_of(self, gx: int, gy: int) -> tuple[int, int]:
        """The cell a voxel column lies in. On a planet x runs around; y may lie outside the world."""
        cx, cy = int(gx) // self.side, int(gy) // self.side
        return (cx % self.cells_x if self.cfg.wrap_x else cx), cy

    def inside(self, cell: tuple[int, int]) -> bool:
        return 0 <= cell[1] < self.cells_y and 0 <= cell[0] < self.cells_x

    def blocked(self, gx: int, gy: int) -> bool:
        """True where the world ends: nothing can be calculated beyond the northern and southern edge."""
        return not self.inside(self.cell_of(gx, gy))

    def rect(self, cell: tuple[int, int]) -> tuple[int, int, int, int]:
        """Voxel rectangle (x0, y0, x1, y1) of a cell."""
        return cell[0] * self.side, cell[1] * self.side, (cell[0] + 1) * self.side, (cell[1] + 1) * self.side

    def region(self, cell: tuple[int, int]) -> tuple[int, int]:
        """Region tile of the north-west corner of a cell, as ``world.area`` wants it."""
        return cell[0] * self.cfg.embark_size, cell[1] * self.cfg.embark_size

    def centre(self, cell: tuple[int, int]) -> tuple[int, int]:
        return cell[0] * self.side + self.side // 2, cell[1] * self.side + self.side // 2

    def tile(self, cell: tuple[int, int]) -> tuple[int, int]:
        """World tile under the middle of a cell."""
        x, y = self.centre(cell)
        v = self.cfg.voxels_per_tile
        return min(self.cfg.width - 1, x // v), min(self.cfg.height - 1, y // v)

    def distance(self, a: tuple[int, int], b: tuple[int, int]) -> int:
        """Cells between two cells (a king's move counts one), the short way around the planet."""
        dx = abs(a[0] - b[0])
        if self.cfg.wrap_x:
            dx = min(dx, self.cells_x - dx)
        return max(dx, abs(a[1] - b[1]))

    def neighbours(self, cell: tuple[int, int]) -> list[tuple[int, int]]:
        out = []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c = (cell[0] + dx) % self.cells_x if self.cfg.wrap_x else cell[0] + dx, cell[1] + dy
                if (dx or dy) and self.inside(c) and c not in out and c != cell:
                    out.append(c)
        return out

    def _direction(self, a: tuple[int, int], b: tuple[int, int]) -> str:
        dx, dy = b[0] - a[0], b[1] - a[1]
        if self.cfg.wrap_x and abs(dx) > self.cells_x // 2:
            dx -= self.cells_x if dx > 0 else -self.cells_x
        if max(abs(dx), abs(dy)) != 1:
            return ""
        return "-".join(w for w in ({-1: "north", 1: "south"}.get(dy, ""), {-1: "west", 1: "east"}.get(dx, "")) if w)

    # -------------------------------------------------------------- levels ----
    def wild_level(self, cell: tuple[int, int]) -> float:
        """Wild level of the land in the middle of a cell."""
        from ..stages import fauna
        x, y = self.centre(cell)
        return float(fauna.wild_level_at(self.world, np.array([x]), np.array([y]))[0])

    def level_for(self, cell: tuple[int, int]) -> float:
        """Monster level a cell gets when it is first calculated.

        The home cell has the start level. Around it the level climbs by ``level_step``
        per cell, so the first steps out of the home cell are not the full wilderness;
        where that climb reaches the wild level of the land, the cell is simply wild (0).
        In a world with danger zones the map itself is the promise: every other cell is as
        dangerous as its zone says, and the starts lie in tame country anyway.
        """
        if self.cfg.danger_zones and self.home is not None and cell != self.home:
            return WILD
        home = self.home if self.home is not None else cell
        ring = self.distance(home, cell)
        tame = self.cfg.start_level + ring * self.rules.level_step
        return round(tame, 2) if ring == 0 or tame < self.wild_level(cell) else WILD

    def record(self, cell: tuple[int, int], via: str = "sight") -> CellRecord:
        """The record of a cell; made, with its level fixed for good, when the cell is first asked for."""
        rec = self.records.get(cell)
        if rec is None:
            if not self.inside(cell):
                raise ValueError(f"cell {cell} lies outside the world")
            level = self.level_for(cell)
            rec = CellRecord(cell, level, level if level != WILD else round(self.wild_level(cell), 2),
                             self.distance(self.home, cell) if self.home is not None else 0,
                             int(self.clock.minutes) if self.clock is not None else 0, via=via)
            self.records[cell] = rec
        return rec

    def level_of(self, cell: tuple[int, int]) -> float:
        """Level to pass to ``world.area`` for a cell (fixes it if the cell is new)."""
        return self.record(cell).level

    def danger_at(self, gx: int, gy: int) -> float:
        """Monster level of a voxel column: the cell's level in its middle, the wild level at its edge,
        and the start level all around the inn the game began at."""
        from ..stages import fauna
        cell = self.cell_of(gx, gy)
        x = cell[0] * self.side + int(gx) % self.side           # the column inside the cell, whatever lap x is on
        return float(fauna.level_at(self.world, np.array([x]), np.array([gy]), self.rect(cell), self.level_of(cell),
                                    self.haven)[0])

    # ------------------------------------------------------------- waking ----
    def area(self, cell: tuple[int, int]):
        """The cell in full detail (``worldgen.voxel.Area``), calculated with the level it was given."""
        e = self.cfg.embark_size
        return self.world.area(*self.region(cell), e, e, level=self.level_of(cell), haven=self.haven)

    def is_awake(self, cell: tuple[int, int]) -> bool:
        return cell in self._awake

    @property
    def awake(self) -> list[tuple[int, int]]:
        return list(self._awake)

    def wake(self, cell: tuple[int, int], via: str = "sight") -> bool:
        """Have the cell calculated and its creatures running. Returns True if it was calculated just now.

        A cell that slept wakes as it fell asleep. The cells used longest ago go to sleep when more
        than ``rules.active_cells`` are awake; the party's own cell never does.
        """
        if cell in self._awake:
            self._awake[cell] = self._awake.pop(cell)
            return False
        calculated = cell not in self.records
        self.record(cell, via)
        if self.sim is not None:
            e = self.cfg.embark_size
            rx, ry = self.region(cell)
            key = (rx, ry, e, e)
            if key in self.sim.cells or key in self.sim.dormant:
                self._awake[cell] = self.sim.activate(rx, ry, e, e)
            else:
                self._awake[cell] = self.sim.activate(rx, ry, area=self.area(cell))
        else:
            self._awake[cell] = (*self.region(cell), self.cfg.embark_size, self.cfg.embark_size)
        self._trim(keep=cell)
        self.revision += 1
        return calculated

    def _trim(self, keep: tuple[int, int] | None = None) -> None:
        while len(self._awake) > max(1, self.rules.active_cells):
            old = next((c for c in self._awake if c != self.here and c != keep), None)
            if old is None:
                return
            self.sleep(old)

    def sleep(self, cell: tuple[int, int]) -> None:
        """Put a cell to sleep. Its creatures stay where they are until it wakes."""
        key = self._awake.pop(cell, None)
        if key is not None and self.sim is not None and key in self.sim.cells:
            self.sim.deactivate(key)
        self.revision += 1

    def depart(self) -> None:
        """The party sets out on a long journey: every cell falls asleep until ``move`` tells where it arrives."""
        for cell in list(self._awake):
            self.sleep(cell)
        self.here = None

    # ------------------------------------------------------------ the party ----
    def start(self, gx: int, gy: int) -> Crossing:
        """Begin the game at a voxel column: its cell is the home cell and has the start level.

        So has the land around the inn of a town there, or else around the column itself, even where
        that reaches into the next cell. Call it before any cell is calculated.
        """
        self.home = self.cell_of(gx, gy)
        self.haven = self._make_haven(gx, gy)
        return self._enter(self.home, "start")

    def _make_haven(self, gx: int, gy: int):
        """Tame land that holds the start column and every inn and shop of the town it lies in."""
        from ..stages.fauna import Haven
        from .services import _buildings, settlement_tier
        r, w = self.rules, self.cfg.world_voxels_x
        gx = gx % w if self.cfg.wrap_x else gx
        v = self.cfg.voxels_per_tile
        middle, radius = (gx, gy), r.haven_radius
        towns = [s for s in self.world.sites if (s.x, s.y) == (gx // v, gy // v) and settlement_tier(s) > 0]
        if towns:
            town = max(towns, key=lambda s: (settlement_tier(s), -s.id))
            built = _buildings(self.world, town)
            inn = built.get("inn")
            if inn is not None:
                x, y = inn.x + inn.w // 2, inn.y + inn.h // 2
                corners = [(cx, cy) for st in built.values() for cx in (st.x, st.x + st.w) for cy in (st.y, st.y + st.h)]
                reach = max(math.hypot(cx - x, cy - y) for cx, cy in corners)
                if math.hypot(gx - x, gy - y) <= max(radius, reach):        # the game does start in this town
                    middle, radius = (x, y), max(radius, reach + r.haven_margin)
        return Haven(int(middle[0]), int(middle[1]), float(radius), r.haven_fade, float(self.cfg.start_level))

    def move(self, gx: int, gy: int, via: str = "walk") -> Crossing | None:
        """Tell the frontier where the party stands now. Returns a ``Crossing`` when that is another cell.

        The new cell is calculated if nobody has seen it yet, and is awake when this returns.
        Raises ``ValueError`` beyond the northern or southern edge of the world (see ``blocked``).
        """
        cell = self.cell_of(gx, gy)
        if cell == self.here:
            return None
        if self.home is None:
            self.home = cell
            via = "start"
        return self._enter(cell, via)

    def _enter(self, cell: tuple[int, int], via: str) -> Crossing:
        if not self.inside(cell):
            raise ValueError("the world ends here")
        origin = self.here
        self.here = cell
        for far in [c for c in self._awake if self.distance(c, cell) > self.rules.sleep_beyond]:      # left behind by a waystone:
            self.sleep(far)                                # the simulation would have to span all the land in between
        calculated = self.wake(cell, via)
        if self.rules.wake_neighbours:
            for n in self.neighbours(cell):
                self.wake(n)
        rec = self.records[cell]
        new = rec.entered is None
        if new:
            rec.entered = int(self.clock.minutes) if self.clock is not None else 0
        rec.visits += 1
        direction = self._direction(origin, cell) if origin is not None and via == "walk" else ""
        places = self.places(cell)
        out = Crossing(origin, cell, rec, new, calculated, via, direction, [p.name for p in places])
        out.text = self._describe(out, places)
        return out

    def places(self, cell: tuple[int, int]) -> list:
        """Sites (settlements, ruins) whose ground touches a cell."""
        from .. import layout
        e = self.cfg.embark_size
        rx, ry = self.region(cell)
        return [self.world.sites[i] for i in layout.sites_on(self.world, rx, ry, rx + e, ry + e)]

    def _describe(self, c: Crossing, places: list) -> str:
        if c.via == "start":
            return ""
        if not c.new:
            return ""
        where = f" to the {c.direction}" if c.direction else ""
        text = f"The party enters unexplored land{where}. It looks {_danger_word(c.record.danger)} " \
               f"(monster level {int(c.record.danger + 0.5)})."
        living = [p for p in places if p.ruined is None]
        ruins = [p for p in places if p.ruined is not None]
        if living:
            text += f" {living[0].name} lies here."
        elif ruins:
            text += f" The ruins of {ruins[0].name} lie here."
        return text

    # ------------------------------------------------------------ overview ----
    @property
    def explored(self) -> list[CellRecord]:
        """Cells the party has set foot in, in the order it found them."""
        return sorted((r for r in self.records.values() if r.explored), key=lambda r: (r.entered, r.cell))

    @property
    def known(self) -> list[CellRecord]:
        """Cells the party knows: those it has set foot in. Looking over a border does not make a cell known."""
        return self.explored

    @property
    def calculated(self) -> list[CellRecord]:
        """Every calculated cell, also those that only came into sight from next door."""
        return list(self.records.values())

    def summary(self) -> dict:
        ex = self.explored
        return {"home": self.home, "here": self.here, "explored": len(ex), "calculated": len(self.records),
                "awake": len(self._awake), "farthest": max((r.ring for r in ex), default=0),
                "highest_level": max((r.danger for r in ex), default=0.0)}

    # ---------------------------------------------------------------- save ----
    def to_dict(self) -> dict:
        """Plain data for a save game. Pair it with ``LifeSim.state()`` for the creatures."""
        return {"home": list(self.home) if self.home else None, "here": list(self.here) if self.here else None,
                "haven": asdict(self.haven) if self.haven else None,
                "awake": [list(c) for c in self._awake], "cells": [r.to_dict() for r in self.records.values()]}

    def load(self, data: dict) -> None:
        """Restore from ``to_dict``. With a restored simulation the awake cells are taken over as they are."""
        from ..stages.fauna import Haven
        self.records = {}
        for d in data.get("cells", []):
            cell = tuple(d["cell"])
            self.records[cell] = CellRecord(cell, d["level"], d["danger"], d.get("ring", 0), d.get("found", 0),
                                            d.get("entered"), d.get("visits", 0), d.get("via", "sight"))
        self.home = tuple(data["home"]) if data.get("home") else None
        self.haven = Haven(**data["haven"]) if data.get("haven") else None
        self.here = tuple(data["here"]) if data.get("here") else None
        self._awake = {}
        for c in data.get("awake", []):
            self.wake(tuple(c))
        self.revision += 1
