"""Command line: python -m gameui --seed 7 --size smaller"""
from __future__ import annotations

import argparse
import os


def main() -> None:
    ap = argparse.ArgumentParser(description="Walk a generated world: map, party sheets and action panel.")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--size", help="pocket, smaller, small, medium, large or a side length in world tiles")
    ap.add_argument("--tile", nargs=2, type=int, metavar=("X", "Y"), help="world tile to start in")
    ap.add_argument("--window", nargs=2, type=int, default=(1280, 800), metavar=("W", "H"))
    ap.add_argument("--tab", type=int, default=0, help="sheet tab to open first, 0 to 5")
    ap.add_argument("--world-map", action="store_true", help="open on the world map")
    ap.add_argument("--quick", action="store_true", help="skip character creation and take the ready-made party")
    ap.add_argument("--battle", action="store_true", help="open in a fight with the nearest creatures")
    ap.add_argument("--continue", dest="resume", action="store_true",
                    help="go on with the newest saved game of this world, or of all worlds if none is named")
    ap.add_argument("--screenshot", help="draw one frame into this image file and quit (needs no display)")
    args = ap.parse_args()
    if args.screenshot:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

    from worldgen import WorldConfig, generate_world

    from . import save
    from .app import TABS, App
    from .game import Game

    size = args.size or "smaller"
    cfg = WorldConfig.preset(int(size) if size.isdigit() else size, seed=7 if args.seed is None else args.seed)
    if args.resume and args.seed is None and args.size is None:
        path = save.newest()
        if path is None:
            ap.error("there is no saved game yet")
        try:
            cfg = save.config_of(save.read(path))
        except save.SaveError as err:
            ap.error(str(err))
    print(f"generating world, seed {cfg.seed}, {cfg.width} x {cfg.height} tiles ...")
    world = generate_world(cfg)
    game = Game(world, start_tile=tuple(args.tile) if args.tile else None, create=not (args.quick or args.battle or args.resume))
    app = App(game, tuple(args.window))
    app.tab = args.tab % len(TABS)
    if args.resume:
        if not app.load_save(look_only=bool(args.screenshot)):
            ap.error(game.log[-1])
        game = app.game
    elif game.creation is not None and not args.screenshot:
        app.offer_save()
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
