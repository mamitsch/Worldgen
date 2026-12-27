# Worldgen in Godot

The game rewritten for iPad, web and desktop, in Godot 4.8 and GDScript. The Python game stays playable and is the reference
for the rules: a seed must give the same world in both.

**Done:** plates, erosion, climate, rivers, biomes, spirit veins, rock provinces, names, the ground with rivers, lakes, coasts
and plants, 250 years of history (realms, rulers, faiths, trade, wars, works, books, ruins), towns, villages, farms and mines with
their houses, walls, gates, fields and floor plans, danger zones with their hearts and strongholds, the choice of a starting place,
220 kinds of creatures on land, in the air and in the water that graze, hunt, flee and come for the party, the ink look for land and world map, walking by keyboard and touch, saving where
the party stands. The rules of the heroes: seven peoples with their bloodlines, 14 professions, skills and their tiers, the Dao, spells,
641 pieces of gear, growing by levels; a ready-made party or heroes of one's own, and a sheet for each with gear to put on and off.

**Not carried over yet:** caves and what lives in them, ore and other finds in the ground, heroes rolled by fate, spirit beasts,
choosing by hand what a new level brings (the rules can, but nobody gains experience yet), fights, dungeons (lairs are only on
the map), quests, sieges of strongholds, and what happens inside houses: inns, shops and temples have their place and their sign, but
nobody serves there. Until there are fights, a pack that reaches the party lets it go. Packs that were lost do not come back, and
creatures start afresh when a saved journey is opened. Those steeped in an element are only tinted, not painted with its signs.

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
godot --path godot -s tests/walk.gd -- /tmp                           # plays by keys and touch and saves pictures
zsh godot/publish_web.sh                                              # builds the web version and puts it online (branch gh-pages)
```

Keep to GDScript and the Compatibility renderer, and do not rely on threads: the web version runs in Safari on the iPad.

## iPad app

`godot --headless --path godot --export-debug iPad build/ios/Worldgen.ipa` writes an Xcode project to `godot/build/ios`. The
team in `export_presets.cfg` is a placeholder; choose the real one in Xcode under Signing & Capabilities. The official
Godot 4.8 templates do not link for the simulator (their Godot library is x86_64 only, AccessKit arm64 only), so test on a device.
