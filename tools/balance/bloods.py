"""How strong are the peoples and bloodlines? Whole parties of one blood against the same foes.

    python tools/balance/bloods.py [trials] [race,race]        # one line per blood: share of hit points lost and fights won, by level

A party of one blood shows six times what one member of it brings, so small differences stand out. The foes are three
levels above the party, as in ``tests/test_rpg.py``. ``human`` is the measure: nobody should be far from it.
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from worldgen import rpg
from worldgen.core import py_rng
from worldgen.data import fauna

CLASSES = ("fighter", "ranger", "thief", "psionic", "mage", "priest")
LEVELS = (1, 6, 12, 19, 22, 30, 39, 46)
FOES_ABOVE = 3


def fights(race: str, level: int, trials: int) -> tuple[float, float]:
    """(share of hit points lost, share of fights won)"""
    top = max(c.level for c in fauna.FAUNA)
    hostile = [c for c in fauna.FAUNA if not c.benign]
    lost = won = 0.0
    for trial in range(trials):
        party = rpg.create_party([(f"M{i}", race, c) for i, c in enumerate(CLASSES)], seed=trial)
        for m in party:
            m.rise_to(level, py_rng("bloods", trial, level, m.cls_key))
        rng = py_rng("bloods", level, trial)
        want = min(level + FOES_ABOVE, top)
        pool = [c for c in hostile if abs(c.level - want) <= 2]
        groups = []
        for _ in range(rng.randint(1, 2)):
            c = rng.choice(pool)
            groups.append([rpg.MonsterTemplate.from_creature(c).spawn(rng) if level + FOES_ABOVE <= top + 2 else
                           rpg.MonsterTemplate.from_creature(c, level=level + FOES_ABOVE).spawn(rng)
                           for _ in range(rng.randint(c.group[0], min(c.group[1], 5)))])
        hp = sum(m.hp for m in party)
        won += rpg.Encounter(party, groups, seed=trial).run().winner == "party"
        lost += 1 - sum(m.hp for m in party) / hp
    return lost / trials, won / trials


def _one(job):
    return job[:2], fights(*job)


def main() -> None:
    trials = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    races = sys.argv[2].split(",") if len(sys.argv) > 2 else \
        [r for r in rpg.PLAYABLE if not r.endswith("yao")] + [f"yao:{b.key}" for b in rpg.BLOODLINES] + [f"half_yao:{b.key}" for b in rpg.BLOODLINES]
    with ProcessPoolExecutor() as pool:
        got = dict(pool.map(_one, [(r, lv, trials) for lv in reversed(LEVELS) for r in races]))
    print(f"{'lost / won':20}" + "".join(f"{lv:>10}" for lv in LEVELS) + "      mean")
    for r in races:
        cells = [got[r, lv] for lv in LEVELS]
        print(f"{r:20}" + "".join(f"  {100 * a:3.0f} /{100 * b:3.0f}" for a, b in cells)
              + f"   {100 * sum(a for a, _ in cells) / len(cells):4.1f} /{100 * sum(b for _, b in cells) / len(cells):3.0f}")


if __name__ == "__main__":
    main()
