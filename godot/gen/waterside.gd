class_name Waterside
extends RefCounted
## What grows on still water, in shallows and on banks: lilies, reeds, cress and others. Only in the Godot game.
##
## The table is ``data/water_plants.json``, from ``tools/water_plants.py``; an entry has the fields of the flora table, ``size`` as in ``Scrub``, and
## where it grows: ``where`` is "float", "stand" (in the water by the shore) or "bank", ``waters`` are words of ``Ground.WATERS``. Plants grow in stands:
## most of a patch is of one kind, and between the stands the water stays open. Nothing grows in the sea, on ice or in fords. What can be eaten or
## gathered stands where a hand from the shore or from the shallows reaches it.

const FAR := 9.0                        # columns from the shore beyond which the water is open
const BANK := 2.5                       # columns from the water that are its bank
const RIM := 3.0                        # columns from the shore in which reeds stand
const COVER := {"float": 0.30, "stand": 0.34, "bank": 0.24}
const IN_CREEK := 0.14                  # creeks are narrow, and shall be seen
const PATCH := 9                        # columns across a stand
const RAGGED := 6                       # ... and how far its plants stray
const PURE := 0.75                      # share of the plants of a stand that are of its kind
enum { COVERED, KIND, STRAY_X, STRAY_Y, OWN }      # chances of a column or a patch


static func _chance(gx: int, gy: int, what: int, seed_value: int) -> float:
	return Lattice.point(gx, gy, 10 + what, seed_value)


## The stand a column belongs to.
static func _patch(gx: int, gy: int, seed_value: int) -> Vector2i:
	return Vector2i(floori((gx + (_chance(gx, gy, STRAY_X, seed_value) - 0.5) * RAGGED) / PATCH), floori((gy + (_chance(gx, gy, STRAY_Y, seed_value) - 0.5) * RAGGED) / PATCH))


## How thick a stand is, against the others.
static func _thick(patch: Vector2i, seed_value: int) -> float:
	return 0.1 + 1.6 * _chance(patch.x, patch.y, COVERED, seed_value + 1)


## Whether anything can grow on a column, before one works out how far the shore is.
static func may(gx: int, gy: int, seed_value: int) -> bool:
	var u := _chance(gx, gy, COVERED, seed_value) / COVER.stand      # the thickest of all
	return u < 1.7 and u < _thick(_patch(gx, gy, seed_value), seed_value)


## What grows on a column, or null. ``edge``: columns to the shore, below 0 in the water. ``water``: a word of ``Ground.WATERS``, ``warm``: the
## temperature, ``known``: a dictionary that keeps what was worked out for ``tile``.
static func on(gx: int, gy: int, edge: float, water: String, tile: int, warm: float, known: Dictionary, seed_value: int) -> Variant:
	var where := "bank"
	var u := _chance(gx, gy, COVERED, seed_value)
	if edge <= 0:
		if edge < -FAR or water == "river" and edge < -FAR / 2:
			return null
		where = "stand" if water == "creek" or edge > -RIM * (0.5 + _chance(gx, gy, STRAY_X, seed_value)) else "float"
	elif edge > BANK:
		return null
	var patch := _patch(gx, gy, seed_value)
	var cover: float = IN_CREEK if water == "creek" and edge <= 0 else COVER[where]
	if where == "float":
		cover *= 1.0 + edge / (FAR * 1.4)
	if u >= cover * _thick(patch, seed_value):
		return null
	var rows := _kinds(where, water, tile, warm, known)
	var own := _chance(gx, gy, OWN, seed_value)
	var found: Variant = _drawn(rows, _chance(patch.x, patch.y, KIND, seed_value + 1) if own < PURE else (own - PURE) / (1.0 - PURE))
	if found != null and Gather.use(found) and edge < -1.5 and water != "creek":
		found = _drawn(rows.filter(func(r: Array) -> bool: return Gather.use(r[1]) == ""), own)
	return found


## [[weight, species], ...] of what grows in such a place.
static func _kinds(where: String, water: String, tile: int, warm: float, known: Dictionary) -> Array:
	var key := [tile, where, water]
	if not known.has(key):
		known[key] = Tables.of("water_plants").filter(func(s: Dictionary) -> bool: return s.where == where and s.waters.has(water) and warm >= s.temp[0] and warm <= s.temp[1]).map(
			func(s: Dictionary) -> Array: return [float(s.weight), s])
	return known[key]


static func _drawn(rows: Array, u: float) -> Variant:
	var sum := 0.0
	for r: Array in rows:
		sum += r[0]
	u *= sum
	for r: Array in rows:
		u -= r[0]
		if u < 0:
			return r[1]
	return null
