class_name Atlas
extends RefCounted
## What the party knows of the world: the fog of war. Only the Godot game has it.
##
## Of the planet it keeps how well each tile is known, the places that were found, and rings drawn around what somebody has told of. Of the land
## it keeps which columns were ever in sight, in cells of ``CELL`` columns. All else is blank paper.

enum {BLANK, SKETCH, CHART, SEEN}        # nothing; the lie of the land; land, roads and settlements; the party was there
const CELL := 3                          # columns per side of a cell of the land
const N := World.CHUNK / CELL            # cells per side of a chunk
const SIGHT := 15                        # columns the party sees by day ...
const SIGHTS := {Biomes.JUNGLE: 10, Biomes.MANGROVE: 11, Biomes.SWAMP: 11, Biomes.FOREST_CONIFER: 12, Biomes.FOREST_BROADLEAF: 12, Biomes.TAIGA: 13,
	Biomes.HILLS: 17, Biomes.MOUNTAIN: 18, Biomes.GRASSLAND: 17, Biomes.TUNDRA: 17, Biomes.DESERT_SAND: 18, Biomes.DESERT_ROCK: 18}      # ... and in these lands
enum {CREATURE, PLANT, ORE, PLACE}       # what a note is about
const NOTES := 90                        # the oldest fall off the map
const OWN := 0.4                         # tiles around a place where the party has seen or gathered something
const JOIN := 0.9                        # notes of the same thing with rims that come so close are one ...
const WIDEST := 1.2                      # ... as long as it does not grow beyond this
const ROUGH := 1.5                       # tiles from the middle to the rim of a ring that says where a quest leads
const OFF := 0.7                         # ... and how far its middle may lie from the truth

var w: World
var tiles := PackedByteArray()
var places := {}                         # ids of the sites that were found
var ways := {}                           # id of a quest -> tiles of the way that somebody has drawn for it
var notes: Array = []                    # [middle, rim, words, kind] in tiles: rings around what somebody has seen, or a point with a rim of 0
var bought := {}                         # keys of the maps the party has paid for, see ``Charts``
var version := 0                         # goes up with every change of the land
var _land := {}                          # chunk of the map -> picture of its cells, white where they are known


func _init(world: World) -> void:
	w = world
	tiles.resize(w.w * w.h)


# ----------------------------------------------------------- the land ----
static func sight(biome: int) -> int:
	return SIGHTS.get(biome, SIGHT)


## Columns around a place come into sight, on whatever lap around the planet it is.
func see(at: Vector2i, far: float) -> void:
	var from := Vector2i(((Vector2(at) - Vector2(far, far)) / CELL).floor())
	var to := Vector2i(((Vector2(at) + Vector2(far, far)) / CELL).floor())
	for y in range(from.y, to.y + 1):
		for x in range(from.x, to.x + 1):
			if ((Vector2(x, y) + Vector2(0.5, 0.5)) * CELL - Vector2(at)).length_squared() <= far * far:
				_open(x, y)


## All of a box of columns is known.
func uncover(box: Rect2i) -> void:
	for y in range(floori(float(box.position.y) / CELL), floori(float(box.end.y - 1) / CELL) + 1):
		for x in range(floori(float(box.position.x) / CELL), floori(float(box.end.x - 1) / CELL) + 1):
			_open(x, y)


func _open(x: int, y: int) -> void:
	if y < 0 or y >= w.h * World.TILE / CELL:
		return
	x = posmod(x, w.voxels() / CELL)
	var c := Vector2i(x / N, y / N)
	if not _land.has(c):
		_land[c] = Image.create(N, N, false, Image.FORMAT_L8)
	if _land[c].get_pixel(x % N, y % N).r < 0.5:
		_land[c].set_pixel(x % N, y % N, Color.WHITE)
		version += 1


## Was this column ever in sight?
func knows(at: Vector2i) -> bool:
	var x := posmod(at.x, w.voxels())
	var part: Image = _land.get(Vector2i(x, at.y) / World.CHUNK) if at.y >= 0 else null
	return part != null and part.get_pixel(x % World.CHUNK / CELL, at.y % World.CHUNK / CELL).r > 0.5


## The cells of some chunks as one picture. ``chunks`` may reach over the edge of the map.
func picture(chunks: Rect2i) -> Image:
	var out := Image.create(chunks.size.x * N, chunks.size.y * N, false, Image.FORMAT_L8)
	for y in range(chunks.size.y):
		for x in range(chunks.size.x):
			var part: Image = _land.get(Vector2i(posmod(chunks.position.x + x, w.w * 16), chunks.position.y + y))
			if part:
				out.blit_rect(part, Rect2i(0, 0, N, N), Vector2i(x, y) * N)
	return out


# --------------------------------------------------------- the planet ----
func level(t: Vector2i) -> int:
	return tiles[t.y * w.w + posmod(t.x, w.w)] if t.y >= 0 and t.y < w.h else BLANK


## A tile is known at least so well. True if that is news.
func raise(t: Vector2i, to: int) -> bool:
	if t.y < 0 or t.y >= w.h or level(t) >= to:
		return false
	tiles[t.y * w.w + posmod(t.x, w.w)] = to
	return true


## Tiles whose middle lies within so many tiles of a place on the map, which counts in tiles too.
func around(middle: Vector2, far: float) -> Array[Vector2i]:
	var out: Array[Vector2i] = []
	for y in range(maxi(0, floori(middle.y - far)), mini(w.h - 1, ceili(middle.y + far)) + 1):
		for x in range(floori(middle.x - far), ceili(middle.x + far) + 1):
			if (Vector2(x, y) + Vector2(0.5, 0.5)).distance_to(middle) <= far:
				out.append(Vector2i(posmod(x, w.w), y))
	return out


## The party comes through a tile and looks at the horizon. ``mapping``: what its best mapper can do, see ``SkillList.step``. True the first time.
func visit(t: Vector2i, mapping: int = 0) -> bool:
	if not raise(t, SEEN):
		return false
	var middle := Vector2(t) + Vector2(0.5, 0.5)
	for near in around(middle, 2.3 if mapping >= 3 else 1.5):
		raise(near, CHART if mapping >= 2 and (Vector2(near) + Vector2(0.5, 0.5)).distance_to(middle) < 1.5 or mapping >= 4 else SKETCH)
	return true


## Is this place on the map of the party? Settlements are where the land is charted, all else has to be found.
func shows(site: Records.Site) -> bool:
	return places.has(site.id) or (level(Vector2i(site.x, site.y)) >= CHART and site.stands() and site.kind not in ["lair", "precursor_vault"])


## What the party can plan a way over.
func known() -> PackedByteArray:
	return tiles


# -------------------------------------------------------------- notes ----
## Writes on the map what was seen somewhere. What was seen close by before becomes one ring with it. True if that is new on the map.
func note(at: Vector2, rim: float, words: String, kind: int) -> bool:
	at.x = fposmod(at.x, w.w)
	for n: Array in notes:
		if n[2] != words or n[3] != kind:
			continue
		var d := Vector2(Grid.wrap_delta(at.x - n[0].x, w.w, w.wrap), at.y - n[0].y)
		var both: float = (d.length() + rim + n[1]) / 2         # half of the ring around both rings
		if d.length() + rim <= n[1] + 0.01 or (d.length() < n[1] and both > WIDEST):
			return false
		if rim > 0 and n[1] > 0 and d.length() <= rim + n[1] + JOIN and both <= WIDEST:
			if both > rim:
				n[0] += d.normalized() * (both - n[1])
			else:                                               # the new one holds the old one
				n[0] = at
			n[0].x = fposmod(n[0].x, w.w)
			n[1] = maxf(both, rim)
			return false
	notes.append([at, rim, words, kind])
	if notes.size() > NOTES:
		notes.pop_front()
	return true


## What is noted about a tile: ["badgers seen", ...].
func noted(t: Vector2i) -> Array:
	var middle := Vector2(t) + Vector2(0.5, 0.5)
	var out := []
	for n: Array in notes:
		var d := Vector2(Grid.wrap_delta(middle.x - n[0].x, w.w, w.wrap), middle.y - n[0].y)
		if (d.length() < maxf(n[1], 0.5) if n[1] else Vector2i(n[0]) == t) and n[2] not in out:
			out.append(n[2])
	return out


# ------------------------------------------------------------- quests ----
## [middle, rim] of the ring that says roughly where a quest leads, in tiles.
static func ring(q: QuestBook.Quest) -> Array:
	var turn := q.id * 2.399
	return [Vector2(q.tile) + Vector2(0.5, 0.5) + Vector2.from_angle(turn) * OFF * (0.4 + 0.6 * absf(sin(q.id * 1.7))), ROUGH]


## Whoever gives a quest shows on the map where it leads: the way of a letter, or roughly the land of all else.
func hint(q: QuestBook.Quest, level_: float) -> void:
	if q.kind == "letter":
		var road := lead(w.sites[q.giver], w.sites[q.payer], level_)
		if road:
			ways[q.id] = road
		return
	var r := ring(q)
	for t in around(r[0], r[1]):
		raise(t, SKETCH)


## Somebody has told the party the way from one settlement to another: it knows the land along it. Returns the tiles of the way.
func lead(from: Records.Site, to: Records.Site, level_: float) -> Array:
	var road := Roads.plan(w, Vector2i(from.x, from.y), Vector2i(to.x, to.y), level_)
	var path: Array = road.path if road else []
	for t: Vector2i in path:
		raise(t, CHART)
	places[to.id] = true
	raise(Vector2i(to.x, to.y), CHART)
	return path


## The exact place is no secret any more.
func pinned(q: QuestBook.Quest) -> bool:
	return q.kind in ["letter", "defend"] or level(q.tile) == SEEN or (q.dungeon >= 0 and places.has(q.dungeon))


# --------------------------------------------------------------- save ----
func to_dict() -> Dictionary:
	var land := {}
	for c: Vector2i in _land:
		var bits := PackedByteArray()
		bits.resize(N * N / 8)
		var data: PackedByteArray = _land[c].get_data()
		for i in range(N * N):
			if data[i]:
				bits[i / 8] |= 1 << (i % 8)
		land["%d,%d" % [c.x, c.y]] = Marshalls.raw_to_base64(bits)
	var drawn := {}
	for id: int in ways:
		drawn[id] = ways[id].map(func(t: Vector2i) -> Array: return [t.x, t.y])
	return {"tiles": Marshalls.raw_to_base64(tiles.compress(FileAccess.COMPRESSION_DEFLATE)), "places": places.keys(), "ways": drawn, "land": land, "bought": bought.keys(),
		"notes": notes.map(func(n: Array) -> Array: return [snappedf(n[0].x, 0.01), snappedf(n[0].y, 0.01), snappedf(n[1], 0.01), n[2], n[3]])}


func load_from(d: Dictionary) -> void:
	var kept := Marshalls.base64_to_raw(d.get("tiles", "")).decompress(tiles.size(), FileAccess.COMPRESSION_DEFLATE) if d.get("tiles") else PackedByteArray()
	if kept.size() == tiles.size():
		tiles = kept
	for id: Variant in d.get("places", []):
		places[int(id)] = true
	for key: String in d.get("bought", []):
		bought[key] = true
	for n: Array in d.get("notes", []):
		notes.append([Vector2(n[0], n[1]), float(n[2]), n[3], int(n[4])])
	for id: String in d.get("ways", {}):
		ways[int(id)] = d.ways[id].map(func(t: Array) -> Vector2i: return Vector2i(int(t[0]), int(t[1])))
	for key: String in d.get("land", {}):
		var bits := Marshalls.base64_to_raw(d.land[key])
		var data := PackedByteArray()
		data.resize(N * N)
		for i in range(mini(N * N, bits.size() * 8)):
			data[i] = 255 if bits[i / 8] >> (i % 8) & 1 else 0
		_land[Vector2i(int(key.get_slice(",", 0)), int(key.get_slice(",", 1)))] = Image.create_from_data(N, N, false, Image.FORMAT_L8, data)
	version += 1
