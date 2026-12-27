extends "res://tests/fight_compare.gd"
## Digs the dungeons of ``dungeon_reference.py`` again: godot --headless --path godot -s tests/dungeon_compare.gd -- REFERENCE.json

var _known := {}


static func _pack(p: Dungeon.Pack) -> Array:
	return [p.id, p.room, p.kind, p.groups, p.name, p.variant, p.gifts, p.lieutenants, p.might, p.describe()]


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var world := World.new(int(ref.seed), int(ref.side))
	world.generate()
	var all := Dungeons.new(world, func(c: Vector2i) -> Ground:
		if not _known.has(c):
			_known[c] = Ground.new(world, c.x, c.y)
			_known[c].work()
		return _known[c])
	check("places", all.sites.map(func(s: Records.Site) -> int: return s.id), ref.places.map(func(p: Array) -> int: return int(p[0])))
	var from := Time.get_ticks_usec()
	for i in range(all.sites.size()):
		var s: Records.Site = all.sites[i]
		check("place %d" % s.id, [s.id, all.theme(s), all.floors(s), all.zone_level(s), all._middle[s.id].x, all._middle[s.id].y, all.trials().get(s.id, {})], ref.places[i])
	var spent := Time.get_ticks_usec() - from
	var count := 0
	from = Time.get_ticks_usec()
	for r: Dictionary in ref.rows:
		var s := world.sites[int(r.id)]
		var d := all.build(s)
		var e := all.entrance_of(s)
		check("dungeon %d" % s.id, [d.name, d.danger, [e.x, e.y], d.depth()], [r.name, r.danger, r.entrance, r.floors.size()])
		for k in range(mini(d.depth(), r.floors.size())):
			var f := d.floors[k]
			count += 1
			var mine := {"text": f.text(), "grid": range(f.size).map(func(y: int) -> String: return f.grid.slice(y * f.size, (y + 1) * f.size).get_string_from_ascii()), "tier": f.tier,
				"rooms": f.rooms.map(func(q: Dungeon.Room) -> Array: return [q.kind, q.center().x, q.center().y, q.doors.map(func(t: Vector2i) -> Array: return [t.x, t.y])]), "boss": f.boss,
				"gate": null if f.gate == null else [f.gate.x, f.gate.y], "traps": f.traps.keys().map(func(t: Vector2i) -> Array: return [t.x, t.y, f.traps[t].kind, f.traps[t].difficulty]),
				"chests": f.chests.keys().map(func(t: Vector2i) -> Array:
					var c: Dungeon.Chest = f.chests[t]
					return [t.x, t.y, c.id, c.level, c.rich, c.trap, c.locked, c.difficulty]),
				"fountains": f.fountains.keys().map(func(t: Vector2i) -> Array: return [t.x, t.y, f.fountains[t].id, f.fountains[t].kind, f.fountains[t].sips]),
				"packs": f.packs.values().map(_pack), "wandering": f.wandering.map(_pack), "smothers": d.smothers(k + 1), "level": d.recommended_text(k + 1)}
			for key: String in mine:
				if not check("dungeon %d floor %d %s" % [s.id, k + 1, key], mine[key], r.floors[k][key]):
					break
	print("seed ", ref.seed, ": ", all.sites.size(), " places in ", spent / 1000, " ms, ", count, " floors, ", (Time.get_ticks_usec() - from) / 1000 / maxi(1, count), " ms each, ", "all the same" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
