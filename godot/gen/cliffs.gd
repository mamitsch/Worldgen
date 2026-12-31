class_name Cliffs
extends RefCounted
## Cliffs, terraces of rock and steep mountains. Only in worlds from edition 6 on.
##
## The land is parted into cells of about ``SIDE`` columns, each nearest to a spot of its own. In rugged land most cells are rough: there the
## ground breaks off along lines of equal height, and in the mountains it also rises to a peak. Towards the border of its cell all of that
## fades away, so the borders make a net of valleys and passes that hangs together everywhere: one can always walk around a cliff, and
## whatever lies outside of the rough cells is reached without climbing. Cells that a settlement, a bridge with its path or an arrival
## of travellers touches are calm. Within a rough cell a ledge or a peak may well be out of reach on foot.
##
## ``Ground`` adds ``lift`` to its columns; the stone below moves up with them. Water keeps its level and has walkable banks.

const FROM := 6                         # edition of the world
const SIDE := 112.0                     # columns from the spot of a cell to the next, about
const PASS := 4.0                       # columns to the border of a cell that stay as they were ...
const TAPER := 9.0                      # ... and over which a cliff grows to its full height
const BANK := 2.0                       # the same for the shore of rivers, creeks and ponds
const SHELVES := 7.0
const RISE := 42.0                      # columns from the border at which a mountain has its full height
const WALK := 2                         # levels between two columns that one can walk; more is a cliff. See ``Life.CLIMB``
const GAP := 24.0                       # measure of the noise that breaks cliffs open here and there
const OPEN := 0.33                      # below this there is a gap
const BENDS := [[58.0, 74.0], [17.0, 13.0]]      # measure of the noise that bends the cells, and how far
const CLOSED := 0.4                     # share of the rough cells without gaps
const CROWN := 22.0                      # columns from the border to the wall around a summit ...
const CROWNED := 5.0                    # ... of mountains without gaps that rise at least so many levels
const CALM_BY := 10                     # columns around a settlement that stay calm
const SAMPLE := 12
const ARRIVAL := World.TILE / 2 + World.CELL / 2      # where travellers come into a tile, in both directions
const NEVER := [Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE]
## Slope of the land up to which a row holds, the share of its cells that are rough, levels a cliff falls (least, most), levels from one cliff
## to the next that the land itself rises, levels of a peak (least, most).
const LANDS := [[120.0, 0.12, 4, 5, 9, 0, 0], [450.0, 0.35, 4, 6, 8, 0, 3], [1100.0, 0.55, 5, 7, 8, 4, 10], [INF, 0.8, 5, 8, 7, 8, 18]]


class Cell:
	var at: Vector2
	var rough := false
	var drop := 0                       # levels a cliff falls
	var band := 1.0
	var off := 0.0
	var peak := 0.0
	var closed := false                 # no gaps, and a summit that is reached by climbing only
	var walls: Array = []               # borders to the cells around: [normal, where], see ``_inside``


var w: World
var across := 0                         # cells around the planet
var side := 0.0
var _lie: Relief
var _cells := {}                        # Vector2i -> Cell
var _spots := {}
var _calm := {}                         # cell on the map -> true
var _asked := {}                        # tiles whose places are in ``_calm``
var _sites := {}                        # tile -> its places
var _seed := 0
var _bends := []
var _bend_seeds := []
var _gap: Array
var _gap_seed := 0


static func run(world: World) -> void:
	if world.edition >= FROM:
		world.cliffs = Cliffs.new(world)


func _init(world: World) -> void:
	w = world
	across = maxi(3, roundi(w.voxels() / SIDE))
	side = float(w.voxels()) / across
	_lie = Relief.new(w)
	_seed = w.seeded(["cliffs"])
	for b: Array in BENDS:
		_bends.append(Relief.scaled(w, b[0]))
		_bend_seeds += [w.seeded(["cliff bend", _bends.size(), "x"]), w.seeded(["cliff bend", _bends.size(), "y"])]
	_gap = Relief.scaled(w, GAP)
	_gap_seed = w.seeded(["cliff gaps"])
	for s in w.sites:
		_sites.get_or_add(Vector2i(s.x, s.y), []).append(s)


# ------------------------------------------------------------- the cells ----
func _spot(c: Vector2i) -> Vector2:
	if not _spots.has(c):
		var x := posmod(c.x, across)
		_spots[c] = Vector2(c.x + 0.15 + 0.7 * Lattice.point(x, c.y, 0, _seed), c.y + 0.15 + 0.7 * Lattice.point(x, c.y, 1, _seed)) * side
	return _spots[c]


## Where a column counts as, so that the borders of the cells wind.
func bent(p: Vector2) -> Vector2:
	var out := p
	for k in range(2):
		var x: float = p.x / _bends[k][0]
		var y: float = p.y / _bends[k][0]
		out += Vector2(Lattice.noise3(x, y, 2.5, _bend_seeds[2 * k], _bends[k][1]) - 0.5, Lattice.noise3(x, y, 7.5, _bend_seeds[2 * k + 1], _bends[k][1]) - 0.5) * BENDS[k][1]
	return out


## The cell of a place that is ``bent`` already.
func owner(p: Vector2) -> Vector2i:
	var c := Vector2i((p / side).floor())
	var best := c
	var least := INF
	for y in range(c.y - 1, c.y + 2):
		for x in range(c.x - 1, c.x + 2):
			var far := _spot(Vector2i(x, y)).distance_squared_to(p)
			if far < least:
				least = far
				best = Vector2i(x, y)
	return best


func cell(c: Vector2i) -> Cell:
	if not _cells.has(c):
		_cells[c] = _make(c)
	return _cells[c]


func _make(c: Vector2i) -> Cell:
	var out := Cell.new()
	out.at = _spot(c)
	var tile := Vector2i((out.at / World.TILE).floor())
	if tile.y < 0 or tile.y >= w.h:
		return out
	var on_map := Vector2i(posmod(c.x, across), c.y)
	var i := tile.y * w.w + posmod(tile.x, w.w)
	var row: Array = LANDS[LANDS.find_custom(func(r: Array) -> bool: return w.f.slope[i] < r[0])]
	if w.f.biome[i] == Biomes.MOUNTAIN:
		row = LANDS[-1]
	var u := func(k: int) -> float: return Lattice.point(on_map.x, on_map.y, 2 + k, _seed)
	if w.f.biome[i] in NEVER or u.call(0) >= row[1] or _is_calm(on_map, tile):
		return out
	out.rough = true
	out.drop = row[2] + int(u.call(1) * (row[3] - row[2] + 1))
	out.band = row[4] + 2.0 * u.call(2)
	out.off = u.call(3) * out.band
	out.peak = 0.0 if _watered(out.at) else row[5] + u.call(4) * (row[6] - row[5])
	out.closed = u.call(5) < CLOSED
	for y in range(-2, 3):
		for x in range(-2, 3):
			if x or y:
				var gap := _spot(c + Vector2i(x, y)) - out.at
				if gap.length() < side * 2:
					out.walls.append([gap.normalized(), gap.length() / 2])
	return out


## Whether people live or arrive in a cell.
func _is_calm(c: Vector2i, tile: Vector2i) -> bool:
	for y in range(tile.y - 1, tile.y + 2):
		for x in range(tile.x - 1, tile.x + 2):
			var t := Vector2i(posmod(x, w.w), y)
			if y >= 0 and y < w.h and not _asked.has(t):
				_asked[t] = true
				_settle(t)
	return _calm.has(c)


func _keep(p: Vector2) -> void:
	var c := owner(bent(p))
	_calm[Vector2i(posmod(c.x, across), c.y)] = true


func _settle(t: Vector2i) -> void:
	_keep(Vector2(t * World.TILE + Vector2i.ONE * ARRIVAL))
	for s: Records.Site in _sites.get(t, []):
		_keep(Vector2(t * World.TILE + Vector2i.ONE * (World.TILE / 2)))
		if s.rx < 0:
			continue
		var n := maxi(1, s.extent) * World.CHUNK
		var box := Rect2i(s.rx * World.CHUNK, s.ry * World.CHUNK, n, n).grow(CALM_BY)
		for y in range(0, box.size.y + SAMPLE, SAMPLE):
			for x in range(0, box.size.x + SAMPLE, SAMPLE):
				_keep(Vector2(box.position + Vector2i(mini(x, box.size.x), mini(y, box.size.y))))
	for p: Vector2i in w.trial.stairs.values() if w.trial else []:
		if p / World.TILE == t:
			_keep(p)
	var b := w.bridges.in_tile(t.y * w.w + t.x) if w.bridges else null
	if b:
		for p in b.path:
			_keep(p)
		_keep(b.near)
		_keep(b.far)


## Whether a river or creek runs through the middle of a cell: it would cut its mountain in two.
func _watered(p: Vector2) -> bool:
	const NEAR := 50.0
	var hit := func(a: Vector2, b: Vector2) -> bool: return Geometry2D.get_closest_point_to_segment(p, a, b).distance_to(p) < NEAR
	var tile := Vector2i((p / World.TILE).floor())
	for y in range(maxi(0, tile.y - 1), mini(w.h, tile.y + 2)):
		for x in range(tile.x - 1, tile.x + 2):
			for s: PackedFloat64Array in w.segments.get(y * w.w + posmod(x, w.w), []):
				var lap := roundf((p.x / World.TILE - s[0]) / w.w) * w.w
				if hit.call(Vector2(s[0] + lap, s[1]) * World.TILE, Vector2(s[2] + lap, s[3]) * World.TILE):
					return true
	if w.brooks:
		var c := Vector2i((p / Brooks.SIDE).floor())
		for y in range(maxi(0, c.y - 1), mini(w.brooks.high, c.y + 2)):
			for x in range(c.x - 1, c.x + 2):
				var i := y * w.brooks.wide + posmod(x, w.brooks.wide)
				if w.brooks.runs(i):
					var a := p + w.brooks._gap(p, w.brooks.spot[i])
					if hit.call(a, a + w.brooks._gap(w.brooks.spot[i], w.brooks.spot[w.brooks.to[i]])):
						return true
	return false


## Columns from a place to the border of its cell.
static func _inside(c: Cell, p: Vector2) -> float:
	var off := p - c.at
	var out := INF
	for wall: Array in c.walls:
		out = minf(out, wall[1] - off.dot(wall[0]))
	return out


# ------------------------------------------------------------- the ground ----
## Whether the ground of a column may be changed: where it is not, one gets on foot. ``at`` may be on any lap around the planet.
func rough(at: Vector2i) -> bool:
	var p := bent(Vector2(posmod(at.x, w.voxels()), at.y))
	var c := cell(owner(p))
	return c.rough and _inside(c, p) > PASS


## Whether any cell near a chunk is rough; quick.
func near(chunk: Vector2i) -> bool:
	for y: int in [0, World.CHUNK / 2, World.CHUNK - 1]:
		for x: int in [0, World.CHUNK / 2, World.CHUNK - 1]:
			if cell(owner(bent(Vector2(chunk * World.CHUNK + Vector2i(x, y))))).rough:
				return true
	return false


## Levels the ground of a dry column rises. ``edge``: columns to the shore of a river, creek or pond, INF where none is near.
func lift(gx: int, gy: int, corners: Array, edge: float = INF) -> int:
	var p := bent(Vector2(gx, gy))
	var c := cell(owner(p))
	if not c.rough:
		return 0
	var inside := _inside(c, p) - PASS
	if inside <= 0 or edge <= BANK:
		return 0
	var shore := clampf((edge - BANK) / SHELVES, 0, 1)
	var grain := Lattice.noise3(gx / _gap[0], gy / _gap[0], 0.5, _gap_seed, _gap[1])
	var hill := c.peak * smoothstep(0, RISE, inside) * shore * (0.7 + 0.6 * Lattice.noise3(gx / _bends[0][0], gy / _bends[0][0], 4.5, _gap_seed, _bends[0][1]))
	var much := smoothstep(0, TAPER, inside) * shore
	if not c.closed:
		much *= smoothstep(OPEN, OPEN + 0.12, grain)
	var high := _lie.smooth(gx, gy, corners) + hill
	var past := fposmod(high - c.off, c.band) / c.band      # how far above the last cliff: right above it the ground is highest over the old
	if c.closed and c.peak >= CROWNED and inside > CROWN:    # a wall all around the summit
		hill += c.drop * shore
	return roundi(hill + much * c.drop * (1 - past))
