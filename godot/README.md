# Worldgen in Godot

The game rewritten for iPad, web and desktop, in Godot 4.8 and GDScript. The Python game stays playable and is the reference
for the rules. A seed gives the same world in both in `World.edition` 0, which the comparisons use. New journeys use edition 6.

**Done:** plates, erosion, climate, rivers, biomes, spirit veins, rock provinces, names, the ground with rivers, lakes, coasts
and plants, 250 years of history (realms, rulers, faiths, trade, wars, works, books, ruins), towns, villages, farms and mines with
their houses, walls, gates, fields and floor plans, danger zones with their hearts and strongholds, the choice of a starting place,
220 kinds of creatures on land, in the air and in the water that graze, hunt, flee and come for the party, the ink look for land and world map, walking by keyboard and touch, a help page (H), a menu by right click or long touch that pauses the game, a sign that shows what a tap does, gathering herbs, food and wood and searching the ground, looking and inspecting (`rpg/lore.gd`, a rule the Python game does not have), saving where
the party stands. The rules of the heroes: seven peoples with their bloodlines, 14 professions, skills and their tiers, the Dao, spells,
641 pieces of gear, growing by levels; a ready-made party, heroes of one's own or heroes rolled by fate
with growing treasures and spirit beasts, a scroll that explains every choice (`view/guide.gd`), and a sheet for each with gear to put on and off.
The party fights in three ranks of two (`rpg/ranks.gd`, unlike the Python game with its two rows of three): the front with everything, the middle with long weapons
and spells of medium range, the back with bows, slings and spells of long range. Bows and bursting spells are bad at arm's length. `tests/ranks.gd` tries it out.

**Water** (`gen/brooks.gd`, only here, worlds from edition 4 on). `Hydrology` knows large rivers only; most land has none for hundreds of columns.
`Brooks` drains the land once more on a net of one node for each 192 columns: creeks that run around all places into the rivers, lakes and the sea,
with ponds and small lakes on their way. Creeks, the rims of ponds and one ford on each stretch of river are shallow, and the party and the beasts wade
through; all other water bars the way. `Ground.water` says what kind of water a column has (`SEA`, `LAKE`, `POND`, `RIVER`, `CREEK`, or `DRY`),
`Ground.shallow` whether one can wade, `Ground.bars(i)` whether it stops the party. `tests/waters.gd` tries it out.
From edition 5 on a ford whose river ends in the sea or a lake is moved up the river onto land (`Brooks.ford_at`).

**Bridges** (`gen/bridges.gd`, only here, in all worlds but those of the comparisons). Every city, town and village with a river in its tile has a bridge
where the river comes nearest, of stone at cities and of wood elsewhere, with a path from the gate. The party and the beasts walk over it (`Ground.over`, `Ground.trail`),
and the map of the world shows it. `Crossings` (`gen/crossings.gd`) finds the way over land to the nearest bridge or ford: a tap across a river walks there by itself.
Land without a city but with an inn is joined to the rest by the waystone of its largest place (`Danger.gateways`, from edition 5 on); empty islands stay out of reach.
`tests/bridges.gd -- 33 7 3 2` checks whole worlds, `tests/bridge_walk.gd` walks over bridges and saves pictures.

**Cliffs** (`gen/cliffs.gd`, only here, worlds from edition 6 on; `World.cliffs` is null before). Most land stays gentle: elsewhere a step is two levels at most.
In rough cells of about 112 columns, few in hills and most in mountains, the ground breaks into terraces and summits of 3 to 11 levels (`Ground.lift`, `Ground.cliff`). It all fades out
towards the borders of the cells, which leaves a net of passes; places, bridges, stairs, array stones, caves and quests lie on it (`Cliffs.rough`), so nothing the game points to needs climbing.
Some summits can only be climbed. A tap beyond a cliff walks around it, up to 64 columns far, or to its foot, where the party asks (`main.gd`, `_ask_climb`);
by the keys the same step twice asks. Climbing goes by strength, speed, level, Snake Speed and load, a climbing rope helps all (`rpg/climb.gd`); whoever slips or jumps takes damage by the height.
Heroes with wings do not fall, and Cloud Step carries the party: later ways to fly belong into `Climb.carries`. Creatures that walk do not cross cliffs.
`tests/cliffs.gd -- 33 7 windows=4` checks whole worlds of side 33, `tests/cliff_walk.gd` climbs, falls and walks around, and saves pictures.

**Fog of war** (`rpg/atlas.gd`, only here). All that the party has not seen is blank paper: on the land what was never within its sight (10 to 18 columns by day,
as far as the light at night; creatures out of sight are not shown), on the map of the world the tiles nobody has been to. The eight tiles around are sketched, more with Mapping, and a way can be planned only
over land that is on the map. Settlements show where the land is charted; ruins, lairs, caves and stairs have to be found. A letter comes with its way drawn on the map, other quests with a rough
ring. Where a journey begins, everybody knows the lie of the land and the peaceful places, no more. `tests/fog_walk.gd`

**Maps for sale** (`rpg/charts.gd`, `view/chart_sample.gd`, only here). Every settlement with an inn sells maps, new ones each week. Four grades show more and more and cover less and less: a rough sketch of the
land around (about 20 gold), a traveller's map, a surveyor's map with ruins, lairs, caves and what creatures were seen, and a master's chart with the ways in, herbs and ore. The price grows with the danger of the land
on it, from about 200, 700 and 2,300 gold in peaceful land to many thousands. An outline beside each says what it covers before the party pays. The party notes on its own map what it meets, gathers and digs up;
notes of the same thing nearby become one ring. `tests/map_walk.gd`

**Rules of fighting and growing that only the Godot game has** (all behind `Ranks.on`; the comparisons turn them off):
- Realms (`rpg/realms.gd`): a breakthrough takes a level, a ritual and a medicine; a foundation can be broken, for a price. `tests/realm_walk.gd`
- Weapon qi (`rpg/qi.gd`): from Expert on a blow reaches further than the weapon, for stamina. The minor Dao and the second Dao of pure humans (`rpg/minor.gd`). `tests/qi_walk.gd`
- Talismans in four ranks, the barrier and formations (`rpg/talisman.gd`). `tests/talisman_walk.gd`
- Treasures bound to a soul, fed and raised, independent from bond 5 on (`rpg/treasure.gd`). `tests/treasure_walk.gd`
  Each craft has one that makes the work surer and finer, weapons catch up with the best smiths from bond 5 on, and the weapon of the own Dao teaches
  faster (`Treasure.TOOLS`, `LATE`, `TEACHES`). `tests/tool_walk.gd`
- Spirit beasts and familiars at the side of a hero (`rpg/companion.gd`, `rpg/familiar.gd`). `tests/beast_walk.gd`
- Up to three bonds for each soul, in any mix: one at first, a second from Golden Core, a third from Dao Union (`Bonds.OPENS`). Each has a setting; in a
  fight it takes the turn of the hero to change it (`rpg/bonds.gd`). `tests/bonds_walk.gd`. With two or three bonds each grows more slowly and its ritual
  costs more (`Bonds.SLOWER`), so at level 44 a hero with one bond is at bond 6, one with three at about 5, 5 and 2
- Quests: targets lie within 2 tiles of the board for a new party and within 8 at most (`QuestBook.NEAR`), every quest tells its way in days of travel, and
  a long way pays more (`WAY_PAY`). `tests/quest_ways.gd` measures it. A journey begins at the array stone of its town
- Mythology grows slowly, and a second look in the same fight teaches only if it shows more (`Knowing.look`). `tests/knowing.gd`
- `tests/career.gd` lets parties grow from level 1 to 50 in this game, with the bonds they can really have, for `tests/blocks.gd`
- Every hero has a name of their own, and the one who speaks counts (`rpg/renown.gd`). Deeds are kept with the hero and fade by their size
  (`Renown.MEMORY`), some never. Heroes join sects and organizations alone. Eight sects have a home, own the places around it and teach members;
  three let in nobody but members and the guests of an Inner Disciple (`rpg/sects.gd`, `view/renown_view.gd`). `tests/renown_walk.gd`,
  `tests/sect_map.gd` prints the homes and lands
- Experience goes by how much stronger the foes are than the party when the fight begins, in level and realm; it never depends on wounds, rounds or
  who falls (`Rules.xp_share`, `Encounter._share_out`). A rumour tells what really lives near a place to begin (`rpg/rumour.gd`).
  `tests/start_walk.gd`; `tests/starts.gd` measures parties in weak and strong surroundings
- From Golden Core on some foes raise barriers, lay formations and leave clouds that stay; a hero who knows that kind of magic can dispel them
  (`rpg/dispel.gd`). `tests/dispel_walk.gd`
- Fights by target: first a foe or a friend is picked, then the orders show what can be done with them (`view/fight_view.gd`). `tests/target_walk.gd`
- 39 skills (`rpg/skill_list.gd`) and unknown finds (`rpg/unknown.gd`). `tests/skill_walk.gd`
- Dungeons in blocks of three floors, each harder than the one before (`Delve.hardness`). `tests/blocks.gd` measures it: a party with three companions, of the level
  at which the block begins, gets through in about one of three tries.

**Music and sounds** (`sound/`, only in the Godot game). The game writes its own music (`sound/composer.gd`) from a seed and plays it with recorded single
notes: each town has a tune of its own that stays the same, by day and by night, and so have every dungeon, the caves and the fights. `sound/soundscape.gd`
decides what is heard where: nature by land, hour and water nearby, steps, doors, and in a fight each blow by its weapon (`ARMS`), by what it meets (`BODIES`)
and each spell by what it does (`SPELLS`). `sound/sounds.gd` plays it all. Y, the help page or More has a volume and a mute for music and another for sounds. In
a browser nothing is heard before the first touch, and an iPad in silent mode stays silent. All recordings are CC0; `sound/SOURCES.md` names each. The files are made by `tools/build_sounds.py`
and the recipes in `tools/fight_sounds.py`. `tests/score.gd` looks at the tunes, `tests/fight_sounds.gd` lets every weapon and spell be heard once,
`tests/sound_walk.gd` walks from place to place; `tools/render_music.py` makes files to listen to.

**Stories** (`rpg/story.gd`, only in the Godot game). A story gives a journey its world, the place where it begins, a small party of its own and a chain
of chapters. The first, "Three friends and a cat" under Stories in the main menu, tells of three friends from a village who join the sect of their land,
find out what it is, flee, are hunted rung by rung (outer, core and personal disciples, then four elders, each band made for the level the party has
that day) and come back for its master. He is made for a party of level 12, every elder who still lives stands beside him, and he lays a formation and
a cloud as `Dispel` has it. The heroes of a story cannot be lost in the open: their cat leads a beaten party away (`Story.rescue`). Q shows what to do
next. `tests/story_walk.gd` plays the chapters on the screen, `tests/story_run.gd` lets parties play the whole story by themselves and prints how it went.

**Through the eyes of the party** (`view/eye_view.gd`, a trial, only in the Godot game). U or the button View shows the land, its towns and the caves as the old dungeon crawlers did: up and down walk, Plants near the party are not one picture: `Strokes.clumps` takes the strokes of a plant apart into its stem and its clumps of leaves, `Studio` paints each alone (`name#2`), and each clump stands at its own depth around the stem, so they move against each other as the party walks past.
left and right turn by a quarter, the corners of the number pad step aside; by touch a herb, an ore sign, a pile, a creature or the rock of a cave is touched where it shows (`EyeView.pick`) and the party goes there to gather, dig, take or fight as in the slanted view; a touch on the ground walks there, the sides of the picture turn, the sky goes ahead and the lower edge back. A long touch asks about what was touched. The slanted view goes on below it and keeps working out the ground, the creatures and what the party knows, so every rule is the same; U leads back. The ground is a net between the middles of
the columns (`EyeView._lie`), houses and walls are bodies (`_built`), plants and signs are the pictures of `Sheet` that turn to the party (`_stand_up`), and below the ground the rock stands as blocks
(`view/cavern.gd`, with `view/eye_rock.gdshader`: uneven rock with stones at its foot, ore as veins, dressed stone in the halls of a city). `view/eye.gdshader` lets everything thin out into the mist of the paper, the night and the dark of the caves. `tests/eye_walk.gd` walks by keys and saves pictures.

**Main menu** (`view/menu_view.gd`, only in the Godot game). The game begins with it, and Escape, N or More leads back to it: go on with the last journey, choose among all that are kept or
delete one, a new game, the stories, settings, quit. A new game goes from the world to the party to the place where it begins: one is suggested on the map, and the player takes it or another.
Every party has files of its own (`rpg/journeys.gd`, `user://journeys`), so nothing replaces anything; their first line is what the menu tells. The one journey of older versions
becomes the first of them. In a browser and on an iPad, Quit only says that all is kept, since the game cannot close itself there. `tests/menu_walk.gd`

**Test world** (`gen/test_world.gd`, only in the Godot game; "Test world" in the main menu). For trying things out: a dungeon of each of the twelve themes, a place of every people, a stronghold,
ruins, bridges, a ford, lakes, the sea, cliffs, a cave, ore and herbs lie around one city, most within some hundred steps, and dangerous land up to danger 9 some tiles away. It is the ordinary world 33
with more realms; `TestWorld.gather` moves places of that world together and digs the dungeons, so whatever the generator learns shows there too. Several places share a tile, which happens nowhere else:
ask `Layout.place_at(column)`, not `site_in(tile)`, for the place the party is in. The party is ready-made with a level of choice, and unless the player wants it otherwise it gets up again when beaten.
"Places" or F9 lists all sights and takes the party there. That list is kept in `data/sights.json`, since looking for it takes ten seconds. After a change to the generator
`tests/test_world.gd` (headless) tells whether it is still right, and `-- write` writes it anew; put new kinds of things into `look_around`. `tests/trial_walk.gd` plays it: every sight, every dungeon, a defeat.

Saves of older rules (`Journeys.RULES`) are not converted: the menu shows them, but cannot open them.

Villages, towns and cities have a mission hall with quests, and now and then somebody there needs help (`rpg/quest_book.gd`, the rules of `worldgen/quests.py`; `gen/roads.gd` finds the
way of letters). Q shows what the party has taken; red flags mark the places on the map and in the land, golden ones where a reward waits. `tests/quest_walk.gd` does one quest of each kind, `tests/quest_reference.py` and `tests/quest_compare.gd` compare the boards with the Python game.

Wild wolves, big cats, foxes, snakes, birds, apes, tortoises and dragons can be tamed in a fight once they are worn down to half their life (`Beast.chance`), dire ones with more trouble.
A tamed beast stands by its hero or rests in the beast pouch (K). `tests/beast_walk.gd` does all of it, and
`tests/fight_reference.py OUT.json 7 200 tame` writes fights with taming for `tests/fight_compare.gd`.

A tap on the map shows the way to a place, T sets out (`rpg/journey.gd`): hours on the road, nights in camp and whom the party meets there.
Array stones (`gen/waystones.gd`) near every inn, at the dungeons of dangerous zones and here and there in the wild lead back to every other one the party
has touched, for a toll. Nights are dark away from the houses, and lights burn down there. `tests/road_walk.gd` does all of it,
`tests/roads_reference.py` and `tests/roads_compare.gd` compare stones, tolls and ways with the Python game.

Peoples, towns, sects and organizations judge the party by its birth and its deeds (`rpg/reputation.gd`, key O). Prices follow, and at -50 nobody
serves it. Sects and organizations keep halls in towns, with work, ranks, a benefit and a weekly wage. Town guards (`rpg/guards.gd`) attack the packs
that follow the party into a place; the fight is played out at once (`rpg/skirmish.gd`), and every guard who falls costs the party its good name there.
`tests/repute_walk.gd` does all of it, `tests/reputation_reference.py` and `tests/reputation_compare.gd` compare it with the Python game.

Strongholds (`rpg/keeps.gd`) stand near the hearts of danger. Whoever sleeps, trades or heals there owes them a defence for a week. Monsters gather
around them until a host marches; it comes in waves with a warlord at the end, and healers patch the party up in between. A garrison left alone falls
the second time and can be retaken. `tests/keep_walk.gd` does all of it, `tests/keeps_reference.py` and `tests/keeps_compare.gd` compare it with the
Python game.

What a hero knows of a creature (`rpg/knowing.gd`) makes it easier to tame, brings more hides, trophies and essence, and makes critical hits
(double damage) more likely, never the hit itself. The Python game does not have this.

Fights in rounds with everything the Python game knows: rows and ranges, spells, breath, hiding, leaders and their commands, running
away and being followed; experience, loot with made and enchanted pieces, choosing what a new level brings, spells and potions outside
of a fight, nights in the open with supplies and ambushes. Inns, shops, temples and masters (`rpg/towns.gd`, `rpg/shop.gd`, `view/service_view.gd`):
walk into the house, tap it or press T; prices follow how the peoples of the place and of the party like each other. A journey is saved at array stones only (F5 or the page of the stone), and a beaten party goes back to that save. Beside it the game always keeps the present place (`Journeys.here`), to go on from after it was left or ended by the system; it is gone when the party falls.

Ore, gems, clay and river gold lie in the ground as in the Python game (`gen/veins.gd`): a search shows where, a tap or B digs. What no pack has room
for stays on the ground for a day (`rpg/piles.gd`), a tap or P takes it.

Dungeons lie under towns, ruins and lairs (`gen/dungeons.gd`, `rpg/delve.gd`, `rpg/dungeon_book.gd`): a stair on the land leads down, Enter or a tap on it
shows how deep and how dangerous it is. Below, the party sees through its own eyes (`view/crawl_view.gd`): the arrows walk and turn, or a tap ahead, left or
right; M or a tap on the small plan opens the whole one, where a tap walks to a place. Torches burn down (`rpg/light.gd`).

**Walls of dungeons and caves.** `tools/rock_art.py` paints them (`python3 tools/rock_art.py [THEME|cave ...]`, needs numpy, scipy and Pillow): for each of the 12 themes in `art/dungeon` wall, floor, ceiling and stair,
the trim of posts and beams where a theme is built, and `_things.webp` with four things that hang on its walls and its three kinds of door; for the caves `art/rock` in grey, which takes the colour of the stone.
`view/crawl_view.gd` builds the walls as bodies: they are straight; where nobody has built they lean a little inwards, each corner by its place in the world, so that neighbours meet (`corner` in `view/crawl_rock.gdshader`). Built walls have posts and beams, and what hangs where is thrown from the place alone.
Nothing of it is kept or in the way. From above, the rock of a cave stands up behind the party (`LandView._stand_rock`). `tests/walls.gd` saves pictures of every theme, the caves and a city below the mountains; it is quick with `--fixed-fps 60`.

Knowledge of creatures is earned (`rpg/knowing.gd`, `rpg/lore.gd`, only in the Godot game): each hero gets to know families (`data/families.json`) and kinds
by inspecting and defeating them, up to the tier of the skill Mythology. In a fight the hero whose turn it is inspects, elsewhere the one who knows the creature best, and only that one
learns from it; a victory teaches everybody. Without it there are only words, with it levels, ranges and what is special.

The skills of knowledge (`rpg/learning.gd`: Mythology, Artifacts, Cultivation Knowledge, Herbalism, Mining, and Fishing with them) grow slowly by use, and skill points add to that only as
far as the experience goes. Only who does both reaches the top of a realm before the next is due; `tests/learning.gd` plays it through.

Bushes, brush and tufts of grass fill every kind of land (`gen/scrub.gd`, `data/scrub.json`, painted by `tools/scrub.py`). They are entries of `Ground.plants` like all plants, with
`size` for their picture, and of no use. What can be eaten shows, with its fruit in the picture. `tests/scrub.gd` counts and takes the time, `tests/lands.gd` takes a picture of every land.

Lilies, reeds, cress and 20 more grow on still water, in shallows and on banks (`gen/waterside.gd`, `data/water_plants.json`, painted by `tools/water_plants.py`), each where the climate and
the kind of water suit it and in stands of one kind. Watercress, lotus and arrowhead can be eaten; water mint and sweet flag heal and the jade lotus holds Qi, so these hide. A plant on the water is
an entry of `Ground.plants` on a `wet` column. `tests/water_plants.gd` counts them.

Mice, small birds, butterflies, bees, beetles and the like (`gen/small_life.gd`, `data/small.json`, only here) stay out of the simulation of creatures: who is on a patch of 16 columns follows from
the seed, the kind of land, the warmth, water nearby and whether it is day or night. A tap or F strikes at them, and one roll decides (`SmallLife.strike`): they are hit, or they get away and are gone; of a swarm never all are
hit. There is no fight and no experience, but sometimes bait for fishing (items with `bait` and `bait_sort`) or a reagent for alchemy (`rpg/small_game.gd`). `view/small_view.gd` draws them from `tools/small_animals.py`;
each group is one node, and `SmallView.place` alone knows how the land is laid out. `tests/small.gd` checks lands, strokes and finds, `tests/small_walk.gd` plays it on the screen.

`view/game_sheet.gd` (`GameSheet`) is the page for games of skill, so far only fishing: a scroll over the dimmed land with a field, the time, the tries and buttons, for all sizes of screens.

Healing plants, Qi roots and orchids hide (`rpg/herbs.gd`), and there are fewer of them, as of food. The best herbalist notices them from near by, more of them and from farther
away the better the skill and the knowledge of that plant; a little luck is left for everybody. A quest for plants tells what they look like, so its plants are found more easily.
From Herbalism 5 on the page Gear makes simple remedies from them: Healing Paste, Bitter Tonic and Root Tonic, weak ones for the first levels. `tests/herbs.gd`

Ore has to be known (`rpg/ores.gd`): without the skill Mining a search shows only reddish earth or dark rock. That can be dug up, half of it is lost, and it teaches what it was. A quest for ore
comes with a piece to know it by. `tests/ores.gd`

Fishing (`rpg/fishing.gd`, `view/fish_view.gd`): with a rod and bait in the pack a tap on water, or I, casts a line. When a fish bites, a mark runs up and down a bar, and a pull counts while it is
in the green range. Bait, skill, Dexterity, Speed and knowing the fish against its level and agility make the range wider, the place of it is chance; the agility of both sets the pace, the strength of the fish against
the rod how many pulls it takes, and the line bears only a few misses. 25 kinds of fish live in creeks, rivers, ponds, lakes, the sea and caves. They can be sold or cleaned for food, those with Qi give essence too, and a
place where many were caught needs days to recover. Any item with a field `bait` goes on the hook. `tests/fishing.gd` has the odds, `tests/fish_walk.gd` plays it.

Fish are as strong as the land around them (`rpg/fish_growth.gd`): a carp becomes a Large, an Old, a Hundred-Year and at last a Ten-Thousand-Year Carp, with more meat. From level 4 on some are steeped in flame, frost,
thunder, venom, iron, yin or blood, more of them where the land is dangerous and each where its element is at home. They hold a reagent beside their meat, for which alchemists have recipes, and from level 24 on an essence.
The key of such a fish says what it is, `fish_carp~24~flame`, and `Rules.item` builds it from that. What a hero knows of carps holds for all of them.

The Monk (`rpg/monk.gd`) takes only staves, throwing stars and darts, and steps out of 5 % of the blows that hit it, and 0.8 % more with each level. `tests/fighters.gd` lets
parties with two of each fighting profession, grown up by `tests/career.gd` with `swap=`, go through the same dungeons; a dodge helped more than a self heal where the Monk was weak, from level 14 on.

**Small parties.** What waits in a dungeon goes by its land and is made for six. A party of fewer learns more from each fight and quest (`Rules.few`), beside sharing it with
fewer, and goes on learning from weaker foes for longer, so it is soon some levels above the land around it. There are single monsters in the open (`Fauna.strays`), two levels
weaker than the land, that start no fight. `tests/few.gd` checks this, and `tests/career.gd` with `size=3 wild=9` measures how fast a party of any size rises.

**Sky and moons** (`gen/heavens.gd`, only here). The seed gives every world one to three moons and a tint of its air. The silver moon is always there, takes 28 days from full
to full and appears the largest; others have other colours, take up to 84 days (`Heavens.CYCLES`) and keep farther out, on orbits that never meet. Sun and moons stand where hour, day and
latitude put them. A night without a moon is, as before, one in which the silver moon is new; the others have no effect on the rules. `tests/heavens.gd`

**What lies behind a fight.** `view/scenery.gd` looks around from where the party stands, the way it faces (`_heading` in `main.gd`; it turns to who attacks): the ground with its real plants, water, houses
and walls, the mountains and fire mountains of the next seven tiles, and the sky at that hour. `view/vista.gd` paints that once for each fight, `view/sky.gdshader` the sky and `view/lea.gdshader` the ground. Below the
ground there is the room or the cave instead. `tests/skies.gd` saves sheets of it by way, hour, moons and land, and takes the time.

**Different from the Python game on purpose** (`World.EDITION`): every shop, inn and temple is a house, no stairs lead to them. Dwarves settle in mountains only,
elves in forests and jungles, each kind of Yao in its own land, humans everywhere (`History.HOMES`). The cities of dwarves and dokkaebi lie below the
ground (`gen/halls.gd`, `gen/below.gd`): a gate leads to a cave with streets, houses, a lake, great halls and wild tunnels, and rock can be dug away.
Journeys saved before that keep their places (edition 1), but get the houses and the caves.

Natural caves open to the surface, mostly in mountains and hills, and one near every start (`gen/caves.gd`). They are dark: the party sees as far as its light reaches, `0` puts it out.
What lives there (`gen/cave_life.gd`) comes for the party along the tunnels, and what sees in the dark notices it from far away; its eyes glow. Twelve dire animals (`data/dire.json`) are
larger, darker and much stronger than their kin, and each has an attack of its own: a party of the same level loses about one fight in three (`tests/dire_fights.gd -- 60 tune` sets their numbers). `tests/caves.gd`, `tests/dire_fights.gd` and `tests/cave_walk.gd` try all this out.

**Workbench.** J, or a door in every settlement: smithing, leatherworking, alchemy, enchanting, and taking things apart. The rules are in
`rpg/crafts.gd`, the page in `view/craft_view.gd`. Smithing needs a settlement, where craftsmen also work for gold. A shop pays for self-made
goods only what the materials are worth. `tests/craft_walk.gd` works through it, `tests/craft_reference.py` and `tests/craft_compare.gd` compare
every recipe with the Python game.

Every people has crafts of its own: dwarves smith best, elves brew and enchant best, Yao work leather best, and humans know a bit of everything.

**Treasures.** The gifts of fate do not grow by themselves here (`rpg/treasure.gd`). A treasure is bound to one soul: a gift from the beginning, one
found with a boss when a hero it suits first puts it on. It takes a twentieth of its hero's experience until it is sated; then a master, or a hero of that
skill, raises it for materials, a ritual (`Bonds.RITUAL`) and 1 to 5 days in the workshop. `tests/treasure_walk.gd` tries it out.

**Pictures from strokes.** Creatures, heroes, plants, marks on the ground, signs, things and places on the map are not kept as pictures but as what the brush does
(`data/strokes/*.gz`, written by `python tools/build_strokes.py` from the painters in `gameui/` and from `tools/drawings.py`: signs, ore, crystal, fungus, portal).
`view/strokes.gd` lays a recipe out, `view/strokes.gdshader` paints it, and `view/studio.gd` does so for the size the screen needs, once for each device: what is painted
is kept in `user://paintings`. Ask with `Studio.picture("creature/tiger", pixels)`; other books of recipes work the same way. How to add a brush is said at the top of `view/strokes.gd`.
An element is a picture of its own that lies between the paper and the creature (`tools/element_layers.py`).
Plants and all else that `art/ink.png` holds hang on one sheet (`view/sheet.gd`), since whole stretches of land draw with it. It starts as `art/ink.png`, is painted while
the world is made and again finer when the screen needs it: `Sheet.draw(on, "thing/chest", box)`, and `Sheet.hang(mesh)` for meshes made with `InkMesh.picture`.
`art/creatures.png` and `art/heroes` are for devices that cannot paint, or for who chooses them on the help page; there the signs of the elements follow the back of the
creature (`view/signs.gd`, `edges()` in `tools/build_godot.py`). The web version leaves them out, see `export_presets.cfg`, and shows a blot of ink instead.
`tests/strokes.gd` paints pictures beside the fixed ones and takes the time, `tests/forest.gd` does so for the first look at a dense forest and for zooming.

Fallen cities below the mountains are open: dark, half buried, and lived in by what lives
in caves, with the stair to their dungeon inside. A save keeps the wounds and trails of creatures. `tests/signs.gd` and `tests/last_walk.gd` try this out.

**The land is seen from the south-east and from above** (`LandView.slant`, `view/slant_town.gd`), with houses, walls and towers as bodies the party walks
around and behind. The ground, fields and ponds are flat meshes, laid slanted; plants, creatures and the party stand upright on them. The arrow keys follow
the screen. A house that hides the party, a stair or an array stone grows thin. Stairs, stones, flags, bundles and creatures are things of their own among
houses and plants (`LandView._marks`, `_behind`, `_cover`): what stands before them covers them. Nothing grows around an array stone or a stair
(`LandView.FREE`), and in worlds of edition 3 no house stands before one (`Waystones._free`, `Dungeons.entrance_of`). Fights and dungeons look as before.
The view from above is still in the code for comparing (`godot --path godot -- above`); `tests/slant.gd` saves pictures of the same places in both.

**Buildings of every people** (`view/masonry.gd`, only the picture; no rule and no plan of a town knows of it). `Masonry.raise` says once, in three dimensions, how a building
looks: walls, timber, lattice windows, swept roofs, steps, signs. A brush from `view/brushes.gd` paints it: `Slanted` for the land, `Facing` for what lies behind a fight, `Solid` as a body
for the eyes of the party. So a new building is written once and stands in all three. It is painted from back to front and from bottom to top, and `sees` leaves out the sides one does
not see. `Masonry.PEOPLES` holds the colours and the way of building of each people: humans and Yao build Chinese houses, shops, pagodas, palaces and city walls, dwarves and gnomes with squared blocks of
stone, elves and faeries in the crowns of trees, kobolds and rattkin under mounds, goblins with poles and hides. The place of a house decides which of the forms it takes. `Masonry.array_stone` is the array stone, dull or awake.
`tests/buildings.gd` saves sheets of all of them, `tests/town_shots.gd` pictures of real towns, on request through the eyes of the party or behind a fight.

**The land lies in terraces.** Every level of the ground (`Ground.level`) is drawn 0.7 columns further up the sheet (`LandView.STEP`, `rise`), with the
faces of higher ground that look south and east in a darker wash (`_terraces`); plants, houses, creatures, marks and taps follow. All that a place has built stands
on one level, the highest ground under its streets (`_foot`, `_tops_of`), so a town on a slope has its own terrace and no hill rises among its houses. A plant behind higher ground loses the part of its foot that the ground hides (`AHEAD`, `plant_on`). Nothing of the rules changes: a step up or down costs
nothing. Streets, fields and ponds are covered by higher ground before them: its columns are painted once more over them (`_hills_before`). Below the ground all is flat. `tests/heights.gd` saves pictures of hills and mountains and checks that a tap finds its column.

**Houses are solid.** The base of a standing house bars the way like a wall, in both views and below the mountains (`Layout.solid`). Every house has a door, in the
south where nothing stands before it (`Layout._doors`, `Structure.door` is the column before it). A step from there into the house opens the inn, shop or temple; a tap on
a house walks around it to the door. In worlds of edition 3 houses stand in rows of two that touch, with lanes of four columns between the rows (`Layout._rows`, `ROOMY`);
where two houses still stand closer than three columns without touching, as burrows do, the larger gives way or the two grow into a row (`Layout._apart`), and below the mountains every second house of a row stands against its neighbour. Journeys from before keep their towns. `tests/doors.gd` checks whole worlds, `tests/slant.gd` walks to a door.

**Left out on purpose:** the pixel look, and the plan in place of the view inside a dungeon.

## Running it

```bash
godot --path godot                                                    # play
python tools/build_godot.py                                           # tables and pictures from the Python game, after a change there
python godot/tests/reference.py /tmp/ref.json 7 smaller               # what the Python game makes of a seed ...
godot --headless --path godot -s tests/compare.gd -- /tmp/ref.json    # ... and whether Godot makes the same
python godot/tests/history_reference.py /tmp/his.json 7 smaller       # the same for history, towns and houses ...
godot --headless --path godot -s tests/history_compare.gd -- /tmp/his.json
python godot/tests/life_reference.py /tmp/life.json 7 smaller 160     # and for who lives where and what becomes of them in 160 minutes
godot --headless --path godot -s tests/life_compare.gd -- /tmp/life.json
python godot/tests/hero_reference.py /tmp/heroes.json 7               # and for heroes of every people and profession, new and grown
godot --headless --path godot -s tests/hero_compare.gd -- /tmp/heroes.json
python godot/tests/fate_reference.py /tmp/fates.json 7                # rolls of fate, their heroes and spirit beasts
godot --headless --path godot -s tests/fate_compare.gd -- /tmp/fates.json
python godot/tests/gather_reference.py /tmp/gather.json 7            # herbs and wood
godot --headless --path godot -s tests/gather_compare.gd -- /tmp/gather.json
python godot/tests/mine_reference.py /tmp/mine.json 7 smaller          # ore, the signs of it and digging
godot --headless --path godot -s tests/mine_compare.gd -- /tmp/mine.json
godot --headless --path godot -s tests/places.gd -- 1 2 3              # who lives where, and whether every shop is a house one can reach
python godot/tests/town_reference.py /tmp/towns.json 7 smaller         # inns, shops, temples and masters
godot --headless --path godot -s tests/town_compare.gd -- /tmp/towns.json
python godot/tests/fight_reference.py /tmp/fights.json 7 200          # and for whole fights, what they leave behind and the night after
godot --headless --path godot -s tests/fight_compare.gd -- /tmp/fights.json
godot --path godot -s tests/walk.gd -- /tmp                           # plays by keys and touch and saves pictures
zsh godot/publish_web.sh                                              # builds the web version and puts it online (branch gh-pages)
```

One world hides what shows in another: `tests/worlds.sh` runs all comparisons on several. `tests/orders.gd` gives every kind of order the way the
fight screen does, `tests/monkey.gd` plays with random keys and taps, `tests/chase.gd` runs after shy animals, `tests/faults_walk.gd` plays through
the faults of the first code review, `tests/played_walk.gd` those of the first playtest. The play tests throw away the saved journey, so give them a `HOME` of their own.

`tests/sizes.gd` opens every screen at the sizes of phones, tablets and desks, with all sizes of text, and reports what sticks out or cannot be
reached: `godot --path godot -s tests/sizes.gd -- OUTPUT_DIRECTORY [phone phone_wide ...]`. How large text is and how pages fold and scroll is in
`view/pages.gd`.

Keep to GDScript and the Compatibility renderer, and do not rely on threads: the web version runs in Safari on the iPad.

## iPad app

`godot --headless --path godot --export-debug iPad build/ios/Worldgen.ipa` writes an Xcode project to `godot/build/ios`. The
team in `export_presets.cfg` is a placeholder; choose the real one in Xcode under Signing & Capabilities. The official
Godot 4.8 templates do not link for the simulator (their Godot library is x86_64 only, AccessKit arm64 only), so test on a device.
