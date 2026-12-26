"""M8: the fight for the Divine tier, against the spirit of a boss and its echoes, in dungeons of every theme.

    python tools/balance/spirits.py [--careers 1 2 3 4] [--repeats 3]

Rested parties from ``career.py`` of level 30 to 50 stand in the hall of a slain last boss and meditate. One member, in turn,
is ready for the trial. The numbers to turn are ``SPIRITS`` in ``worldgen/dungeon/trials.py``.
"""
from __future__ import annotations

from common import across, load_snapshots, mean, parser, party_at

LEVELS = (30, 35, 40, 45, 50)
FLOORS = 6


def trial(career: int, snaps: dict, repeats: int) -> list[dict]:
    from worldgen.dungeon import THEMES, Delve, generate_dungeon
    from worldgen.play.clock import GameClock
    from worldgen.rpg import LEGENDARY
    from worldgen.rpg.dao import PATH_BY_KEY
    out = []
    for level in LEVELS:
        for i, theme in enumerate(sorted(THEMES)):
            for k in range(repeats):
                party = party_at(snaps, level)
                m = party.members[(i + k) % len(party.members)]
                d = generate_dungeon(1000 * level + 77 * k + i, level - 3 - FLOORS, FLOORS, theme)
                m.path = m.path or "blade"
                skill = next(iter(PATH_BY_KEY[m.path].skills))
                m.skills[skill], m.tiers[skill], m.insights = 100, LEGENDARY, set()
                d.trials = {"divine": (skill,)}
                delve = Delve(d, party, clock=GameClock())
                delve.depth = d.depth
                f = delve.floor
                delve.pos = delve.prev = f.rooms[f.boss].center
                delve.here.cleared.add(f.boss)
                delve.do("meditate")
                r = delve.fight.run()
                notes = delve.after_fight()
                out.append({"level": level, "theme": theme, "won": r.winner == "party", "rounds": r.rounds,
                            "insight": any(n.kind == "insight" for n in notes), "dead": sum(not x.alive for x in party.members)})
    return out


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--careers", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()
    fights = sum(across(trial, [(s, load_snapshots(args.out, s), args.repeats) for s in args.careers]), [])
    print("              fights  won %  insight %  deaths  rounds")
    for key in ("level", "theme"):
        for v in sorted({f[key] for f in fights}):
            fs = [f for f in fights if f[key] == v]
            print(f"{key} {v:7} {len(fs):6} {100 * mean(f['won'] for f in fs):6.0f} {100 * mean(f['insight'] for f in fs):10.0f} "
                  f"{mean(f['dead'] for f in fs):7.1f} {mean(f['rounds'] for f in fs):7.0f}")


if __name__ == "__main__":
    main()
