class_name Dungeons
extends RefCounted
## Which places of a world have a dungeon, where its stair lies, what kind it is and how deep. See ``worldgen/dungeon/gen.py``,
## ``themes.py`` and ``trials.py``.

const CATACOMBS := ["city", "town", "village"]      # living places with floors under them
const SEARCH := 90                      # columns around the middle of a place in which the stair may lie
const REACH := 2                        # columns from which one can go down
const MIN_HOMES := 3
const MAP := 129 * 129

var w: World
var _ground: Callable                   # chunk -> Ground
var sites: Array = []                   # those with a dungeon
var _middle := {}                       # site -> column in its middle
var _stairs := {}                       # site -> Vector3i: the column of its stair, and 1 below the ground
var _trials := {}


func _init(world: World, ground: Callable) -> void:
	w = world
	_ground = ground
	sites = w.sites.filter(has)
	for s: Records.Site in sites:
		_middle[s.id] = _centre(s)


## Ruins, vaults and the lairs of danger zones have one; cities, towns and villages have catacombs.
static func has(s: Records.Site) -> bool:
	return not s.stands() or s.kind in ["ruin", "precursor_vault", "lair"] or s.rank in CATACOMBS


static func _living(s: Records.Site) -> bool:
	return s.stands() and s.kind not in ["precursor_vault", "lair"]


func _centre(s: Records.Site) -> Vector2i:
	if w.trial and w.trial.stairs.has(s.id):
		return w.trial.stairs[s.id]
	if s.kind == "lair":
		return Vector2i(s.x, s.y) * World.TILE + Vector2i.ONE * (World.TILE / 2)
	var n := Settlements.plan_chunks(s)
	return (Vector2i.ONE * ((s.extent - n) / 2) + Vector2i(s.rx, s.ry)) * World.CHUNK + Vector2i.ONE * (n * World.CHUNK / 2)


func _dry(at: Vector2i) -> bool:
	if at.y < 0 or at.y >= w.h * World.TILE:
		return false
	if w.cliffs and w.cliffs.rough(at):                      # one has to get there on foot
		return false
	var x := posmod(at.x, w.voxels())
	var g: Ground = _ground.call(Vector2i(x, at.y) / World.CHUNK)
	return not g.wet[at.y % World.CHUNK * World.CHUNK + x % World.CHUNK]


## The column of the stair down, beside the buildings and on dry land; z is 1 for a stair inside a city below a mountain.
func entrance_of(s: Records.Site) -> Vector3i:
	if not _stairs.has(s.id):
		var c: Vector2i = _middle[s.id]
		if s.kind != "lair" and Halls.has(w, s):              # at a corner of the market
			var h := w.layout.halls_of(s)
			var spot := h.corner + h.middle() + Vector2i(4, 4)
			_stairs[s.id] = Vector3i(posmod(spot.x, w.voxels()), spot.y, 1)
			return _stairs[s.id]
		var blocks := [] if s.kind == "lair" else w.layout.of(s).filter(func(st: Layout.Structure) -> bool: return st.level == 0 and st.kind != Layout.YARD)
		var found := c
		for r in range(0, SEARCH, 3):
			var hit := false
			for d: Vector2i in [Vector2i.ZERO] if r == 0 else [Vector2i(r, 0), Vector2i(0, r), Vector2i(-r, 0), Vector2i(0, -r), Vector2i(r, r), Vector2i(-r, r), Vector2i(-r, -r), Vector2i(r, -r)]:
				var view := Rect2i(c + d - Vector2i.ONE, Vector2i(6, 6))      # no house stands on it, nor before it where it would cover the stair
				if w.edition >= Layout.ROOMY and blocks.any(func(b: Layout.Structure) -> bool: return Layout.solid(b) and b.box.intersects(view)):
					continue
				if not blocks.any(func(b: Layout.Structure) -> bool: return b.box.has_point(c + d)) and _dry(c + d):
					found = c + d
					hit = true
					break
			if hit:
				break
		_stairs[s.id] = Vector3i(posmod(found.x, w.voxels()), found.y, 0)
	return _stairs[s.id]


## Columns between two places, the short way around the planet.
func gap(a: Vector2i, b: Vector2i) -> int:
	var dx := posmod(a.x - b.x, w.voxels())
	return maxi(mini(dx, w.voxels() - dx), absi(a.y - b.y))


## The places whose stair may lie within some columns of another column.
func around(at: Vector2i, reach: int) -> Array:
	return sites.filter(func(s: Records.Site) -> bool: return gap(_middle[s.id], at) <= reach + (Halls.SIDE.city if s.lives() or (s.kind != "lair" and Halls.has(w, s)) else SEARCH))


## The place whose stair lies within reach of a column, or null.
func at(from: Vector2i, below: int = 0, reach: int = REACH) -> Records.Site:
	for s: Records.Site in around(from, reach):
		var e := entrance_of(s)
		if e.z == below and gap(Vector2i(e.x, e.y), from) <= reach:
			return s
	return null


## The place with the nearest stair, or null.
func nearest(from: Vector2i) -> Records.Site:
	var near := Records.ordered(sites, func(s: Records.Site) -> int: return gap(_middle[s.id], from)).slice(0, 3)
	return Records.smallest(near, func(s: Records.Site) -> int:
		var e := entrance_of(s)
		return gap(Vector2i(e.x, e.y), from))


# ------------------------------------------------------- what lies below ----
func zone_level(s: Records.Site) -> int:
	if w.trial and w.trial.dungeons.has(s.id):
		return w.trial.dungeons[s.id][1]
	return maxi(1, Rules.rounded(w.f.wild_level[s.y * w.w + s.x]))


## A multiple of three, and at most three floors for each tier of danger. The heart of a danger zone has them all.
func floors(s: Records.Site) -> int:
	if w.trial and w.trial.dungeons.has(s.id):
		return w.trial.dungeons[s.id][2]
	var tier: int = w.f.danger[s.y * w.w + s.x]
	if w.hearts.any(func(h: Variant) -> bool: return h[0] == s.x and h[1] == s.y):
		return Danger.FLOORS_PER_TIER * tier
	var rng := Lattice.rng([w.seeded(["dungeon-depth", s.id])])
	if _living(s):
		return Danger.FLOORS_PER_TIER * rng.randint(1, mini(tier, 3))
	return Danger.FLOORS_PER_TIER * rng.randint(maxi(1, tier - 1) if s.kind == "precursor_vault" else (tier + 1) / 2, tier)


## How well each kind of dungeon fits a place: its story first, then the land above.
func _weights(s: Records.Site) -> Dictionary:
	var out := {}
	if s.kind == "precursor_vault" or s.style == "vault":
		out = {"vault": 5.0, "stone": 1.0, "storm": 0.7}
	elif s.ruin_cause in ["plague", "famine", "razed"]:
		out = {"crypt": 5.0, "hive": 1.0, "warren": 1.0, "lair": 0.5}
	elif s.ruin_cause in ["arcane_surge", "cataclysm"]:
		out = {"rift": 4.0, "magma": 1.0, "frost": 0.5, "storm": 1.0, "stone": 0.7}
	elif s.kind == "lair":
		out = {"lair": 2.0, "dragon": 1.5, "hive": 1.5, "warren": 1.5, "rift": 1.0, "crypt": 0.7, "stone": 0.7}
	elif not s.stands():
		out = {"den": 2.0, "warren": 2.0, "lair": 1.5, "dragon": 1.2, "hive": 1.2, "crypt": 0.7}
	else:
		out = {"crypt": 2.5, "hive": 1.5, "warren": 1.5, "den": 1.0, "dragon": 1.0, "lair": 0.7}
	var i := s.y * w.w + s.x
	var more := func(key: String, by: float) -> void: out[key] = out.get(key, 0.0) + by
	if w.f.volcanism[i] > 40:
		more.call("magma", 3.0)
		more.call("dragon", 0.5)
	if w.f.temperature[i] < 0:
		more.call("frost", 3.0)
	if w.f.elevation[i] > 1500:
		more.call("storm", 1.0)
		more.call("stone", 1.5)
	if w.f.temperature[i] > 20:
		more.call("hive", 1.0)
	return out


func theme(s: Records.Site) -> String:
	if w.trial and w.trial.dungeons.has(s.id):
		return w.trial.dungeons[s.id][0]
	var rows := _weights(s)
	return Lattice.rng([w.seeded(["dungeon-theme", s.id])]).weighted(rows.keys(), rows.values())


func title(s: Records.Site) -> String:
	return "The " + s.name if s.kind == "lair" else ("Catacombs of " if _living(s) else "Depths of ") + s.name


func build(s: Records.Site, surface_level: int = -1) -> Dungeon:
	var d := Dungeon.generate(w.seeded(["dungeon", s.id]), surface_level if surface_level > 0 else zone_level(s), floors(s), theme(s), title(s))
	d.site_id = s.id
	d.danger = w.f.danger[s.y * w.w + s.x]
	d.trials = trials().get(s.id, {})
	return d


## Level of the last boss, near enough, without building the dungeon.
func _hardness(s: Records.Site) -> float:
	return floors(s) + w.f.wild_level[s.y * w.w + s.x]


## site -> {"legendary": skills, "divine": skills}: where the trials of the masters are held.
func trials() -> Dictionary:
	if _trials or sites.is_empty():
		return _trials
	var hard := {}
	for s: Records.Site in sites:
		hard[s.id] = _hardness(s)
	var by_hardness := Records.ordered(sites, func(s: Records.Site) -> Array: return [-hard[s.id], s.id])
	for row: Array in [["legendary", 2], ["divine", 4]]:
		var band: Array = Dungeon.table().bands[row[0]]
		var homes := by_hardness.filter(func(s: Records.Site) -> bool: return hard[s.id] >= band[0] and hard[s.id] <= band[1])
		if homes.size() < MIN_HOMES:
			homes = by_hardness.slice(0, maxi(1, by_hardness.size() / row[1]))
		var rng := Lattice.rng([w.seeded(["trials", row[0]])])
		var keys: Array = Rules.table("legends").keys()
		keys.sort()
		rng.shuffle(keys)
		rng.shuffle(homes)
		var i := 0
		for _c in range(maxi(1, Rules.rounded(float(w.w * w.h) / MAP))):
			for key: String in keys:
				var place: Dictionary = _trials.get_or_add(homes[i % homes.size()].id, {})
				i += 1
				if key not in place.get_or_add(row[0], []):
					place[row[0]].append(key)
	return _trials


## The place whose dungeon holds the trial of a skill, the nearest one to a tile; or null.
func trial_site(skill: String, tier: String, near: Vector2i) -> Records.Site:
	var found := trials().keys().filter(func(id: int) -> bool: return skill in trials()[id].get(tier, [])).map(func(id: int) -> Records.Site: return w.sites[id])
	return Records.smallest(found, func(s: Records.Site) -> Array:
		var dx := posmod(s.x - near.x + w.w / 2, w.w) - w.w / 2
		return [dx * dx + (s.y - near.y) ** 2, s.id])
