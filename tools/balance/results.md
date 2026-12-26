# Balance from level 1 to 50: what was measured

A party of six is the yardstick; playing alone stays the hard mode. Six scripts, each with its use at the top:

| script | measures | minutes on 4 cores |
|---|---|---|
| `career.py SEED [buy\|craft] [--members N]` | M1: a whole career: fights a level, gold earned and spent, bags; writes a party per level | 0.6 |
| `land.py [--ahead N]` | M2 and M3: fights per 100 steps on foot by danger, packs and heads in a fight, most common species | 2 |
| `dungeons.py [--shift N]` | M4: ordinary floors and bosses of every theme at the recommended level and four deeper | 1 |
| `quests.py` | M5: share of a level that a quest pays each member | 0.2 |
| `packs.py` | M6: share of the finds of three floors that stays behind, by party size and bags | 1 |
| `firstday.py` | M7: the first day of new parties; with `--goal 4` the fights until level 4 | 3 |

`land.py`, `dungeons.py`, `quests.py` and `packs.py` need the parties of `career.py 1` to `career.py 4`, which lie in
`out/balance/`. The seeds are fixed, so a change of a number is a change of the rules. All of them use the automatic
orders of the rules; none knows how a person plays, and haggling, traps and potions drunk in a fight are left out.

## Before (state of pull request 86)

**M1, careers of six, seeds 1 to 4 (buying)**: all four reach level 50, every member at 50.

| seed | fights (115 to 134 days) | fights a level 1-10 / 11-20 / 21-30 / 31-40 / 41-50 | small, medium, large bags for all at level | supplies and temple, % of what is earned |
|---|---|---|---|---|
| 1 | 1,491 | 33 / 20 / 22 / 43 / 31 | 12 / 27 / 46 | 21 / 31 / 68 / 45 / 19 |
| 2 | 1,747 | 34 / 22 / 33 / 38 / 48 | 6 / 17 / 44 | 17 / 27 / 38 / 50 / 20 |
| 3 | 1,779 | 33 / 19 / 41 / 37 / 49 | 14 / 19 / 40 | 24 / 24 / 42 / 38 / 40 |
| 4 | 1,569 | 38 / 17 / 37 / 38 / 28 | 8 / 18 / 40 | 24 / 34 / 36 / 35 / 17 |

**M2 and M3, on foot at the level of the land, worlds 3, 7, 11**

| danger | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| fights per 100 steps | 0.6 | 1.1 | 3.6 | 6.1 | 4.6 | 5.6 | 12.6 | 15.1 |
| busiest place | 2.4 | 3.8 | 10.6 | 13.1 | 11.2 | 16.2 | 25.0 | 24.4 |
| packs in a fight | 1.0 | 1.2 | 1.1 | 1.2 | 1.1 | 1.2 | 1.5 | 2.0 |
| rounds, median (most) | 1 (3) | 3 (16) | 2 (6) | 2 (10) | 2 (6) | 3 (10) | 5 (32) | 6 (20) |
| fights won % | 100 | 96 | 100 | 100 | 100 | 100 | 86 | 100 |
| most common species % | 51 | 50 | 40 | 46 | 49 | 73 | 72 | 77 |

**M4, dungeons at the recommended level**: ordinary floors 99 to 100 % won, 99 to 100 % without a death. Bosses (danger 2, 4,
6, 8; first and second boss) won 100/100, 100/97, 97/91, 96/95 %; four floors deeper 41/74, 78/69, 78/88, 85/82 %.

**M5, one quest of the own level, share of a level**: six members 6 to 39 %, a lone hero up to 270 %; a quest four levels
above up to 3,720 %.

**M6, finds left behind %, with no bags / one small / three small bags each**

| members | 1 | 2 | 3 | 6 |
|---|---|---|---|---|
| no bags | 92-94 | 86-88 | 80-83 | 60-73 |
| one | 87-91 | 77-80 | 64-73 | 26-51 |
| three | 79-81 | 60-67 | 35-53 | 0-23 |

**M7, first day**: 2 of 24 new parties are wiped out (worlds 8 and 9), 3 meet nobody.
