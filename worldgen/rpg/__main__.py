"""Demo: roll a party and let it fight.  python -m worldgen.rpg --seed 7 --level 3 --foes wolf:3 zombie:2"""
from __future__ import annotations

import argparse

from ..core import py_rng
from . import SAMPLE_MONSTERS, Encounter, MonsterTemplate, create_party

PARTY = [("Brenna", "dwarf", "fighter"), ("Kara", "human", "valkyrie", "female"), ("Tok", "lizardman", "samurai"),
         ("Sil", "elf", "mage"), ("Odo", "gnome", "priest"), ("Miu", "felpurr", "thief")]


def _template(key: str) -> MonsterTemplate:
    if key in SAMPLE_MONSTERS:
        return SAMPLE_MONSTERS[key]
    from ..data import fauna
    return MonsterTemplate.from_creature(fauna.BY_KEY[key])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--level", type=int, default=1, help="level of the party")
    ap.add_argument("--foes", nargs="*", default=["giant_rat:4", "kobold_raider:3"], help="species:count per group")
    args = ap.parse_args()
    rng = py_rng("demo", args.seed)
    party = create_party(PARTY, seed=args.seed)
    for m in party:
        m.gain_xp(m.cls.xp_for_level(args.level), rng)
        s = m.sheet()
        a = s["attributes"]
        print(f"{m.name:8} {s['race_name']:10} {s['class_name']:9} L{m.level:<2} HP {m.max_hp:3}  AC {s['armor_class']:3}  "
              + " ".join(f"{k.upper()} {a[k]:2}" for k in a) + f"  spells {len(m.spells)}")
    groups = []
    for spec in args.foes:
        key, _, n = spec.partition(":")
        groups.append(_template(key).spawn_group(rng, int(n or 1)))
    print()
    fight = Encounter(party, groups, seed=args.seed)
    while not fight.winner and fight.round_no < 60:
        events = fight.round()
        print(f"--- round {fight.round_no}")
        for e in events:
            if e.text:
                print("  " + e.text)
    if fight.result and fight.result.loot:
        print("loot: " + ", ".join(f"{n} x {it.name}" for it, n, _ in fight.result.loot))


if __name__ == "__main__":
    main()
