class_name World
extends RefCounted
## A generated world: its settings and the maps the stages leave behind. See ``worldgen/config.py`` and ``model.py``.

const SIZES := {"pocket": 17, "smaller": 33, "small": 65, "medium": 129, "large": 257}
const CHUNK := 48                   # voxel columns per side of a chunk
const TILE := 16 * CHUNK            # ... of a world tile
const Z_SEA := 160
const Z_TOP := 352
const Z_MAGMA := 12
const METERS_PER_Z := 40.0
const CELL := 4 * CHUNK             # side of a start area
enum { WATER_NONE, WATER_OCEAN, WATER_LAKE, WATER_RIVER }

var seed_value := 1
var w := 129
var h := 129
var wrap := true
var n_plates := 18
var n_hotspots := 4
var n_ley_nodes := 9
var river_threshold := 12.0
var continental_fraction := 0.40
var ocean_fraction := 0.64
var max_height := 6000.0
var max_depth := 4000.0
var lake_min_depth := 10.0
var province_area := 140

var f := {}                         # name -> packed map in rows
var plates: Array[Dictionary] = []
var hotspots: Array[Vector2i] = []
var volcanoes: Array[Dictionary] = []
var lakes: Array[Dictionary] = []
var rivers: Array[Dictionary] = []
var segments := {}                  # tile index -> river segments [x0, y0, x1, y1, discharge, level, level]
var caverns: Array = []                 # see ``Geology.run``
var ley_nodes: Array[Dictionary] = []
var ley_lines: Array[Array] = []
var regions: Array[Dictionary] = []
var provinces: Array[Dictionary] = []
var n_civilizations := 8
var n_precursor_sites := 10

var sites: Array[Records.Site] = []
var civilizations: Array[Records.Realm] = []
var figures: Array[Records.Figure] = []
var dynasties: Array[Records.Dynasty] = []
var deities: Array[Records.Deity] = []
var religions: Array[Records.Religion] = []
var artifacts: Array[Records.Artifact] = []
var books: Array[Records.Book] = []
var trade_routes: Array[Records.Route] = []
var wars: Array[Records.War] = []
var events: Array[Records.Event] = []
var layout: Layout                  # what stands on the ground; there once the land is settled
var brooks: Brooks                  # creeks and ponds; none in worlds from before edition 4
var cliffs: Cliffs                  # none in worlds from before edition 6
var bridges: Bridges                # over the rivers; none in edition 0
var hearts: Array[Vector3i] = []     # x, y and tier of every peak of danger
var starts: Array[Vector2i] = []     # tiles a new party can begin in, the best first
var timings := {}
var _languages := {}
var _veins: Veins = null
var _caves: Caves = null
var trial: TestWorld = null            # the world for trying things out, see there; null in all others
var heavens: Heavens                # its moons and the tint of its sky


## The natural caves; there once the land is settled.
func caves() -> Caves:
	if _caves == null:
		_caves = Caves.new(self)
	return _caves


## 0: peoples and places as in the Python game. 1: the same places, but houses for shops and cities below the mountains (journeys from
## before December 2026). 2: peoples also settle where they belong, see ``History.HOMES``.
## 3: houses stand in rows with lanes between them, see ``Layout.ROOMY``. 4: creeks, ponds, small lakes and fords, see ``Brooks``.
## 5: every stretch of river has its ford on land, and landmasses with an inn but no city are joined by an array stone, see ``Danger.gateways``.
## 6: cliffs and steep mountains, see ``Cliffs``.
const EDITION := 6
var edition := 0


func _init(world_seed: int, side: int, edition_: int = 0) -> void:
	edition = edition_
	seed_value = world_seed
	heavens = Heavens.new(world_seed)
	w = side
	h = side
	var k := side / 129.0
	n_plates = maxi(4, int(Grid.rint(18 * k ** 0.75)))
	n_hotspots = maxi(1, int(Grid.rint(4 * k)))
	n_ley_nodes = maxi(3, int(Grid.rint(9 * k ** 0.75)))
	n_civilizations = maxi(2, int(Grid.rint(8 * k ** 0.75)))
	n_precursor_sites = maxi(2, int(Grid.rint(10 * k ** 0.75)))
	river_threshold = Grid.dec(12.0 * minf(1.0, maxf(0.3, k ** 0.5)), 1)


## What lies in the ground; the rocks have to be there.
func veins() -> Veins:
	if _veins == null:
		_veins = Veins.new(self)
	return _veins


func voxels() -> int:
	return w * TILE


func seeded(keys: Array) -> int:
	return Lattice.mix([seed_value] + keys)


func rng(keys: Array) -> PyRandom:
	return Lattice.rng([seed_value] + keys)


func fbm(key: String, cells: float, octaves: int) -> PackedFloat64Array:
	return Grid.fbm(h, w, seeded([key]), cells, octaves, wrap)


## What happens to a world, in this order, and the words for it.
static var STAGES := [["The plates drift", Tectonics.run], ["Rain carves the valleys", Hydrology.erode], ["Fire mountains rise", Tectonics.place_volcanoes],
	["The winds find their way", Climate.run], ["Rivers run to the sea", Hydrology.run], ["Forests spread", Biomes.run], ["Stone settles in layers", Geology.run],
	["Peoples rise and fall", History.run], ["Fields are ploughed", Settlements.run],
	["The wilds grow dangerous", Danger.run], ["Garrisons hold the edge", Strongholds.run],
	["Creeks wind through the land", Brooks.run], ["Bridges span the rivers", Bridges.run],
	["Cliffs break from the hills", Cliffs.run]]


## The stages of this very world.
func stages() -> Array:
	if trial == null:
		return STAGES
	var out := STAGES.duplicate()
	out.insert(STAGES.find_custom(func(s: Array) -> bool: return s[1] == Strongholds.run) + 1, ["All that is worth seeing moves together", TestWorld.gather])
	return out + [["Signs are put up", TestWorld.survey]]


func generate() -> void:
	for stage: Array in stages():
		do_stage(stage)


func do_stage(stage: Array) -> void:
	var t := Time.get_ticks_usec()
	stage[1].call(self)
	timings[stage[0]] = (Time.get_ticks_usec() - t) / 1000


## The tongue of a people; the same object every time, since it learns its words one by one.
func language(race: String) -> Language:
	if not _languages.has(race):
		_languages[race] = Language.new(seed_value, race)
	return _languages[race]


func region_name(tile: int) -> String:
	return regions[f.region[tile]].name


## Where a journey begins: the best starting place, or in a world without one the first capital, or else a town or a fortress, in a mild land. In an empty world it is a mild, dry place.
func start_tile() -> Vector2i:
	if starts:
		return starts[0]
	var best := []
	for s in sites:
		var order := ["capital", "town", "fortress"].find(s.kind)
		var tile := s.y * w + s.x
		if order >= 0 and s.stands() and not f.ocean[tile]:
			var row := [int(f.biome[tile] in [Biomes.MOUNTAIN, Biomes.GLACIER, Biomes.TUNDRA]), order, s.id]
			if best.is_empty() or row < best:
				best = row
	if best:
		return Vector2i(sites[best[2]].x, sites[best[2]].y)
	var least := 1e9
	var at := 0
	for i in range(w * h):
		var score: float = 1e9 if f.ocean[i] or f.water[i] else absf(f.temperature[i] - 14.0) + f.elevation[i] / 400.0
		if score < least:
			least = score
			at = i
	return Vector2i(at % w, at / w)
