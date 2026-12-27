"""Writes the dungeons of a world of the Python game, for ``dungeon_compare.gd``:

    python godot/tests/dungeon_reference.py OUT.json SEED SIZE
"""
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from worldgen import WorldConfig, generate_world  # noqa: E402
from worldgen.dungeon import gen, site_dungeon, theme_of, trials  # noqa: E402


def pack(p) -> list:
    return [p.id, p.room, p.kind, [list(g) for g in p.groups], p.name, p.variant, list(p.gifts), list(p.lieutenants), p.might, p.describe()]


def floor(d, f) -> dict:
    return {"text": f.text(), "grid": f.grid, "tier": f.tier, "rooms": [[r.kind, *r.center, [list(t) for t in r.doors]] for r in f.rooms], "boss": -1 if f.boss is None else f.boss,
            "gate": list(f.gate) if f.gate else None, "traps": [[*at, t.kind, t.difficulty] for at, t in f.traps.items()],
            "chests": [[*at, c.id, c.level, c.rich, c.trap or "", c.locked, c.difficulty] for at, c in f.chests.items()],
            "fountains": [[*at, w.id, w.kind, w.sips] for at, w in f.fountains.items()], "packs": [pack(p) for p in f.packs.values()], "wandering": [pack(p) for p in f.wandering],
            "smothers": d.smothers(f.depth), "level": d.recommended_text(f.depth)}


if __name__ == "__main__":
    out, seed, size = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    world = generate_world(WorldConfig.preset(size, seed=seed))
    sites = gen.dungeon_sites(world)
    some = random.Random(seed).sample(sites, min(40, len(sites)))
    places = [[s.id, theme_of(world, s), gen.site_floors(world, s), gen.zone_level(world, s), *gen._centre(world, s), trials(world).get(s.id, {})] for s in sites]
    rows = []
    for s in some:
        d = site_dungeon(world, s)
        rows.append({"id": s.id, "name": d.name, "danger": d.danger, "entrance": list(d.entrance), "floors": [floor(d, f) for f in d.floors]})
    out.write_text(json.dumps({"seed": seed, "side": world.config.width, "places": places, "rows": rows}, default=lambda v: v.item() if hasattr(v, "item") else list(v)))
