extends SceneTree
## How much grows in every kind of land, how much of it is scrub, and what that costs: godot --headless --path godot -s tests/scrub.gd

const CHUNKS := 6                       # of each biome

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var places: Dictionary = Tables.of("ink").places
	check("every bush has its four pictures", (Tables.of("scrub") + Tables.of("flora")).all(func(s: Dictionary) -> bool: return range(4).all(func(k: int) -> bool: return places.has("plant/%s/%d" % [s.picture, k]))))
	check("none of them is of use, or hides", Tables.of("scrub").all(func(s: Dictionary) -> bool: return Gather.use(s) == "" and not Herbs.hides(s)))
	var w := World.new(7, 65)
	w.generate()
	var tiles := {}
	for tile in range(w.w * w.h):
		var k := int(Lattice.point(tile, 0, 0, 3) * w.w * w.h)
		var biome: String = Biomes.KEYS[w.f.biome[k]]
		if Scrub.COVER.has(biome) and tiles.get_or_add(biome, []).size() < CHUNKS and k not in tiles[biome]:
			tiles[biome].append(k)
	print("      %-18s scrub  other plants that show  hidden, of 100 columns; ms for a chunk, before and now; ms for its picture, before and now" % "")
	var slow := 0.0
	for biome: String in Scrub.COVER:
		var n := {"scrub": 0, "shown": 0, "hidden": 0}
		var ms := [0.0, 0.0, 0.0, 0.0]
		var dry := 0
		for tile: int in tiles.get(biome, []):
			var c := Vector2i(tile % w.w, tile / w.w) * 16 + Vector2i(8, 8)
			var grown := []
			Ground.new(w, c.x, c.y).work()                      # what is worked out once
			for on: bool in [false, true]:
				Ranks.on = on
				var began := Time.get_ticks_usec()
				var g := Ground.new(w, c.x, c.y)
				g.work()
				ms[int(on)] += (Time.get_ticks_usec() - began) / 1000.0
				began = Time.get_ticks_usec()
				var ink := InkMesh.new()
				for s: Vector2i in g.plants:
					LandView._plant(ink, g.plants[s], s, s.x, s.y, 1.0)
				ink.mesh()
				ms[2 + int(on)] += (Time.get_ticks_usec() - began) / 1000.0
				grown.append(g)
			for i in range(Ground.S ** 2):
				dry += int(not grown[1].wet[i])
			for p: Dictionary in grown[1].plants.values():
				n["scrub" if p.kind != "water" and p.has("size") else "hidden" if Herbs.hides(p) else "shown"] += 1
		Ranks.on = true
		if tiles.get(biome, []).is_empty():
			print("      %-18s is not in this world" % biome)
			continue
		var many: int = tiles[biome].size()
		print("      %-18s %5.1f  %5.1f  %5.1f;  %5.1f  %5.1f;  %5.2f  %5.2f" % [biome, 100.0 * n.scrub / maxi(1, dry), 100.0 * n.shown / maxi(1, dry), 100.0 * n.hidden / maxi(1, dry), ms[0] / many, ms[1] / many, ms[2] / many, ms[3] / many])
		slow = maxf(slow, ms[3] / many)
		if dry > 2000:
			check("%s: something shows, and it is not a wall of green" % biome, n.scrub + n.shown > 0.01 * dry and n.scrub + n.shown < 0.5 * dry)
	check("the picture of a chunk stays quick (%.1f ms)" % slow, slow < 12)
	print("all well" if bad == 0 else "%d things are WRONG" % bad)
	quit(int(bad > 0))
