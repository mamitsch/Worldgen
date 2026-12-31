class_name Crossings
extends RefCounted
## Where one can cross the rivers, by a bridge or a ford, and the way over land from one bank to the other.
##
## The land is a coarse net of nodes, ``STEP`` columns apart. No line of the net crosses the middle of a river, but every crossing joins
## both banks. The way comes out as places to walk to, one after the other; what lies between two of them, houses and ponds and trees,
## is for whoever walks. Places are columns and may lie beyond the edge of the map, where the planet goes around.

const STEP := 12                        # columns between two nodes
const LINK := 26.0                      # columns from the end of a crossing to the nodes it joins at most
const HOP := 34.0                       # columns between two places of a way at most, so that whoever walks sees the next one
const FARTHEST := 1000                  # columns from the start
const MOST := 14000                     # nodes looked at
const PIECES := 24                      # of the line of a river between the middles of two tiles
const BUCKET := 64
const AROUND: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]


class Crossing:
	var bridge: Bridges.Bridge = null   # null for a ford
	var at: Vector2                     # its middle
	var ends: Array[Vector2]            # a column on each bank


	func called() -> String:
		return bridge.called() if bridge else "a ford"


	func kind() -> String:
		return "bridge" if bridge else "ford"


var w: World
var _lie: Relief
var _known := {}                        # tile, on any lap around the planet -> true once its rivers are in ``_rivers``
var _segs := {}                         # [segment, lap] -> true
var _rivers := {}                       # bucket -> [[from, to, half its width]] of the lines near it
var _all := {}                          # tile -> its crossings
var _links := {}                        # node -> [[crossing, end]]
var _open := {}                         # node -> whether one can stand there


func _init(world: World) -> void:
	w = world
	_lie = Relief.new(world)


# ------------------------------------------------------ what there is ----
func _tile_of(p: Vector2) -> Vector2i:
	return Vector2i((p / World.TILE).floor())


## Loads the rivers and crossings of a tile and those around it.
func _load(t: Vector2i) -> void:
	if _known.has(t):
		return
	_known[t] = true
	for y in range(t.y - 1, t.y + 2):
		for x in range(t.x - 1, t.x + 2):
			var tile := Vector2i(x, y)
			if y < 0 or y >= w.h or _all.has(tile):
				continue
			_all[tile] = [] as Array[Crossing]
			var index := y * w.w + posmod(x, w.w)
			for s: PackedFloat64Array in w.segments.get(index, []):
				var lap := roundi(((x + 0.5) - s[0]) / w.w) * w.w
				if _segs.has([Array(s), lap]):
					continue
				_segs[[Array(s), lap]] = true
				_river(s, Vector2(lap * World.TILE, 0), _all[tile])
			var b := w.bridges.in_tile(index) if w.bridges else null
			if b:
				var c := Crossing.new()
				var by := Vector2((x - posmod(x, w.w)) * World.TILE, 0)
				c.bridge = b
				c.at = Vector2(b.middle()) + by
				c.ends = [Vector2(b.near) + by, Vector2(b.far) + by]
				_add(c, _all[tile])


func _river(s: PackedFloat64Array, by: Vector2, into: Array) -> void:
	var a := Vector2(s[0], s[1]) * World.TILE
	var b := Vector2(s[2], s[3]) * World.TILE
	var half := Brooks.width(s) / 2
	var before := Brooks.lies(w, a) + by
	for k in range(1, PIECES + 1):
		var p := Brooks.lies(w, a.lerp(b, float(k) / PIECES)) + by
		var box := Rect2(before, Vector2.ZERO).expand(p).grow(HOP + 8)
		for y in range(floori(box.position.y / BUCKET), floori(box.end.y / BUCKET) + 1):
			for x in range(floori(box.position.x / BUCKET), floori(box.end.x / BUCKET) + 1):
				_rivers.get_or_add(Vector2i(x, y), []).append([before, p, half])
		before = p
	if w.brooks:
		var t := Brooks.ford_at(w, s)
		if t >= 0 and (w.edition >= Brooks.ON_LAND or Brooks.ford_works(w, s, t)):
			var c := Crossing.new()
			c.at = Brooks.lies(w, a.lerp(b, t)) + by
			c.ends.assign(Brooks.banks(w, s, t).map(func(e: Vector2) -> Vector2: return (e + by).round()))
			_add(c, into)


func _add(c: Crossing, into: Array) -> void:
	into.append(c)
	for k in range(2):
		for n in _nodes(c.ends[k]):
			_links.get_or_add(n, []).append([c, k])


## The nodes about a place that may be joined to it.
func _nodes(p: Vector2) -> Array[Vector2i]:
	var out: Array[Vector2i] = []
	var from := Vector2i((p / STEP).round())
	for y in range(-2, 3):
		for x in range(-2, 3):
			if (Vector2(from + Vector2i(x, y)) * STEP).distance_to(p) <= LINK:
				out.append(from + Vector2i(x, y))
	return out


func _near(p: Vector2) -> Array:
	_load(_tile_of(p))
	return _rivers.get(Vector2i((p / BUCKET).floor()), [])


## Whether no river runs between two places close to each other.
func _joined(a: Vector2, b: Vector2) -> bool:
	return not _near(a).any(func(r: Array) -> bool: return Geometry2D.segment_intersects_segment(a, b, r[0], r[1]) != null)


## Whether one can stand on a node: neither in a river, a lake or the sea nor in a house.
func _stands(n: Vector2i) -> bool:
	if not _open.has(n):
		_open[n] = _dry(Vector2(n) * STEP)
	return _open[n]


func _dry(p: Vector2) -> bool:
	if p.y < 0 or p.y >= w.h * World.TILE or _near(p).any(func(r: Array) -> bool: return Geometry2D.get_closest_point_to_segment(p, r[0], r[1]).distance_to(p) < r[2] + 2):
		return false
	var at := Vector2i(p)
	if w.f.lake[_lie.owner(at.x, at.y)] >= 0:
		return false
	var c := _lie.corners(at.x, at.y)
	if Relief.between(w.f.ocean, c) > 0 and _lie.height(at.x, at.y, c) < World.Z_SEA:
		return false
	if w.brooks:
		var bed := p + Ground.bend(w, p.x, p.y)
		var cell := Vector2i((p / Brooks.SIDE).floor())
		for y in range(maxi(0, cell.y - 1), mini(w.brooks.high, cell.y + 2)):
			for x in range(cell.x - 1, cell.x + 2):
				var i := y * w.brooks.wide + posmod(x, w.brooks.wide)
				if w.brooks.radius[i] and w.brooks._gap(bed, w.brooks.spot[i]).length() < w.brooks.radius[i] + 2:
					return false
	return not Layout.solid(w.layout.at(at.x, at.y))


## The crossings in the tiles around a place.
func around(p: Vector2) -> Array:
	_load(_tile_of(p))
	var out := []
	var t := _tile_of(p)
	for y in range(t.y - 1, t.y + 2):
		for x in range(t.x - 1, t.x + 2):
			out += _all.get(Vector2i(x, y), [])
	return out


## The crossing nearest to a column as the crow flies, or null where there is none in the tiles around.
func nearest(at: Vector2i) -> Crossing:
	var best: Crossing = null
	for c: Crossing in around(at):
		if best == null or c.at.distance_to(at) < best.at.distance_to(at):
			best = c
	return best


# --------------------------------------------------------------- ways ----
## The shortest way between two columns, over crossings and around lakes: {"places": [Vector3i of a column and how near one has to come to it],
## "over": the crossings in their order, "steps": roughly how far it is to the first, or all the way where there is none}. {} if there is no way.
func way(from: Vector2i, to: Vector2i) -> Dictionary:
	var a := Vector2(from)
	var z := Vector2(to)
	var goal := {}
	_near(a)
	for n in _nodes(z):
		if _stands(n) and _joined(z, Vector2(n) * STEP):
			goal[n] = true
	if goal.is_empty():
		return {}
	var cost := {}
	var came := {}                                          # node, or [crossing, end] -> what comes before it
	var heap := []
	var serial := 0
	for n in _nodes(a):
		if _stands(n) and _joined(a, Vector2(n) * STEP):
			cost[n] = a.distance_to(Vector2(n) * STEP)
			Life._push(heap, [cost[n] + (Vector2(n) * STEP).distance_to(z), serial, n])
			serial += 1
	var done := {}
	var last: Variant = null
	while heap and done.size() < MOST:
		var top: Variant = Life._pop(heap)[2]
		if done.has(top):
			continue
		done[top] = true
		if top is Vector2i and goal.has(top):
			last = top
			break
		var here := _place(top)
		var next := []
		if top is Vector2i:
			for d in AROUND:
				var n: Vector2i = top + d
				if not done.has(n) and (Vector2(n) * STEP).distance_to(a) < FARTHEST and _stands(n) and _joined(here, Vector2(n) * STEP):
					next.append(n)
			for l: Array in _links.get(top, []):
				if _joined(here, l[0].ends[l[1]]):
					next.append(l)
		else:
			next.append([top[0], 1 - top[1]])
			for n in _nodes(here):
				if _stands(n) and _joined(here, Vector2(n) * STEP):
					next.append(n)
		for n: Variant in next:
			var far: float = cost[top] + here.distance_to(_place(n))
			if far < cost.get(n, INF):
				cost[n] = far
				came[n] = top
				Life._push(heap, [far + _place(n).distance_to(z), serial, n])
				serial += 1
	if last == null:
		return {}
	var line := [last]
	while came.has(line[-1]):
		line.append(came[line[-1]])
	line.reverse()
	var over := []
	for n: Variant in line:
		if n is Array and n[0] not in over:
			over.append(n[0])
	var first := line.find_custom(func(n: Variant) -> bool: return n is Array)
	return {"places": _pulled(a, line), "over": over, "steps": roundi(cost[line[first]])}      # -1: the last one


func _place(n: Variant) -> Vector2:
	return n[0].ends[n[1]] if n is Array else Vector2(n) * STEP


## Leaves out the nodes between two that see each other. The ends of crossings all stay.
func _pulled(from: Vector2, line: Array) -> Array[Vector3i]:
	var out: Array[Vector3i] = []
	var at := from
	var k := 0
	while k < line.size():
		var best := k
		while line[best] is Vector2i and best + 1 < line.size() and _place(line[best + 1]).distance_to(at) <= HOP and _sees(at, _place(line[best + 1])):
			best += 1
		at = _place(line[best])
		out.append(Vector3i(roundi(at.x), roundi(at.y), 0 if line[best] is Array else 3))
		k = best + 1
	return out


func _sees(a: Vector2, b: Vector2) -> bool:
	if not _joined(a, b):
		return false
	var n := int(a.distance_to(b) / 8)
	for i in range(1, n):
		if not _dry(a.lerp(b, float(i) / n)):
			return false
	return true
