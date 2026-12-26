"""M2 and M3: walks through the open land of every danger tier, and the fights they lead to.

    python tools/balance/land.py [--worlds 3 7 11] [--ahead 0] [--places 5] [--career 1]

In every place the party walks a square of 160 steps. Whatever attacks it is counted and taken off the map, so one
walk never pays twice for the same pack. Afterwards a sample of the fights is played by a party from ``career.py``,
rested before each. ``--ahead 10`` sends the party ten levels above the land.
"""
from __future__ import annotations

import pickle
import random
from collections import Counter, defaultdict
from statistics import median

from common import across, load_snapshots, mean, parser, party_at

STEPS = 160
TIERS = range(2, 10)
PLAYED = 12                  # fights played per tier and world


def walk(world_seed: int, tiers: tuple, ahead: float, places: int, snaps: dict) -> dict:
    """{tier: {"rates": fights per 100 steps per place, "fights": [...], "species": top share per place}}"""
    from gameui import combat
    from gameui.game import Game
    from worldgen import WorldConfig, generate_world
    from worldgen.stages.danger import level_of

    world = generate_world(WorldConfig.preset("smaller", seed=world_seed))
    game = Game(world)
    met: list[list] = []

    def fight(self, foes, *_args, **_kw):
        met.append(list(foes))
        for c in foes:
            self.sim.remove(c.uid)
        self._by_cell = None

    Game.fight = fight
    tiles = defaultdict(list)
    for y in range(world.config.height):
        for x in range(world.config.width):
            tiles[int(world.fields["danger"][y, x])].append((x, y))
    out = {}
    for tier in tiers:
        rng = random.Random(tier)
        level = level_of(tier) + ahead
        game.rpg = party_at(snaps, level)
        rng.shuffle(tiles[tier])
        row = out[tier] = {"rates": [], "fights": [], "species": []}
        mine = []
        for tile in tiles[tier][:30]:
            if len(row["rates"]) >= places:
                break
            if not game.place_in_tile(*tile):
                continue
            game.crossed()
            packs = {c.group: c.species for _, _, _, c in game.creatures_near(60) if c.temper == "hostile"}
            met.clear()
            steps = 0
            for i in range(STEPS):
                at = game.x, game.y
                game.town = None
                game.move(*[(1, 0), (0, 1), (-1, 0), (0, -1)][i * 4 // STEPS])
                steps += (game.x, game.y) != at
            if steps <= 50:                                  # water or walls on all sides
                continue
            row["rates"].append(100 * len(met) / steps)
            if len(packs) >= 4:
                row["species"].append((max(Counter(packs.values()).values()) / len(packs), len(set(packs.values()))))
            mine += met
        for foes in rng.sample(mine, min(PLAYED, len(mine))):
            party = party_at(snaps, level)
            b = combat.Battle(party, foes, seed=rng.getrandbits(30))
            need = {m.uid: max(1, m.cls.xp_for_level(m.level + 1, m.rules) - m.cls.xp_for_level(m.level, m.rules)) for m in party.members}
            r = b.enc.run()
            row["fights"].append({"packs": len({c.group for c in foes}), "heads": len(foes), "rounds": r.rounds, "won": r.winner == "party",
                                  "dead": sum(not m.alive for m in party.members),
                                  "xp": 100 * mean(r.shares.get(u, 0) / n for u, n in need.items())})
    return out


def report(results: list[dict]) -> None:
    print("danger  fights per 100 steps: mean (each world)   highest  places | packs heads (most) rounds median (most)  won %  deaths  "
          "level % per fight | commonest species %, kinds")
    for tier in TIERS:
        rows = [r[tier] for r in results if r[tier]["rates"]]
        if not rows:
            continue
        rates = [x for r in rows for x in r["rates"]]
        fights = [f for r in rows for f in r["fights"]]
        species = [s for r in rows for s in r["species"]]
        text = f"{tier:6}  {mean(rates):5.1f} ({', '.join(f'{mean(r['rates']):.1f}' for r in rows)})".ljust(50) + f"{max(rates):5.1f} {len(rates):7} | "
        if fights:
            text += (f"{mean(f['packs'] for f in fights):4.1f} {mean(f['heads'] for f in fights):5.1f} ({max(f['heads'] for f in fights):2}) "
                     f"{median(f['rounds'] for f in fights):8.0f} ({max(f['rounds'] for f in fights):2}) {100 * mean(f['won'] for f in fights):10.0f} "
                     f"{mean(f['dead'] for f in fights):7.2f} {mean(f['xp'] for f in fights):12.2f}      | ")
        if species:
            text += f"{100 * mean(s for s, _ in species):.0f} {mean(k for _, k in species):.1f}"
        print(text)


def main() -> None:
    ap = parser(__doc__)
    ap.add_argument("--worlds", type=int, nargs="+", default=[3, 7, 11])
    ap.add_argument("--ahead", type=float, default=0, help="levels the party is above the land")
    ap.add_argument("--places", type=int, default=5)
    ap.add_argument("--career", type=int, default=1, help="seed of the career the parties come from")
    args = ap.parse_args()
    snaps = load_snapshots(args.out, args.career)
    print(f"worlds {args.worlds}, party {args.ahead:+.0f} levels to the land")
    halves = [tuple(TIERS)[::2], tuple(TIERS)[1::2]]         # two jobs a world: four processors have something to do
    done = across(walk, [(w, half, args.ahead, args.places, snaps) for w in args.worlds for half in halves])
    report([{**a, **b} for a, b in zip(done[::2], done[1::2])])


if __name__ == "__main__":
    main()
