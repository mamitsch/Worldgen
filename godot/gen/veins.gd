class_name Veins
extends RefCounted
## What lies in the ground: veins, clusters and pockets of ore and gems, beds of clay and salt at the surface, and what rivers wash out.
## See ``worldgen/voxel.py``. Everything follows from the world, so nothing is stored but what was worked out already.
##
##     var near := veins.around(Vector2i(cx, cy), low, high)      # the deposits that touch a chunk between two heights
##     Veins.mineral(near, gx, gy, z, surf, "granite")            # what is there instead of granite

const CELL := Vector3i(64, 64, 32)       # each is asked for deposits of its own ...
const BED := 64                          # ... and each of these for a bed at the surface
const SPIRE := 192
const S := World.CHUNK
const REACH := 40                        # heights a deposit extends from its cell at most


class Deposit:
	var mineral: String
	var form: String                    # vein, cluster, pocket, lens, spire
	var points: Array                   # of Vector3s in 64 bits: [x, y, z]
	var radii: Array
	var replaces: Array                 # the rocks it can take the place of
	var low: Array                      # corners of the box around it
	var high: Array

	func close() -> Deposit:
		var r: float = radii.max() + 1
		for a in range(3):
			var all := points.map(func(p: Array) -> float: return p[a])
			low.append(all.min() - r)
			high.append(all.max() + r)
		return self

	func holds(x: float, y: float, z: float) -> bool:
		if points.size() == 1:
			return ((x - points[0][0]) / radii[0]) ** 2 + ((y - points[0][1]) / radii[1]) ** 2 + ((z - points[0][2]) / radii[2]) ** 2 <= 1.0
		for k in range(points.size() - 1):
			var a: Array = points[k]
			var b: Array = points[k + 1]
			var dx: float = b[0] - a[0]
			var dy: float = b[1] - a[1]
			var dz: float = b[2] - a[2]
			var t := clampf(((x - a[0]) * dx + (y - a[1]) * dy + (z - a[2]) * dz) / (dx * dx + dy * dy + dz * dz), 0, 1)
			if (x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2 + (z - a[2] - t * dz) ** 2 <= radii[0] ** 2:
				return true
		return false

	func moved(by: float) -> Deposit:
		if by == 0:
			return self
		var d := Deposit.new()
		d.mineral = mineral
		d.form = form
		d.points = points.map(func(p: Array) -> Array: return [p[0] + by, p[1], p[2]])
		d.radii = radii
		d.replaces = replaces
		return d.close()


var w: World
var _lie: Relief
var _minerals: Array
var _cells := {}
var _beds := {}
var _spires := {}
var _columns := {}
var _strata: Array
var _strata_seed: int
var _district: Array
var _district_seeds: PackedInt64Array
var _bend: Array
var _bend_seeds: Array
var _caves := []
var _magma: Array
var _magma_seed: int


func _init(world: World) -> void:
	w = world
	_lie = Relief.new(w)
	_minerals = Tables.of("veins").minerals
	_strata = Relief.scaled(w, 24.0)
	_strata_seed = w.seeded(["strata"])
	_district = Relief.scaled(w, 700.0)
	_district_seeds = Lattice.octave_seeds(w.seeded(["district"]), 2)
	_bend = Relief.scaled(w, 70.0)
	_bend_seeds = [w.seeded(["meander_x"]), w.seeded(["meander_y"])]
	_magma = Relief.scaled(w, 40.0)
	_magma_seed = w.seeded(["magma"])
	for c: Array in w.caverns:
		_caves.append({"id": c[0], "deep": c[1], "half": c[2] / 2.0, "open": 0.6 - 0.22 * c[3], "lie": Relief.scaled(w, 120.0), "way": Relief.scaled(w, c[4]),
			"scale": Relief.scaled(w, c[4])[0], "seeds": Lattice.octave_seeds(w.seeded(["cavern", c[0]]), 3), "lie_seed": w.seeded(["cav_z"])})


func _column(tile: int) -> Dictionary:
	if not _columns.has(tile):
		_columns[tile] = Geology.column(w, tile % w.w, tile / w.w)
	return _columns[tile]


# ------------------------------------------------------- at a place ----
## The deposits that touch a chunk between two heights, in the order in which they were laid down.
func around(chunk: Vector2i, low: int, high: int) -> Array:
	var ox := chunk.x * S
	var oy := chunk.y * S
	var out := []
	var wide := w.voxels() / CELL.x
	var seen := {}
	var add := func(d: Deposit) -> void:
		var near := d.moved(Grid.rint((ox - d.points[0][0]) / w.voxels()) * w.voxels())
		if near.high[0] >= ox and near.low[0] < ox + S and near.high[1] >= oy and near.low[1] < oy + S and near.high[2] >= low and near.low[2] <= high:
			out.append(near)
	for x in range(floori(float(ox) / CELL.x) - 1, floori(float(ox + S - 1) / CELL.x) + 2):
		for y in range(floori(float(oy) / CELL.y) - 1, floori(float(oy + S - 1) / CELL.y) + 2):
			for z in range(maxi(0, floori(float(low - REACH) / CELL.z)), mini(World.Z_TOP / CELL.z, (high + REACH) / CELL.z) + 1):
				var cell := Vector3i(posmod(x, wide), y, z)
				if not seen.has(cell):
					seen[cell] = true
					for d: Deposit in _cell(cell):
						add.call(d)
	if low < World.Z_MAGMA + 50:
		for x in range(floori((ox - 8) / float(SPIRE)), floori((ox + S + 8) / float(SPIRE)) + 1):
			for y in range(floori((oy - 8) / float(SPIRE)), floori((oy + S + 8) / float(SPIRE)) + 1):
				var d := _spire(Vector2i(posmod(x, maxi(1, w.voxels() / SPIRE)), y))
				if d:
					add.call(d)
	seen.clear()
	for x in range(floori((ox - 14) / float(BED)), floori((ox + S + 14) / float(BED)) + 1):
		for y in range(floori((oy - 14) / float(BED)), floori((oy + S + 14) / float(BED)) + 1):
			var cell := Vector2i(posmod(x, w.voxels() / BED), y)
			if not seen.has(cell):
				seen[cell] = true
				var d := _bed(cell)
				if d:                                       # it follows the ground, however steep
					var near := d.moved(Grid.rint((ox - d.points[0][0]) / w.voxels()) * w.voxels())
					if near.high[0] >= ox and near.low[0] < ox + S and near.high[1] >= oy and near.low[1] < oy + S:
						out.append(near)
	return out


## What is in the place of ``stuff`` at a height. ``surf``: where the ground ends, before any river cut into it.
static func mineral(near: Array, gx: int, gy: int, z: int, surf: int, stuff: String) -> String:
	for d: Deposit in near:
		match d.form:
			"lens":
				if z <= surf and _firm(stuff):
					var r2: float = ((gx - d.points[0][0]) / d.radii[0]) ** 2 + ((gy - d.points[0][1]) / d.radii[1]) ** 2
					if r2 < 1.0 and z > surf - ceili(d.radii[2] * sqrt(1.0 - r2)):
						stuff = d.mineral
			"spire":
				if d.holds(gx, gy, z):
					stuff = d.mineral
			_:
				if stuff in d.replaces and z >= d.low[2] and z <= d.high[2] and gx >= d.low[0] and gx <= d.high[0] and gy >= d.low[1] and gy <= d.high[1] and d.holds(gx, gy, z):
					stuff = d.mineral
	return stuff


static func _firm(stuff: String) -> bool:
	var g: Dictionary = Tables.of("materials").grounds[stuff]
	return g.soil or g.rock


## Nothing can be dug where there is a cave, molten rock or the throat of a volcano.
func is_open(gx: int, gy: int, z: int, surf: int, soil: bool) -> bool:
	if z <= World.Z_MAGMA + 5 and (z < 2 or z <= World.Z_MAGMA + int(Grid.rint((Lattice.noise3(gx / _magma[0], gy / _magma[0], 1.5, _magma_seed, _magma[1]) - 0.5) * 8))):
		return true
	if z <= surf - 2:
		for v: Dictionary in w.volcanoes:
			var x: float = (v.x + 0.5) * World.TILE
			x += Grid.rint((gx - x) / w.voxels()) * w.voxels()
			if (gx - x) ** 2 + (gy - (v.y + 0.5) * World.TILE) ** 2 <= 81:
				return true
	if soil or z >= surf - 8:
		return false
	for c: Dictionary in _caves:
		var centre: float = World.Z_SEA - c.deep + 0.25 * maxi(0, surf - World.Z_SEA) + (Lattice.noise3(gx / c.lie[0], gy / c.lie[0], c.id * 7.3, c.lie_seed, c.lie[1]) - 0.5) * 12
		var band: float = 1 - absf(z - centre) / c.half
		if band > 0 and Lattice.fbm(gx / c.way[0], gy / c.way[0], z / (c.scale * 0.45) + c.id * 31.0, c.seeds, c.way[1]) * (0.55 + 0.45 * band) > c.open:
			return true
	return false


# --------------------------------------------------- how it got there ----
func _cell(cell: Vector3i) -> Array:
	if _cells.has(cell):
		return _cells[cell]
	var out := []
	_cells[cell] = out
	var rng := w.rng(["deposit", cell.x, cell.y, cell.z])
	var tries: float = Tables.of("veins").attempts
	var n := int(tries) + int(rng.random() < tries - int(tries))
	var spots := []
	for _k in range(n):
		var x := cell.x * CELL.x + rng.below(CELL.x)
		var y := cell.y * CELL.y + rng.below(CELL.y)
		spots.append(Vector3i(x, y, cell.z * CELL.z + rng.below(CELL.z)))
	for k in range(n):
		var d := _lay(cell, k, spots[k])
		if d:
			out.append(d)
	return out


## Whether something formed at a place, and what.
func _lay(cell: Vector3i, k: int, at: Vector3i) -> Deposit:
	if at.z <= World.Z_MAGMA + 4:
		return null
	var surf := _lie.height(at.x, at.y, _lie.corners(at.x, at.y))
	if at.z > surf:
		return null
	var tile := _lie.owner(at.x, at.y)
	var col := _column(tile)
	if at.z > surf - col.thick:
		return null
	var top: int = surf - col.thick
	var sx: float = at.x / _strata[0]
	var sy: float = at.y / _strata[0]
	var host := Ground._stuff(col, surf, at.z, sx, sy, _strata_seed, _strata[1])
	var deep := float(top - at.z) / maxi(top - World.Z_MAGMA, 1) + (Lattice.noise3(sx, sy, 5.5, _strata_seed, _strata[1]) - 0.5) * 0.04
	var volc: float = w.f.volcanism[tile] / 100.0
	var stress := clampf(w.f.stress[tile], 0, 1)
	var flux: float = w.f.arcane_flux[tile]
	var setting := {"volcanic": volc, "orogenic": stress, "tectonic": maxf(volc, stress)}
	var could := []
	var total := 0.0
	for m: Dictionary in _minerals:
		if not m.hosts.has(host) or flux < m.min_flux or (m.alignment != null and int(m.alignment) != w.f.alignment[tile]):
			continue
		var off: float = m.depth[0] - deep if deep < m.depth[0] else deep - m.depth[1] if deep > m.depth[1] else 0.0
		var fits: float = m.hosts[host][1] * maxf(0.06, 1.0 - off / 0.12)
		if m.affinity:
			fits *= 0.3 + 1.6 * setting[m.affinity]
		if m.arcane:
			fits *= 1 + (flux - m.min_flux) / 40.0
		var here := clampf(1.0 + 4.0 * (Lattice.fbm(at.x / _district[0], at.y / _district[0], m.id * 3.3, _district_seeds, _district[1]) - 0.5), 0.1, 2.4)
		could.append([m, minf(0.6, m.rate * fits * here)])
		total += could[-1][1]
	var r := w.rng(["deposit_shape", cell.x, cell.y, cell.z, k])
	var u := r.random() * maxf(1.0, total)
	if u >= total:
		return null
	var chosen: Dictionary = could[-1][0]
	for c: Array in could:
		u -= c[1]
		if u < 0:
			chosen = c[0]
			break
	var d := Deposit.new()
	d.mineral = chosen.key
	d.form = chosen.hosts[host][0]
	d.replaces = chosen.replaces
	d.points = [[float(at.x), float(at.y), float(at.z)]]
	match d.form:
		"vein":
			var p: Array = d.points[0]
			var way := r.uniform(0, 6.2832)
			var dip := r.uniform(-0.25, 0.25)
			for _k in range(r.randint(2, 3)):
				var far := r.uniform(8, 19)
				way += r.uniform(-0.6, 0.6)
				p = [p[0] + cos(way) * far, p[1] + sin(way) * far, p[2] + dip * far]
				d.points.append(p.map(func(v: float) -> float: return Grid.dec(v, 2)))
			var thick := Grid.dec(r.uniform(0.9, 1.7), 2)
			d.radii = [thick, thick, thick]
		"cluster":
			for span: Array in [[4, 9], [4, 9], [2, 4.5]]:
				d.radii.append(Grid.dec(r.uniform(span[0], span[1]), 2))
		_:
			var round_ := Grid.dec(r.uniform(1.2, 2.3), 2)
			d.radii = [round_, round_, round_]
	return d.close()


func _spire(cell: Vector2i) -> Deposit:
	if not _spires.has(cell):
		_spires[cell] = null
		var rng := w.rng(["spire", cell.x, cell.y])
		if rng.random() <= Tables.of("veins").spires:
			var d := Deposit.new()
			d.mineral = "adamantine"
			d.form = "spire"
			var x := float(cell.x * SPIRE + 8 + rng.below(SPIRE - 16))
			var y := float(cell.y * SPIRE + 8 + rng.below(SPIRE - 16))
			var top := float(World.Z_MAGMA + rng.randint(22, 44))
			var thick := Grid.dec(rng.uniform(2.0, 3.2), 2)
			d.points = [[x, y, float(World.Z_MAGMA - 4)], [x, y, top]]
			d.radii = [thick, thick, thick]
			_spires[cell] = d.close()
	return _spires[cell]


## Clay by rivers, bog iron in fens, salt in deserts: a thin sheet that follows the ground.
func _bed(cell: Vector2i) -> Deposit:
	if _beds.has(cell):
		return _beds[cell]
	_beds[cell] = null
	var t: Dictionary = Tables.of("veins")
	var r := w.rng(["surface", cell.x, cell.y])
	if r.random() >= 0.4 * t.surface or cell.y < 0 or cell.y * BED >= w.h * World.TILE:
		return null
	var x := cell.x * BED + r.below(BED)
	var y := cell.y * BED + r.below(BED)
	var tile := _lie.owner(x, y)
	var col := _column(tile)
	var fits := _bed_kinds(tile).filter(func(l: Array) -> bool: return l[0] != col.soil)
	var total := 0.0
	for l: Array in fits:
		total += l[2]
	if fits.is_empty() or col.thick < 1 or r.random() < 4.0 / (4.0 + total):
		return null
	var d := Deposit.new()
	d.form = "lens"
	d.mineral = r.weighted(fits.map(func(l: Array) -> String: return l[0]), fits.map(func(l: Array) -> float: return l[2]))
	for span: Array in [[5, 12], [5, 12], [1.5, 3.2]]:
		d.radii.append(Grid.dec(r.uniform(span[0], span[1]), 2))
	d.points = [[float(x), float(y), float(_lie.height(x, y, _lie.corners(x, y)))]]
	_beds[cell] = d.close()
	return _beds[cell]


func _bed_kinds(tile: int) -> Array:
	var biome: int = w.f.biome[tile]
	var kind: String = Biomes.CATEGORY[biome]
	if kind in ["ocean", "lake", "glacier"]:
		return []
	var warm: float = w.f.temperature[tile]
	var places := [kind]
	if biome in [Biomes.DESERT_SAND, Biomes.DESERT_ROCK] and warm > 10:
		places.append("arid")
	if warm >= 21 and w.f.moisture[tile] >= 40:
		places.append("tropical")
	if w.f.volcanism[tile] > 60:
		places.append("volcanic")
	if w.f.water[tile] == World.WATER_RIVER:
		places.append("riverside")
	if biome == Biomes.TAIGA or (kind == "wetland" and warm < 6):
		places.append("cold")
	return Tables.of("veins").lenses.filter(func(l: Array) -> bool: return l[1] in places)


## What a stretch of river washed out of the rocks upstream: [mineral, place along it from 0 to 1, how far it reaches].
func placers(seg: Array) -> Array:
	var t: Dictionary = Tables.of("veins")
	var tx := int(seg[0])
	var ty := int(seg[1])
	var r := w.rng(["placer", tx, ty])
	var prov := w.provinces[w.f.province[ty * w.w + tx]]
	var rocks: Array = [prov.intrusive, prov.extrusive] + prov.metamorphic + prov.sedimentary
	var could: Array = t.placers.filter(func(p: Array) -> bool: return rocks.any(func(k: String) -> bool: return k in p[1]))
	var out := []
	for _k in range(2):
		if could.is_empty() or r.random() >= 0.3 * t.surface:
			continue
		var at := r.uniform(0.1, 0.9)
		var what: String = r.weighted(could.map(func(p: Array) -> String: return p[0]), could.map(func(p: Array) -> float: return p[2]))
		out.append([what, at, Grid.dec(r.uniform(3, 7), 2)])
	return out


# ----------------------------------------------------------- seams ----
const PATCH := 6                         # columns: the ground is worked in squares of this size


class Seam:
	var patch: Vector2i
	var mineral: String
	var depth: int                      # below the surface
	var volume: int                     # of it within reach
	var way: Vector2i                   # columns from where the search was made

	func id() -> String:
		return "%d %d %s" % [patch.x, patch.y, mineral]


## Minerals of use within ``deep`` heights under the patch of a column and ``around`` patches on every side, the nearest first.
## ``ground_of``: gives the ``Ground`` of a chunk. ``mined``: ids of what is gone.
func seams(at: Vector2i, deep: int, around_: int, mined: Dictionary, ground_of: Callable) -> Array:
	var out: Array[Seam] = []
	var known := {}                                         # chunk -> [ground, its deposits]
	for j in range(-around_, around_ + 1):
		for i in range(-around_, around_ + 1):
			var corner := Vector2i(posmod((floori(float(at.x) / PATCH) + i) * PATCH, w.voxels()), (at.y / PATCH + j) * PATCH)
			if corner.y < 0 or corner.y >= w.h * World.TILE:
				continue
			var chunk := corner / S
			if not known.has(chunk):
				var g: Ground = ground_of.call(chunk)
				var low := World.Z_TOP
				var high := 0
				for k in range(g.surface.size()):
					low = mini(low, g.surface[k] - g.lift[k])
				for z in g.raw:
					high = maxi(high, z)
				known[chunk] = [g, around(chunk, low - deep, high)]
			for s: Seam in _under(corner, known[chunk][0], known[chunk][1], deep):
				s.way = Vector2i(0 if i == 0 else i * PATCH + PATCH / 2 - posmod(at.x, PATCH), 0 if j == 0 else j * PATCH + PATCH / 2 - at.y % PATCH)
				if not mined.has(s.id()):
					out.append(s)
	return Records.ordered(out, func(s: Seam) -> Array: return [maxi(absi(s.way.x), absi(s.way.y)), s.depth, s.mineral])


func _under(corner: Vector2i, g: Ground, near: Array, deep: int) -> Array:
	var ores: Dictionary = Tables.of("veins").ore_of
	var found := {}                                         # mineral -> seam
	var own := corner - Vector2i(g.cx, g.cy) * S
	near = near.filter(func(d: Deposit) -> bool: return d.high[0] >= corner.x and d.low[0] < corner.x + PATCH and d.high[1] >= corner.y and d.low[1] < corner.y + PATCH)
	for y in range(own.y, own.y + PATCH):
		for x in range(own.x, own.x + PATCH):
			var i := y * S + x
			var top := g.surface[i] - g.lift[i]
			var raw := g.raw[i]
			var gold: String = g.washed.get(Vector2i(x, y), "")
			if near.is_empty() and gold == "":
				continue
			var gx := g.cx * S + x
			var gy := g.cy * S + y
			var col := _column(g.tiles[i])
			for z in range(maxi(0, top - deep), top + 1):
				var stuff := ""
				if g.bed[i] and (z > raw or (z == top and g.bed[i] == 2)):       # what the river laid down
					stuff = gold if z >= top - 1 else ""
				elif gold == "" and not near.any(func(d: Deposit) -> bool: return d.form == "lens" or (z >= d.low[2] and z <= d.high[2])):
					continue
				else:
					var base := Ground._stuff(col, raw, z, gx / _strata[0], gy / _strata[0], _strata_seed, _strata[1])
					stuff = mineral(near, gx, gy, z, raw, base)
					if stuff == base:
						stuff = gold if gold and z == top - 1 else ""
					if stuff and is_open(gx, gy, z, raw, z > raw - col.thick):
						stuff = ""
				if ores.has(stuff):
					if not found.has(stuff):
						var s := Seam.new()
						s.patch = Vector2i(corner.x / PATCH, corner.y / PATCH)
						s.mineral = stuff
						s.depth = top - z
						found[stuff] = s
					found[stuff].volume += 1
					found[stuff].depth = mini(found[stuff].depth, top - z)
	return found.values()
