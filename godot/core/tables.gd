class_name Tables
extends RefCounted
## The tables carried over from the Python game by ``tools/build_godot.py``.

static var _read := {}


static func of(name: String) -> Variant:
	if not _read.has(name):
		_read[name] = JSON.parse_string(FileAccess.get_file_as_string("res://data/%s.json" % name))
		if name == "fauna":                                  # the dire animals are only in the Godot game
			_read[name].deep.append_array(of("dire").species)
	return _read[name]


static func rocks() -> Dictionary:
	return of("materials").rocks


## Reads everything once, before threads ask for it.
static func warm() -> void:
	for name: String in ["materials", "flora", "scrub", "water_plants", "ink", "peoples", "history", "ores", "houses", "fauna", "creatures", "rpg", "items", "fight", "fate", "town", "veins", "dungeon", "families", "small"]:
		of(name)
