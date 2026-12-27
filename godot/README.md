# Worldgen in Godot

The game rewritten for iPad, web and desktop, in Godot 4.8 and GDScript. The Python game stays playable and is the reference
for the rules: a seed must give the same world in both.

**Done:** plates, erosion, climate, rivers, biomes, spirit veins, rock provinces, names, the ground with rivers, lakes, coasts
and plants, 250 years of history (realms, rulers, faiths, trade, wars, works, books, ruins), towns, villages, farms and mines with
their houses, walls, gates, fields and floor plans, the ink look for land and world map, walking by keyboard and touch, saving where
the party stands.

**Not carried over yet:** danger zones and strongholds, creatures, caves, ore and other finds in the ground, heroes, fights, dungeons,
quests, and what happens inside houses: inns, shops and temples have their place and their sign, but nobody serves there. Until danger
zones exist, the party starts in the first capital that lies in a mild land, not in the tamest place.

## Running it

```bash
godot --path godot                                                    # play
python tools/build_godot.py                                           # tables and pictures from the Python game, after a change there
python godot/tests/reference.py /tmp/ref.json 7 smaller               # what the Python game makes of a seed ...
godot --headless --path godot -s tests/compare.gd -- /tmp/ref.json    # ... and whether Godot makes the same
python godot/tests/history_reference.py /tmp/his.json 7 smaller       # the same for history, towns and houses ...
godot --headless --path godot -s tests/history_compare.gd -- /tmp/his.json
godot --path godot -s tests/walk.gd -- /tmp                           # plays by keys and touch and saves pictures
zsh godot/publish_web.sh                                              # builds the web version and puts it online (branch gh-pages)
```

Keep to GDScript and the Compatibility renderer, and do not rely on threads: the web version runs in Safari on the iPad.

## iPad app

`godot --headless --path godot --export-debug iPad build/ios/Worldgen.ipa` writes an Xcode project to `godot/build/ios`. The
team in `export_presets.cfg` is a placeholder; choose the real one in Xcode under Signing & Capabilities. The official
Godot 4.8 templates do not link for the simulator (their Godot library is x86_64 only, AccessKit arm64 only), so test on a device.
