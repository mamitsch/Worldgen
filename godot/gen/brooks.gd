class_name Brooks
extends RefCounted
## Creeks, ponds and small lakes between the great rivers, and the fords through those. Only in worlds from edition 4 on.
##
## ``Hydrology`` drains whole tiles, so it knows large rivers only. Here the land is drained once more on a finer net, one node for each
## start area: every node runs to the neighbour from which the land rises the least, down to a river, a lake or the sea. It comes last,
## when all places are settled: creeks go around them. ``Ground`` cuts the beds.

const SIDE := World.CELL                # columns between two nodes
const PER := World.TILE / SIDE          # nodes to a side of a tile
const FROM := 0.07                      # runoff that makes a creek, in the measure of ``Hydrology``
const CURVE := 30                       # columns a bed may leave its straight line, see ``Ground``
const CLEAR := CURVE + 8                # ... and that lie at least between that line and the ground of a place
const CUT := 4                          # levels a creek may cut into the land
const PONDS := 0.13                     # share of the nodes with water that widen to a pond
const LAKES := 0.035                    # ... to a lake
const LAKE_FROM := 20.0                 # what is wider than this from the middle to the shore is called a lake
const PARTS := 8                        # stretches of a creek between two nodes, each with its own fall
const BANK := 24                        # columns the slopes beside a creek are wide at most, more than those of a pond
const FORD := 5.0                       # columns up and down a river from the middle of a ford

var w: World
var wide := 0
var high := 0
var spot := PackedVector2Array()        # of each node, in columns
var to := PackedInt32Array()            # the node it runs to, -1 for none
var flow := PackedFloat64Array()
var level := PackedFloat64Array()       # of its water in metres
var radius := PackedFloat32Array()      # of the pond or lake there, or 0
var _outlet := PackedByteArray()        # 1 the sea or a lake, 2 a river
var _falls := {}                        # node -> levels along its creek, see ``falls``
var _lie: Relief
var _order := PackedInt32Array()
var _places := {}                       # node cell -> grounds of places near by, as rectangles that no line may touch


static func run(world: World) -> void:
	if world.edition >= 4:
		world.brooks = Brooks.new(world)


func _init(world: World) -> void:
	w = world
	wide = w.w * PER
	high = w.h * PER
	var n := wide * high
	spot.resize(n)
	to.resize(n)
	to.fill(-1)
	flow.resize(n)
	level.resize(n)
	radius.resize(n)
	_outlet.resize(n)
	for s in w.sites:
		var box := Rect2i(s.rx * World.CHUNK, s.ry * World.CHUNK, maxi(1, s.extent) * World.CHUNK, maxi(1, s.extent) * World.CHUNK).grow(CLEAR)
		for y in range(floori(float(box.position.y) / SIDE), box.end.y / SIDE + 1):
			for x in range(floori(float(box.position.x) / SIDE), box.end.x / SIDE + 1):
				_places.get_or_add(Vector2i(posmod(x, wide), y), []).append(box)
	_drain(_lay())
	_widen()


## Puts down the nodes and returns how high the land is at each. Those in the way of a place are at INF.
func _lay() -> PackedFloat64Array:
	var f := w.f
	_lie = Relief.new(w)
	var lie := _lie
	var at := w.seeded(["brook"])
	var land := PackedFloat64Array()
	land.resize(wide * high)
	for i in range(wide * high):
		var x := i % wide
		var y := i / wide
		var tile := (y / PER) * w.w + x / PER
		var p := Vector2.ZERO
		var free := false
		for k in range(8):                                  # another spot if a place is in the way
			p = Vector2(x + 0.2 + 0.6 * Lattice.point(x, y, 2 * k, at), y + 0.2 + 0.6 * Lattice.point(x, y, 2 * k + 1, at)) * SIDE
			free = not _touches(p, p)
			if free:
				break
		spot[i] = p
		if not free:
			land[i] = INF
			continue
		var c := lie.corners(int(p.x), int(p.y))
		var z := lie.height(int(p.x), int(p.y), c)
		land[i] = (z - World.Z_SEA) * World.METERS_PER_Z + Lattice.point(x, y, 20, at) * World.METERS_PER_Z
		level[i] = maxf(0.0, land[i] - World.METERS_PER_Z)
		var lake: int = f.lake[lie.owner(int(p.x), int(p.y))]
		if lake >= 0:
			_outlet[i] = 1
			level[i] = w.lakes[lake].level
		elif z < World.Z_SEA and Relief.between(f.ocean, c) > 0:
			_outlet[i] = 1
			level[i] = 0.0
		else:
			flow[i] = f.rainfall[tile] / 1000.0 * clampf((f.temperature[tile] + 12) / 12, 0.15, 1.0) / (PER * PER)
	var much := {}
	for tile: int in w.segments:                            # the nodes in the way of a river lie in its bed
		for s: PackedFloat64Array in w.segments[tile]:
			for k in range(17):
				var t := k / 16.0
				var p := Vector2(lerpf(s[0], s[2], t), lerpf(s[1], s[3], t)) * World.TILE
				var i := clampi(int(p.y / SIDE), 0, high - 1) * wide + posmod(floori(p.x / SIDE), wide)
				var off := absf(p.x / SIDE - floorf(p.x / SIDE) - 0.5) + absf(p.y / SIDE - floorf(p.y / SIDE) - 0.5)
				if _outlet[i] == 1 or (much.has(i) and much[i] <= off):
					continue
				much[i] = off
				_outlet[i] = 2
				spot[i] = Vector2(fposmod(p.x, w.voxels()), p.y)
				level[i] = lerpf(s[5], s[6], t)
				land[i] = level[i]
				flow[i] = 0.0
	return land


## The way from a node to another on the shorter side of the planet.
func _gap(a: Vector2, b: Vector2) -> Vector2:
	return Vector2(wrapf(b.x - a.x, -w.voxels() / 2.0, w.voxels() / 2.0), b.y - a.y)


## Whether a line comes too close to a place.
func _touches(a: Vector2, b: Vector2) -> bool:
	for p: Vector2 in [a, b, (a + b) / 2]:
		for box: Rect2i in _places.get(Vector2i(posmod(floori(p.x / SIDE), wide), floori(p.y / SIDE)), []):
			var lap := roundf((p.x - box.get_center().x) / w.voxels()) * w.voxels()
			var r := Rect2(box)
			r.position.x += lap
			if r.has_point(a) or r.has_point(b):
				return true
			var corners := [r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]
			for k in range(4):
				if Geometry2D.segment_intersects_segment(a, b, corners[k], corners[(k + 1) % 4]) != null:
					return true
	return false


## Every node gets the way to run, from the outlets up; then the water gathers on the way down.
func _drain(land: PackedFloat64Array) -> void:
	var heap := Hydrology.Heap.new()
	var closed := PackedByteArray()
	closed.resize(wide * high)
	for i in range(wide * high):
		if _outlet[i]:
			closed[i] = 1
			heap.push(land[i], i)
		elif land[i] == INF:
			closed[i] = 1
	while heap.values.size():
		var now := heap.values[0]
		var i := heap.pop()
		_order.append(i)
		for k in range(8):
			var x := i % wide + Hydrology.NEAR_X[k]
			var y := i / wide + Hydrology.NEAR_Y[k]
			if y < 0 or y >= high:
				continue
			var j := y * wide + posmod(x, wide)
			if closed[j]:
				continue
			if x != i % wide and y != i / wide:             # two creeks never cross
				var a := y * wide + i % wide
				var b := i / wide * wide + posmod(x, wide)
				if to[a] == b or to[b] == a:
					continue
			if _touches(spot[i], spot[i] + _gap(spot[i], spot[j])):
				continue
			closed[j] = 1
			to[j] = i
			heap.push(maxf(land[j], now + Hydrology.EPS), j)
	var least := PackedFloat64Array()
	for i in range(wide * high):
		least.append(maxf(0.0, level[i] - (0.0 if _outlet[i] else (CUT - 1) * World.METERS_PER_Z)))
	for k in range(_order.size() - 1, -1, -1):              # a creek rather cuts into a hill than climb it
		var i := _order[k]
		if to[i] >= 0:
			flow[to[i]] += flow[i]
			if not _outlet[to[i]]:
				level[to[i]] = clampf(level[i], least[to[i]], level[to[i]])
	for i in _order:
		if to[i] >= 0:
			level[i] = maxf(level[i], level[to[i]])


func runs(i: int) -> bool:
	return to[i] >= 0 and flow[i] >= FROM


## Ponds and lakes on the way of the creeks, more of them where the land is wet.
func _widen() -> void:
	var at := w.seeded(["pond"])
	for i in _order:
		if not runs(i) or _outlet[to[i]]:
			continue
		var x := i % wide
		var y := i / wide
		var biome: int = w.f.biome[(y / PER) * w.w + x / PER]
		var often := 2.0 if biome in [Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE, Biomes.TAIGA] else 1.0
		var u := Lattice.point(x, y, 0, at)
		var r := 0.0
		if u < LAKES * often:
			r = 26 + 30 * Lattice.point(x, y, 1, at)
		elif u < (LAKES + PONDS) * often:
			r = 8 + 9 * Lattice.point(x, y, 1, at)
		if r and y > 0 and y < high - 1 and not _crowded(i, r):
			radius[i] = r


## Whether a place, a river or another lake lies where a lake of this size would.
func _crowded(i: int, r: float) -> bool:
	var p := spot[i]
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			var x := posmod(i % wide + dx, wide)
			var j := (i / wide + dy) * wide + x
			if j != i and (_outlet[j] or radius[j]) and _gap(p, spot[j]).length() < r + radius[j] + 2 * CURVE + 20:
				return true
			for box: Rect2i in _places.get(Vector2i(x, i / wide + dy), []):
				var middle := p + _gap(p, box.get_center())
				var inside := (middle - p).abs() - Vector2(box.size) / 2
				if maxf(inside.x, inside.y) < r:
					return true
	return false


static func breadth(much: float) -> float:
	return clampf(1.7 + 1.6 * sqrt(much), 2.0, 7.0)


## What a chunk may see of all this: creeks in the measure of ``Ground._segments``, and ponds as [x, y, radius, level]. ``at``: its corner.
func near(at: Vector2i) -> Array:
	var creeks := []
	var ponds := []
	var half := World.CHUNK / 2.0
	var middle := Vector2(at) + Vector2(half, half)
	var c := Vector2i(floori(middle.x / SIDE), floori(middle.y / SIDE))
	for y in range(maxi(0, c.y - 2), mini(high, c.y + 3)):
		for x in range(c.x - 2, c.x + 3):
			var i := y * wide + posmod(x, wide)
			if not runs(i):
				continue
			var a := middle + _gap(middle, spot[i])
			var b := a + _gap(spot[i], spot[to[i]])
			var width := breadth(flow[i])
			var reach := half * 1.42 + CURVE * 1.42
			if Geometry2D.get_closest_point_to_segment(middle, a, b).distance_to(middle) < reach + width / 2 + BANK:
				creeks.append({"ax": a.x, "ay": a.y, "bx": b.x, "by": b.y, "width": width, "from": level[i], "to": level[to[i]], "placers": [], "levels": falls(i)})
			if radius[i] and middle.distance_to(a) < reach + radius[i] * 1.4 + 12:
				ponds.append([a.x, a.y, radius[i], level[i]])
	return [creeks, ponds]


## The levels of the water along a creek, at the ends of its stretches: it falls as soon as the land does, and cuts only through what is in its way.
func falls(i: int) -> PackedFloat64Array:
	if not _falls.has(i):
		var out := PackedFloat64Array([level[i]])
		var way := _gap(spot[i], spot[to[i]])
		var least := level[to[i]]
		for k in range(1, PARTS):
			var at := _lies(spot[i] + way * k / PARTS)
			var x := posmod(roundi(at.x), w.voxels())
			var y := clampi(roundi(at.y), 0, w.h * World.TILE - 1)
			out.append(clampf((_lie.height(x, y, _lie.corners(x, y)) - 1 - World.Z_SEA + 0.5) * World.METERS_PER_Z, least, maxf(least, out[-1])))
		out.append(least)
		_falls[i] = out
	return _falls[i]


func _lies(bed: Vector2) -> Vector2:
	return lies(w, bed)


## Where a point of the straight line of a bed has gone, since the bed winds.
static func lies(world: World, bed: Vector2) -> Vector2:
	var at := bed
	for _k in range(12):
		at = at.lerp(bed - Ground.bend(world, at.x, at.y), 0.6)
	return at


# --------------------------------------------------------------- fords ----
const ON_LAND := 5                       # from this edition of the world on a ford that would lie in the sea or a lake is moved up the river

var _fords := {}                        # segment -> how far along it its ford lies


## How far along a river segment its ford lies, from 0 to 1, or -1 where there is no land to cross it.
static func ford_at(world: World, s: PackedFloat64Array) -> float:
	var first := 0.25 + 0.5 * Lattice.point(int(s[0] * 2), int(s[1] * 2), int(s[4] * 10), world.seeded(["ford"]))
	if world.edition < ON_LAND:
		return first
	var b := world.brooks
	var key := Array(s)
	if not b._fords.has(key):
		b._fords[key] = -1.0
		for k in range(100):                                 # as near to the first one as may be
			var t := first + (k + 1) / 2 * (1 if k % 2 else -1) / 60.0
			if t > 0.02 and t < 0.98 and ford_works(world, s, t):
				b._fords[key] = t
				break
	return b._fords[key]


## The banks at both sides of a ford: the first columns of dry land.
static func banks(world: World, s: PackedFloat64Array, t: float) -> Array[Vector2]:
	var a := Vector2(s[0], s[1]) * World.TILE
	var b := Vector2(s[2], s[3]) * World.TILE
	var side := (b - a).normalized().orthogonal() * (width(s) / 2 + 2)
	return [lies(world, a.lerp(b, t) + side), lies(world, a.lerp(b, t) - side)]


static func width(s: PackedFloat64Array) -> float:
	return clampf(1.6 * sqrt(s[4]), 3, 40)


## Whether one could wade from bank to bank at a place along a segment: there is a river, no other deep water, and dry land on both sides.
static func ford_works(world: World, s: PackedFloat64Array, t: float) -> bool:
	var a := Vector2(s[0], s[1]) * World.TILE
	var b := Vector2(s[2], s[3]) * World.TILE
	var bed := a.lerp(b, t)
	var at := Vector2i(lies(world, bed))
	if at.y < 0 or at.y >= world.h * World.TILE:
		return false
	var ground := Ground.new(world, floori(float(at.x) / World.CHUNK), at.y / World.CHUNK, [Array(s), t])
	var side := (b - a).normalized().orthogonal()
	var half := width(s) / 2
	var along := (b - a).normalized() * FORD * 0.6
	for shift: Vector2 in [Vector2.ZERO, along, -along]:
		var q := -half - 6
		while q <= half + 6:
			var p := Vector2i(lies(world, bed + shift + side * q).round())
			var col := ground.water_at(p.x, p.y)
			if col[1] or (absf(q) > half + 1.5 and col[0] not in [Ground.DRY, Ground.CREEK]) or (absf(q) < half - 1 and col[0] != Ground.RIVER):
				return false
			q += 1.5
	return true
