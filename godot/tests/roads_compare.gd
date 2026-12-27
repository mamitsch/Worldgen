extends SceneTree
## Array stones and journeys as in ``roads_reference.py``: godot --headless --path godot -s tests/roads_compare.gd -- REFERENCE.json

var bad := 0
var seen := 0


func same(what: String, got: Variant, want: Variant) -> void:
	seen += 1
	if JSON.stringify(got) == JSON.stringify(want):
		return
	bad += 1
	if bad < 12:
		print(what, "\n   is     ", str(got).left(400), "\n   should ", str(want).left(400))


func pair(v: Vector2i) -> Array:
	return [v.x, v.y]


func _init() -> void:
	quit(1)
	Tables.warm()
	var r: Dictionary = Rules.whole(JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0])))
	var world := World.new(r.seed, r.side, 0)
	world.generate()
	var land := LandView.new()
	land.enter(world, Vector2i.ZERO)
	var stones := Waystones.new(world, DungeonBook.new(world, land.ground_of, Vector2i.ZERO).dungeons)
	var have := []
	for y in range(world.h):
		for x in range(world.w):
			if stones.has_stone(Vector2i(x, y)):
				have.append([x, y])
	same("tiles with a stone", have, r.have)
	for row: Array in r.raised:
		var s := stones.in_tile(Vector2i(row[0][0], row[0][1]))
		same("stone in %s" % [row[0]], [s.id, s.name, pair(s.at)] if s else null, row[1])
	for id: String in r.touched:
		stones.touch(stones.by_id(id), 600)
	for row: Array in r.told:
		same("told at %s" % row[0], stones.destinations(stones.by_id(row[0])).map(func(d: Array) -> Array: return [d[0].id, d[1], d[2]]), row[1])
	for row: Array in r.ways:
		var j := Journey.plan(world, Vector2i(row[0][0], row[0][1]), Vector2i(row[1][0], row[1][1]), row[2])
		if row.size() == 5:
			same("no way %s" % [row], j == null, true)
		elif j == null:
			same("way %s" % [row.slice(0, 4)], Journey.why, row[4])
		else:
			same("nights %s" % [row.slice(0, 4)], [snappedf(j.hours(), 0.001), j.nights(row[3])], [snappedf(row[4], 0.001), row[5]])
			same("path %s" % [row.slice(0, 4)], j.path.map(pair), row[6])
	print("%d compared, %s" % [seen, "all the same" if bad == 0 else "%d differ" % bad])
	quit(int(bad > 0))
