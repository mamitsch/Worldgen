"""M4: dungeons at the level the game recommends for them.

    python tools/balance/dungeons.py [--fights 12] [--careers 1 2 3 4] [--shift 0]

One dungeon each under land of danger 2, 4, 6 and 8, in every theme. A rested party from ``career.py`` of the level that
``Dungeon.recommended`` names fights the packs of floor 1 and 4 and the bosses of floor 3 and 6, and the bosses
once more four floors deeper than recommended. ``--shift -1`` sends parties a level lower than recommended.
"""
from __future__ import annotations

import random
from collections import defaultdict

from common import across, load_snapshots, mean, parser, party_at

TIERS = (2, 4, 6, 8)
FLOORS = (1, 4)
BOSSES = (3, 6)


def fight(party, pack, seed: int) -> dict:
    from worldgen import rpg
    from worldgen.dungeon import spawn_pack
    r = rpg.Encounter(party, spawn_pack(pack, random.Random(seed), len(party.members)), seed=seed).run()
    return {"won": r.winner == "party", "lost": r.winner == "monsters", "dead": sum(not m.alive for m in party.members), "rounds": r.rounds,
            "species": [g[0] for g in pack.groups], "kind": pack.kind, "variant": pack.variant}


def measure(tier: int, fights: int, careers: list, shift: int) -> dict:
    """{(what, floor, recommended level): [fight, ...]}"""
    from worldgen.dungeon import THEMES, generate_dungeon
    from worldgen.dungeon.gen import HORDE, STANDARD, UNIQUE, make_boss, make_pack
    from worldgen.stages.danger import level_of
    out, rng = defaultdict(list), random.Random(tier)
    for theme in sorted(THEMES):
        d = generate_dungeon(tier, round(level_of(tier)), 6, theme)
        for i in range(fights):
            snaps = careers[i % len(careers)]
            for depth in FLOORS:
                kind = rng.choices((STANDARD, HORDE, UNIQUE), (6, 3, 1))[0]
                pack = make_pack(rng, 0, 0, kind, d.floor(depth).tier, theme)
                out["floor", depth, d.recommended(depth)].append(fight(party_at(snaps, d.recommended(depth) + shift), pack, rng.getrandbits(30)))
            for depth in BOSSES:
                boss = make_boss(rng, 0, 0, d.floor(depth).tier, theme)
                out["boss", depth, d.recommended(depth)].append(fight(party_at(snaps, d.recommended(depth) + shift), boss, rng.getrandbits(30)))
                boss = make_boss(rng, 0, 0, d.floor(depth).tier + 4, theme)
                out["boss+4", depth, d.recommended(depth)].append(fight(party_at(snaps, d.recommended(depth) + shift), boss, rng.getrandbits(30)))
    return dict(out)


def report(results: list[dict]) -> None:
    species = defaultdict(list)
    print("danger  what     floor  level  fights  won %  wiped out %  without a death %  deaths  rounds")
    for tier, res in zip(TIERS, results):
        for (what, depth, level), fs in sorted(res.items(), key=lambda t: (t[0][0] != "floor", t[0])):
            print(f"{tier:6}  {what:7} {depth:6} {level:6} {len(fs):7} {100 * mean(f['won'] for f in fs):6.0f} {100 * mean(f['lost'] for f in fs):12.0f} "
                  f"{100 * mean(not f['dead'] for f in fs):18.0f} {mean(f['dead'] for f in fs):7.2f} {mean(f['rounds'] for f in fs):7.1f}")
            for f in fs:
                if what == "floor":
                    species[f["species"][0]].append((tier, depth, f))
                else:
                    species[what, f["variant"]].append((tier, depth, f))
    print("\nhardest, 12 fights or more: fights, without a death %, wiped out %")
    rows = [(mean(not f["dead"] for *_, f in fs), k, fs) for k, fs in species.items() if len(fs) >= 12 and isinstance(k, str)]
    for clean, k, fs in sorted(rows, key=lambda r: r[:2])[:12]:
        print(f"  {k:22} {len(fs):4} {100 * clean:4.0f} {100 * mean(f['lost'] for *_, f in fs):4.0f}   (danger, floor) {sorted({(t, d) for t, d, _ in fs})}")
    print("\nbosses by variant: fights, won %")
    for k, fs in sorted((k, fs) for k, fs in species.items() if isinstance(k, tuple)):
        print(f"  {k[0]:7} {k[1]:8} {len(fs):4} {100 * mean(f['won'] for *_, f in fs):4.0f}")


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--fights", type=int, default=12, help="fights per theme, floor and tier")
    ap.add_argument("--careers", type=int, nargs="+", default=[1, 2, 3, 4])
    ap.add_argument("--shift", type=int, default=0, help="levels the party is above the recommended one")
    args = ap.parse_args()
    careers = [load_snapshots(args.out, s) for s in args.careers]
    report(across(measure, [(t, args.fights, careers, args.shift) for t in TIERS]))


if __name__ == "__main__":
    main()
