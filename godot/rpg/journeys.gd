class_name Journeys
extends RefCounted
## All journeys that are kept, side by side: every party has files of its own, and none replaces another. ``MenuView`` lists them.
##
## A journey has up to two files in ``HOME``: ``stone``, written at array stones only, to which a fallen party goes back, and ``here``, where the
## party is right now, to go on from after leaving the game; that one is gone when it falls. The first line of a file is its head, what the
## menu tells about it; the second holds the journey. So the menu need not read all of it.

const HOME := "user://journeys"
const RULES := 3                     # raised when older saves cannot be opened any more
const BEFORE := ["user://journey.json", "user://pause.json"]      # where the only journey was kept before there could be more


static func stone(id: String) -> String:
	return "%s/%s.json" % [HOME, id]


static func here(id: String) -> String:
	return "%s/%s_here.json" % [HOME, id]


## A name for one more journey. Nothing is written yet.
static func fresh() -> String:
	return str(_ids().reduce(func(most: int, id: String) -> int: return maxi(most, int(id)), 0) + 1)


static func _ids() -> Array:
	var out := {}
	for f in DirAccess.get_files_at(HOME) if DirAccess.dir_exists_absolute(HOME) else PackedStringArray():
		var id := f.trim_suffix(".json").trim_suffix("_here")
		if f.ends_with(".json") and id.is_valid_int():
			out[id] = true
	return out.keys()


## The heads of all journeys, the one that was played last first. ``id`` names it, ``fallen_back``: it goes on at its array stone,
## ``old``: this version cannot open it, ``broken``: nobody can.
static func all() -> Array:
	var out := _ids().map(head)
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.played > b.played if a.played != b.played else int(a.id) > int(b.id))
	return out


static func head(id: String) -> Dictionary:
	for path: String in [here(id), stone(id)]:
		var file := FileAccess.open(path, FileAccess.READ)
		var h: Variant = JSON.parse_string(file.get_line()) if file and file.get_length() else null
		if h is Dictionary and h.has("played"):
			return h.merged({"id": id, "fallen_back": path == stone(id), "old": int(h.get("rules", 1)) < RULES})
	return {"id": id, "played": 0.0, "broken": true}


static func write(path: String, head_: Dictionary, journey: Dictionary) -> bool:
	DirAccess.make_dir_recursive_absolute(HOME)
	var file := FileAccess.open(path, FileAccess.WRITE)
	return file != null and file.store_string(JSON.stringify(head_) + "\n" + JSON.stringify(journey))


## What a journey goes on with: the place where it was left, else the last save at an array stone. Empty if it cannot be opened.
static func read(id: String) -> Dictionary:
	var left := read_file(here(id))
	return left if left else read_file(stone(id))


static func read_file(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var d := _journey(FileAccess.get_file_as_string(path).get_slice("\n", 1))
	if d.is_empty() or int(d.get("rules", 1)) < RULES:
		return {}
	d.seed = int(d.seed)
	d.side = clampi(int(d.side), 17, 129)
	return d


static func _journey(text: String) -> Dictionary:
	var d: Variant = JSON.parse_string(text) if text else null
	return d if d is Dictionary and d.has_all(["seed", "side", "x", "y"]) else {}


static func drop_here(id: String) -> void:
	if FileAccess.file_exists(here(id)):
		DirAccess.remove_absolute(here(id))


static func remove(id: String) -> void:
	drop_here(id)
	if FileAccess.file_exists(stone(id)):
		DirAccess.remove_absolute(stone(id))


## The journey from before there could be more than one takes its place among them.
static func adopt() -> void:
	var id := fresh()
	for i in range(2):
		if not FileAccess.file_exists(BEFORE[i]):
			continue
		var d := _journey(FileAccess.get_file_as_string(BEFORE[i]))
		if d and write(stone(id) if i == 0 else here(id), _head_of(d, FileAccess.get_modified_time(BEFORE[i])), d):
			DirAccess.remove_absolute(BEFORE[i])


static func _head_of(d: Dictionary, played: float) -> Dictionary:
	var rules := int(d.get("rules", 1))
	var rows: Array = d.get("party", [])
	return {"rules": rules, "played": played, "names": rows.map(func(r: Dictionary) -> String: return str(r.get("name", ""))),
		"looks": Party.from_list(rows).members.map(func(h: Hero) -> String: return h.look()) if rules >= RULES else [],
		"level": rows.reduce(func(sum: float, r: Dictionary) -> float: return sum + float(r.get("level", 1)), 0.0) / maxi(1, rows.size()), "place": "", "minutes": d.get("minutes", 480),
		"world": d.seed, "side": d.side, "story": Story.TITLE if d.has("story") else ""}
