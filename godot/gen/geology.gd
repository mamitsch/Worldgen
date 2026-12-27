class_name Geology
extends RefCounted
## Provinces of rock and the layers below each tile, see ``worldgen/stages/geology.py``.

static func run(world: World) -> void:
	var w := world.w
	var h := world.h
	var f := world.f
	var rng := world.rng(["geology"])
	var seeds: Array[Vector2i] = []
	for _k in range(maxi(4, w * h / world.province_area)):
		var x := rng.below(w)
		seeds.append(Vector2i(x, rng.below(h)))
	var warp_x := world.fbm("prov_wx", 16, 3)
	var warp_y := world.fbm("prov_wy", 16, 3)
	var province := PackedInt32Array()
	province.resize(w * h)
	for i in range(w * h):
		var x := i % w + (warp_x[i] - 0.5) * 10
		var y := i / w + (warp_y[i] - 0.5) * 10
		var best := INF
		for k in range(seeds.size()):
			var d := Grid.wrap_delta(x - seeds[k].x, w, world.wrap) ** 2 + (y - seeds[k].y) ** 2
			if d < best:
				best = d
				province[i] = k
	f.province = province
	var rocks: Dictionary = Tables.rocks()
	for s in seeds:
		var i := s.y * w + s.x
		var oceanic: bool = not world.plates[f.plate[i]].continental and f.elevation[i] < -200
		var sed: Array
		var meta: Array
		var ext: String
		var intr: String
		if oceanic:
			sed = rng.sample(rocks.sedimentary_oceanic, rng.randint(1, 2))
			ext = "basalt"
			meta = [rng.choice(["slate", "schist"])]
			intr = "gabbro"
		else:
			var pool: Array = rocks.sedimentary_continental.duplicate()
			if f.rainfall[i] < 400:
				pool += ["sandstone", "sandstone", "rock_salt"]
			if f.elevation[i] < 300:
				pool += ["limestone", "dolomite", "shale"]
			sed = []
			for _k in range(rng.randint(2, 3)):
				var pick: String = rng.choice(pool)
				if pick not in sed:
					sed.append(pick)
			meta = rng.sample(rocks.metamorphic.filter(func(r: String) -> bool: return r != "marble"), rng.randint(1, 2))
			if sed.any(func(r: String) -> bool: return r in ["limestone", "dolomite", "chalk"]) and rng.random() < 0.7:
				meta.append("marble")
			ext = rng.weighted(rocks.extrusive, [4, 3, 2, 2, 0.5])
			intr = rng.weighted(rocks.intrusive, [6, 2, 2])
		world.provinces.append({"oceanic": oceanic, "sedimentary": sed, "extrusive": ext, "metamorphic": meta, "intrusive": intr})
	var span := World.Z_SEA - World.Z_MAGMA                 # [id, depth below the sea, height, how open, how wide the passages are]
	world.caverns = [[1, int(span * 0.24), 16, Grid.dec(rng.uniform(0.25, 0.4), 2), 26.0], [2, int(span * 0.50), 18, Grid.dec(rng.uniform(0.3, 0.5), 2), 34.0],
		[3, int(span * 0.76), 20, Grid.dec(rng.uniform(0.35, 0.55), 2), 44.0]]


const SOIL := {"ocean": ["pelagic_ooze", 2], "lake": ["silt", 3], "glacier": ["gravel", 1], "tundra": ["frozen_soil", 2],
	"mountain": ["gravel", 0], "desert": ["sand", 3], "grassland": ["loam", 4], "hills": ["loam", 2], "wetland": ["peat", 5], "forest": ["loam", 4]}


## What lies below a tile: {soil, thick, rocks: names from the top down, upto: share of the depth down to which each reaches}.
static func column(world: World, x: int, y: int) -> Dictionary:
	var f := world.f
	var i := y * world.w + x
	var rng := world.rng(["column", x, y])
	var prov := world.provinces[f.province[i]]
	var biome: int = f.biome[i]
	var volc: float = f.volcanism[i]
	var stress: float = f.stress[i]
	var soil: String = SOIL[Biomes.CATEGORY[biome]][0]
	var thick: int = SOIL[Biomes.CATEGORY[biome]][1]
	if biome in [Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE] and rng.random() < 0.4:
		soil = "clay"
	if biome == Biomes.BADLANDS:
		soil = "clay"
		thick = 1
	if volc > 80 and thick:
		soil = "volcanic_ash"
	if f.water[i] == World.WATER_RIVER:
		soil = rng.choice(["silt", "clay", "sand"])
		thick = maxi(thick, 3)
	thick = maxi(0, thick - int(f.slope[i] / 350))
	var sed := 0.08 if prov.oceanic else 0.32 * (1 - stress) ** 2 + 0.03
	var ext := 0.06 + 0.14 * (volc - 55) / 45 if volc > 55 else 0.0
	var meta := 0.08 + 0.34 * stress
	var intr := maxf(0.2, 1.0 - sed - ext - meta)
	var total := sed + ext + meta + intr
	var rocks: Array[String] = []
	var upto := PackedFloat64Array()
	var share := PackedFloat64Array()                       # of the whole depth, for each rock
	var sum := 0.0
	if ext:
		rocks.append(prov.extrusive)
		share.append(ext / total)
		sum += ext / total
		upto.append(sum)
	for r: String in prov.sedimentary:
		rocks.append(r)
		share.append(sed / total / prov.sedimentary.size())
		sum += share[-1]
		upto.append(sum)
	for r: String in prov.metamorphic:
		rocks.append(r)
		share.append(meta / total / prov.metamorphic.size())
		sum += share[-1]
		upto.append(sum)
	rocks.append(prov.intrusive)
	share.append(intr / total)
	upto.append(sum + intr / total)
	return {"soil": soil, "thick": thick, "rocks": rocks, "upto": upto, "share": share}
