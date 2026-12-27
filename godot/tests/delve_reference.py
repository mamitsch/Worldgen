"""Lets parties of the Python game explore dungeons on their own, for ``delve_compare.gd``:

    python godot/tests/delve_reference.py OUT.json SEED [DUNGEONS]
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fight_reference import LOOKS, hero_state  # noqa: E402
from worldgen import rpg  # noqa: E402
from worldgen.dungeon import THEMES, auto, delve, gen  # noqa: E402
from worldgen.play import light, supplies  # noqa: E402
from worldgen.play.clock import GameClock  # noqa: E402
from worldgen.rpg import loot  # noqa: E402


def explore(i: int, seed: int) -> dict:
    dice = random.Random(seed * 7919 + i)
    themes = sorted(THEMES)
    level = dice.choice((1, 1, 2, 4, 7, 12, 20, 34))
    who = [[f"Hero {k}", dice.choice(LOOKS), dice.choice(rpg.CLASSES).key] for k in range(dice.choice((4, 6, 6)))]
    heroes = [rpg.create_character(n, look, c, rpg.CLASS_BY_KEY[c].sex or "male", seed=seed) for n, look, c in who]
    mine = min(50, level + dice.choice((2, 4, 6)))
    for h in heroes:
        h.rise_to(mine)
        for want in ("weapon", "armor", "shield", "accessory", "potion", "scroll", "wand"):
            it, n = loot.random_item(mine, random.Random(f"{seed} {i} {h.name} {want}"), kinds=(want,), cursed=False)
            h.give(it, n)
            if it.slot:
                try:
                    h.equip(it)
                except ValueError:
                    pass
    party = rpg.Party(heroes)
    supplies.stow(party, rpg.ITEM_BY_KEY["supplies"], 24)
    light.outfit(party)
    row = {"seed": seed * 1000 + i, "theme": themes[i % len(themes)], "level": level, "floors": dice.choice((2, 3, 4, 6)), "party": who, "rise": mine, "fuel": party.fuel, "lit": party.lit, "danger": 1 + i % 3,
           "gear": [[[k.key for k in h.inventory], dict(h.ammo), {s: k.key for s, k in h.equipment.items() if k}] for h in heroes]}
    d = gen.generate_dungeon(row["seed"], surface_level=level, floors=row["floors"], theme=row["theme"], name="The Test")
    d.danger = row["danger"]
    clock = GameClock(480)
    run = delve.Delve(d, party, clock, seed=5)
    log = run.enter()
    log += auto.autoplay(run, max_steps=1500)
    if run.over != "defeat":
        log += run.enter()
        log += auto.autoplay(run, max_steps=700)
    row["log"] = [n.text for n in log]
    row["kinds"] = sorted({n.kind for n in log})
    row["end"] = {"over": run.over or "", "minutes": clock.minutes, "steps": run.steps, "depth": run.depth, "pos": list(run.pos), "beaten": run.beaten, "light": light.text(party),
                  "seen": sum(len(s.seen) for s in run.state.values()), "heroes": json.loads(json.dumps([hero_state(m) for m in heroes]))}
    return row


if __name__ == "__main__":
    out, seed, count = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 40
    rows = [explore(i, seed) for i in range(count)]
    kinds = {k for r in rows for k in r["kinds"]}
    print(len(rows), "dungeons,", sum(len(r["log"]) for r in rows), "lines, over:", {o: sum(r["end"]["over"] == o for r in rows) for o in ("left", "defeat", "")}, "kinds:", len(kinds), sorted(kinds))
    out.write_text(json.dumps({"seed": seed, "rows": rows}))
