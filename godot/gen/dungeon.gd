class_name Dungeon
extends RefCounted
## The floors under ruins, lairs, vaults and towns: rooms and passages, who guards them, and what lies there.
## See ``worldgen/dungeon/gen.py``. For the same seed all of it is what the Python game digs.

const WALL := 35                        # "#": the tiles are the letters of the Python game
const FLOOR := 46                       # "."
const DOOR := 43                        # "+"
const LOCKED := 76                      # "L"
const SECRET := 83                      # "S"
const SIDES: Array[Vector2i] = [Vector2i(0, -1), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1)]      # north first
const AROUND: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]     # ... and as one searches
const SIZE := 28                        # tiles per side
const BOSS_EVERY := 3
const BOSS_LEVELS_ABOVE := 2
const TITAN_LEVELS_ABOVE := 3
const TITAN_FADES_FROM := 17
const TITAN_FADE := 0.008
const LIEUTENANT_LEVELS := 2
const GUARD_LEVELS := 1
const BOSS_READY := 2                   # levels above its floor at which a party is ready for a boss
const EARLY := 8                        # up to this tier bosses are gentler
const BOSS_EDGE := [[9, 1.0], [14, 1.12], [32, 1.12], [47, 1.0]]
const EARLY_MIGHT := 0.8
const SWARM_LEVEL := 0.75
const LONERS := {1: 0.6, 2: 0.65, 3: 0.8}
const SMALL_FRY := 7
const WARLORD_GIFT_CHANCE := 0.7
const MIN_CHOICE := 3
const KINDS := {"standard": 55, "horde": 30, "unique": 15}
const ROOM_ENCOUNTER_CHANCE := 0.6
const FIRST_FLOOR_PACKS := 0.6
const MIN_HORDE := 3
const SMOTHER_TIER := 8                 # monster level from which floors smother magic light, and how many
const SMOTHER_SHARE := 0.25
const SYLLABLES := ["gor", "mal", "ash", "vek", "dra", "ul", "thu", "zar", "nok", "bel", "ix", "mor", "ka", "ren", "og", "sha"]


class Room:
	var id: int
	var box: Rect2i
	var kind := "room"                  # entry, room, vault (locked), secret, boss
	var doors: Array[Vector2i] = []

	func _init(id_: int, box_: Rect2i, kind_: String = "room") -> void:
		id = id_
		box = box_
		kind = kind_

	func center() -> Vector2i:
		return box.position + box.size / 2

	func tiles() -> Array[Vector2i]:
		var out: Array[Vector2i] = []
		for y in range(box.position.y, box.end.y):
			for x in range(box.position.x, box.end.x):
				out.append(Vector2i(x, y))
		return out


class Trap:
	var kind: String
	var difficulty: int                 # to notice it and to disarm it

	func _init(kind_: String, difficulty_: int) -> void:
		kind = kind_
		difficulty = difficulty_


class Chest:
	var id: int
	var level: int                      # of what is inside
	var rich := 1.0
	var trap := ""
	var locked := false
	var difficulty := 50


class Fountain:
	var id: int
	var kind: String
	var sips: int                       # then it runs dry


## An encounter that waits in a room.
class Pack:
	var id: int
	var room: int
	var kind: String                    # standard, horde, unique, boss
	var groups: Array                   # [species, monster level, count]
	var name := ""                      # of a unique monster or boss, whose group is the first
	var variant := ""                   # of a boss: titan, warlord, queen
	var gifts: Array = []               # commands with which a boss helps its followers
	var lieutenants: Array = []         # names of the single monsters in the groups after the first
	var might := 1.0                    # factor on the strength of a boss and its lieutenants

	func _init(id_: int, room_: int, kind_: String, groups_: Array, name_: String = "") -> void:
		id = id_
		room = room_
		kind = kind_
		groups = groups_
		name = name_

	func level() -> int:
		return groups.map(func(g: Array) -> int: return g[1]).max()

	func describe() -> String:
		var names := ([name] if name else []) + lieutenants
		var parts := []
		for i in range(groups.size()):
			var g: Array = groups[i]
			var who: String = names[i] if i < names.size() else Dungeon.called(g[0])
			parts.append("%d x %s (level %d)" % [g[2], who, g[1]] if g[2] > 1 else "%s (level %d)" % [who, g[1]])
		return ", ".join(parts)


class Floor:
	var depth: int                      # 1 is the first below the ground
	var tier: int                       # monster level
	var size: int
	var grid := PackedByteArray()       # in rows
	var rooms: Array[Room] = []
	var up: Vector2i
	var down: Variant = null            # null on the last floor
	var traps := {}                     # place -> Trap
	var chests := {}
	var fountains := {}
	var packs := {}                     # room -> Pack
	var wandering: Array[Pack] = []     # may turn up in the corridors
	var boss := -1                      # room of the boss
	var gate: Variant = null            # where the portal of a slain boss opens

	func tile(at: Vector2i) -> int:
		return grid[at.y * size + at.x] if at.x >= 0 and at.y >= 0 and at.x < size and at.y < size else WALL

	func room_at(at: Vector2i) -> Room:
		for r in rooms:
			if r.box.has_point(at):
				return r
		return null

	## The room of a tile; the niche of a stair belongs to the room it opens into.
	func room_of(at: Vector2i) -> Room:
		var room := room_at(at)
		if room == null and (at == up or (down != null and at == down)):
			for d in SIDES:
				room = room_at(at + d)
				if room:
					break
		return room

	## Openings in the wall around a room.
	func ways(room: Room) -> Array[Vector2i]:
		var out: Array[Vector2i] = []
		var b := room.box
		for x in range(b.position.x - 1, b.end.x + 1):
			for y in range(b.position.y - 1, b.end.y + 1):
				var beside := x >= b.position.x and x < b.end.x
				var level := y >= b.position.y and y < b.end.y
				if beside != level and grid[y * size + x] != WALL:
					out.append(Vector2i(x, y))
		return out

	## Tiles just inside and outside of the openings of a room.
	func thresholds(room: Room) -> Dictionary:
		var out := {}
		for d in ways(room):
			for s in SIDES:
				out[d + s] = true
		return out

	## Tiles of a room where something can stand without being in the way, the best kind only: in a corner, or along a wall.
	func places(room: Room, solid: Dictionary = {}, corners: bool = true) -> Array[Vector2i]:
		var tiles := room.tiles()
		var ahead := thresholds(room)
		var here := {}
		for t in tiles:
			if solid.has(t):
				here[t] = true
		var walls := {}
		for t in tiles:
			if not ahead.has(t) and not here.has(t) and t != room.center():
				walls[t] = 0
				for d in SIDES:
					walls[t] += int(tile(t + d) == WALL)
		for want: int in ([2, 1] if corners else [1, 2]):
			var best: Array[Vector2i] = []
			for t: Vector2i in walls:
				if walls[t] == want:
					var with := here.duplicate()
					with[t] = true
					if Dungeon._passes(tiles, with):
						best.append(t)
			if best:
				return best
		return []

	## Tile -> steps from a place, in the order in which they are found.
	func distances(from: Vector2i, through: Array = [FLOOR, DOOR]) -> Dictionary:
		var seen := {from: 0}
		var line: Array[Vector2i] = [from]
		var k := 0
		while k < line.size():
			var at := line[k]
			k += 1
			for d in AROUND:
				var n := at + d
				if not seen.has(n) and n.x >= 0 and n.y >= 0 and n.x < size and n.y < size and grid[n.y * size + n.x] in through:
					seen[n] = seen[at] + 1
					line.append(n)
		return seen

	## The rows of the floor as text, as in the Python game: < > stairs, F fountain, C chest, ^ trap, M monsters, B boss.
	func text() -> Array:
		var g := grid.duplicate()
		for at: Vector2i in traps:
			g[at.y * size + at.x] = 94
		for at: Vector2i in chests:
			g[at.y * size + at.x] = 67
		for at: Vector2i in fountains:
			g[at.y * size + at.x] = 70
		for p: Pack in packs.values():
			var c := rooms[p.room].center()
			if g[c.y * size + c.x] == FLOOR:
				g[c.y * size + c.x] = 66 if p.kind == "boss" else 77
		g[up.y * size + up.x] = 60
		if down != null:
			g[down.y * size + down.x] = 62
		return range(size).map(func(y: int) -> String: return g.slice(y * size, (y + 1) * size).get_string_from_ascii())


var seed_value: int
var name := "Dungeon"
var theme := "lair"
var surface_level := 1
var floors: Array[Floor] = []
var site_id := -1
var danger := 1                         # of the land above: how long its bosses stay dead
var trials := {}                        # "legendary", "divine" -> skills it is earned for in the hall of the last boss

static var _species_by_key := {}
static var _themes := {}


static func table() -> Dictionary:
	return Tables.of("dungeon")


static func theme_table(key: String) -> Dictionary:
	if _themes.is_empty():
		for t: Dictionary in table().themes:
			_themes[t.key] = t
	return _themes[key]


## A species of the surface or of the deep.
static func species(key: String) -> Dictionary:
	if _species_by_key.is_empty():
		var f: Dictionary = Tables.of("fauna")
		for s: Dictionary in f.species + f.deep:
			_species_by_key[s.key] = s
	return _species_by_key[key]


static func called(key: String) -> String:
	return species(key).name


## A dungeon on its own. ``count`` is rounded up to a multiple of three.
static func generate(seed_: int, level: int = 1, count: int = 3, theme_: String = "lair", name_: String = "Dungeon") -> Dungeon:
	var d := Dungeon.new()
	d.seed_value = seed_
	d.name = name_
	d.theme = theme_
	d.surface_level = maxi(1, level)
	count = maxi(1, ceili(count / 3.0)) * 3
	for k in range(1, count + 1):
		d.floors.append(_build(seed_, k, d.surface_level + k, theme_, k == count))
	return d


func depth() -> int:
	return floors.size()


func floor_at(n: int) -> Floor:
	return floors[n - 1]


## Does this floor smother magic light, so that only fire burns bright? Some deep ones do, never the first.
func smothers(n: int) -> bool:
	return n > 1 and floor_at(n).tier >= SMOTHER_TIER and Lattice.rng(["smother", seed_value, n]).random() < SMOTHER_SHARE


func _wanted(n: int) -> int:
	var f := floor_at(n)
	return f.tier + (0 if n == 1 else BOSS_READY if f.boss >= 0 else 1)


## Party level at which a floor can be cleared without losing more than a member or two.
func recommended(n: int) -> int:
	return mini(int(Rules.rule("max_level")), _wanted(n))


func recommended_text(n: int) -> String:
	return "%d%s" % [recommended(n), "+" if _wanted(n) > recommended(n) else ""]


# ------------------------------------------------------------ monsters ----
## A dweller of the theme whose own level lies in a range, widened downwards until there are a few to choose from.
static func _species(rng: PyRandom, lo: int, hi: int, of: String, solo: bool = false) -> Dictionary:
	var pool: Array = theme_table(of).roster.map(func(k: String) -> Dictionary: return species(k))
	lo = maxi(1, lo)
	hi = maxi(1, hi)
	var below := pool.filter(func(c: Dictionary) -> bool: return c.level <= hi)
	if below.is_empty():
		below = pool.filter(func(c: Dictionary) -> bool: return c.level == pool[0].level)
	var levels := below.map(func(c: Dictionary) -> int: return int(c.level))
	levels.sort()
	levels.reverse()
	lo = mini(lo, levels.slice(0, MIN_CHOICE)[-1])
	var fit := below.filter(func(c: Dictionary) -> bool: return c.level >= lo)
	return rng.weighted(fit, fit.map(func(c: Dictionary) -> float: return (1.0 + c.level - lo) * ((2.0 if c.group[1] <= 2 else 0.5) if solo else 1.0)))


static func unique_name(rng: PyRandom, key: String) -> String:
	var word := ""
	for _k in range(rng.randint(2, 3)):
		word += rng.choice(SYLLABLES)
	return "%s %s, %s" % [Words.upper(word), rng.choice(table().epithets), called(key)]


static func make_pack(rng: PyRandom, id: int, room: int, kind: String, tier: int, of: String, size: float = 1.0) -> Pack:
	tier = maxi(1, tier)
	if kind == "horde" and tier < 2:
		kind = "standard"
	if kind == "standard":
		var s := _species(rng, tier - 2, tier, of)
		return Pack.new(id, room, kind, [[s.key, tier, maxi(1, Rules.rounded(size * rng.randint(int(s.group[0]), mini(int(s.group[1]), 6))))]])
	if kind == "horde":
		var s := _species(rng, tier - 4, tier - 1, of)
		var base := rng.randint(int(s.group[0]), mini(int(s.group[1]), 6))
		return Pack.new(id, room, kind, [[s.key, mini(int(s.level), tier - 1), maxi(MIN_HORDE, Rules.rounded(size * mini(9, base + 2 + base / 2)))]])
	if kind == "unique":
		var s := _species(rng, tier - 1, tier + 1, of, true)
		return Pack.new(id, room, kind, [[s.key, tier + 1, 1]], unique_name(rng, s.key))
	return make_boss(rng, id, room, tier, of)


static func boss_edge(tier: float) -> float:
	if tier <= BOSS_EDGE[0][0]:
		return BOSS_EDGE[0][1]
	for k in range(BOSS_EDGE.size() - 1):
		var a: Array = BOSS_EDGE[k]
		var b: Array = BOSS_EDGE[k + 1]
		if tier <= b[0]:
			return a[1] + (b[1] - a[1]) * (tier - a[0]) / (b[0] - a[0])
	return BOSS_EDGE[-1][1]


## A titan stands alone, a warlord behind guards and lieutenants, a queen behind a swarm.
static func make_boss(rng: PyRandom, id: int, room: int, tier: int, of: String, variant_: String = "") -> Pack:
	var t := theme_table(of)
	var variant: String = variant_ if variant_ else rng.weighted(t.bosses.keys(), t.bosses.values())
	var s := _species(rng, tier - 1, tier + BOSS_LEVELS_ABOVE, of, true)
	var name_ := unique_name(rng, s.key)
	var early := int(tier <= EARLY)
	var might_ := Grid.dec(boss_edge(tier) * t.might * minf(1.0, EARLY_MIGHT + (1 - EARLY_MIGHT) * (tier - 1) / EARLY), 2)
	var out: Pack
	if variant == "titan":
		out = Pack.new(id, room, "boss", [[s.key, tier + TITAN_LEVELS_ABOVE, 1]], name_)
		might_ = Grid.dec(might_ * (1 - TITAN_FADE * mini(20, maxi(0, tier - TITAN_FADES_FROM))), 2)
	elif variant == "warlord":
		var aide := _species(rng, tier - 1, tier + 1, of, true)
		var aides := []
		for _k in range(rng.randint(1, 2)):
			aides.append([aide.key, maxi(1, tier + LIEUTENANT_LEVELS - early), 1])
		var guard := _species(rng, tier - 2, tier, of)
		var guards := [guard.key, maxi(1, tier + GUARD_LEVELS - early), maxi(2, mini(7, Rules.rounded(might_ * rng.randint(4, 5)) - 2 * (aides.size() - 1)))]
		var gifts := [rng.choice(t.gifts)] if rng.random() < WARLORD_GIFT_CHANCE else []
		out = Pack.new(id, room, "boss", [[s.key, tier + BOSS_LEVELS_ABOVE, 1]] + aides + [guards], name_)
		out.gifts = gifts
		for a: Array in aides:
			out.lieutenants.append(unique_name(rng, a[0]))
	else:
		var brood := _species(rng, tier - 4, tier - 1, of)
		var level := maxi(1, Rules.rounded(tier * SWARM_LEVEL) - tier / 18)
		var size := mini(18, Rules.rounded(might_ * rng.randint(9, 12) * LONERS.get(int(brood.group[1]), 1.0)) + maxi(0, SMALL_FRY - tier))
		var gifts := ["brood", rng.choice(t.gifts.filter(func(g: String) -> bool: return g != "mend"))]
		out = Pack.new(id, room, "boss", [[s.key, tier + BOSS_LEVELS_ABOVE, 1], [brood.key, level, size - size / 2], [brood.key, level, size / 2]],
			"%s, %s of the %s" % [name_.get_slice(",", 0), t.ruler, Words.plural(called(brood.key))])
		out.gifts = gifts
	out.variant = variant
	out.might = might_
	return out


# -------------------------------------------------------------- floors ----
static func _corridor(f: Floor, a: Vector2i, b: Vector2i, rng: PyRandom) -> void:
	var sideways := rng.random() < 0.5
	while a != b:
		if (sideways and a.x != b.x) or a.y == b.y:
			a.x += 1 if b.x > a.x else -1
		else:
			a.y += 1 if b.y > a.y else -1
		if f.tile(a) == WALL:
			f.grid[a.y * f.size + a.x] = FLOOR


static func _free(f: Floor, box: Rect2i) -> bool:
	var wide := box.grow(1)
	if wide.position.x < 1 or wide.position.y < 1 or wide.end.x > f.size - 1 or wide.end.y > f.size - 1:
		return false
	for y in range(wide.position.y, wide.end.y):
		for x in range(wide.position.x, wide.end.x):
			if f.grid[y * f.size + x] != WALL:
				return false
	return true


static func _carve(f: Floor, at: Vector2i, what: int = FLOOR) -> void:
	f.grid[at.y * f.size + at.x] = what


## A room in solid rock with one way in, through a wall that is a door.
static func _secret_room(f: Floor, rng: PyRandom) -> Room:
	var n := f.size
	var inner := Rect2i(1, 1, n - 2, n - 2)
	for _try in range(400):
		var w := rng.randint(2, 4)
		var h := rng.randint(2, 4)
		var x := rng.randint(2, n - w - 2)
		var y := rng.randint(2, n - h - 2)
		if not _free(f, Rect2i(x, y, w, h)):
			continue
		var sides := AROUND.duplicate()
		rng.shuffle(sides)
		for d: Vector2i in sides:
			var at := Vector2i()
			at.x = x + w if d.x > 0 else x - 1 if d.x < 0 else rng.randint(x, x + w - 1)
			at.y = y + h if d.y > 0 else y - 1 if d.y < 0 else rng.randint(y, y + h - 1)
			var path: Array[Vector2i] = []
			while inner.has_point(at) and f.tile(at) == WALL and path.size() < 9:
				path.append(at)
				at += d
			if path.is_empty() or not inner.has_point(at) or f.tile(at) != FLOOR:
				continue
			var across := Vector2i(d.y, d.x)                 # it must not brush past other open tiles
			if path.any(func(p: Vector2i) -> bool: return f.tile(p + across) != WALL or f.tile(p - across) != WALL):
				continue
			var room := Room.new(f.rooms.size(), Rect2i(x, y, w, h), "secret")
			for t in room.tiles() + path.slice(1):
				_carve(f, t)
			_carve(f, path[0], SECRET)
			room.doors = [path[0]]
			return room
	return null


## Whether one can walk between all free tiles of a room and stand next to everything solid in it.
static func _passes(tiles: Array[Vector2i], solid: Dictionary) -> bool:
	var free := {}
	for t in tiles:
		if not solid.has(t):
			free[t] = true
	if free.is_empty():
		return false
	var start: Vector2i = free.keys()[0]
	var seen := {start: true}
	var todo: Array[Vector2i] = [start]
	while todo:
		var at: Vector2i = todo.pop_back()
		for d in SIDES:
			if not seen.has(at + d) and free.has(at + d):
				seen[at + d] = true
				todo.append(at + d)
	return seen.size() == free.size() and solid.keys().all(func(s: Vector2i) -> bool: return SIDES.any(func(d: Vector2i) -> bool: return seen.has(s + d)))


## A place for a stair in the wall of a room, one tile deep, with rock behind it and on both sides; or null.
static func _niche(f: Floor, room: Room) -> Variant:
	var ahead := f.thresholds(room)
	var found := []
	for rank in range(SIDES.size()):
		var d := SIDES[rank]
		var side := Vector2i(d.y, d.x)
		for t in room.tiles():
			var n := t + d
			if room.box.has_point(n) or not Rect2i(1, 1, f.size - 2, f.size - 2).has_point(n):
				continue
			var rock := func(a: int, b: int) -> bool: return f.tile(n + d * b + side * a) == WALL
			if rock.call(0, 0) and rock.call(-1, 0) and rock.call(1, 0) and rock.call(0, 1):
				var off := absi(t.x - room.center().x) if d.y else absi(t.y - room.center().y)
				found.append([int(ahead.has(t) or not rock.call(-1, 1) or not rock.call(1, 1)), rank, off, n.x, n.y])
	if found.is_empty():
		return null
	found.sort()
	return Vector2i(found[0][3], found[0][4])


## Gives everything on a finished floor a sensible place: stairs in niches, the rest along the walls, no trap on a threshold.
static func _arrange(f: Floor, rng: PyRandom) -> void:
	var n := f.size
	var doors := [DOOR, LOCKED, SECRET]
	for y in range(n):
		for x in range(n):
			var at := Vector2i(x, y)
			if f.tile(at) == DOOR and SIDES.any(func(d: Vector2i) -> bool: return f.tile(at + d) in doors):
				_carve(f, at)
	var solid := {}
	var entry := f.rooms[0]
	var far: Room = null
	for r in f.rooms:
		if f.down != null and r.center() == f.down:
			far = r
			break
	for room: Room in [entry, far]:
		if room == null:
			continue
		var at: Variant = _niche(f, room)
		if at == null:                                       # corridors on all sides: at least not in the middle
			var spots := f.places(room, solid, false)
			at = spots[0] if spots else null
		if at != null:
			_carve(f, at)
			solid[at] = true
			if room == far:
				f.down = at
			else:
				f.up = at
	var hall: Room = f.rooms[f.boss] if f.down == null else entry if f.depth % BOSS_EVERY == 1 and f.depth > 1 else null
	if hall:
		var spots := f.places(hall, solid, false)
		f.gate = Records.smallest(spots, func(t: Vector2i) -> Array: return [t.y, absi(t.x - hall.center().x), t]) if spots else hall.center()
		solid[f.gate] = true
	for part: Array in [[f.chests, true], [f.fountains, false]]:
		var things: Dictionary = part[0]
		var old := things.duplicate()
		things.clear()
		for at: Vector2i in old:
			var spots := f.places(f.room_at(at), solid, part[1])
			if spots:                                        # a room that is all doors has no place for it
				var to: Vector2i = rng.choice(spots)
				solid[to] = true
				things[to] = old[at]
	var near_doors := {}
	for y in range(n):
		for x in range(n):
			if f.grid[y * n + x] in doors:
				near_doors[Vector2i(x, y)] = true
				for d in SIDES:
					near_doors[Vector2i(x, y) + d] = true
	var old := f.traps.duplicate()
	f.traps.clear()
	var dist := f.distances(f.up)
	var halls: Array = dist.keys().filter(func(t: Vector2i) -> bool: return dist[t] > 6 and f.room_at(t) == null and (f.down == null or t != f.down) and not near_doors.has(t))
	for at: Vector2i in old:
		var room := f.room_at(at)
		var spots: Array = halls
		if room:
			var ahead := f.thresholds(room)
			spots = room.tiles().filter(func(t: Vector2i) -> bool: return not ahead.has(t))
		spots = spots.filter(func(t: Vector2i) -> bool: return not solid.has(t) and not f.traps.has(t))
		if spots:
			f.traps[at if at in spots else rng.choice(spots)] = old[at]


static func _build(seed_: int, n: int, tier_: int, of: String, last: bool, size: int = SIZE) -> Floor:
	var rng := Lattice.rng([seed_, "dungeon-floor", n])
	var dwellers := Lattice.rng([seed_, "dungeon-dwellers", n])      # their own dice: other monsters move no trap or chest
	var f := Floor.new()
	f.depth = n
	f.tier = tier_
	f.size = size
	f.grid.resize(size * size)
	f.grid.fill(WALL)
	var rooms := f.rooms
	for _try in range(200):
		if rooms.size() >= 9 + mini(4, n / 3):
			break
		var w := rng.randint(3, 6)
		var h := rng.randint(3, 6)
		var x := rng.randint(1, size - w - 1)
		var y := rng.randint(1, size - h - 1)
		if _free(f, Rect2i(x, y, w, h)):
			var r := Room.new(rooms.size(), Rect2i(x, y, w, h))
			rooms.append(r)
			for t in r.tiles():
				_carve(f, t)
	for i in range(1, rooms.size()):                         # every room to its nearest earlier one, plus a few loops
		var c := rooms[i].center()
		var near: Room = Records.smallest(rooms.slice(0, i), func(o: Room) -> int: return absi(o.center().x - c.x) + absi(o.center().y - c.y))
		_corridor(f, c, near.center(), rng)
	for _k in range(2):
		var two := rng.sample(rooms, 2)
		_corridor(f, two[0].center(), two[1].center(), rng)
	for r in rooms:
		r.doors = f.ways(r)
	var entry := rooms[0]
	entry.kind = "entry"
	var dist := f.distances(entry.center())
	var far: Room = Records.largest(rooms.slice(1), func(r: Room) -> int: return dist.get(r.center(), 0))
	for r in rooms:                                          # doors where a corridor meets a room
		for d in r.doors:
			var narrow := (f.tile(d + Vector2i.LEFT) == WALL and f.tile(d + Vector2i.RIGHT) == WALL) or (f.tile(d + Vector2i.UP) == WALL and f.tile(d + Vector2i.DOWN) == WALL)
			if narrow and f.tile(d) == FLOOR and rng.random() < 0.8:
				_carve(f, d, DOOR)
	for r: Room in rooms.slice(1):                           # rooms with a single way in may be locked vaults
		if r != far and r.doors.size() == 1 and f.tile(r.doors[0]) == DOOR and rng.random() < 0.6:
			r.kind = "vault"
			_carve(f, r.doors[0], LOCKED)
	var open := rooms.size()
	for _k in range(rng.randint(1, 2) + int(n % BOSS_EVERY == 0)):
		var s := _secret_room(f, rng)
		if s:
			rooms.append(s)
	f.up = entry.center()
	f.down = null if last else far.center()
	var taken := {f.up: true, far.center(): true}
	var spot := func(room: Room, corner: bool) -> Variant:
		var tiles: Array = room.tiles().filter(func(t: Vector2i) -> bool: return not taken.has(t))
		if corner:
			var b := room.box
			var edge := tiles.filter(func(t: Vector2i) -> bool: return t.x in [b.position.x, b.end.x - 1] and t.y in [b.position.y, b.end.y - 1])
			tiles = edge if edge else tiles
		if tiles.is_empty():
			return null
		var t: Vector2i = rng.choice(tiles)
		taken[t] = true
		return t
	var chest := func(room: Room, level: int, rich: float, trap_chance: float, lock_chance: float) -> void:
		var t: Variant = spot.call(room, true)
		if t != null:
			var c := Chest.new()
			c.id = f.chests.size()
			c.level = level
			c.rich = rich
			if rng.random() < trap_chance:
				c.trap = rng.choice(table().chest_traps.keys())
			c.locked = rng.random() < lock_chance
			c.difficulty = 35 + 4 * tier_ + rng.randint(0, 15)
			f.chests[t] = c
	var id := 0
	var uniques := 0
	var heads := FIRST_FLOOR_PACKS if n == 1 else 1.0
	if n % BOSS_EVERY == 0:
		far.kind = "boss"
		f.boss = far.id
		f.packs[far.id] = make_pack(dwellers, id, far.id, "boss", tier_, of)
		id += 1
		chest.call(far, tier_ + 2, 3.0 if last else 2.0, 0.5, 1.0)
	for r: Room in rooms.slice(1):
		if f.packs.has(r.id) or (r.kind not in ["vault", "secret"] and rng.random() > ROOM_ENCOUNTER_CHANCE):
			continue
		if r.kind == "secret" and rng.random() < 0.6:
			continue
		var kinds := KINDS.keys().filter(func(k: String) -> bool: return k != "unique" or uniques < 1)
		var kind: String = rng.weighted(kinds, kinds.map(func(k: String) -> int: return KINDS[k]))
		uniques += int(kind == "unique")
		f.packs[r.id] = make_pack(dwellers, id, r.id, kind, tier_, of, heads)
		id += 1
	for i in range(3):
		f.wandering.append(make_pack(dwellers, 100 + i, -1, "horde" if i == 2 else "standard", tier_, of, heads))
	for r: Room in rooms.slice(1):                           # vaults and secret rooms always hold treasure, guarded rooms often
		if r.kind == "vault":
			chest.call(r, tier_ + 1, 1.5, 0.7, 0.6)
		elif r.kind == "secret":
			chest.call(r, tier_ + 2, 2.0, 0.4, 0.3)
		elif r.kind == "room" and rng.random() < (0.5 if f.packs.has(r.id) else 0.15):
			chest.call(r, tier_, 1.0, 0.45, 0.35)
	var waters: Dictionary = table().fountains
	var plain := rooms.slice(1, open).filter(func(r: Room) -> bool: return r.kind == "room")
	if plain.is_empty():
		plain = [entry]
	for r: Room in rng.sample(plain, mini(plain.size(), rng.randint(1, 2))):
		var t: Variant = spot.call(r, false)
		if t != null:
			var w := Fountain.new()
			w.id = f.fountains.size()
			w.kind = rng.weighted(waters.keys(), waters.values().map(func(v: Array) -> float: return v[1]))
			w.sips = rng.randint(3, 6)
			f.fountains[t] = w
	var halls := []                                          # traps: in corridors and on thresholds, a few in rooms
	for y in range(size):
		for x in range(size):
			var at := Vector2i(x, y)
			if f.tile(at) in [FLOOR, DOOR] and f.room_at(at) == null and dist.get(at, 0) > 6:
				halls.append(at)
	rng.shuffle(halls)
	for at: Vector2i in halls.slice(0, 3 + n / 2):
		var kind: String = rng.choice(table().floor_traps.keys().filter(func(k: String) -> bool: return tier_ >= 3 or k not in ["teleporter", "drain"]))
		f.traps[at] = Trap.new(kind, 35 + 4 * tier_ + rng.randint(0, 15))
	for r: Room in rooms.slice(1):
		if r.kind in ["vault", "boss"] and rng.random() < 0.5:
			var t: Variant = spot.call(r, false)
			if t != null:
				f.traps[t] = Trap.new(rng.choice(["dart", "blade", "flame", "gas"]), 40 + 4 * tier_)
	_arrange(f, Lattice.rng([seed_, "dungeon-places", n]))
	return f
