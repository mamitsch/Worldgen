class_name Ground
extends RefCounted
## The surface of one chunk of 48 x 48 columns: height, material, water and plants. See ``worldgen/voxel.py``.
##
## This is what the party walks on; ``veins.gd`` knows what lies below. Caves and volcano vents are not cut into it, so
## a column that shows one of those in the Python game shows plain ground here. A chunk depends on the world and its place only.

const S := World.CHUNK

var cx := 0
var cy := 0
var top: Array[String] = []             # material of the ground, in rows
var surface := PackedInt32Array()       # its height
var level := PackedInt32Array()         # height of the water on it, or of the ground
var wet := PackedByteArray()
var ice := PackedByteArray()
var raw := PackedInt32Array()           # its height before rivers and lakes shaped it
var tiles := PackedInt32Array()         # the tile whose rock it has
var bed := PackedByteArray()            # 1 where a river laid down the ground of the column, 2 in its channel
var solid := PackedByteArray()          # 1 where rock bars the way; empty for the open land, see ``Below``
var washed := {}                        # Vector2i in the chunk -> mineral in the bed of a river
var plants := {}                        # Vector2i in the chunk -> species, an entry of the flora table

var _world: World
var _row := 0
var _lie: Relief
var _strata: Array
var _strata_seed: int
var _grove: Array
var _grove_seed: int
var _plant_seed: int
var _species_seed: int
var _segs: Array
var _clear := PackedByteArray()         # columns that people keep free of wild plants, or have built on
var _columns := {}
var _flora := {}
var _scrub := {}
var _near: Variant = null               # deposits at the surface


func _init(world: World, chunk_x: int, chunk_y: int) -> void:
	cx = chunk_x
	cy = chunk_y
	var n := S * S
	surface.resize(n)
	level.resize(n)
	wet.resize(n)
	ice.resize(n)
	top.resize(n)
	raw.resize(n)
	tiles.resize(n)
	bed.resize(n)
	_world = world
	_lie = Relief.new(world)
	_strata = Relief.scaled(world, 24.0)
	_strata_seed = world.seeded(["strata"])
	_grove = Relief.scaled(world, 28.0)
	_grove_seed = world.seeded(["grove"])
	_plant_seed = world.seeded(["plant"])
	_species_seed = world.seeded(["plant_species"])
	_segs = _segments(world, cx * S, cy * S)
	_clear.resize(n)
	if world.layout:
		var own := Rect2i(cx * S, cy * S, S, S)
		for st: Layout.Structure in world.layout.in_chunk(Vector2i(cx, cy)):
			if Layout.clears(st):
				var part := st.box.intersection(own)
				for y in range(part.position.y - own.position.y, part.end.y - own.position.y):
					for x in range(part.position.x - own.position.x, part.end.x - own.position.x):
						_clear[y * S + x] = 1


## Works out the next rows, until all are done or ``budget`` microseconds have passed. Returns whether the chunk is finished.
func work(budget: int = 1 << 60) -> bool:
	var world := _world
	var f := world.f
	var ox := cx * S
	var oy := cy * S
	var until := Time.get_ticks_usec() + budget
	if _near == null:
		var low := World.Z_TOP
		var high := 0
		for k: Vector2i in [Vector2i(0, 0), Vector2i(S, 0), Vector2i(0, S), Vector2i(S, S), Vector2i(S / 2, S / 2)]:
			var z := _lie.height(ox + k.x, oy + k.y, _lie.corners(ox + k.x, oy + k.y))
			low = mini(low, z)
			high = maxi(high, z)
		_near = world.veins().around(Vector2i(cx, cy), low - 24, high + 24)
	while _row < S and Time.get_ticks_usec() < until:
		var ly := _row
		_row += 1
		for lx in range(S):
			var i := ly * S + lx
			var gx := ox + lx
			var gy := oy + ly
			var c := _lie.corners(gx, gy)
			var surf := _lie.height(gx, gy, c)
			var tile := _lie.owner(gx, gy)
			if not _columns.has(tile):
				_columns[tile] = Geology.column(world, tile % world.w, tile / world.w)
			var col: Dictionary = _columns[tile]
			var is_lake: bool = f.lake[tile] >= 0
			var ocean := Relief.between(f.ocean, c) > 0.0
			var river := {}
			if _segs.size() and not is_lake and not (ocean and surf < World.Z_SEA):
				river = _river(world, _segs, gx, gy, surf)
			raw[i] = surf
			tiles[i] = tile
			var now := surf
			var water_z := -1
			var stuff := ""
			if river:
				now = river.ground
				if river.channel:
					water_z = river.water
					stuff = "gravel" if river.steep else "sand"
					bed[i] = 2
					var gold := _washed(river.x, river.y)
					if gold:
						stuff = gold
						washed[Vector2i(lx, ly)] = gold
				elif now > surf:
					stuff = "gravel" if river.steep else "silt"
					bed[i] = 1
			if is_lake:
				var metres: float = world.lakes[f.lake[tile]].level
				water_z = mini(int(World.Z_SEA + floorf(metres / World.METERS_PER_Z)), now)
				now = water_z - clampi(int(Grid.rint((metres - f.elevation[tile]) / 6.0)), 2, 12)
			if ocean and now < World.Z_SEA:
				water_z = maxi(water_z, World.Z_SEA)
			if stuff == "":
				stuff = _stuff(col, surf, now, gx / _strata[0], gy / _strata[0], _strata_seed, _strata[1])
				if _near:
					stuff = Veins.mineral(_near, gx, gy, now, surf, stuff)
			surface[i] = now
			top[i] = stuff
			level[i] = maxi(now, water_z)
			if water_z > now:
				if Relief.between(f.temperature, c) < -4 and water_z == now + 1:
					ice[i] = 1
				else:
					wet[i] = 1
			elif not _clear[i] and not is_lake and not (river and river.channel):
				_sprout(world, i, gx, gy, tile, c)
				if Ranks.on:
					_fill(world, i, gx, gy, tile)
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
			"width": clampf(1.6 * sqrt(s[4]), 3, 40), "from": s[5], "to": s[6], "placers": world.veins().placers(s)})
	return out


## What lies in the bed of a river at a place, "" for sand and gravel.
func _washed(mx: float, my: float) -> String:
	for s: Dictionary in _segs:
		for p: Array in s.placers:
			if (mx - s.ax - p[1] * (s.bx - s.ax)) ** 2 + (my - s.ay - p[1] * (s.by - s.ay)) ** 2 <= p[2] ** 2:
				return p[0]
	return ""


func _river(world: World, segs: Array, gx: int, gy: int, surf: int) -> Dictionary:
	var bend := Relief.scaled(world, 70.0)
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
		return {"channel": true, "water": water, "ground": water - (2 if near.width < 10 else 3), "steep": steep, "x": mx, "y": my}
	var k := clampf(edge / (near.width + 6), 0, 1)
	k = k * k * (3 - 2 * k)
	return {"channel": false, "ground": int(Grid.rint(water + 1 + (surf - (water + 1)) * k)), "steep": steep}


func _sprout(world: World, i: int, gx: int, gy: int, tile: int, c: Array) -> void:
	var u := Lattice.point(gx, gy, 0, _plant_seed)
	if u > 0.25:                                            # more than any place can bear
		return
	var thick := 0.4 + 1.2 * Lattice.noise3(gx / _grove[0], gy / _grove[0], 4.4, _grove_seed, _grove[1])
	var p_tree := 0.10 * thick * Relief.between(world.f.tree_cover, c) / 100.0
	var p_under := 0.07 * Relief.between(world.f.vegetation, c) / 100.0
	var soil: bool = Tables.of("materials").grounds[top[i]].soil
	if not soil and not Tables.of("materials").grounds[top[i]].rock:
		return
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
	if not Herbs.missing(chosen, gx, gy, _species_seed):
		plants[Vector2i(i % S, i / S)] = chosen


## Scrub where nothing else grows.
func _fill(world: World, i: int, gx: int, gy: int, tile: int) -> void:
	var u := Lattice.point(gx, gy, 4, _plant_seed)
	if u > Scrub.MOST or plants.has(Vector2i(i % S, i / S)):
		return
	if not _scrub.has(tile):
		_scrub[tile] = Scrub.of_tile(world, tile)
	var here: Array = _scrub[tile]
	var ground: Dictionary = Tables.of("materials").grounds[top[i]]
	if u >= here[0] * 1.6 or not (ground.soil or ground.rock):
		return
	var thick := 0.4 + 1.2 * Lattice.noise3(gx / _grove[0], gy / _grove[0], 4.4, _grove_seed, _grove[1])
	var found: Variant = Scrub.on(here, thick, ground.soil, u, Lattice.point(gx, gy, 5, _species_seed))
	if found != null:
		plants[Vector2i(i % S, i / S)] = found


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
