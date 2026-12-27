"""Writes what parties of the Python game gather, for ``gather_compare.gd``: python godot/tests/gather_reference.py OUT.json [SEED]"""
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fight_reference import LOOKS, hero_state  # noqa: E402
from worldgen import rpg  # noqa: E402
from worldgen.data import flora  # noqa: E402
from worldgen.play import gather  # noqa: E402

out, seed = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 7
rows, dice = [], random.Random(seed)
herbs = [p.key for p in flora.FLORA if gather.material_of(p.key) not in (None, "wood") and not all(h.startswith("cavern") for h in p.habitats)]
for i in range(400):
    level = dice.choice((1, 1, 4, 9, 18, 30, 45))
    who = [[f"Hero {k}", dice.choice(LOOKS), dice.choice(rpg.CLASSES).key] for k in range(dice.choice((1, 3, 6)))]
    heroes = [rpg.create_character(n, look, c, rpg.CLASS_BY_KEY[c].sex or "male", seed=seed) for n, look, c in who]
    skill = dice.choice((0, 10, 30, 60, 90))
    for h in heroes:
        h.rise_to(level)
        h.skills["herbalism"] = skill
    party, takes = rpg.Party(heroes), []
    for k in range(4):
        plants = [(dice.randint(0, 3000), dice.randint(0, 3000), dice.choice(herbs)) for _ in range(dice.randint(1, 9))]
        minutes, danger = dice.randint(0, 9999), dice.choice((1, 5, 15, 25, 40, 50))
        take = gather.fell(party, plants[0][:2], "oak", seed, None) if k == 3 else gather.pick(party, plants, danger, seed, SimpleNamespace(minutes=minutes))
        takes.append({"plants": plants, "minutes": minutes, "danger": danger, "fell": k == 3, "text": take.text, "took": take.minutes, "used": [list(u) for u in take.used]})
    rows.append({"who": [[h.name, look, c, h.sex] for h, (_, look, c) in zip(heroes, who)], "level": level, "skill": skill, "takes": takes, "after": [hero_state(h) for h in heroes]})
out.write_text(json.dumps({"seed": seed, "rows": rows}))
print(len(rows), "parties")
