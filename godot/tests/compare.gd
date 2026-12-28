extends SceneTree
## Compares worlds with those of the Python game: godot --headless --path godot -s tests/compare.gd -- REFERENCE.json
## The reference comes from ``reference.py``. Numbers may differ in the last digits, everything else must be the same.

var bad := 0


func check(what: String, ok: bool, more: String = "") -> void:
	if not ok:
		bad += 1
	print("  ", "ok   " if ok else "WRONG ", what, "  ", more)


func _init() -> void:
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	Ranks.on = false
	print("seed ", ref.seed, ", ", ref.side, " tiles")
	check("mix", str(Lattice.mix([int(ref.seed), "a", -3])) == str(_signed(ref.mix)))
	check("fbm", absf(Lattice.fbm(1.3, -2.7, 0.4, Lattice.octave_seeds(99, 4)) - ref.fbm) < 1e-15)
	var r := Lattice.rng([int(ref.seed), "test"])
	var draws := [r.random(), r.randint(1, 6), r.choice(range(100)), r.sample(range(40), 3), r.sample(range(9), 4), r.weighted([1, 2, 3], [5, 1, 1]), r.uniform(2, 3)]
	check("draws", _same(draws, ref.draws), str(draws))
	var world := World.new(int(ref.seed), int(ref.side))
	world.generate()
	print("  ms: ", world.timings)
	for key: String in ref.fields:
		var a: Variant = world.f[key]
		var b: Array = ref.fields[key]
		var worst := 0.0
		var off := 0
		for i in range(b.size()):
			var d := absf(a[i] - b[i])
			worst = maxf(worst, d)
			off += 1 if d > 1e-6 else 0
		check(key, off == 0, "largest difference %s, tiles off: %d of %d" % [String.num_scientific(worst), off, b.size()])
	var name_of := func(d: Dictionary) -> String: return d.name
	for pair: Array in [["rivers", world.rivers], ["lakes", world.lakes], ["regions", world.regions], ["volcanoes", world.volcanoes], ["ley", world.ley_nodes]]:
		check("names of " + pair[0], Array(pair[1].map(name_of)) == ref.names[pair[0]], "%d" % pair[1].size())
	check("provinces", _same(world.provinces.map(func(p: Dictionary) -> Array: return [p.sedimentary, p.extrusive, p.metamorphic, p.intrusive]), ref.provinces))
	var count := {"surface": 0, "top": 0, "wet": 0, "ice": 0}
	var all := 0
	var plants := 0
	var plants_same := 0
	var strange := {}
	var time := Time.get_ticks_usec()
	for c: Dictionary in ref.chunks:
		var g := Ground.new(world, int(c.cx), int(c.cy))
		g.work()
		for x in range(48):
			for y in range(48):
				var i := y * 48 + x
				var j := x * 48 + y
				all += 1
				count.surface += int(g.surface[i] == int(c.surface[j]))
				count.wet += int(g.wet[i] == int(c.wet[j]))
				count.ice += int(g.ice[i] == int(c.ice[j]))
				if g.top[i] == c.top[j]:
					count.top += 1
				else:
					var key := "%s for %s" % [g.top[i], c.top[j]]
					strange[key] = strange.get(key, 0) + 1
		for p: Array in c.plants:
			plants += 1
			var mine: Variant = g.plants.get(Vector2i(int(p[0]), int(p[1])))
			plants_same += int(mine != null and mine.key == p[2])
	print("  %d chunks, %d ms each" % [ref.chunks.size(), (Time.get_ticks_usec() - time) / 1000 / maxi(1, ref.chunks.size())])
	for key: String in ["surface", "wet", "ice"]:
		check("chunk " + key, count[key] == all, "%d of %d columns" % [count[key], all])
	print("  ground material the same in %d of %d columns; others: %s" % [count.top, all, strange])
	print("  plants the same: %d of %d" % [plants_same, plants])
	print("all the same" if bad == 0 else "%d checks WRONG" % bad)
	quit(1 if bad else 0)


func _signed(word: String) -> int:
	var v := 0
	for ch in word:
		v = v * 10 + int(ch)
	return v


func _same(a: Variant, b: Variant) -> bool:
	if a is Array:
		if a.size() != b.size():
			return false
		for i in range(a.size()):
			if not _same(a[i], b[i]):
				return false
		return true
	return a == b if a is String else absf(a - b) < 1e-12
