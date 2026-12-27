extends SceneTree
## Compares who lives where, and what becomes of them, with the Python game: godot --headless --path godot -s tests/life_compare.gd -- REFERENCE.json
## The reference comes from ``life_reference.py``. What lives in caves is left out.

var bad := 0
var world: World
var grounds := {}


func ground(c: Vector2i) -> Ground:
	if not grounds.has(c):
		grounds[c] = Ground.new(world, c.x, c.y)
		grounds[c].work()
	return grounds[c]


func check(what: String, wrong: Array, all: int, ms: float) -> void:
	bad += int(wrong.size() > 0)
	print("  ", "WRONG " if wrong else "ok   ", what, "  ", all, ", %.1f ms" % ms, "" if wrong.is_empty() else ", %d differ: %s" % [wrong.size(), str(wrong.slice(0, 4)).left(500)])


func _init() -> void:
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	world = World.new(int(ref.seed), int(ref.side))
	world.generate()
	var fauna := Fauna.new(world, Vector2i(int(ref.start[0]), int(ref.start[1])), ground)
	print("seed ", ref.seed, ", haven ", [fauna.haven.x, fauna.haven.y, fauna.haven.radius], " ", ref.haven)
	for c: Dictionary in ref.cells:
		var cell := Vector2i(int(c.cell[0]), int(c.cell[1]))
		for y in range(4):
			for x in range(4):
				ground(cell * 4 + Vector2i(x, y))
		var t := Time.get_ticks_usec()
		var mine := {}
		for f in fauna.populate(cell):
			mine[str([f.species.key, f.level, f.x, f.y, f.z, f.group])] = true
		t = Time.get_ticks_usec() - t
		var wrong := []
		for f: Array in c.folk:
			var key := str([f[0], int(f[1]), int(f[2]), int(f[3]), int(f[4]), f[5]])
			if not mine.erase(key):
				wrong.append("missing " + key)
		wrong += mine.keys().map(func(k: String) -> String: return "too much " + k)
		if absf(fauna.level_at(cell.x * 192 + 60, cell.y * 192 + 100, cell) - c.danger) > 1e-9:
			wrong.append("danger")
		check("cell %s" % cell, wrong, c.folk.size(), t / 1000.0)
	print("all the same" if bad == 0 else "%d lists WRONG" % bad)
	quit(1 if bad else 0)
