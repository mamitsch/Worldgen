"""Long journeys over the world map: a route over land, days on the road, nights in camp, and who the party meets.

The sea cannot be walked: ``plan_route`` finds the quickest way over land and raises
``TravelError`` where there is none; another landmass is reached by waystone only.

A ``Journey`` walks such a route hour by hour. ``go`` runs until something needs the
player and is called again afterwards, so a journey is a short loop:

    route = plan_route(world, here_tile, goal_tile)     # TravelError: text for the log
    journey = Journey(world, party, clock, route, frontier)
    stop = journey.go()                                 # Stop: .kind, .tile, .creatures, .log
    while stop.kind == "encounter":
        ...                                             # fight stop.creatures; break off after a defeat
        stop = journey.go()                             # walk on
    place the party in stop.tile and call frontier.move(gx, gy, via="travel")

By day the party may be met on the road; the odds follow the monster level of the land.
At night it camps by the rules of ``play.rest``, ambushes included, but is raided at
most once a night. The cells it left sleep meanwhile, and no cell on the way is calculated.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np

from ..core import py_rng
from ..data.lore import called
from ..model import WATER_LAKE
from ..rpg.rules import clamp
from ..stages.biomes import Biome
from ..words import count, plural
from .clock import MINUTES_PER_HOUR, PHASES, GameClock
from .rest import REST_RULES, RestRules, camp, fade_poison, mean_level, sleep, wandering_pack
from .services import settlement_tier

ARRIVED, ENCOUNTER, STOPPED = "arrived", "encounter", "stopped"


class TravelError(ValueError):
    """A journey that cannot be made; the message is fit for the game log."""


@dataclass(frozen=True)
class TravelRules:
    hours_per_tile: float = 6.0        # walking time for one world tile of easy land
    rough: float = 1.5                 # times that in marsh, jungle, badlands, sand and snow ...
    mountain: float = 2.0              # ... and in the mountains
    hours_per_day: int = 12            # walking hours between two camps
    push_on_hours: float = 2.0         # with no more than this left the party walks on instead of camping
    break_camp: int = 6                # hour of the morning at which the party walks on
    # meeting something on the road, percent per hour of walking
    meet_base: float = 1.0
    meet_per_level: float = 0.5        # per monster level of the land
    meet_max: float = 6.0
    meet_settled: float = 0.25         # multiplier in a tile with a village, town or city
    detour: float = 0.5                # hours on land this many times longer count per level it is above the party
    quiet_hours: int = 6               # hours of peace after such a fight (``clock.keep_quiet`` counts as well)


TRAVEL_RULES = TravelRules()
_ROUGH = {Biome.GLACIER, Biome.TUNDRA, Biome.DESERT_SAND, Biome.BADLANDS, Biome.MARSH, Biome.SWAMP, Biome.MANGROVE,
          Biome.JUNGLE}


@dataclass
class Route:
    """A way over land, tile by tile."""
    path: list[tuple[int, int]]        # world tiles from start to goal, both included
    legs: list[float]                  # walking hours from each tile to the next
    rules: TravelRules = TRAVEL_RULES

    @property
    def hours(self) -> float:
        """Hours of walking, without the nights."""
        return sum(self.legs)

    @property
    def nights(self) -> int:
        """Camps to expect when the party sets out in the morning."""
        return self.nights_from()

    def nights_from(self, clock: GameClock | None = None) -> int:
        """Camps to expect when the party sets out now; without a clock, in the morning. Counts as ``Journey`` walks."""
        r = self.rules
        left, day = self.hours, float(r.hours_per_day)
        if clock is not None:                              # the first day ends at nightfall, if that comes sooner
            day = min(day, 0.0 if clock.is_night else math.ceil(clock.minutes_until(PHASES[-1][0]) / MINUTES_PER_HOUR))
        n = 0
        while left - day > r.push_on_hours + 1e-9:
            left, day, n = left - day, float(r.hours_per_day), n + 1
        return n

    def supplies(self, party, clock: GameClock | None = None) -> int:
        """Portions of supplies the nights will take, if nothing goes wrong."""
        return self.nights_from(clock) * sum(1 for m in (party.members if hasattr(party, "members") else party) if m.alive)

    @property
    def text(self) -> str:
        return self.describe()

    def describe(self, clock: GameClock | None = None) -> str:
        """The way in words, for a party that sets out now or, without a clock, in the morning."""
        n = self.nights_from(clock)
        return f"{count(math.ceil(self.hours), 'hour')} on foot" + (f", {count(n, 'night')} in camp" if n else "")

    def to_dict(self) -> dict:
        return {"path": [list(t) for t in self.path], "legs": [round(h, 2) for h in self.legs],
                "hours": round(self.hours, 2), "nights": self.nights, "text": self.text}


def _wet(world, x: int, y: int) -> bool:
    return bool(world.fields["ocean"][y, x]) or int(world.fields["water"][y, x]) == WATER_LAKE


def plan_route(world, start: tuple[int, int], goal: tuple[int, int], rules: TravelRules = TRAVEL_RULES,
               level: float | None = None) -> Route:
    """The quickest way on foot between two world tiles. Raises ``TravelError`` if the sea lies between.

    The party may start on the dry strip of a sea tile (a beach), but never crosses water:
    a diagonal step needs land on at least one side. With the ``level`` of the party the way goes around
    land that is too dangerous for it, unless the detour would be very long.
    """
    cfg = world.config
    start, goal = (int(start[0]), int(start[1])), (int(goal[0]), int(goal[1]))
    if start == goal:
        return Route([start], [], rules)
    if bool(world.fields["ocean"][goal[1], goal[0]]):
        raise TravelError("The party has no ship to cross the sea.")
    if _wet(world, *goal):
        raise TravelError("There is no dry ground to stand on there.")

    # looked up once for the whole map: on a large one the search visits every tile of a continent
    f = world.fields
    water = (f["ocean"].astype(bool) | (f["water"] == WATER_LAKE))
    pace = np.ones(256)
    for b in Biome:
        pace[int(b)] = rules.mountain if b == Biome.MOUNTAIN else rules.rough if b in _ROUGH else 1.0
    slow = np.where(water, 1.0, pace[f["biome"].astype(int)]).tolist()
    dread = (1.0 + rules.detour * np.maximum(0.0, f["wild_level"].astype(float) - (math.inf if level is None else level) - 1.0)).tolist()
    water = water.tolist()

    def neighbour(x, y, dx, dy):
        nx, ny = x + dx, y + dy
        if cfg.wrap_x:
            nx %= cfg.width
        return (nx, ny) if 0 <= nx < cfg.width and 0 <= ny < cfg.height else None

    def wet(t):
        return water[t[1]][t[0]]

    def hours(a, b):
        return rules.hours_per_tile * math.hypot(min(1, abs(a[0] - b[0])), min(1, abs(a[1] - b[1]))) * (slow[a[1]][a[0]] + slow[b[1]][b[0]]) / 2

    best, came, queue = {start: 0.0}, {}, [(0.0, start)]
    while queue:
        cost, tile = heapq.heappop(queue)
        if tile == goal:
            break
        if cost > best[tile]:
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n = neighbour(*tile, dx, dy)
            if n is None or wet(n):
                continue
            if dx and dy and all(s is None or wet(s)
                                 for s in (neighbour(*tile, dx, 0), neighbour(*tile, 0, dy))):
                continue
            c = cost + hours(tile, n) * dread[n[1]][n[0]]
            if c < best.get(n, math.inf) - 1e-9:
                best[n], came[n] = c, tile
                heapq.heappush(queue, (c, n))
    if goal not in came:
        raise TravelError("No way on foot leads there: water lies between. Only an array stone reaches that land.")
    path = [goal]
    while path[-1] != start:
        path.append(came[path[-1]])
    path.reverse()
    return Route(path, [hours(a, b) for a, b in zip(path, path[1:])], rules)


@dataclass
class Stop:
    """Where and why ``Journey.go`` came to a halt."""
    kind: str                          # "arrived", "encounter" (fight ``creatures``, then ``go`` again) or "stopped"
    tile: tuple[int, int]              # world tile the party is in
    creatures: list = field(default_factory=list)      # objects with ``species`` and ``level``
    at_night: bool = False             # the camp was raided; sleepers already carry the "asleep" condition
    log: list[str] = field(default_factory=list)       # what happened since the last stop


class Journey:
    """A party on the road. The world map knows it only by its tile; no cell is calculated on the way."""

    def __init__(self, world, party, clock: GameClock, route: Route, frontier=None, rng=None,
                 rest_rules: RestRules = REST_RULES):
        self.world, self.party, self.clock, self.route = world, party, clock, route
        self.frontier = frontier
        self.rules = route.rules
        self.rest_rules = rest_rules
        self.rng = rng or py_rng(world.config.seed, "road", clock.minutes, *route.path[0], *route.path[-1])
        self.leg = 0                   # index of the leg the party walks
        self.walked = 0.0              # hours walked of that leg
        self.since_camp = 0.0          # hours walked since the last night
        self.quiet = 0.0               # hours without encounters left
        self.started = clock.minutes
        self.fights = 0
        self.camps = 0
        self._night_left = 0           # hours of a night cut short by a raid: slept after the fight
        self._over = False
        self._settled = {(s.x, s.y) for s in world.sites if settlement_tier(s) > 0}
        if route.legs and frontier is not None:
            frontier.depart()

    # -------------------------------------------------------------- where ----
    @property
    def tile(self) -> tuple[int, int]:
        """World tile the party is in: a border is crossed half-way along a leg."""
        if self.leg >= len(self.route.legs):
            return self.route.path[-1]
        return self.route.path[self.leg + (self.walked >= self.route.legs[self.leg] / 2)]

    @property
    def remaining(self) -> float:
        """Hours of walking left."""
        return max(0.0, sum(self.route.legs[self.leg:]) - self.walked)

    @property
    def over(self) -> bool:
        return self._over

    def danger(self, tile: tuple[int, int] | None = None) -> float:
        """Monster level of a tile's land: the wild level, or less close to home."""
        x, y = tile or self.tile
        wild = float(self.world.fields["wild_level"][y, x])
        if self.frontier is None or self.frontier.home is None:
            return wild
        v = self.world.config.voxels_per_tile
        level = self.frontier.level_for(self.frontier.cell_of(x * v + v // 2, y * v + v // 2))
        return min(wild, level) if level else wild

    def chance(self, tile: tuple[int, int] | None = None) -> float:
        """Percent chance per hour of walking that something meets the party in a tile."""
        r, tile = self.rules, tile or self.tile
        p = clamp(r.meet_base + r.meet_per_level * self.danger(tile), 0.0, r.meet_max)
        return p * r.meet_settled if tile in self._settled else p

    # --------------------------------------------------------------- walk ----
    def go(self) -> Stop:
        """Walk on until the party arrives or something attacks it."""
        if self._over:
            raise TravelError("This journey is over.")
        log: list[str] = []
        while True:
            if self._night_left:
                hours, self._night_left = self._night_left, 0
                log += sleep(self.party, self.clock, hours, safe=True, place="camp", supplied=False,
                             rules=self.rest_rules).log
            if self.leg >= len(self.route.legs):
                self._over = True
                log.append(f"The party arrives after {self._since()} on the road.")
                return Stop(ARRIVED, self.route.path[-1], log=log)
            if self._must_camp():
                stop = self._camp(log)
                if stop is not None:
                    return stop
                continue
            stop = self._hour(log)
            if stop is not None:
                return stop

    def stop(self) -> Stop:
        """Break the journey off, after a defeat or because the player wants to look around."""
        self._over = True
        return Stop(STOPPED, self.tile)

    def _since(self) -> str:
        days, hours = divmod(round((self.clock.minutes - self.started) / MINUTES_PER_HOUR), 24)
        parts = [f"{n} {w}{'s' if n != 1 else ''}" for n, w in ((days, "day"), (hours, "hour")) if n]
        return " and ".join(parts) or "a short while"

    def _must_camp(self) -> bool:
        if self.remaining <= self.rules.push_on_hours:
            return False
        return self.since_camp >= self.rules.hours_per_day - 0.01 or self.clock.is_night

    def _night_hours(self) -> int:
        """Hours of sleep until the party walks on, at most a full night."""
        hours = math.ceil(self.clock.minutes_until(self.rules.break_camp) / MINUTES_PER_HOUR)
        return max(1, min(hours, self.rest_rules.max_hours))

    def _camp(self, log: list[str]) -> Stop | None:
        tile = self.tile
        hours = max(self._night_hours(), min(self.rest_rules.hours, self.rest_rules.max_hours))
        night = camp(self.party, self.clock, hours, world=self.world, tile=tile, danger=self.danger(tile),
                     settled=tile in self._settled, rng=self.rng, rules=self.rest_rules)
        self.camps += 1
        self.since_camp = 0.0
        log += night.log
        if night.ambush is None:
            return None
        self.fights += 1
        self._night_left = max(0, night.planned_hours - night.hours)
        return Stop(ENCOUNTER, tile, list(night.ambush.creatures), True, log)

    def _hour(self, log: list[str]) -> Stop | None:
        """Up to an hour of walking within one leg."""
        length = self.route.legs[self.leg]
        step = min(1.0, length - self.walked)
        if self.rules.hours_per_day - self.since_camp > 0.01:       # stop on time in the evening
            step = min(step, self.rules.hours_per_day - self.since_camp)
        tile = self.tile
        met = self.quiet <= 0 and not self.clock.is_quiet and self.rng.random() * 100 < self.chance(tile) * step
        before = self.clock.minutes
        self.clock.advance(max(1, round(step * MINUTES_PER_HOUR)))
        cured = fade_poison(self.party, before, self.clock.minutes, self.rest_rules)
        if cured:
            log.append(f"The poison has left {', '.join(cured)}.")
        self.walked += step
        self.since_camp += step
        self.quiet = max(0.0, self.quiet - step)
        if self.walked >= length - 1e-6:
            self.leg += 1
            self.walked = 0.0
        if not met:
            return None
        awake = sum(1 for m in (self.party.members if hasattr(self.party, "members") else self.party) if m.alive)
        pack = wandering_pack(self.world, tile, self.danger(tile), self.clock.is_dark, self.rng, self.rest_rules, awake, mean_level(self.party))
        if not pack:
            return None
        self.fights += 1
        self.quiet = self.rules.quiet_hours
        names: dict[str, int] = {}
        for c in pack:
            names[called(c.species, c.aspect)] = names.get(called(c.species, c.aspect), 0) + 1
        who = ", ".join(f"{n} {plural(k)}" if n > 1 else f"1 {k}" for k, n in names.items())
        log.append(f"On the road the party meets {who}.")
        return Stop(ENCOUNTER, tile, list(pack), False, log)
