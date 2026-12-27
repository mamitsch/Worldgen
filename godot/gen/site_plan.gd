class_name SitePlan
extends RefCounted
## The floor plan of a place or a ruin, worked out when it is needed. See ``worldgen/history/ruins.py``.
##
## The people that built it choose the kind of layout, its role and its past choose the rooms, and the cause of its fall the
## state each room is in. Works, books and tombs of the chronicle lie in the rooms.

enum { PRIME, SECURE, COMMON }
const SECURE_ROOMS := ["treasury", "crypt", "royal tomb", "ley tap", "engine hall", "ley core", "stasis hall", "reliquary"]
const PRIME_ROOMS := ["throne hall", "keep", "sanctum", "market", "temple", "great hall", "command post", "sealed gate", "meeting hall", "brood chamber"]
const DWELLING := {"walled": "house", "hall": "quarters", "grove": "tree dwelling", "tower": "chamber", "warren": "burrow", "pyramid": "dwelling",
	"grid": "cell block", "vault": "habitation cell"}
const SMITHING := ["iron", "copper", "tin", "gold", "silver", "steel goods", "crude iron", "arms", "war gear", "scalemail", "firearms", "machine parts", "clockwork"]
const ROOMS := {"capital": ["throne hall", "treasury", "market", "temple", "barracks"], "fortress": ["keep", "treasury", "armory", "barracks"],
	"temple": ["sanctum", "reliquary", "cloister", "refectory"], "town": ["market", "temple", "meeting hall"], "village": ["meeting hall", "shrine"],
	"farm": ["farmhouse", "barn", "granary"], "mine": ["shaft head", "ore store", "bunkhouse", "gallery", "gallery"]}


class Room:
	var id: int
	var kind: String
	var level: int                      # 0 on the ground, below it negative, upper floors positive
	var x: int
	var y: int
	var w: int
	var h: int
	var condition := "intact"
	var features: Array[String] = []
	var artifacts: Array[int] = []
	var books: Array[int] = []
	var tombs: Array[int] = []          # figures buried here
	var links: Array[int] = []          # rooms reached from here

	func middle() -> Vector2:
		return Vector2(x + w / 2.0, y + h / 2.0)

	func apart(at: Vector2) -> float:
		return (x + w / 2.0 - at.x) ** 2 + (y + h / 2.0 - at.y) ** 2


var site: Records.Site
var style := ""
var material := ""
var size := World.CHUNK                 # columns per side
var corner := Vector2i.ZERO             # chunk of the north-west corner
var rooms: Array[Room] = []
var features: Array[String] = []        # what is true of the whole place

var _w: World
var _rng: PyRandom
var _slots := [[], [], []]              # of each rank: [level, x, y, w, h], the best first


func _init(world: World, of: Records.Site) -> void:
	_w = world
	site = of
	_rng = world.rng(["site-plan", site.id])
	style = site.style if site.style else "walled"
	material = Tables.of("peoples").cultures.get(site.race, {"material": "stone"}).material
	size = World.CHUNK * Settlements.plan_chunks(site)
	corner = Vector2i.ONE * ((site.extent - size / World.CHUNK) / 2) + Vector2i(site.rx, site.ry)
	var program := _program()
	call("_" + style, size, size / 2, program.size())
	for kind: String in program:
		var want := SECURE if kind in SECURE_ROOMS else PRIME if kind in PRIME_ROOMS else COMMON
		for rank: int in [want, COMMON, PRIME, SECURE]:
			if _slots[rank]:
				var slot: Array = _slots[rank].pop_front()
				var r := Room.new()
				r.id = rooms.size()
				r.kind = kind
				r.level = slot[0]
				r.x = slot[1]
				r.y = slot[2]
				r.w = slot[3]
				r.h = slot[4]
				rooms.append(r)
				break
	_connect()
	match style:
		"walled":
			features.append("curtain wall of %s with four gates" % material if site.defenses else "open streets, no wall")
		"warren":
			features.append("dug into the earth")
		"hall", "vault":
			features.append("cut into the living rock")
		"tower":
			if site.defenses:
				features.append("ring ditch and palisade")
	if not site.stands():
		_damage(History.YEARS - site.ruined)
	_furnish()


func rooms_of(kind: String) -> Array:
	return rooms.filter(func(r: Room) -> bool: return r.kind == kind)


# --------------------------------------------------------------- layouts ----
func _slot(rank: int, level: int, x: int, y: int, w: int, h: int) -> void:
	_slots[rank].append([level, x, y, w, h])


## Corners of a net of plots, those nearest to the middle first.
func _plots(from: int, to: int, c: int, fits: Callable) -> Array:
	var rows := []
	for x in range(from, to, 8):
		for y in range(from, to, 8):
			if fits.call(x, y):
				rows.append([(x + 3 - c) ** 2 + (y + 3 - c) ** 2, rows.size(), x, y])
	rows.sort()
	return rows.map(func(r: Array) -> Vector2i: return Vector2i(r[2], r[3]))


func _walled(s: int, c: int, _n: int) -> void:
	_slot(PRIME, 0, c - 7, c - 7, 14, 14)
	for d: Vector2i in [Vector2i(-6, -6), Vector2i(1, -6), Vector2i(-6, 1), Vector2i(1, 1)]:
		_slot(SECURE, -1, c + d.x, c + d.y, 5, 5)
	var i := 0
	for b: Vector2i in _plots(2, s - 8, c, func(x: int, y: int) -> bool: return not (c - 14 < x and x < c + 8 and c - 14 < y and y < c + 8)):
		var w := _rng.randint(5, 6)
		_slot(PRIME if i < 3 else COMMON, 0, b.x, b.y, w, _rng.randint(5, 6))
		i += 1


func _hall(s: int, c: int, n: int) -> void:
	_slot(COMMON, 0, c - 4, s - 10, 8, 6)                   # gatehouse on the surface
	var depth := clampi(1 + n / 8, 2, 5)
	for level in range(-1, -depth - 1, -1):
		var deepest := level == -depth
		_slot(SECURE if deepest else PRIME, level, c - 8, 3, 16, 9)
		for y in range(14, s - 9, 9):
			_slot(SECURE if deepest else COMMON, level, c - 12, y, 9, 7)
			_slot(SECURE if deepest else COMMON, level, c + 3, y, 9, 7)


func _grove(_s: int, c: int, _n: int) -> void:
	_slot(PRIME, 0, c - 4, c - 4, 8, 8)                     # the heart tree
	_slot(SECURE, -1, c - 3, c - 3, 6, 6)                   # root cellar under it
	var i := 0
	var ring := 1
	while 3 + 8 * ring <= c - 4:
		var r := 3 + 8 * ring
		var k := maxi(5, int(2 * PI * r / 9))
		for j in range(k):
			var a := 2 * PI * (j + 0.5 * (ring % 2)) / k
			_slot(PRIME if i < 3 else COMMON, int(ring == 1 and j % 2), int(c + r * cos(a)) - 2, int(c + r * sin(a)) - 2, 5, 5)
			i += 1
		ring += 1


func _tower(s: int, c: int, n: int) -> void:
	var top := clampi(n / 4, 2, 6)
	var spots := _plots(3, s - 9, c, func(x: int, y: int) -> bool: return absi(x + 3 - c) > 11 or absi(y + 3 - c) > 11)
	_slot(PRIME, 0, c - 6, c - 6, 12, 12)                   # the hall at the foot
	_slot(PRIME, 0, spots[0].x, spots[0].y, 6, 6)           # a yard at the gate
	_slot(PRIME, top, c - 6, c - 6, 12, 12)                 # the high chamber
	_slot(SECURE, -1, c - 6, c - 6, 12, 6)
	_slot(SECURE, -1, c - 6, c, 12, 6)
	_slot(SECURE, -2, c - 5, c - 5, 10, 10)
	for level in range(1, top):
		_slot(COMMON, level, c - 6, c - 6, 12, 6)
		_slot(COMMON, level, c - 6, c, 12, 6)
	for b: Vector2i in spots.slice(1):
		_slot(COMMON, 0, b.x, b.y, 6, 6)


func _warren(s: int, c: int, n: int) -> void:
	var placed := [[-1, c - 3, c - 3, 6, 6]]
	_slot(PRIME, 0, c - 2, c - 2, 4, 4)                     # the mouth of the burrow
	_slots[PRIME].append(placed[0])
	var made := 0
	var tries := 0
	while made < n + 6 and tries < 4000:
		tries += 1
		var from: Array = _rng.choice(placed)
		var w := _rng.randint(4, 7)
		var h := _rng.randint(4, 7)
		var d: Vector2i = _rng.choice([Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)])
		var x: int
		var y: int
		if d.x:
			x = from[1] + from[3] + 2 if d.x > 0 else from[1] - w - 2
		else:
			x = from[1] + _rng.randint(-2, 2)
		if d.y:
			y = from[2] + from[4] + 2 if d.y > 0 else from[2] - h - 2
		else:
			y = from[2] + _rng.randint(-2, 2)
		var level: int = -2 if made > n / 2 and _rng.random() < 0.5 else from[0]
		if x < 1 or x + w >= s - 1 or y < 1 or y + h >= s - 1:
			continue
		if placed.any(func(p: Array) -> bool:
				return p[0] == level and x < p[1] + p[3] + 1 and p[1] < x + w + 1 and y < p[2] + p[4] + 1 and p[2] < y + h + 1):
			continue
		placed.append([level, x, y, w, h])
		made += 1
		var far := (x - c) ** 2 + (y - c) ** 2 > (s / 4.0) ** 2
		_slot(SECURE if level == -2 and far else COMMON, level, x, y, w, h)


func _pyramid(s: int, c: int, n: int) -> void:
	var steps := clampi(n / 6, 2, 4)
	_slot(PRIME, steps, c - 3, c - 3, 6, 6)                 # sanctum on the summit
	_slot(SECURE, 0, c - 4, c - 4, 8, 8)                    # chamber in the heart of the base
	_slot(SECURE, -1, c - 3, c - 3, 6, 6)
	for level in range(1, steps):
		var half := maxi(3, (18 - 4 * level) / 2)
		_slot(PRIME, level, c - half, c - half, 2 * half, 2 * half)
	for b: Vector2i in _plots(3, s - 9, c, func(x: int, y: int) -> bool: return absi(x + 3 - c) > 11 or absi(y + 3 - c) > 11):
		_slot(COMMON, 0, b.x, b.y, 6, 6)


func _grid(s: int, c: int, _n: int) -> void:
	_slot(PRIME, 0, c - 6, c - 6, 12, 12)
	_slot(SECURE, -1, c - 6, c - 6, 12, 6)
	_slot(SECURE, -1, c - 6, c, 12, 6)
	var i := 0
	for b: Vector2i in _plots(4, s - 9, c, func(x: int, y: int) -> bool: return absi(x + 3 - c) > 9 or absi(y + 3 - c) > 9):
		_slot(PRIME if i < 2 else COMMON, 0, b.x, b.y, 6, 6)
		i += 1


func _vault(s: int, c: int, _n: int) -> void:
	_slot(PRIME, 0, c - 4, s - 12, 8, 8)                    # the sealed gate
	_slot(SECURE, -1, c - 5, c - 5, 10, 10)                 # ley core
	for d: Vector2i in [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]:      # four halls on the axes, two levels down
		_slot(SECURE, -2, c + 14 * d.x - 5, c + 14 * d.y - 5, 10, 10)
	for j in range(8):                                      # eight chambers in a ring around the core
		var a := PI * j / 4 + PI / 8
		_slot(COMMON, -1, int(c + 15 * cos(a)) - 3, int(c + 15 * sin(a)) - 3, 7, 7)
	_slot(COMMON, -2, c - 4, c - 4, 8, 8)


# ----------------------------------------------------------------- rooms ----
## Which rooms the place has, the most important first.
func _program() -> Array:
	if style == "vault":
		return ["sealed gate", "ley core", "engine hall", "stasis hall", "archive", "observatory", "assembly hall", "conduit chamber", "foundry",
			"habitation cell", "habitation cell", "garden dome", "store"]
	var kind := site.original_kind
	var out: Array = ROOMS.get(kind, ["meeting hall"]).duplicate()
	if kind == "farm" and site.subtype in ["vineyard", "orchard", "forest garden"]:
		out.append("press house")
	if kind == "mine" and not site.subtype.ends_with("quarry") and not site.subtype.ends_with("pit"):
		out.append("smelter")
	if style == "grid":
		out[0] = "brood chamber" if site.race == "trang" else "command post"
	var end := mini(site.ruined, History.YEARS)
	var builder: int = site.owners[0][1] if site.owners else site.civ
	for row: Array in [["ley_tapping", "ley tap"], ["ley_engines", "engine hall"]]:
		var known: bool = (w_tech(builder, row[0]) <= end) or (_w.civilizations[builder].origin == "starfaring" and row[0] == "ley_tapping")
		if known and kind not in ["village", "farm", "mine"] and (kind == "capital" or _w.f.arcane_flux[site.y * _w.w + site.x] > 45):
			out.append(row[1])
	var dead := _w.figures.filter(func(f: Records.Figure) -> bool: return f.buried_at == site.id)
	if dead.any(func(f: Records.Figure) -> bool: return f.role == "ruler"):
		out.append("royal tomb")
	if dead:
		out.append("crypt")
	if _w.books.any(func(b: Records.Book) -> bool: return site.id in b.copies):
		out.append("library")
	if site.resources.any(func(g: String) -> bool: return g in SMITHING):
		out.append("forge")
	out += ["storehouse", "well", "workshop"]
	var n := maxi(out.size() + (0 if kind in ["farm", "mine"] else 2), mini(36, 6 + site.peak_population / 120))
	var home: String = DWELLING.get(style, "house")
	while out.size() < n:
		out.append(_rng.choice([home, home, home, "workshop", "storehouse"]))
	return out


## The year a realm found out about something by itself or from traders.
func w_tech(civ: int, key: String) -> int:
	for e in _w.events:
		if e.kind == "discovery" and e.civ == civ and e.cause == key:
			return e.year
	return Records.NEVER


static func _link(a: Room, b: Room) -> void:
	if b.id not in a.links:
		a.links.append(b.id)
		b.links.append(a.id)


## A door from each room to the nearest earlier one of its level, and a stair between levels that follow each other.
func _connect() -> void:
	var by_level := {}
	for r in rooms:
		var same: Array = by_level.get_or_add(r.level, [])
		if same:
			_link(r, Records.smallest(same, func(o: Room) -> float: return o.apart(r.middle())))
		same.append(r)
	var levels := by_level.keys()
	levels.sort()
	for i in range(levels.size() - 1):
		var best := []
		for a: Room in by_level[levels[i]]:
			for b: Room in by_level[levels[i + 1]]:
				if best.is_empty() or a.apart(b.middle()) < best[0]:
					best = [a.apart(b.middle()), a, b]
		_link(best[1], best[2])
		best[1].features.append("stair up")
		best[2].features.append("stair down")


# ---------------------------------------------------------------- damage ----
func _some(share: float) -> Array:
	return rooms.filter(func(_r: Room) -> bool: return _rng.random() < share)


func _damage(age: int) -> void:
	match site.ruin_cause:
		"razed":
			features.append_array(["breach in the %s wall" % _rng.choice(["north", "east", "south", "west"]), "scorched ground", "mass grave outside the walls"])
			for r: Room in _some(0.6):
				r.condition = _rng.choice(["burned", "burned", "collapsed"])
			for r in rooms:
				if r.kind in ["treasury", "reliquary", "storehouse", "market", "armory"]:
					r.condition = "looted"
		"plague":
			features.append_array(["plague pit beyond the last houses", "everything left where it stood"])
			for r in rooms:
				if r.kind in DWELLING.values() and _rng.random() < 0.35:
					r.condition = "sealed"
					r.features.append("plague mark painted on the door")
		"arcane_surge":
			var works := rooms.filter(func(r: Room) -> bool: return r.kind in ["engine hall", "ley tap"])
			var others: Room = _rng.choice(rooms)           # drawn in any case, as in the Python game
			var heart: Room = works[0] if works else others
			heart.features.append("origin of the surge")
			features.append_array(["crater of fused glass", "wild magic lingers", "arcane crystal grown through the floors"])
			for r in rooms:
				var d := sqrt(r.apart(heart.middle())) + 6 * absi(r.level - heart.level)
				r.condition = "fused" if d < size * 0.22 else "warped" if d < size * 0.45 else r.condition
		"eruption":
			features.append("buried under ash and cooled lava")
			for r in rooms:
				r.condition = "buried" if r.level >= 0 else "sealed"
		"earthquake":
			var line := _rng.randint(size / 4, 3 * size / 4)
			features.append("fissure running north to south at x=%d" % line)
			for r in rooms:
				if (r.x <= line and line < r.x + r.w) or (r.level < 0 and _rng.random() < 0.4):
					r.condition = "collapsed"
		"flood":
			features.append("silt a man's height deep")
			for r in rooms:
				r.condition = "flooded" if r.level < 0 else "collapsed" if _rng.random() < 0.25 else "overgrown"
		"famine", "abandoned":
			features.append("left in good order, doors barred from outside")
			for r in rooms:
				r.condition = "emptied"
		"beast":
			features.append("claw marks on the gates")
			var den: Room = Records.largest(rooms, func(r: Room) -> int: return r.w * r.h)
			den.condition = "lair"
			den.features.append("gnawed bones")
			for r: Room in _some(0.4):
				if r != den:
					r.condition = "collapsed"
		"cataclysm":
			features.append_array(["machines dormant", "qi conduits cold"])
			for r in rooms:
				r.condition = "sealed"
			_rng.choice(rooms.slice(2)).condition = "breached"
			rooms_of("ley core")[0].condition = "dormant"
	if age > 80 and site.ruin_cause != "cataclysm":
		features.append("overgrown")
		for r in rooms:
			if r.level >= 0 and r.condition == "intact" and _rng.random() < 0.5:
				r.condition = "overgrown"


## Puts what the chronicle left here into the rooms.
func _furnish() -> void:
	var room := func(kinds: Array) -> Room:
		for kind: String in kinds:
			for r in rooms:
				if r.kind == kind:
					return r
		return rooms[0]
	for art in _w.artifacts:
		if art.site == site.id and art.holder == Records.NOBODY:
			var buried: bool = art.history.size() > 0 and art.history[-1][1].begins_with("buried with")
			var to: Room = room.call(["royal tomb", "crypt"] if buried else ["ley core", "treasury", "reliquary", "sanctum", "throne hall", "keep"])
			to.artifacts.append(art.id)
			if to.condition == "looted":
				to.features.append("hidden compartment the looters missed")
	for book in _w.books:
		if site.id in book.copies:
			room.call(["library", "archive", "sanctum"]).books.append(book.id)
	for f in _w.figures:
		if f.buried_at == site.id:
			room.call(["royal tomb", "crypt"] if f.role == "ruler" else ["crypt", "royal tomb"]).tombs.append(f.id)
