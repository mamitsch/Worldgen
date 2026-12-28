extends SceneTree
## Whether rivers, creeks and lakes are there and nobody stands in them: godot --headless --path godot -s tests/waters.gd -- 7 3 2
## Also that worlds from before the creeks keep their ground, and that every ford leads across its river.

var bad := 0


func _init() -> void:
	_go.call_deferred()


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _go() -> void:
	var seeds := OS.get_cmdline_user_args()
	for a: String in seeds if seeds else PackedStringArray(["7"]):
		_world(int(a))
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)


func _world(seed_value: int) -> void:
	var w := World.new(seed_value, 33, World.EDITION)
	w.generate()
	var b := w.brooks
	var grounds := {}
	var ground := func(c: Vector2i) -> Ground:
		if not grounds.has(c):
			grounds[c] = Ground.new(w, c.x, c.y)
			grounds[c].work()
		return grounds[c]
	var at := func(p: Vector2i) -> Array:
		var x := posmod(p.x, w.voxels())
		return [ground.call(Vector2i(x, p.y) / Ground.S), p.y % Ground.S * Ground.S + x % Ground.S]

	# --- the net ---
	var count := [0, 0, 0]
	var up := 0
	for i in range(b.to.size()):
		if b.runs(i):
			count[0] += 1
			up += int(b.level[b.to[i]] > b.level[i] or b.flow[b.to[i]] < b.flow[i] and not b._outlet[b.to[i]])
			for k in range(Brooks.PARTS):
				up += int(b.falls(i)[k + 1] > b.falls(i)[k])
		count[1] += int(b.radius[i] > 0 and b.radius[i] <= Brooks.LAKE_FROM)
		count[2] += int(b.radius[i] > Brooks.LAKE_FROM)
	print("world %d: %d creeks, %d ponds, %d lakes" % [seed_value, count[0], count[1], count[2]])
	check("there are creeks, ponds and lakes", count.min() > 0)
	check("no creek runs uphill or loses water: %d" % up, up == 0)

	# --- the places people live in ---
	var wet := 0
	var houses := 0
	for s: Vector2i in w.starts:
		for st: Layout.Structure in w.layout.of(w.layout.site_in(s.y * w.w + s.x)):
			for p: Vector2i in [st.box.position, st.box.end - Vector2i.ONE, st.box.get_center()]:
				if st.level == 0:
					var col: Array = at.call(p)
					houses += 1
					wet += int(col[0].water[col[1]] in [Ground.POND, Ground.LAKE, Ground.CREEK])
	check("%d of %d corners of houses and fields at the starts are in a creek or a pond" % [wet, houses], wet == 0)
	var stones := Waystones.new(w, DungeonBook.new(w, ground, w.starts[0]).dungeons)
	for s: Vector2i in w.starts:
		var stone := stones.in_tile(s)
		if stone:
			var col: Array = at.call(stone.at)
			if col[0].wet[col[1]]:
				check("the stone of %s is dry" % s, false)

	# --- what kind of water, and the fords ---
	var kinds := {}
	for i in range(b.to.size()):
		if b.runs(i) and i % 40 == 0:
			var g: Ground = ground.call(Vector2i(b.spot[i]) / Ground.S)
			for k in range(Ground.S * Ground.S):
				if g.water[k]:
					kinds[Ground.WATERS[g.water[k]]] = true
				if (g.water[k] != Ground.DRY) != (g.wet[k] == 1 or g.ice[k] == 1) or (g.shallow[k] and not g.wet[k]):
					check("every column knows its water", false)
					break
	check("kinds of water seen: %s" % ", ".join(kinds.keys()), kinds.has("creek"))
	var fords := 0
	var led := 0
	for tile: int in w.segments:
		for s: PackedFloat64Array in w.segments[tile]:
			if fords >= 6 or int(s[1]) * w.w + int(s[0]) != tile:
				continue
			var k := Brooks.ford_at(w, s)
			var from := Vector2i((Vector2(lerpf(s[0], s[2], k), lerpf(s[1], s[3], k)) * World.TILE).round())
			var gap: Variant = b.to_ford(from)
			if gap == null or gap.length() > 120:
				continue
			fords += 1
			var found := false
			for y in range(-20, 21):
				for x in range(-20, 21):
					var col: Array = at.call(from + Vector2i(gap) + Vector2i(x, y))
					found = found or (col[0].water[col[1]] == Ground.RIVER and col[0].shallow[col[1]]) or col[0].ice[col[1]] or col[0].water[col[1]] == Ground.SEA
			led += int(found)
	check("%d of %d fords are where the party is told" % [led, fords], led == fords)

	# --- older worlds ---
	var old := World.new(seed_value, 33, 2)
	old.generate()
	var s: Vector2i = old.starts[0]
	var g := Ground.new(old, s.x * 16 + 7, s.y * 16 + 7)
	g.work()
	check("a world from before has no creeks", old.brooks == null and g._ponds.is_empty() and g.shallow.count(1) == 0)
	var t := Time.get_ticks_usec()
	for k in range(6):
		Ground.new(w, s.x * 16 + k, s.y * 16 + 3).work()
	var t2 := Time.get_ticks_usec()
	for k in range(6):
		Ground.new(old, s.x * 16 + k, s.y * 16 + 3).work()
	print("      %d ms for a chunk, %d ms without creeks" % [(t2 - t) / 6000, (Time.get_ticks_usec() - t2) / 6000])
