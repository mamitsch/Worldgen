# Balance from level 1 to 50: what was measured

A party of six is the yardstick; playing alone stays the hard mode. Seven scripts, each with its use at the top:

| script | measures | minutes on 4 cores |
|---|---|---|
| `career.py SEED [buy\|craft] [--members N]` | M1: a whole career: fights a level, gold earned and spent, bags; writes a party per level | 0.6 |
| `land.py [--ahead N]` | M2 and M3: fights per 100 steps on foot by danger, packs and heads in a fight, most common species | 2 |
| `dungeons.py [--shift N]` | M4: ordinary floors and bosses of every theme at the recommended level and four deeper | 1 |
| `quests.py` | M5: share of a level that a quest pays each member | 0.2 |
| `packs.py` | M6: share of the finds of three floors that stays behind, by party size and bags | 1 |
| `spirits.py` | M8: the last trial, against the spirit of a boss, by level and theme | 0.5 |
| `firstday.py` | M7: the first day of new parties; with `--goal 4` the fights until level 4 | 3 |

`land.py`, `dungeons.py`, `quests.py`, `packs.py` and `spirits.py` need the parties of `career.py 1` to `career.py 4`, which lie in
`out/balance/`. The seeds are fixed, so a change of a number is a change of the rules. All of them use the automatic
orders of the rules; none knows how a person plays, and haggling, traps and potions drunk in a fight are left out.

## Before (state of pull request 86)

**M1, careers**: all reach level 50 with every member there. Bosses at the end of three floors: 123 of 129 beaten (95 %)
while buying gear, 115 of 129 (89 %) while crafting it.

| career | fights | fights a level 1-10 / 11-20 / 21-30 / 31-40 / 41-50 | small, medium, large bags for all at level | supplies and temple, % of what is earned |
|---|---|---|---|---|
| buying 1 | 1,242 | 31 / 18 / 20 / 26 / 29 | 8 / 17 / 40 | 19 / 9 / 18 / 29 / 44 |
| buying 2 | 1,215 | 26 / 21 / 31 / 27 / 17 | 9 / 19 / 39 | 17 / 18 / 22 / 24 / 20 |
| buying 3 | 1,104 | 33 / 19 / 20 / 20 / 17 | 8 / 19 / 43 | 13 / 18 / 11 / 14 / 17 |
| buying 4 | 1,219 | 30 / 18 / 22 / 31 / 20 | 8 / 17 / 39 | 21 / 10 / 9 / 27 / 27 |
| crafting 1 | 1,340 | 29 / 18 / 24 / 36 / 27 | - / - / - | 10 / 20 / 14 / 19 / 18 |
| crafting 2 | 1,204 | 31 / 21 / 20 / 26 / 21 | 18 / 18 / 46 | 8 / 20 / 15 / 22 / 21 |
| crafting 3 | 1,157 | 35 / 20 / 20 / 21 / 19 | 12 / 18 / 38 | 16 / 17 / 15 / 10 / 34 |
| crafting 4 | 1,216 | 26 / 15 / 25 / 30 / 25 | 7 / 20 / 44 | 13 / 22 / 23 / 28 / 28 |
| three members 1 | 985 | 26 / 12 / 19 / 25 / 16 | 7 / 14 / 35 | 15 / 22 / 30 / 28 / 48 |
| three members 2 | 944 | 19 / 13 / 15 / 28 / 20 | 8 / 16 / 41 | 12 / 10 / 15 / 23 / 43 |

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

Ten levels above the land (`land.py --ahead 10`), fights per 100 steps on danger 2 to 9: 0.6, 1.1, 3.6, 6.1, 4.6, 5.6, 12.6, 15.1,
each worth less than 1 % of a level. Way to level 4 (`firstday.py --goal 4`): 112 fights in world 7; in worlds 2 and 11 the
autopilot met too few monsters to get there in its time.

## After (state of pull request 94)

| aim | before | after | met |
|---|---|---|---|
| fights per 100 steps, danger 4 to 9: 2 to 3.5 | 3.6 to 15.1 | 2.3 to 3.5 | yes |
| busiest place at most 7 | 25.0 | 8.1 (danger 4), 7.5 (danger 5), 6.2 and less above | nearly |
| danger 9: median at most 15 rounds, most 30 | 6, 20 (danger 8: 32) | 3, 7 (danger 8: 13) | yes |
| no species over half of the packs, danger 7 / 8 / 9 | 73 / 72 / 77 % | 65 / 52 / 48 % | danger 7 not |
| ten levels above the land: at most 1 fight per 100 steps | 3.6 to 15.1 | 0.0 to 0.2 | yes |
| ordinary floors: 90 % without a death | 99 to 100 % | 99 to 100 % | yes |
| bosses, 65 to 90 % won, at the end of three floors (M1, buying / crafting) | 95 / 89 % | 79 / 84 % | yes |
| the same, rested, as a single fight (M4) | 91 to 100 % | 90 to 99 % | no |
| bosses four floors deeper, 30 to 60 % won (M4) | 41 to 88 % | 9 to 83 % | danger 6 and 8 too easy, first boss of danger 2 too hard |
| one quest at most 40 % of a level | up to 3,720 % | 40 % | yes |
| no jump in the temple price above 100 gold | 400 | 100 | yes |
| three members leave as much behind as six (no bags / three small ones) | 82 / 44 % against 68 / 12 % | 57 / 20 % against 66 / 13 % | without bags; with bags 7 points more |
| two members at most 80 / 45 % | 87 / 63 % | 73 / 47 % | nearly |
| alone at most 90 / 70 % | 93 / 80 % | 84 / 71 % | nearly |
| a level takes 14 to 28 fights to level 16, at most 40 to 50 | see below | see below | on average; see below |
| small bags at level 8 to 12, medium 22 to 30, large 45 to 50 | see below | see below | medium and large come a little early |
| supplies and temple 10 to 25 % of what is earned | 8 to 44 % | 7 to 34 % | mostly |
| at most 2 of 24 new parties wiped out on the first day | 2 | 2 | yes |

**M1, careers**: all reach level 50 with every member there. Bosses at the end of three floors: 96 of 121 beaten (79 %) while
buying, 109 of 130 (84 %) while crafting.

| career | fights | fights a level 1-10 / 11-20 / 21-30 / 31-40 / 41-50 | small, medium, large bags for all at level | supplies and temple, % of what is earned |
|---|---|---|---|---|
| buying 1 | 1,210 | 29 / 15 / 32 / 24 / 21 | 7 / 21 / 41 | 12 / 10 / 10 / 7 / 23 |
| buying 2 | 1,259 | 28 / 17 / 22 / 27 / 33 | 9 / 20 / 38 | 8 / 10 / 14 / 23 / 14 |
| buying 3 | 1,254 | 30 / 22 / 26 / 27 / 20 | 13 / 20 / 45 | 13 / 15 / 25 / 31 / 19 |
| buying 4 | 1,188 | 32 / 19 / 19 / 28 / 21 | 8 / 19 / 39 | 14 / 14 / 11 / 18 / 20 |
| crafting 1 | 1,213 | 32 / 16 / 24 / 30 / 19 | 14 / 21 / 42 | 9 / 28 / 16 / 23 / 22 |
| crafting 2 | 1,367 | 30 / 24 / 27 / 31 / 25 | 12 / 18 / 41 | 7 / 20 / 20 / 24 / 24 |
| crafting 3 | 1,498 | 30 / 29 / 35 / 35 / 21 | 7 / 16 / 42 | 10 / 15 / 30 / 34 / 23 |
| crafting 4 | 1,260 | 28 / 24 / 22 / 30 / 24 | 6 / 17 / 40 | 14 / 13 / 12 / 21 / 18 |
| three members 1 | 1,275 | 20 / 17 / 34 / 35 / 23 | 8 / 17 / 33 | 9 / 9 / 15 / 12 / 31 |
| three members 2 | 1,174 | 24 / 15 / 24 / 41 / 13 | 6 / 14 / 34 | 8 / 21 / 17 / 19 / 24 |

**M2 and M3, on foot at the level of the land**

| danger | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|
| fights per 100 steps | 0.6 | 1.0 | 2.4 | 2.6 | 2.3 | 2.4 | 2.7 | 3.5 |
| busiest place | 2.4 | 3.8 | 8.1 | 7.5 | 5.0 | 6.2 | 5.6 | 5.0 |
| packs in a fight | 1.0 | 1.1 | 1.2 | 1.1 | 1.1 | 1.1 | 1.0 | 1.1 |
| rounds, median (most) | 1 (3) | 3 (21) | 3 (6) | 2 (5) | 2 (6) | 3 (17) | 4 (13) | 3 (7) |
| fights won % | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| most common species % | 51 | 50 | 40 | 51 | 45 | 65 | 52 | 48 |

**M4**: bosses of danger 2, 4, 6, 8, first and second, rested party at the recommended level, which is now one level lower:
99/99, 96/96, 96/90, 93/93 % won; four floors deeper 9/31, 30/53, 67/83, 75/66 %. With a quarter more strength instead of an
eighth it was 99/100, 99/91, 90/85, 85/80 and 6/34, 35/32, 53/64, 56/47 %, but parties that come out of three floors then won only 26 of 46 on
levels 31 to 40. The parties of the two runs differ, so a few points mean nothing.

**M6, finds left behind %, with no bags / one small / three small bags each**

| members | 1 | 2 | 3 | 6 |
|---|---|---|---|---|
| no bags | 83-85 | 69-76 | 49-65 | 64-69 |
| one | 78-84 | 57-67 | 33-53 | 28-51 |
| three | 66-74 | 38-56 | 6-37 | 0-25 |

**M7**: 2 of 24 new parties wiped out, 3 meet nobody. Way to level 4: 112 fights in world 7 as before (aim 90 to 110); worlds 2
and 11 again too few monsters for the autopilot.

From level 12 on, gold in the pocket was more than three times the dearest thing the party still wanted on 10 of 304 levels
(before: 44 of 304), all in three of the eight careers.
14 of 392 levels took more than 50 fights, up to 94 (before: 9 of 392, up to 96).
Not measured: how it feels to a person, large worlds, trials and meditation.

## Leftovers (after pull request 95)

Changed: `CROWD` at the levels of danger 4 and 5; the water is thinned out like the land, more kinds live in rivers and lakes, and
from level 10 on all of them count alike there; medium bags cost 10,000 and large ones 42,000 gold; `SPIRITS` by theme.

| aim | before | after |
|---|---|---|
| busiest place at most 7, danger 4 / 5 | 8.1 / 7.5 | 6.9 / 6.2 |
| fights per 100 steps 2 to 3.5, danger 4 / 5 | 2.4 / 2.6 | 2.0 / 2.1 |
| no species over half of the packs, danger 7 | 65 % | 51 % |
| medium bags for all at level 22 to 30 | 16 to 21 | 19 to 24 |
| large bags for all at level 45 to 50 | 38 to 45 | 44 to 49 |
| bosses at the end of three floors, buying / crafting | 79 / 84 % | 82 / 78 % |
| last trial won (M8), all themes together | 48 % | 57 % |
| ... easiest and hardest theme | 100 and 7 % | 72 and 40 % |

The 65 % at danger 7 came from the water: beside rivers only depth dwellers lived, off the coasts mostly sea monsters.
A trial counts only for a seeker who is still standing, which was so in 45 % of all trials; it can be tried again.

**Large worlds** (257 x 257 tiles, seeds 1 to 8): 6 to 8 seconds and under 100 MB to make one (seeds 3, 7, 11). Trade between realms went from 0 to 18 routes a
world to 26 to 157, wars from 0 to 4 to 4 to 11, mixed towns from 0 to 5 to 3 to 42. The nearest trial of a skill is about 40 tiles from a start
(before: 84 to 99), as on a medium map. Three worlds were played for 40 journeys each, with saves: no fault.

## Peoples, ancestries and bloodlines

`bloods.py`: six members of one blood against foes three levels above them, starting gear, eight levels from 1 to 46, 60 fights each.
Hit points lost: human 48 %, dwarf 41, elf 49; Yao of the tiger 41, peng 42, qilin 44, phoenix 45, wolf 46, ape 47, dragon 48, fox 49,
crow 49, serpent 50, tortoise 50, crane 52. The older peoples lost 46 to 54 %. Six of a kind show six times what one member brings.
(Measured before the last cut to dwarf and peng and before monsters hit harder.)

The new party of companions beat 94 % of the bosses in careers 1 to 4 (before: 84 %), so monsters hit harder: `DMG_PER_LEVEL` 1.7 to 1.9.
With it 108 of 133 bosses (81 %) fell.

## Spirit beasts

`beasts.py --trials 3 --slots 1 3 5`: career parties of level 3 to 44 against foes 2 to 8 levels above them, one member replaced by a beast of the
same level, 36 fights a cell. Hit points lost / fights won, mean over all levels: the party as it was 28 % / 90 %, with the place empty
45 / 76. With a beast: tiger 29 / 89, tortoise 30 / 89, peng 30 / 89, wolf 30 / 89, ape 30 / 89, serpent 30 / 90, dragon 31 / 88,
qilin 31 / 85, crow 32 / 87, phoenix 32 / 86, crane 33 / 85, fox 37 / 83. So a beast is worth most of a hero, and needs no gear.
In the three places of the front row (`--slots 0 1 2`, 2 trials, before `GENTLE` rose from 0.45 to 0.6): 27 / 92 as it was, 52 / 67 empty, 29 to 38 / 78 to 90 with a beast.

With arts and a fed core (`--raised`, same fights): the party as it was 28 / 90. With a beast: ape 25 / 93, tiger 26 / 92, serpent 28 / 91, wolf 28 / 89,
dragon 28 / 91, tortoise 29 / 90, peng 29 / 89, crow 30 / 88, qilin 31 / 88, crane 31 / 87, phoenix 33 / 85, fox 35 / 85. A raised beast is worth a hero.
