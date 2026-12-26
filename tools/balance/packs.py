"""M6: how much of the loot of three dungeon floors stays behind because no pack has room for it.

    python tools/balance/packs.py [--trips 8]

Everything is picked up in the order it is found, so a player who keeps the best pieces loses less.
"""
from __future__ import annotations

import random

from common import across, parser

LEVELS = (3, 10, 20, 35)
SIZES = (1, 2, 3, 6)
BAGS = (0, 1, 3)


def trip(members: int, level: int, seed: int, bags: int, rng) -> tuple[int, int]:
    """(value of all finds, value left behind) on three floors for the level."""
    from gameui.party import DEFAULT_PARTY
    from worldgen.dungeon import THEMES, generate_dungeon, spawn_pack
    from worldgen.rpg import create_party, loot
    themes = sorted(THEMES)
    ms = create_party(DEFAULT_PARTY[:members], seed=seed).members
    for m in ms:
        for _ in range(bags):
            m.give("small_spatial_bag")
        m.give("supplies", 6)
    total = left = 0
    for f in generate_dungeon(seed, max(1, level - 2), 3, themes[seed % len(themes)]).floors:
        drops = [loot.roll_loot([m for g in spawn_pack(p, rng, 6, members=members) for m in g], rng) for p in list(f.packs.values()) + list(f.wandering)[:2]]
        drops += [loot.treasure_chest(c.level, rng, c.rich) for c in f.chests.values()]
        for it, n in (row for d in drops for row in d.items):
            total += it.value * n
            left += sum(it.value * k for who, k in loot.hand_out(ms, it, n) if who is None)
    return total, left


def row(level: int, trips: int) -> str:
    rng = random.Random(level)
    cells = []
    for n in SIZES:
        shares = []
        for b in BAGS:
            got = [trip(n, level, s, b, rng) for s in range(trips)]
            shares.append(f"{100 * sum(x for _, x in got) / max(1, sum(t for t, _ in got)):3.0f} %")
        cells.append(" /".join(shares))
    return f"{level:5} | " + " | ".join(cells)


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--trips", type=int, default=8)
    args = ap.parse_args()
    print("share of the loot value left behind, without bags / with one / with three small bags each")
    print("level | " + " | ".join(f"{n} member{'s' if n > 1 else ''}".ljust(19) for n in SIZES))
    print("\n".join(across(row, [(lv, args.trips) for lv in LEVELS])))


if __name__ == "__main__":
    main()
