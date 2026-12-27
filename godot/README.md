# Worldgen in Godot

The game rewritten for iPad, web and desktop, in Godot 4.8 and GDScript. The Python game stays playable and is the reference
for the rules: a seed must give the same world in both.

**Done:** plates, erosion, climate, rivers, biomes, spirit veins, rock provinces, names, the ground with rivers, lakes, coasts
and plants, 250 years of history (realms, rulers, faiths, trade, wars, works, books, ruins), towns, villages, farms and mines with
their houses, walls, gates, fields and floor plans, danger zones with their hearts and strongholds, the choice of a starting place,
220 kinds of creatures on land, in the air and in the water that graze, hunt, flee and come for the party, the ink look for land and world map, walking by keyboard and touch, a help page (H), a menu by right click or long touch that pauses the game, a sign that shows what a tap does, gathering herbs, food and wood and searching the ground, looking and inspecting (`rpg/lore.gd`, a rule the Python game does not have), saving where
the party stands. The rules of the heroes: seven peoples with their bloodlines, 14 professions, skills and their tiers, the Dao, spells,
641 pieces of gear, growing by levels; a ready-made party, heroes of one's own or heroes rolled by fate
with growing treasures and spirit beasts, a scroll that explains every choice (`view/guide.gd`), and a sheet for each with gear to put on and off.
Fights in rounds with everything the Python game knows: rows and ranges, spells, breath, hiding, leaders and their commands, running
away and being followed; experience, loot with made and enchanted pieces, choosing what a new level brings, spells and potions outside
of a fight, nights in the open with supplies and ambushes. Inns, shops, temples and masters (`rpg/towns.gd`, `rpg/shop.gd`, `view/service_view.gd`):
walk into the house, tap it or press T; prices follow how the peoples of the place and of the party like each other. A beaten party goes on from where it was last saved.

**Not carried over yet:** caves and what lives in them, ore and other finds in the ground, taming of
wild beasts, lights and torches (the party counts as lit), dungeons (lairs are only on the map), quests, sieges of strongholds, workshops,
what the party's deeds do to its name, and the paths of level 50. What nobody can carry after a fight is lost. Wounds and
trails of creatures are forgotten when a saved journey is opened, the dead stay dead for three days. Creatures steeped in an element are only tinted, not
painted with its signs.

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
python godot/tests/town_reference.py /tmp/towns.json 7 smaller         # inns, shops, temples and masters
godot --headless --path godot -s tests/town_compare.gd -- /tmp/towns.json
python godot/tests/fight_reference.py /tmp/fights.json 7 200          # and for whole fights, what they leave behind and the night after
godot --headless --path godot -s tests/fight_compare.gd -- /tmp/fights.json
godot --path godot -s tests/walk.gd -- /tmp                           # plays by keys and touch and saves pictures
zsh godot/publish_web.sh                                              # builds the web version and puts it online (branch gh-pages)
```

Keep to GDScript and the Compatibility renderer, and do not rely on threads: the web version runs in Safari on the iPad.

## iPad app

`godot --headless --path godot --export-debug iPad build/ios/Worldgen.ipa` writes an Xcode project to `godot/build/ios`. The
team in `export_presets.cfg` is a placeholder; choose the real one in Xcode under Signing & Capabilities. The official
Godot 4.8 templates do not link for the simulator (their Godot library is x86_64 only, AccessKit arm64 only), so test on a device.
