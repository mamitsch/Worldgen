"""Writes rolls of fate, the heroes made of them and spirit beasts as the Python game makes and grows them, for ``fate_compare.gd``:

    python godot/tests/fate_reference.py OUT.json [SEED]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hero_reference import digest  # noqa: E402
from worldgen import rpg  # noqa: E402
from worldgen.core import py_rng  # noqa: E402
from worldgen.rpg import beasts  # noqa: E402
from worldgen.rpg.fate import ORDER, roll_fate  # noqa: E402


def of_beast(b) -> dict:
    """A beast carries nothing, so how much is of no account."""
    return {k: v for k, v in digest(b).items() if k not in ("room", "capacity")}


def main() -> None:
    out, seed = Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 7
    rng, rolls = py_rng("fates", seed), []
    for i in range(1500):
        f = roll_fate(rng)
        g = f.gift
        row = {"people": f.people, "blood": f.blood or "", "element": f.element or "", "technique": f.technique or "", "values": f.values, "karma": f.karma,
               "gift": [g.kind, g.key, g.name, g.text] if g else [], "luck": f.luck, "classes": f.classes(), "advice": f.advice(),
               "orders": {c.key: f.arrange(c.key) for c in rpg.CLASSES}, "change": {a: f.change(a) for a in ORDER}}
        if i < 300:
            cls = f.classes()[i % len(f.classes())]
            sex = rpg.CLASS_BY_KEY[cls].sex or ("female", "male")[i % 2]
            h, beast = f.create(f"Fate {i}", cls, f.arrange(cls), sex, seed=i)
            row |= {"cls": cls, "sex": sex, "hero": [digest(h)], "beast": [of_beast(beast), beast.name] if beast else []}
            if i % 3 == 0:
                h.rise_to((9, 21, 41)[i // 3 % 3])
                row["hero"].append(digest(h))
        rolls.append(row)
    grown = []
    for k in beasts.SPIRIT_BEASTS:
        for level in (1, 5, 12, 20, 33, 40, 50):
            b = beasts.spirit_beast(k.key, "Ling", seed=seed, level=level)
            b.follow_instinct()
            b.core = level // 10
            b._refresh()
            b._settle_body()
            grown.append({"kind": k.key, "level": level, "name": b.name, "beast": of_beast(b), "arts": b.arts, "points": b.art_points, "hunger": b.hunger,
                          "core": b.core_words(), "strike": [b.dao_strike[0] or "", b.dao_strike[1]], "kinds": sorted(b.kinds),
                          "words": [b.art_words(a.key, n) for a in b.art_choices for n in (1, 2, 3)]})
    out.write_text(json.dumps({"seed": seed, "rolls": rolls, "beasts": grown}))
    print(len(rolls), "rolls,", len(grown), "beasts")


main()
