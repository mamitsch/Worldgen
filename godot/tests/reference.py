"""Writes what the Python game makes of a seed, for ``compare.gd``: python godot/tests/reference.py OUT SEED SIZE"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.core import fbm, mix, py_rng  # noqa: E402
from worldgen.data import materials as M  # noqa: E402

out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
w = generate_world(WorldConfig.preset(size, seed=seed), until="settlements")
f = w.fields
r = py_rng(seed, "test")
doc = {"seed": seed, "side": w.config.width, "mix": str(mix(seed, "a", -3)), "fbm": float(fbm(1.3, -2.7, 0.4, 99, 4)),
       "draws": [r.random(), r.randint(1, 6), r.choice(list(range(100))), r.sample(list(range(40)), 3), r.sample(list(range(9)), 4), r.choices([1, 2, 3], [5, 1, 1])[0], r.uniform(2, 3)],
       "fields": {k: np.asarray(f[k], float).ravel().tolist() for k in (
           "plate", "elevation", "stress", "volcanism", "ocean", "temperature", "temp_summer", "rainfall", "drainage", "savagery", "slope", "arcane_flux",
           "alignment", "discharge", "water", "lake", "water_level", "moisture", "biome", "region", "vegetation", "tree_cover", "province")},
       "names": {"rivers": [x.name for x in w.rivers], "lakes": [x.name for x in w.lakes], "regions": [x.name for x in w.regions],
                 "volcanoes": [x.name for x in w.volcanoes], "ley": [x.name for x in w.ley_nodes]},
       "provinces": [[p.sedimentary, p.extrusive, p.metamorphic, p.intrusive] for p in w.provinces], "chunks": []}
land = np.argwhere(~f["ocean"])
river = np.argwhere(f["water"] == 3)
lake = np.argwhere(f["water"] == 2)
coast = np.argwhere(~f["ocean"] & (np.roll(f["ocean"], 1, 1)))
rng = np.random.default_rng(5)
spots = [p for group, n in ((land, 8), (river, 8), (lake, 3), (coast, 4)) if len(group) for p in group[rng.integers(0, len(group), n)]]
for y, x in spots:
    cx, cy = int(x) * 16 + int(rng.integers(0, 16)), int(y) * 16 + int(rng.integers(0, 16))
    c = w.chunk(cx, cy)
    s = c.surface.astype(int)
    top = np.take_along_axis(c.materials, s[:, :, None], 2)[:, :, 0]
    above = np.take_along_axis(c.materials, s[:, :, None] + 1, 2)[:, :, 0]
    doc["chunks"].append({"cx": cx, "cy": cy, "surface": s.ravel().tolist(), "top": [M.BY_ID[int(k)].key for k in top.ravel()],
                          "wet": (above == M.mid("water")).ravel().astype(int).tolist(), "ice": (above == M.mid("ice")).ravel().astype(int).tolist(),
                          "plants": [[p.x - c.origin[0], p.y - c.origin[1], p.species] for p in c.plants if p.layer == 0]})
out.write_text(json.dumps(doc))
