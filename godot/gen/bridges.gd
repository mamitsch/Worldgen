class_name Bridges
extends RefCounted
## Bridges over the rivers, one for every city, town and village with a river in its tile, and the path that leads to it.
##
## A bridge lies where the river comes nearest to the place, runs straight to the east or to the south, and is as long as the river is
## wide there. It changes no ground, so journeys from before have them too, only the worlds of the comparisons (edition 0) do not.
## ``Ground.over`` and ``Ground.trail`` mark its columns and those of its path. Each is worked out when somebody first asks for it.

const HALF := 1                         # columns to both sides of its middle
const LONGEST := 45                     # columns from the middle of a river to its bank along a bridge
const BEYOND := 4                       # columns behind its ends that have to be dry
const FROM_FORD := 18.0                 # columns to the next ford: a bridge beside one would help nobody
const APART := 6                        # columns between two places it may stand at
const UP_AND_DOWN := 3                  # of these up and down the river from it, where the river has to be deep as well
const BOWS := [0, 12, -12, 25, -25, 45, -45, 70, -70]     # columns a path swings aside to stay dry
const TRIES := 12                       # places for a bridge that are given up because no dry path leads there
const RANKED := ["city", "town", "village"]


class Bridge:
	var site: Records.Site
	var box: Rect2i                     # its columns, with one row of the bank at each end
	var along := 0                      # 0: it runs to the east, 1: to the south
	var level := 0                      # the ground of the banks, one above the water
	var near: Vector2i                  # its end on the side of the place, a column on the bank ...
	var far: Vector2i                   # ... and the other
	var path := PackedVector2Array()    # from the place to the near end


	func called() -> String:
		return "the bridge of " + site.name


	func middle() -> Vector2i:
		return (near + far) / 2


	## How high the deck is above the banks, in levels, at a place along it from 0 to 1.
	func arch(share: float) -> float:
		return clampf(box.size[along] * 0.09, 0.6, 1.9) * sin(PI * clampf(share, 0, 1))


	func stone() -> bool:
		return site.rank == "city"


var w: World
var _of := {}                           # tile -> its bridge or null


static func run(world: World) -> void:
	if world.edition > 0:
		world.bridges = Bridges.new(world)


func _init(world: World) -> void:
	w = world


## The bridge in a tile, or null.
func in_tile(tile: int) -> Bridge:
	if not _of.has(tile):
		_of[tile] = _build(tile)
	return _of[tile]


## The bridge whose deck or path may lie on a chunk of the map, or null.
func near_chunk(chunk: Vector2i) -> Bridge:
	return null if chunk.y < 0 or chunk.y >= w.h * 16 else in_tile(chunk.y / 16 * w.w + chunk.x / 16)


## The bridge on a column of the world, or null.
func at(gx: int, gy: int) -> Bridge:
	var spot := Vector2i(posmod(gx, w.voxels()), gy)
	var b := near_chunk(Vector2i(spot.x / World.CHUNK, floori(float(spot.y) / World.CHUNK)))
	return b if b and b.box.has_point(spot) else null


func all() -> Array:
	return w.segments.keys().map(in_tile).filter(func(b: Bridge) -> bool: return b != null)


# ------------------------------------------------------------- where ----
func _build(tile: int) -> Bridge:
	var site := w.layout.site_in(tile)
	if site == null or not site.stands() or site.rank not in RANKED or site.rx < 0 or not w.segments.has(tile):
		return null
	var land := Rect2i(Vector2i(tile % w.w, tile / w.w) * World.TILE, Vector2i.ONE * World.TILE)
	var home := Rect2i(site.rx * World.CHUNK, site.ry * World.CHUNK, maxi(1, site.extent) * World.CHUNK, maxi(1, site.extent) * World.CHUNK)
	var inside := land.grow(-8)
	var spots := []                                         # [distance, column, others up and down the river], the nearest to the place first
	var fords := []
	for s: PackedFloat64Array in w.segments[tile]:
		var a := Vector2(s[0], s[1]) * World.TILE
		var b := Vector2(s[2], s[3]) * World.TILE
		var lap := roundf((land.get_center().x - a.x) / w.voxels()) * w.voxels()
		a.x += lap
		b.x += lap
		if w.brooks:
			var t := Brooks.ford_at(w, s)
			if t >= 0:
				fords.append(Brooks.lies(w, a.lerp(b, t)))
		var n := maxi(2, int(a.distance_to(b) / APART))
		var line := range(n + 1).map(func(k: int) -> Vector2: return Brooks.lies(w, a.lerp(b, float(k) / n)))
		for k in range(UP_AND_DOWN, n + 1 - UP_AND_DOWN):
			var p: Vector2 = line[k]
			if inside.has_point(Vector2i(p)):
				spots.append([_gap(home, p), Vector2i(p), Vector2i(line[k - UP_AND_DOWN]), Vector2i(line[k + UP_AND_DOWN])])
	spots.sort()
	var probes := {}
	var first: Bridge = null                                # its path ends at some water
	var tries := 0
	for spot: Array in spots:
		if fords.any(func(f: Vector2) -> bool: return f.distance_to(spot[1]) < FROM_FORD):
			continue
		var chunk: Vector2i = spot[1] / World.CHUNK
		_probe(probes, chunk)
		if [spot[2], spot[3]].any(func(p: Vector2i) -> bool: return not probes[chunk].water_at(p.x, p.y)[1]):
			continue                                        # at its spring, or where a creek runs into it, one can walk around or wade
		var along := (spot[3] - spot[2] as Vector2i).abs()
		var across := 1 if along.x >= along.y else 0
		var b := _span(probes[chunk], spot[1], across)
		if b == null or not inside.encloses(b.box) or b.box.grow(2).intersects(home) or _built_on(site, b.box.grow(2)):
			continue
		b.site = site
		if _path(b, home, probes):
			return b
		first = first if first else b
		tries += 1
		if tries == TRIES:
			break
	return first


func _probe(probes: Dictionary, chunk: Vector2i) -> Ground:
	if not probes.has(chunk):
		probes[chunk] = Ground.new(w, chunk.x, chunk.y, [[], -1.0])
	return probes[chunk]


static func _gap(box: Rect2i, p: Vector2) -> float:
	return p.distance_to(p.clamp(Vector2(box.position), Vector2(box.end)))


func _built_on(site: Records.Site, box: Rect2i) -> bool:
	return w.layout.of(site).any(func(st: Layout.Structure) -> bool: return st.level == 0 and st.box.intersects(box))


## A bridge over the river at a column, from bank to bank, or null where none can stand.
func _span(ground: Ground, at_: Vector2i, along: int) -> Bridge:
	var mid := ground.water_at(at_.x, at_.y)
	if mid[0] != Ground.RIVER or not mid[1]:
		return null
	var out := Bridge.new()
	out.along = along
	out.level = mid[2] + 1
	var way := Vector2i(1, 0) if along == 0 else Vector2i(0, 1)
	var side := Vector2i(way.y, way.x)
	var ends: Array[int] = []
	for turn: int in [-1, 1]:
		var k := 0
		while true:
			k += 1
			if k > LONGEST:
				return null
			var dry := true
			for lane in range(-HALF, HALF + 1):
				var p := at_ + way * k * turn + side * lane
				var col := ground.water_at(p.x, p.y)
				dry = dry and col[0] == Ground.DRY
				if col[0] in [Ground.SEA, Ground.LAKE, Ground.POND] or (col[0] != Ground.DRY and absi(col[2] - mid[2]) > 1):
					return null
			if dry:
				break
		for more in range(BEYOND + 1):
			var p := at_ + way * (k + more) * turn
			var col := ground.water_at(p.x, p.y)
			if col[0] != Ground.DRY or (more == 0 and absi(col[3] - out.level) > 1):
				return null
		ends.append(k)
	out.near = at_ - way * ends[0]
	out.far = at_ + way * ends[1]
	out.box = Rect2i(out.near - side * HALF, Vector2i.ONE + way * (ends[0] + ends[1]) + side * 2 * HALF)
	return out


## The path from the nearest gate of the place, or from its edge, to the end of its bridge that lies nearer. Whether one can
## walk all of it; otherwise only what is dry before the bridge is left of it.
func _path(b: Bridge, home: Rect2i, probes: Dictionary) -> bool:
	var from := [home]
	for kind: int in [Layout.YARD, Layout.GATE]:            # gates count for more
		var found := w.layout.of(b.site).filter(func(st: Layout.Structure) -> bool: return st.kind == kind and st.level == 0)
		if found:
			from = found.map(func(st: Layout.Structure) -> Rect2i: return st.box)
	var start := func(end: Vector2i) -> Vector2:
		var spots := from.map(func(box: Rect2i) -> Vector2: return Vector2(end).clamp(Vector2(box.position), Vector2(box.end - Vector2i.ONE)))
		return Records.smallest(spots, func(p: Vector2) -> float: return p.distance_to(end))
	if start.call(b.far).distance_to(b.far) < start.call(b.near).distance_to(b.near):
		var other := b.near
		b.near = b.far
		b.far = other
	var a: Vector2 = start.call(b.near)
	var out := Vector2(b.near - b.far).normalized() * 4      # it leaves the bridge straight on
	var z := Vector2(b.near) + out
	var n := maxi(1, int(a.distance_to(z) / 6))
	var side := (z - a).normalized().orthogonal()
	var wave := minf(5.0, a.distance_to(z) / 14)
	var best := PackedVector2Array()
	for bow: int in BOWS:
		if absi(bow) > a.distance_to(z) / 2:
			break
		var line := PackedVector2Array()
		for k in range(n + 1):
			var u := float(k) / n
			line.append(a.lerp(z, u) + side * sin(PI * u) * (wave * sin(u * 7 + b.site.id) + bow))
		line.append(Vector2(b.near))
		var k := line.size() - 1
		while k > 0 and _dry(line[k - 1], probes) and _dry(line[k].lerp(line[k - 1], 0.5), probes):
			k -= 1
		if best.is_empty() or line.size() - k > best.size():
			best = line.slice(k)
		if k == 0:
			break
	b.path = best
	return best.size() == n + 2


## Whether one can walk over a place of a path. Within the town its layout sees to that.
func _dry(p: Vector2, probes: Dictionary) -> bool:
	var at_ := Vector2i(p.round())
	if at_.y < 0 or at_.y >= w.h * World.TILE:
		return false
	return w.layout.at(at_.x, at_.y) != null or not _probe(probes, Vector2i((Vector2(at_) / World.CHUNK).floor())).water_at(at_.x, at_.y)[1]


## Marks what lies on a chunk of the map: 1 for a deck in ``over``, 1 for a path in ``trail``, 1 in ``clear`` where nothing may grow.
func mark(chunk: Vector2i, over: PackedByteArray, trail: PackedByteArray, clear: PackedByteArray) -> bool:
	var b := near_chunk(chunk)
	if b == null:
		return false
	const S := World.CHUNK
	var own := Rect2i(chunk * S, Vector2i(S, S))
	var any := false
	var part := b.box.intersection(own)
	for y in range(part.position.y, part.end.y):
		for x in range(part.position.x, part.end.x):
			over[(y - own.position.y) * S + x - own.position.x] = 1
			any = true
	part = b.box.grow(2).intersection(own)                   # reeds and bushes there would hide it
	for y in range(part.position.y, part.end.y):
		for x in range(part.position.x, part.end.x):
			clear[(y - own.position.y) * S + x - own.position.x] = 1
	for k in range(1, b.path.size()):
		if not Rect2(own).grow(3).intersects(Rect2(b.path[k - 1], Vector2.ZERO).expand(b.path[k]).grow(1)):
			continue
		var n := int(b.path[k].distance_to(b.path[k - 1]) * 1.5) + 1
		for i in range(n + 1):
			var p := Vector2i(b.path[k - 1].lerp(b.path[k], float(i) / n).round())
			for d: Vector2i in [Vector2i.ZERO, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.ONE]:
				if own.has_point(p + d):
					trail[(p.y + d.y - own.position.y) * S + p.x + d.x - own.position.x] = 1
					any = true
	return any
