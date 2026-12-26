"""Things on the ground: finds that no pack had room for, and what the party put down.

They lie in one place (a tile of the world, or a floor of a dungeon) and can be picked up from anywhere in it. After
a day they are gone, so the ground is no storehouse.
"""
from __future__ import annotations

from ..rpg.items import ITEM_BY_KEY
from ..rpg.loot import hand_out, handed_text

LIES = 24 * 60                      # minutes until somebody else has taken it


class Piles:
    def __init__(self, clock):
        self.clock = clock
        self._lying: dict[tuple, dict[str, list[int]]] = {}      # place -> item key -> [count, minute it was laid down]

    def lay(self, place: tuple, key: str, count: int = 1) -> None:
        row = self._lying.setdefault(tuple(place), {}).setdefault(key, [0, 0])
        row[0] += count
        row[1] = self.clock.minutes

    def collect(self, party, place: tuple) -> None:
        """Lay down what the members were given and had no room for (``Character.left``)."""
        for m in party.members:
            for key, n in m.left.items():
                self.lay(place, key, n)
            m.left.clear()

    def _clear(self) -> None:
        old = self.clock.minutes - LIES
        self._lying = {place: rows for place, all_ in self._lying.items()
                       if (rows := {k: r for k, r in all_.items() if r[0] > 0 and r[1] > old})}

    def counts(self) -> dict[str, int]:
        """Pieces of every item that lie anywhere: the party may still pick them up."""
        self._clear()
        out: dict[str, int] = {}
        for rows in self._lying.values():
            for key, row in rows.items():
                out[key] = out.get(key, 0) + row[0]
        return out

    def here(self, place: tuple) -> list[tuple]:
        """(item, count) of what lies in a place, the dearest first."""
        self._clear()
        rows = [(ITEM_BY_KEY[k], r[0]) for k, r in self._lying.get(tuple(place), {}).items() if k in ITEM_BY_KEY]
        return sorted(rows, key=lambda t: (-t[0].value, t[0].name))

    def take(self, party, place: tuple, key: str | None = None) -> str:
        """Hand out what lies here, all of it or one kind, the dearest first. Returns a line for the log."""
        rows = [(it, n) for it, n in self.here(place) if key in (None, it.key)]
        if not rows:
            return "Nothing lies here."
        members, taken = [m for m in party.members if m.alive], []
        for it, n in rows:
            shares = [(m, k) for m, k in hand_out(members, it, n, leave=False) if m is not None]
            self._lying[tuple(place)][it.key][0] -= sum(k for _, k in shares)
            if shares:
                taken.append(handed_text(it, shares))
        left = len(self.here(place)) if key is None else 0
        if not taken:
            return "The packs are full. Drop something first."
        return " ".join(taken) + (" The rest does not fit." if left else "")

    def to_dict(self) -> list:
        self._clear()
        return [[list(place), rows] for place, rows in self._lying.items()]

    def load(self, data: list) -> None:
        self._lying = {tuple(place): {k: list(r) for k, r in rows.items()} for place, rows in data}
