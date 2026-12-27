class_name Roads
extends RefCounted
## The quickest way on foot between two tiles of a world, over land only. See ``plan_route`` in ``worldgen/play/travel.py``.

const HOURS_PER_TILE := 6.0             # walking time for one tile of easy land
const ROUGH := 1.5                      # times that in marsh, jungle, badlands, sand and snow ...
const MOUNTAIN := 2.0                   # ... and in the mountains
const HOURS_PER_DAY := 12               # walking hours between two camps
const PUSH_ON := 2.0                    # with no more than this left nobody camps
const DETOUR := 0.5                     # land counts this many times longer per level it is above the party
const WAYS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(-1, -1)]
static var _HARD := [Biomes.GLACIER, Biomes.TUNDRA, Biomes.DESERT_SAND, Biomes.BADLANDS, Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE, Biomes.JUNGLE]


## {path: tiles from start to goal, legs: hours of each step, hours}; {} where water lies between.
## With the ``level`` of the party the way goes around land that is too dangerous for it, unless the detour would be very long.
static func plan(w: World, start: Vector2i, goal: Vector2i, level: float) -> Dictionary:
	var from := start.y * w.w + start.x
	var to := goal.y * w.w + goal.x
	if start == goal:
		return {"path": [start], "legs": [], "hours": 0.0}
	if _wet(w, to):
		return {}
	var best := {from: 0.0}
	var came := {}
	var queue := [[0.0, start.x, start.y]]
	while queue:
		var top: Array = _pop(queue)
		var tile: int = top[2] * w.w + top[1]
		if tile == to:
			break
		if top[0] > best[tile]:
			continue
		for d in WAYS:
			var n := _beside(w, top[1], top[2], d)
			if n < 0 or _wet(w, n):
				continue
			if d.x and d.y:                                  # never between two waters
				var a := _beside(w, top[1], top[2], Vector2i(d.x, 0))
				var b := _beside(w, top[1], top[2], Vector2i(0, d.y))
				if (a < 0 or _wet(w, a)) and (b < 0 or _wet(w, b)):
					continue
			var cost: float = top[0] + _hours(w, tile, n) * (1.0 + DETOUR * maxf(0.0, w.f.wild_level[n] - level - 1.0))
			if cost < best.get(n, INF) - 1e-9:
				best[n] = cost
				came[n] = tile
				_push(queue, [cost, n % w.w, n / w.w])
	if not came.has(to):
		return {}
	var path := [to]
	while path[-1] != from:
		path.append(came[path[-1]])
	path.reverse()
	var legs := range(path.size() - 1).map(func(i: int) -> float: return _hours(w, path[i], path[i + 1]))
	var sum := 0.0
	for h: float in legs:
		sum += h
	return {"path": path.map(func(t: int) -> Vector2i: return Vector2i(t % w.w, t / w.w)), "legs": legs, "hours": sum}


## "14 hours on foot, 1 night in camp", for a party that sets out in the morning.
static func words(road: Dictionary) -> String:
	var left: float = road.hours
	var nights := 0
	while left - HOURS_PER_DAY > PUSH_ON + 1e-9:
		left -= HOURS_PER_DAY
		nights += 1
	return Words.count(ceili(road.hours), "hour") + " on foot" + (", %s in camp" % Words.count(nights, "night") if nights else "")


static func _wet(w: World, tile: int) -> bool:
	return w.f.ocean[tile] or w.f.water[tile] == World.WATER_LAKE


static func _beside(w: World, x: int, y: int, d: Vector2i) -> int:
	return -1 if y + d.y < 0 or y + d.y >= w.h else (y + d.y) * w.w + posmod(x + d.x, w.w)


static func _pace(w: World, tile: int) -> float:
	if _wet(w, tile):
		return 1.0
	var b: int = w.f.biome[tile]
	return MOUNTAIN if b == Biomes.MOUNTAIN else ROUGH if b in _HARD else 1.0


static func _hours(w: World, a: int, b: int) -> float:
	var straight := a % w.w == b % w.w or a / w.w == b / w.w
	return HOURS_PER_TILE * (1.0 if straight else sqrt(2.0)) * (_pace(w, a) + _pace(w, b)) / 2


static func _push(heap: Array, row: Array) -> void:
	heap.append(row)
	var i := heap.size() - 1
	while i > 0 and row < heap[(i - 1) / 2]:
		heap[i] = heap[(i - 1) / 2]
		i = (i - 1) / 2
	heap[i] = row


static func _pop(heap: Array) -> Array:
	var top: Array = heap[0]
	var last: Array = heap.pop_back()
	if heap.is_empty():
		return top
	var i := 0
	while 2 * i + 1 < heap.size():
		var k := 2 * i + 1
		if k + 1 < heap.size() and heap[k + 1] < heap[k]:
			k += 1
		if not heap[k] < last:
			break
		heap[i] = heap[k]
		i = k
	heap[i] = last
	return top
