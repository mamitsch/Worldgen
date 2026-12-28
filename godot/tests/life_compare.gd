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
	Ranks.on = false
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
	for c: Dictionary in ref.life:
		_live(c, int(ref.ticks), fauna)
	print("all the same" if bad == 0 else "%d lists WRONG" % bad)
	quit(1 if bad else 0)


## Lets the creatures of two cells live while somebody walks by, and compares where they are now and then.
func _live(ref: Dictionary, ticks: int, fauna: Fauna) -> void:
	var life := Life.new(world, fauna, ground)
	var cell := Vector2i(int(ref.cell[0]), int(ref.cell[1]))
	var east := Vector2i((cell.x + 1) % (world.voxels() / World.CELL), cell.y)
	for c: Vector2i in [cell, east]:
		for y in range(4):
			for x in range(4):
				ground(c * 4 + Vector2i(x, y))
		var from := Time.get_ticks_usec()
		life.wake(c)
		print("      wakes in %.1f ms" % ((Time.get_ticks_usec() - from) / 1000.0))
	var wrong := []
	var k := 0
	var spent := 0
	for t in range(ticks):
		life.party = Vector2i(int(ref.start[0]) + t, int(ref.start[1]) + (t / 7) % 5)
		life.party_there = true
		life.night = t % 200 >= 120
		var from := Time.get_ticks_usec()
		life.step()
		spent += Time.get_ticks_usec() - from
		if t % 20 == 19 or t < 3:
			var seen: Array = ref.seen[k]
			k += 1
			if seen.size() != life.beings.size():
				wrong.append("minute %d: %d instead of %d" % [t, life.beings.size(), seen.size()])
				break
			for i in range(seen.size()):
				var b := life.beings[i]
				var mine := [b.species.key, b.x, b.y, Life.MOODS[b.mood], b.trail > life.time, life.attacks(b)]
				var theirs := [seen[i][0], int(seen[i][1]), int(seen[i][2]), seen[i][3], seen[i][4], seen[i][5]]
				if mine != theirs or absf(b.hunger - seen[i][6]) > 0.0006:
					wrong.append("minute %d: %s for %s" % [t, mine, theirs])
			if wrong:
				break
	check("life in %s, %d minutes" % [cell, ticks], wrong, life.beings.size(), spent / 1000.0 / ticks)
