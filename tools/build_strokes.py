"""Writes what the brush does for every creature and hero, for the Godot version to paint them itself in any size.

``python tools/build_strokes.py``. A picture is a recipe: the limbs, marks and strokes that a ``Beast`` of ``gameui/beasts.py``
has collected before it is painted; those of the elements are in ``element_layers.py``. ``godot/data/strokes/*.gz`` hold one recipe a line, its name, a tab and JSON (see
``godot/view/strokes.gd`` for what is in it). Lengths are in the unit of the recipe; ``frame`` brings them to a picture of side 1.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import element_layers  # noqa: E402
import pygame  # noqa: E402

from gameui import art, beasts  # noqa: E402
from worldgen.data import fauna as A  # noqa: E402
from worldgen.rpg import classes, lineage  # noqa: E402

OUT = ROOT / "godot" / "data" / "strokes"
SIZE = 128


class Caught(Exception):
    """Carries a ``Beast`` that was about to be painted."""


def caught(make) -> beasts.Beast:
    """The ``Beast`` that ``make`` paints, with its limbs as they were asked for and not yet smoothed."""
    limb, paint = beasts.Beast.limb, beasts.Beast.paint

    def keep(self, points, *radii):
        limb(self, points, *radii)
        self.layers[-1].setdefault("raw", []).append((points, radii))

    def stop(self, _size):
        raise Caught(self)

    beasts.Beast.limb, beasts.Beast.paint = keep, stop
    try:
        make()
    except Caught as c:
        return c.args[0]
    finally:
        beasts.Beast.limb, beasts.Beast.paint = limb, paint
    raise LookupError("not painted with the brush")


def _n(v) -> float | int:
    v = round(float(v), 3)
    return int(v) if v == int(v) else v


def recipe(b: beasts.Beast) -> dict:
    line = lambda points: [_n(v) for p in points for v in p]                        # noqa: E731
    marks = lambda many: [[line(p), _n(w), _n(t), *map(int, c), int(a)] for p, w, t, c, a in many]          # noqa: E731
    out = {"seed": b.seed, "frame": [round(float(v), 4) for v in b._frame()], "parts": []}
    for part in b.layers:
        if len(part.get("raw", [])) != len(part["limbs"]):
            raise ValueError("a limb was added past Beast.limb")
        out["parts"].append({"back": [int(v) for v in part["colour"]], "belly": [int(v) for v in part["belly"]], "fur": _n(part["fur"]), "melt": _n(part["melt"]),
                             "limbs": [[line(p), [_n(v) for v in r]] for p, r in part.get("raw", [])], "marks": marks(part["marks"])})
    return out | {"under": marks(b.under), "over": marks(b.top)}


def write(book: str, recipes: dict) -> None:
    rows = "\n".join(f"{name}\t{json.dumps(r, separators=(',', ':'))}" for name, r in recipes.items())
    OUT.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(rows.encode(), 9, mtime=0)
    (OUT / f"{book}.gz").write_bytes(data)
    print(f"{book}: {len(recipes)} pictures, {len(rows)} bytes, {len(data)} zipped")


def edition() -> None:
    """Tells devices when the recipes have changed, for them to paint anew."""
    all_ = hashlib.md5(b"".join(p.read_bytes() for p in sorted(OUT.glob("*.gz")))).hexdigest()
    (OUT / "edition.json").write_text(json.dumps(all_) + "\n", encoding="utf-8")


def main() -> None:
    pygame.init()
    pygame.display.set_mode((8, 8))
    art.set_ink(True)
    write("creature", {c.key: recipe(caught(lambda c=c: art.creature(c.key, SIZE))) for c in A.FAUNA})
    write("element", {name: make() for name, make in element_layers.LAYERS.items()})
    for who in ["human", "dwarf", "elf", "half_dwarf", "half_elf"] + [f"{p}:{b.key}" for p in ("yao", "half_yao") for b in lineage.BLOODLINES]:
        write("hero_" + who.replace(":", "_"), {f"{c.key}/{sex}": recipe(caught(lambda c=c, sex=sex: art.figure((who, sex, c.key), SIZE))) for c in classes.CLASSES for sex in ("female", "male")})
    edition()


if __name__ == "__main__":
    main()
