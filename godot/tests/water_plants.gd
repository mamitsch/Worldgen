extends SceneTree
## Where plants grow in and beside the water, and how many: godot --headless --path godot -s tests/water_plants.gd

const CHUNKS := 14                      # looked at for each kind of water

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var kinds := {}
	for s: Dictionary in Tables.of("water_plants"):
		kinds[s.key] = true
	var places: Dictionary = Tables.of("ink").places
	var table: Array = Tables.of("water_plants")
	check("every plant has its four pictures", table.all(func(s: Dictionary) -> bool: return range(4).all(func(k: int) -> bool: return places.has("plant/%s/%d" % [s.picture, k]))))
	check("food shows, healing plants and roots with Qi hide", table.all(func(s: Dictionary) -> bool: return Herbs.hides(s) == (s.gives in Herbs.HIDDEN) and not (s.food and Herbs.hides(s))))
	var w := World.new(7, 65, World.EDITION)
	w.generate()
	var tried := {}
	var seen := {}
	var strange := []
	var spots := {"lake": [], "pond": [], "creek": [], "river": [], "sea": []}
	var b := w.brooks
	for k in range(b.to.size()):
		var i := int(Lattice.point(k, 0, 0, 3) * b.to.size())
		if w.f.temperature[i / b.wide / 4 * w.w + i % b.wide / 4] > 0:
			var kind := "lake" if b.radius[i] > Brooks.LAKE_FROM else "pond" if b.radius[i] else "creek" if b.runs(i) else ""
			if kind and spots[kind].size() < CHUNKS:
				spots[kind].append(Vector2i(b.spot[i]))
	for tile in range(w.w * w.h):
		var k := int(Lattice.point(tile, 0, 0, 3) * w.w * w.h)
		if w.f.temperature[k] > 0:
			var kind := "lake" if w.f.lake[k] >= 0 else "river" if w.segments.has(k) else "sea" if w.f.ocean[k] > 0 else ""
			if kind and spots[kind].size() < CHUNKS * (2 if kind == "lake" else 1):
				var at := Vector2(k % w.w, k / w.w)
				if kind == "river":
					var s: PackedFloat64Array = w.segments[k][0]
					at = Vector2(s[0] + s[2], s[1] + s[3]) / 2
				spots[kind].append(Vector2i(at * World.TILE))
	print("      %-6s  plants on 100 columns of water, on 100 of the bank; of use; ms for a chunk without and with them" % "")
	for kind: String in spots:
		var n := {"water": 0, "bank": 0, "on": 0, "beside": 0, "use": 0}
		var ms := [0.0, 0.0]
		for spot: Vector2i in spots[kind]:
			var c := Vector2i(floori(float(spot.x) / World.CHUNK), spot.y / World.CHUNK)
			if tried.has(c):
				continue
			tried[c] = true
			Ground.new(w, c.x, c.y).work()
			var g: Ground
			for on: bool in [false, true]:
				Ranks.on = on
				var began := Time.get_ticks_usec()
				g = Ground.new(w, c.x, c.y)
				g.work()
				ms[int(on)] += (Time.get_ticks_usec() - began) / 1000.0
			for i in range(Ground.S ** 2):
				var at := Vector2i(i % Ground.S, i / Ground.S)
				var p: Variant = g.plants.get(at)
				var near := false
				for d: Vector2i in [Vector2i(2, 0), Vector2i(-2, 0), Vector2i(0, 2), Vector2i(0, -2)]:
					var o := at + d
					near = near or o.x >= 0 and o.y >= 0 and o.x < Ground.S and o.y < Ground.S and g.wet[o.y * Ground.S + o.x] == 1 and g.water[o.y * Ground.S + o.x] != Ground.SEA
				n.water += g.wet[i]
				n.bank += int(near and not g.wet[i])
				if p == null:
					continue
				if p.kind != "water":
					if g.wet[i]:
						strange.append(["on water", p.key])
					continue
				seen[p.key] = seen.get(p.key, 0) + 1
				n["on" if g.wet[i] else "beside"] += 1
				n.use += int(Gather.use(p) != "")
				var t: float = w.f.temperature[g.tiles[i]]
				if g.wet[i] == int(p.where == "bank") or t < p.temp[0] or t > p.temp[1] or g.water[i] == Ground.SEA or g.ice[i] or (g.wet[i] and not p.waters.has(Ground.WATERS[g.water[i]])) or (g.water[i] == Ground.RIVER and g.shallow[i]):
					strange.append([p.key, Ground.WATERS[g.water[i]], t])
				if g.wet[i] and Gather.use(p) and g.bars(i):
					var reached := false
					for dy in range(-2, 3):
						for dx in range(-2, 3):
							var o := at + Vector2i(dx, dy)
							reached = reached or o.x < 0 or o.y < 0 or o.x >= Ground.S or o.y >= Ground.S or not g.bars(o.y * Ground.S + o.x)
					if not reached:
						strange.append([p.key, "out of reach"])
		var share: float = 100.0 * n.on / maxi(1, n.water)
		print("      %-6s  %5.1f  %5.1f;  %d;  %5.1f  %5.1f" % [kind, share, 100.0 * n.beside / maxi(1, n.bank), n.use, ms[0] / spots[kind].size(), ms[1] / spots[kind].size()])
		if kind != "sea":
			check("%s: something grows there, and the water shows" % kind, n.on > 0 and n.beside > 0 and share < 30)
	print("      ", seen)
	check("each stands where it belongs, and what is of use within reach %s" % [strange.slice(0, 6)], strange.is_empty())
	check("there is variety: %d of %d kinds seen" % [seen.size(), kinds.size()], seen.size() >= 14)
	print("all well" if bad == 0 else "%d things are WRONG" % bad)
	quit(int(bad > 0))
