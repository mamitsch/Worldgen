"""Puts the pictures of the game together: python tools/build_art.py <checkout of github.com/crawl/tiles>

Writes ``gameui/art/sprites.png``, ``sprites.json`` and ``CREDITS.md``. The sheet is part of the repository, so this
is only needed after a change to ``art_recipes.py`` or ``art_beasts.py``. The Dungeon Crawl tiles are CC0 except for
those the tile repository lists under an unknown licence. The builder refuses these by name, in every folder.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import numpy as np
import pygame

import art_beasts
import art_recipes

SIZE, COLUMNS = 32, 32
OUT = Path(__file__).resolve().parent.parent / "gameui" / "art"
RELEASES = (("", "releases/Nov-2015"), ("2010/", "releases/Ancient/Oct-5-2010"))


class Tiles:
    def __init__(self, root: Path):
        text = (root / "TILES_UNDER_UNKNOWN_LICENSE.md").read_text(encoding="utf-8")
        self.barred = set(re.findall(r"([\w+\-.]+)\.png", text))
        self.paths: dict[str, Path] = {}
        self.used: set[str] = set()
        for mark, release in RELEASES:
            for path in sorted((root / release).rglob("*.png")):
                parts = path.relative_to(root / release).with_suffix("").parts
                for k in range(len(parts) - 1):                 # every ending of the path names the tile
                    self.paths.setdefault(mark + "/".join(parts[k:]), path)
        self.root = root

    def load(self, name: str) -> pygame.Surface:
        path = self.paths.get(name)
        if path is None:
            raise SystemExit(f"no such tile: {name}")
        if path.stem in self.barred:
            raise SystemExit(f"the licence of this tile is unknown: {name}")
        self.used.add(str(path.relative_to(self.root)))
        image = pygame.image.load(path).convert_alpha()
        out = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
        out.blit(image, ((SIZE - image.get_width()) // 2, SIZE - image.get_height()))
        return out


def change(image: pygame.Surface, op: str) -> pygame.Surface:
    name, _, value = op.partition("=")
    if name == "flip":
        return pygame.transform.flip(image, True, False)
    if name in ("x", "y"):
        out = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
        out.blit(image, (int(value), 0) if name == "x" else (0, int(value)))
        return out
    if name == "big":                                           # around the feet
        n = round(SIZE * float(value))
        out = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
        out.blit(pygame.transform.scale(image, (n, n)), ((SIZE - n) // 2, round((SIZE - n) * 0.9)))
        return out
    image = image.copy()
    if name == "bare":                                          # without the hard shadow: black that touches no colour
        px, alpha = pygame.surfarray.array3d(image), pygame.surfarray.pixels_alpha(image)
        colour = np.pad((alpha > 0) & (px.max(2) > 16), 1)
        near = colour[1:-1, 1:-1] | colour[:-2, 1:-1] | colour[2:, 1:-1] | colour[1:-1, :-2] | colour[1:-1, 2:]
        alpha[~near] = 0
        del alpha
        return image
    px, alpha = pygame.surfarray.pixels3d(image), pygame.surfarray.pixels_alpha(image)
    rgb = px.astype(np.float32)
    if name in ("light", "dark"):
        rgb *= float(value)
    elif name == "gray":
        rgb[:] = (rgb @ np.array([0.3, 0.55, 0.15], np.float32))[..., None]
    elif name == "tint":                                        # keep light and shade, take the colour
        lum = rgb @ np.array([0.33, 0.45, 0.22], np.float32)
        body = lum[(alpha > 0) & (lum > 24)]
        lum = lum / max(40.0, float(np.percentile(body, 70)) if body.size else 128.0)
        colour = np.array(art_beasts.rgb(value), np.float32)
        full = colour * np.minimum(lum, 1)[..., None] + (255 - colour) * np.clip(lum - 1, 0, 1)[..., None] * 0.55
        rgb = full * 0.85 + rgb * 0.15
    elif name == "alpha":
        alpha[:] = (alpha * float(value)).astype(np.uint8)
    else:
        raise SystemExit(f"unknown change: {op}")
    px[:] = np.clip(rgb, 0, 255).astype(np.uint8)
    del px, alpha
    return image


def compose(recipe: str, tiles: Tiles) -> pygame.Surface:
    out = pygame.Surface((SIZE, SIZE), pygame.SRCALPHA)
    for layer in recipe.split(" + "):
        name, *ops = layer.split(":")
        image = art_beasts.draw(name[5:]) if name.startswith("draw/") else tiles.load(name)
        for op in ops:
            image = change(image, op)
        out.blit(image, (0, 0))
    return out


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    pygame.display.init()
    pygame.display.set_mode((8, 8))
    tiles = Tiles(root)
    recipes = art_recipes.sprites()
    names = sorted(recipes)
    sheet = pygame.Surface((COLUMNS * SIZE, (len(names) + COLUMNS - 1) // COLUMNS * SIZE), pygame.SRCALPHA)
    for k, name in enumerate(names):
        sheet.blit(compose(recipes[name], tiles), (k % COLUMNS * SIZE, k // COLUMNS * SIZE))
    OUT.mkdir(exist_ok=True)
    pygame.image.save(sheet, OUT / "sprites.png")
    (OUT / "sprites.json").write_text(json.dumps({"size": SIZE, "columns": COLUMNS, "names": names}, indent=0) + "\n")
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (OUT / "CREDITS.md").write_text(CREDITS.format(commit=commit, count=len(tiles.used), tiles="\n".join(f"- {t}" for t in sorted(tiles.used))))
    print(f"{len(names)} pictures, {len(tiles.used)} tiles used, {(OUT / 'sprites.png').stat().st_size // 1024} KB")


CREDITS = """# Where the pictures come from

Part of the graphics are Dungeon Crawl Stone Soup tiles, released under CC0
(https://creativecommons.org/publicdomain/zero/1.0/) by their artists, some of them recoloured, enlarged or combined.
Source: https://github.com/crawl/tiles, commit {commit}. The artists are listed there in `ARTISTS.md`. Tiles which that
repository lists under an unknown licence are not used; `tools/build_art.py` refuses them.

The other animals, tools and plants (`draw/...` in `tools/art_recipes.py`) and all ground textures are drawn by the code
of this project.

The {count} tiles in use:

{tiles}
"""

if __name__ == "__main__":
    main()
