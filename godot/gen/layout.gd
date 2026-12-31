class_name Layout
extends RefCounted
## Where a place stands on the ground: houses, walls, gates, stairs, fields and ponds. See ``worldgen/layout.py``.
##
## Each structure has one fixed place in the world, so a chunk only lists those that touch it.

enum { YARD, FIELD, POND, GATE, WALL, ENTRANCE, BUILDING }
const WORDS := ["yard", "field", "pond", "gate", "wall", "entrance", "building"]
const RANKS := [4, 3, 2, 1, 1, 0, 0]       # what one meets first on a column, by kind
const S := World.CHUNK
const DOORSTEP := 3                     # columns per side of a stair
const SLANT := 8                        # how far beside its room a stair may start
const ROLES := {"village": ["inn", "shop_general"],
	"town": ["inn", "shop_general", "shop_weapons", "shop_armor", "shop_alchemist", "temple"],
	"stronghold": ["inn", "shop_general", "shop_weapons", "shop_armor", "shop_alchemist", "temple"],
	"city": ["inn", "shop_general", "shop_weapons", "shop_armor", "shop_alchemist", "shop_fletcher", "shop_magic", "temple"]}
const KEEP := ["throne hall", "keep", "sanctum", "temple", "treasury", "crypt", "royal tomb", "ley tap", "engine hall", "reliquary", "brood chamber", "command post"]
const SIDES: Array[Vector2i] = [Vector2i(0, 1), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, -1)]      # south first: there a door is seen best
const ROOMY := 3                        # from this edition of the world on houses stand in rows with lanes between them
const LANE := 4                         # columns between two rows
const SPARE := ["armory", "forge", "barracks", "library", "cloister", "shrine", "refectory", "well"]


class Structure:
	var site: Records.Site
	var kind: int
	var label: String                   # the room, or what a field carries
	var box: Rect2i                     # columns of the world
	var level := 0
	var condition := "intact"
	var room := -1
	var ruined := false
	var role := ""                      # what the house is set aside for: inn, shop_general ... temple
	var quarter := false                # in the quarter of the half peoples
	var face := 0                       # the side its door is in, see ``SIDES``
	var door := Vector2i.ZERO           # the column before the door, outside the house
	var passage := Rect2i()             # a tower beside a gate: the way through it
	var joined := 0                     # sides at which another house begins at once: 1 west, 2 east, 4 north, 8 south

	## The same house by itself with its door in the south, and so many columns wide.
	func turned(wide: int) -> Structure:
		var o := Structure.new()
		o.site = site
		o.kind = kind
		o.label = label
		o.role = role
		o.quarter = quarter
		o.level = level
		o.box = Rect2i(box.position, Vector2i(wide, mini(box.size.x, box.size.y)))
		o.door = Vector2i(box.position.x + wide / 2, o.box.end.y)
		return o


var w: World
var _built := {}                        # site -> its structures
var _tiles := {}                        # tile -> the first site in it
var _cells := {}                        # chunk -> sites that touch it
var _deep := {}                         # ... and those whose halls lie below it
var _halls := {}                        # site -> its halls
var _boxes := {}                        # site -> what stands in them


func _init(world: World) -> void:
	w = world
	for s in w.trial.places if w.trial else []:              # of several places in a tile the largest is the first
		var t := s.y * w.w + s.x
		if not _tiles.has(t) or Towns.tier_of(s) > Towns.tier_of(w.sites[_tiles[t]]):
			_tiles[t] = s.id
	for s in w.sites:
		_tiles.get_or_add(s.y * w.w + s.x, s.id)
		for j in range(s.extent):
			for i in range(s.extent):
				_cells.get_or_add(Vector2i(posmod(s.rx + i, w.voxels() / S), s.ry + j), []).append(s.id)
		if Halls.has(w, s):
			var box := Halls.frame(s).grow(Below.WILD)
			for y in range(floori(float(box.position.y) / S), floori(float(box.end.y - 1) / S) + 1):
				for x in range(floori(float(box.position.x) / S), floori(float(box.end.x - 1) / S) + 1):
					_deep.get_or_add(Vector2i(posmod(x, w.voxels() / S), y), []).append(s.id)


func of(site: Records.Site) -> Array:
	if not _built.has(site.id):
		if _built.size() > 200:
			_built.erase(_built.keys()[0])
		_built[site.id] = _build(site)
	return _built[site.id]


## The structures on the ground of a chunk, those to be drawn first in front.
func in_chunk(chunk: Vector2i, depth: int = 0) -> Array:
	var around := Rect2i(Vector2i(posmod(chunk.x, w.voxels() / S), chunk.y) * S, Vector2i(S, S))
	var out := []
	for id: int in (_deep if depth else _cells).get(around.position / S, []):
		for st: Structure in of(w.sites[id]):
			if st.level == -depth and _seen_from(st, around.position.x).intersects(around):
				out.append(st)
	return Records.ordered(out, func(st: Structure) -> Array: return [st.kind, st.box.position.y])


## What stands on a column of the world: a house or a stair before a wall, a pond or a field, and those before the street; or null.
func at(gx: int, gy: int, depth: int = 0) -> Structure:
	var spot := Vector2i(posmod(gx, w.voxels()), gy)
	var best: Structure = null
	for id: int in (_deep if depth else _cells).get(Vector2i(spot.x / S, floori(float(spot.y) / S)), []):
		for st: Structure in of(w.sites[id]):
			if st.level == -depth and _seen_from(st, spot.x).has_point(spot) and (best == null or RANKS[st.kind] < RANKS[best.kind]):
				best = st
	return best


## The box of a structure on the same lap around the planet as a column.
func _seen_from(st: Structure, gx: int) -> Rect2i:
	var by := roundi(float(gx - st.box.position.x) / w.voxels()) * w.voxels()
	return st.box if by == 0 else Rect2i(st.box.position + Vector2i(by, 0), st.box.size)


## The halls that lie below a chunk or near it.
func halls_near(chunk: Vector2i) -> Array:
	return _deep.get(chunk, []).map(func(id: int) -> Halls: return halls_of(w.sites[id]))


func halls_of(site: Records.Site) -> Halls:
	of(site)
	return _halls[site.id]


func boxes_of(site: Records.Site) -> Array:
	return _boxes[site.id]


## The way to the nearest house of a living place, those below the ground too; nothing for a place without houses.
func way_to(site: Records.Site, from: Vector2i) -> Variant:
	var best: Variant = null
	var wide := w.voxels()
	for st: Structure in of(site):
		if st.kind != BUILDING:
			continue
		var x := posmod(st.box.position.x - from.x + wide / 2, wide) - wide / 2
		var y := st.box.position.y - from.y
		var gap := Vector2i(maxi(x, 0) + mini(x + st.box.size.x - 1, 0), maxi(y, 0) + mini(y + st.box.size.y - 1, 0))
		if best == null or maxi(absi(gap.x), absi(gap.y)) < maxi(absi(best.x), absi(best.y)):
			best = gap
	return best


## Whether a structure bars the way: walls, and houses that stand. A house is entered from the column before its door.
static func solid(st: Structure) -> bool:
	return st != null and not st.ruined and st.kind in [WALL, BUILDING]


## The column before the middle of a side of a box.
static func before(box: Rect2i, face: int) -> Vector2i:
	match face:
		0: return Vector2i(box.position.x + box.size.x / 2, box.end.y)
		1: return Vector2i(box.end.x, box.position.y + box.size.y / 2)
		2: return Vector2i(box.position.x - 1, box.position.y + box.size.y / 2)
	return Vector2i(box.position.x + box.size.x / 2, box.position.y - 1)


## Gives every house its door: in the first side before which nothing stands, and below the ground where there is floor.
func _doors(out: Array, halls: Halls = null) -> void:
	for st: Structure in out:
		if st.kind != BUILDING:
			continue
		st.door = before(st.box, 0)
		for face in range(4):
			var step := before(st.box, face)
			if out.any(func(o: Structure) -> bool: return o != st and o.level == st.level and o.kind in [BUILDING, WALL, ENTRANCE, POND] and o.box.has_point(step)):
				continue
			if halls and st.level < 0 and halls.cell(step) not in [Halls.FLOOR, Halls.PAVED]:
				continue
			st.face = face
			st.door = step
			break
		for o: Structure in out:
			if o != st and o.kind == BUILDING and o.level == st.level:
				if mini(o.box.end.y, st.box.end.y) - maxi(o.box.position.y, st.box.position.y) > 1:
					st.joined |= int(o.box.end.x == st.box.position.x) | int(o.box.position.x == st.box.end.x) << 1
				if mini(o.box.end.x, st.box.end.x) - maxi(o.box.position.x, st.box.position.x) > 1:
					st.joined |= int(o.box.end.y == st.box.position.y) << 2 | int(o.box.position.y == st.box.end.y) << 3


## The way to the nearest gate of a walled place, for somebody who stands outside its wall; nothing for others.
func gate_ahead(site: Records.Site, from: Vector2i) -> Variant:
	var ring := Rect2i()
	var gates := []
	for st: Structure in of(site):
		if st.kind == WALL:
			ring = st.box if ring.size == Vector2i.ZERO else ring.merge(st.box)
		elif st.kind == GATE:
			gates.append(st.box.get_center())
	var spot := Vector2i(posmod(from.x, w.voxels()), from.y)
	if gates.is_empty() or ring.has_point(spot):
		return null
	return Records.smallest(gates.map(func(g: Vector2i) -> Vector2i:
		var d := g - spot
		d.x = posmod(d.x + w.voxels() / 2, w.voxels()) - w.voxels() / 2
		return d), func(d: Vector2i) -> int: return maxi(absi(d.x), absi(d.y)))


## The places whose ground lies on a chunk.
func sites_on(chunk: Vector2i) -> Array:
	return _cells.get(chunk, []).map(func(id: int) -> Records.Site: return w.sites[id])


func site_in(tile: int) -> Records.Site:
	return w.sites[_tiles[tile]] if _tiles.has(tile) else null


## The place a column belongs to: the one in its tile, or in the ``TestWorld``, where a tile has several, the nearest of them.
func place_at(at_: Vector2i) -> Records.Site:
	var tile := Vector2i(posmod(at_.x, w.voxels()), at_.y) / World.TILE
	if w.trial == null or not w.trial.holds(tile):
		return site_in(tile.y * w.w + tile.x)
	return Records.smallest(w.trial.places.filter(func(s: Records.Site) -> bool: return Vector2i(s.x, s.y) == tile), func(s: Records.Site) -> float:
		var box := Halls.frame(s).merge(TestWorld.ground_box(s)) if Halls.has(w, s) and Halls.frame(s).has_point(at_) and not w.trial.places.any(func(o: Records.Site) -> bool: return TestWorld.ground_box(o).has_point(at_)) else TestWorld.ground_box(s)
		return Vector2(at_).distance_to(Vector2(at_.clamp(box.position, box.end - Vector2i.ONE))))


## Whether wild plants are kept off its ground. Grove builders leave the trees standing in their fields.
static func clears(st: Structure) -> bool:
	return not st.ruined and not (st.kind == FIELD and st.site.style == "grove")


func _put(out: Array, site: Records.Site, kind: int, label: String, x: int, y: int, wide: int, high: int, level: int = 0) -> Structure:
	var st := Structure.new()
	st.site = site
	st.kind = kind
	st.label = label
	st.box = Rect2i(x, y, wide, high)
	st.level = level
	st.ruined = not site.stands()
	out.append(st)
	return st


func _build(site: Records.Site) -> Array:
	if site.kind == "lair":                                 # a hole in the ground; nobody built anything
		return []
	if Halls.has(w, site):
		return _below(site)
	var out := []
	var plan := SitePlan.new(w, site)
	var ox := plan.corner.x * S
	var oy := plan.corner.y * S
	var roles := _roles(site, plan)
	var apart := _quarter(site, plan, roles)
	if site.lives() and site.style != "grove":              # grove builders live among the trees
		_put(out, site, YARD, "farmyard" if site.kind == "farm" else "pit head" if site.kind == "mine" else "streets", ox, oy, plan.size, plan.size)
	var rows := _rows(plan) if w.edition >= ROOMY and site.lives() else {}
	var houses := _raised(plan, roles, rows) if w.edition and site.lives() else {}
	for r in plan.rooms:
		var box: Rect2i = houses.get(r.id, rows.get(r.id, Rect2i(r.x, r.y, r.w, r.h)))
		_dress(_put(out, site, BUILDING, r.kind, ox + box.position.x, oy + box.position.y, box.size.x, box.size.y, 0 if houses.has(r.id) else r.level), r, roles, apart)
	if site.style == "walled" and site.defenses:
		_walls(out, site, ox, oy, plan.size)
	if site.lives() and w.edition == 0:
		for e: Array in _entrances(plan, roles):
			_dress(_put(out, site, ENTRANCE, e[0].kind, ox + e[1], oy + e[2], DOORSTEP, DOORSTEP), e[0], roles, apart)
	if site.kind == "farm" and site.extent >= 3:
		_fields(out, site, plan.corner)
	if w.edition >= ROOMY and site.lives():
		_apart(out)
	_doors(out)
	return out


## Makes room between the houses on the ground that stand closer than a lane and do not touch: the larger of two gives way, and
## where both are small already and stand side by side, one grows up to the other and they become a row.
func _apart(out: Array) -> void:
	var houses := out.filter(func(st: Structure) -> bool: return st.kind == BUILDING and st.level == 0)
	for turn in range(8):
		var changed := false
		for a: Structure in houses:
			for b: Structure in houses:
				if a == b:
					continue
				var d := Vector2i(b.box.position.x - a.box.end.x, b.box.position.y - a.box.end.y)      # b lies east or south of a
				var axis := 0 if d.x >= d.y else 1
				var other := 1 - axis
				var gap := d[axis]
				if gap <= 0 or gap >= LANE - 1 or b.box.position[other] - a.box.end[other] >= LANE - 1 or a.box.position[other] - b.box.end[other] >= LANE - 1:
					continue
				var least := 3 if a.label == "burrow" or b.label == "burrow" else 4
				var done := false
				for way: int in ([axis, other] if d[other] > 0 else [axis]):
					var need: int = LANE - 1 - d[way]
					var first := a if a.box.size[way] >= b.box.size[way] else b
					for st: Structure in [first, b if first == a else a]:
						var edge: int = st.box.end[way] if st == a else st.box.position[way]
						var leans := houses.any(func(o: Structure) -> bool:      # a neighbour in its row holds this side
							return o != st and (o.box.position[way] if st == a else o.box.end[way]) == edge \
									and o.box.position[1 - way] < st.box.end[1 - way] and st.box.position[1 - way] < o.box.end[1 - way])
						if done or leans or st.box.size[way] - need < least:
							continue
						st.box.size[way] -= need
						if st == b:
							st.box.position[way] += need
						done = true
				var shared := mini(a.box.end[other], b.box.end[other]) - maxi(a.box.position[other], b.box.position[other])
				if not done and shared >= 2:
					a.box.size[axis] += gap                      # a row of two
					done = true
				changed = changed or done
		if not changed:
			break


## Houses on the ground in rows of two that touch, with a lane between the rows: room -> its box in the plan. Only where houses stand
## on a net of plots, eight columns apart.
func _rows(plan: SitePlan) -> Dictionary:
	var out := {}
	var at := {}
	for r in plan.rooms:
		if r.level == 0 and r.w <= 6 and r.h <= 6:
			at[Vector2i(r.x, r.y)] = r
	for spot: Vector2i in at:
		var r: SitePlan.Room = at[spot]
		var box := Rect2i(r.x, r.y, r.w, r.h)
		if at.has(spot + Vector2i(0, 8)) or at.has(spot - Vector2i(0, 8)):
			box.size.y = mini(r.h, 8 - LANE)
		var run := 0                                         # how many houses stand in an unbroken row to its west
		while at.has(spot - Vector2i(8 * (run + 1), 0)):
			run += 1
		if run % 2 == 1:                                     # every second house of a row moves up to its neighbour in the west
			var other: SitePlan.Room = at[spot - Vector2i(8, 0)]
			box.position.x = other.x + other.w
		out[r.id] = box
	return out


## Rooms of a living place that get a house on the ground although the plan has them below it or upstairs: every inn, shop and temple,
## and all burrows of the first level where a people digs. Room -> its box in the plan.
func _raised(plan: SitePlan, roles: Dictionary, rows: Dictionary = {}) -> Dictionary:
	var out := {}
	var roomy := w.edition >= ROOMY
	var taken: Array[Rect2i] = []
	var mine: Array[Rect2i] = []                            # raised houses: these may touch each other
	for r in plan.rooms:
		if r.level == 0:
			taken.append(rows.get(r.id, Rect2i(r.x, r.y, r.w, r.h)))
	var free := func(box: Rect2i, gap: int) -> bool:
		return not taken.any(func(t: Rect2i) -> bool: return box.grow(gap).intersects(t)) and not mine.any(func(t: Rect2i) -> bool: return box.intersects(t))
	for r: SitePlan.Room in Records.ordered(plan.rooms, func(q: SitePlan.Room) -> Array: return [int(not roles.has(q.id)), q.id]):
		var own := Rect2i(r.x, r.y, r.w, r.h)
		if r.level == 0 or not (roles.has(r.id) or (plan.style == "warren" and r.level == -1)):
			continue
		if roomy and r.level == -1 and plan.style == "warren":
			own.size = Vector2i(maxi(4, own.size.x - 2), maxi(4, own.size.y - 2))      # burrows lie two columns apart: smaller houses leave lanes
		if r.level == -1 and plan.style == "warren" and free.call(own, 1) and not taken.any(func(t: Rect2i) -> bool: return own.grow(1).intersects(t)):
			out[r.id] = own
		elif roles.has(r.id):
			var c := plan.size / 2
			var spots := []
			for y in range(2, plan.size - 7):
				for x in range(2, plan.size - 7):
					if roomy and (posmod(x - c + 5, 10 + LANE) not in [0, 5] or posmod(y - c + 2, 5 + LANE) != 0):
						continue                            # rows of two houses, a lane, the next row
					spots.append([(x + 2 - c) ** 2 + (y + 2 - c) ** 2, y, x])
			spots.sort()
			for gap: int in ([LANE - 1, 2, 1, 0] if roomy else [1, 0]):
				for q: Array in spots:
					if free.call(Rect2i(q[2], q[1], 5, 5), gap):
						out[r.id] = Rect2i(q[2], q[1], 5, 5)
						break
				if out.has(r.id):
					break
		if out.has(r.id):
			(mine if roomy else taken).append(out[r.id])
	return out


## A place in the mountain: the gate on the ground, and below it streets, houses and great halls.
func _below(site: Records.Site) -> Array:
	var out := []
	var plan := SitePlan.new(w, site)
	var roles := _roles(site, plan)
	var apart := _quarter(site, plan, roles)
	var gate := Halls.gate_of(site)
	var g := Halls.GATE
	_put(out, site, YARD, "forecourt", gate.x - 8, gate.y + 2, 17, 7)
	_put(out, site, ENTRANCE, "mountain gate", gate.x - g.x / 2, gate.y - g.y / 2, g.x, g.y)
	_put(out, site, ENTRANCE, "stair to the gate", gate.x - 1, gate.y - 1, DOORSTEP, DOORSTEP, -1)
	var h := Halls.new(w, site)
	for r: Array in h.great_rooms(plan):
		_put(out, site, YARD, r[0], h.corner.x + r[1].position.x, h.corner.y + r[1].position.y, r[1].size.x, r[1].size.y, -1)
	var free := h.plots(Vector2i(6, 5))
	var rooms := Records.ordered(plan.rooms.filter(func(r: SitePlan.Room) -> bool: return roles.has(r.id) or r.kind not in KEEP), func(r: SitePlan.Room) -> Array:
		return [int(not roles.has(r.id)), r.id])
	var stood := {}                                         # plot -> its house, for rows of two
	for r: SitePlan.Room in rooms.slice(0, free.size()):
		var plot: Vector2i = free.pop_front()
		stood[plot] = _put(out, site, BUILDING, r.kind, h.corner.x + plot.x, h.corner.y + plot.y, 6, 5, -1)
		_dress(stood[plot], r, roles, apart)
	if w.edition >= ROOMY:
		for plot: Vector2i in stood:
			var run := 0                                        # how many houses stand in an unbroken row to its west
			while stood.has(plot - Vector2i(8 * (run + 1), 0)):
				run += 1
			var at: Vector2i = h.corner + plot
			if run % 2 == 1 and h.cell(at - Vector2i(1, 0)) == Halls.FLOOR and h.cell(at - Vector2i(2, 0)) == Halls.FLOOR:
				stood[plot].box.position.x -= 2                 # every second house stands against its neighbour, the lane grows
	_halls[site.id] = h
	_boxes[site.id] = out.filter(func(st: Structure) -> bool: return st.level < 0 and st.kind != YARD).map(func(st: Structure) -> Rect2i: return st.box)
	if not site.stands():
		h.fall(w, _boxes[site.id])
	_doors(out, h)
	if site.kind == "farm" and site.extent >= 3:
		_fields(out, site, plan.corner)
		if site.subtype == "fungus caverns":                 # in the cave and not under the surface fields
			out = out.filter(func(st: Structure) -> bool: return st.kind != FIELD)
			var crops: Array = site.resources if site.resources else ["cave fungus"]
			for p: Vector2i in free:
				_put(out, site, FIELD, crops[(p.x / 8) % crops.size()], h.corner.x + p.x, h.corner.y + p.y, 6, 5, -1)
				_boxes[site.id].append(out[-1].box)
	return out


static func _dress(st: Structure, r: SitePlan.Room, roles: Dictionary, apart: Dictionary) -> void:
	st.condition = r.condition
	st.room = r.id
	st.role = roles.get(r.id, "")
	st.quarter = apart.has(r.id)


## A gate two columns wide in the middle of each side, between two towers.
func _walls(out: Array, site: Records.Site, ox: int, oy: int, n: int) -> void:
	var c := n / 2
	for far: int in [0, n - 1]:
		var deep := 0 if far == 0 else n - 2
		for p: Array in [[WALL, "curtain wall", 0, far, c - 2, 1], [WALL, "gate tower", c - 2, deep, 2, 2], [GATE, "town gate", c, far, 2, 1],
				[WALL, "gate tower", c + 2, deep, 2, 2], [WALL, "curtain wall", c + 4, far, n - c - 4, 1]]:
			var along: int = p[2]
			var wide: int = p[4]
			var made := [_put(out, site, p[0], p[1], ox + along, oy + p[3], wide, p[5])]
			if p[1] == "curtain wall":                      # the corners belong to the walls in the north and south
				wide -= 1
				if along == 0:
					along = 1
			made.append(_put(out, site, p[0], p[1], ox + p[3], oy + along, p[5], wide))
			for st: Structure in made:
				st.condition = "intact" if site.stands() else "breached"
				if p[1] == "gate tower":
					st.passage = Rect2i(ox + c, oy + far, 2, 1) if st == made[0] else Rect2i(ox + far, oy + c, 1, 2)


func _fields(out: Array, site: Records.Site, home: Vector2i) -> void:
	var table: Dictionary = Tables.of("peoples")
	var rng := w.rng(["fields", site.id])
	var level := -1 if site.subtype == "fungus caverns" else 0
	var kind := POND if site.subtype in table.pond_farms else FIELD
	var crops: Array = ["pasture"] if site.subtype in table.pasture_farms else site.resources if site.resources else ["grain"]
	var k := 0
	for j in range(site.extent):
		for i in range(site.extent):
			var chunk := Vector2i(site.rx + i, site.ry + j)
			if chunk == home:
				continue
			for top: int in [3, S / 2 + 2]:
				var crop: String = "fallow" if kind == FIELD and crops.size() > 1 and rng.random() < 0.15 else crops[k % crops.size()]
				k += 1
				_put(out, site, kind, crop, chunk.x * S + 3, chunk.y * S + top, S - 6, S / 2 - 5, level)


## Room -> what it is set aside for: ordinary rooms nearest to the middle, on the ground where the people build on it.
func _roles(site: Records.Site, plan: SitePlan) -> Dictionary:
	var wanted: Array = ROLES.get(site.rank, []).duplicate() if site.stands() else []
	var c := Vector2.ONE * (plan.size / 2.0)
	var out := {}
	var holy := plan.rooms_of("temple")
	if "temple" in wanted and holy:                         # the people's own temple serves, if they built one
		out[Records.smallest(holy, func(r: SitePlan.Room) -> Array: return [absi(r.level), r.id]).id] = "temple"
		wanted.erase("temple")
	var free := Records.ordered(plan.rooms.filter(func(r: SitePlan.Room) -> bool: return r.kind not in KEEP), func(r: SitePlan.Room) -> Array:
		return [int(r.kind in SPARE), int(r.kind in ["market", "meeting hall"]), absi(r.level), r.apart(c), r.id])
	for i in range(mini(free.size(), wanted.size())):
		out[free[i].id] = wanted[i]
	return out


## Rooms of the quarter of the half peoples: homes and stores side by side at the edge. The one nearest to the middle is its market.
func _quarter(site: Records.Site, plan: SitePlan, roles: Dictionary) -> Dictionary:
	if site.quarter == "" or not site.stands():
		return {}
	var open := plan.rooms.filter(func(r: SitePlan.Room) -> bool: return not roles.has(r.id))
	var free := open.filter(func(r: SitePlan.Room) -> bool: return r.kind in SitePlan.DWELLING.values() or r.kind in ["workshop", "storehouse"])
	if free.is_empty():                                     # a tiny one: whatever is left
		free = open.filter(func(r: SitePlan.Room) -> bool: return r.kind not in KEEP)
	if free.is_empty():
		free = open
	if free.is_empty():
		return {}
	var c := Vector2.ONE * (plan.size / 2.0)
	var people := 0
	for half: String in Tables.of("peoples").halves:
		people += site.residents.get(half, 0)
	var share := float(people) / maxi(1, site.population)
	var n := mini(maxi(1, int(Grid.rint(free.size() / 2.0))), maxi(3, int(Grid.rint(2 * share * plan.rooms.size()))))
	var outer := Records.ordered(free, func(r: SitePlan.Room) -> Array: return [-r.apart(c), r.id]).slice(0, maxi(1, free.size() / 3))
	var first: SitePlan.Room = w.rng(["quarter", site.id]).choice(outer)
	var homes := Records.ordered(free, func(r: SitePlan.Room) -> Array: return [absi(r.level - first.level), r.apart(first.middle()), r.id]).slice(0, n)
	roles[Records.smallest(homes, func(r: SitePlan.Room) -> Array: return [absi(r.level), r.apart(c), r.id]).id] = "shop_quarter"
	var out := {}
	for r: SitePlan.Room in homes:
		out[r.id] = true
	return out


## [room, x, y] of the stairs down to the rooms below the ground: one to every inn, shop and temple down there and one to every
## other room of the first level. Each lies above its room where nothing else stands, or beside it.
func _entrances(plan: SitePlan, roles: Dictionary) -> Array:
	var n := DOORSTEP
	var taken: Array[Rect2i] = []
	for r in plan.rooms:
		if r.level == 0:
			taken.append(Rect2i(r.x, r.y, r.w, r.h))
	var free := func(spots: Array, gap: int) -> Array:
		for q: Array in spots:
			var step := Rect2i(q[-2] - gap, q[-1] - gap, n + 2 * gap, n + 2 * gap)
			if not taken.any(func(t: Rect2i) -> bool: return step.intersects(t)):
				return [q[-2], q[-1]]
		return []
	var out := []
	var below := plan.rooms.filter(func(r: SitePlan.Room) -> bool: return r.level < 0 and (roles.has(r.id) or r.level == -1))
	for r: SitePlan.Room in Records.ordered(below, func(q: SitePlan.Room) -> Array: return [int(not roles.has(q.id)), q.id]):
		var mx := r.x + floori((r.w - n) / 2.0)
		var my := r.y + floori((r.h - n) / 2.0)
		var spots := []
		for x in range(r.x, r.x + r.w - n + 1):
			for y in range(r.y, r.y + r.h - n + 1):
				spots.append([absi(x - mx) + absi(y - my), x, y])
		spots.sort()
		var spot: Array = free.call(spots, 1)
		if spot.is_empty() and roles.has(r.id):
			spot = free.call(spots, 0)
			if spot.is_empty():
				var beside := []
				for d in range(1, SLANT + 1):
					for y: int in [r.y - d, r.y + r.h - n + d]:
						for x in range(r.x, r.x + r.w - n + 1):
							if y >= 0 and y <= plan.size - n:
								beside.append([x, y])
				spot = free.call(beside, 0)
		if spot:
			taken.append(Rect2i(spot[0], spot[1], n, n))
			out.append([r, spot[0], spot[1]])
	return out
