extends SceneTree
## Whether every river can be crossed, and nothing the game points to lies out of reach: godot --headless --path godot -s tests/bridges.gd -- 33 7 3 2
## First the side of the world in tiles, then the seeds. With "old" instead of a side it looks at a world of edition 4.

var bad := 0
var w: World
var grounds := {}
var stopped: Vector2i                    # where the last walk came to its goal


func _init() -> void:
	_go.call_deferred()


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _go() -> void:
	var args := OS.get_cmdline_user_args()
	var old := args.size() > 0 and args[0] == "old"
	var side := int(args[0]) if args and not old else 33
	for a: String in args.slice(1) if args.size() > 1 else PackedStringArray(["7", "3"]):
		_world(int(a), side, 4 if old else World.EDITION)
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)


func ground(c: Vector2i) -> Ground:
	if not grounds.has(c):
		if grounds.size() > 90:
			grounds.clear()
		grounds[c] = Ground.new(w, c.x, c.y)
		grounds[c].work()
	return grounds[c]


func col(p: Vector2i) -> Array:
	var x := posmod(p.x, w.voxels())
	return [ground(Vector2i(x, p.y) / Ground.S), p.y % Ground.S * Ground.S + x % Ground.S]


func stands(p: Vector2i) -> bool:
	if p.y < 0 or p.y >= w.h * World.TILE:
		return false
	var c := col(p)
	return not c[0].bars(c[1]) and not Layout.solid(w.layout.at(p.x, p.y))


func _world(seed_value: int, side: int, edition: int) -> void:
	w = World.new(seed_value, side, edition)
	w.generate()
	grounds.clear()
	print("world %d, %d tiles wide, edition %d" % [seed_value, side, edition])
	var began := Time.get_ticks_usec()
	var bridges := w.bridges.all()
	var wanted := 0
	var spent := (Time.get_ticks_usec() - began) / 1000.0
	var longs := []
	var paths := []
	var short := []
	for s in w.sites:
		wanted += int(s.stands() and s.rank in Bridges.RANKED and w.segments.has(s.y * w.w + s.x))
	for b: Bridges.Bridge in bridges:
		longs.append(b.box.size[b.along])
		if b.path.size() > 1 and w.layout.at(int(b.path[0].x), int(b.path[0].y)) == null and _off(b) > 8:
			short.append(b.site.name)
		paths.append(int(b.path[0].distance_to(b.path[-1])))
	longs.sort()
	paths.sort()
	print("      %d bridges for %d places by a river, in %d ms; long: %s; paths: %s" % [bridges.size(), wanted, spent, longs, paths])
	check("the paths to them start at the place: %s" % [short], short.size() <= bridges.size() / 8)
	check("most places by a river have a bridge", bridges.size() >= wanted * 0.8)
	var faults := []
	var walls := 0
	for b: Bridges.Bridge in bridges:
		if not _leads(b.near, b.far):
			faults.append([b.site.name, b.near, b.far])
		if not _parted(b):
			walls += 1
		for k in range(b.path.size()):
			if k and not stands(Vector2i(b.path[k].round())) and w.layout.at(int(b.path[k].x), int(b.path[k].y)) == null:
				faults.append(["path", b.site.name, Vector2i(b.path[k])])
				break
	check("all bridges lead from bank to bank: %s" % [faults], faults.is_empty())
	print("      at %d of them the banks are joined close by without the bridge too" % walls)

	var lazy := []
	for b: Bridges.Bridge in bridges.slice(0, 4):
		if not _beasts(b):
			lazy.append(b.site.name)
	check("beasts find the way over them: %s" % [lazy], lazy.is_empty())

	# --- the stretches of the rivers ---
	var cross := Crossings.new(w)
	var seen := {}
	began = Time.get_ticks_usec()
	var tally := {"ford": 0, "no land": 0, "ms": 0.0, "wrong": []}
	for tile: int in w.segments:
		for s: PackedFloat64Array in w.segments[tile]:
			if seen.has(Array(s)):
				continue
			seen[Array(s)] = true
			var from := Time.get_ticks_usec()
			var t := Brooks.ford_at(w, s)
			tally.ms += (Time.get_ticks_usec() - from) / 1000.0
			if t < 0 or edition < Brooks.ON_LAND and not Brooks.ford_works(w, s, t):
				var on_land := 0
				for k in range(40):
					var p := Vector2i(Brooks.lies(w, Vector2(lerpf(s[0], s[2], k / 39.0), lerpf(s[1], s[3], k / 39.0)) * World.TILE))
					var c := Vector2i(floori(float(p.x) / Ground.S), p.y / Ground.S)
					on_land += int(p.y >= 0 and c.y < w.h * 16 and Ground.new(w, c.x, c.y).water_at(p.x, p.y)[0] == Ground.RIVER)
				if on_land > 8 and edition >= Brooks.ON_LAND:
					tally.wrong.append(["no ford", Array(s), on_land])
				tally["no land"] += 1
				continue
			var ends := Brooks.banks(w, s, t)
			if _leads(Vector2i(ends[0].round()), Vector2i(ends[1].round())):
				tally.ford += 1
			else:
				tally.wrong.append(["does not lead", Vector2i(ends[0]), t])
	print("      %d stretches, %d ms: %s" % [seen.size(), (Time.get_ticks_usec() - began) / 1000, tally])
	check("every stretch of river on land can be crossed", tally.wrong.is_empty())

	# --- the land out of reach ---
	var d := Danger.new(w)
	var gates := Danger.gateways(w)
	var stones := Waystones.new(w, DungeonBook.new(w, ground, w.starts[0]).dungeons)
	var out := []
	for s in w.sites:
		if Danger.has_inn(s) and d.dry[s.y * w.w + s.x] and not d.reach[s.y * w.w + s.x]:
			out.append(s.name)
	for at: Vector2i in w.starts:
		if not d.reach[at.y * w.w + at.x]:
			out.append(["start", at])
	for h: Vector3i in w.hearts:
		if not d.reach[h.y * w.w + h.x]:
			out.append(["heart", h])
	# from the first start by the stones that are told of and on foot
	var part := d.landmass(PackedInt32Array([w.starts[0].y * w.w + w.starts[0].x]))
	var ports := w.sites.filter(func(s: Records.Site) -> bool: return s in gates or s.stands() and s.rank == "city")
	var more := true
	while more:
		more = false
		for s: Records.Site in ports:
			var here := stones.of(s) if part[s.y * w.w + s.x] else null
			for o: Waystones.Stone in stones.told(here) if here else []:
				if not part[o.tile.y * w.w + o.tile.x]:
					part = d.landmass(PackedInt32Array(range(part.size()).filter(func(i: int) -> bool: return part[i]) + [o.tile.y * w.w + o.tile.x]))
					more = true
	var cut := range(part.size()).filter(func(i: int) -> bool: return d.reach[i] and not part[i]).size()
	print("      %d landmasses with an inn and no city: %s" % [gates.size(), gates.map(func(s: Records.Site) -> String: return "%s (%s)" % [s.name, s.rank])])
	if edition >= Danger.JOINED:
		check("inns, starts and hearts of danger all lie on land in reach: %s" % [out], out.is_empty())
		check("the stones and one's feet lead to all of that land, %d tiles are cut off" % cut, cut == 0)

	# --- the way to the other bank ---
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var keys := seen.keys()
	var ways := [0, 0]
	var slow := 0
	var far := []
	var lost := []
	for _k in range(20):
		var s := PackedFloat64Array(keys[rng.randi() % keys.size()])
		var ends := Brooks.banks(w, s, rng.randf_range(0.1, 0.9))
		if not stands(Vector2i(ends[0])) or not stands(Vector2i(ends[1])):
			continue
		if _leads(Vector2i(ends[0]), Vector2i(ends[1])):          # around the spring, or where a creek runs into it
			continue
		began = Time.get_ticks_usec()
		var way := cross.way(Vector2i(ends[0]), Vector2i(ends[1]))
		slow = maxi(slow, (Time.get_ticks_usec() - began) / 1000)
		ways[0] += 1
		if way.is_empty():
			lost.append([Vector2i(ends[0]), Vector2i(ends[1])])
			continue
		far.append(way.steps)
		var at := Vector2i(ends[0])
		var broken := false
		for p: Vector3i in way.places:
			if not _leads(at, Vector2i(p.x, p.y), p.z, 60):
				broken = true
			at = stopped
		ways[1] += int(not broken)
		if broken:
			lost.append([Vector2i(ends[0]), Vector2i(ends[1]), "breaks"])
	far.sort()
	print("      the crossing is %s steps away; the slowest search took %d ms" % [far, slow])
	# a strip between a river and the sea may be too narrow for the net
	check("%d of %d ways to the other bank can be walked: %s" % [ways[1], ways[0], lost], ways[0] - ways[1] <= 1 + ways[0] / 8)


## Columns between the place and where the path to its bridge starts.
func _off(b: Bridges.Bridge) -> float:
	var home := Rect2(b.site.rx, b.site.ry, maxi(1, b.site.extent), maxi(1, b.site.extent))
	return Bridges._gap(Rect2i(home.position * World.CHUNK, home.size * World.CHUNK), b.path[0])


## Whether one can walk between two columns within ``r`` columns around them.
func _leads(a: Vector2i, z: Vector2i, slack: int = 0, r: int = 24) -> bool:
	var box := Rect2i(a, Vector2i.ZERO).expand(z).grow(r)
	var seen := {a: true}
	var todo: Array[Vector2i] = [a]
	var k := 0
	while k < todo.size():
		var p := todo[k]
		k += 1
		if maxi(absi(p.x - z.x), absi(p.y - z.y)) <= slack:
			stopped = p
			return true
		for d in Crossings.AROUND:
			var n := p + d
			if box.has_point(n) and not seen.has(n) and stands(n):
				seen[n] = true
				todo.append(n)
	return false


## Whether a beast finds a way from one end of a bridge to the other that keeps to the deck.
func _beasts(b: Bridges.Bridge) -> bool:
	var life := Life.new(w, Fauna.new(w, b.near, ground), ground)
	var cell := (b.box.position - Vector2i.ONE * 8) / World.CELL
	var last := (b.box.end + Vector2i.ONE * 8) / World.CELL
	for y in range(cell.y, last.y + 1):
		for x in range(cell.x, last.x + 1):
			for k in range(16):
				ground(Vector2i(x, y) * 4 + Vector2i(k % 4, k / 4))
			life.wake(Vector2i(x, y))
	var by := Vector2i(life._ox, life._oy)
	var way := life._way(Life.LAND, b.near - by, b.far - by, {})
	var wet := way.filter(func(p: Vector2i) -> bool: return Ground.DRY != col(p + by)[0].water[col(p + by)[1]])
	return not way.is_empty() and way.size() < 2 * b.box.size[b.along] and not wet.is_empty() and wet.all(func(p: Vector2i) -> bool: return b.box.has_point(p + by))


## Whether the river parts the banks around a bridge, were it not there.
func _parted(b: Bridges.Bridge) -> bool:
	var kept := {}
	for y in range(b.box.position.y, b.box.end.y):
		for x in range(b.box.position.x, b.box.end.x):
			var c := col(Vector2i(x, y))
			if not kept.has(c[0]):
				kept[c[0]] = c[0].over
				c[0].over = PackedByteArray()
				c[0].over.resize(Ground.S * Ground.S)
	var out := not _leads(b.near, b.far, 0, 12)
	for g: Ground in kept:
		g.over = kept[g]
	return out
