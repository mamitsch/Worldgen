class_name CaveLife
extends Life
## What lives in the wild caves: only in the Godot game, and far simpler than the life of the surface. Packs lie about in the tunnels, those that hunt come
## for the party along the passages when they notice it, the shy run. Eyes for the dark notice from afar, all others go by the light of the party.
## The cities below the mountains are guarded: nothing goes in there. Their ruins are not.

const NEAR := 1                         # chunks around the party that are alive ...
const FORGET := 3                       # ... and the distance at which they are left to themselves
const COLUMNS_PER_PACK := 230.0
const MOST_HEADS := 6
const DEEPER := 0.5                     # levels above the land over it
const PEACE := 14                       # columns around a mouth in which nobody lives
const TRAIL := 26                       # steps along the tunnels a creature can follow the party
const NOTICE := {"": [1.0, 0.5], "low": [1.2, 0.9], "dark": [1.6, 1.6]}      # share of the senses, with a light and without

var lit := true                         # the party has a light
var _alive := {}                        # chunk -> true
var _field := {}                        # column -> steps to the party


static func pool(level: float, dire: float = 0.6) -> Array:
	var out := []
	for s: Dictionary in Tables.of("fauna").deep:
		if "cavern1" in s.habitats or "cavern2" in s.habitats:
			var share: float = s.weight * Fauna._fits(s, level) * (dire if s.has("dire") else 1.0)
			if share > 0.01 and s.key != "forgotten_beast":
				out.append([s, share])
	return out


func is_open(at: Vector2i) -> bool:
	var g: Ground = _ground.call(Vector2i(floori(float(at.x) / Ground.S), floori(float(at.y) / Ground.S)))
	if g == null:
		return false
	var i := posmod(at.y, Ground.S) * Ground.S + posmod(at.x, Ground.S)
	return not g.solid[i] and not g.wet[i] and not in_city(at)


func in_city(at: Vector2i) -> bool:
	return city_at(w, at)


static func city_at(world: World, at: Vector2i) -> bool:
	var s := halls_at(world, at)
	return s != null and s.lives()


## The place whose halls lie around a column, lived in or not; or null.
static func halls_at(world: World, at: Vector2i) -> Records.Site:
	var around := world.voxels()
	for h: Halls in world.layout.halls_near(Vector2i(floori(posmod(at.x, around) / float(Ground.S)), floori(at.y / float(Ground.S)))):
		if Rect2i(h.corner, Vector2i(h.side, h.side)).has_point(Vector2i(h.corner.x + posmod(at.x - h.corner.x + around / 2, around) - around / 2, at.y)):
			return h.site
	return null


## Brings the chunks around the party to life, one at a time, once their ground is there. Returns the chunks whose ground is missing.
func tend(here: Vector2i, has: Callable) -> Array[Vector2i]:
	var c := Vector2i(floori(float(here.x) / Ground.S), floori(float(here.y) / Ground.S))
	var missing: Array[Vector2i] = []
	var count := w.voxels() / Ground.S
	for y in range(-NEAR, NEAR + 1):
		for x in range(-NEAR, NEAR + 1):
			var k := c + Vector2i(x, y)
			var on_map := Vector2i(posmod(k.x, count), k.y)
			if k.y < 0 or k.y >= w.h * 16 or _alive.has(on_map):
				continue
			if not has.call(k):
				missing.append(k)
			elif not busy():
				_alive[on_map] = true
				_settle(on_map)
				return missing
	if not busy():
		for k: Vector2i in _alive.keys():
			if maxi(absi(posmod(k.x - c.x + count / 2, count) - count / 2), absi(k.y - c.y)) > FORGET:
				_alive.erase(k)
				beings = beings.filter(func(b: Being) -> bool: return Vector2i(b.home_x, b.home_y) / Ground.S != k)
				_find_spots()
	return missing


func _settle(c: Vector2i) -> void:
	var g: Ground = _ground.call(c)
	var mouths := w.caves().around(c * Ground.S + Vector2i.ONE * (Ground.S / 2), Ground.S)
	var ruin: Records.Site = null
	for h: Halls in w.layout.halls_near(c):
		if not h.site.stands():
			ruin = h.site
			mouths = mouths + [Halls.gate_of(ruin)]
	var free := []
	for i in range(Ground.S * Ground.S):
		var at := c * Ground.S + Vector2i(i % Ground.S, i / Ground.S)
		if not g.solid[i] and not g.wet[i] and not in_city(at) and mouths.all(func(m: Vector2i) -> bool: return Vector2(m - at).length() > PEACE):
			free.append(at)
	if free.size() < 30:
		return
	var rng := Lattice.rng(["cave life", _seed, c.x, c.y])
	var tile := c.y / 16 * w.w + c.x / 16
	for p in range(clampi(int(free.size() / COLUMNS_PER_PACK + rng.random()), 0, 1 if ruin else 3)):
		var level: float = maxf(1.0, w.f.wild_level[tile]) + DEEPER + 1.5 * rng.random()
		var sp := Fauna._pick(pool(level), rng.random())
		var heads := mini(MOST_HEADS, rng.randint(int(sp.group[0]), int(sp.group[1])))
		var row := [free[rng.below(free.size())]]
		var taken := {row[0]: true}
		var group := "cave:%d,%d:%d" % [c.x, c.y, p]
		var k := 0
		while row and k < heads:
			var at: Vector2i = row.pop_front()
			if not spots.has(at):
				_put(sp, Fauna._level_of(sp, level), at, group, k)
				k += 1
			for d in range(1, 9):
				var q := at + Vector2i(DX[d], DY[d])
				if not taken.has(q) and is_open(q):
					taken[q] = true
					row.append(q)
	_sort()
	_find_spots()


func _put(sp: Dictionary, level: int, at: Vector2i, group: String, k: int) -> void:
	var b := Being.new()
	b.uid = _uid([_seed, "cave", group, k])
	if _is_lost(b.uid):
		return
	b.species = sp
	b.level = level
	b.x = at.x
	b.y = at.y
	b.home_x = at.x
	b.home_y = at.y
	b.group = group
	b.domain = AIR if sp.medium == "air" else LAND
	b.aspect = aspect_of(group, sp)
	_dress(b)
	if _kept.has(b.uid):
		var stood := Vector2i(int(_kept[b.uid].x), int(_kept[b.uid].y))
		if not spots.has(stood) and is_open(stood):
			at = stood
			b.x = at.x
			b.y = at.y
		_remember(b, _kept[b.uid])
		_kept.erase(b.uid)
	beings.append(b)
	spots[at] = b


# -------------------------------------------------------------- a minute ----
func work(_budget: int = 1 << 60) -> bool:
	if _stage:
		_spread()
		for b in beings:
			_act(b)
		time += 1.0
		tick += 1
		_note()
		_go(0)
	return true


## How many steps it is to the party along the tunnels.
func _spread() -> void:
	_field = {party: 0}
	var row := [party]
	var around := w.voxels()
	while row:
		var p: Vector2i = row.pop_front()
		var n: int = _field[p]
		if n >= TRAIL:
			break
		for d in range(1, 9):
			var q := Vector2i(posmod(p.x + DX[d], around), p.y + DY[d])
			if not _field.has(q) and is_open(q):
				_field[q] = n + 1
				row.append(q)


## Does it know that the party is there?
func notices(b: Being) -> bool:
	var far: int = _field.get(Vector2i(b.x, b.y), 1 << 20)
	return b.trail > time or far <= b.species.senses * NOTICE[b.species.get("sight", "")][0 if lit else 1]


func _act(b: Being) -> void:
	var at := Vector2i(b.x, b.y)
	var u := Lattice.point(b.uid, tick, 3, _seed)
	var pace := clampf(b.species.speed / maxf(1.0, party_speed), 0.45, 0.92)
	b.mood = REST
	if _field.has(at) and notices(b) and (attacks(b) or b.species.temper == "shy"):
		b.mood = CHASE if attacks(b) else FLEE
		var bound := 1 << 20
		if b.mood == FLEE:
			pace = flight(b, pace)
			bound = maxi(int(TERRITORY), _from_home(b, at))
		if u >= pace or (b.mood == CHASE and _field[at] <= 1):
			return
		var best := at
		for d in range(1, 9):
			var q := Vector2i(posmod(at.x + DX[d], w.voxels()), at.y + DY[d])
			if q == party or spots.has(q) or not (_field.has(q) if b.mood == CHASE else is_open(q)) or _from_home(b, q) > bound:
				continue
			var here: int = _field.get(best, TRAIL + 1)
			var there: int = _field.get(q, TRAIL + 1)
			if there < here if b.mood == CHASE else there > here:
				best = q
		_step(b, at, best)
		return
	b.flown = maxf(0.0, b.flown - 0.5)
	if u < 0.22 * leisure:
		b.mood = WANDER
		var d := 1 + int(Lattice.point(b.uid, tick, 4, _seed) * 8)
		var q := Vector2i(posmod(at.x + DX[d], w.voxels()), at.y + DY[d])
		if q != party and not spots.has(q) and absi(_short(q.x - b.home_x)) + absi(q.y - b.home_y) <= 14 and is_open(q):
			_step(b, at, q)


func _from_home(b: Being, at: Vector2i) -> int:
	return maxi(absi(_short(at.x - b.home_x)), absi(at.y - b.home_y))


func _step(b: Being, from: Vector2i, to: Vector2i) -> void:
	if from == to:
		return
	spots.erase(from)
	b.x = to.x
	b.y = to.y
	spots[to] = b


## Who comes upon a camp down here.
func wanderers(tile: int, level: float, _dark: bool, rng: PyRandom) -> Array:
	var sp := Fauna._pick(pool(maxf(1, level) + DEEPER), rng.random())
	var out := []
	for _k in range(clampi(rng.randint(int(sp.group[0]), int(sp.group[1])), 1, Camp.MAX_PACK)):
		var b := Being.new()
		b.species = sp
		b.level = Fauna._level_of(sp, level + DEEPER)
		_dress(b)
		out.append(b)
	return out
