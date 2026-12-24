"""Command line: python -m gameui --seed 7 --size smaller"""
from __future__ import annotations

import argparse
import os


def main() -> None:
    ap = argparse.ArgumentParser(description="Walk a generated world: map, party sheets and action panel.")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--size", default="smaller", help="pocket, smaller, small, medium, large or a side length in world tiles")
    ap.add_argument("--tile", nargs=2, type=int, metavar=("X", "Y"), help="world tile to start in")
    ap.add_argument("--window", nargs=2, type=int, default=(1280, 800), metavar=("W", "H"))
    ap.add_argument("--tab", type=int, default=0, help="sheet tab to open first, 0 to 4")
    ap.add_argument("--world-map", action="store_true", help="open on the world map")
    ap.add_argument("--quick", action="store_true", help="skip character creation and take the ready-made party")
    ap.add_argument("--battle", action="store_true", help="open in a fight with the nearest creatures")
    ap.add_argument("--screenshot", help="draw one frame into this image file and quit (needs no display)")
    args = ap.parse_args()
    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    from worldgen import WorldConfig, generate_world

    from .app import TABS, App
    from .game import Game

    size = int(args.size) if args.size.isdigit() else args.size
    print(f"generating world, seed {args.seed}, size {args.size} ...")
    world = generate_world(WorldConfig.preset(size, seed=args.seed))
    game = Game(world, start_tile=tuple(args.tile) if args.tile else None, create=not (args.quick or args.battle))
    app = App(game, tuple(args.window))
    app.tab = args.tab % len(TABS)
    if args.world_map:
        game.toggle_map()
    if args.battle:
        near = game.creatures_near(60)
        if near:
            game.start_battle(near[0][3])
    if args.screenshot:
        app.screenshot(args.screenshot)
        print("saved", args.screenshot)
    else:
        app.run()


if __name__ == "__main__":
    main()
