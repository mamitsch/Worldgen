"""Watch the life simulation in the terminal.

    python -m worldgen.sim --seed 7 --size smaller --ticks 400 --every 100
    python -m worldgen.sim --seed 7 --monster-roam 3      # monsters stray three times as far

Activates the start cell (and with --neighbours the eight cells around it),
runs the simulation and prints a small map of the surface every few ticks:
``.`` grass, ``,`` grazed ground, ``~`` water, lower case = wildlife,
upper case = monsters, ``@`` the party if one is placed with --party.
"""
from __future__ import annotations

import argparse
import json

import numpy as np

from .. import WorldConfig, generate_world
from ..data import fauna as A
from .life import GRID, LAND, LifeSim, SimConfig


def start_tile(world) -> tuple[int, int]:
    """A green land tile near the middle latitudes: a place a game would start in."""
    f = world.fields
    ys, xs = np.nonzero((f["water"] == 0) & (f["vegetation"] > 50))
    if not len(xs):
        ys, xs = np.nonzero(f["water"] == 0)
    i = len(xs) // 2
    return int(xs[i]), int(ys[i])


def render(sim: LifeSim, scale: int = 2) -> str:
    """Surface of the canvas as text, ``scale`` sim cells per character."""
    step = GRID * scale
    W, H = sim._size
    forage, cap = sim.field("forage"), sim.field("capacity")
    rows = [[" "] * (W // step) for _ in range(H // step)]
    for j in range(H // step):
        for i in range(W // step):
            sl = slice(i * scale, (i + 1) * scale), slice(j * scale, (j + 1) * scale)
            c = cap[sl].mean()
            land = (sim._stand[LAND, i * step:(i + 1) * step, j * step:(j + 1) * step] >= 0).mean()
            rows[j][i] = "~" if land < 0.5 else ("," if forage[sl].mean() < 0.6 * c else ".")
    for c in sim.creatures(layer=0):
        lx, ly = sim._local(c.x, c.y)
        ch = c.species[0]
        rows[int(ly) // step][int(lx) // step] = ch.lower() if A.BY_KEY[c.species].benign else ch.upper()
    for ax, ay, layer in sim.actors:
        lx, ly = sim._local(ax, ay)
        if layer == 0 and 0 <= lx < W and 0 <= ly < H:
            rows[int(ly) // step][int(lx) // step] = "@"
    return "\n".join("".join(r) for r in rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="python -m worldgen.sim", description=__doc__.split("\n")[0])
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--size", default="smaller")
    ap.add_argument("--tile", type=int, nargs=2, metavar=("X", "Y"), help="world tile of the start cell")
    ap.add_argument("--level", type=float, default=None, help="monster level of the start cell")
    ap.add_argument("--neighbours", action="store_true", help="also activate the eight cells around the start cell")
    ap.add_argument("--ticks", type=int, default=300)
    ap.add_argument("--every", type=int, default=100, help="print the map every N ticks (0 = only at the end)")
    ap.add_argument("--roam", type=float, default=1.0, help="roam range of all creatures, times this")
    ap.add_argument("--monster-roam", type=float, default=1.0, help="roam range of monsters, times this")
    ap.add_argument("--party", action="store_true", help="put the party in the middle of the start cell")
    ap.add_argument("--json", action="store_true", help="print the final statistics as JSON only")
    args = ap.parse_args(argv)

    size = int(args.size) if args.size.isdigit() else args.size
    world = generate_world(WorldConfig.preset(size, seed=args.seed))
    cfg = world.config
    sim = LifeSim(world, SimConfig(roam_scale=args.roam, monster_roam_scale=args.monster_roam))
    start = world.area_of_tile(*(args.tile or start_tile(world)), level=args.level)
    sim.activate(0, 0, area=start)
    if args.neighbours:
        e = start.width
        for dx in (-e, 0, e):
            for dy in (-e, 0, e):
                if (dx or dy) and 0 <= start.ry + dy <= cfg.region_height - e:
                    sim.activate(start.rx + dx, start.ry + dy, e, e, level=0)
    if args.party:
        s = cfg.chunk_size
        sim.set_actors([(start.origin[0] + start.width * s // 2, start.origin[1] + start.height * s // 2, 0)])
    done, events = 0, []
    while True:
        if not args.json and (args.every or done >= args.ticks):
            print(f"--- tick {sim.tick}: {sim.stats()}")
            print(render(sim))
        if done >= args.ticks:
            break
        n = min(args.every or args.ticks, args.ticks - done)
        events += sim.step(n)
        done += n
    summary = dict(sim.stats(), kills=sum(e["type"] == "kill" for e in events),
                   births=sum(e["type"] == "birth" for e in events))
    print(json.dumps(summary) if args.json else f"kills {summary['kills']}, births {summary['births']}")


if __name__ == "__main__":
    main()
