"""Writes who lives in some cells of a world and what becomes of them, for ``life_compare.gd``: python godot/tests/life_reference.py OUT SEED SIZE TICKS"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.play.explore import Frontier  # noqa: E402
from worldgen.sim import LifeSim  # noqa: E402

out, seed, size, ticks = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
w = generate_world(WorldConfig.preset(size, seed=seed))
site = next(s for s in w.sites if (s.x, s.y) == w.starts[0])
inn = next(st for st in w.structures(site.id) if st.role == "inn" and st.level == 0 or st.role == "inn" and st.kind == "building")
start = inn.x + inn.w // 2, inn.y + inn.h // 2
sim = LifeSim(w)
frontier = Frontier(w, sim)
frontier.start(*start)
home = frontier.home
keep = [s for s in w.sites if s.kind == "stronghold"][0]
wild = [frontier.cell_of(h[0] * 768 + 384, h[1] * 768 + 384) for h in w.hearts[:3]] + [frontier.cell_of(keep.rx * 48 + 24, keep.ry * 48 + 24)]
sea = [(x, y) for y in range(w.config.height) for x in range(w.config.width) if w.fields["water"][y, x] in (1, 3)][::97][:4]
cells = [home] + frontier.neighbours(home)[:8] + wild + [frontier.cell_of(x * 768 + 384, y * 768 + 384) for x, y in sea]


def folk(area):
    return [[c.species, c.level, c.x, c.y, c.z, c.group] for c in area.creatures if c.layer == 0]


doc = {"seed": seed, "side": w.config.width, "start": start, "haven": [frontier.haven.x, frontier.haven.y, frontier.haven.radius], "cells": []}
for cell in dict.fromkeys(cells):
    doc["cells"].append({"cell": cell, "danger": frontier.danger_at(cell[0] * 192 + 60, cell[1] * 192 + 100), "folk": folk(frontier.area(cell))})


def life(cell, path):
    """The creatures of a cell and its neighbour to the east, while somebody walks along a path."""
    sim = LifeSim(w)
    keys = [c for c in (cell, ((cell[0] + 1) % frontier.cells_x, cell[1]))]
    for c in keys:
        sim.activate(*frontier.region(c), area=frontier.area(c))
    seen = []
    for t in range(ticks):
        x, y = path(t)
        sim.set_actors([(x, y, 0)])
        sim.set_night(t % 200 >= 120)
        sim.step()
        if t % 20 == 19 or t < 3:
            seen.append([[c.species, c.x, c.y, c.mood, c.follows, c.attacks, c.hunger] for c in sorted(sim.creatures(layer=0), key=lambda c: c.uid)])
    return {"cell": cell, "start": path(0), "seen": seen}


def along(cell):
    x, y = cell[0] * 192 + 20, cell[1] * 192 + 96
    return lambda t: (x + t, y + (t // 7) % 5)


doc["ticks"] = ticks
doc["life"] = [life(c, along(c)) for c in (home, wild[0], wild[2], wild[3])]
out.write_text(json.dumps(doc))
print(seed, [len(c["folk"]) for c in doc["cells"]], [[len(s) for s in e["seen"]][::4] for e in doc["life"]])
