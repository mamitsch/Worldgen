"""Writes what the inns, shops, temples and masters of a world of the Python game do for some parties, for ``town_compare.gd``:

    python godot/tests/town_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fight_reference import LOOKS, hero_state  # noqa: E402
from worldgen import WorldConfig, generate_world, rpg  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.play.guards import Guards  # noqa: E402
from worldgen.play.reputation import Reputation  # noqa: E402
from worldgen.play.services import ServiceBook, settlement_tier  # noqa: E402
from worldgen.play.shops import ShopError, shop_kind_of  # noqa: E402
from worldgen.rpg import items, loot  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]


def tried(do) -> list:
    try:
        r = do()
        return [True, r if isinstance(r, str) else r.text if hasattr(r, "text") else " ".join(x.text for x in r)]
    except ShopError as e:
        return [False, str(e)]


def shelf(s) -> list:
    return [s.name, s.keeper, s.tier, s.gold, dict(s.stock), dict(s.second_hand)]


def visit(world, site, i: int) -> dict:
    dice = random.Random(seed * 1000 + i)
    level = dice.choice((1, 1, 3, 6, 12, 20, 33))
    who = [[f"Hero {k}", dice.choice(LOOKS), c.key, c.sex or "male"] for k in range(dice.choice((1, 3, 6))) for c in [dice.choice(rpg.CLASSES)]]
    heroes = [rpg.create_character(n, look, c, sex, seed=seed) for n, look, c, sex in who]
    gold = dice.choice((0, 40, 300, 5000))
    packs = []
    for h in heroes:
        h.rise_to(level)
        h.gold = gold
        packs.append([])
        for k in range(4):
            it, n = loot.random_item(level, random.Random(f"{seed} {i} {h.name} {k}"))
            h.give(it, n)
            packs[-1].append([it.key, n])
        for key, n in (("wolf_pelt", 2), ("hide", 3)):
            if key in items.ITEM_BY_KEY:
                h.give(items.ITEM_BY_KEY[key], n)
                packs[-1].append([key, n])
        h.hp = max(1, h.max_hp // 3)
    party = rpg.Party(heroes)
    clock = GameClock(dice.randint(8 * 60, 20 * 1440))
    book = ServiceBook(world, clock)
    rep = Reputation(world, clock, Guards(world, clock), lambda: party.members)
    book.terms = rep.terms
    row = {"site": site.id, "who": who, "level": level, "gold": gold, "packs": packs, "minutes": clock.minutes}
    town = book.at(site)
    row["town"] = [town.tier, town.inn.name, town.inn.keeper, town.temple.keeper if town.temple else "", list(town.school.skills) if town.school else [],
                   [town.inn.price(k, party) for k in town.inn.rooms]]
    row["did"] = did = []
    for k in range(14):
        s = dice.choice(town.shops)
        ch = dice.choice(party.members)
        what = dice.choice(("buy", "buy", "buy", "sell", "sell", "wait", "trophies", "stay", "raise", "teach"))
        do = {"what": what, "shop": s.id, "hero": party.members.index(ch)}
        s.refresh()
        do["rows"] = [[r["key"], r["price"], r["stock"], r["second_hand"], r["usable"], r["affordable"], r["needs_pool"]] for r in s.listing(ch, party)]
        do["pays"] = [[r["key"], r["held"], r["offer"]] for r in s.buying(ch, party)]
        if what == "buy":
            r = dice.choice(do["rows"])
            do["key"], do["used"] = r[0], r[3]
            do["said"] = tried(lambda: s.buy(party, ch, r[0], second_hand=r[3]))
        elif what == "sell":
            mine = [it.key for it, _ in ch.stacks()]
            if not mine:
                continue
            do["key"], do["n"] = dice.choice(mine), dice.randint(1, 2)
            do["said"] = tried(lambda: s.sell(party, ch, do["key"], do["n"]))
        elif what == "wait":
            do["n"] = dice.choice((600, 1500, 9000))
            clock.advance(do["n"])
        elif what == "trophies":
            do["said"] = tried(lambda: s.sell_trophies(party))
        elif what == "stay":
            do["room"], do["late"] = dice.choice(town.inn.rooms), dice.random() < 0.5
            try:
                do["said"] = [True, town.inn.stay(party, clock, do["room"], until_morning=do["late"]).log]
            except ShopError as e:
                do["said"] = [False, [str(e)]]
        elif what == "raise":
            if town.temple is None or not ch.alive:
                continue
            ch.die()
            do["said"] = tried(lambda: town.temple.raise_dead(party, ch))
        elif what == "teach":
            if town.school is None:
                continue
            do["lessons"] = [[r["key"], r["price"], r["obstacle"] or ""] for r in town.school.listing(party, ch)]
            do["key"] = dice.choice(town.school.skills)
            do["said"] = tried(lambda: town.school.teach(party, ch, do["key"]))
        do["minutes"] = clock.minutes
        s.refresh()                              # the Godot game restocks as time passes, the Python game when somebody looks
        do["shelf"] = shelf(s)
        do["after"] = [hero_state(h) | {"alive": h.alive} for h in heroes]
        did.append(json.loads(json.dumps(do)))              # as it is now
    return row


if __name__ == "__main__":
    world = generate_world(WorldConfig.preset(size, seed=seed))
    places = [s for s in world.sites if settlement_tier(s)]
    random.Random(seed).shuffle(places)
    rows = [visit(world, s, i) for i, s in enumerate(places[:60])]
    out.write_text(json.dumps({"seed": seed, "side": world.config.width, "rows": rows}))
    print(len(rows), "of", len(places), "places,", sum(len(r["did"]) for r in rows), "deeds")
