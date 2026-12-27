class_name Settlements
extends RefCounted
## The settled land: villages, farms and mines around the towns that history left, who lives in them, and the ground
## each place stands on. See ``worldgen/stages/settlements.py``.

const NO_LAND := ["ocean", "lake", "glacier"]
const RANK_REACH := {"village": 2.2, "town": 3.2, "city": 4.6}
const GROVE := ["elf", "faerie", "trynnie"]
const HAS_FIELDS := ["grain farm", "cattle ranch", "horse pasture", "vineyard", "sheep pasture", "orchard", "rice paddies", "oasis gardens", "reindeer herd",
	"goat pasture", "goat herd", "forest garden", "pipeweed farm", "sky terraces", "terraced fields", "monastery garden", "thrall farm", "fungus caverns",
	"brood pools", "spawning pools", "reed and eel farm"]
const VILLAGE := {"forest": "woodcutters' village", "hills": "herders' village", "mountain": "mountain village", "wetland": "marsh village",
	"desert": "caravan village", "tundra": "hunters' village", "grassland": "farming village"}
const VILLAGE_GOODS := {"woodcutters' village": ["timber", "charcoal"], "herders' village": ["wool", "cheese"], "mountain village": ["stone", "goats"],
	"marsh village": ["reeds", "peat"], "caravan village": ["salt", "dates"], "hunters' village": ["furs", "meat"], "farming village": ["grain", "vegetables"],
	"fishing village": ["fish", "salt"]}
const QUARRY := ["marble", "granite", "limestone", "sandstone", "slate", "basalt", "obsidian", "diorite", "gabbro", "dolomite"]
const CITY := 2500                      # people that make a city ...
const TOWN := 500                       # ... and a town

var w: World
var rng: PyRandom
var lie: Relief
var occupied := {}
var majors := []
var routes := {}                        # site -> foreign sites it trades with
var _ores := {}


static func run(world: World) -> void:
	Settlements.new(world).settle()
	world.layout = Layout.new(world)


func _init(world: World) -> void:
	w = world
	rng = w.rng(["settlements"])
	lie = Relief.new(w)


func cat(tile: int) -> String:
	return Biomes.CATEGORY[w.f.biome[tile]]


func river(tile: int) -> bool:
	return w.f.water[tile] == World.WATER_RIVER


func coastal(tile: int) -> bool:
	var x := tile % w.w
	var y := tile / w.w
	for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
		if y + d.y >= 0 and y + d.y < w.h and cat((y + d.y) * w.w + posmod(x + d.x, w.w)) in ["ocean", "lake"]:
			return true
	return false


func dist(ax: int, ay: int, bx: int, by: int) -> float:
	var dx := Grid.wrap_delta(ax - bx, w.w, w.wrap)
	return sqrt(dx * dx + (ay - by) * (ay - by))


# --------------------------------------------------------------- ground ----
## Side of the floor plan of a site in chunks, see ``SitePlan``.
static func plan_chunks(s: Records.Site) -> int:
	return 2 if s.peak_population >= 1500 and s.style != "vault" else 1


## The chunks a site stands on: as central in its tile as the rivers allow, and dry.
func ground(s: Records.Site, extent: int) -> void:
	var n := World.TILE / World.CHUNK
	var half := extent * World.CHUNK / 2
	var k := n - extent + 1
	var near_water := false
	for y in range(maxi(0, s.y - 1), mini(w.h, s.y + 2)):
		for d in range(-1, 2):
			var tile := y * w.w + posmod(s.x + d, w.w)
			near_water = near_water or w.f.ocean[tile] or w.f.lake[tile] >= 0
	var ways := []
	for seg: PackedFloat64Array in w.segments.get(s.y * w.w + s.x, []):
		var a := (seg[0] + Grid.wrap_delta(s.x + 0.5 - seg[0], w.w, w.wrap) - (s.x + 0.5 - seg[0])) * World.TILE
		var b := (seg[2] + Grid.wrap_delta(s.x + 0.5 - seg[2], w.w, w.wrap) - (s.x + 0.5 - seg[2])) * World.TILE
		ways.append([a, seg[1] * World.TILE, b, seg[3] * World.TILE, half * 1.42 + minf(40.0, maxf(3.0, 1.6 * sqrt(seg[4]))) / 2 + 30 + 14])
	var spots := []
	for ay in range(k):
		for ax in range(k):
			var cx := s.x * World.TILE + ax * World.CHUNK + half
			var cy := s.y * World.TILE + ay * World.CHUNK + half
			var off := sqrt((cx - (s.x + 0.5) * World.TILE) ** 2 + (cy - (s.y + 0.5) * World.TILE) ** 2)
			var wet := 0.0
			for g: Array in ways:
				var dx: float = g[2] - g[0]
				var dy: float = g[3] - g[1]
				var t := clampf(((cx - g[0]) * dx + (cy - g[1]) * dy) / maxf(1e-9, dx ** 2 + dy ** 2), 0.0, 1.0)
				wet = maxf(wet, g[4] - sqrt((cx - g[0] - t * dx) ** 2 + (cy - g[1] - t * dy) ** 2))
			spots.append([wet, off, ay, ax])
	spots.sort()
	var best: Array = spots[0]
	if near_water:                                          # the best place that is dry; the best of all if none is
		for spot: Array in spots:
			if not _drowned(s.x * World.TILE + spot[3] * World.CHUNK + half, s.y * World.TILE + spot[2] * World.CHUNK + half, half - 1):
				best = spot
				break
	s.rx = s.x * n + best[3]
	s.ry = s.y * n + best[2]
	s.extent = extent


## Whether the middle or a corner of the ground lies under the sea or a lake.
func _drowned(cx: int, cy: int, arm: int) -> bool:
	for d: Vector2i in [Vector2i(0, 0), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(1, 1)]:
		if lie.drowned(cx + d.x * arm, cy + d.y * arm):
			return true
	return false


# ------------------------------------------------------------ the realms ----
## The site each tile belongs to, or -1. The land around a site is its own as far as its size reaches.
func territory() -> PackedInt32Array:
	var owner := PackedInt32Array()
	owner.resize(w.w * w.h)
	owner.fill(-1)
	var score := Grid.filled(w.w * w.h, INF)
	for s: Records.Site in majors:
		var reach: float = RANK_REACH[s.rank] + (1.0 if s.kind == "capital" else 0.0)
		var far := int(reach)
		for y in range(maxi(0, s.y - far), mini(w.h, s.y + far + 1)):
			for d in range(-mini(far, w.w / 2), mini(far, (w.w - 1) / 2) + 1):
				var tile := y * w.w + posmod(s.x + d, w.w)
				var rel := sqrt(d * d + (y - s.y) * (y - s.y)) / reach
				if rel <= 1.0 and rel < score[tile]:
					score[tile] = rel
					owner[tile] = s.id
	for tile in range(owner.size()):
		if cat(tile) in NO_LAND:
			owner[tile] = -1
	return owner


# ------------------------------------------------------ what a tile gives ----
## What can be grown or kept on a tile by a people: [score, kind of farm, goods].
func farm_options(race: Dictionary, tile: int) -> Array:
	var c := cat(tile)
	var warm: float = w.f.temperature[tile]
	var rain: float = w.f.rainfall[tile]
	var wet := river(tile)
	var key: String = race.key
	var out := []
	match c:
		"grassland":
			if (rain >= 450 or wet) and warm > 4:
				out.append([1.0 + 0.3 * int(wet), "grain farm", ["grain", "vegetables"]])
			out.append([0.7, "cattle ranch" if warm > 10 else "horse pasture", ["livestock", "hides"]])
		"hills":
			if warm > 12 and rain < 1100:
				out.append([0.85, "vineyard", ["wine", "fruit"]])
			out.append([0.7, "sheep pasture", ["wool", "cheese"]])
		"forest":
			out.append([0.6, "orchard", ["fruit", "honey"]])
		"wetland":
			out.append([0.85, "rice paddies", ["rice", "fish"]] if warm > 18 else [0.5, "reed and eel farm", ["fish", "reeds"]])
		"desert":
			out.append([0.9, "oasis gardens", ["dates", "grain"]] if wet else [0.25, "goat herd", ["goats", "hides"]])
		"tundra":
			out.append([0.5, "reindeer herd", ["meat", "furs"]])
		"mountain":
			out.append([0.35, "goat pasture", ["goats", "cheese"]])
	if coastal(tile):
		out.append([0.6, "fishery", ["fish", "salt"]])
	# what a people does its own way
	if race.underground:
		out.append([0.75 if c in ["mountain", "hills"] else 0.65, "fungus caverns", ["cave fungus", "cave wheat"]])
	if key in GROVE and c == "forest":
		out.append([1.1, "forest garden", ["fruit", "herbs", "honey"]])
	if key in ["lizardman", "trang"] and c == "wetland":
		out.append([1.1, "spawning pools" if key == "lizardman" else "brood pools", ["fish", "eggs"]])
	if key == "hobbit" and c in ["grassland", "hills"] and warm > 6:
		out.append([1.2, "pipeweed farm", ["pipeweed", "vegetables"]])
	if key == "helazoid" and c in ["mountain", "hills"]:
		out.append([0.8, "sky terraces", ["grain", "herbs"]])
	if key == "dracon" and c in ["mountain", "desert", "hills"]:
		out.append([0.7, "terraced fields", ["grain", "peppers"]])
	if key in ["munk", "dane"] and c in ["mountain", "hills", "grassland"]:
		out.append([0.8, "monastery garden", ["herbs", "incense"]])
	if race.aggression >= 0.9 and c in ["grassland", "hills"] and warm > 4:
		out.append([0.9, "thrall farm", ["grain", "livestock"]])
	return out


## What the rock of a tile carries, the richest first: [score, kind of mine, goods]. The rules are those that place ore in the ground.
func mine_options(tile: int) -> Array:
	if _ores.has(tile):
		return _ores[tile]
	var col := Geology.column(w, tile % w.w, tile / w.w)
	var volc: float = w.f.volcanism[tile] / 100.0
	var stress := clampf(w.f.stress[tile], 0.0, 1.0)
	var setting := {"volcanic": volc, "orogenic": stress, "tectonic": maxf(volc, stress)}
	var found := {}
	var depth := 0.0
	for i in range(col.rocks.size()):
		var rock: String = col.rocks[i]
		var share: float = col.share[i]
		var shallow := maxf(0.25, 1.0 - 1.2 * depth)        # ore near the surface is found and dug first
		var mid := depth + share / 2
		for m: Dictionary in Tables.of("ores"):
			if not m.weight.has(rock) or w.f.arcane_flux[tile] < m.min_flux or (m.alignment != null and int(m.alignment) != w.f.alignment[tile]) \
					or mid < m.depth[0] - 0.15 or mid > m.depth[1] + 0.15:
				continue
			var worth: float = m.weight[rock] / 10.0 * m.worth * shallow * share ** 0.5
			worth *= minf(1.0, m.abundance) ** 0.5
			if m.affinity:
				worth *= 0.3 + 1.6 * setting[m.affinity]
			var called: String = m.key.replace("_", " ")
			var name := called + " pit"
			var goods := [called]
			if m.key in ["lignite", "bituminous_coal"]:
				name = "coal mine"
				goods = ["coal"]
			elif m.gem:
				name = "gem mine"
			elif m.arcane:
				name = called + " mine"
				goods += m.yields.slice(0, 1)
			elif m.yields:
				name = m.yields[0] + " mine"
				goods = m.yields
			var old: Array = found.get(name, [worth, []])
			found[name] = [maxf(worth, old[0]), Records.unique(old[1] + goods)]
		if i == 0 and rock in QUARRY:
			found[rock + " quarry"] = [0.35, [rock]]
		depth += share
	var rows := []
	for name: String in found:
		rows.append([-found[name][0], name])
	rows.sort()
	_ores[tile] = rows.map(func(r: Array) -> Array: return [-r[0], r[1], found[r[1]][1]])
	return _ores[tile]


# ------------------------------------------------------------- residents ----
func residents(s: Records.Site) -> void:
	var civ := w.civilizations[s.civ]
	var own := civ.race
	s.residents = {own: s.population}
	if s.rank not in ["city", "town"] or s.population < 200:
		return
	var table: Dictionary = Tables.of("peoples")
	var pull := {}
	var offer := func(race: String, other: int, weight: float) -> void:
		var c: float = table.compatible.get(own + "|" + race, 0.0)
		if race == own or c <= 0.0:
			return
		if other != Records.NOBODY and other != civ.id:
			var standing: int = civ.relations.get(other, 0)
			if standing <= -20 or w.wars.any(func(x: Records.War) -> bool: return x.end == Records.NEVER and x.between(civ.id, other)):
				return
			c += minf(0.3, standing / 400.0) if standing > 0 else standing / 150.0      # generations of trade bring peoples together
		if c >= table.mixing:
			pull[race] = maxf(pull.get(race, 0.0), weight * (minf(1.0, c) - 0.2))
	if s.race != own:                                       # taken from another people; those who could stay did
		offer.call(s.race, Records.NOBODY, 0.6)
	for o: Records.Site in routes.get(s.id, []):            # trade partners keep a quarter in town
		offer.call(w.civilizations[o.civ].race, o.civ, 0.32)
	for o: Records.Site in majors:                          # neighbours across a border
		if o.civ != civ.id and dist(s.x, s.y, o.x, o.y) <= 6:
			offer.call(w.civilizations[o.civ].race, o.civ, 0.2)
	if pull.is_empty():
		return
	var open: float = (0.5 + table.cultures[own].trade) * (1.2 if s.rank == "city" else 0.8)
	var left := s.population
	var rows := []
	for race: String in pull:
		rows.append([-pull[race], race])
	rows.sort()
	for r: Array in rows.slice(0, 3):
		var share := minf(0.4, pull[r[1]] * open * rng.uniform(0.7, 1.3))
		var people := int(s.population * share)
		if people >= 10 and left - people >= s.population * 0.5:
			s.residents[r[1]] = people
			left -= people
	s.residents[own] = left
	s.mixed = left <= s.population * 0.9


## The half peoples of a town: often where both parents live, sometimes where only trade or a border brings them together.
func halves(s: Records.Site) -> void:
	if s.rank not in ["city", "town"] or s.population < 200:
		return
	var table: Dictionary = Tables.of("peoples")
	var great: Dictionary = table.great
	var own := w.civilizations[s.civ].race
	var chance := w.rng(["halves", s.id])
	var here := {}
	for r: String in s.residents:
		here[great[r]] = true
	var near := {}
	for o: Records.Site in routes.get(s.id, []):
		near[great[w.civilizations[o.civ].race]] = true
	for o: Records.Site in majors:
		if dist(s.x, s.y, o.x, o.y) <= 6:
			near[great[w.civilizations[o.civ].race]] = true
	for half: String in table.halves:
		var parent: String = table.halves[half]
		if great[own] not in ["human", parent]:
			continue
		var both := here.has("human") and here.has(parent)
		var lucky := chance.random()
		var share := chance.uniform(0.04, 0.09) if both else chance.uniform(0.02, 0.05)
		var other := parent if great[own] == "human" else "human"
		if (not both and not near.has(other)) or lucky >= (0.9 if both else 0.5):
			continue
		var people := maxi(20, int(s.population * share))
		if maxi(0, s.residents[own] - ceili(s.population * 0.5)) < people:      # the people of the realm stay half of the town
			continue
		s.residents[own] -= people
		s.residents[half] = people
		if s.quarter == "":
			s.quarter = "low" if chance.random() < 0.75 else "fair"
	s.mixed = s.residents[own] <= s.population * 0.9


# ---------------------------------------------------------- countryside ----
func add(parent: Records.Site, kind: String, subtype: String, tile: int, people: int, goods: Array, rank: String, extent: int) -> void:
	var civ := w.civilizations[parent.civ]
	var called := w.language(civ.race).place(rng, cat(tile), kind)
	var s := Records.Site.new()
	s.founded = rng.randint(mini(History.YEARS, maxi(parent.founded, civ.founded) + 1), History.YEARS)
	s.id = w.sites.size()
	s.name = called[0]
	s.meaning = called[1]
	s.kind = kind
	s.original_kind = kind
	s.x = tile % w.w
	s.y = tile / w.w
	s.civ = civ.id
	s.population = people
	s.peak_population = people
	s.race = civ.race
	s.style = Tables.of("peoples").cultures[civ.race].architecture
	s.defenses = int(kind == "mine" and "masonry" in civ.techs)
	s.resources = goods.duplicate()
	s.religion = parent.religion
	s.owners = [[s.founded, civ.id]]
	s.rank = rank
	s.subtype = subtype
	s.parent = parent.id
	s.residents = {civ.race: people}
	ground(s, extent)
	w.sites.append(s)
	civ.sites.append(s.id)
	occupied[tile] = true


func more(n: float) -> int:
	return int(n) + int(rng.random() < n - int(n))


## The best free tile by ``options(tile)`` -> [score, kind, goods], as [tile, kind, goods]; or nothing.
func take(free: Array, options: Callable) -> Array:
	var best := []
	for tile: int in free:
		if occupied.has(tile):
			continue
		var o: Array = options.call(tile)
		if o.is_empty():
			continue
		var row := [o[0] + rng.random() * 0.15, tile % w.w, tile / w.w, tile, o[1], o[2]]
		if best.is_empty() or best.slice(0, 3) < row.slice(0, 3):
			best = row
	if best:
		occupied[best[3]] = true
	return best.slice(3)


func countryside(town: Records.Site, claims: Array) -> void:
	var table: Dictionary = Tables.of("peoples")
	var civ := w.civilizations[town.civ]
	var race: Dictionary
	for r: Dictionary in table.races:
		if r.key == civ.race:
			race = r
	var free := claims.filter(func(tile: int) -> bool: return not occupied.has(tile))
	if free.is_empty():
		return
	var size: float = {"village": 0.6, "town": 1.5, "city": 2.6}[town.rank]
	var away := {}
	var farms := {}
	for tile: int in free:
		away[tile] = dist(town.x, town.y, tile % w.w, tile / w.w)
		farms[tile] = farm_options(race, tile)
	var grown := []
	var dug := {}

	var farm := func(tile: int) -> Array:
		var best := []
		for o: Array in farms[tile]:
			var s: float = o[0] * 0.75 ** grown.count(o[1])     # not one crop only
			if best.is_empty() or s > best[0] or (s == best[0] and o[1] > best[1]):
				best = [s, o[1], o[2]]
		if best:
			var fertile := 1.0 if best[1] in ["fungus caverns", "fishery"] else 0.6 + 0.4 * minf(1.0, w.f.rainfall[tile] / 900.0)
			best[0] = best[0] * fertile - 0.18 * away[tile]
		return best

	var mine := func(tile: int) -> Array:
		var high := cat(tile) in ["mountain", "hills"]
		if not high and not race.underground:
			return []
		var best := []
		var most := -INF
		for o: Array in mine_options(tile):
			var s: float = o[0] * (0.4 if dug.has(o[1]) else 1.0)       # a town wants more than one ore
			if s > most:
				most = s
				best = o
		return [] if best.is_empty() else [most * (1.0 if high else 0.6) - 0.05 * away[tile], best[1], best[2]]

	var village := func(tile: int) -> Array:
		if away[tile] < 1.5:
			return []
		var c := cat(tile)
		if w.edition >= 2 and History.HOMES.has(race.key) and c not in History.HOMES[race.key]:
			return []
		var s: float = (1.5 if c in race.habitats else 0.3) + 0.5 * int(river(tile)) - w.f.savagery[tile] / 200.0
		var kind: String = "fishing village" if coastal(tile) else VILLAGE.get(c, "village")
		return [s + (0.3 if kind == "fishing village" else 0.0), kind, VILLAGE_GOODS.get(kind, [])]

	for _k in range(more(maxf(1.0, size * 1.6))):
		rng.random()                                        # every search starts with a number nobody needs
		var got := take(free, farm)
		if got:
			grown.append(got[1])
			add(town, "farm", got[1], got[0], rng.randint(12, 60), got[2], "hamlet", 3 if got[1] in HAS_FIELDS else 1)
	var keen: float = (race.tech + table.cultures[civ.race].craft) / 2 + (0.35 if race.underground else 0.0)
	for _k in range(more(size * keen)):
		rng.random()
		var got := take(free, mine)
		if got:
			add(town, "mine", got[1], got[0], rng.randint(25, 140), got[2], "hamlet", 1)
			dug[got[1]] = true
	var picked := []
	for _k in range(more(size * 0.9)):
		var got := take(free, village)
		if got.is_empty():
			break
		picked.append(got)
	for got: Array in picked:
		var people := mini(rng.randint(80, 420), maxi(60, town.population / 2))
		add(town, "village", got[1], got[0], people, got[2], "village", 1)


func settle() -> void:
	for s in w.sites:
		occupied[s.y * w.w + s.x] = true
		ground(s, plan_chunks(s))
		if s.lives():
			majors.append(s)
			s.rank = "city" if s.population >= CITY else "town" if s.population >= TOWN else "village"
			if s.kind == "town":
				s.kind = s.rank
	var owner := territory()
	var held := PackedInt32Array()
	held.resize(owner.size())
	held.fill(-1)
	var claims := {}
	for tile in range(owner.size()):
		if owner[tile] >= 0:
			held[tile] = w.sites[owner[tile]].civ
			claims.get_or_add(owner[tile], []).append(tile)
	w.f.territory = held
	for town: Records.Site in majors:
		countryside(town, claims.get(town.id, []))
	for r in w.trade_routes:
		var a := w.sites[r.a]
		var b := w.sites[r.b]
		if r.closed == Records.NEVER and a.civ != Records.NOBODY and b.civ != Records.NOBODY and a.civ != b.civ:
			routes.get_or_add(a.id, []).append(b)
			routes.get_or_add(b.id, []).append(a)
	for s: Records.Site in majors:
		residents(s)
	for s: Records.Site in majors:
		halves(s)
	for civ in w.civilizations:
		civ.population = 0
		for id in civ.sites:
			civ.population += w.sites[id].population
		civ.peak_population = maxi(civ.peak_population, civ.population)
	for r in w.religions:
		r.sites = 0
	for s in w.sites:
		if s.stands() and s.religion != Records.NOBODY:
			w.religions[s.religion].sites += 1
