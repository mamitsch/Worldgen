"""The other way to create a character: fate rolls it, and the player looks for the one that is theirs.

People, blood, root, training, the seven values and the gift are fixed (``worldgen.rpg.fate``). Free are the
profession, the place of each value, name and sex. Rolls can be leafed back through, and a few kept aside.
"""
from __future__ import annotations

import random

from worldgen import rpg
from worldgen.data.lore import folk
from worldgen.words import a

from .party import ATTRIBUTE_NAMES

HISTORY = 500                       # rolls that can be leafed back to
KEEP = 4                            # rolls kept aside at a time


class FateRoll:
    def __init__(self, seed: int | None = None):
        """``seed`` None: other rolls every time, also in the same world."""
        self.rng = random.Random(seed)
        self.rolls: list = []                       # [fate, profession, order], the choices stay with the roll
        self.at = -1
        self.kept: list = []
        self.count = 0
        self.wish: str | None = None                # profession picked by hand; rolls that allow it start with it
        self.picked: str | None = None              # attribute whose value is about to change places
        self.roll()

    # ----------------------------------------------------------- leafing ----
    @property
    def now(self) -> list:
        return self.rolls[self.at]

    @property
    def fate(self) -> "rpg.Fate":
        return self.now[0]

    @property
    def cls(self) -> str:
        return self.now[1]

    @property
    def order(self) -> dict[str, int]:
        return self.now[2]

    def roll(self) -> None:
        fate = rpg.roll_fate(self.rng)
        cls = self.wish if self.wish and fate.allows(self.wish) else fate.advice()
        self.rolls = (self.rolls + [[fate, cls, fate.arrange(cls)]])[-HISTORY:]
        self.at, self.picked = len(self.rolls) - 1, None
        self.count += 1

    def leaf(self, step: int) -> bool:
        """To an earlier roll (-1) or a later one (1)."""
        to = self.at + step
        if not 0 <= to < len(self.rolls):
            return False
        self.at, self.picked = to, None
        return True

    @property
    def is_kept(self) -> bool:
        return any(k is self.now for k in self.kept)

    def keep(self) -> str:
        """Put this roll aside, or let it go again."""
        if self.is_kept:
            self.kept = [k for k in self.kept if k is not self.now]
            return "Let go."
        if len(self.kept) >= KEEP:
            return f"Only {KEEP} rolls can be kept. Let one go first."
        self.kept.append(self.now)
        return "Kept. Roll on, it waits below the attributes."

    def recall(self, i: int) -> None:
        if not 0 <= i < len(self.kept):
            return
        roll = self.kept[i]
        if not any(r is roll for r in self.rolls):                # leafed out of the history long ago
            self.rolls.append(roll)
        self.at, self.picked = next(k for k, r in enumerate(self.rolls) if r is roll), None

    def recall_next(self) -> None:
        """The next of the kept ones, around in a circle."""
        i = next((k for k, r in enumerate(self.kept) if r is self.now), -1)
        self.recall((i + 1) % max(1, len(self.kept)))

    def used(self) -> None:
        """This one has joined the party: nobody is born twice."""
        gone = self.now
        self.rolls = [r for r in self.rolls if r is not gone]
        self.kept = [r for r in self.kept if r is not gone]
        self.roll()

    # ----------------------------------------------------------- choices ----
    def set_class(self, cls: str) -> str:
        """Take up a profession; the values go where it needs them. Returns what to tell the player."""
        name = rpg.CLASS_BY_KEY[cls].name
        self.wish = cls
        if not self.fate.allows(cls):
            return f"These values cannot make {a(name)}. The next roll that can will start as one."
        self.now[1:] = [cls, self.fate.arrange(cls)]
        self.picked = None
        return f"The values are arranged for {a(name)}. Swap them as you like."

    def pick(self, attr: str) -> None:
        """First the one attribute, then the other: their values change places."""
        if self.picked is None:
            self.picked = attr
            return
        order = self.order
        order[self.picked], order[attr] = order[attr], order[self.picked]
        self.picked = None

    @property
    def obstacle(self) -> str | None:
        """Why the character cannot be created as it stands."""
        short = self.fate.missing(self.cls, self.order)
        if not short:
            return None
        return f"{a(rpg.CLASS_BY_KEY[self.cls].name).capitalize()} needs " + ", ".join(f"{ATTRIBUTE_NAMES[k]} {v}" for k, v in short.items()) + "."


def origin(fate: "rpg.Fate") -> str:
    """"Human", "Fox Yao", "Ape Half Yao"."""
    return (f"{rpg.BLOOD_BY_KEY[fate.blood].name} " if fate.blood else "") + folk(fate.people).title()


def label(fate: "rpg.Fate") -> str:
    """A roll in a few words, for the list of those kept."""
    return f"{origin(fate)}, {fate.total}" + (f", {fate.gift.name}" if fate.gift else "")
