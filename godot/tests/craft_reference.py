"""Writes the recipes of the Python game and what its parties make of them, for ``craft_compare.gd``: python godot/tests/craft_reference.py OUT.json [SEED]"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fight_reference import LOOKS, hero_state  # noqa: E402
from worldgen import rpg  # noqa: E402
from worldgen.rpg import crafts, forge, items, loot  # noqa: E402

out, seed = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 7
dice = random.Random(seed)


def recipe_row(r):
    return [r.key, r.craft, r.name, r.level, [list(n) for n in r.needs], r.minutes, r.makes, r.count, r.grade, r.gear, list(r.change)]


order = {f"{c} {g}": [r.key for r in crafts.recipes(c, None if g < 0 else g)] for c in crafts.CRAFTS for g in range(-1, 7)}
# what every item can be taken apart into, and which enchantments it takes
pieces = list(items.ITEMS) + [loot.random_item(dice.randint(1, 50), dice)[0] for _ in range(400)] + [forge.find_gear(dice.randint(1, 50), dice) for _ in range(300)] + [forge.find_jewel(dice.randint(12, 50), dice) for _ in range(40)]
changes = {}
for it in {i.key: i for i in pieces}.values():
    took = [[r.key, c.key, crafts.rune_lost(r, it) or ""] for r in crafts.recipes("enchanting") if (c := crafts.changed(r, it)) is not None]
    changes[it.key] = [list(crafts.salvage_of(it) or ()), took]

rows = []
every = list(crafts.RECIPES.values())
for i in range(300):
    level = dice.choice((1, 1, 4, 9, 18, 30, 45))
    who = [[f"Hero {k}", dice.choice(LOOKS), dice.choice(rpg.CLASSES).key] for k in range(dice.choice((1, 3, 6)))]
    heroes = [rpg.create_character(n, look, c, rpg.CLASS_BY_KEY[c].sex or "male", seed=seed) for n, look, c in who]
    skill = dice.choice((0, 10, 30, 60, 90))
    for h in heroes:
        h.rise_to(level)
        for c in crafts.CRAFTS:
            h.skills[c] = skill
    party, works = rpg.Party(heroes), []
    near = [r for r in every if r.level <= level + 8]
    for k in range(8):
        worker = dice.randrange(len(heroes))
        forge_, tier, rs = dice.random() < 0.8, dice.randint(1, 3), dice.randint(0, 2 ** 31)
        kind = dice.choice(("craft", "craft", "craft", "enchant", "enchant", "hire", "salvage"))
        w = None
        given, row = [], {"kind": kind, "worker": worker, "forge": forge_, "tier": tier, "rng": rs}
        rng = random.Random(rs)
        own = crafts.targets(party)
        if kind == "salvage":
            find = loot.random_item(max(1, level), dice)[0]
            if not find.stackable:
                heroes[0].inventory.append(find)
                given.append([find.key, 1])
            own = [t for t in crafts.targets(party) if not t.slot] or own
        r = dice.choice([x for x in near if x.change] if kind == "enchant" else near)
        if kind != "salvage":
            for key, n in r.needs:
                n = n if dice.random() < 0.95 else n - 1
                if n > 0:
                    key = dice.choice(crafts._serves(key))
                    heroes[0].give(key, n)
                    given.append([key, n])
        at = dice.randrange(len(own)) if own else -1
        target = own[at] if own else None
        to = dice.choice((None, dice.randrange(len(heroes))))
        look = crafts.outlook(party, heroes[worker], r, forge_)
        row |= {"given": given, "recipe": r.key, "target": [heroes.index(target.owner), target.item.key, target.slot or ""] if target else None, "to": -1 if to is None else to,
                "look": [look["chance"], look["obstacle"] or "", look["difficulty"], look["skill"], len(look["lacks"])]}
        try:
            if kind == "salvage":
                w = crafts.salvage(party, heroes[worker], target, rng) if target else None
            else:
                h = crafts.hire(r, tier)
                row["hire"] = [h["price"], h["obstacle"] or ""]
                w = crafts.craft(party, heroes[worker], r, rng, target if r.change else None, forge_, h["skill"] if kind == "hire" else None, None if to is None else heroes[to])
            row["work"] = [w.ok, w.text, w.minutes, w.item.key if w.item else "", w.count, w.owner.name if w.owner else "", w.improved] if w else None
        except ValueError as err:
            text = str(err)
            row["work"] = [False, text[:1].upper() + text[1:] + ".", 0, "", 0, "", False]
        row["made"] = {k: v for k, v in sorted(party.made.items())}
        row["worth"] = party.made_worth(w.item.key) if row["work"] and w and w.item else []
        works.append(row)
    rows.append({"who": [[h.name, look, c, h.sex] for h, (_, look, c) in zip(heroes, who)], "level": level, "skill": skill, "works": works, "after": [hero_state(h) for h in heroes]})
out.write_text(json.dumps({"seed": seed, "recipes": [recipe_row(r) for r in every], "order": order, "changes": changes, "rows": rows}))
print(len(every), "recipes,", len(changes), "pieces,", len(rows), "parties")
