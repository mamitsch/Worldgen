"""Command line: python -m worldgen --seed 7 --size 129 --out out/seed7"""
from __future__ import annotations

import argparse
import json

from . import WorldConfig, generate_world
from .export import LEGEND, ascii_map, danger_map, save_world


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a world and print/save its logical structure.")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--size", default="medium", help="pocket, smaller, small, medium, large or a side length in world tiles")
    ap.add_argument("--area", nargs="+", type=int, metavar="N", help="start area: RX RY [WIDTH [HEIGHT]] in region tiles")
    ap.add_argument("--level", type=float, help="monster level of the start area, 1..20 (0 = wild level of the land)")
    ap.add_argument("--out", help="directory for world.json, fields.npz and map.txt")
    ap.add_argument("--map", action="store_true", help="print the text map")
    ap.add_argument("--danger", action="store_true", help="print the map of danger tiers and what the world offers per tier")
    ap.add_argument("--tile", nargs=2, type=int, metavar=("X", "Y"), help="describe one tile, its strata and a voxel chunk")
    ap.add_argument("--legends", action="store_true", help="print peoples, wars, ruins, artifacts and lost books")
    ap.add_argument("--settlements", action="store_true", help="print the living places of every realm")
    ap.add_argument("--civ", type=int, metavar="ID", help="chronicle of one civilisation")
    ap.add_argument("--site", type=int, metavar="ID", help="describe one site or ruin with its floor plan")
    args = ap.parse_args()

    size = int(args.size) if args.size.isdigit() else args.size
    world = generate_world(WorldConfig.preset(size, seed=args.seed), verbose=True)
    args.size = world.config.width
    print(json.dumps(world.summary(), indent=1))
    if args.map:
        print(ascii_map(world, step=max(1, args.size // 129)))
        print(LEGEND)
    if args.danger:
        from .stages.danger import check
        print(danger_map(world, step=max(1, args.size // 129)))
        print(json.dumps(check(world)))
    if args.tile:
        x, y = args.tile
        print(json.dumps(world.tile(x, y).__dict__, indent=1))
        chunk = world.chunk_of_tile(x, y)
        surf = int(chunk.surface[0, 0])
        for layer in world.column(x, y).resolve(surf, world.config.z_magma):
            print(f"  z {layer.z_top:>3}..{layer.z_bottom:<3} {layer.kind:<18} {layer.material}")
        print("chunk materials:", json.dumps(chunk.material_counts()))
        print("deposits:", [(d.mineral, d.form, d.center) for d in chunk.deposits])
    if args.area:
        area = world.area(*args.area, level=args.level)
        info = area.summary(world)
        info["world_tiles"] = [(t["x"], t["y"], t["biome"]) for t in info["world_tiles"]]
        print(json.dumps(info, indent=1))
        print("area materials:", json.dumps(area.material_counts()))
    if args.legends or args.settlements or args.civ is not None or args.site is not None:
        from .history import legends
        if args.settlements and not args.legends:
            print(legends.settlements(world))
        if args.legends:
            print(legends.overview(world))
        if args.civ is not None:
            print(legends.describe_civ(world, args.civ))
            print("\n".join(legends.chronicle(world, args.civ)))
        if args.site is not None:
            print(legends.describe_site(world, args.site))
    if args.out:
        print("saved to", save_world(world, args.out))


if __name__ == "__main__":
    main()
