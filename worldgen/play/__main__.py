"""Demo: a day in town, a night outside, new land and a waystone.  python -m worldgen.play --seed 7 --danger 4"""
from __future__ import annotations

import argparse

from .. import WorldConfig, generate_world
from ..rpg import create_party
from . import Frontier, GameClock, ServiceBook, ShopError, Waystones, camp, settlement_tier


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--size", default="pocket")
    ap.add_argument("--danger", type=float, default=3.0, help="monster level of the camp site")
    args = ap.parse_args()
    world = generate_world(WorldConfig.preset(args.size, seed=args.seed))
    party = create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ("Ol", "human", "priest"),
                          ("Pip", "hobbit", "thief")], seed=args.seed)
    clock = GameClock()
    book = ServiceBook(world, clock)
    site = max((s for s in world.sites if settlement_tier(s)), key=settlement_tier, default=None)
    if site is None:
        print("This world has no living settlement.")
        return
    town = book.at(site)
    print(f"{clock}: the party arrives in {town.name}.")
    for row in town.listing():
        print(f"  {row['service']:15} {row['name']}")
    for shop in town.shops:
        print(f"\n{shop.name} ({shop.kind_name}, {shop.gold} gold)")
        for r in shop.listing(party.members[0])[:8]:
            print(f"  {r['name']:24} {r['price']:5} gold  x{r['stock']}")
    try:
        print("\n" + str(town.shop("alchemist" if len(town.shops) > 1 else "general")
                         .buy(party, party.members[2], "heal_potion")))
    except ShopError as err:
        print(f"\n{err}")
    for m in party.members:
        m.hp = max(1, m.hp // 2)
    clock.advance_to(20)
    print(f"\n{clock}")
    for line in town.inn.stay(party, clock, "common").log:
        print(" ", line)
    clock.advance_to(21)
    print(f"\n{clock}: the next night the party camps in the wild.")
    night = camp(party, clock, world=world, tile=(site.x, site.y), danger=args.danger)
    for line in night.log:
        print(" ", line)
    if night.ambush:
        result = night.encounter(party).run()
        print(f"  The fight ends after {result.rounds} rounds: {result.winner} win.")
    explore(world, party, clock, site)


def explore(world, party, clock, site) -> None:
    """Walk out of the home cell, then go from the waystone of the town to another one."""
    frontier = Frontier(world, None, clock)
    stones = Waystones(world, clock, frontier)
    here = stones.of(site)
    v = world.config.voxels_per_tile
    x, y = here.position if here else (site.x * v + v // 2, site.y * v + v // 2)
    frontier.start(x, y)
    print(f"\n{clock}: the party leaves {site.name} and walks east.")
    for _ in range(2):
        x = frontier.rect(frontier.here)[2]
        clock.advance(frontier.side)
        crossing = frontier.move(x, y)
        print(f"  {crossing.text}  [cell {crossing.cell}, level given: {crossing.record.level or 'wild'}]")
    if here is None:
        return
    stones.touch(here)
    homes = sorted((s for s in world.sites if settlement_tier(s) and s is not site),
                   key=lambda s: (s.x - site.x) ** 2 + (s.y - site.y) ** 2)
    for s in homes[:3]:                                          # as if the party had been there before
        if stones.of(s) is not None:
            stones.touch(stones.of(s))
    rows = stones.destinations(here, party)
    print(f"\n{here.name}:")
    for r in rows:
        print(f"  {r['name']:30} {r['distance']:5.1f} tiles  {r['toll']:4} gold  {'touched' if r['known'] else 'told of'}")
    if not rows:
        return
    for m in party.members:
        m.gold += 50
    try:
        for line in stones.travel(party, here, rows[0]["id"]).log:
            print(" ", line)
    except ShopError as err:
        print(" ", err)
    print(f"  {clock}: {frontier.summary()}")


if __name__ == "__main__":
    main()
