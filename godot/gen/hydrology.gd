class_name Hydrology
extends RefCounted
## Erosion, drainage, lakes and rivers, see ``worldgen/stages/hydrology.py``.

const EPS := 0.01
const NEAR_Y: Array[int] = [-1, -1, -1, 0, 0, 1, 1, 1]
const NEAR_X: Array[int] = [-1, 0, 1, -1, 1, -1, 0, 1]


## Raises every hollow of the land to the level where it spills over. Returns [filled map, land tiles from the outlets up].
static func flood(world: World, elev: PackedFloat64Array, ocean: PackedByteArray) -> Array:
	var w := world.w
	var h := world.h
	var out := elev.duplicate()
	var closed := ocean.duplicate()
	var order := PackedInt32Array()
	var heap := Heap.new()
	for i in range(w * h):
		if ocean[i]:
			continue
		var y := i / w
		var outlet := y == 0 or y == h - 1
		for k in range(8):
			var ny := y + NEAR_Y[k]
			if ny >= 0 and ny < h and ocean[ny * w + posmod(i % w + NEAR_X[k], w)]:
				outlet = true
		if outlet:
			closed[i] = 1
			heap.push(elev[i], i)
	while heap.values.size():
		var level := heap.values[0]
		var i := heap.pop()
		order.append(i)
		var y := i / w
		var x := i % w
		for k in range(8):
			var ny := y + NEAR_Y[k]
			if ny < 0 or ny >= h:
				continue
			var n := ny * w + posmod(x + NEAR_X[k], w)
			if not closed[n]:
				closed[n] = 1
				out[n] = maxf(elev[n], level + EPS)
				heap.push(out[n], n)
	return [out, order]


## The neighbour each land tile drains to, by the steepest descent; -1 for none.
static func receivers(world: World, filled: PackedFloat64Array, ocean: PackedByteArray) -> PackedInt32Array:
	var w := world.w
	var h := world.h
	var out := PackedInt32Array()
	out.resize(w * h)
	out.fill(-1)
	for i in range(w * h):
		if ocean[i]:
			continue
		var best := 0.0
		for k in range(8):
			var ny := i / w + NEAR_Y[k]
			if ny < 0 or ny >= h:
				continue
			var n := ny * w + posmod(i % w + NEAR_X[k], w)
			var drop := filled[i] - (-1e9 if ocean[n] else filled[n])
			if NEAR_Y[k] and NEAR_X[k]:
				drop /= 1.41421356
			if drop > best:
				best = drop
				out[i] = n
	return out


static func accumulate(source: PackedFloat64Array, recv: PackedInt32Array, order: PackedInt32Array, ocean: PackedByteArray) -> PackedFloat64Array:
	var acc := source.duplicate()
	for i in range(acc.size()):
		if ocean[i]:
			acc[i] = 0.0
	for k in range(order.size() - 1, -1, -1):
		var j := recv[order[k]]
		if j >= 0:
			acc[j] += acc[order[k]]
	return acc


static func erode(world: World) -> void:
	var n := world.w * world.h
	var ocean: PackedByteArray = world.f.ocean
	var elev: PackedFloat64Array = world.f.elevation
	var ones := Grid.filled(n, 1.0)
	for _round in range(10):
		var fl := flood(world, elev, ocean)
		var filled: PackedFloat64Array = fl[0]
		var recv := receivers(world, filled, ocean)
		var acc := accumulate(ones, recv, fl[1], ocean)
		for i in range(n):
			if not ocean[i] and filled[i] - elev[i] < world.lake_min_depth:
				elev[i] = filled[i]
		var next := elev.duplicate()
		for i in range(n):
			if ocean[i]:
				continue
			var target := maxf(elev[recv[i]], 0.0) if recv[i] >= 0 else elev[i]
			var cut := clampf(0.035 * sqrt(acc[i]), 0, 0.5) * maxf(elev[i] - target, 0.0)
			next[i] = maxf(elev[i] - cut, 0.5)
		elev = next
	world.f.elevation = elev


static func run(world: World) -> void:
	var w := world.w
	var h := world.h
	var n := w * h
	var f := world.f
	var ocean: PackedByteArray = f.ocean
	var elev: PackedFloat64Array = f.elevation
	var rng := world.rng(["hydrology"])
	var fl := flood(world, elev, ocean)
	var filled: PackedFloat64Array = fl[0]
	var order: PackedInt32Array = fl[1]
	for i in range(n):
		if not ocean[i] and filled[i] - elev[i] < world.lake_min_depth:
			elev[i] = filled[i]
	f.elevation = elev
	var recv := receivers(world, filled, ocean)
	var runoff := Grid.filled(n, 0.0)
	for i in range(n):
		runoff[i] = f.rainfall[i] / 1000.0 * clampf((f.temperature[i] + 12) / 12, 0.15, 1.0)
	var acc := accumulate(runoff, recv, order, ocean)

	# --- lakes ---
	var deep := PackedInt32Array()
	deep.resize(n)
	for i in range(n):
		deep[i] = 1 if not ocean[i] and filled[i] - elev[i] >= world.lake_min_depth else 0
	var lake := PackedInt32Array()
	lake.resize(n)
	lake.fill(-1)
	for tiles: PackedInt32Array in Grid.components(deep, h, w, world.wrap, 0)[1]:
		var levels := PackedFloat64Array()
		for i in tiles:
			levels.append(filled[i])
			lake[i] = world.lakes.size()
		levels.sort()
		var half := levels.size() / 2
		var median := levels[half] if levels.size() % 2 else (levels[half - 1] + levels[half]) / 2
		world.lakes.append({"name": "Lake " + Names.make(rng), "tiles": tiles, "level": Grid.dec(median, 1)})

	# --- rivers ---
	var is_river := PackedByteArray()
	is_river.resize(n)
	for i in range(n):
		is_river[i] = 1 if not ocean[i] and acc[i] >= world.river_threshold else 0
	var upstream := {}
	var mouths := []
	for i in range(n):
		if is_river[i]:
			var j := recv[i]
			if j >= 0 and is_river[j]:
				upstream.get_or_add(j, []).append(i)
			else:
				mouths.append(i)
	var by_size := func(a: int, b: int) -> bool: return acc[a] > acc[b] or (acc[a] == acc[b] and a < b)
	mouths.sort_custom(by_size)
	var queue := []
	for m: int in mouths:
		queue.append([m, -1])
	var at := 0
	while at < queue.size():
		var start: int = queue[at][0]
		var parent: int = queue[at][1]
		at += 1
		var path := PackedInt32Array([start])
		var cur := start
		while upstream.has(cur):
			var ups: Array = upstream[cur]
			ups.sort_custom(by_size)
			for other: int in ups.slice(1):
				queue.append([other, world.rivers.size()])
			cur = ups[0]
			path.append(cur)
		path.reverse()
		world.rivers.append({"name": "River " + Names.make(rng), "path": path, "discharge": Grid.dec(acc[start], 1), "parent": parent})

	# --- water levels: never lower than where the water runs to ---
	var level := Grid.filled(n, 0.0)
	for i in range(n):
		if not ocean[i]:
			level[i] = maxf(world.lakes[lake[i]].level if lake[i] >= 0 else elev[i] - World.METERS_PER_Z, 0.0)
	for i in order:
		if recv[i] >= 0 and level[recv[i]] > level[i]:
			level[i] = level[recv[i]]
	var water := PackedByteArray()
	water.resize(n)
	for i in range(n):
		water[i] = World.WATER_OCEAN if ocean[i] else World.WATER_LAKE if lake[i] >= 0 else World.WATER_RIVER if is_river[i] else World.WATER_NONE
		var j := recv[i]
		if not is_river[i] or j < 0 or (lake[i] >= 0 and lake[i] == lake[j]):
			continue
		var dx := j % w - i % w
		if absi(dx) > 1:                                    # short across the date line
			dx -= signi(dx) * w
		var x0 := i % w + 0.5
		var seg := PackedFloat64Array([x0, i / w + 0.5, x0 + dx, j / w + 0.5, acc[i], level[i], level[j]])
		world.segments.get_or_add(i, []).append(seg)
		world.segments.get_or_add(j, []).append(seg)
	f.merge({"filled": filled, "receiver": recv, "discharge": acc, "water": water, "lake": lake, "water_level": level}, true)


## Smallest value first, and the smaller index first among equal ones.
class Heap:
	var values := PackedFloat64Array()
	var items := PackedInt32Array()

	func push(value: float, item: int) -> void:
		var i := values.size()
		values.append(value)
		items.append(item)
		while i > 0:
			var up := (i - 1) >> 1
			if values[up] < value or (values[up] == value and items[up] < item):
				break
			values[i] = values[up]
			items[i] = items[up]
			i = up
		values[i] = value
		items[i] = item

	func pop() -> int:
		var first := items[0]
		var last := values.size() - 1
		var value := values[last]
		var item := items[last]
		values.resize(last)
		items.resize(last)
		if last == 0:
			return first
		var i := 0
		while true:
			var c := 2 * i + 1
			if c >= last:
				break
			if c + 1 < last and (values[c + 1] < values[c] or (values[c + 1] == values[c] and items[c + 1] < items[c])):
				c += 1
			if value < values[c] or (value == values[c] and item < items[c]):
				break
			values[i] = values[c]
			items[i] = items[c]
			i = c
		values[i] = value
		items[i] = item
		return first
