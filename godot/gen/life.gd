class_name Life
extends RefCounted
## What becomes of the creatures around the party, minute by minute. See ``worldgen/sim/life.py``.
##
## Grazers follow the grass and flee from the scent of hunters, hunters follow the scent of prey, packs hold together, nobody
## strays far from home, and whoever notices the party flees from it or comes for it. Every decision is a hash of creature and
## minute. A minute is worked out in small portions, see ``work``, so that no frame has to wait for it.
##
## Only the surface is carried over yet. A beaten pack is back some days later, once the party has been far away.

const GRID := 4                         # columns per side of a patch of grass or scent
const PATCHES := World.CELL / GRID
const DX := [0, 1, 1, 0, -1, -1, -1, 0, 1]      # stay, then the eight neighbours clockwise from the east
const DY := [0, 0, 1, 1, 1, 0, -1, -1, -1]
enum { LAND, WATER, AIR }
enum { REST, WANDER, GRAZE, FLEE, HUNT, CHASE, RETURN }
const MOODS := ["rest", "wander", "graze", "flee", "hunt", "chase", "return"]
const NOWHERE := -1

const OFF_HOURS_PACE := 0.25
const OFF_HOURS_SENSES := 0.5
const CLIMB := 2
const FORAGE_GROWTH := 0.02
const FORAGE_BITE := 0.12
const FORAGE_RELIEF := 0.03
const SCENT_SPREAD := 0.6
const SCENT_FADE := 0.94
const HUNGER_RATE := 0.004
const HUNT_HUNGER := 0.5
const HUNT_SUCCESS := 0.5
const BIRTH_RATE := 0.006
const HUNT_MINUTES := 1440.0
const LOST_AT := 60.0
const FOLLOW_MINUTES := 60.0            # normal and territorial creatures stay on it no longer, and keep to their range
const HEAD_START := 6.0                 # minutes the party has before anybody sets out
const CALM_MINUTES := 120.0             # who let the party go leaves it alone for so long
const RESPAWN_DAYS := 3.0               # after its last loss until a beaten pack is back
const PACE_PER_SPEED := 0.06
const HEAL_HOURS := 12.0
const UNFIT := {"normal": 0.5, "territorial": 0.6, "timid": 0.0, "hunter": 2.0}
const OVERAWED := 8                     # monsters other than hunters this far below the party start no fight
const DETOUR := 64
const TERRITORY := 10.0                 # columns from home a creature flees at most; a pack does not leave its land for the party
const BREATH := 8.0                     # minutes it can flee at full pace ...
const TIRED := 0.4                      # ... and its pace after that, until it has rested
const FARTHEST := 4000                  # columns a hunter looks at on its way


class Being:
	var uid: int
	var species: Dictionary
	var level: int
	var kin: float                      # level of its species
	var x: int                          # column of the world
	var y: int
	var home_x: int
	var home_y: int
	var domain: int
	var group: String
	var hunger := 0.0
	var heading := 0
	var mood := WANDER
	var hurt := 0.0
	var lessons := {}                   # hero -> how often it has inspected this one
	var flown := 0.0                    # minutes it has fled lately, see ``BREATH``
	var calm := 0.0                     # until then it leaves the party alone
	var trail := 0.0                    # until then it is on the trail of the party
	var grazer := false
	var hunter := false
	var stalker := false
	var aspect := ""
	var dead := false
	var lx := 0                         # where it is on the canvas during a minute
	var ly := 0
	var choice := 0


class Cell:
	var forage: PackedFloat64Array
	var prey: PackedFloat64Array
	var threat: PackedFloat64Array
	var capacity: PackedFloat64Array
	var asleep: Array[Being] = []       # who is in it while nobody looks


var w: World
var fauna: Fauna
var night := false
var party := Vector2i.ZERO
var party_there := false
var party_speed := 10.0
var party_level := 1.0
var leisure := 1.0                      # share of its usual pace at which a creature that wants nothing of the party moves
var tick := 0
var time := 0.0
var beings: Array[Being] = []           # by uid
var spots := {}                         # column of the world -> who is there; the one on foot where a bird flies over it
var lost := {}                          # uid -> when it died
var _seed: int
var _awake := {}                        # cell -> Cell, on the canvas
var _dormant := {}
var _kept := {}                         # uid -> what a save tells of it, until its cell wakes
var _elsewhere := {}                    # ... and all of them, for the generator to leave them out
var _heroes := []
var _full := {}                         # pack -> how many it had at first
var _ground: Callable
var _ox := 0
var _oy := 0
var _wide := 0
var _high := 0
var _chunks: Array[Ground] = []         # of the canvas, null where nothing is awake
var _forage: PackedFloat64Array
var _prey: PackedFloat64Array
var _threat: PackedFloat64Array
var _capacity: PackedFloat64Array
var _walls := {}
var _ways := {}
# the minute in work
var _stage := 0
var _at := 0
var _px := 0
var _py := 0
var _taken := {}
var _middle := {}
var _next: PackedFloat64Array
var _more_prey: PackedFloat64Array
var _more_threat: PackedFloat64Array


func _init(world: World, of: Fauna, ground: Callable) -> void:
	w = world
	fauna = of
	_ground = ground
	_seed = w.seeded(["life"])


# --------------------------------------------------------------- cells ----
func is_awake(cell: Vector2i) -> bool:
	return _awake.has(cell)


func awake() -> Array:
	return _awake.keys()


## Who lives in a cell moves from now on. Its ground should be there already. Only between two minutes.
func wake(cell: Vector2i) -> void:
	if _awake.has(cell):
		return
	_stash()
	if _dormant.has(cell):
		_awake[cell] = _dormant[cell]
		_dormant.erase(cell)
		_refill(_awake[cell], cell)
	else:
		_awake[cell] = _derive(cell)
	beings.append_array(_awake[cell].asleep)
	_awake[cell].asleep = [] as Array[Being]
	_sort()
	_canvas()


func sleep(cell: Vector2i) -> void:
	_stash()
	var c: Cell = _awake[cell]
	var stay: Array[Being] = []
	for b in beings:
		if Vector2i(b.x, b.y) / World.CELL == cell:
			b.trail = 0.0
			c.asleep.append(b)
		else:
			stay.append(b)
	beings = stay
	_awake.erase(cell)
	_dormant[cell] = c
	_canvas()


func _sort() -> void:
	beings.sort_custom(func(a: Being, b: Being) -> bool: return a.uid < b.uid)


func _derive(cell: Vector2i) -> Cell:
	var c := Cell.new()
	c.capacity.resize(PATCHES * PATCHES)
	c.prey.resize(PATCHES * PATCHES)
	c.threat.resize(PATCHES * PATCHES)
	var lie := Relief.new(w)
	for px in range(PATCHES):
		for py in range(PATCHES):
			var gx := cell.x * World.CELL + px * GRID
			var gy := cell.y * World.CELL + py * GRID
			var g: Ground = _ground.call(Vector2i(gx / Ground.S, gy / Ground.S))
			var open := 0
			for y in range(gy % Ground.S, gy % Ground.S + GRID):
				for x in range(gx % Ground.S, gx % Ground.S + GRID):
					open += int(not g.wet[y * Ground.S + x] and not g.ice[y * Ground.S + x])
			if open:                                        # how much grass the land can carry
				var green := Relief.between(w.f.vegetation, lie.corners(gx + GRID / 2, gy + GRID / 2)) / 100.0
				c.capacity[px * PATCHES + py] = (0.15 + 0.85 * green) * (open / float(GRID * GRID))
	c.forage = c.capacity.duplicate()
	for b in _born(cell):
		_full[b.group] = _full.get(b.group, 0) + 1
		if not _is_lost(b.uid) and not _elsewhere.has(b.uid):
			c.asleep.append(b)
	for uid: int in _kept.keys():
		if Vector2i(int(_kept[uid].x), int(_kept[uid].y)) / World.CELL == cell:
			if not _is_lost(uid):
				c.asleep.append(_back(uid))
			_kept.erase(uid)
	return c


# ------------------------------------------------- over a save and back ----
## Those who are wounded, after the party, keep away from it or have been looked at, for a save. All others are as the generator puts them.
## ``heroes``: who may have looked at them.
func marks(heroes: Array) -> Dictionary:
	var out := {}
	for uid: int in _kept:
		out[str(uid)] = _kept[uid]
	var all: Array = beings.duplicate()
	for c: Cell in _dormant.values() + _awake.values():
		all.append_array(c.asleep)
	for b: Being in all:
		if b.hurt < 0.01 and b.trail <= time and b.calm <= time and b.lessons.is_empty():
			continue
		var seen := {}
		for i in range(heroes.size()):
			if b.lessons.has(heroes[i]):
				seen[str(i)] = b.lessons[heroes[i]]
		out[str(b.uid)] = {"species": b.species.key, "level": b.level, "x": b.x, "y": b.y, "home": [b.home_x, b.home_y], "group": b.group, "aspect": b.aspect, "hurt": b.hurt,
			"calm": b.calm, "trail": b.trail, "seen": seen, "at": time}
	return out


## What ``marks`` gave, before anybody has woken.
func recall(rows: Dictionary, heroes: Array) -> void:
	_heroes = heroes
	for uid: String in rows:
		_kept[int(uid)] = rows[uid]
		_elsewhere[int(uid)] = true


func _back(uid: int) -> Being:
	var row: Dictionary = _kept[uid]
	var b := Being.new()
	b.uid = uid
	b.species = Dungeon.species(row.species)
	b.level = int(row.level)
	b.x = int(row.x)
	b.y = int(row.y)
	b.home_x = int(row.home[0])
	b.home_y = int(row.home[1])
	b.group = row.group
	b.aspect = row.aspect
	b.domain = {"land": LAND, "water": WATER, "air": AIR}[b.species.medium]
	b.hunger = 0.6 * Lattice.point(uid, 0, 99, _seed)
	_dress(b)
	_remember(b, row)
	return b


func _remember(b: Being, row: Dictionary) -> void:
	b.hurt = maxf(0.0, row.hurt - (time - row.at) / (60 * HEAL_HOURS))
	b.calm = row.calm
	b.trail = row.trail
	for i: String in row.seen:
		if int(i) < _heroes.size():
			b.lessons[_heroes[int(i)]] = int(row.seen[i])


func _is_lost(uid: int) -> bool:
	return lost.has(uid) and time - lost[uid] < RESPAWN_DAYS * 1440


## Those of a cell that died long enough ago are back.
func _refill(c: Cell, cell: Vector2i) -> void:
	var due := lost.keys().filter(func(uid: int) -> bool: return not _is_lost(uid))
	if due.is_empty():
		return
	var here := {}
	for b in c.asleep + beings:
		here[b.uid] = true
	for b in _born(cell):
		if b.uid in due:
			lost.erase(b.uid)
			_elsewhere.erase(b.uid)
			if not here.has(b.uid):
				c.asleep.append(b)


## Everybody who lives in a cell, as the generator puts them.
func _born(cell: Vector2i) -> Array[Being]:
	var out: Array[Being] = []
	for f in fauna.populate(cell):
		var b := Being.new()
		b.uid = _uid([_seed, f.species.key, f.x, f.y, f.z])
		b.species = f.species
		b.level = f.level
		b.x = f.x
		b.y = f.y
		b.home_x = f.x
		b.home_y = f.y
		b.group = f.group
		b.domain = {"land": LAND, "water": WATER, "air": AIR}[f.species.medium]
		b.hunger = 0.6 * Lattice.point(b.uid, 0, 99, _seed)
		b.aspect = aspect_of(b.group, b.species)
		_dress(b)
		out.append(b)
	return out


static func _dress(b: Being) -> void:
	b.kin = b.species.level
	b.grazer = b.domain == LAND and b.species.diet == "grazer"
	b.hunter = b.domain == LAND and b.species.diet == "hunter"
	b.stalker = b.species.nature == "hunter"


static func _uid(keys: Array) -> int:
	return (Lattice.mix(keys) >> 1) & 0x7FFFFFFFFFFFFFFF


## What a pack of legend is steeped in, or nothing: it goes by the name of the pack, so all of it have the same.
func aspect_of(pack: String, species: Dictionary, level: int = -1) -> String:
	return aspect_for(w.seed_value, pack, species, species.level if level < 0 else level)


static func aspect_for(seed_: int, pack: String, species: Dictionary, level: int) -> String:
	if level < 3 or not species.steeped:
		return ""
	var rng := Lattice.rng(["aspect", seed_, pack])
	if rng.random() * 100 >= minf(45, 25 + (level - 3)):
		return ""
	var pool: Array = Tables.of("fauna").aspects.filter(func(a: Dictionary) -> bool: return level >= a.level)
	return rng.weighted(pool, pool.map(func(a: Dictionary) -> float: return a.weight)).key


# ----------------------------------------------------- after a fight ----
## All of these only between two minutes.
func remove(dead: Array) -> void:
	for b: Being in dead:
		b.dead = true
		lost[b.uid] = time
	beings = beings.filter(func(b: Being) -> bool: return not b.dead)
	_find_spots()


## The party got away from these, and they go after it: hunters wherever it goes, others within their range.
func follow(who: Array) -> void:
	for b: Being in who:
		b.trail = time + (HUNT_MINUTES if b.stalker else FOLLOW_MINUTES)
		b.calm = time + HEAD_START


## These let the party go.
func forget(who: Array) -> void:
	for b: Being in who:
		b.trail = 0.0
		b.calm = time + CALM_MINUTES


## [distance, being] of those within a radius of the party, the nearest first.
func near(radius: float) -> Array:
	var out := []
	for b in beings:
		var gap := _far(_short(b.x - party.x), b.y - party.y)
		if gap <= radius:
			out.append([gap, b])
	return Records.ordered(out, func(r: Array) -> Array: return [r[0], r[1].uid])


## The packs on the trail of the party, the nearest first: [distance, [being, ...]].
func followers() -> Array:
	var packs := {}
	for r: Array in near(1e9):
		if r[1].trail > time:
			packs.get_or_add(r[1].group, [r[0], []])[1].append(r[1])
	return packs.values().filter(func(p: Array) -> bool: return p[0] <= LOST_AT)


## Wandering monsters of a tile that were not on the map before. See ``wandering_pack`` in ``worldgen/play/rest.py``.
func wanderers(tile: int, level: float, dark: bool, rng: PyRandom) -> Array:
	var pool := []
	for r: Array in fauna.shares(tile, maxf(1, level), "land"):
		if not r[0].benign:
			pool.append([r[0], r[1] * (3.0 if dark and r[0].kind in Camp.NIGHT_KINDS else 1.0)])
	if pool.is_empty():
		return []
	var sp := Fauna._pick(pool, rng.random())
	var heads := rng.randint(int(sp.group[0]), int(sp.group[1]))
	var u := rng.random()
	if level >= Danger.LEVELS[Danger.HEADS_FROM - 1]:
		heads = maxi(heads, mini(Fauna.MAX_HEADS, int(Fauna.between(level, Danger.LEVELS, Danger.HEADS) + u)))
	heads = clampi(heads, 1, Camp.MAX_PACK)
	var out := []
	var aspect := aspect_of("wanderers:%d,%d:%d" % [tile % w.w, tile / w.w, heads], sp, Fauna._level_of(sp, level))
	for _k in range(heads):
		var b := Being.new()
		b.species = sp
		b.level = Fauna._level_of(sp, level)
		b.aspect = aspect
		_dress(b)
		if _overawed(b):
			return []
		out.append(b)
	return out


# -------------------------------------------------------------- canvas ----
## One grid over all cells that are awake.
func _canvas() -> void:
	_walls.clear()
	_ways.clear()
	spots.clear()
	if _awake.is_empty():
		_wide = 0
		_high = 0
		_chunks.clear()
		return
	var around := w.voxels() / World.CELL
	var first: Vector2i = _awake.keys()[0]
	var low := Vector2i(1 << 30, 1 << 30)
	var top := -low
	for c: Vector2i in _awake:
		var at := Vector2i(posmod(c.x - first.x + around / 2, around) - around / 2, c.y)
		low = low.min(at)
		top = top.max(at)
	_ox = (first.x + low.x) * World.CELL
	_oy = low.y * World.CELL
	_wide = (top.x - low.x + 1) * World.CELL
	_high = (top.y - low.y + 1) * World.CELL
	var side := World.CELL / Ground.S
	_chunks.clear()
	_chunks.resize(_wide / Ground.S * (_high / Ground.S))
	for f: String in ["_forage", "_prey", "_threat", "_capacity"]:
		var blank := PackedFloat64Array()
		blank.resize(_wide / GRID * (_high / GRID))
		set(f, blank)
	for c: Vector2i in _awake:
		var at := Vector2i(posmod(c.x - first.x + around / 2, around) - around / 2, c.y) - low
		for y in range(side):
			for x in range(side):
				var chunk := c * side + Vector2i(x, y)
				_chunks[(at.x * side + x) * (_high / Ground.S) + at.y * side + y] = _ground.call(chunk)
				for st: Layout.Structure in w.layout.in_chunk(chunk):
					if Layout.solid(st) and (st.kind == Layout.WALL or w.edition > 0):      # houses bar the way as walls do
						for wx in range(st.box.position.x, st.box.end.x):
							for wy in range(st.box.position.y, st.box.end.y):
								var on := Vector2i(posmod(wx - _ox, w.voxels()), wy - _oy)
								if on.x < _wide and on.y >= 0 and on.y < _high:
									_walls[on] = true
		_copy(_awake[c], at, false)
	_note()


## Puts grass and scents of a cell on the canvas, or takes them back.
func _copy(c: Cell, at: Vector2i, back: bool) -> void:
	var rows := _high / GRID
	for px in range(PATCHES):
		var there := (at.x * PATCHES + px) * rows + at.y * PATCHES
		for py in range(PATCHES):
			var i := px * PATCHES + py
			if back:
				c.forage[i] = _forage[there + py]
				c.prey[i] = _prey[there + py]
				c.threat[i] = _threat[there + py]
			else:
				_forage[there + py] = c.forage[i]
				_prey[there + py] = c.prey[i]
				_threat[there + py] = c.threat[i]
				_capacity[there + py] = c.capacity[i]


func _stash() -> void:
	for c: Vector2i in _awake:
		_copy(_awake[c], Vector2i(posmod(c.x * World.CELL - _ox, w.voxels()), c.y * World.CELL - _oy) / World.CELL, true)


## The height a creature of a domain is at in a column of the canvas, or NOWHERE.
func _stand(domain: int, lx: int, ly: int) -> int:
	if lx < 0 or ly < 0 or lx >= _wide or ly >= _high:
		return NOWHERE
	var g := _chunks[lx / Ground.S * (_high / Ground.S) + ly / Ground.S]
	if g == null:
		return NOWHERE
	var i := ly % Ground.S * Ground.S + lx % Ground.S
	if domain == LAND:
		if g.over[i]:                                        # on a bridge, as high as the banks
			return maxi(g.level[i] + 1 + int(g.wet[i] or g.ice[i]), g.surface[i] + 1)
		return NOWHERE if (g.wet[i] and not g.shallow[i]) or g.ice[i] else g.surface[i] + 1
	if domain == WATER:
		return g.surface[i] + 1 if g.wet[i] and not g.shallow[i] else NOWHERE
	return g.surface[i]


func _short(d: int) -> int:
	return posmod(d + w.voxels() / 2, w.voxels()) - w.voxels() / 2


static func _far(dx: float, dy: float) -> float:
	return sqrt(dx * dx + dy * dy)


# -------------------------------------------------------------- a minute ----
## A minute passes at once.
func step() -> void:
	begin()
	work()


## A minute begins, with the party where it is now. It has to be worked out before the next one.
func begin() -> void:
	_stage = 1
	_at = 0


## Goes on with the minute for ``budget`` microseconds. Returns whether it is over.
func work(budget: int = 1 << 60) -> bool:
	var until := Time.get_ticks_usec() + budget
	while _stage:
		match _stage:
			1:
				_eat()
				_go(2)
			2:                                              # grass and scents, a row at a time
				if _grow(_at):
					_go(3)
			3:
				_kill()
				_look_round()
				_go(4)
			4:
				if _at < beings.size():
					_choose(beings[_at])
					_at += 1
				else:
					_go(5)
			5:
				_move()
				_track()
				time += 1.0
				tick += 1
				_note()
				_go(0)
		if Time.get_ticks_usec() >= until:
			break
	return _stage == 0


func _go(stage: int) -> void:
	_stage = stage
	_at = 0


func busy() -> bool:
	return _stage != 0


## Everybody gets hungrier, and grazers eat where they stand.
func _eat() -> void:
	var rows := _high / GRID
	var n := _forage.size()
	_more_prey = PackedFloat64Array()
	_more_prey.resize(n)
	_more_threat = _more_prey.duplicate()
	var want := {}
	for b in beings:
		b.lx = posmod(b.x - _ox, w.voxels())
		b.ly = b.y - _oy
		if not b.grazer and not b.hunter:
			b.hunger = 0.0
			continue
		b.hunger = minf(1.0, b.hunger + HUNGER_RATE)
		var i := b.lx / GRID * rows + b.ly / GRID
		if b.hunter:
			_more_threat[i] += 0.1 * b.kin
		else:
			_more_prey[i] += 0.2
			if b.hunger > 0.05:
				want[i] = want.get(i, 0.0) + FORAGE_BITE
	var eaten := {}
	for b in beings:
		if b.grazer and b.hunger > 0.05:
			var i := b.lx / GRID * rows + b.ly / GRID
			var got := FORAGE_BITE * minf(1.0, _forage[i] / maxf(want[i], 1e-9))      # a crowded patch is shared
			eaten[i] = eaten.get(i, 0.0) + got
			b.hunger = maxf(0.0, b.hunger - FORAGE_RELIEF * got / FORAGE_BITE)
	for i: int in eaten:
		_forage[i] -= eaten[i]
	_next = PackedFloat64Array()
	_next.resize(n)


## One row of the grass or of a scent; true after the last one.
func _grow(row: int) -> bool:
	var rows := _wide / GRID
	var cols := _high / GRID
	if row == 3 * rows:
		return true
	var x := row % rows
	var up := (maxi(x - 1, 0) - x) * cols
	var down := (mini(x + 1, rows - 1) - x) * cols
	var from := x * cols
	if row < rows:
		for y in range(cols):
			var i := from + y
			var cap := _capacity[i]
			if cap <= 0.0:
				continue
			var v := _forage[i]
			var near := (_forage[i + up] + _forage[i + down] + _forage[i - int(y > 0)] + _forage[i + int(y < cols - 1)]) / 4.0
			_next[i] = clampf(v + FORAGE_GROWTH * (cap - v) * (0.25 + 0.75 * clampf(near / maxf(cap, 1e-6), 0, 1)), 0.0, cap)
	else:
		var s := _prey if row < 2 * rows else _threat
		var more := _more_prey if row < 2 * rows else _more_threat
		for y in range(cols):
			var i := from + y
			var v := s[i]
			v += SCENT_SPREAD * ((s[i + up] + s[i + down] + s[i - int(y > 0)] + s[i + int(y < cols - 1)]) / 4.0 - v)
			_next[i] = v * SCENT_FADE + more[i]
	if x == rows - 1:
		var done := _next
		_next = PackedFloat64Array()
		_next.resize(done.size())
		match row / rows:
			0: _forage = done
			1: _prey = done
			2: _threat = done
	_at += 1
	return false


## Hungry hunters next to prey kill it.
func _kill() -> void:
	var prey := {}
	for b in beings:
		if b.grazer:
			prey[Vector2i(b.lx, b.ly)] = b
	for b in beings:
		if not b.hunter or b.hunger < HUNT_HUNGER or Lattice.point(b.uid, tick, 1, _seed) >= HUNT_SUCCESS:
			continue
		for k in range(1, 9):
			var victim: Being = prey.get(Vector2i(clampi(b.lx + DX[k], 0, _wide - 1), clampi(b.ly + DY[k], 0, _high - 1)))
			if victim and victim.kin <= b.kin:
				if not victim.dead:
					victim.dead = true
					lost[victim.uid] = time
					b.hunger = 0.0
				break


## Who stands where, and the middle of every pack.
func _look_round() -> void:
	_taken.clear()
	_middle.clear()
	for b in beings:
		if not b.dead:
			_taken[Vector3i(b.lx, b.ly, b.domain)] = true
		var m: Vector3i = _middle.get(b.group, Vector3i.ZERO)
		_middle[b.group] = m + Vector3i(b.lx, b.ly, 1)
	_px = posmod(party.x - _ox, w.voxels())
	_py = party.y - _oy
	if party_there:
		_taken[Vector3i(_px, _py, LAND)] = true


func _overawed(b: Being) -> bool:
	return b.level <= party_level - OVERAWED and not b.stalker


## Whether it starts fights. What lives alone does not, see ``Fauna.strays``.
static func _fierce(b: Being) -> bool:
	return b.species.temper == "hostile" and not b.group.begins_with(Fauna.STRAY)


## Whether it goes for the party where it meets it.
func attacks(b: Being) -> bool:
	return b.calm <= time and (b.trail > time or _fierce(b) and not _overawed(b) and b.hurt <= UNFIT[b.species.nature])


## How fast it flees in this minute: it tires, so that a party that stays behind it catches it.
static func flight(b: Being, pace: float) -> float:
	b.flown = minf(b.flown + 1, 2 * BREATH)
	return pace if b.flown <= BREATH else minf(pace, TIRED)


## A creature rates the nine columns around it and picks the best one.
func _choose(b: Being) -> void:
	var sp := b.species
	b.mood = WANDER
	var threat := 0.0
	var forage := 0.0
	var prey := 0.0
	var keen := 0.0
	if b.grazer:
		threat = _sample(_threat, b.lx, b.ly) / b.kin
		b.mood = FLEE if threat > 0.05 else GRAZE if b.hunger > 0.1 else WANDER
	elif b.hunter:
		keen = clampf((b.hunger - HUNT_HUNGER) / (1 - HUNT_HUNGER), 0, 1)
		b.mood = HUNT if keen > 0 else REST
	var up: bool = sp.active != ("day" if night else "night")
	var pace: float = sp.pace * (1.0 if up else OFF_HOURS_PACE) * leisure
	var roam: float = sp.roam
	var shy := false
	var comes := false
	var near := 0.0
	if party_there:
		near = _far(_short(b.lx - _px), b.ly - _py)
		var noticed: bool = near <= sp.senses * (1.0 if up else OFF_HOURS_SENSES)
		var follows := b.trail > time and b.calm <= time
		if not noticed and _fierce(b) and sp.nature == "territorial" and up:      # all of its land is watched
			noticed = _far(_short(b.home_x - party.x), b.home_y - party.y) <= roam + sp.chase
		shy = noticed and sp.temper == "shy"
		comes = follows or noticed and _fierce(b) and b.calm <= time and b.hurt <= UNFIT[sp.nature] and not _overawed(b)
		if comes:
			if up and b.stalker and not follows:            # a hunter that has seen the party does not let up
				b.trail = time + HUNT_MINUTES
			roam += maxf(sp.chase, 10) if follows else float(sp.chase)
			b.mood = CHASE
		elif shy:
			b.mood = FLEE
		if comes or shy:
			pace = maxf(pace, 0.9)
		if shy and Ranks.on:
			pace = flight(b, pace)
			roam = minf(roam, TERRITORY)
		if b.trail > time and b.stalker:
			pace = 0.0                                      # it moves in ``_track``
	if not shy:
		b.flown = maxf(0.0, b.flown - 0.5)
	var hx := _short(b.x - b.home_x)
	var hy := b.y - b.home_y
	var away := _far(hx, hy)
	var steps := PackedFloat64Array()
	if _walls and b.domain == LAND and away > roam and not comes:
		steps = _way_home(b)
		if steps:
			away = roam + steps[0]
	if away > roam + 1 and not (shy and Ranks.on):
		b.mood = RETURN
	var idle := b.dead or Lattice.point(b.uid, tick, 2, _seed) >= pace
	b.choice = 0
	if idle:
		if b.mood == WANDER:
			b.mood = REST
		return
	var here := _stand(b.domain, b.lx, b.ly)
	var middle: Vector3i = _middle[b.group]
	var mx := float(middle.x) / middle.z
	var my := float(middle.y) / middle.z
	var best := -INF
	if b.grazer:
		forage = _sample(_forage, b.lx, b.ly)
	elif keen > 0:
		prey = _sample(_prey, b.lx, b.ly)
	for k in range(9):
		var tx: int = b.lx + DX[k]
		var ty: int = b.ly + DY[k]
		var home := away
		if k > 0:
			var there := _stand(b.domain, tx, ty)
			if there == NOWHERE or _taken.has(Vector3i(tx, ty, b.domain)) or (b.domain == LAND and (_walls.has(Vector2i(tx, ty)) or (here >= 0 and absi(there - here) > CLIMB))):
				continue
			home = roam + steps[k] if steps else _far(_short(b.x + DX[k] - b.home_x), hy + DY[k])
			if home > roam and home > away:                 # the range is a leash, not a wish
				continue
		var score := Lattice.point(b.uid, tick, k + 10, _seed)
		if k == 0:
			score += 0.3
		elif b.heading > 0:                                 # on the way it was going: a walk, not a jitter
			score += 0.5 - 0.25 * absi(posmod(k - b.heading + 4, 8) - 4)
		if b.grazer:
			if k == 0:
				score += 1.5 * b.hunger * forage            # good grass: stay and eat
			else:
				score += 14.0 * b.hunger * (_sample(_forage, tx, ty) - forage) - 30.0 * (_sample(_threat, tx, ty) / b.kin - threat)
		elif b.hunter:
			if k == 0:
				score += 0.6 * (1 - ceilf(keen))            # a full hunter lies around
			elif keen > 0:
				score += 40.0 * keen * (_sample(_prey, tx, ty) - prey)
		if comes or shy:
			if k == 0:
				score -= 1.0
			else:
				var gap := _far(_short(tx - _px), ty - _py)
				score += 3.0 * (gap - near if shy else near - gap)
		score -= 2.5 * maxf(0.0, home - roam)
		if sp.herd > 0:
			score -= sp.herd * maxf(0.0, _far(tx - mx, ty - my) - 4.0)
		if score > best:
			best = score
			b.choice = k
	if b.choice == 0:
		b.heading = 0
		if b.mood == WANDER:
			b.mood = REST


## Grass or scent at a column, blended between the four nearest patches.
func _sample(f: PackedFloat64Array, lx: int, ly: int) -> float:
	var across := _wide / GRID
	var rows := _high / GRID
	var u := clampf((lx + 0.5) / GRID - 0.5, 0, across - 1)
	var v := clampf((ly + 0.5) / GRID - 0.5, 0, rows - 1)
	var x0 := mini(int(u), across - 2)
	var y0 := mini(int(v), rows - 2)
	var fx := u - x0
	var fy := v - y0
	var i := x0 * rows + y0
	return f[i] * (1 - fx) * (1 - fy) + f[i + rows] * fx * (1 - fy) + f[i + 1] * (1 - fx) * fy + f[i + rows + 1] * fx * fy


## All go where they want to; where two want the same column, the first gets it. Then the young are born.
func _move() -> void:
	var got := {}
	for b in beings:
		if b.choice == 0:
			continue
		var to := Vector3i(b.lx + DX[b.choice], b.ly + DY[b.choice], b.domain)
		if got.has(to):
			b.heading = 0
			continue
		got[to] = true
		b.heading = b.choice
		b.lx = to.x
		b.ly = to.y
		b.x = posmod(_ox + to.x, w.voxels())
		b.y = _oy + to.y
	var left: Array[Being] = beings.filter(func(b: Being) -> bool: return not b.dead)
	var size := {}
	for b in left:
		size[b.group] = size.get(b.group, 0) + 1
	var fertile := left.filter(func(b: Being) -> bool:
		return b.grazer and b.hunger < 0.35 and size[b.group] < _full[b.group] and Lattice.point(b.uid, tick, 3, _seed) < BIRTH_RATE)
	beings = left
	if fertile.is_empty():
		return
	var full := {}
	for b in left:
		if b.domain == LAND:
			full[Vector2i(b.lx, b.ly)] = true
	for b: Being in fertile:
		if size[b.group] >= _full[b.group]:
			continue
		for k in range(1, 9):
			var at := Vector2i(b.lx + DX[k], b.ly + DY[k])
			var z := _stand(LAND, at.x, at.y)
			if z == NOWHERE or full.has(at) or _walls.has(at) or absi(z - _stand(LAND, b.lx, b.ly)) > CLIMB:
				continue
			full[at] = true
			size[b.group] += 1
			var young := Being.new()
			young.uid = _uid([b.uid, tick, "young"])
			young.species = b.species
			young.level = int(b.species.level)
			young.domain = b.domain
			young.group = b.group
			young.aspect = b.aspect
			young.home_x = b.home_x
			young.home_y = b.home_y
			young.lx = at.x
			young.ly = at.y
			young.x = posmod(_ox + at.x, w.voxels())
			young.y = _oy + at.y
			young.hunger = 0.3
			young.mood = REST
			_dress(young)
			b.hunger = 0.5
			beings.append(young)
			break
	_sort()


## Hunters on the trail walk the shortest way to the party, around walls and through gates.
func _track() -> void:
	if not party_there:
		return
	var on := beings.filter(func(b: Being) -> bool: return b.stalker and b.trail > time and b.calm <= time)
	if on.is_empty():
		return
	var full := {}
	for b in beings:
		full[Vector3i(b.lx, b.ly, b.domain)] = true
	var goal := Vector2i(_px, _py)
	for b: Being in on:
		if _far(_px - b.lx, _py - b.ly) > LOST_AT:
			b.trail = 0.0
			continue
		var stride := clampf(1.0 + PACE_PER_SPEED * (b.species.speed - party_speed), 0.6, 1.6)
		var steps := int(stride) + int(Lattice.point(b.uid, tick, 4, _seed) < fmod(stride, 1.0))
		full.erase(Vector3i(b.lx, b.ly, b.domain))
		if steps:
			var way := _way(b.domain, Vector2i(b.lx, b.ly), goal, full)
			if way:
				var at := way[mini(steps, way.size()) - 1]
				b.lx = at.x
				b.ly = at.y
				b.x = posmod(_ox + at.x, w.voxels())
				b.y = _oy + at.y
		full[Vector3i(b.lx, b.ly, b.domain)] = true
		b.mood = CHASE


## Columns to walk from a place until next to the goal; none when there, or when there is no way.
func _way(domain: int, start: Vector2i, goal: Vector2i, full: Dictionary) -> Array[Vector2i]:
	var came := {start: start}
	var cost := {start: 0}
	var out: Array[Vector2i] = []
	var gap := func(p: Vector2i) -> int: return maxi(absi(p.x - goal.x), absi(p.y - goal.y))
	var edge := [[gap.call(start), 0, start.x, start.y]]
	while edge and came.size() < FARTHEST:
		var top := _pop(edge)
		var p := Vector2i(top[2], top[3])
		if gap.call(p) <= 1:
			while p != start:
				out.append(p)
				p = came[p]
			out.reverse()
			return out
		var here := _stand(domain, p.x, p.y)
		for k in range(1, 9):
			var q := Vector2i(p.x + DX[k], p.y + DY[k])
			var there := _stand(domain, q.x, q.y)
			if there == NOWHERE or q == goal or full.has(Vector3i(q.x, q.y, domain)):
				continue
			if domain == LAND and (_walls.has(q) or (here >= 0 and absi(there - here) > CLIMB)):
				continue
			var c: int = cost[p] + 1
			if c < cost.get(q, 1 << 30):
				cost[q] = c
				came[q] = p
				_push(edge, [c + gap.call(q), absi(q.x - goal.x) + absi(q.y - goal.y), q.x, q.y])
	return out


static func _push(heap: Array, item: Array) -> void:
	heap.append(item)
	var i := heap.size() - 1
	while i > 0 and item < heap[(i - 1) / 2]:
		heap[i] = heap[(i - 1) / 2]
		i = (i - 1) / 2
	heap[i] = item


static func _pop(heap: Array) -> Array:
	var top: Array = heap[0]
	var last: Array = heap.pop_back()
	if heap.is_empty():
		return top
	var i := 0
	while 2 * i + 1 < heap.size():
		var c := 2 * i + 1
		if c + 1 < heap.size() and heap[c + 1] < heap[c]:
			c += 1
		if not heap[c] < last:
			break
		heap[i] = heap[c]
		i = c
	heap[i] = last
	return top


## Steps home from the nine columns around a creature, if a wall lies between it and its home; else nothing.
func _way_home(b: Being) -> PackedFloat64Array:
	var out := PackedFloat64Array()
	var home := Vector2i(posmod(b.home_x - _ox, w.voxels()), b.home_y - _oy)
	if home.x >= _wide or home.y < 0 or home.y >= _high:
		return out
	var at := Vector2i(b.lx, b.ly)
	var low := home.min(at)
	var top := home.max(at) + Vector2i.ONE
	if not _ways.has(home):
		var between := Rect2i(low, top - low)
		if not _walls.keys().any(func(p: Vector2i) -> bool: return between.has_point(p)):
			return out
	var kept: Array = _ways.get(home, [])
	if kept.is_empty() or not Rect2i(kept[0] + Vector2i.ONE, kept[1] - Vector2i(2, 2)).has_point(at):
		low = (low - Vector2i.ONE * DETOUR).max(Vector2i.ZERO)
		top = (top + Vector2i.ONE * DETOUR).min(Vector2i(_wide, _high))
		var size := top - low
		var far := Grid.filled(size.x * size.y, INF)
		far[(home.x - low.x) * size.y + home.y - low.y] = 0
		var edge: Array[Vector2i] = [home]
		var n := 0
		while edge:                                         # rings of columns, each one step farther
			n += 1
			var ring: Array[Vector2i] = []
			for p in edge:
				var here := NOWHERE if _walls.has(p) else _stand(LAND, p.x, p.y)
				for k in range(1, 9):
					var q := Vector2i(p.x + DX[k], p.y + DY[k])
					if q.x < low.x or q.y < low.y or q.x >= top.x or q.y >= top.y:
						continue
					var i := (q.x - low.x) * size.y + q.y - low.y
					if far[i] != INF or _walls.has(q):
						continue
					var z := _stand(LAND, q.x, q.y)
					if z >= 0 and absi(z - here) <= CLIMB:
						far[i] = n
						ring.append(q)
			edge = ring
		kept = [low, size, far]
		_ways[home] = kept
	var any := false
	for k in range(9):
		var q: Vector2i = Vector2i(clampi(b.lx + DX[k], 0, _wide - 1), clampi(b.ly + DY[k], 0, _high - 1)) - kept[0]
		q = q.clamp(Vector2i.ZERO, kept[1] - Vector2i.ONE)
		out.append(kept[2][q.x * kept[1].y + q.y])
		any = any or out[k] < INF
	return out if any and (out[0] < INF or _walls.has(at)) else PackedFloat64Array()


func _note() -> void:
	for b in beings:
		b.hurt = maxf(0.0, b.hurt - 1.0 / (60 * HEAL_HOURS)) if b.hurt else 0.0
	_find_spots()


func _find_spots() -> void:
	spots.clear()
	for b in beings:
		var at := Vector2i(b.x, b.y)
		if b.domain == LAND or not spots.has(at):
			spots[at] = b
