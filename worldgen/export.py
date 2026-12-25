"""Plain-data export (JSON) and a text map for debugging. No graphics."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from .model import World
from .stages.biomes import Biome

_GLYPH = {Biome.OCEAN_ARCTIC: "~", Biome.OCEAN_TEMPERATE: "~", Biome.OCEAN_TROPICAL: "~", Biome.LAKE: "o",
          Biome.GLACIER: "*", Biome.TUNDRA: ":", Biome.MOUNTAIN: "^", Biome.DESERT_SAND: ".", Biome.DESERT_ROCK: ",",
          Biome.BADLANDS: ";", Biome.GRASSLAND: '"', Biome.SAVANNA: "'", Biome.SHRUBLAND: "`", Biome.HILLS: "n",
          Biome.MARSH: "m", Biome.SWAMP: "s", Biome.MANGROVE: "M", Biome.FOREST_CONIFER: "t", Biome.FOREST_BROADLEAF: "T",
          Biome.TAIGA: "i", Biome.JUNGLE: "J"}
LEGEND = ("~ ocean  o lake  = river  ^ mountain  * glacier  : tundra  . , ; deserts  \" ' ` grass/savanna/shrub  "
          "n hills  m s M wetlands  t T i J forests  V volcano  @ capital  # city/town/fortress/temple  + village  "
          "f farm  x mine  % ruin  & precursor vault  ! lair")
_SITE_GLYPH = {"capital": "@", "ruin": "%", "precursor_vault": "&", "village": "+", "farm": "f", "mine": "x", "lair": "!"}


def ascii_map(world: World, step: int = 1) -> str:
    H, W = world.shape
    grid = [[_GLYPH[Biome(int(b))] for b in row] for row in world.fields["biome"]]
    for y in range(H):
        for x in range(W):
            if world.fields["water"][y, x] == 3:
                grid[y][x] = "="
    for v in world.volcanoes:
        grid[v.y][v.x] = "V"
    for s in world.sites:
        grid[s.y][s.x] = _SITE_GLYPH.get(s.kind, "#")
    return "\n".join("".join(row[::step]) for row in grid[::step])


def danger_map(world: World, step: int = 1) -> str:
    """The danger tiers 1 to 9, sea as "." and the places a party can start in as "*"."""
    f, starts = world.fields, set(world.starts)
    return "\n".join("".join("." if f["ocean"][y, x] else "*" if (x, y) in starts else str(int(f["danger"][y, x]))
                             for x in range(0, world.config.width, step)) for y in range(0, world.config.height, step))


def world_to_dict(world: World, include_fields: bool = False) -> dict:
    d = {
        "config": world.config.to_dict(),
        "summary": world.summary(),
        "plates": [asdict(p) for p in world.plates],
        "volcanoes": [asdict(v) for v in world.volcanoes],
        "rivers": [asdict(r) for r in world.rivers],
        "lakes": [{**asdict(l), "tiles": len(l.tiles)} for l in world.lakes],
        "regions": [asdict(r) for r in world.regions],
        "ley_nodes": [asdict(n) for n in world.ley_nodes],
        "ley_lines": [asdict(l) for l in world.ley_lines],
        "provinces": [asdict(p) for p in world.provinces],
        "caverns": [asdict(c) for c in world.caverns],
        "aquifers": [asdict(a) for a in world.aquifers],
        "civilizations": [asdict(c) for c in world.civilizations],
        "sites": [asdict(s) for s in world.sites],
        "danger_hearts": [list(h) for h in world.hearts], "starts": [list(t) for t in world.starts],
        "events": [asdict(e) for e in world.events],
        # history stage
        "languages": {k: v.name for k, v in world.languages.items()},
        "figures": [asdict(o) for o in world.figures],
        "dynasties": [asdict(o) for o in world.dynasties],
        "deities": [asdict(o) for o in world.deities],
        "religions": [asdict(o) for o in world.religions],
        "artifacts": [asdict(o) for o in world.artifacts],
        "books": [asdict(o) for o in world.books],
        "trade_routes": [asdict(o) for o in world.trade_routes],
        "wars": [asdict(o) for o in world.wars],
        "ruin_plans": [world.site_plan(s.id).to_dict() for s in world.sites if s.ruined is not None],
    }
    if include_fields:
        d["fields"] = {k: np.round(v.astype(float), 2).tolist() for k, v in world.fields.items()}
    return d


def save_world(world: World, out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "world.json").write_text(json.dumps(world_to_dict(world), indent=1))
    np.savez_compressed(out / "fields.npz", **world.fields)
    from .layout import site_structures
    (out / "structures.json").write_text(json.dumps(
        {s.id: [asdict(st) for st in site_structures(world, s)] for s in world.sites if s.ruined is None}))
    (out / "map.txt").write_text(ascii_map(world) + "\n\n" + LEGEND + "\n")
    (out / "danger.txt").write_text(danger_map(world) + "\n")
    from .history.legends import overview
    (out / "legends.txt").write_text(overview(world) + "\n")
    return out
