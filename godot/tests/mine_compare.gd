extends "res://tests/fight_compare.gd"
## Searches and digs where the parties of ``mine_reference.py`` did: godot --headless --path godot -s tests/mine_compare.gd -- REFERENCE.json

var _known := {}


func _init() -> void:
	quit(1)
	Ranks.on = false
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var world := World.new(int(ref.seed), int(ref.side))
	world.generate()
	var ground_of := func(c: Vector2i) -> Ground:
		if not _known.has(c):
			_known[c] = Ground.new(world, c.x, c.y)
			_known[c].work()
		return _known[c]
	var spent := 0
	for i in range(ref.rows.size()):
		var r: Dictionary = ref.rows[i]
		var h := Hero.create(r.who[0], r.who[1], r.who[2], {"sex": r.who[3], "seed": int(ref.seed)})
		h.rise_to(int(r.level))
		h.skills.mining = int(r.skill)
		var party := Party.new()
		party.add(h)
		var at := Vector2i(int(r.x), int(r.y))
		world.veins().seams(at, 0, 2, {}, ground_of)                 # the ground is there when the party is
		var from := Time.get_ticks_usec()
		var signs := world.veins().seams(at, Gather.reach(party), 2, {}, ground_of)
		spent += Time.get_ticks_usec() - from
		if not check("place %d signs" % i, signs.map(func(s: Veins.Seam) -> Array: return [s.patch.x, s.patch.y, s.mineral, s.depth, s.volume, s.way.x, s.way.y]), r.signs):
			continue
		if signs:
			at += signs[0].way
		var mined := {}
		for d: Array in r.digs:
			var take := Gather.mine(party, world.veins().seams(at, Gather.reach(party), 0, mined, ground_of), int(ref.seed), int(d[0]))
			for id: String in take.used:
				mined[id] = true
			check("place %d digging" % i, [take.text, take.minutes, take.used.map(func(u: String) -> String: return u)], [d[1].replace("Search (F)", "A search"), d[2], d[3].map(func(u: Array) -> String: return "%d %d %s" % u)])
		check("place %d after it" % i, state(h), r.after)
	print("seed ", ref.seed, ": ", ref.rows.size(), " places, ", spent / 1000 / ref.rows.size(), " ms for a search, ", "all the same" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
