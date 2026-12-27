extends SceneTree
## The natural caves, what lives there, and the dire animals: godot --headless --path godot -s tests/caves.gd -- [SEED ...]

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	quit(1)
	Tables.warm()
	_beasts()
	var seeds := OS.get_cmdline_user_args()
	for text: String in seeds if seeds else PackedStringArray(["1", "7"]):
		_world(int(text))
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


func _beasts() -> void:
	for s: Dictionary in Tables.of("dire").species:
		var kin := Dungeon.species(s.looks)
		var t := Monster.template_of(s, int(s.level), "")
		var k := Monster.template_of(kin, int(s.level), "")
		check("%s, level %d %s, %s eyes, %s hp against %s of its kin at that level: %s" % [s.name, s.level, s.size, s.sight, Rules.mean(t.hp), Rules.mean(k.hp), t.art],
			Rules.mean(t.hp) > Rules.mean(k.hp) and Rules.mean(t.attacks[0].dice) * t.attacks[0].attacks > Rules.mean(k.attacks[0].dice) * k.attacks[0].attacks / float(t.actions) * k.actions)
		check("  its family is that of its kin", Knowing.family_of(s.key).key == Knowing.family_of(s.looks).key)


func _world(seed_: int) -> void:
	var w := World.new(seed_, 65, 2)
	w.generate()
	var t0 := Time.get_ticks_usec()
	var mouths := []
	var land := 0
	for y in range(w.h):
		for x in range(w.w):
			land += int(not w.f.ocean[y * w.w + x])
			var m: Variant = w.caves().mouth(x, y)
			if m != null:
				mouths.append(m)
	print("seed %d: %d mouths on %d tiles of land, %.2f ms a tile" % [seed_, mouths.size(), land, (Time.get_ticks_usec() - t0) / 1000.0 / (w.w * w.h)])
	check("there are caves", mouths.size() > 10)
	var ones := Records.ordered(mouths, func(m: Vector2i) -> int: return Lattice.mix([m.x, m.y]) % 1000).slice(0, 12)
	var kinds := {}
	var levels := []
	for m: Vector2i in ones:
		var grounds := {}
		var at := func(c: Vector2i) -> Ground:
			var k := Vector2i(posmod(c.x, w.w * 16), c.y)
			if not grounds.has(k):
				grounds[k] = Below.new(w, k.x, k.y)
				grounds[k].work()
			return grounds[k]
		var above := Ground.new(w, m.x / 48, m.y / 48)
		above.work()
		check("the mouth %s is on dry land" % m, not above.wet[m.y % 48 * 48 + m.x % 48])
		var life := CaveLife.new(w, null, at)
		life.party = m
		life.party_level = 6
		life.party_there = true
		check("  and open below", life.is_open(m))
		var t := Time.get_ticks_usec()
		for _k in range(12):
			life.tend(m, func(_c: Vector2i) -> bool: return true)
		var tending := (Time.get_ticks_usec() - t) / 1000.0
		life._spread()
		var reached := {m: true}
		var row := [m]
		while row:
			var p: Vector2i = row.pop_back()
			for d in range(1, 9):
				var q := p + Vector2i(Life.DX[d], Life.DY[d])
				if not reached.has(q) and Vector2(q - m).length() < 70 and life.is_open(q):
					reached[q] = true
					row.append(q)
		var here := life.beings.filter(func(b: Life.Being) -> bool: return reached.has(Vector2i(b.x, b.y))).size()
		for b in life.beings:
			kinds[b.species.name] = kinds.get(b.species.name, 0) + 1
			levels.append(b.level - w.f.wild_level[m.y / 768 * w.w + m.x / 768])
		t = Time.get_ticks_usec()
		var came := 0
		for _k in range(60):
			life.begin()
			life.work()
		for b in life.beings:
			came += int(b.mood == Life.CHASE)
			if not life.is_open(Vector2i(b.x, b.y)):
				check("nobody stands in the rock", false)
		print("      level %.0f, %d columns reached, %d creatures, %d of them within reach, %d on the hunt; 12 tends %.0f ms, a minute %.1f ms" % [w.f.wild_level[m.y / 768 * w.w + m.x / 768], reached.size(), life.beings.size(), here, came, tending, (Time.get_ticks_usec() - t) / 60000.0])
		check("  the cave leads somewhere", reached.size() > 500)
	print("      ", kinds)
	levels.sort()
	if levels:
		print("      levels above the land: %s to %s, middle %s" % [levels[0], levels[-1], levels[levels.size() / 2]])
