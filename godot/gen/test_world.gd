class_name TestWorld
extends RefCounted
## A world for trying things out: everything the game has lies around one town, most of it within some hundred steps. Only in the Godot game.
##
## It is the ordinary world of ``SEED``, with more peoples. After their history is told, ``gather`` moves places of every people, ruins and a stronghold
## of that world to the corner where four tiles meet, and digs a dungeon of every theme between them. The land itself is as it was: these four tiles
## have a mountain, forest, a river and a coast. ``World.trial`` is this object; in all other worlds it is null, and nothing here is asked.
##
## Several places share a tile here, which no other world has: ``Layout.place_at`` tells which one the party is in. ``survey`` looks for the nearest
## of everything the land offers and writes the list of ``sights``, to which the party can be taken at once (``main.gd``, ``_show_sights``).
## Journeys keep only that they play here, so whoever changes what stands where should know that parties already on their way find it changed.

const TITLE := "Test world"
const SEED := 33
const SIDE := 33
const CORNER := Vector2i(17, 18)        # the north-western one of the four tiles
const PEOPLES := 14                     # realms at the beginning, so that every people is there
const LEVELS := [1, 10, 20, 35, 50]     # a party can have
const GOLD := 60000                     # that every hero has to try the shops
const NAME := 60                        # reputation it has in every place here, or some peoples would not serve it
const ROOM := 40                        # columns between two places at least ...
const STAIR_ROOM := 14                  # ... between a stair and a place ...
const STAIRS_APART := 34                # ... and between two stairs
const FLOORS := 3
const HEART := 4                        # tiles from the four to the heart of danger
const RISES := [1, 1, 4, 7, 9]          # danger on the way there

## What is brought here: words for the list, a people or "", ranks or kinds that will do, the best first.
const PLACES := [["dwarf", ["city", "town", "village"]], ["elf", ["town", "city", "village"]], ["goblin", ["town", "village", "city"]], ["kobold", ["village", "town", "city"]],
	["dracon", ["town", "village", "city"]], ["dane", ["village", "town", "city"]], ["rawulf", ["village", "town", "city"]], ["felpurr", ["town", "village", "city"]], ["helazoid", ["town", "village", "city"]]]
## Theme of a dungeon, monster level of the land above it, and where it lies: a "lair" of its own, a "ruin", a fallen "hall" or a "vault".
const DUNGEONS := [["hive", 1, "lair"], ["warren", 2, "lair"], ["den", 3, "lair"], ["crypt", 5, "ruin"], ["lair", 7, "lair"], ["frost", 9, "lair"],
	["stone", 11, "hall"], ["magma", 14, "lair"], ["storm", 17, "lair"], ["rift", 20, "lair"], ["vault", 23, "vault"], ["dragon", 26, "lair"]]


## One entry of the list of all there is to see.
class Sight:
	var group: String
	var name: String
	var about := ""
	var at: Vector2i                    # where the party is put

	func _init(group_: String, name_: String, at_: Vector2i, about_: String = "") -> void:
		group = group_
		name = name_
		at = at_
		about = about_


var w: World
var safe := true                        # whether a beaten party gets up again
var middle := CORNER * World.TILE + Vector2i.ONE * World.TILE      # where the four tiles meet
var home: Records.Site                  # the town where it begins
var places: Array[Records.Site] = []    # all that stands here, the home first
var dungeons := {}                      # id of a site -> [theme, level, floors]
var stairs := {}                        # id of a lair -> the column of its stair
var way := Vector2i.ZERO                # the direction in which the land grows dangerous
var wild := Vector2i(-1, -1)            # a tile beside the four that has an array stone in the wild
var heart := Vector2i(-1, -1)           # the tile of the deadliest land
var sights: Array[Sight] = []
var _grounds := {}


static func make(edition: int = World.EDITION, safe_: bool = true) -> World:
	var out := World.new(SEED, SIDE, edition)
	out.n_civilizations = PEOPLES
	out.trial = TestWorld.new()
	out.trial.w = out
	out.trial.safe = safe_
	return out


## Whether a tile is one of the four.
func holds(t: Vector2i) -> bool:
	return Rect2i(CORNER, Vector2i(2, 2)).has_point(t)


static func ground_box(s: Records.Site) -> Rect2i:
	return Rect2i(s.rx * World.CHUNK, s.ry * World.CHUNK, maxi(1, s.extent) * World.CHUNK, maxi(1, s.extent) * World.CHUNK)


## Whether a place shares its tile with others.
func crowds(s: Records.Site) -> bool:
	return s in places or stairs.has(s.id)


## Where on the map its sign goes, in tiles: with many in a tile each is where it really lies.
func spot(s: Records.Site) -> Vector2:
	if stairs.has(s.id):
		return Vector2(stairs[s.id]) / World.TILE
	return Vector2(ground_box(s).get_center()) / World.TILE if s in places else Vector2(s.x + 0.5, s.y + 0.5)


# ------------------------------------------------------------- moving ----
## Brings the places together. After the strongholds, before brooks, bridges and cliffs, which go around them.
static func gather(world: World) -> void:
	world.trial._gather()


func _gather() -> void:
	var chosen := _choose()
	var left := []                                          # tiles that become free
	for s: Records.Site in chosen:
		left.append(Vector2i(s.x, s.y))
	left = left.filter(func(t: Vector2i) -> bool: return not holds(t))
	var builder := Settlements.new(w)
	for s in w.sites:                                       # who lived here before moves to where the others have been
		if holds(Vector2i(s.x, s.y)) and s not in chosen:
			var t: Vector2i = left.pop_front()
			s.x = t.x
			s.y = t.y
			if s.kind != "lair":
				builder.ground(s, s.extent)
	var lie := Relief.new(w)
	for s: Records.Site in chosen:
		_put(s, lie)
		places.append(s)
	_dig(lie)
	_endanger()
	w.layout = Layout.new(w)


func _choose() -> Array:
	var out := []
	var take := func(fits: Callable, rank: Callable) -> Records.Site:
		var all := w.sites.filter(func(s: Records.Site) -> bool: return s not in out and fits.call(s))
		if all.is_empty():
			return null
		var best: Records.Site = Records.smallest(all, func(s: Records.Site) -> Array: return rank.call(s) + [s.id])
		out.append(best)
		return best
	home = take.call(func(s: Records.Site) -> bool: return s.lives() and s.race == "human" and s.rank == "city",
		func(s: Records.Site) -> Array: return [int(s.quarter == ""), int(s.kind == "capital")])
	for row: Array in PLACES:
		take.call(func(s: Records.Site) -> bool: return s.lives() and s.race == row[0] and s.rank in row[1] and s.kind != "stronghold",
			func(s: Records.Site) -> Array: return [row[1].find(s.rank), int(s.kind == "capital")])
	take.call(func(s: Records.Site) -> bool: return s.kind == "stronghold" and s.stands(), func(s: Records.Site) -> Array: return [int(s.style == "hall")])
	for kinds: Array in [["grain farm", "orchard", "vineyard"], ["rice paddies", "spawning pools", "brood pools", "reed and eel farm"]]:
		take.call(func(s: Records.Site) -> bool: return s.lives() and s.kind == "farm" and s.subtype in kinds and s.style != "hall", func(s: Records.Site) -> Array: return [kinds.find(s.subtype)])
	take.call(func(s: Records.Site) -> bool: return s.lives() and s.kind == "mine" and s.style != "hall", func(_s: Records.Site) -> Array: return [])
	for row: Array in DUNGEONS:
		var s: Records.Site = null
		match row[2]:
			"ruin": s = take.call(func(o: Records.Site) -> bool: return o.kind == "ruin" and o.style not in ["hall", "vault"], func(o: Records.Site) -> Array: return [int(o.style != "walled"), -o.peak_population])
			"hall":
				s = take.call(func(o: Records.Site) -> bool: return o.kind == "ruin" and o.style != "vault", func(o: Records.Site) -> Array: return [int(o.style != "hall"), -o.peak_population])
				if s and s.style != "hall":               # no hall has fallen in this world: another ruin becomes one
					s.style = "hall"
					s.race = "dwarf"
			"vault": s = take.call(func(o: Records.Site) -> bool: return o.kind == "precursor_vault", func(_o: Records.Site) -> Array: return [])
		if s:
			dungeons[s.id] = [row[0], row[1], FLOORS]
	return out


## Gives a place the ground nearest to the middle that is dry, fairly even and free.
func _put(s: Records.Site, lie: Relief) -> void:
	var n := maxi(1, s.extent)
	var half := n * World.CHUNK / 2
	var spots := []
	for cy in range(CORNER.y * 16, (CORNER.y + 2) * 16):
		for cx in range(CORNER.x * 16, (CORNER.x + 2) * 16):
			if cx / 16 != (cx + n - 1) / 16 or cy / 16 != (cy + n - 1) / 16:       # all of it lies in one tile
				continue
			if s != home and s.rank == "city" and Vector2i(cx, cy) / 16 == Vector2i(home.x, home.y):      # the home is the first of its tile
				continue
			spots.append([(Vector2i(cx, cy) * World.CHUNK + Vector2i(half, half) - middle).length(), cy, cx])
	spots.sort()
	var best := []
	for spot: Array in spots:
		if best and spot[0] > best[0]:
			break
		var box := Rect2i(Vector2i(spot[2], spot[1]) * World.CHUNK, Vector2i(n, n) * World.CHUNK)
		if places.any(func(o: Records.Site) -> bool: return ground_box(o).grow(ROOM).intersects(box)) or _by_river(box, half * 1.42 + 44):
			continue
		var low := 1000
		var high := 0
		for k: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(2, 0), Vector2i(0, 1), Vector2i(1, 1), Vector2i(2, 1), Vector2i(0, 2), Vector2i(1, 2), Vector2i(2, 2)]:
			var p := box.position + k * (half - 1)
			if lie.drowned(p.x, p.y):
				low = -1000
				break
			var z := lie.height(p.x, p.y, lie.corners(p.x, p.y))
			low = mini(low, z)
			high = maxi(high, z)
		if low < 0:
			continue
		var was := [s.x, s.y, s.rx, s.ry]
		s.x = spot[2] / 16
		s.y = spot[1] / 16
		s.rx = spot[2]
		s.ry = spot[1]
		if Halls.has(w, s) and places.any(func(o: Records.Site) -> bool: return Halls.has(w, o) and Halls.frame(o).grow(2 * Below.WILD).intersects(Halls.frame(s))):
			s.x = was[0]
			s.y = was[1]
			s.rx = was[2]
			s.ry = was[3]
			continue
		var cost: float = spot[0] + 12.0 * maxi(0, high - low - 3)
		if best.is_empty() or cost < best[0]:
			best = [cost, spot[2], spot[1]]
	assert(best, "no room for " + s.name)
	s.x = best[1] / 16
	s.y = best[2] / 16
	s.rx = best[1]
	s.ry = best[2]


## Whether a river may wind through what lies within some columns of the middle of a box.
func _by_river(box: Rect2i, far: float) -> bool:
	var c := Vector2(box.get_center())
	for y in range(CORNER.y - 1, CORNER.y + 3):
		for x in range(CORNER.x - 1, CORNER.x + 3):
			for s: PackedFloat64Array in w.segments.get(y * w.w + posmod(x, w.w), []):
				var a := Vector2(s[0], s[1]) * World.TILE
				var b := Vector2(s[2], s[3]) * World.TILE
				if Geometry2D.get_closest_point_to_segment(c, a, b).distance_to(c) < far + Brooks.width(s) / 2:
					return true
	return false


## The dungeons that lie under no place: a stair for each, as near to the middle as may be.
func _dig(lie: Relief) -> void:
	var names := {}
	for s in w.sites:
		names[s.name] = true
	var rng := w.rng(["test world"])
	var spots := []
	for y in range(-World.TILE + 60, World.TILE - 60, 12):
		for x in range(-World.TILE + 60, World.TILE - 60, 12):
			spots.append([Vector2(x, y).length(), middle + Vector2i(x, y)])
	spots.sort()
	for row: Array in DUNGEONS:
		if row[2] != "lair":
			continue
		for spot: Array in spots:
			var p: Vector2i = spot[1]
			var box := Rect2i(p, Vector2i.ONE)
			if stairs.values().any(func(o: Vector2i) -> bool: return Vector2(o - p).length() < STAIRS_APART) or places.any(func(s: Records.Site) -> bool: return ground_box(s).grow(STAIR_ROOM).has_point(p)) \
					or _by_river(box, 44) or lie.drowned(p.x, p.y):
				continue
			var s := _lair(rng, names, p / World.TILE)
			stairs[s.id] = p
			dungeons[s.id] = [row[0], row[1], FLOORS]
			break


func _lair(rng: PyRandom, names: Dictionary, tile: Vector2i) -> Records.Site:
	var s := Records.Site.new()
	while s.name == "" or names.has(s.name):
		s.name = "%s %s" % [rng.choice(Danger.LAIR_NAMES[0]), rng.choice(Danger.LAIR_NAMES[1])]
	names[s.name] = true
	s.id = w.sites.size()
	s.kind = "lair"
	s.x = tile.x
	s.y = tile.y
	w.sites.append(s)
	return s


## The land is peaceful here and all around but on one side: there it grows to the worst there is within some tiles.
func _endanger() -> void:
	var dry := func(t: Vector2i) -> bool: return t.y > 0 and t.y < w.h - 1 and not Roads._wet(w, t.y * w.w + posmod(t.x, w.w))
	var from := CORNER
	for row: Array in [[Vector2i(1, 0), Vector2i(1, 1)], [Vector2i(1, 0), Vector2i(1, 0)], [Vector2i(-1, 0), Vector2i(0, 0)], [Vector2i(-1, 0), Vector2i(0, 1)],
			[Vector2i(0, 1), Vector2i(0, 1)], [Vector2i(0, 1), Vector2i(1, 1)], [Vector2i(0, -1), Vector2i(0, 0)], [Vector2i(0, -1), Vector2i(1, 0)]]:
		if range(1, HEART + 1).all(func(k: int) -> bool: return dry.call(CORNER + row[1] + row[0] * k)):
			way = row[0]
			from = CORNER + row[1]
			break
	w.hearts = w.hearts.filter(func(h: Vector3i) -> bool: return _far(Vector2i(h.x, h.y)) > HEART + 1)
	for y in range(maxi(0, CORNER.y - HEART - 2), mini(w.h, CORNER.y + HEART + 4)):
		for x in range(CORNER.x - HEART - 2, CORNER.x + HEART + 4):
			var t := Vector2i(posmod(x, w.w), y)
			var i := t.y * w.w + t.x
			var off := Vector2i(x, y) - from
			var ahead := off.x * way.x + off.y * way.y
			var aside := absi(off.x * way.y) + absi(off.y * way.x)
			var tier := 1
			if ahead > 1 and ahead <= HEART + 1:
				tier = maxi(1, RISES[mini(ahead, HEART)] - 2 * aside)
			elif _far(t) > 2:
				tier = mini(w.f.danger[i], _far(t))
			w.f.danger[i] = tier
			w.f.wild_level[i] = Danger.LEVELS[tier - 1]
	if way:
		heart = Vector2i(posmod((from + way * HEART).x, w.w), (from + way * HEART).y)
		w.hearts.append(Vector3i(heart.x, heart.y, 9))
		if not w.sites.any(func(s: Records.Site) -> bool: return Vector2i(s.x, s.y) == heart):
			var names := {}
			for s in w.sites:
				names[s.name] = true
			_lair(w.rng(["test world", "heart"]), names, heart).notes = "heart of a zone of danger 9"
	for d: Vector2i in [Vector2i(-1, 0), Vector2i(0, -1), Vector2i(2, 0), Vector2i(0, 2), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(2, 1), Vector2i(1, 2)]:
		var t := CORNER + d
		if dry.call(t) and not w.sites.any(func(s: Records.Site) -> bool: return Vector2i(s.x, s.y) == t):
			wild = t
			break
	w.starts.assign([Vector2i(home.x, home.y)])


## Tiles from the four.
func _far(t: Vector2i) -> int:
	var dx := absi(int(Grid.wrap_delta(t.x - CORNER.x - 0.5, w.w, w.wrap) * 2))
	return maxi((dx - 1) / 2, (absi(t.y * 2 - CORNER.y * 2 - 1) - 1) / 2)


## Whether nothing that was built or dug lies within some columns of a place.
func clear(p: Vector2i, far: int) -> bool:
	return not places.any(func(s: Records.Site) -> bool: return ground_box(s).grow(far).has_point(p) or (Halls.has(w, s) and Halls.frame(s).grow(far + Below.WILD).has_point(p))) \
		and not stairs.values().any(func(o: Vector2i) -> bool: return Vector2(o - p).length() < far / 2.0) and not _by_river(Rect2i(p, Vector2i.ONE), 44)


# ---------------------------------------------------------- the sights ----
## The list of sights. Looking for them takes some ten seconds, so it is kept in ``data/sights.json``; ``tests/test_world.gd`` tells when that is
## no longer right, and writes it anew.
static func survey(world: World) -> void:
	var kept: Variant = Tables.of("sights")
	if kept and int(kept.edition) == world.edition:
		for s: Array in kept.sights:
			world.trial.sights.append(Sight.new(s[0], s[1], Vector2i(int(s[2]), int(s[3])), s[4]))
	else:
		world.trial.look_around()


func to_dict() -> Dictionary:
	return {"edition": w.edition, "sights": sights.map(func(s: Sight) -> Array: return [s.group, s.name, s.at.x, s.at.y, s.about])}


func _ground(c: Vector2i) -> Ground:
	c.x = posmod(c.x, w.w * 16)
	if not _grounds.has(c):
		_grounds[c] = Ground.new(w, c.x, c.y)
		_grounds[c].work()
	return _grounds[c]


func look_around() -> void:
	sights.clear()
	var deep := Dungeons.new(w, _ground)
	var stones := Waystones.new(w, deep)
	for s in places:
		if s.kind in ["ruin", "precursor_vault"]:
			continue
		var words := s.subtype if s.subtype else s.rank
		if s.rank in ["city", "town", "village"]:
			var folk: Dictionary = Tables.of("peoples").races.filter(func(r: Dictionary) -> bool: return r.key == s.race)[0]
			words = "%s, %s" % [words, folk.name.to_lower()]
		if s == home:
			words += ", with all shops, a temple and a mission hall" + (". It has a quarter of half peoples" if s.quarter else "")
		elif Halls.has(w, s):
			words += ", below the mountain behind this gate"
		elif s.kind == "stronghold":
			words = "a sect outpost with walls that need defenders"
		_see("Towns and places", s.name, _doorstep(s), Words.upper(words) + ".")
	for row: Array in DUNGEONS:
		for id: int in dungeons:
			if dungeons[id][0] == row[0]:
				var s := w.sites[id]
				var e := deep.entrance_of(s)
				var theme: Dictionary = Dungeon.table().themes.filter(func(t: Dictionary) -> bool: return t.key == row[0])[0]
				var where := Vector2i(e.x, e.y)
				if e.z:                                       # in fallen halls the way leads through the gate
					where = Halls.gate_of(s) + Vector2i(0, 4)
				_see("Dungeons", Words.upper(theme.name), where + Vector2i(0, 1 if e.z == 0 else 0), "%s. %d floors, monsters from level %d.%s" % [deep.title(s), FLOORS, row[1] + 1, " Its stair lies in the ruined halls behind the gate." if e.z else ""], e.z == 0)
	_look_at_waters()
	_look_at_heights()
	for s in places:
		if s.kind == "ruin":
			_see("In the wild", "Ruins of " + s.name, _doorstep(s), "Fallen houses above the ground.")
	var mine: Array = places.filter(func(s: Records.Site) -> bool: return s.kind == "mine")
	_look_for_finds(ground_box(mine[0]).get_center() if mine else middle)
	if wild.x >= 0:
		var s := stones.in_tile(wild)
		if s:
			_see("In the wild", s.name, s.at + Vector2i(1, 1), "An array stone that stands alone.")
	if heart.x >= 0:
		var edge := heart - way * 2
		for row: Array in [[edge, "Restless land"], [heart - way, "Dreadful land"], [heart, "The heart of danger"]]:
			var i: int = row[0].y * w.w + posmod(row[0].x, w.w)
			var at: Vector2i = row[0] * World.TILE + Vector2i.ONE * (World.TILE / 2)
			if row[0] == heart:
				var s := stones.in_tile(heart)
				at = s.at + Vector2i(1, 1) if s else at
			_see("In the wild", row[1], at, "Danger %d of 9: monsters around level %d.%s" % [w.f.danger[i], roundi(w.f.wild_level[i]), " A dungeon with 27 floors and an array stone." if row[0] == heart else ""])
	_grounds.clear()


## Adds a sight, where the nearest column lies on which the party can stand. ``exact``: that very spot is meant.
func _see(group: String, name: String, at: Vector2i, about: String = "", exact: bool = false) -> void:
	for r in range(0, 60):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1) if absi(y) == r else [-r, r]:
				if _stands(at + Vector2i(x, y)):
					sights.append(Sight.new(group, name, at + Vector2i(x, y), about))
					return
		if exact and r > 8:
			break
	push_warning("nobody can stand at " + name)


func _stands(p: Vector2i) -> bool:
	if p.y < 0 or p.y >= w.h * World.TILE:
		return false
	var g := _ground(Vector2i(floori(float(p.x) / World.CHUNK), p.y / World.CHUNK))
	var i := p.y % World.CHUNK * World.CHUNK + posmod(p.x, World.CHUNK)
	if g.wet[i] and not g.over[i]:
		return false
	var st := w.layout.at(p.x, p.y)
	return st == null or st.kind in [Layout.YARD, Layout.GATE, Layout.FIELD]


## Before the inn of a place, its gate in the mountain or any house.
func _doorstep(s: Records.Site) -> Vector2i:
	if Halls.has(w, s):
		return Halls.gate_of(s) + Vector2i(0, 4)
	var houses := w.layout.of(s).filter(func(st: Layout.Structure) -> bool: return st.kind == Layout.BUILDING and st.level == 0)
	if houses.is_empty():
		return ground_box(s).get_center()
	return Records.smallest(houses, func(st: Layout.Structure) -> int: return int(st.role != "inn")).door


func _look_at_waters() -> void:
	const GROUP := "Water"
	for y in range(CORNER.y, CORNER.y + 2):
		for x in range(CORNER.x, CORNER.x + 2):
			var b := w.bridges.in_tile(y * w.w + x)
			if b:
				_see(GROUP, Words.upper(b.called()), b.near, "Over the river, with a path from the town.")
	var fords := []
	for y in range(CORNER.y - 1, CORNER.y + 3):
		for x in range(CORNER.x - 1, CORNER.x + 3):
			for s: PackedFloat64Array in w.segments.get(y * w.w + x, []):
				var t := Brooks.ford_at(w, s)
				if t >= 0:
					var p := Brooks.banks(w, s, t)[0]
					fords.append([p.distance_to(middle), Vector2i(p)])
	fords.sort()
	if fords:
		_see(GROUP, "A ford and the river", fords[0][1], "Shallow enough to wade. Fish live in the deep water beside it.")
	var best := {}
	for i in range(w.brooks.wide * w.brooks.high):
		if w.brooks.runs(i):
			var r := w.brooks.radius[i]
			var kind := "A lake" if r > Brooks.LAKE_FROM else "A pond" if r else "A creek"
			var far := w.brooks.spot[i].distance_to(middle)
			if not best.has(kind) or far < best[kind][0]:
				best[kind] = [far, w.brooks.spot[i], r]
	for kind: String in ["A creek", "A pond", "A lake"]:
		if best.has(kind):
			var p := Brooks.lies(w, best[kind][1])
			_see(GROUP, kind, Vector2i(p + (Vector2(middle) - p).normalized() * best[kind][2]), "Fish and water plants." if kind != "A creek" else "The party wades through.")
	var lie := Relief.new(w)
	var shore := []
	for y in range(-2 * World.TILE, 2 * World.TILE, 24):
		for x in range(-2 * World.TILE, 2 * World.TILE, 24):
			var p := middle + Vector2i(x, y)
			if (shore.is_empty() or Vector2(x, y).length() < shore[0]) and w.f.ocean[lie.owner(p.x, p.y)] and lie.height(p.x, p.y, lie.corners(p.x, p.y)) < World.Z_SEA:
				shore = [Vector2(x, y).length(), p]
	if shore:
		_see(GROUP, "The sea", shore[1], "A coast to fish at.")


func _look_at_heights() -> void:
	const GROUP := "Heights and depths"
	var foot := []
	var top := []
	for y in range(-World.TILE, World.TILE, 8):
		for x in range(-World.TILE, World.TILE, 8):
			var p := middle + Vector2i(x, y)
			if w.cliffs.rough(p):
				foot.append([Vector2(x, y).length(), p])
				var c := w.cliffs.cell(w.cliffs.owner(w.cliffs.bent(Vector2(p))))
				var at := Vector2i(c.at)
				if c.closed and c.peak >= Cliffs.CROWNED and not top.any(func(o: Array) -> bool: return o[1] == at):
					top.append([Vector2(at - middle).length(), at])
	foot.sort()
	top.sort()
	for row: Array in foot.slice(0, 400):
		var at: Variant = _below_cliff(row[1])
		if at != null:
			_see(GROUP, "The foot of a cliff", at, "Climb it, or walk around.")
			break
	if top:
		_see(GROUP, "The summit of a steep mountain", top[0][1], "Only climbers get up here, and down again.")
	var mouths := []
	for y in range(CORNER.y - 1, CORNER.y + 3):
		for x in range(CORNER.x - 1, CORNER.x + 3):
			var m: Variant = w.caves().mouth(x, y)
			if m != null:
				mouths.append([Vector2(m - middle).length(), m])
	mouths.sort()
	if mouths:
		_see(GROUP, "A natural cave", mouths[0][1] + Vector2i(0, 1), "With creatures and ore of its own.")


## A column near a rough place from which a cliff rises, or null.
func _below_cliff(p: Vector2i) -> Variant:
	var g := _ground(p / World.CHUNK)
	for y in range(1, World.CHUNK - 1):
		for x in range(1, World.CHUNK - 1):
			var i := y * World.CHUNK + x
			for j: int in [i - 1, i - World.CHUNK]:           # the slanted view shows cliffs in the north and west best
				if Ground.cliff(g, i, g, j) > Cliffs.WALK and not g.wet[i]:
					return p / World.CHUNK * World.CHUNK + Vector2i(x, y)
	return null


func _look_for_finds(from: Vector2i) -> void:
	var ore: Vector2i
	var herb: Vector2i
	var found := ["", ""]
	for r in range(0, 5):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1) if absi(y) == r else [-r, r]:
				var at := from + Vector2i(x, y) * World.CHUNK
				if found[0] == "":
					for q: Veins.Seam in w.veins().seams(at, 3, 4, {}, _ground):
						if w.layout.at(at.x + q.way.x, at.y + q.way.y) == null:
							ore = at + q.way
							found[0] = q.mineral
							break
				var c := at / World.CHUNK
				var plants := _ground(c).plants
				for p: Vector2i in plants if found[1] == "" else {}:
					var gives: String = plants[p].gives
					if gives and Rules.item(gives).family == "herb":
						herb = c * World.CHUNK + p
						found[1] = plants[p].key.replace("_", " ")
						break
				if found[0] and found[1]:
					break
	if found[0]:
		_see("In the wild", "Ore in the ground", ore, "%s lies below. Search with E, then dig with B." % Words.upper(found[0].replace("_", " ")))
	if found[1]:
		_see("In the wild", "Herbs", herb, "Among them %s. G gathers what is near." % found[1])


# -------------------------------------------------------------- party ----
## Six heroes of a level with fitting gear and more gold than they need.
static func party(level: int) -> Party:
	var p := Party.ready_made(SEED)
	for h: Hero in p.members:
		Minor.decide(h)
		h.rise_to(level)
		if level > 1:
			_arm(h)
		h.gold = GOLD
		h.hp = h.max_hp
	Ranks.arrange(p)
	return p


static func _arm(h: Hero) -> void:
	var had: Dictionary = h.equipment.weapon if h.equipment.weapon else {}
	for slot: String in h.equipment.keys():
		var best := {}
		var most := _worth(h, h.equipment[slot]) if h.equipment[slot] else 0.0
		for it: Dictionary in Rules.items():
			if it.slot != slot or it.kind not in ["weapon", "armor", "shield", "accessory"] or it.level > h.level or it.cursed or Treasure.shape(it) or not h.can_use(it):
				continue
			if it.kind == "weapon" and (had.is_empty() or slot != "weapon" or it.skill != had.skill or it.reach < had.reach or it.hands > had.hands or it.ammo != had.ammo):
				continue
			if slot == "offhand" and (it.kind != "shield" or had.get("hands", 1) == 2):
				continue
			if _worth(h, it) > most:
				most = _worth(h, it)
				best = it
		if best:
			h.equip(best)
	h.tally()


static func _worth(h: Hero, it: Dictionary) -> float:
	if it.kind == "weapon":
		return Rules.mean(Rules.dice(it.damage)) + it.bonus * 1.5 + it.to_hit * 0.15
	return it.ac * 2.0 + it.bonus + it.mods.size() + it.level * 0.02
