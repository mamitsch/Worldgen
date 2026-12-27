class_name Biomes
extends RefCounted
## Kinds of land, named regions and how densely they are overgrown, see ``worldgen/stages/biomes.py`` and ``vegetation.py``.

enum { OCEAN_ARCTIC, OCEAN_TEMPERATE, OCEAN_TROPICAL, LAKE, GLACIER, TUNDRA, MOUNTAIN, DESERT_SAND, DESERT_ROCK, BADLANDS, GRASSLAND, SAVANNA,
	SHRUBLAND, HILLS, MARSH, SWAMP, MANGROVE, FOREST_CONIFER, FOREST_BROADLEAF, TAIGA, JUNGLE }
const KEYS: Array[String] = ["ocean_arctic", "ocean_temperate", "ocean_tropical", "lake", "glacier", "tundra", "mountain", "desert_sand", "desert_rock", "badlands",
	"grassland", "savanna", "shrubland", "hills", "marsh", "swamp", "mangrove", "forest_conifer", "forest_broadleaf", "taiga", "jungle"]
const CATEGORY: Array[String] = ["ocean", "ocean", "ocean", "lake", "glacier", "tundra", "mountain", "desert", "desert", "desert",
	"grassland", "grassland", "grassland", "hills", "wetland", "wetland", "wetland", "forest", "forest", "forest", "forest"]
const CATEGORIES: Array[String] = ["desert", "forest", "glacier", "grassland", "hills", "lake", "mountain", "ocean", "tundra", "wetland"]
const NOUN := {"ocean": "Sea", "lake": "Waters", "glacier": "Ice", "tundra": "Barrens", "mountain": "Peaks",
	"desert": "Wastes", "grassland": "Plains", "hills": "Hills", "wetland": "Fens", "forest": "Woods"}
const TREES: Array[float] = [0, 0, 0, 0, 0, 2, 6, 0.5, 1, 2, 4, 12, 14, 22, 8, 60, 70, 78, 82, 68, 95]       # share of ground under crowns
const RAIN_AT: Array[float] = [0, 250, 600, 1100, 2500]
const RAIN_IS: Array[float] = [0, 10, 33, 66, 100]


static func run(world: World) -> void:
	var w := world.w
	var h := world.h
	var n := w * h
	var f := world.f
	var moisture := Grid.filled(n, 0.0)
	var biome := PackedInt32Array()
	biome.resize(n)
	for i in range(n):
		moisture[i] = _scaled(f.rainfall[i] * clampf(1.6 ** ((15 - f.temperature[i]) / 10.0), 0.6, 2.6))
		biome[i] = _pick(world, i, moisture[i])
	f.moisture = moisture
	f.biome = biome

	var cats := PackedInt32Array()
	for b in biome:
		cats.append(CATEGORIES.find(CATEGORY[b]))
	var found := Grid.components(cats, h, w, world.wrap)
	f.region = found[0]
	var rng := world.rng(["regions"])
	for tiles: PackedInt32Array in found[1]:
		var cat := CATEGORIES[cats[tiles[0]]]
		var sum := 0
		for i in tiles:
			sum += f.alignment[i]
		var lean := float(sum) / tiles.size() * 1.5
		world.regions.append({"name": "The %s %s" % [Names.make(rng), NOUN[cat]], "kind": cat, "tiles": tiles.size(),
			"alignment": signi(int(Grid.rint(lean)))})
	_plants(world)


static func _scaled(mm: float) -> float:
	for k in range(4):
		if mm < RAIN_AT[k + 1]:
			return (RAIN_IS[k + 1] - RAIN_IS[k]) / (RAIN_AT[k + 1] - RAIN_AT[k]) * (mm - RAIN_AT[k]) + RAIN_IS[k]
	return 100.0


static func _pick(world: World, i: int, rain: float) -> int:
	var f := world.f
	var temp: float = f.temperature[i]
	var tropical: bool = f.temp_winter[i] >= 18
	if f.ocean[i]:
		return OCEAN_ARCTIC if temp <= -2 else OCEAN_TROPICAL if tropical else OCEAN_TEMPERATE
	if f.water[i] == World.WATER_LAKE:
		return LAKE
	var elev: float = f.elevation[i]
	if elev >= 2000.0:
		return GLACIER if f.temp_summer[i] < 0 else MOUNTAIN
	if f.temp_summer[i] < 10:
		return GLACIER if f.temp_summer[i] < 0 else TUNDRA
	var drain: float = f.drainage[i]
	if tropical and rain >= 33 and drain < 50 and elev < 60 and _coastal(world, i):
		return MANGROVE
	if rain < 10:
		return DESERT_SAND if drain < 33 else DESERT_ROCK if drain < 66 else BADLANDS
	var rugged: bool = f.slope[i] >= 130.0 and elev >= 150
	var boreal: bool = temp < 4 or f.temp_winter[i] < -10
	if rain < 33:
		return HILLS if rugged else GRASSLAND if rain < 20 or temp < 16 else SAVANNA
	if rain < 66:
		return HILLS if rugged else MARSH if drain < 33 else TAIGA if boreal else SHRUBLAND
	if drain < 33:
		return SWAMP
	return TAIGA if boreal else JUNGLE if tropical else FOREST_CONIFER if drain < 66 else FOREST_BROADLEAF


static func _coastal(world: World, i: int) -> bool:
	var w := world.w
	var y := i / w
	var ocean: PackedByteArray = world.f.ocean
	return ((y > 0 and ocean[i - w]) or (y < world.h - 1 and ocean[i + w])
		or ocean[y * w + posmod(i % w - 1, w)] or ocean[y * w + (i + 1) % w])


static func _plants(world: World) -> void:
	var n := world.w * world.h
	var f := world.f
	var patch := world.fbm("vegetation", 12, 3)
	var veg := Grid.filled(n, 0.0)
	var trees := Grid.filled(n, 0.0)
	for i in range(n):
		if f.ocean[i] or f.biome[i] == LAKE:
			continue
		var warmth := clampf((f.temperature[i] + 12) / 16.0, 0.0, 1.0)
		var river := 18.0 if f.water[i] == World.WATER_RIVER else 0.0
		var lush := 0.75 + 0.5 * patch[i]
		if f.biome[i] != GLACIER:
			veg[i] = clampf((f.moisture[i] * 1.15 + 6 + river) * warmth * lush, 0, 100)
		trees[i] = minf(clampf(TREES[f.biome[i]] * lush + river * 0.6 * warmth, 0, 100), veg[i] * 1.2)
	f.vegetation = veg
	f.tree_cover = trees
