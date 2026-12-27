class_name Ground
extends RefCounted
## The surface of one chunk of 48 x 48 columns: height, material, water and plants. See ``worldgen/voxel.py``.
##
## This is what the party walks on. Caves, ore, surface lenses, volcano vents and buildings are not carried over yet, so
## a column that shows one of those in the Python game shows plain ground here. A chunk depends on the world and its place only.

const S := World.CHUNK
const WARP := 110.0

var cx := 0
var cy := 0
var top: Array[String] = []             # material of the ground, in rows
var surface := PackedInt32Array()       # its height
var level := PackedInt32Array()         # height of the water on it, or of the ground
var wet := PackedByteArray()
var ice := PackedByteArray()
var plants := {}                        # Vector2i in the chunk -> species, an entry of the flora table

var _world: World
var _row := 0
var _detail: Array
var _detail_seeds: PackedInt64Array
var _warp: Array
var _warp_x: PackedInt64Array
var _warp_y: PackedInt64Array
var _strata: Array
var _strata_seed: int
var _grove: Array
var _grove_seed: int
var _plant_seed: int
var _species_seed: int
var _segs: Array
var _columns := {}
var _flora := {}


static func scaled(world: World, scale: float) -> Array:
	var period := maxi(1, int(Grid.rint(world.voxels() / scale)))
	return [float(world.voxels()) / period, period]


## The four tiles around a column and their shares; the same for every map.
static func _corners(world: World, gx: int, gy: int) -> Array:
	var u := float(gx) / World.TILE - 0.5
	var v := clampf(float(gy) / World.TILE - 0.5, 0, world.h - 1)
	var y0 := mini(int(v), world.h - 2)
	var xf := floorf(u)
	var fx := u - xf
	var fy := v - y0
	var x0 := posmod(int(xf), world.w)
	var x1 := posmod(int(xf) + 1, world.w)
	return [y0 * world.w + x0, y0 * world.w + x1, (y0 + 1) * world.w + x0, (y0 + 1) * world.w + x1,
		(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy]


static func _between(map: Variant, c: Array) -> float:
	return map[c[0]] * c[4] + map[c[1]] * c[5] + map[c[2]] * c[6] + map[c[3]] * c[7]


func _init(world: World, chunk_x: int, chunk_y: int) -> void:
	cx = chunk_x
	cy = chunk_y
	var n := S * S
	surface.resize(n)
	level.resize(n)
	wet.resize(n)
	ice.resize(n)
	top.resize(n)
	_world = world
	_detail = scaled(world, 96.0)
	_detail_seeds = Lattice.octave_seeds(world.seeded(["detail"]), 5)
	_warp = scaled(world, 220.0)
	_warp_x = Lattice.octave_seeds(world.seeded(["warp_x"]), 3)
	_warp_y = Lattice.octave_seeds(world.seeded(["warp_y"]), 3)
	_strata = scaled(world, 24.0)
	_strata_seed = world.seeded(["strata"])
	_grove = scaled(world, 28.0)
	_grove_seed = world.seeded(["grove"])
	_plant_seed = world.seeded(["plant"])
	_species_seed = world.seeded(["plant_species"])
	_segs = _segments(world, cx * S, cy * S)


## Works out the next rows, until all are done or ``budget`` microseconds have passed. Returns whether the chunk is finished.
func work(budget: int = 1 << 60) -> bool:
	var world := _world
	var f := world.f
	var ox := cx * S
	var oy := cy * S
	var until := Time.get_ticks_usec() + budget
	while _row < S and Time.get_ticks_usec() < until:
		var ly := _row
		_row += 1
		for lx in range(S):
			var i := ly * S + lx
			var gx := ox + lx
			var gy := oy + ly
			var c := _corners(world, gx, gy)
			var rough := clampf(_between(f.slope, c) * 0.25, 12.0, 320.0)
			var fine := Lattice.fbm(gx / _detail[0], gy / _detail[0], 0.0, _detail_seeds, _detail[1]) - 0.5
			var surf := clampi(int(World.Z_SEA + floorf((_between(f.elevation, c) + 2.0 * rough * fine) / World.METERS_PER_Z)), World.Z_MAGMA + 24, World.Z_TOP - 2)
			var wx := (Lattice.fbm(gx / _warp[0], gy / _warp[0], 3.7, _warp_x, _warp[1]) - 0.5) * 2 * WARP
			var wy := (Lattice.fbm(gx / _warp[0], gy / _warp[0], 9.1, _warp_y, _warp[1]) - 0.5) * 2 * WARP
			var tx := posmod(floori((gx + wx) / World.TILE), world.w)
			var ty := clampi(floori((gy + wy) / World.TILE), 0, world.h - 1)
			var tile := ty * world.w + tx
			if not _columns.has(tile):
				_columns[tile] = Geology.column(world, tx, ty)
			var col: Dictionary = _columns[tile]
			var is_lake: bool = f.lake[tile] >= 0
			var ocean := _between(f.ocean, c) > 0.0
			var river := {}
			if _segs.size() and not is_lake and not (ocean and surf < World.Z_SEA):
				river = _river(world, _segs, gx, gy, surf)
			var now := surf
			var water_z := -1
			var stuff := ""
			if river:
				now = river.ground
				if river.channel:
					water_z = river.water
					stuff = "gravel" if river.steep else "sand"
				elif now > surf:
					stuff = "gravel" if river.steep else "silt"
			if is_lake:
				var metres: float = world.lakes[f.lake[tile]].level
				water_z = mini(int(World.Z_SEA + floorf(metres / World.METERS_PER_Z)), now)
				now = water_z - clampi(int(Grid.rint((metres - f.elevation[tile]) / 6.0)), 2, 12)
			if ocean and now < World.Z_SEA:
				water_z = maxi(water_z, World.Z_SEA)
			if stuff == "":
				stuff = _stuff(col, surf, now, gx / _strata[0], gy / _strata[0], _strata_seed, _strata[1])
			surface[i] = now
			top[i] = stuff
			level[i] = maxi(now, water_z)
			if water_z > now:
				if _between(f.temperature, c) < -4 and water_z == now + 1:
					ice[i] = 1
				else:
					wet[i] = 1
			elif not is_lake and not (river and river.channel):
				_sprout(world, i, gx, gy, tile, c)
	return _row == S


## The material at height ``z`` of a column whose untouched ground ends at ``surf``.
static func _stuff(col: Dictionary, surf: int, z: int, sx: float, sy: float, seed_value: int, period: int) -> String:
	if z > surf - col.thick:
		return col.soil
	var rock_top: int = surf - col.thick
	var depth := float(rock_top - z) / maxi(rock_top - World.Z_MAGMA, 1) + (Lattice.noise3(sx, sy, 5.5, seed_value, period) - 0.5) * 0.04
	for k in range(col.rocks.size()):
		if depth < col.upto[k]:
			return col.rocks[k]
	return col.rocks[-1]


## River segments near the chunk, each with its ends in columns, width and levels.
func _segments(world: World, ox: int, oy: int) -> Array:
	var found := {}
	var t := World.TILE
	for ty in range(maxi(0, floori(float(oy) / t) - 1), mini(world.h - 1, (oy + S) / t + 1) + 1):
		for tx in range(floori(float(ox) / t) - 1, (ox + S) / t + 2):
			for seg: PackedFloat64Array in world.segments.get(ty * world.w + posmod(tx, world.w), []):
				found[Array(seg)] = true
	var rows := found.keys()
	rows.sort()
	var out := []
	for s: Array in rows:
		var shift := Grid.rint((ox - s[0] * t) / world.voxels()) * world.voxels()
		out.append({"ax": s[0] * t + shift, "ay": s[1] * t, "bx": s[2] * t + shift, "by": s[3] * t,
			"width": clampf(1.6 * sqrt(s[4]), 3, 40), "from": s[5], "to": s[6]})
	return out


func _river(world: World, segs: Array, gx: int, gy: int, surf: int) -> Dictionary:
	var bend := scaled(world, 70.0)
	var mx := gx + (Lattice.noise3(gx / bend[0], gy / bend[0], 2.2, world.seeded(["meander_x"]), bend[1]) - 0.5) * 60
	var my := gy + (Lattice.noise3(gx / bend[0], gy / bend[0], 8.8, world.seeded(["meander_y"]), bend[1]) - 0.5) * 60
	var edge := INF
	var near := {}
	var along := 0.0
	for s: Dictionary in segs:
		var dx: float = s.bx - s.ax
		var dy: float = s.by - s.ay
		var t := clampf(((mx - s.ax) * dx + (my - s.ay) * dy) / (dx * dx + dy * dy), 0, 1)
		var e: float = sqrt((mx - s.ax - t * dx) ** 2 + (my - s.ay - t * dy) ** 2) - s.width / 2
		if e < edge and e < s.width + 6:
			edge = e
			near = s
			along = t
	if near.is_empty():
		return {}
	var water := World.Z_SEA + floori((near.from + along * (near.to - near.from)) / World.METERS_PER_Z)
	var steep: bool = near.from - near.to > 60
	if edge <= 0:
		return {"channel": true, "water": water, "ground": water - (2 if near.width < 10 else 3), "steep": steep}
	var k := clampf(edge / (near.width + 6), 0, 1)
	k = k * k * (3 - 2 * k)
	return {"channel": false, "ground": int(Grid.rint(water + 1 + (surf - (water + 1)) * k)), "steep": steep}


func _sprout(world: World, i: int, gx: int, gy: int, tile: int, c: Array) -> void:
	var u := Lattice.point(gx, gy, 0, _plant_seed)
	if u > 0.25:                                            # more than any place can bear
		return
	var thick := 0.4 + 1.2 * Lattice.noise3(gx / _grove[0], gy / _grove[0], 4.4, _grove_seed, _grove[1])
	var p_tree := 0.10 * thick * _between(world.f.tree_cover, c) / 100.0
	var p_under := 0.07 * _between(world.f.vegetation, c) / 100.0
	var soil: bool = Tables.of("materials").grounds[top[i]].soil
	var tree := soil and u < p_tree
	if not tree and (u < p_tree or u >= p_tree + p_under):
		return
	if not _flora.has(tile):
		_flora[tile] = _species(world, tile)
	var shares: Array = _flora[tile][0 if tree else 1]
	if not tree and not soil:
		shares = shares.filter(func(s: Array) -> bool: return s[1].kind == "moss")
	if shares.is_empty():
		return
	var sum := 0.0
	for s: Array in shares:
		sum += s[0]
	var pick := Lattice.point(gx, gy, 1, _species_seed) * sum
	var chosen: Dictionary = shares[-1][1]
	for s: Array in shares:
		pick -= s[0]
		if pick < 0:
			chosen = s[1]
			break
	plants[Vector2i(i % S, i / S)] = chosen


## [trees, undergrowth] of a tile, each a list of [share, species], the most common first.
static func _species(world: World, tile: int) -> Array:
	var f := world.f
	var biome: String = Biomes.KEYS[f.biome[tile]]
	var out := [[], []]
	for s: Dictionary in Tables.of("flora"):
		if biome not in s.habitats or f.arcane_flux[tile] < s.min_flux:
			continue
		if s.alignment != null and int(s.alignment) != f.alignment[tile]:
			continue
		if f.temperature[tile] < s.temp[0] or f.temperature[tile] > s.temp[1]:
			continue
		out[0 if s.tree else 1].append([s.weight * (2.0 if s.alignment != null or s.min_flux else 1.0), s])
	for k in range(2):
		var total := 0.0
		var rows := []
		for r: Array in out[k]:
			total += r[0]
			rows.append([-r[0], rows.size(), r[1]])
		rows.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1]))
		out[k] = rows.map(func(r: Array) -> Array: return [Grid.dec(-r[0] / total, 3), r[2]])
	return out
