"""What a leader can do for its followers instead of striking: the commands of bosses.

A ``MonsterTemplate`` lists the keys it knows in ``rally``. A command takes one of the leader's
actions and needs its voice, so a leader that is silenced, asleep or paralysed cannot give one,
and what it gave is lost when it dies. Every command also wakes sleeping followers and ends their fear.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import rules as R


@dataclass(frozen=True)
class Command:
    key: str
    name: str
    text: str                       # "{leader} ..."
    condition: str | None = None    # laid on every follower
    strength: int = 1
    turns: int = 4
    heal: float = 0.0               # share of a follower's hit points restored
    calls: int = 0                  # how many more creatures answer
    limit: int = 99                 # times it can be given in one fight


COMMANDS = {c.key: c for c in (
    Command("fury", "Fury", "{leader} whips its followers into a fury!", R.EMPOWERED),
    Command("haste", "Haste", "{leader} drives its followers on, faster and faster!", R.HASTED),
    Command("shelter", "Shelter", "{leader} calls its followers into close order!", "armored", 3),
    Command("mend", "Mend", "{leader} closes the wounds of its followers!", heal=0.25, limit=3),
    Command("brood", "Brood", "{leader} calls, and more come crawling from the dark!", calls=3, limit=3),
)}
