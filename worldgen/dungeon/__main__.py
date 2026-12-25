"""Show a dungeon, or send a party through it on autopilot.

    python -m worldgen.dungeon --seed 7                 # the dungeons of a pocket world
    python -m worldgen.dungeon --seed 7 --site 4        # the floors under one ruin
    python -m worldgen.dungeon --surface 2 --floors 3 --play --party-level 4
"""
from __future__ import annotations

import argparse

from . import Delve, autoplay, dungeon_sites, generate_dungeon


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--preset", default="pocket")
    ap.add_argument("--site", type=int, help="site id of a ruin or vault of the world")
    ap.add_argument("--surface", type=int, help="surface level; builds a dungeon without a world")
    ap.add_argument("--floors", type=int, default=3)
    ap.add_argument("--play", action="store_true", help="send a party through on autopilot")
    ap.add_argument("--party-level", type=int, default=3)
    a = ap.parse_args()
    if a.surface is not None:
        dungeon = generate_dungeon(a.seed, a.surface, a.floors)
    else:
        from .. import WorldConfig, generate_world
        world = generate_world(WorldConfig.preset(a.preset, seed=a.seed))
        if a.site is None:
            for s in dungeon_sites(world):
                d = world.dungeon(s.id)
                print(f"site {s.id:3d}  {d.name:32s} {d.theme:6s} surface level {d.surface_level:2d}, {d.depth} floors, "
                      f"entrance at {d.entrance}")
            return
        dungeon = world.dungeon(a.site)
    print(f"{dungeon.name}: {dungeon.theme}, surface level {dungeon.surface_level}, {dungeon.depth} floors")
    for f in dungeon.floors:
        print(f"\nFloor {f.depth} (monster level {f.tier})" + ("  BOSS" if f.boss is not None else ""))
        print("\n".join(f.text()))
        for p in f.packs.values():
            print(f"  {p.kind:8s} {p.describe()}")
    if a.play:
        from ..play import GameClock
        from ..rpg import create_party
        party = create_party([("Brenna", "dwarf", "fighter"), ("Kell", "human", "samurai"), ("Pip", "hobbit", "thief"),
                              ("Ysa", "elf", "ranger"), ("Ol", "human", "priest"), ("Sil", "elf", "mage")], seed=a.seed)
        import random
        rng = random.Random(a.seed)
        for m in party.members:
            m.gain_xp(m.cls.xp_for_level(a.party_level), rng)
        delve = Delve(dungeon, party, clock=GameClock())
        print(f"\nA party of level {a.party_level} goes in.\n")
        for n in autoplay(delve):
            if n.kind not in ("nothing", "wall", "item"):
                print(f"  {n.text}")
        print(f"\nEnd: {delve.over or 'still inside'} on floor {delve.depth}, "
              f"{len(delve.alive)} of {len(party.members)} alive, {sum(m.gold for m in party.members)} gold.")
        print("\n".join(delve.text()))


if __name__ == "__main__":
    main()
