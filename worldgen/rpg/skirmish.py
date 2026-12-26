"""A fight the party has no part in: guards against a pack, one group of monsters against another."""
from __future__ import annotations

from .combat import Encounter, Result, encounter_from_creatures
from .monsters import Monster


def spawn_creatures(creatures: list, seed: int = 0) -> list[tuple[Monster, object]]:
    """Placed creatures as combatants: (monster, creature) pairs. What they have suffered already counts."""
    waiting: dict[str, list] = {}
    for c in creatures:
        waiting.setdefault(c.species, []).append(c)
    out = []
    for m in encounter_from_creatures([], creatures, seed).monsters.actors:
        c = waiting[m.template.key].pop(0)
        hurt = getattr(c, "hurt", 0.0)
        if hurt:
            m.hp = max(1, round(m.max_hp * (1 - hurt)))
        out.append((m, c))
    return out


class Skirmish(Encounter):
    """Both sides play themselves. ``defenders`` stand where the party would. No experience and no loot."""

    def __init__(self, defenders: list[Monster], attackers: list, seed: int = 0, dark: bool = False):
        super().__init__(defenders, attackers, seed=seed, dark=dark, award_xp=False, loot=False)

    def _finish(self) -> None:
        for side in (self.party, self.monsters):
            side.clouds.clear()
        self.result = Result(self.winner, self.round_no, events=self.events)
