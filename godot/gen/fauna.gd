class_name Fauna
extends RefCounted
## Which creatures live where, and how dangerous the ground is. See ``worldgen/stages/fauna.py``.
##
## The land is divided into cells (start areas) of ``World.CELL`` columns. A hash decides for each small spawn cell whether a pack
## lives there, which species it is and where its members stand, so a cell is the same whenever it is worked out.
## Only the surface is carried over yet: what lives on land, in the air and in the water.

const SPAWN := 16                       # columns of a spawn cell; at most one pack in each and stream
const AROUND := 6                       # how far the members of a pack stand from its middle
const EDGE := AROUND + 2                # the outermost strip of a cell has the level of the wilds
const EDGE_BAND := 0.6                  # share of the way to the middle over which its level blends into that
const PER_TILE := World.TILE / World.CELL
const WILD := 0.0                       # a cell without a level of its own
const HOME_LEVEL := 1.0                 # the level of the cell a journey begins in
const STARTER_PACKS := 10               # weak packs a tame cell has at least
const STARTER_LEVEL := 2                # strongest species of a starter pack
const STARTER_CLEAR := 32
const STARTER_SPACING := [20, 10, AROUND]
const STARTER_ANYWHERE := ["rogue", "bushwacker", "giant_rat", "orc", "kobold"]
const CROWD_AT := [5.0, 7.0, 10.0, 13.0, 17.0, 20.0, 23.0]      # the higher the land, the fewer of its packs are really there
const CROWD_IS := [1.0, 0.45, 0.3, 0.5, 0.35, 0.2, 0.15]
const VARIED_FROM := 10
const VARIED_KINDS := 3
const VARIED_REACH := 6
const PLACE_MAX := 40.0
const MAX_LEVEL := 20.0
const MAX_HEADS := 9
const ELDER_FROM := 5                   # from this level of a place on, its monsters have at least ...
const ELDER_SHARE := 0.9                # ... this share of its level
const STRAYS := 0.06                    # share of the spawn cells in which a single monster lives ...
const STRAY_BELOW := 2.0                # ... that is so much weaker than the land, and starts no fight. Only in the Godot game, for small parties
const STRAY := "stray"                  # their packs are called so
const STREAMS := ["land", "air", "water"]


class Creature:
	var species: Dictionary             # an entry of the fauna table
	var level: int
	var x: int                          # column of the world
	var y: int
	var z: int
	var group: String                   # the pack it belongs to


## Tame land around the inn a journey begins at, whatever cells it reaches into.
class Haven:
	var x: int
	var y: int
	var radius := 48.0
	var fade := 64.0


var w: World
var home := Vector2i(-1, -1)            # the cell the journey began in
var haven: Haven
var _ground: Callable                   # chunk -> Ground
var _lie: Relief
var _shares := {}                       # [tile, stream, level] -> [species, share] of its creatures
var _by_key := {}


## How wild the land is before the danger zones: high in savage, evil and strongly arcane country.
static func wildness(w: World) -> PackedFloat64Array:
	var rough := w.fbm("wild_level", 9, 3)
	for i in range(rough.size()):
		rough[i] = (3.0 + 4.0 * w.f.savagery[i] / 100.0 + 3.0 * w.f.arcane_flux[i] / 100.0 + 2.0 * int(w.f.alignment[i] == -1)
			- 0.5 * int(w.f.alignment[i] == 1) + 2.0 * (rough[i] - 0.5))
	var out := Grid.blur(rough, w.h, w.w, 1, w.wrap)
	for i in range(out.size()):
		out[i] = clampf(out[i], 1.0, MAX_LEVEL)
	return out


## ``start``: the column the journey began at. ``ground``: gives the ground of a chunk.
func _init(world: World, start: Vector2i, ground: Callable) -> void:
	w = world
	_ground = ground
	_lie = Relief.new(w)
	for s: Dictionary in Tables.of("fauna").species:
		_by_key[s.key] = s
	for s: Dictionary in Tables.of("fauna").deep:        # rats come up around the place where a journey begins
		_by_key[s.key] = s
	home = cell_of(start)
	haven = _make_haven(Vector2i(posmod(start.x, w.voxels()), start.y))


func cell_of(at: Vector2i) -> Vector2i:
	return Vector2i(posmod(at.x, w.voxels()), at.y) / World.CELL


## Tame land that holds the start and every inn and shop of the town it lies in.
func _make_haven(start: Vector2i) -> Haven:
	var out := Haven.new()
	out.x = start.x
	out.y = start.y
	var towns := w.sites.filter(func(s: Records.Site) -> bool: return Vector2i(s.x, s.y) == start / World.TILE and s.stands() and s.rank not in ["", "hamlet"])
	if towns.is_empty():
		return out
	var town: Records.Site = Records.largest(towns, func(s: Records.Site) -> Array: return [["village", "town", "city"].find(s.rank), -s.id])
	var built := w.layout.of(town).filter(func(st: Layout.Structure) -> bool: return st.role != "" and st.kind == Layout.BUILDING)
	for st: Layout.Structure in built:
		if st.role == "inn":
			var middle := st.box.position + st.box.size / 2
			var reach := 0.0
			for o: Layout.Structure in built:
				for corner: Vector2i in [o.box.position, o.box.end, Vector2i(o.box.position.x, o.box.end.y), Vector2i(o.box.end.x, o.box.position.y)]:
					reach = maxf(reach, _length(corner - middle))
			if _length(start - middle) <= maxf(out.radius, reach):
				out.x = middle.x
				out.y = middle.y
				out.radius = maxf(out.radius, reach + 12.0)
			break
	return out


static func _length(d: Vector2i) -> float:
	return sqrt(d.x * d.x + d.y * d.y)


# -------------------------------------------------------------- levels ----
## The level of its own a cell has: only the first one does.
func level_for(cell: Vector2i) -> float:
	return HOME_LEVEL if cell == home else WILD


## Monster level of a column that belongs to ``cell``. ``gx`` lies in the cell or near it, whatever lap that is on.
func level_at(gx: int, gy: int, cell: Vector2i) -> float:
	var level := Relief.between(w.f.wild_level, _lie.corners(gx, gy))
	var own := level_for(cell)
	if own != WILD:
		var d := mini(mini(gx - cell.x * World.CELL, (cell.x + 1) * World.CELL - 1 - gx), mini(gy - cell.y * World.CELL, (cell.y + 1) * World.CELL - 1 - gy))
		var t := clampf(1.0 - (d - EDGE) / maxf(1.0, EDGE_BAND * (World.CELL / 2.0 - EDGE)), 0.0, 1.0)
		level = own + (level - own) * (t * t * (3 - 2 * t))
	var dx := Grid.wrap_delta(gx - haven.x, w.voxels(), w.wrap)
	var u := clampf((sqrt(dx * dx + (gy - haven.y) * (gy - haven.y)) - haven.radius) / haven.fade, 0.0, 1.0)
	return minf(level, HOME_LEVEL + (level - HOME_LEVEL) * (u * u * (3 - 2 * u)))


func danger_at(at: Vector2i) -> float:
	var x := posmod(at.x, w.voxels())
	return level_at(x, at.y, cell_of(at))


static func between(x: float, at: Array, is_: Array) -> float:
	if x <= at[0]:
		return is_[0]
	for k in range(at.size() - 1):
		if x < at[k + 1]:
			return (is_[k + 1] - is_[k]) / (at[k + 1] - at[k]) * (x - at[k]) + is_[k]
	return is_[-1]


# ------------------------------------------------------------- species ----
static func _fits(c: Dictionary, level: float) -> float:
	var d: float = c.level - level
	if d > 1.0:
		return 0.0
	return 1.0 - 0.6 * d if d > 0.0 else 2.718281828 ** (-((d / 3.0) ** 2)) + 1e-9


func _habitat(tile: int, stream: String) -> String:
	if stream == "water":
		return {World.WATER_OCEAN: "ocean", World.WATER_LAKE: "lake"}.get(w.f.water[tile], "river")
	var name: String = Biomes.KEYS[w.f.biome[tile]]
	return "ocean" if name.begins_with("ocean") else name


func _at_home(c: Dictionary, tile: int, habitat: String, medium: String) -> bool:
	return (habitat in c.habitats and c.medium == medium and w.f.arcane_flux[tile] >= c.min_flux and w.f.savagery[tile] >= c.min_savagery
		and (c.alignment == null or int(c.alignment) == w.f.alignment[tile]) and c.temp[0] <= w.f.temperature[tile] and w.f.temperature[tile] <= c.temp[1])


## Creatures of a tile at a level with their shares, the most common first.
func shares(tile: int, level: float, stream: String) -> Array:
	level = Grid.rint(minf(level, MAX_LEVEL) * 2) / 2
	var key := [tile, stream, level]
	if _shares.has(key):
		return _shares[key]
	var tame := []
	var fierce := []
	var habitat := _habitat(tile, stream)
	for c: Dictionary in Tables.of("fauna").species:
		if _at_home(c, tile, habitat, stream):
			var much: float = c.weight * _fits(c, level)
			if c.alignment != null or c.min_flux:
				much *= 2.0
			if much > 0:
				(tame if c.benign else fierce).append([c, much])
	fierce = _varied(fierce, level, stream == "water")
	var quota := minf(0.9, maxf(0.15, 0.9 - 0.11 * (level - 1.0)))
	if tame.is_empty() or fierce.is_empty():
		quota = 1.0 if tame else 0.0
	var rows := []
	for part: Array in [[tame, quota], [fierce, 1.0 - quota]]:
		var total := 0.0
		for r: Array in part[0]:
			total += r[1]
		for r: Array in part[0]:
			var share := Grid.dec(part[1] * r[1] / total, 4)
			if share > 0:
				rows.append([-share, r[0].key])
	rows.sort()
	var out := rows.map(func(r: Array) -> Array: return [_by_key[r[1]], -r[0]])
	_shares[key] = out
	return out


## The monsters of a tile with none of them more common than all others together.
static func _varied(pool: Array, level: float, water: bool) -> Array:
	if water and level >= VARIED_FROM:
		pool = pool.map(func(r: Array) -> Array: return [r[0], r[0].weight])
		if pool.size() < 2:
			return pool
	elif level < VARIED_FROM or pool.filter(func(r: Array) -> bool: return r[0].level >= level - VARIED_REACH).size() < VARIED_KINDS:
		return pool
	var top := 0.0
	var rest := 0.0
	for r: Array in pool:
		top = maxf(top, r[1])
		rest += r[1]
	rest -= top
	return pool.map(func(r: Array) -> Array: return [r[0], minf(r[1], rest)])


static func _pick(from: Array, u: float) -> Dictionary:
	var total := 0.0
	for r: Array in from:
		total += r[1]
	u *= total
	for r: Array in from:
		u -= r[1]
		if u < 0:
			return r[0]
	return from[-1][0]


# ----------------------------------------------------------- placement ----
## [ground, index] of a column inside a cell.
func _column(gx: int, gy: int) -> Array:
	var g: Ground = _ground.call(Vector2i(gx / Ground.S, gy / Ground.S))
	return [g, gy % Ground.S * Ground.S + gx % Ground.S]


## Everybody who lives in a cell, as the generator puts them.
func populate(cell: Vector2i) -> Array[Creature]:
	var out: Array[Creature] = []
	var from := cell * World.CELL
	var around := w.voxels() / SPAWN
	var taken := {}
	var settled := _settled(cell)
	for stream: String in STREAMS:
		var seed_value := w.seeded(["fauna", stream])
		for cx in range(floori(float(from.x - AROUND) / SPAWN), (from.x + World.CELL - 1 + AROUND) / SPAWN + 1):
			var hx := posmod(cx, around)
			for cy in range(maxi(0, floori(float(from.y - AROUND) / SPAWN)), mini(w.h * World.TILE / SPAWN - 1, (from.y + World.CELL - 1 + AROUND) / SPAWN) + 1):
				var there := Lattice.point(hx, cy, 3, seed_value)
				if there >= (0.46 if stream == "land" else 0.10 if stream == "air" else 0.22):
					continue
				var ax := cx * SPAWN + int(Lattice.point(hx, cy, 1, seed_value) * SPAWN)
				var ay := cy * SPAWN + int(Lattice.point(hx, cy, 2, seed_value) * SPAWN)
				var tile := _lie.owner(ax, ay)
				var chance: float = 0.16 + 0.30 * w.f.vegetation[tile] / 100.0 if stream == "land" else 0.10 if stream == "air" else 0.22
				if there >= chance:
					if Ranks.on and stream == "land" and there < chance + STRAYS:
						_stray(cell, hx, cy, Vector2i(ax, ay), seed_value, out, taken, settled)
					continue
				var level := clampf(level_at(ax, ay, cell), 1.0, PLACE_MAX)
				var who := shares(tile, level, stream)
				if who.is_empty():
					continue
				var sp := _pick(who, Lattice.point(hx, cy, 4, seed_value))
				if not sp.benign and there >= chance * between(level, CROWD_AT, CROWD_IS):
					continue
				var size := int(sp.group[0]) + int(Lattice.point(hx, cy, 5, seed_value) * (sp.group[1] - sp.group[0] + 1))
				if not sp.benign and level >= Danger.LEVELS[Danger.HEADS_FROM - 1]:      # in dangerous land loners band together
					size = maxi(size, mini(MAX_HEADS, int(between(level, Danger.LEVELS, Danger.HEADS) + Lattice.point(hx, cy, 6, seed_value))))
				for k in range(size):
					var gx := ax + int(Lattice.point(hx, cy, 10 + 3 * k, seed_value) * (2 * AROUND + 1)) - AROUND
					var gy := ay + int(Lattice.point(hx, cy, 11 + 3 * k, seed_value) * (2 * AROUND + 1)) - AROUND
					if gx < from.x or gy < from.y or gx >= from.x + World.CELL or gy >= from.y + World.CELL:
						continue                            # this one belongs to the neighbouring cell
					var z := _place(stream, gx, gy, Lattice.point(hx, cy, 12 + 3 * k, seed_value))
					if z < 0 or taken.has(Vector3i(gx, gy, z)):
						continue
					taken[Vector3i(gx, gy, z)] = true
					if _lived_in(settled, gx, gy):          # no wild beasts between the houses and on the fields
						continue
					var c := Creature.new()
					c.species = sp
					c.level = _level_of(sp, level)
					c.x = gx
					c.y = gy
					c.z = z
					c.group = "%s:%d:%d" % [stream, hx, cy]
					out.append(c)
	if level_for(cell) != WILD:
		_starter_packs(cell, out, settled)
	out.sort_custom(func(a: Creature, b: Creature) -> bool: return a.x < b.x or (a.x == b.x and (a.y < b.y or (a.y == b.y and a.z < b.z))))
	return out


## A monster on its own, weaker than what else lives there. A party of six may well leave it alone; for two or three it is worth a hunt.
func _stray(cell: Vector2i, hx: int, cy: int, at: Vector2i, seed_value: int, out: Array[Creature], taken: Dictionary, settled: Array[Rect2i]) -> void:
	if at.x < cell.x * World.CELL or at.y < cell.y * World.CELL or at.x >= (cell.x + 1) * World.CELL or at.y >= (cell.y + 1) * World.CELL or _lived_in(settled, at.x, at.y):
		return
	var land := clampf(level_at(at.x, at.y, cell), 1.0, PLACE_MAX)
	var level := maxf(1.0, land - STRAY_BELOW)
	var who := strays(_lie.owner(at.x, at.y), level)
	while who.is_empty() and level < land:                  # in tame land nothing may be that weak: then one of its own, but alone
		level = minf(land, level + 1)
		who = strays(_lie.owner(at.x, at.y), level)
	var z := _place("land", at.x, at.y, 0.0)
	if who.is_empty() or z < 0 or taken.has(Vector3i(at.x, at.y, z)):
		return
	taken[Vector3i(at.x, at.y, z)] = true
	var c := Creature.new()
	c.species = _pick(who, Lattice.point(hx, cy, 4, seed_value))
	c.level = _level_of(c.species, level)
	c.x = at.x
	c.y = at.y
	c.z = z
	c.group = "%s:%d:%d" % [STRAY, hx, cy]
	out.append(c)


## What may live on its own at a level.
func strays(tile: int, level: float) -> Array:
	return shares(tile, level, "land").filter(func(r: Array) -> bool: return not r[0].benign)


## Level of one creature: that of its species, but in deadly land even an orc is a veteran.
static func _level_of(sp: Dictionary, place: float) -> int:
	return int(sp.level) if sp.benign or place < ELDER_FROM else maxi(int(sp.level), int(Grid.rint(ELDER_SHARE * place)))


## The height a creature of a stream is at in a column, or -1 where it cannot be.
func _place(stream: String, gx: int, gy: int, u: float) -> int:
	var col := _column(gx, gy)
	var g: Ground = col[0]
	var i: int = col[1]
	var s := g.surface[i]
	if stream == "land":
		return -1 if g.wet[i] or g.ice[i] else s + 1
	if stream == "water":
		return s + 1 + int(u * depth(g, i, gx, gy)) if g.wet[i] and not g.shallow[i] else -1
	var z := s + 3 + int(u * 8)
	return z if z > g.level[i] and z < World.Z_TOP else -1


## Water above the bed of a column; the top of it may be frozen.
func depth(g: Ground, i: int, gx: int, gy: int) -> int:
	return maxi(1, g.level[i] - g.surface[i] - int(Relief.between(w.f.temperature, _lie.corners(gx, gy)) < -4))


## Rectangles of a cell in which people live: streets, houses, fields, and all between the outermost houses.
func _settled(cell: Vector2i) -> Array[Rect2i]:
	var out: Array[Rect2i] = []
	var sites := {}
	var n := World.CELL / Layout.S
	for y in range(n):
		for x in range(n):
			var chunk := cell * n + Vector2i(x, y)
			for s in w.layout.sites_on(chunk):
				sites[s] = true
	for s: Records.Site in sites:
		var ground := Rect2i()
		for st: Layout.Structure in w.layout.of(s):
			if st.level != 0 or st.ruined:
				continue
			out.append(st.box)
			if s.stands() and st.kind in [Layout.BUILDING, Layout.WALL, Layout.GATE]:
				ground = st.box if ground.size == Vector2i.ZERO else ground.merge(st.box)
		if ground.size != Vector2i.ZERO:
			out.append(ground)
	return out


static func _lived_in(settled: Array[Rect2i], gx: int, gy: int) -> bool:
	for r in settled:
		if r.has_point(Vector2i(gx, gy)):
			return true
	return false


## Weak packs a new party can win against, on the tamest free ground of the first cell, but not close to its inn.
func _starter_packs(cell: Vector2i, all: Array[Creature], settled: Array[Rect2i]) -> void:
	var have := {}
	for c in all:
		if c.level <= STARTER_LEVEL and c.species.medium == "land" and c.species.temper == "hostile" and not c.group.begins_with(STRAY):
			have[c.group] = true
	var want := STARTER_PACKS - have.size()
	if want <= 0:
		return
	var n := World.CELL
	var from := cell * n
	var free := PackedByteArray()
	free.resize(n * n)
	for cy in range(n / Ground.S):
		for cx in range(n / Ground.S):
			var g: Ground = _ground.call(from / Ground.S + Vector2i(cx, cy))
			for i in range(Ground.S * Ground.S):
				free[(cy * Ground.S + i / Ground.S) * n + cx * Ground.S + i % Ground.S] = int(not g.wet[i] and not g.ice[i])
	for r in settled:
		var part := r.intersection(Rect2i(from, Vector2i(n, n)))
		for y in range(part.position.y - from.y, part.end.y - from.y):
			for x in range(part.position.x - from.x, part.end.x - from.x):
				free[y * n + x] = 0
	for c in all:
		free[(c.y - from.y) * n + c.x - from.x] = 0
	var seed_value := w.seeded(["starter_packs"])
	var margin := EDGE + AROUND
	var mx := posmod(haven.x - from.x, w.voxels())
	var my := haven.y - from.y
	var order := PackedFloat64Array()                       # the tamest ground first; within half a level luck decides
	var spot_of := {}
	var single := PackedFloat32Array([0.0])
	for x in range(margin, n - margin):
		for y in range(margin, n - margin):
			if free[y * n + x] and sqrt((x - mx) * (x - mx) + (y - my) * (y - my)) >= STARTER_CLEAR:
				single[0] = level_at(from.x + x, from.y + y, cell)
				var key := floorf(single[0] * 2) + Lattice.point(from.x + x, from.y + y, 0, seed_value)
				order.append(key)
				spot_of[key] = Vector2i(x, y)
	order.sort()
	var anchors: Array[Vector2i] = []
	for spacing: int in STARTER_SPACING:
		for key in order:
			if want == 0:
				return
			var p: Vector2i = spot_of[key]
			if anchors.any(func(a: Vector2i) -> bool: return _length(p - a) < spacing):
				continue
			if _starter(cell, p, free, seed_value, all):
				anchors.append(p)
				want -= 1


## One pack around a spot of the cell; false where there is no room for it.
func _starter(cell: Vector2i, p: Vector2i, free: PackedByteArray, seed_value: int, all: Array[Creature]) -> bool:
	var n := World.CELL
	var from := cell * n
	var gx := from.x + p.x
	var gy := from.y + p.y
	var sp := _pick(_starter_species(_lie.owner(gx, gy)), Lattice.point(gx, gy, 1, seed_value))
	var size := int(sp.group[0]) + int(Lattice.point(gx, gy, 2, seed_value) * (sp.group[1] - sp.group[0] + 1))
	var spots := []
	var wide := 2 * AROUND + 1
	for k in range(wide * wide):
		spots.append([Lattice.point(gx, gy, k + 3, seed_value), k])
	spots.sort()
	var chosen: Array[Vector2i] = []
	for s: Array in spots:
		var q := p + Vector2i(s[1] / wide - AROUND, s[1] % wide - AROUND)
		if free[q.y * n + q.x]:
			chosen.append(q)
			if chosen.size() == size:
				break
	if chosen.size() < size:
		return false
	for q in chosen:
		free[q.y * n + q.x] = 0
		var c := Creature.new()
		c.species = sp
		c.level = int(sp.level)
		c.x = from.x + q.x
		c.y = from.y + q.y
		c.z = _place("land", c.x, c.y, 0.0)
		c.group = "starter:%d:%d" % [gx, gy]
		all.append(c)
	return true


func _starter_species(tile: int) -> Array:
	var habitat := _habitat(tile, "land")
	var out := []
	for c: Dictionary in Tables.of("fauna").species:
		if c.level <= STARTER_LEVEL and c.temper == "hostile" and c.weight > 0 and _at_home(c, tile, habitat, "land"):
			out.append([c, c.weight])
	if out.size() < 3:
		for key: String in STARTER_ANYWHERE:
			if not out.any(func(r: Array) -> bool: return r[0].key == key):
				out.append([_by_key[key], 1.0])
	return out
