"""Is a spirit beast worth its place? Parties from ``career.py`` in which one member makes room for a beast of the same level.

    python tools/balance/beasts.py [--careers 1 2 3 4] [--trials 6] [--raised]

One line per kind: share of the party's hit points lost and of fights won, by level, against foes some levels above it. The
measures are ``hero``, the party as it was, and ``nobody``, the party with the place left empty. ``--raised``: the beasts have
spent their points on arts and fed on the best essence of their level, otherwise they are as wild ones come. The one who makes room is
each of the others in turn (``--slots``), the foes are the same for all lines. The numbers to turn are ``HIDE``, ``AIM``, ``MIGHT`` and
``GENTLE`` in ``worldgen/rpg/beasts.py``.
"""
from __future__ import annotations

from common import across, load_snapshots, mean, parser, party_at

LEVELS = (3, 6, 10, 15, 20, 28, 36, 44)
FOES_ABOVE = {3: 2, 6: 3, 10: 4, 15: 6, 20: 7, 28: 8, 36: 8, 44: 8}        # hard fights: an easy one shows no difference


def fights(career: int, level: int, snaps: dict, trials: int, slots: list[int], raised: bool) -> dict:
    from worldgen import rpg
    from worldgen.core import py_rng
    from worldgen.data import fauna
    pool = [c for c in fauna.FAUNA if not c.benign and abs(c.level - min(level, 18)) <= 3]
    out: dict[str, list] = {}
    for trial in range(trials):
        for slot in slots:
            for who in ("hero", "nobody", *(k.key for k in rpg.SPIRIT_BEASTS)):
                party = party_at(snaps, level)
                old = party.members[slot]
                if who != "hero":
                    party.members.pop(slot)
                if who not in ("hero", "nobody"):
                    beast = rpg.spirit_beast(who, seed=1000 * career + 10 * trial + slot, level=old.level)
                    if raised:
                        beast.core = beast.appetite
                        beast.follow_instinct()
                        beast.rest()
                    party.members.insert(slot, beast)
                rng = py_rng("beasts", career, level, trial, slot)
                groups = []
                for _ in range(rng.randint(2, 3)):
                    c = rng.choice(pool)
                    t = rpg.MonsterTemplate.from_creature(c, level=level + FOES_ABOVE[level])
                    groups.append([t.spawn(rng) for _ in range(rng.randint(c.group[0], min(c.group[1], 6)))])
                hp = sum(m.hp for m in party)
                won = rpg.Encounter(party, groups, seed=trial).run().winner == "party"
                out.setdefault(who, []).append((1 - sum(m.hp for m in party) / hp, won))
    return out


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--careers", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--trials", type=int, default=6)
    ap.add_argument("--slots", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--raised", action="store_true")
    args = ap.parse_args()
    jobs = [(s, lv, load_snapshots(args.out, s), args.trials, args.slots, args.raised) for lv in reversed(LEVELS) for s in args.careers]
    got = dict(zip([(j[1], j[0]) for j in jobs], across(fights, jobs)))
    print(f"{'lost / won':12}" + "".join(f"{lv:>10}" for lv in LEVELS) + "      mean")
    for who in next(iter(got.values())):
        cells = [sum((got[lv, s][who] for s in args.careers), []) for lv in LEVELS]
        cells = [(mean(a for a, _ in c), mean(b for _, b in c)) for c in cells]
        print(f"{who:12}" + "".join(f"  {100 * a:3.0f} /{100 * b:3.0f}" for a, b in cells)
              + f"   {100 * mean(a for a, _ in cells):4.1f} /{100 * mean(b for _, b in cells):3.0f}")


if __name__ == "__main__":
    main()
