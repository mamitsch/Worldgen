"""Demo: a day in town and a night outside.  python -m worldgen.play --seed 7 --danger 4"""
from __future__ import annotations

import argparse

from .. import WorldConfig, generate_world
from ..rpg import create_party
from . import GameClock, ServiceBook, ShopError, camp, settlement_tier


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


if __name__ == "__main__":
    main()
