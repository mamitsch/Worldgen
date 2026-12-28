"""Writes what the brush does for every creature and hero, for the Godot version to paint them itself in any size.

``python tools/build_strokes.py``. A picture is a recipe: the limbs, marks and strokes that a ``Beast`` of ``gameui/beasts.py``
has collected before it is painted; those of the elements are in ``element_layers.py``, and what only this game has in ``drawings.py``. ``godot/data/strokes/*.gz`` hold one recipe a line, its name, a tab and JSON (see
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

import build_godot  # noqa: E402
import drawings  # noqa: E402
import scrub  # noqa: E402
import water_plants  # noqa: E402

from gameui import art, beasts, brush, ink  # noqa: E402
from worldgen.data import fauna as A  # noqa: E402
from worldgen.data import flora as F  # noqa: E402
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


def sketched(make, straight=False) -> dict:
    """The recipe of a picture that is painted on a ``Sketch`` of ``gameui/brush.py``: its strokes, drops and patches in their order.
    ``straight``: its lines keep their corners instead of becoming curves, for what is built and does not grow."""
    strokes, seed = [], [0]
    kept = {k: getattr(brush.Sketch, k) for k in ("line", "dab", "patch", "done")}
    flat = lambda points: [_n(v) for p in points for v in p]                         # noqa: E731

    def line(self, points, wide, thin=None, colour=brush.SUMI, alpha=235, dry=0.0):
        strokes.append([flat(points), _n(wide), _n(wide if thin is None else thin), *map(int, colour), int(alpha)] + (["dry", _n(dry)] if dry else []))
        self.rng.uniform(0, 6)                              # what follows takes the chances it always took

    def dab(self, x, y, r, colour, alpha=200, flat_=1.0):
        strokes.append([flat([(x, y)]), _n(r), _n(r), *map(int, colour), int(alpha), "dab", _n(flat_)])
        self.rng.integers(99)

    def patch(self, points, colour, alpha=255):
        strokes.append([flat(points), 0, 0, *map(int, colour), int(alpha), "patch"])

    def done(self):
        seed[0] = int(self.seed)
        raise Caught(self)

    for k, f in (("line", line), ("dab", dab), ("patch", patch), ("done", done)):
        setattr(brush.Sketch, k, f)
    try:
        make()
    except Caught:
        return {"seed": seed[0], "frame": [1, 0, 0], "parts": [], "under": [], "over": strokes} | ({"straight": 1} if straight else {})
    finally:
        for k, f in kept.items():
            setattr(brush.Sketch, k, f)
    raise LookupError("not painted on a sketch")


def land() -> dict:
    """What the atlas ``art/ink.png`` holds, by the same names: plants, marks on the ground, places on the map, things and signs."""
    out = {}
    for sp in F.FLORA:
        shape, colour = build_godot.shape_of(sp)
        name = shape if colour is None else f"{shape}_{'%02x%02x%02x' % colour}"
        for seed in range(4):
            out[f"plant/{name}/{seed}"] = sketched(lambda: scrub.plant(shape, SIZE, seed) if shape in scrub.PAINTERS else brush.plant(shape, SIZE, colour, seed))
    for name in dict.fromkeys(row[1] for row in scrub.SCRUB):
        for seed in range(4):
            out[f"plant/{name}/{seed}"] = sketched(lambda: scrub.plant(name, SIZE, seed))
    for name in water_plants.PAINTERS:
        for seed in range(4):
            out[f"plant/{name}/{seed}"] = sketched(lambda: water_plants.plant(name, SIZE, seed))
    for kind in build_godot.MARK_KINDS:
        for k in range(6):
            out[f"mark/{kind}/{k}"] = sketched(lambda: ink._mark(kind, SIZE - 1, k))
    for name in brush.THINGS:
        out[f"thing/{name}"] = sketched(lambda: brush.thing(name, SIZE), True)
    for name, look in build_godot.SITES.items():
        out[f"site/{name}"] = sketched(lambda: ink.site_mark(*look, SIZE - 1), True)
    out |= {name: make() for name, make in drawings.DRAWINGS.items()}
    places = json.loads((ROOT / "godot/data/ink.json").read_text(encoding="utf-8"))["places"]
    if missing := places.keys() - out.keys():
        raise LookupError(f"no strokes for {sorted(missing)}")
    return {name: out[name] for name in places}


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
    write("ink", land())
    write("element", {name: make() for name, make in element_layers.LAYERS.items()})
    for who in ["human", "dwarf", "elf", "half_dwarf", "half_elf"] + [f"{p}:{b.key}" for p in ("yao", "half_yao") for b in lineage.BLOODLINES]:
        write("hero_" + who.replace(":", "_"), {f"{c.key}/{sex}": recipe(caught(lambda c=c, sex=sex: art.figure((who, sex, c.key), SIZE))) for c in classes.CLASSES for sex in ("female", "male")})
    edition()


if __name__ == "__main__":
    main()
