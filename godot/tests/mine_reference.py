"""Writes what lies in the ground of a world of the Python game and what parties dig out of it, for ``mine_compare.gd``:

    python godot/tests/mine_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fight_reference import LOOKS, hero_state  # noqa: E402
from worldgen import WorldConfig, generate_world, rpg  # noqa: E402
from worldgen.play import gather  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
world = generate_world(WorldConfig.preset(size, seed=seed))
f, dice, rows = world.fields, random.Random(seed), []
land, rivers = np.argwhere(~f["ocean"]), np.argwhere(f["water"] == 3)
fire = [(v.y, v.x) for v in world.volcanoes]
for i in range(90):
    ty, tx = dice.choice(fire) if fire and i % 15 == 0 else (dice.choice(rivers) if i % 3 == 0 and len(rivers) else dice.choice(land)).tolist()
    near = 384 if i % 15 == 0 else dice.randrange(768)
    x, y = tx * 768 + near + dice.randint(-12, 12), min(world.config.region_height * 48 - 1, max(0, ty * 768 + near + dice.randint(-12, 12)))
    x %= world.config.world_voxels_x
    level, skill = dice.choice((1, 6, 15, 30, 45)), dice.choice((0, 15, 40, 70, 100))
    who = [f"Hero {i}", dice.choice(LOOKS), dice.choice(rpg.CLASSES).key]
    sex = rpg.CLASS_BY_KEY[who[2]].sex or "male"
    hero = rpg.create_character(*who, sex, seed=seed)
    hero.rise_to(level)
    hero.skills["mining"] = skill
    party, mined, digs = rpg.Party([hero]), set(), []
    signs = [[*q.id, q.depth, q.volume, q.dx, q.dy] for q in gather.seams(world, x, y, gather.reach(party), 2)]
    if signs:                                        # go to one of them
        x, y = (x + signs[0][5]) % world.config.world_voxels_x, y + signs[0][6]
    for k in range(3):
        minutes = dice.randint(0, 9999)
        take = gather.mine(party, world, x, y, mined, SimpleNamespace(minutes=minutes))
        mined.update(take.used)
        digs.append([minutes, take.text, take.minutes, [list(u) for u in take.used]])
    rows.append({"who": [*who, sex], "level": level, "skill": skill, "x": x if not signs else int((x - signs[0][5]) % world.config.world_voxels_x), "y": y if not signs else y - signs[0][6],
                 "signs": signs, "digs": digs, "after": hero_state(hero)})
out.write_text(json.dumps({"seed": seed, "side": world.config.width, "rows": rows}, default=int))
print(len(rows), "places,", sum(len(r["signs"]) for r in rows), "seams,", sum(bool(d[3]) for r in rows for d in r["digs"]), "dug out")
