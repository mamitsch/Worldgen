class_name Waystones
extends RefCounted
## Array stones: a way to travel for those who have found them. See ``worldgen/play/waystones.py``.
##
## Every village, town and city has one near its inn, so has every dungeon in the heart of a danger zone from tier 4 on, and a few stand in the wild.
## The party touches a stone by coming close; from then on it can go there from any other stone, for a toll that grows with the distance.
## The stones of cities also reach some the party has only been told of, at twice the toll: the only way to another landmass. Where a landmass
## has no city, the stone of its largest place does the same (``Danger.gateways``).

const WILD := 0.05                      # share of the land tiles without a settlement that have a stone
const DEEP := 4                         # hearts of danger zones from this tier on have a stone at their dungeon
const BASE := 10                        # gold for the whole party ...
const PER_TILE := 1.0                   # ... plus this much per tile of distance
const TOLD := 2.0                       # times that to a stone the party has only been told of
const HOSTILE := -50                    # realms with a standing below this tell each other nothing
const MINUTES := 10
const REACH := 2
const SENSE := 300                      # steps from which the hum of an untouched stone in the wild is felt
const CLEAR := 6                        # steps a stone keeps from buildings of the wild and from stairs
const HOW := ["Leaning", "Grey", "Singing", "Mossy", "Hollow", "Broken", "Old", "Silent", "Weeping", "Crowned"]
const WHAT := ["Stone", "Pillar", "Finger", "Watcher", "Tooth"]
const AROUND := [Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]


class Stone:
	var id: String
	var name: String
	var tile: Vector2i
	var at: Vector2i                    # its column
	var site: Records.Site = null       # its settlement; null in the wild
	var danger := 0                     # tier of the zone whose dungeon it stands at


	func wild() -> bool:
		return site == null


	## The name within a sentence.
	func called() -> String:
		return name[0].to_lower() + name.substr(1) if wild() else "the " + name


var w: World
var touched := {}                       # id -> minutes of the first touch
var hummed := {}                        # ids of the stones whose hum has been noticed
var discount := func() -> float: return 1.0
var _dungeons: Dungeons
var _homes := {}                        # tile -> its largest settlement
var _deeps := {}                        # tile -> [dungeon site, tier]
var _stones := {}
var _told := {}
var _crossings: Variant = null
var _gates: Variant = null


func _init(world: World, dungeons: Dungeons) -> void:
	w = world
	_dungeons = dungeons
	for s: Records.Site in w.sites:
		var at := Vector2i(s.x, s.y)
		if Towns.tier_of(s) > 0 and (not _homes.has(at) or Towns.tier_of(s) > Towns.tier_of(_homes[at])):
			_homes[at] = s
	var lairs := {}
	for s: Records.Site in dungeons.sites:
		lairs[Vector2i(s.x, s.y)] = s
	for h: Vector3i in w.hearts:
		var at := Vector2i(h.x, h.y)
		if h.z >= DEEP and lairs.has(at) and not _homes.has(at):
			_deeps[at] = [lairs[at], h.z]


# -------------------------------------------------------------- where ----
## Whether a tile is meant to have a stone; quick, looks at no ground.
func has_stone(t: Vector2i) -> bool:
	if _homes.has(t) or _deeps.has(t) or (w.trial and w.trial.wild == t):
		return true
	var i := t.y * w.w + t.x
	if w.f.ocean[i] or w.f.water[i] == World.WATER_LAKE or w.f.biome[i] == Biomes.GLACIER:
		return false
	return w.rng(["waystone", t.x, t.y]).random() < WILD


## The stone of a tile, or null. The first look works out where it stands.
func in_tile(t: Vector2i) -> Stone:
	if not _stones.has(t):
		_stones[t] = _raise(t) if t.y >= 0 and t.y < w.h and has_stone(t) else null
	return _stones[t]


func of(site: Records.Site) -> Stone:
	return in_tile(Vector2i(site.x, site.y))


func _raise(t: Vector2i) -> Stone:
	var rng := w.rng(["waystone-place", t.x, t.y])
	var s := Stone.new()
	s.tile = t
	var middle := t * World.TILE + Vector2i.ONE * (World.TILE / 2)
	var rings := range(0, World.TILE / 4, 6)
	var room := 1
	if _homes.has(t):
		s.site = _homes[t]
		s.id = "s%d" % s.site.id
		s.name = "Array Stone of " + s.site.name
		middle = _door(s.site, middle)
		rings = range(6, 120, 2)
		room = 2 if w.edition >= Layout.ROOMY else 1            # it stands free, see ``_free``
	elif _deeps.has(t):                                      # in sight of the stairs, but out of reach of them
		var e: Vector3i = _dungeons.entrance_of(_deeps[t][0])
		middle = Vector2i(e.x, e.y)
		s.danger = _deeps[t][1]
		s.name = "The Array Stone at " + _deeps[t][0].name
		rings = range(CLEAR + 2, 120, 2)
	else:
		var x := rng.randint(-World.TILE / 4, World.TILE / 4)
		middle += Vector2i(x, rng.randint(-World.TILE / 4, World.TILE / 4))
		var how: String = rng.choice(HOW)
		s.name = "The %s %s" % [how, rng.choice(WHAT)]
		room = CLEAR
	if s.id == "":
		s.id = "w%d,%d" % [t.x, t.y]
	for r: int in rings:
		for d: Vector2i in AROUND if r else [Vector2i.ZERO]:
			if _free(middle + d * r, room):
				s.at = Vector2i(posmod(middle.x + d.x * r, w.voxels()), middle.y + d.y * r)
				return s
	return null                                              # nothing but water and roofs


## The middle of the inn, or the gate of a city below a mountain.
func _door(site: Records.Site, middle: Vector2i) -> Vector2i:
	if Halls.has(w, site):
		return Halls.gate_of(site)
	for st: Layout.Structure in w.layout.of(site):
		if st.role == "inn" and st.level == 0:
			return st.box.position + st.box.size / 2
	return middle


func _free(at: Vector2i, room: int) -> bool:
	if not _dungeons._dry(at):
		return false
	for y in range(-room, room + 1):
		for x in range(-room, room + 1):
			var st := w.layout.at(posmod(at.x + x, w.voxels()), at.y + y, 0)
			if st != null and st.kind != Layout.YARD:
				return false
	if w.edition >= Layout.ROOMY:                            # nor does a house or wall stand before it, where it would cover the stone
		for y in range(-room, 5):
			for x in range(-room, 5):
				if maxi(x, y) > room and Layout.solid(w.layout.at(posmod(at.x + x, w.voxels()), at.y + y, 0)):
					return false
	return _dungeons.at(at, 0, CLEAR) == null and w.caves().around(at, CLEAR).is_empty()


# --------------------------------------------------------------- near ----
## Columns from a place to a stone, the short way around the planet.
func gap(s: Stone, at: Vector2i) -> Vector2i:
	return Vector2i(posmod(s.at.x - at.x + w.voxels() / 2, w.voxels()) - w.voxels() / 2, s.at.y - at.y)


static func steps(d: Vector2i) -> int:
	return maxi(absi(d.x), absi(d.y))


func _tile_of(at: Vector2i) -> Vector2i:
	return Vector2i(posmod(at.x, w.voxels()), at.y) / World.TILE


## The stone within reach of a column, or null.
func near(at: Vector2i, reach: int = REACH) -> Stone:
	var seen := {}
	for d: Vector2i in [Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(1, 1)]:
		seen[_tile_of(at + d * reach)] = true
	for t: Vector2i in seen:
		var s := in_tile(t)
		if s != null and steps(gap(s, at)) <= reach:
			return s
	return null


## An untouched stone in the wild of this tile whose hum can be felt for the first time, or null.
func hum(at: Vector2i) -> Stone:
	var s := in_tile(_tile_of(at))
	if s == null or not s.wild() or touched.has(s.id) or hummed.has(s.id) or steps(gap(s, at)) > SENSE:
		return null
	hummed[s.id] = true
	return s


## The party lays hands on a stone. True the first time.
func touch(s: Stone, minutes: int) -> bool:
	if touched.has(s.id):
		return false
	touched[s.id] = minutes
	return true


func by_id(id: String) -> Stone:
	if id.begins_with("w"):
		var at := id.substr(1).split(",")
		return in_tile(Vector2i(int(at[0]), int(at[1])))
	var n := int(id.substr(1))
	return of(w.sites[n]) if n >= 0 and n < w.sites.size() else null


## The stones the party has touched.
func known() -> Array:
	return touched.keys().map(by_id).filter(func(s: Stone) -> bool: return s != null)


# ------------------------------------------------------------- travel ----
## Tiles between two stones, the short way around the planet.
func distance(a: Stone, b: Stone) -> float:
	return sqrt(_apart(a.tile, b.tile))


func _apart(a: Vector2i, b: Vector2i) -> int:
	var dx := absi(a.x - b.x)
	dx = mini(dx, w.w - dx)
	return dx * dx + (a.y - b.y) * (a.y - b.y)


func _hostile(a: Records.Site, b: Records.Site) -> bool:
	if a.civ < 0 or b.civ < 0 or a.civ == b.civ:
		return false
	return w.civilizations[a.civ].relations.get(b.civ, 0) < HOSTILE


func _cities() -> Array:
	return _homes.values().filter(func(s: Records.Site) -> bool: return Towns.tier_of(s) == Towns.CITY)


## The places whose stones join the landmasses: all cities, and the gateways of land without one.
func _ports() -> Array:
	if _gates == null:
		_gates = Danger.gateways(w)
	return _cities() + _gates


## Port -> those on other landmasses it always tells of: the shortest hops that join all land with a port.
func _over_sea() -> Dictionary:
	if _crossings != null:
		return _crossings
	var lands := []
	var part := []
	part.resize(w.w * w.h)
	part.fill(0)
	for s: Records.Site in _ports():
		if part[s.y * w.w + s.x] == 0:
			_flood(Vector2i(s.x, s.y), part, lands.size() + 1)
			lands.append(_ports().filter(func(c: Records.Site) -> bool: return part[c.y * w.w + c.x] == lands.size() + 1))
	var out := {}
	while lands.size() > 1:
		var best := []
		for i in range(lands.size()):
			for j in range(i):
				for a: Records.Site in lands[i]:
					for b: Records.Site in lands[j]:
						var row := [_apart(Vector2i(a.x, a.y), Vector2i(b.x, b.y)), a.id, b.id, i, j]
						if best.is_empty() or row < best:
							best = row
		out.get_or_add(best[1], []).append(best[2])
		out.get_or_add(best[2], []).append(best[1])
		lands[best[4]] += lands.pop_at(best[3])
	_crossings = out
	return out


## Marks all land that can be walked to from a tile.
func _flood(from: Vector2i, part: Array, mark: int) -> void:
	var todo := [from]
	part[from.y * w.w + from.x] = mark
	while todo:
		var t: Vector2i = todo.pop_back()
		for d: Vector2i in AROUND.slice(0, 4):
			var i := (t.y + d.y) * w.w + posmod(t.x + d.x, w.w)
			if t.y + d.y >= 0 and t.y + d.y < w.h and part[i] == 0 and not w.f.ocean[i] and w.f.water[i] != World.WATER_LAKE:
				part[i] = mark
				todo.append(Vector2i(posmod(t.x + d.x, w.w), t.y + d.y))


## The stones a party hears of at this one; nothing outside the cities and the gateways of land without one.
func told(s: Stone) -> Array:
	if s.site == null:
		return []
	var id: int = s.site.id
	if Towns.tier_of(s.site) != Towns.CITY:
		return _over_sea().get(id, []).map(func(i: int) -> Stone: return of(w.sites[i])).filter(func(o: Stone) -> bool: return o != null)
	if not _told.has(id):
		var cities := {}
		for c: Records.Site in _cities():
			if c.id != id:
				cities[c.id] = c
		var found := []
		if s.site.civ >= 0:
			found.append(w.civilizations[s.site.civ].capital)
		for r: Records.Route in w.trade_routes:
			if r.closed == Records.NEVER and id in [r.a, r.b]:
				found.append(r.b if r.a == id else r.a)
		if cities:
			found.append(Records.smallest(cities.values(), func(c: Records.Site) -> Array: return [_apart(Vector2i(c.x, c.y), s.tile), c.id]).id)
		found = found.filter(func(i: int) -> bool: return cities.has(i) and not _hostile(s.site, cities[i])) + _over_sea().get(id, [])
		var once := {}
		for i: int in found:
			once[i] = true
		_told[id] = once.keys()
	return _told[id].map(func(i: int) -> Stone: return of(w.sites[i])).filter(func(o: Stone) -> bool: return o != null)


## Gold the whole party pays.
func toll(a: Stone, b: Stone) -> int:
	return ceili((BASE + PER_TILE * distance(a, b)) * discount.call() * (1.0 if touched.has(b.id) else TOLD))


## Where the party can go from a stone, nearest first: [stone, toll, whether it has been there].
func destinations(from: Stone) -> Array:
	var all := {}
	for s: Stone in known() + told(from):
		if s.id != from.id:
			all[s.id] = s
	return Records.ordered(all.values(), func(s: Stone) -> Array: return [distance(from, s), s.id]).map(func(s: Stone) -> Array: return [s, toll(from, s), touched.has(s.id)])


func to_dict() -> Dictionary:
	return {"touched": touched, "hummed": hummed.keys()}


func load_from(d: Dictionary) -> void:
	for id: String in d.get("touched", {}):
		touched[id] = int(d.touched[id])
	for id: String in d.get("hummed", []):
		hummed[id] = true
