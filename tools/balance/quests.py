"""M5: what quests pay, by kind, level and size of the party.

    python tools/balance/quests.py [--career 1]

Experience for each member as percent of the level that member is on, for a quest of the party's own level; "high"
is a quest four levels above the party, such as the catacombs under the first town. Gold for the whole party.
"""
from __future__ import annotations

from types import SimpleNamespace

from common import mean, parser

LEVELS = (1, 5, 10, 20, 35)
SIZES = (1, 3, 6)


def main() -> None:
    parser(__doc__).parse_args()
    from gameui.party import DEFAULT_PARTY
    from worldgen import rpg
    from worldgen.quests import QUEST_RULES, QuestBook

    print("kind     members | " + " | ".join(f"level {lv:2}: own  high   gold" for lv in LEVELS))
    top = 0.0
    for kind, monsters in QUEST_RULES.monsters:
        base, per_level = next(g[1:] for g in QUEST_RULES.gold if g[0] == kind)
        for n in SIZES:
            cells = []
            for lv in LEVELS:
                party = rpg.create_party(DEFAULT_PARTY[:n], seed=1)
                for m in party.members:
                    if lv > 1:
                        m.rise_to(lv)
                part = []
                for above in (0, 4):
                    xp = monsters * rpg.MonsterTemplate.derive("quest", lv + above, group=(2, 3)).xp
                    shares = QuestBook.shares(SimpleNamespace(xp=xp, level=lv + above), party)
                    each = [100 * shares[m.uid] / (m.cls.xp_for_level(m.level + 1, m.rules) - m.cls.xp_for_level(m.level, m.rules))
                            for m in party.members]
                    top = max(top, *each)
                    part.append(mean(each))
                cells.append(f"{part[0]:10.0f} % {part[1]:3.0f} % {base + per_level * lv:6}")
            print(f"{kind:8} {n:7} | " + " | ".join(cells))
    print(f"most that one member got from one quest: {top:.0f} % of a level")


if __name__ == "__main__":
    main()
