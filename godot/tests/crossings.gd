extends SceneTree
## Measures what water cuts off: godot --headless --path godot -s tests/crossings.gd -- 33 7 3 2
## First the side of the world in tiles, then the seeds. Prints numbers only; nothing is judged.


func _init() -> void:
	_go.call_deferred()


func _go() -> void:
	var args := OS.get_cmdline_user_args()
	var side := int(args[0]) if args else 33
	for k in range(1, args.size()):
		_world(int(args[k]), side)
	quit(0)


func _world(seed_value: int, side: int) -> void:
	var w := World.new(seed_value, side, World.EDITION)
	w.generate()
	var b := w.brooks
	var d := Danger.new(w)
	var n := w.w * w.h
	print("\n=== world %d, %d x %d tiles ===" % [seed_value, side, side])

	# --- land by tiles ---
	var part := PackedInt32Array()
	part.resize(n)
	var sizes := [0]
	var land := 0
	for i in range(n):
		land += d.dry[i]
		if d.dry[i] and part[i] == 0:
			var m := d.landmass(PackedInt32Array([i]))
			var size := 0
			for j in range(n):
				if m[j]:
					part[j] = sizes.size()
					size += 1
			sizes.append(size)
	var inside := 0
	var reached := {}
	for i in range(n):
		inside += d.reach[i]
		if d.reach[i]:
			reached[part[i]] = true
	var rest := []
	for k in range(1, sizes.size()):
		if not reached.has(k):
			rest.append(sizes[k])
	rest.sort()
	rest.reverse()
	var biggest: int = sizes.max()
	print("land: %d tiles in %d landmasses; the largest has %.0f%%" % [land, sizes.size() - 1, 100.0 * biggest / land])
	print("landmasses with a city (walk or stone of a city): %d, with %.1f%% of the land" % [reached.size(), 100.0 * inside / land])
	print("landmasses nobody can get to: %d, with %d tiles = %.1f%% of the land; sizes %s" % [rest.size(), land - inside, 100.0 * (land - inside) / land, rest.slice(0, 12)])
	var lost := {"living": 0, "inn": 0, "dungeon": 0}
	var all := {"living": 0, "inn": 0, "dungeon": 0}
	for s in w.sites:
		var t := s.y * w.w + s.x
		for key: String in ["living", "inn", "dungeon"]:
			var is_it: bool = s.lives() if key == "living" else Danger.has_inn(s) if key == "inn" else Dungeons.has(s)
			all[key] += int(is_it)
			lost[key] += int(is_it and not d.reach[t])
	print("places out of reach: %d of %d living places, %d of %d with an inn, %d of %d dungeons" % [lost.living, all.living, lost.inn, all.inn, lost.dungeon, all.dungeon])
	var one := 0
	var main_mass := part[w.starts[0].y * w.w + w.starts[0].x] if w.starts else -1
	var starts_elsewhere := 0
	for s: Vector2i in w.starts:
		starts_elsewhere += int(part[s.y * w.w + s.x] != main_mass)
	print("starts: %d, of them %d on another landmass than the best start" % [w.starts.size(), starts_elsewhere])
	for k: int in reached:
		one += 1
		var cities := 0
		var inns := 0
		for s in w.sites:
			if part[s.y * w.w + s.x] == k:
				cities += int(s.stands() and s.rank == "city")
				inns += int(Danger.has_inn(s))
		print("   landmass in reach: %d tiles, %d cities, %d places with an inn" % [sizes[k], cities, inns])

	# --- rivers ---
	var segs := {}
	var river_tiles := 0
	for t: int in w.segments:
		river_tiles += d.dry[t]
		for s: PackedFloat64Array in w.segments[t]:
			segs[Array(s)] = s
	var by_river := 0
	for s in w.sites:
		by_river += int(s.lives() and w.segments.has(s.y * w.w + s.x))
	print("rivers: %d, in %d stretches, on %.1f%% of the land tiles; %d of %d living places have a river in their tile" % [w.rivers.size(), segs.size(), 100.0 * river_tiles / land, by_river, all.living])
	var through := 0                    # the straight line of a river runs within 30 columns of the ground of a place
	var close := []
	var wide := []
	for s in w.sites:
		if not s.lives() or not w.segments.has(s.y * w.w + s.x) or s.rx < 0:
			continue
		var box := Rect2(s.rx * World.CHUNK, s.ry * World.CHUNK, s.extent * World.CHUNK, s.extent * World.CHUNK)
		var least := INF
		for g: PackedFloat64Array in w.segments[s.y * w.w + s.x]:
			var a := Vector2(g[0], g[1]) * World.TILE
			var c := Vector2(g[2], g[3]) * World.TILE
			a.x += roundf((box.get_center().x - a.x) / w.voxels()) * w.voxels()
			c = a + (Vector2(g[2], g[3]) - Vector2(g[0], g[1])) * World.TILE
			for k in range(65):
				var p := a.lerp(c, k / 64.0)
				var gap := (p - box.get_center()).abs() - box.size / 2
				least = minf(least, maxf(maxf(gap.x, gap.y), 0.0))
			wide.append(clampf(1.6 * sqrt(g[4]), 3, 40))
		through += int(least <= 30)
		close.append(least)
	close.sort()
	wide.sort()
	if close:
		print("places by a river: the river runs through or along %d of %d; median %d columns from the edge of the place; rivers there are %d to %d wide, median %d" % [through, close.size(), close[close.size() / 2], wide[0], wide[-1], wide[wide.size() / 2]])
	var all_wide := []
	for key: Array in segs:
		all_wide.append(clampf(1.6 * sqrt(key[4]), 3, 40))
	all_wide.sort()
	print("width of all stretches: %d to %d, median %d, nine of ten up to %d" % [all_wide[0], all_wide[-1], all_wide[all_wide.size() / 2], all_wide[all_wide.size() * 9 / 10]])
	var met := 0
	var ways := 0
	for r: Records.Route in w.trade_routes:
		if r.closed != Records.NEVER or r.mode != "land":
			continue
		ways += 1
		var on := false
		for t in r.path:
			var now: bool = w.segments.has(t)
			met += int(now and not on)
			on = now
	print("open trade routes over land: %d; they come to a river %d times" % [ways, met])

	# --- the fords ---
	var grounds := {}
	var ground := func(c: Vector2i) -> Ground:
		if not grounds.has(c):
			if grounds.size() > 60:
				grounds.clear()
			grounds[c] = Ground.new(w, c.x, c.y)
			grounds[c].work()
		return grounds[c]
	var keys := segs.keys()
	keys.sort()
	var step := maxi(1, keys.size() / 150)
	var tally := {"joins": 0, "no river there": 0, "frozen": 0, "does not join": 0, "sea or lake": 0}
	var tried := 0
	var gaps := []
	var bad := []
	for k in range(0, keys.size(), step):
		var s: PackedFloat64Array = segs[keys[k]]
		var f := Brooks.ford_at(w, s)
		var bed := Vector2(lerpf(s[0], s[2], f), lerpf(s[1], s[3], f)) * World.TILE
		var at := Vector2i(b._lies(bed))
		at.x = posmod(at.x, w.voxels())
		tried += 1
		var tile := clampi(at.y / World.TILE, 0, w.h - 1) * w.w + at.x / World.TILE
		if not d.dry[tile]:
			tally["sea or lake"] += 1
			continue
		var what := _ford(w, ground, at)
		tally[what] += 1
		if what == "does not join":
			bad.append(at)
		for t: float in [0.05, 0.5, 0.95]:                  # how far it is to a ford from somewhere on the bank
			var p := Vector2i(b._lies(Vector2(lerpf(s[0], s[2], t), lerpf(s[1], s[3], t)) * World.TILE))
			var gap: Variant = b.to_ford(p)
			if gap != null:
				gaps.append(maxf(absf(gap.x), absf(gap.y)))
	gaps.sort()
	print("fords tried: %d of %d: %s" % [tried, keys.size(), tally])
	if gaps:
		print("steps along a river to the nearest ford: median %d, nine of ten within %d, longest %d" % [gaps[gaps.size() / 2], gaps[gaps.size() * 9 / 10], gaps[-1]])
	if bad:
		print("fords that do not join: %s" % [bad.slice(0, 10)])


## What a ford does within 44 columns around it.
func _ford(w: World, ground: Callable, at: Vector2i) -> String:
	const R := 44
	var side := 2 * R + 1
	var open := PackedByteArray()       # 1 dry or waded, 2 the ford itself
	open.resize(side * side)
	var river := 0
	var ice := 0
	for y in range(side):
		for x in range(side):
			var gy := at.y - R + y
			if gy < 0 or gy >= w.h * World.TILE:
				continue
			var gx := posmod(at.x - R + x, w.voxels())
			var g: Ground = ground.call(Vector2i(gx, gy) / Ground.S)
			var i := gy % Ground.S * Ground.S + gx % Ground.S
			if g.water[i] == Ground.RIVER:
				river += 1
				ice += g.ice[i]
			if not g.bars(i):
				open[y * side + x] = 2 if g.water[i] == Ground.RIVER and g.wet[i] else 1
	if river < 20:
		return "no river there"
	if ice * 2 > river:
		return "frozen"
	var without := _parts(open, side, false)
	var with := _parts(open, side, true)
	return "joins" if with < without else "no river there" if without < 2 else "does not join"


## How many pieces of at least 60 columns the open ground falls into.
func _parts(open: PackedByteArray, side: int, ford: bool) -> int:
	var seen := PackedByteArray()
	seen.resize(open.size())
	var count := 0
	for from in range(open.size()):
		if seen[from] or open[from] == 0 or (open[from] == 2 and not ford):
			continue
		var todo := PackedInt32Array([from])
		seen[from] = 1
		var size := 0
		while todo:
			var i := todo[-1]
			todo.resize(todo.size() - 1)
			size += int(open[i] == 1)
			for d: int in [1, -1, side, -side]:
				var j := i + d
				if j < 0 or j >= open.size() or (absi(d) == 1 and j / side != i / side) or seen[j] or open[j] == 0 or (open[j] == 2 and not ford):
					continue
				seen[j] = 1
				todo.append(j)
		count += int(size >= 60)
	return count
