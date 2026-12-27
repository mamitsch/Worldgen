"""Carries content of the Python game over to the Godot version: tables as JSON, and pictures of the ink painter as PNG.

    python tools/build_godot.py            # godot/data/*.json and godot/art/*.png

The tables and the painter's code stay the single source. Run this again after changing one of them.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from gameui import art, brush, folk, ink  # noqa: E402
from worldgen.data import flora as F  # noqa: E402
from worldgen.data import materials as M  # noqa: E402

OUT = ROOT / "godot"
CELL = 128                                      # pixels per side of a picture in the atlas; shown at 16 to 80
COLUMNS = 16
MARK_KINDS = ("tuft", "mire", "wave", "sand", "stone", "crack", "snow", "paving", "glow")


def write(name: str, data) -> None:
    (OUT / "data" / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def shape_of(sp: F.Species) -> tuple[str, tuple | None]:
    """The picture of a species, as ``art._ink_plant`` picks it."""
    h = art._hash(sp.key)
    if sp.kind == "tree":
        return ("pine" if sp.key in art._PINES else "tree_blossom" if sp.key in art._BLOSSOMS else art._TREE_OF.get(sp.key, "tree_broad")), None
    if sp.key in art._REEDS:
        return "reed", None
    if sp.key in art._BLOOMS:
        return "flower", ((206, 132, 150), (150, 140, 206), (220, 180, 90), (140, 176, 206))[h % 4]
    if sp.kind == "shrub":
        return ("shrub" if h % 2 else "shrub2"), None
    return (sp.kind if sp.kind in ("moss", "fungus") else "herb"), None


def main() -> None:
    pygame.init()
    pygame.display.set_mode((8, 8))
    art.set_ink(True)
    for part in ("data", "art"):
        (OUT / part).mkdir(parents=True, exist_ok=True)

    grounds = {}
    for m in M.MATERIALS:
        if m.cls == M.SOIL or m.cls in M.LAYER_CLASSES:
            grounds[m.key] = {"soil": m.cls == M.SOIL, "tint": ink.tint(art.colour_of(m.id)), "style": art.style_of(m.id)}
    covers = {name: {"tint": ink.tint(art.colour_of(k)), "style": art.style_of(k)} for name, k in (
        ("water", art.WATER), ("deep", art.DEEP), ("mid", art.MID), ("ice", art.ICE), ("snow", art.SNOW), ("stones", art.STONES),
        ("pool", art.POOL), ("mire", art.MIRE))}
    write("materials.json", {"grounds": grounds, "covers": covers, "marks": {k: list(v) for k, v in ink._MARKS.items()},
                             "rocks": {"sedimentary_continental": M.SEDIMENTARY_CONTINENTAL, "sedimentary_oceanic": M.SEDIMENTARY_OCEANIC,
                                       "extrusive": M.EXTRUSIVE_ROCKS, "metamorphic": M.METAMORPHIC_ROCKS, "intrusive": M.INTRUSIVE_ROCKS}})

    pictures: list[pygame.Surface] = []
    places: dict[str, int] = {}

    def keep(name: str, picture: pygame.Surface) -> None:
        places[name] = len(pictures)
        pictures.append(picture)

    species = []
    for sp in F.FLORA:
        if any(h.startswith("cavern") for h in sp.habitats):
            continue
        shape, colour = shape_of(sp)
        name = shape if colour is None else f"{shape}_{'%02x%02x%02x' % colour}"
        if f"plant/{name}/0" not in places:
            for seed in range(4):
                keep(f"plant/{name}/{seed}", brush.plant(shape, CELL, colour, seed))
        species.append({"key": sp.key, "kind": sp.kind, "tree": sp.kind in F.TREE_KINDS, "habitats": sp.habitats, "weight": sp.weight,
                        "temp": sp.temp, "alignment": sp.alignment, "min_flux": sp.min_flux, "picture": name})
    write("flora.json", species)
    for kind in MARK_KINDS:
        for k in range(6):
            keep(f"mark/{kind}/{k}", ink._mark(kind, CELL, k))
    keep("shadow", art.fit(art.shadow(96), CELL))
    keep("figure", folk.figure("human", False, "fighter", CELL))

    rows = -(-len(pictures) // COLUMNS)
    atlas = pygame.Surface((COLUMNS * CELL, rows * CELL), pygame.SRCALPHA)
    for i, p in enumerate(pictures):
        assert p.get_size() == (CELL, CELL), (list(places)[i], p.get_size())
        atlas.blit(p, (i % COLUMNS * CELL, i // COLUMNS * CELL))
    pygame.image.save(atlas, str(OUT / "art" / "ink.png"))
    write("ink.json", {"cell": CELL, "columns": COLUMNS, "places": places})

    # four grains of the paper in one repeating picture: fine, wide, blotches, and the evenly spread patches of snow and pools
    grain = np.stack([brush.noise(3), brush.noise(12), brush.noise(40)], -1)
    pygame.image.save(pygame.surfarray.make_surface((np.clip(grain, 0, 1) * 255).astype(np.uint8)), str(OUT / "art" / "grain.png"))
    pygame.image.save(ink.paper((1024, 1024)), str(OUT / "art" / "paper.jpg"))
    icon = ink.paper((1024, 1024)).copy()                 # the sign of the app: a pine on a hill
    tree = pygame.transform.smoothscale(brush.plant("pine", 384, None, 1), (860, 860))
    icon.blit(tree, (82, 60))
    for size, name in ((1024, "icon"), (180, "icon180"), (144, "icon144"), (512, "icon512")):
        pygame.image.save(pygame.transform.smoothscale(icon, (size, size)), str(OUT / "art" / f"{name}.png"))
    drift = (art.drifts(48) * 255).astype(np.uint8)
    pygame.image.save(pygame.surfarray.make_surface(np.repeat(drift[..., None], 3, 2)), str(OUT / "art" / "drifts.png"))
    print(len(pictures), "pictures,", len(species), "plants,", len(grounds), "grounds")


if __name__ == "__main__":
    main()
