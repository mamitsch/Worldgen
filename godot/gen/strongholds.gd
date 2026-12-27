class_name Strongholds
extends RefCounted
## The last walls before the worst land: a garrison near every great heart of danger. See ``worldgen/stages/strongholds.py``.

const HEART := 5                        # hearts of this tier or more get a stronghold
const LOWEST := 4                       # tier of the land it may stand in, at least ...
const BELOW := 2                        # ... and if possible this much below its heart
const NEAR := 3.0                       # tiles from its heart at most
const SHARE := 3.5                      # a heart with a stronghold within this distance needs none of its own


static func run(world: World) -> void:
	_run(world)
	world.layout = Layout.new(world)


static func _run(world: World) -> void:
	var realms := world.sites.filter(func(s: Records.Site) -> bool: return s.lives() and s.rank in ["city", "town"])
	if realms.is_empty():
		realms = world.sites.filter(func(s: Records.Site) -> bool: return s.lives() and s.rank != "")
	if realms.is_empty() or world.hearts.is_empty():
		return
	var rng := world.rng(["strongholds"])
	var land := Danger.new(world)
	var zones: PackedInt32Array = world.f.danger
	var free := land.reach.duplicate()
	for i in range(free.size()):
		free[i] = int(free[i] and land.dry[i] and zones[i] >= LOWEST)
	for s in world.sites:
		free[s.y * world.w + s.x] = 0
	var built: Array[Records.Site] = []
	for h: Vector3i in Records.ordered(world.hearts, func(v: Vector3i) -> Array: return [-v.z, v.y, v.x]):
		if h.z < HEART or built.any(func(s: Records.Site) -> bool: return land.apart(Vector2i(h.x, h.y), Vector2i(s.x, s.y)) <= SHARE):
			continue
		var best := -1
		var least := INF
		for t: Array in land.around(h.x, h.y):              # near the heart, but on the milder side of it
			if free[t[0]] and t[1] <= NEAR:
				var cost: float = t[1] + 0.8 * maxi(0, zones[t[0]] - maxi(LOWEST, h.z - BELOW)) + 3.0 * int(world.f.biome[t[0]] == Biomes.GLACIER)
				if cost < least:
					least = cost
					best = t[0]
		if best < 0:
			continue                                        # a heart on a rock in the sea, or among villages
		var at := Vector2i(best % world.w, best / world.w)
		built.append(_build(world, rng, at, Records.smallest(realms, func(s: Records.Site) -> Array: return [land.apart(at, Vector2i(s.x, s.y)), s.id])))
		free[best] = 0


## The garrison of the nearest realm.
static func _build(world: World, rng: PyRandom, at: Vector2i, home: Records.Site) -> Records.Site:
	var civ := world.civilizations[home.civ]
	var s := Records.Site.new()
	var people := rng.randint(500, 1100)
	s.founded = maxi(maxi(home.founded, civ.founded), History.YEARS - rng.randint(5, 80))
	var name := world.language(civ.race).place(rng, Biomes.CATEGORY[world.f.biome[at.y * world.w + at.x]], "fortress")
	s.id = world.sites.size()
	s.name = name[0]
	s.meaning = name[1]
	s.kind = "stronghold"
	s.rank = "stronghold"
	s.original_kind = "fortress"
	s.x = at.x
	s.y = at.y
	s.civ = civ.id
	s.race = civ.race
	s.style = Tables.of("peoples").cultures[civ.race].architecture
	if s.style in ["grove", "tower"]:                       # out here even the elves wall themselves in
		s.style = "walled"
	s.notes = "holds the land for " + civ.name
	s.population = people
	s.peak_population = people
	s.residents = {civ.race: people}
	s.defenses = 3
	s.religion = home.religion
	s.owners = [[s.founded, civ.id]]
	Settlements.new(world).ground(s, Settlements.plan_chunks(s))
	world.sites.append(s)
	civ.sites.append(s.id)
	if home.religion != Records.NOBODY:
		world.religions[home.religion].sites += 1
	civ.population += people
	civ.peak_population = maxi(civ.peak_population, civ.population)
	return s
