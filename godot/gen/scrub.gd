class_name Scrub
extends RefCounted
## Bushes, brush and tufts of grass that are of no use and make the land look alive. Only in the Godot game.
##
## They stand where nothing else grows, thicker in some spots than in others. What grows where is in ``data/scrub.json``, from ``tools/scrub.py``; an
## entry has the fields of the flora table and ``size``, how many columns its picture is wide. Whoever draws ``Ground.plants`` draws them with the rest.

const MOST := 0.4                       # more than any place can bear
## Share of the columns with something on them, by biome; from 0.4 to 1.6 times as many in different spots.
const COVER := {"forest_broadleaf": 0.17, "forest_conifer": 0.15, "taiga": 0.13, "jungle": 0.24, "grassland": 0.20, "savanna": 0.17, "shrubland": 0.20, "hills": 0.17, "marsh": 0.20,
	"swamp": 0.20, "mangrove": 0.18, "tundra": 0.12, "mountain": 0.13, "badlands": 0.07, "desert_rock": 0.05, "desert_sand": 0.03}
const ON_ROCK := 0.4


## [share of the columns, [[weight, species], ...], sum of the weights] in a tile.
static func of_tile(world: World, tile: int) -> Array:
	var biome: String = Biomes.KEYS[world.f.biome[tile]]
	var warm: float = world.f.temperature[tile]
	var rows := []
	var sum := 0.0
	for s: Dictionary in Tables.of("scrub"):
		if s.habitats.has(biome) and warm >= s.temp[0] and warm <= s.temp[1]:
			rows.append([s.habitats[biome], s])
			sum += s.habitats[biome]
	return [COVER.get(biome, 0.0) if rows else 0.0, rows, sum]


## What stands on a column, or null. ``here``: what ``of_tile`` says, ``thick``: around 1, ``u`` and ``pick``: chances of the column.
static func on(here: Array, thick: float, soil: bool, u: float, pick: float) -> Variant:
	if u >= here[0] * thick * (1.0 if soil else ON_ROCK):
		return null
	pick *= here[2]
	for r: Array in here[1]:
		pick -= r[0]
		if pick < 0:
			return r[1]
	return here[1][-1][1]
