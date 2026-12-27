class_name Halls
extends RefCounted
## A city below the mountain: a great cave with streets and houses in it, halls cut into the rock around it, a lake, and a stair up to
## the gate in the mountainside. The people of ``hall`` builders live here. Not in the Python game, whose halls nobody can walk through.

enum { ROCK, FLOOR, PAVED, WATER }
const SIDE := {"city": 144, "town": 112, "stronghold": 112, "village": 88}      # columns; smaller places have ...
const SMALL := 68
const ONCE := {"capital": "city", "city": "city", "town": "town", "fortress": "village", "temple": "village", "village": "village"}      # how large a ruin was
const FALLEN := 0.30                    # share of a ruined cave that lies under stones
const DOOR := 7                         # columns between the stair and the south edge
const GATE := Vector2i(7, 5)            # size of the gate in the mountainside

var site: Records.Site
var side: int
var corner: Vector2i                    # column of the world in the north-west
var cells := PackedByteArray()          # in rows
var _rng: PyRandom


## Whether a place lies below the ground, also when nobody lives there any more.
static func has(world: World, s: Records.Site) -> bool:
	return world.edition > 0 and s.style == "hall" and (s.lives() or s.kind == "ruin")


## The column in the middle of the gate, above the stair.
static func gate_of(s: Records.Site) -> Vector2i:
	var n := Settlements.plan_chunks(s)
	return (Vector2i.ONE * ((s.extent - n) / 2) + Vector2i(s.rx, s.ry)) * World.CHUNK + Vector2i(n * World.CHUNK / 2, n * World.CHUNK - 9)


static func frame(s: Records.Site) -> Rect2i:
	var n: int = SIDE.get(s.rank if s.stands() else ONCE.get(s.original_kind, ""), SMALL)
	return Rect2i(gate_of(s) - Vector2i(n / 2, n - DOOR), Vector2i(n, n))


func _init(world: World, of: Records.Site) -> void:
	site = of
	var box := frame(of)
	side = box.size.x
	corner = box.position
	_rng = world.rng(["halls", site.id])
	cells.resize(side * side)
	var c := side / 2
	var mid := middle()
	var seed_ := world.seeded(["halls-edge", site.id])
	for y in range(3, side - 3):                            # the cave, with an edge that nobody has cut
		for x in range(3, side - 3):
			var far := ((x - c) / (side * 0.41)) ** 2 + ((y - mid.y) / (side * 0.33)) ** 2
			if far < 0.75 + 0.6 * Lattice.noise3(x / 11.0, y / 11.0, 0.5, seed_, 1 << 20):
				cells[y * side + x] = FLOOR
	var pool := Vector2(c + side * 0.24 * (1 if _rng.random() < 0.5 else -1), mid.y + side * 0.15)
	for y in range(3, side - 3):
		for x in range(3, side - 3):
			var far := Vector2(x, y * 1.5).distance_to(pool * Vector2(1, 1.5)) / (side * 0.10)
			if cells[y * side + x] == FLOOR and far < 0.7 + 0.6 * Lattice.noise3(x / 6.0, y / 6.0, 3.5, seed_, 1 << 20):
				cells[y * side + x] = WATER
	_cut(Rect2i(c - 1, 8, 3, side - DOOR - 6), PAVED)
	_cut(Rect2i(side / 9, mid.y - 1, side - 2 * (side / 9), 3), PAVED)
	_cut(Rect2i(c - 6, mid.y - 6, 13, 13), PAVED)            # the market place
	_cut(Rect2i(c - 3, side - DOOR - 4, 7, 8), PAVED)


func middle() -> Vector2i:
	return Vector2i(side / 2, int(side * 0.46))


## The great rooms around the cave: [name, box].
func great_rooms(plan: SitePlan) -> Array:
	var c := side / 2
	var mid := middle()
	var out := [[_first(plan, ["throne hall", "keep", "sanctum", "meeting hall", "shaft head"], "great hall"), Rect2i(c - 10, 3, 21, 11)]]
	if side >= 100:
		out.append([_first(plan, ["forge", "smelter"], "smithy"), Rect2i(3, mid.y - 7, 15, 15)])
		out.append([_first(plan, ["barracks", "armory", "library"], "guard hall"), Rect2i(side - 18, mid.y - 7, 15, 15)])
	for r: Array in out:
		_cut(r[1], PAVED)
		for y in range(r[1].position.y + 2, r[1].end.y - 2, 3):      # pillars of the living rock, away from the street
			for x in range(r[1].position.x + 2, r[1].end.x - 2, 4):
				if absi(x - c) > 2 and absi(y - mid.y) > 2:
					cells[y * side + x] = ROCK
	return out


static func _first(plan: SitePlan, kinds: Array, otherwise: String) -> String:
	for k: String in kinds:
		if plan.rooms_of(k):
			return k
	return otherwise


func _cut(box: Rect2i, what: int) -> void:
	for y in range(box.position.y, box.end.y):
		for x in range(box.position.x, box.end.x):
			cells[y * side + x] = what


## Time in a cave that nobody keeps: stones have come down between the streets, and half of the pavement is gone. ``keep``: boxes of the world that
## stay clear. The streets themselves are never shut.
func fall(world: World, keep: Array) -> void:
	var seed_ := world.seeded(["halls-fall", site.id])
	for y in range(3, side - 3):
		for x in range(3, side - 3):
			var k := y * side + x
			var at := corner + Vector2i(x, y)
			if cells[k] == PAVED and Lattice.noise3(x / 4.0, y / 4.0, 1.5, seed_, 1 << 20) > 0.5:
				cells[k] = FLOOR
			elif cells[k] == FLOOR and Lattice.noise3(x / 7.0, y / 7.0, 7.5, seed_, 1 << 20) > 1 - FALLEN * 1.3 and not keep.any(func(b: Rect2i) -> bool: return b.grow(1).has_point(at)):
				cells[k] = ROCK
	var reached := {}
	var mid := middle()
	for b: Rect2i in keep:
		var at := b.get_center() - corner
		if not reached.has(at):
			while at != mid and not reached.has(at):         # the way that whoever moved in has cleared
				if cells[at.y * side + at.x] == ROCK:
					cells[at.y * side + at.x] = FLOOR
				if absi(at.x - mid.x) > absi(at.y - mid.y):
					at.x += signi(mid.x - at.x)
				else:
					at.y += signi(mid.y - at.y)
			reached[b.get_center() - corner] = true


## Places for houses in rows along the streets, those nearest to the market first.
func plots(size: Vector2i) -> Array:
	var mid := middle()
	var rows := []
	for y in range(3 + (mid.y - 3) % (size.y + 3), side - size.y - 3, size.y + 3):
		for x in range(3 + (mid.x - 1) % (size.x + 2), side - size.x - 3, size.x + 2):
			var free := true
			for j in range(-1, size.y + 1):
				for i in range(-1, size.x + 1):
					var here := cells[(y + j) * side + x + i]
					if here != FLOOR and (here != PAVED or (i >= 0 and i < size.x and j >= 0 and j < size.y)):
						free = false
			if free:
				rows.append([(x + size.x / 2 - mid.x) ** 2 + (y + size.y / 2 - mid.y) ** 2, y, x])
	rows.sort()
	return rows.map(func(r: Array) -> Vector2i: return Vector2i(r[2], r[1]))


## What a column of the world is, or -1 outside.
func cell(at: Vector2i) -> int:
	var p := at - corner
	return cells[p.y * side + p.x] if p.x >= 0 and p.y >= 0 and p.x < side and p.y < side else -1
