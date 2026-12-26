"""The game clock: one shared notion of time for the party, the creatures and the towns.

Time is counted in minutes since midnight of day 1. Whoever needs to react to
passing time (creature simulation, shop restocking, the user interface)
subscribes once and is called on every ``advance``. The module imports nothing
from the rest of the package, so any stage can use it.
"""
from __future__ import annotations

from typing import Callable

MINUTES_PER_HOUR = 60
MINUTES_PER_DAY = 24 * MINUTES_PER_HOUR

DAWN, DAY, DUSK, NIGHT = "dawn", "day", "dusk", "night"
# phase starts (hour of the day), in order; night wraps around midnight
PHASES = ((5, DAWN), (7, DAY), (19, DUSK), (21, NIGHT))
_NIGHT_LIGHT, _MOONLESS_LIGHT = 0.15, 0.05
MONTH, MOONLESS = 28, (13, 14, 15)      # nights from one new moon to the next, and those without a moon


class GameClock:
    """Minutes since midnight of day 1. A new game starts on day 1 at 08:00."""

    def __init__(self, minutes: int = 8 * MINUTES_PER_HOUR):
        self.minutes = int(minutes)
        self.quiet_until = 0            # no camp is ambushed before this minute, see ``keep_quiet``
        self.alms_after = 0             # from this minute on a temple helps a party that cannot pay
        self.fed_hours = 0.0            # hours of camp the party has used supplies for and not slept yet
        self._listeners: list[Callable[["GameClock", int], None]] = []

    # ------------------------------------------------------------------ read
    @property
    def day(self) -> int:
        """Day number, starting at 1."""
        return self.minutes // MINUTES_PER_DAY + 1

    @property
    def hour(self) -> int:
        return self.minutes // MINUTES_PER_HOUR % 24

    @property
    def minute(self) -> int:
        return self.minutes % MINUTES_PER_HOUR

    @property
    def time_of_day(self) -> float:
        """Hours since midnight as a fraction, 0.0 <= t < 24.0."""
        return (self.minutes % MINUTES_PER_DAY) / MINUTES_PER_HOUR

    @property
    def phase(self) -> str:
        return phase_at(self.hour)

    @property
    def is_night(self) -> bool:
        return self.phase == NIGHT

    @property
    def is_dark(self) -> bool:
        """Night, or the darker half of dawn and dusk."""
        return self.light < 0.5

    @property
    def is_moonless(self) -> bool:
        """A night around the new moon. The night belongs to the day it began on."""
        return self.is_dark and (self.minutes - MINUTES_PER_DAY // 2) // MINUTES_PER_DAY % MONTH in MOONLESS

    @property
    def darkness(self) -> int:
        """0 by daylight, 1 by moonlight, 2 without a moon: what ``rpg.Encounter`` takes as ``dark``."""
        return self.is_dark + self.is_moonless

    @property
    def light(self) -> float:
        """Daylight from 0.15 (night; 0.05 without a moon) to 1.0 (day), rising through dawn and falling through dusk."""
        t = self.time_of_day
        (dawn, _), (day, _), (dusk, _), (night, _) = PHASES
        if day <= t < dusk:
            return 1.0
        if dawn <= t < day:
            return round(_NIGHT_LIGHT + (1 - _NIGHT_LIGHT) * (t - dawn) / (day - dawn), 3)
        if dusk <= t < night:
            return round(1.0 - (1 - _NIGHT_LIGHT) * (t - dusk) / (night - dusk), 3)
        night_of = (self.minutes - MINUTES_PER_DAY // 2) // MINUTES_PER_DAY
        return _MOONLESS_LIGHT if night_of % MONTH in MOONLESS else _NIGHT_LIGHT

    def label(self) -> str:
        return f"Day {self.day}, {self.hour:02d}:{self.minute:02d}"

    def __str__(self) -> str:
        return f"{self.label()} ({self.phase})"

    def __repr__(self) -> str:
        return f"<GameClock {self}>"

    def minutes_until(self, hour: float) -> int:
        """Minutes until the clock next shows ``hour``; a full day if it shows it right now."""
        target = int(round(hour * MINUTES_PER_HOUR)) % MINUTES_PER_DAY
        return (target - self.minutes % MINUTES_PER_DAY - 1) % MINUTES_PER_DAY + 1

    # ----------------------------------------------------------------- write
    def subscribe(self, listener: Callable[["GameClock", int], None]) -> Callable:
        """``listener(clock, minutes_passed)`` is called after every advance. Returns the listener."""
        if listener not in self._listeners:
            self._listeners.append(listener)
        return listener

    def unsubscribe(self, listener: Callable) -> None:
        if listener in self._listeners:
            self._listeners.remove(listener)

    def advance(self, minutes: int = 1) -> list[str]:
        """Let time pass. Returns the phases that began on the way, in order."""
        minutes = int(minutes)
        if minutes < 0:
            raise ValueError("time only runs forward")
        if minutes == 0:
            return []
        start = self.minutes
        self.minutes += minutes
        began = phases_between(start, self.minutes)
        for listener in list(self._listeners):
            listener(self, minutes)
        return began

    def advance_hours(self, hours: float) -> list[str]:
        return self.advance(int(round(hours * MINUTES_PER_HOUR)))

    def advance_to(self, hour: float) -> int:
        """Run forward to the next time the clock shows ``hour``. Returns the minutes that passed."""
        minutes = self.minutes_until(hour)
        self.advance(minutes)
        return minutes

    def keep_quiet(self, hours: float) -> None:
        """Nothing attacks a sleeping party for the next ``hours`` (after an ambush or a defeat)."""
        self.quiet_until = max(self.quiet_until, self.minutes + int(round(hours * MINUTES_PER_HOUR)))

    @property
    def is_quiet(self) -> bool:
        return self.minutes < self.quiet_until

    # ------------------------------------------------------------------ save
    def to_dict(self) -> dict:
        return {"minutes": self.minutes, "quiet_until": self.quiet_until, "alms_after": self.alms_after,
                "fed_hours": self.fed_hours}

    @classmethod
    def from_dict(cls, data: dict) -> "GameClock":
        clock = cls(int(data.get("minutes", 8 * MINUTES_PER_HOUR)))
        clock.load(data)
        return clock

    def load(self, data: dict) -> None:
        """Set the time from ``to_dict`` without anyone living through it."""
        self.minutes = int(data.get("minutes", self.minutes))
        self.quiet_until = int(data.get("quiet_until", 0))
        self.alms_after = int(data.get("alms_after", 0))
        self.fed_hours = float(data.get("fed_hours", 0.0))


def phase_at(hour: float) -> str:
    """Phase of the day at an hour of the day (0 <= hour < 24)."""
    name = NIGHT
    for start, phase in PHASES:
        if hour >= start:
            name = phase
    return name


def phases_between(start: int, end: int) -> list[str]:
    """Phases that begin in the minute range (start, end], in order."""
    out = []
    day = start // MINUTES_PER_DAY
    while day * MINUTES_PER_DAY <= end:
        for hour, phase in PHASES:
            at = day * MINUTES_PER_DAY + hour * MINUTES_PER_HOUR
            if start < at <= end:
                out.append(phase)
        day += 1
    return out
