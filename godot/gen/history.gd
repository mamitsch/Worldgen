class_name History
extends RefCounted
## The history of the peoples, played forward year by year: realms, rulers, faiths, trade, wars, works and ruins.
##
## See ``worldgen/history/sim.py``. All chance comes from one stream of numbers, so every draw has to stay in its place: a
## draw more, or in another order, gives another history for the same seed.

const YEARS := 250
const NEVER := Records.NEVER
const NOBODY := Records.NOBODY
const HEREDITARY := ["monarchy", "clan", "hive"]
## Where a people lives and nowhere else, in worlds of edition 2; others go where they please. Yao keep to the land of their kind.
const HOMES := {"dwarf": ["mountain"], "elf": ["forest"], "dracon": ["mountain", "desert"], "felpurr": ["forest", "grassland"],
	"rawulf": ["tundra", "forest", "hills"], "dane": ["hills", "grassland", "forest"], "helazoid": ["mountain"]}
const WASTE := ["ocean", "lake", "glacier"]
const SUDDEN := ["razed", "arcane_surge", "eruption", "earthquake"]

var w: World
var rng: PyRandom
var reach := 1.0                        # how far peoples trade and fight; farther on the largest maps
var t: Dictionary                       # tables of the history
var people_of := {}                     # race -> its row in the table of peoples
var techs := {}
var occupied := {}                      # tile -> site
var living := {}                        # realm -> its living figures
var routes_of := {}                     # site -> open routes
var linked := {}                        # pair of sites with an open route
var truce := {}                         # pair of realms -> year
var written := {}                       # realm -> subjects it has written about
var vaults: Array[Records.Site] = []
var strain_reason := {}
var _homes := {}                        # people -> kinds of land it is bound to
var stress_high := 0.0
var plan := {}
var _near := {}                         # tile -> neighbours, each as tile * 2, and 1 more for a diagonal step
var _w := 0
var _h := 0


static func run(world: World) -> void:
	History.new(world).play()


func _init(world: World) -> void:
	w = world
	_w = w.w
	_h = w.h
	rng = w.rng(["history"])
	reach = maxf(1.0, w.w / 129.0)
	t = Tables.of("history")
	for r: Dictionary in Tables.of("peoples").races:
		people_of[r.key] = r
	for tech: Dictionary in t.techs:
		techs[tech.key] = tech
	var flat: PackedFloat64Array = PackedFloat64Array(w.f.stress)
	flat.sort()
	stress_high = flat[int(flat.size() * 0.85)]


# --------------------------------------------------------------- helpers ----
func dist2(ax: int, ay: int, bx: int, by: int) -> int:
	var dx := absi(ax - bx) % _w
	if dx * 2 > _w:
		dx = _w - dx
	return dx * dx + (ay - by) * (ay - by)


func sdist2(a: Records.Site, b: Records.Site) -> int:
	return dist2(a.x, a.y, b.x, b.y)


func cat(tile: int) -> String:
	return Biomes.CATEGORY[w.f.biome[tile]]


func river(tile: int) -> bool:
	return w.f.water[tile] == World.WATER_RIVER


func neighbours(tile: int) -> PackedInt32Array:
	if not _near.has(tile):
		var out := PackedInt32Array()
		for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(-1, -1)]:
			var y := tile / _w + d.y
			if y >= 0 and y < _h:
				out.append((y * _w + posmod(tile % _w + d.x, _w)) * 2 + int(d.x != 0 and d.y != 0))
		_near[tile] = out
	return _near[tile]


func coastal(tile: int) -> bool:
	for n in neighbours(tile):
		if n % 2 == 0 and cat(n / 2) == "ocean":
			return true
	return false


func tile_of(s: Records.Site) -> int:
	return s.y * _w + s.x


static func pair(a: int, b: int) -> int:
	return mini(a, b) * 1000000 + maxi(a, b)


func event(year: int, kind: String, text: String, civ: int = NOBODY, site: int = NOBODY, figures: Array = [], other: int = NOBODY, war: int = NOBODY,
		artifact: int = NOBODY, cause: String = "") -> Records.Event:
	var e := Records.Event.new()
	e.id = w.events.size()
	e.year = year
	e.kind = kind
	e.text = text
	e.civ = civ
	e.site = site
	e.figures = figures
	e.other = other
	e.war = war
	e.artifact = artifact
	e.cause = cause
	w.events.append(e)
	for id: int in figures:
		w.figures[id].events.append(e.id)
	return e


## A blow to the unity of a realm. Enough of them and it breaks apart, see ``unrest``.
func strain(civ: Records.Realm, amount: float, reason: String) -> void:
	civ.chances["collapse"] = civ.chances.get("collapse", 0.0) + 1.6 * amount
	strain_reason[civ.id] = reason


func culture(civ: Records.Realm) -> Dictionary:
	return Tables.of("peoples").cultures[civ.race]


func adult(civ: Records.Realm) -> int:
	return int(culture(civ).adult)


func lifespan(civ: Records.Realm) -> int:
	return int(culture(civ).lifespan)


func lang(civ: Records.Realm) -> Language:
	return w.language(civ.race)


func alive(id: int) -> bool:
	return id != NOBODY and w.figures[id].died == NEVER


func living_of(civ: Records.Realm) -> Array:
	return living[civ.id].map(func(id: int) -> Records.Figure: return w.figures[id])


func sites_of(civ: Records.Realm) -> Array:
	return civ.sites.map(func(id: int) -> Records.Site: return w.sites[id])


func new_figure(civ: Records.Realm, role: String, year: int, age: int, site: int = NOBODY) -> Records.Figure:
	var called := lang(civ).person(rng)
	var fig := Records.Figure.new()
	fig.id = w.figures.size()
	fig.name = called[0]
	fig.meaning = called[1]
	fig.race = civ.race
	fig.civ = civ.id
	fig.born = year - age
	fig.role = role
	fig.site = site if site != NOBODY else civ.capital
	fig.traits = rng.sample(t.traits, 2)
	fig.skill = Grid.dec(rng.random(), 2)
	w.figures.append(fig)
	living[civ.id].append(fig.id)
	return fig


## A living figure of that role, or a new one.
func notable(civ: Records.Realm, role: String, year: int, site: int = NOBODY, reuse: float = 0.6) -> Records.Figure:
	var pool := living_of(civ).filter(func(f: Records.Figure) -> bool: return f.role == role)
	if pool and rng.random() < reuse:
		return rng.choice(pool)
	if site == NOBODY:
		site = rng.choice(civ.sites)
	return new_figure(civ, role, year, rng.randint(adult(civ), adult(civ) + lifespan(civ) / 4), site)


# ------------------------------------------------------------------ land ----
## The kinds of land each people is bound to in this world: hills will do for dwarves where there are no mountains.
func _find_homes() -> void:
	var there := {}
	for tile in range(_w * _h):
		there[cat(tile)] = true
	for r: Dictionary in Tables.of("peoples").races:
		if HOMES.has(r.key):
			var fits: Array = HOMES[r.key].filter(func(c: String) -> bool: return there.has(c))
			if fits.is_empty():
				fits = r.habitats.filter(func(c: String) -> bool: return there.has(c))
			if fits:
				_homes[r.key] = fits


func suitability(race: Dictionary, tile: int) -> float:
	var c := cat(tile)
	if c in WASTE or occupied.has(tile):
		return -1.0
	var score := 2.0 if c in race.habitats else 0.2
	if w.edition >= 2:
		if race.key == "human":
			score = maxf(score, 1.6)
		elif _homes.has(race.key):
			if c not in _homes[race.key]:
				return -1.0
			score = 2.0
	score += 0.6 if river(tile) else 0.0
	score += race.magic * w.f.arcane_flux[tile] / 100.0
	return score - w.f.savagery[tile] / 200.0


func resources(tile: int, cul: Dictionary, capital: bool) -> Array:
	var c := cat(tile)
	var base: Array = t.goods.get(c, ["stone"])
	var out: Array = rng.sample(base, mini(2, base.size()))
	if river(tile):
		out.append(rng.choice(["fish", "clay"]))
	if coastal(tile):
		out.append(rng.choice(["fish", "salt", "pearls"]))
	if c in ["mountain", "hills"]:
		var prov := w.provinces[w.f.province[tile]]
		var ores: Array = t.metals.get(prov.intrusive, []).duplicate()
		if "marble" in prov.metamorphic:
			ores.append("marble")
		if prov.sedimentary.any(func(r: String) -> bool: return r in ["limestone", "dolomite", "chalk"]):
			ores.append("iron")
		if "rock_salt" in prov.sedimentary:
			ores.append("salt")
		out += rng.sample(ores, mini(2, ores.size()))
	if w.f.arcane_flux[tile] > 60:
		out.append("aether crystal")
	if near_volcano(tile):
		out.append("obsidian")
	out += cul.crafts if capital else cul.crafts.slice(0, 1)
	return Records.unique(out)


func near_volcano(tile: int) -> bool:
	for v in w.volcanoes:
		if dist2(tile % _w, tile / _w, v.x, v.y) <= 4:
			return true
	return false


func add_site(civ: Records.Realm, kind: String, tile: int, year: int, pop: int, called: Array) -> Records.Site:
	var cul := culture(civ)
	var s := Records.Site.new()
	s.id = w.sites.size()
	s.name = called[0]
	s.meaning = called[1]
	s.kind = kind
	s.original_kind = kind
	s.x = tile % _w
	s.y = tile / _w
	s.civ = civ.id
	s.founded = year
	s.population = pop
	s.peak_population = pop
	s.race = civ.race
	s.style = cul.architecture
	s.defenses = {"capital": 1, "fortress": 2}.get(kind, 0) + int("masonry" in civ.techs)
	s.resources = resources(tile, cul, kind == "capital")
	s.religion = civ.religion
	s.owners = [[year, civ.id]]
	w.sites.append(s)
	occupied[tile] = s.id
	routes_of[s.id] = []
	civ.sites.append(s.id)
	return s


## The cheapest way between two sites over land, and over water for seafarers: [tiles, cost, land or sea], or nothing.
func path(a: Records.Site, b: Records.Site, sea: bool) -> Array:
	var budget := 38.0 * reach
	var start := tile_of(a)
	var goal := tile_of(b)
	var best := {start: 0.0}
	var prev := {}
	var heap := Heap.new()
	heap.push(0.0, a.x * _h + a.y)                       # of two ways of equal cost the one with the smaller x goes first
	while heap.size():
		var cost := heap.cost()
		var spot := heap.pop()
		var node := (spot % _h) * _w + spot / _h
		if node == goal:
			break
		if cost > best[node]:
			continue
		for n in neighbours(node):
			var to := n / 2
			var c := cat(to)
			var step := 0.6
			if c == "ocean" or c == "lake":
				if not sea:
					continue
			else:
				step = t.travel.get(c, 2.0) * (0.6 if river(to) else 1.0)
			var sum := cost + step * (1.4 if n % 2 else 1.0)
			if sum < budget and sum < best.get(to, 1e9):
				best[to] = sum
				prev[to] = node
				heap.push(sum, (to % _w) * _h + to / _w)
	if not prev.has(goal):
		return []
	var tiles := PackedInt32Array([goal])
	while tiles[-1] != start:
		tiles.append(prev[tiles[-1]])
	tiles.reverse()
	var wet := 0
	for tile in tiles:
		wet += int(cat(tile) in ["ocean", "lake"])
	return [tiles, Grid.dec(best[goal], 1), "sea" if wet * 2 > tiles.size() else "land"]


## Numbers ordered by cost, then by themselves.
class Heap:
	var _cost := PackedFloat64Array()
	var _what := PackedInt32Array()

	func size() -> int:
		return _cost.size()

	func cost() -> float:
		return _cost[0]

	func push(c: float, what: int) -> void:
		var i := _cost.size()
		_cost.append(c)
		_what.append(what)
		while i:
			var up := (i - 1) / 2
			if _cost[up] < c or (_cost[up] == c and _what[up] <= what):
				break
			_cost[i] = _cost[up]
			_what[i] = _what[up]
			i = up
		_cost[i] = c
		_what[i] = what

	func pop() -> int:
		var out := _what[0]
		var n := _cost.size() - 1
		var c := _cost[n]
		var what := _what[n]
		_cost.resize(n)
		_what.resize(n)
		var i := 0
		while i * 2 + 1 < n:
			var k := i * 2 + 1
			if k + 1 < n and (_cost[k + 1] < _cost[k] or (_cost[k + 1] == _cost[k] and _what[k + 1] < _what[k])):
				k += 1
			if c < _cost[k] or (c == _cost[k] and what <= _what[k]):
				break
			_cost[i] = _cost[k]
			_what[i] = _what[k]
			i = k
		if n:
			_cost[i] = c
			_what[i] = what
		return out


# ---------------------------------------------------------- the Ancients ----
func precursors() -> void:
	var tongue := w.language("ancient")
	var spots := []
	for x in range(_w):
		for y in range(_h):
			var tile := y * _w + x
			if cat(tile) not in WASTE:
				spots.append([w.f.arcane_flux[tile], x, y])
	spots.sort()
	spots.reverse()
	for spot: Array in spots:
		if vaults.size() >= w.n_precursor_sites:
			break
		if vaults.any(func(v: Records.Site) -> bool: return dist2(spot[1], spot[2], v.x, v.y) < (_w / 10.0) ** 2):
			continue
		var called := tongue.place(rng, "", "precursor_vault")
		var v := Records.Site.new()
		v.id = w.sites.size()
		v.name = called[0]
		v.meaning = called[1]
		v.kind = "precursor_vault"
		v.original_kind = v.kind
		v.x = spot[1]
		v.y = spot[2]
		v.founded = -rng.randint(2500, 4000)
		v.notes = "arcane flux %d" % int(Grid.rint(spot[0]))
		v.race = "ancient"
		v.style = "vault"
		v.ruin_cause = "cataclysm"
		v.defenses = 3
		w.sites.append(v)
		occupied[tile_of(v)] = v.id
		routes_of[v.id] = []
		vaults.append(v)
	if vaults.is_empty():
		return
	var end := -rng.randint(1200, 2000)
	event(end, "cataclysm", "The spirit veins run dry; the Ancients ascend and shut the gate of heaven behind them, and %d of their vaults fall silent." % vaults.size(),
		NOBODY, NOBODY, [], NOBODY, NOBODY, NOBODY, "the Ancients drew more qi from the spirit veins than the world could give")
	for v in vaults:
		v.ruined = end + rng.randint(0, 40)
		var called := tongue.thing(rng, "device")
		var art := Records.Artifact.new()
		art.id = w.artifacts.size()
		art.name = called[0]
		art.meaning = called[1]
		art.kind = "device"
		art.material = rng.choice(t.arcane)
		art.made = v.founded + rng.randint(50, 900)
		art.site_made = v.id
		art.powers = [rng.choice(t.device_powers)]
		art.site = v.id
		art.lost = true
		art.history.append([v.ruined, "sealed in %s when the Ancients fell" % v.name])
		w.artifacts.append(art)


func nearest_vault(x: int, y: int, within: int) -> Records.Site:
	var best: Records.Site = null
	var least := within * within + 1
	for v in vaults:
		var d := dist2(x, y, v.x, v.y)
		if d < least:
			least = d
			best = v
	return best


# -------------------------------------------------------------- founding ----
func plan_foundings() -> void:
	if w.edition >= 2:
		_find_homes()
	var table: Dictionary = Tables.of("peoples")
	var races: Array = table.races.filter(func(r: Dictionary) -> bool: return r.civilized)
	rng.shuffle(races)
	races = races.filter(func(r: Dictionary) -> bool: return r.key not in table.retired and r.key in table.founders)
	var n: int = table.founders.size()
	while races.size() < w.n_civilizations:                 # large worlds: second realms, those of peoples that spread
		races += rng.sample(races.slice(0, n).filter(func(r: Dictionary) -> bool: return r.key != "kobold"), n - 1)
	for i in range(w.n_civilizations):
		var year := 1
		if races[i].starfaring:
			year = rng.randint(int(YEARS * 0.25), int(YEARS * 0.55))
		elif i:
			year = rng.randint(1, maxi(1, mini(40, YEARS / 6)))
		plan.get_or_add(year, []).append(races[i])


func first_opinions(civ: Records.Realm) -> void:
	for other in w.civilizations:
		if other.fallen == NEVER and other.id != civ.id:
			var n := int(Tables.of("peoples").relations.get(civ.race + "|" + other.race, 0))
			if n:
				civ.relations[other.id] = n
				other.relations[civ.id] = n


func new_realm(race: Dictionary, year: int) -> Records.Realm:
	var tongue := w.language(race.key)
	var first: String = rng.choice(Tables.of("peoples").quality)
	var called := tongue.compound([first, rng.choice(["oath", "crown", "hearth", "home", "star", "hand"])])
	var civ := Records.Realm.new()
	civ.id = w.civilizations.size()
	civ.name = "The %s %s" % [called[0], race.name]
	civ.meaning = called[1]
	civ.race = race.key
	civ.founded = year
	civ.language = tongue.name
	return civ


func found(race: Dictionary, year: int) -> void:
	var capitals := w.sites.filter(func(s: Records.Site) -> bool: return s.original_kind == "capital")
	var best := -1.0
	var tile := -1
	var home := PackedInt32Array()
	if w.edition >= 2 and _homes.has(race.key):
		for t_ in range(_w * _h):
			if cat(t_) in _homes[race.key]:
				home.append(t_)
	for _k in range(500):
		var x := rng.below(_w)
		var y := rng.below(_h)
		if home:
			var pick := home[rng.below(home.size())]
			x = pick % _w
			y = pick / _w
		var s := suitability(race, y * _w + x)
		for c: Records.Site in capitals:
			if dist2(x, y, c.x, c.y) < (_w / 9.0) ** 2:
				s -= 1.5 if home else 3.0
				break
		if near_volcano(y * _w + x):
			s -= 1.0
		if s > best:
			best = s
			tile = y * _w + x
	if tile < 0 or best <= 0:
		return
	var cul: Dictionary = Tables.of("peoples").cultures[race.key]
	var tongue := w.language(race.key)
	var civ := new_realm(race, year)
	civ.origin = "starfaring" if race.starfaring else "native"
	civ.government = cul.government
	civ.ruler_title = cul.ruler_title
	civ.chances = t.chances.duplicate()
	first_opinions(civ)
	w.civilizations.append(civ)
	living[civ.id] = []
	written[civ.id] = {}
	var here := cat(tile)
	var vault := nearest_vault(tile % _w, tile / _w, 8)
	var flux: float = w.f.arcane_flux[tile]
	var domains: Array = [t.landscape_sphere.get(here, "earth")] + rng.sample(cul.spheres, 2)
	if flux > 50:
		domains.push_front("stars")
	civ.domains = Records.unique(domains).slice(0, 3)
	# faith: the gods answer to what the people see around them
	var deities: Array[Records.Deity] = []
	var first := civ.domains.slice(0, rng.randint(1, 3))
	for i in range(first.size()):
		var god := tongue.deity(rng, first[i])
		var kind := "god"
		if i == 0 and vault and rng.random() < 0.6:
			kind = "ancient"
			god[1] = "the Sleeper of " + vault.name
		elif first[i] == "machines":
			kind = "machine_spirit"
		deities.append(new_deity(god, [first[i], rng.choice(cul.spheres)], kind))
	var faith := "The Order of " + deities[0].name if cul.government == "theocracy" else "The Cult of " + deities[0].name
	if cul.government != "theocracy" and deities.size() > 1:
		faith = "The %s Pantheon" % Language.capital(tongue.word(rng))
	var rel := new_religion(faith, deities.map(func(d: Records.Deity) -> int: return d.id), year, civ.id)
	civ.religion = rel.id
	var called := tongue.place(rng, here, "capital")
	var cap := add_site(civ, "capital", tile, year, rng.randint(200, 500), called)
	civ.capital = cap.id
	rel.origin_site = cap.id
	rel.holy_site = cap.id
	var founder := new_figure(civ, "ruler", year, rng.randint(adult(civ), adult(civ) + lifespan(civ) / 4), cap.id)
	founder.titles.append("%s of %s" % [cul.ruler_title, civ.name])
	civ.ruler = founder.id
	civ.rulers = [founder.id]
	var reason := "Falling from the heavens in a burning vessel"
	if race.starfaring:
		for key: String in t.starfarer_techs:
			apply_tech(civ, techs[key])
	else:
		var reasons := ["Following a vision of " + deities[0].name, "After long wandering"]
		if vault:
			reasons.append("Drawn by the silent vault of " + vault.name)
		if river(tile):
			reasons.append("Following the river to its bend")
		if flux > 50:
			reasons.append("Where the spirit veins sing in the ground")
		reason = rng.choice(reasons)
	event(year, "arrival" if race.starfaring else "founding", "%s, %s leads %s to found %s (\"%s\")." % [reason, founder.name, civ.name, cap.name, cap.meaning],
		civ.id, cap.id, [founder.id], NOBODY, NOBODY, NOBODY, reason.left(1).to_lower() + reason.substr(1))
	if cul.government in HEREDITARY:
		new_dynasty(civ, founder, year)


func new_deity(called: Array, spheres: Array, kind: String = "god") -> Records.Deity:
	var d := Records.Deity.new()
	d.id = w.deities.size()
	d.name = called[0]
	d.epithet = called[1]
	d.spheres = Records.unique(spheres)
	d.kind = kind
	w.deities.append(d)
	return d


func new_religion(name: String, deities: Array, year: int, civ: int) -> Records.Religion:
	var r := Records.Religion.new()
	r.id = w.religions.size()
	r.name = name
	r.deities = deities
	r.founded = year
	r.origin_civ = civ
	w.religions.append(r)
	return r


func new_dynasty(civ: Records.Realm, founder: Records.Figure, year: int) -> void:
	var called := lang(civ).clan(rng)
	var dyn := Records.Dynasty.new()
	dyn.id = w.dynasties.size()
	dyn.name = "House " + called[0]
	dyn.meaning = called[1]
	dyn.civ = civ.id
	dyn.founder = founder.id
	dyn.founded = year
	dyn.rulers = [founder.id]
	dyn.members = [founder.id]
	w.dynasties.append(dyn)
	civ.dynasty = dyn.id
	founder.dynasty = dyn.id
	event(year, "dynasty", "%s founds %s (\"%s\") of %s." % [founder.name, dyn.name, dyn.meaning, civ.name], civ.id, civ.capital, [founder.id])
	make_artifact(civ, year, w.sites[civ.capital], "regalia", false, founder)


func end_dynasty(civ: Records.Realm, year: int, cause: String) -> void:
	w.dynasties[civ.dynasty].ended = year
	w.dynasties[civ.dynasty].end_cause = cause


# ---------------------------------------------------------------- people ----
func die(fig: Records.Figure, year: int, cause: String, site: int = NOBODY) -> void:
	if fig.died != NEVER:
		return
	var civ := w.civilizations[fig.civ]
	fig.died = year
	fig.death_cause = cause
	var home := site if site != NOBODY else fig.site
	if home == NOBODY or (w.sites[home].ruined != NEVER and cause.get_slice(" ", 0) not in ["slain", "killed", "lost"]):
		home = civ.capital if civ.sites else home
	fig.buried_at = home
	living[civ.id].erase(fig.id)
	if fig.role == "ruler" or fig.renown >= 2:
		event(year, "death", "%s of %s dies: %s." % [fig.name, civ.name, cause], civ.id, home, [fig.id], NOBODY, NOBODY, NOBODY, cause)
	if civ.ruler != fig.id:
		for art in w.artifacts:
			if art.holder == fig.id:
				art.holder = NOBODY
				art.site = home
				if rng.random() < 0.4:
					art.lost = true
					art.history.append([year, "buried with " + fig.name])
				else:
					art.history.append([year, "left to the treasury of " + w.sites[home].name])


func people(civ: Records.Realm, year: int) -> void:
	var cul := culture(civ)
	var span := lifespan(civ)
	var grown := adult(civ)
	for id: int in living[civ.id].duplicate():
		var f := w.figures[id]
		var age := year - f.born
		var old := age > 0.6 * span
		var p := 0.002 + (0.3 * ((age - 0.6 * span) / (0.4 * span)) ** 2 if old else 0.0)
		if rng.random() < p:
			die(f, year, "old age" if old else rng.choice(["a fever", "a fall", "a hunting accident", "poison"]))
	if civ.fallen != NEVER:
		return
	if cul.government == "warband" and alive(civ.ruler) and rng.random() < 0.012:
		var chief := w.figures[civ.ruler]
		var rivals := living_of(civ).filter(func(f: Records.Figure) -> bool: return f.role == "general" and f.skill > chief.skill)
		if rivals:
			var usurper: Records.Figure = Records.largest(rivals, func(f: Records.Figure) -> float: return f.skill)
			die(chief, year, "slain by %s in a coup" % usurper.name)
			strain(civ, 0.003, "the coup of " + usurper.name)
			succession(civ, year, usurper)
	if not alive(civ.ruler):
		succession(civ, year)
	var ruler := w.figures[civ.ruler]
	if cul.government not in HEREDITARY:
		return
	var age := year - ruler.born
	if ruler.spouse == NOBODY and age >= grown and rng.random() < 0.4:
		var consort := new_figure(civ, "consort", year, rng.randint(grown, grown + 10), civ.capital)
		ruler.spouse = consort.id
		consort.spouse = ruler.id
	var fertile := maxf(8.0, 0.6 * span - grown)
	if alive(ruler.spouse) and grown <= age and age <= 0.6 * span and ruler.children.size() < 4 and rng.random() < minf(0.35, 6.0 / fertile):
		new_child(civ, year, 0, ruler, w.figures[ruler.spouse], ruler.dynasty)


func new_child(civ: Records.Realm, year: int, age: int, ruler: Records.Figure, consort: Records.Figure, dynasty: int) -> void:
	var child := new_figure(civ, "heir", year, age, civ.capital)
	child.dynasty = dynasty
	child.parents = [ruler.id, consort.id]
	ruler.children.append(child.id)
	consort.children.append(child.id)
	if dynasty != NOBODY:
		w.dynasties[dynasty].members.append(child.id)


const WANTED := {"warband": ["general"], "theocracy": ["priest", "prophet"], "magocracy": ["scholar"], "monarchy": ["general", "noble"],
	"clan": ["general", "noble"], "hive": ["noble"]}


func succession(civ: Records.Realm, year: int, forced: Records.Figure = null) -> void:
	var cul := culture(civ)
	var grown := adult(civ)
	var inherited: bool = cul.government in HEREDITARY
	var old: Records.Figure = w.figures[civ.ruler] if civ.ruler != NOBODY else null
	var heir := forced
	var how := "seizes power"
	var alive_now := living_of(civ)
	var born := func(f: Records.Figure) -> int: return f.born
	if heir == null and inherited and civ.dynasty != NOBODY:
		var dyn := w.dynasties[civ.dynasty]
		var kids := []
		for id: int in old.children if old else []:
			if alive(id) and w.figures[id].civ == civ.id:
				kids.append(w.figures[id])
		var claimants := Records.ordered(kids, born)
		if claimants.is_empty():
			claimants = Records.ordered(alive_now.filter(func(f: Records.Figure) -> bool: return f.dynasty == dyn.id and f.role != "consort"), born)
		if claimants:
			heir = claimants[0]
			how = "inherits the throne"
			var adults := claimants.filter(func(f: Records.Figure) -> bool: return year - f.born >= grown)
			if adults.size() >= 2 and rng.random() < 0.2:
				var a: Records.Figure = adults[0]
				var b: Records.Figure = adults[1]
				var first := rng.random() < 0.6
				heir = a if first else b
				var loser := b if first else a
				var cap := w.sites[civ.capital]
				cap.population = int(cap.population * 0.9)
				event(year, "succession_war", "%s and %s fight for the throne of %s; %s prevails." % [a.name, b.name, civ.name, heir.name], civ.id, cap.id,
					[a.id, b.id], NOBODY, NOBODY, NOBODY, "two heirs of age and one throne")
				die(loser, year, "slain in the succession strife against " + heir.name)
				strain(civ, 0.004, "the war between %s and %s for the throne" % [a.name, b.name])
				how = "wins the throne"
		else:
			end_dynasty(civ, year, "the line died out")
			event(year, "dynasty_end", "%s of %s dies out with %s." % [dyn.name, civ.name, old.name if old else "its last heir"], civ.id, civ.capital,
				[old.id] if old else [])
			civ.dynasty = NOBODY
			strain(civ, 0.003, "the end of " + dyn.name)
	if heir == null:
		var want: Array = WANTED.get(cul.government, [])
		var pool := alive_now.filter(func(f: Records.Figure) -> bool: return year - f.born >= grown and f.role != "consort" and (want.is_empty() or f.role in want))
		if pool:
			heir = Records.largest(pool, func(f: Records.Figure) -> float: return f.skill + 0.1 * f.renown)
		else:
			heir = new_figure(civ, "noble", year, rng.randint(grown + 5, grown + lifespan(civ) / 3), civ.capital)
		how = "takes the vacant throne" if inherited else "is chosen"
	heir.role = "ruler"
	heir.site = civ.capital
	heir.titles.append("%s of %s" % [cul.ruler_title, civ.name])
	civ.ruler = heir.id
	civ.rulers.append(heir.id)
	event(year, "succession", "%s %s and becomes %s of %s%s." % [heir.name, how, cul.ruler_title, civ.name,
		" as a child; a regent rules in their name" if year - heir.born < grown else ""], civ.id, civ.capital, [heir.id] + ([old.id] if old else []),
		NOBODY, NOBODY, NOBODY, how)
	if inherited:
		var age := year - heir.born
		if heir.children.is_empty() and age > grown + 4:
			# an heir who waited long for the throne already has a family; history fills it in now
			var consort: Records.Figure
			if heir.spouse != NOBODY:
				consort = w.figures[heir.spouse]
			else:
				consort = new_figure(civ, "consort", year, maxi(grown, age - rng.randint(0, 6)), civ.capital)
			heir.spouse = consort.id
			consort.spouse = heir.id
			for _k in range(rng.randint(0, 3)):
				var years := mini(rng.randint(0, age - grown), maxi(0, year - consort.born - grown))
				new_child(civ, year, years, heir, consort, civ.dynasty if heir.dynasty == civ.dynasty else NOBODY)
		if civ.dynasty == NOBODY:
			new_dynasty(civ, heir, year)
		elif heir.dynasty != civ.dynasty:
			end_dynasty(civ, year, "overthrown by " + heir.name)
			civ.dynasty = NOBODY
			new_dynasty(civ, heir, year)
		else:
			w.dynasties[civ.dynasty].rulers.append(heir.id)
	if old:
		for art in w.artifacts:
			if art.holder == old.id:
				if art.kind != "regalia" and rng.random() < 0.2:
					art.holder = NOBODY
					art.site = old.buried_at
					art.lost = true
					art.history.append([year, "buried with " + old.name])
				else:
					art.holder = heir.id
					art.history.append([year, "passed to " + heir.name])


# ------------------------------------------------------------- the years ----
func grow(civ: Records.Realm, _year: int) -> void:
	var boost := 1.1 if "ley_tapping" in civ.techs else 1.0
	var open := 0
	var sum := 0
	for id in civ.sites:
		var s := w.sites[id]
		var routes: int = routes_of[id].size()
		open += routes
		var cap: float = t.site_cap.get(s.kind, 1500) * (1 + 0.15 * routes) * boost
		s.population += int(s.population * 0.035 * (1 - s.population / cap)) + rng.randint(0, 2)
		s.peak_population = maxi(s.peak_population, s.population)
		sum += s.population
	civ.wealth += open
	civ.chances["collapse"] = civ.chances.get("collapse", 0.0) * 0.9
	civ.peak_population = maxi(civ.peak_population, sum)


func apply_tech(civ: Records.Realm, tech: Dictionary) -> void:
	civ.techs.append(tech.key)
	for k: String in tech.add:
		civ.chances[k] = civ.chances.get(k, 0.0) + tech.add[k]
	for k: String in tech.mul:
		civ.chances[k] = civ.chances.get(k, 1.0) * tech.mul[k]
	if tech.key == "masonry":
		for id in civ.sites:
			w.sites[id].defenses = mini(3, w.sites[id].defenses + 1)


## The realms a realm trades with.
func partners(civ: Records.Realm) -> Array:
	var out := {}
	for id in civ.sites:
		for r: int in routes_of[id]:
			var route := w.trade_routes[r]
			var other := w.sites[route.b if route.a == id else route.a].civ
			if other != NOBODY and other != civ.id:
				out[other] = true
	var ids := out.keys()
	ids.sort()
	return ids


func discover(civ: Records.Realm, year: int) -> void:
	var race: Dictionary = people_of[civ.race]
	var cul := culture(civ)
	var score := {"tech": race.tech, "magic": race.magic, "scholarship": cul.scholarship, "trade": cul.trade, "craft": cul.craft}
	var boost := (1.5 if "writing" in civ.techs else 1.0) * (1.3 if "scriptoria" in civ.techs else 1.0)
	var friends := partners(civ)
	for tech: Dictionary in t.techs:
		if tech.key in civ.techs or tech.needs.any(func(n: String) -> bool: return n not in civ.techs):
			continue
		if tech.key == "seafaring" and not civ.sites.any(func(id: int) -> bool: return coastal(tile_of(w.sites[id]))):
			continue
		var teacher: Records.Realm = null
		for id: int in friends:
			if tech.key in w.civilizations[id].techs:
				teacher = w.civilizations[id]
				break
		var p: float = tech.base * (0.4 + score[tech.affinity]) * boost * (3.0 if teacher else 1.0) * civ.chances.get(tech.key + "_urge", 1.0)
		if rng.random() < p:
			apply_tech(civ, tech)
			var text := "%s learn %s from the traders of %s." % [civ.name, tech.label.to_lower(), teacher.name] if teacher else "%s %s." % [civ.name, tech.text]
			event(year, "discovery", text, civ.id, civ.capital, [], teacher.id if teacher else NOBODY, NOBODY, NOBODY, tech.key)
			return


func expand(civ: Records.Realm, year: int) -> void:
	var race: Dictionary = people_of[civ.race]
	var cul := culture(civ)
	var sites := sites_of(civ)
	var sum := 0
	for s: Records.Site in sites:
		sum += s.population
	if sites.size() >= 30 or sum < 250 * sites.size() or rng.random() >= 0.09:
		return
	var home: Records.Site = rng.weighted(sites, sites.map(func(s: Records.Site) -> int: return s.population + 1))
	var best := []
	for _k in range(30):
		var x := posmod(home.x + rng.randint(-6, 6), _w)
		var y := home.y + rng.randint(-6, 6)
		if y < 0 or y >= _h:
			continue
		var tile := y * _w + x
		var free := true
		for n in neighbours(tile):
			if occupied.has(n / 2):
				free = false
				break
		if free:
			var option := [suitability(race, tile), x, y]
			if best.is_empty() or best < option:
				best = option
	if best.is_empty() or best[0] <= 1.0:
		return
	var tile: int = best[2] * _w + best[1]
	var here := cat(tile)
	var frontier := false
	for o in w.sites:
		if o.civ != NOBODY and o.civ != civ.id and o.ruined == NEVER and dist2(best[1], best[2], o.x, o.y) <= 36:
			frontier = true
			break
	var kind := "town"
	if (here in ["mountain", "hills"] or frontier) and rng.random() < 0.6:
		kind = "fortress"
	elif rng.random() < 0.02 + 0.12 * cul.piety:
		kind = "temple"
	var pop := rng.randint(30, 90)
	if home.population > 3 * pop:
		home.population -= pop
	var site := add_site(civ, kind, tile, year, pop, lang(civ).place(rng, here, kind))
	event(year, "settlement", "Settlers from %s found the %s %s (\"%s\")." % [home.name, kind, site.name, site.meaning], civ.id, site.id)


# ----------------------------------------------------------------- trade ----
func at_war(a: int, b: int) -> bool:
	for war in w.wars:
		if war.end == NEVER and war.between(a, b):
			return true
	return false


func close_route(route: Records.Route, year: int, cause: String) -> void:
	route.closed = year
	route.close_cause = cause
	routes_of[route.a].erase(route.id)
	routes_of[route.b].erase(route.id)
	linked.erase(pair(route.a, route.b))


func trade(civ: Records.Realm, year: int) -> void:
	if rng.random() >= civ.chances.trade * (0.3 + culture(civ).trade):
		return
	var a := w.sites[rng.choice(civ.sites)]
	var hated: Array = Tables.of("peoples").hated
	var best := -INF
	var b: Records.Site = null
	var ab := []
	var ba := []
	for s in w.sites:
		if s.ruined != NEVER or s.civ == NOBODY or s.id == a.id or sdist2(a, s) > 256 * reach ** 2 or linked.has(pair(a.id, s.id)) or at_war(civ.id, s.civ) \
				or civ.race + "|" + w.civilizations[s.civ].race in hated:
			continue
		var there := a.resources.filter(func(g: String) -> bool: return g not in s.resources)
		var back := s.resources.filter(func(g: String) -> bool: return g not in a.resources)
		if there and back:
			var score := there.size() + back.size() - sdist2(a, s) ** 0.5 / (4 * reach) + rng.random()
			if b == null or score > best:
				best = score
				b = s
				ab = there
				ba = back
	if b == null:
		return
	var other := w.civilizations[b.civ]
	var way := path(a, b, "seafaring" in civ.techs or "seafaring" in other.techs)
	if way.is_empty():
		return
	var route := Records.Route.new()
	route.id = w.trade_routes.size()
	route.a = a.id
	route.b = b.id
	route.opened = year
	route.goods_ab = ab.slice(0, 2)
	route.goods_ba = ba.slice(0, 2)
	route.path = way[0]
	route.cost = way[1]
	route.mode = way[2]
	w.trade_routes.append(route)
	routes_of[a.id].append(route.id)
	routes_of[b.id].append(route.id)
	linked[pair(a.id, b.id)] = true
	event(year, "trade_route", "%s begin to carry %s from %s to %s and %s back." % ["Ships" if route.mode == "sea" else "Caravans", ab[0], a.name, b.name, ba[0]],
		civ.id, a.id, [], other.id if other.id != civ.id else NOBODY)
	if other.id != civ.id:
		civ.relations[other.id] = civ.relations.get(other.id, 0) + 8
		other.relations[civ.id] = other.relations.get(civ.id, 0) + 8


# ----------------------------------------------------------------- faith ----
func convert_realm(civ: Records.Realm, year: int) -> void:
	var counts := {}
	for id in civ.sites:
		counts[w.sites[id].religion] = counts.get(w.sites[id].religion, 0) + 1
	var kinds := counts.keys()
	kinds.sort()
	var top: int = Records.largest(kinds, func(r: int) -> int: return counts[r])
	if top != civ.religion and counts[top] * 2 > civ.sites.size():
		var old := w.religions[civ.religion]
		civ.religion = top
		event(year, "state_conversion", "%s forsake %s and take up %s." % [civ.name, old.name, w.religions[top].name], civ.id, civ.capital, [], NOBODY, NOBODY, NOBODY,
			"most of the realm already kept the new faith")


func open_routes(civ: Records.Realm) -> Array:
	var out := []
	for id in civ.sites:
		out += routes_of[id]
	return out


func faith(civ: Records.Realm, year: int) -> void:
	var cul := culture(civ)
	var routes := open_routes(civ)
	if routes and rng.random() < 0.08 * (0.2 + cul.piety):
		var r := w.trade_routes[rng.choice(routes)]
		var mine := w.sites[r.a].civ == civ.id
		var from := w.sites[r.a if mine else r.b]
		var to := w.sites[r.b if mine else r.a]
		if from.religion != to.religion and from.religion != NOBODY:
			to.religion = from.religion
			event(year, "conversion", "Traders from %s bring %s to %s." % [from.name, w.religions[from.religion].name, to.name], civ.id, to.id, [],
				to.civ if to.civ != civ.id else NOBODY)
			convert_realm(w.civilizations[to.civ], year)
	var rel := w.religions[civ.religion]
	if year - rel.founded < 30 or rng.random() >= civ.chances.prophet * (0.3 + cul.piety):
		return
	var site := w.sites[rng.choice(civ.sites)]
	var prophet := new_figure(civ, "prophet", year, rng.randint(adult(civ), adult(civ) + lifespan(civ) / 3), site.id)
	var fresh: Array = t.tenets.filter(func(x: String) -> bool: return x not in rel.tenets)
	var tenet: String = rng.choice(fresh if fresh else t.tenets)
	if rng.random() < 0.5:
		rel.tenets.append(tenet)
		event(year, "reform", "%s preaches in %s that %s; %s takes it as law." % [prophet.name, site.name, tenet, rel.name], civ.id, site.id, [prophet.id])
		return
	var called := lang(civ).deity(rng, rng.choice(civ.domains))
	var one: String = rng.choice(civ.domains)
	var god := new_deity(called, [one, rng.choice(cul.spheres)])
	var fresh_faith := new_religion("The Way of " + god.name, [god.id] + rel.deities.slice(0, 1), year, civ.id)
	fresh_faith.origin_site = site.id
	fresh_faith.founder = prophet.id
	fresh_faith.parent = rel.id
	fresh_faith.tenets = [tenet]
	fresh_faith.holy_site = site.id
	for id in civ.sites:
		if id == site.id or (sdist2(w.sites[id], site) <= 25 and rng.random() < 0.6):
			w.sites[id].religion = fresh_faith.id
	var ruler := w.figures[civ.ruler]
	var proclaimed := "%s proclaims %s, %s, in %s" % [prophet.name, god.name, god.epithet, site.name]
	if "pious" in ruler.traits or "curious" in ruler.traits or rng.random() < 0.25:
		for id in civ.sites:
			if rng.random() < 0.7:
				w.sites[id].religion = fresh_faith.id
		civ.religion = fresh_faith.id
		event(year, "schism", "%s. %s embraces %s." % [proclaimed, ruler.name, fresh_faith.name], civ.id, site.id, [prophet.id, ruler.id],
			NOBODY, NOBODY, NOBODY, "the teaching that " + tenet)
		return
	event(year, "schism", "%s and breaks with %s. %s outlaws %s." % [proclaimed, rel.name, ruler.name, fresh_faith.name], civ.id, site.id, [prophet.id, ruler.id],
		NOBODY, NOBODY, NOBODY, "the teaching that " + tenet)
	strain(civ, 0.004, "the outlawing of " + fresh_faith.name)
	if rng.random() < 0.5:
		die(prophet, year, "killed as a heretic on the order of " + ruler.name)
		make_artifact(civ, year, site, "relic", false, null, prophet)


# ----------------------------------------------------------------- works ----
const STORIED := ["founding", "arrival", "battle", "conquest", "razing", "calamity", "plague", "schism", "succession_war"]


## A work of note. ``made``: an artisan of the realm is its maker; ``subject``: whose relic it is.
func make_artifact(civ: Records.Realm, year: int, site: Records.Site, kind: String = "", made: bool = true, holder: Records.Figure = null,
		subject: Records.Figure = null) -> void:
	var cul := culture(civ)
	if kind == "":
		var kinds: Array = cul.artifact_kinds.filter(func(k: String) -> bool: return k not in ["device", "relic", "regalia"])
		if kinds.is_empty():
			kinds = ["jewel"]
		kind = "device" if "ley_tapping" in civ.techs and rng.random() < 0.3 else rng.choice(kinds)
	var maker := notable(civ, "artisan", year, site.id, 0.5) if made else null
	var fine := site.resources.filter(func(g: String) -> bool: return g in t.fine)
	var material := "bone"
	if kind != "relic":
		if (kind == "device" or w.f.arcane_flux[tile_of(site)] > 60) and rng.random() < 0.6:
			material = rng.choice(t.arcane)
		elif kind in ["weapon", "armor"] and "steel" in civ.techs:
			material = "steel"
		else:
			material = rng.choice(fine) if fine else t.default_material.get(cul.material, "bronze")
	var hints := []
	for d: String in civ.domains:
		hints += Tables.of("peoples").spheres.get(d, [])
	var called := lang(civ).thing(rng, kind, hints)
	var powers := []
	if kind == "device":
		powers.append(rng.choice(t.device_powers))
	elif rng.random() < 0.25 + 0.6 * people_of[civ.race].magic:
		powers.append(t.powers[rng.choice(civ.domains)])
	var past := []
	for e in w.events:
		if e.civ == civ.id and e.kind in STORIED:
			past.append(e.id)
	var art := Records.Artifact.new()
	art.id = w.artifacts.size()
	art.name = called[0]
	art.meaning = called[1]
	art.kind = kind
	art.material = material
	art.made = year
	art.maker = maker.id if maker else NOBODY
	art.civ = civ.id
	art.site_made = site.id
	art.powers = powers
	art.depicts = rng.choice(past) if past and kind != "relic" else NOBODY
	art.holder = holder.id if holder else NOBODY
	art.site = NOBODY if holder else site.id
	w.artifacts.append(art)
	var text := ""
	if kind == "regalia":
		text = "The %s (\"%s\") is made of %s for the crowning of %s." % [art.name, art.meaning, material, holder.name]
	elif kind == "relic":
		text = "The followers of %s keep the %s (\"%s\") as a relic in %s." % [subject.name, art.name, art.meaning, site.name]
	else:
		text = "%s of %s completes the %s %s (\"%s\") in %s." % [maker.name, site.name, kind, art.name, art.meaning, material]
		maker.renown += 1
	art.history.append([year, "made in " + site.name])
	var who := []
	for f: Records.Figure in [maker, holder, subject]:
		if f:
			who.append(f.id)
	event(year, "artifact", text, civ.id, site.id, who, NOBODY, NOBODY, art.id)


## What a realm could write about: [form, kind of subject, subject, title].
func book_subjects(civ: Records.Realm) -> Array:
	var out := []
	var cap := w.sites[civ.capital]
	var founding: Variant = null
	for e in w.events:
		if e.civ == civ.id and e.kind in ["founding", "arrival"]:
			founding = e.id
			break
	out.append(["chronicle", "event", founding, "The Founding of " + cap.name])
	for war in w.wars:
		if war.end != NEVER and civ.id in [war.attacker, war.defender]:
			out.append(["chronicle", "war", war.id, war.name])
	for id in civ.rulers:
		if w.figures[id].died != NEVER:
			out.append(["biography", "figure", id, "The Life of " + w.figures[id].name])
	if alive(civ.ruler):
		out.append(["law code", "figure", civ.ruler, "The Laws of " + w.figures[civ.ruler].name])
	for key: String in civ.techs:
		out.append(["treatise", "tech", key, "On " + techs[key].label])
	for id: int in w.religions[civ.religion].deities:
		out.append(["hymnal", "deity", id, "Hymns to " + w.deities[id].name])
	for id: int in open_routes(civ):
		var r := w.trade_routes[id]
		out.append(["travelogue", "route", id, "The Road from %s to %s" % [w.sites[r.a].name, w.sites[r.b].name]])
	if civ.dynasty != NOBODY:
		out.append(["genealogy", "dynasty", civ.dynasty, "The Line of " + w.dynasties[civ.dynasty].name])
	for s in w.sites:
		if s.ruined != NEVER and s.civ == civ.id:
			out.append(["lament", "site", s.id, "The Fall of " + s.name])
	for f: Records.Figure in living_of(civ):
		if f.role == "general" and f.renown >= 2:
			out.append(["epic", "figure", f.id, "The Song of " + f.name])
	var vault := nearest_vault(cap.x, cap.y, 12)
	if vault and "ley_tapping" in civ.techs:
		out.append(["treatise", "site", vault.id, "On the Builders of " + vault.name])
	if "astronomy" in civ.techs:
		out.append(["prophecy", "event", null, "The Stars over " + cap.name])
	return out.filter(func(s: Array) -> bool: return not written[civ.id].has("%s|%s|%s" % s.slice(0, 3)))


func works(civ: Records.Realm, year: int) -> void:
	var cul := culture(civ)
	if rng.random() < civ.chances.artifact * (0.3 + cul.craft) * civ.sites.size() ** 0.5:
		make_artifact(civ, year, w.sites[rng.choice(civ.sites)])
	if "writing" in civ.techs and rng.random() < civ.chances.book * (0.2 + cul.scholarship):
		var subjects := book_subjects(civ)
		if subjects:
			var s: Array = rng.choice(subjects)
			written[civ.id]["%s|%s|%s" % s.slice(0, 3)] = true
			var author := notable(civ, "scholar", year)
			var site := w.sites[author.site if author.site in civ.sites else civ.capital]
			var word: String = rng.choice(Tables.of("peoples").quality + Tables.of("peoples").nature)
			var book := Records.Book.new()
			book.id = w.books.size()
			book.title = s[3]
			book.native_title = lang(civ).compound([word, "word"])[0]
			book.form = s[0]
			book.subject_kind = s[1]
			book.subject = s[2]
			book.author = author.id
			book.year = year
			book.civ = civ.id
			book.language = civ.language
			book.site_written = site.id
			book.copies = [site.id]
			w.books.append(book)
			author.renown += 1
			event(year, "book", "%s writes the %s \"%s\" (%s) in %s." % [author.name, book.form, book.title, book.native_title, site.name], civ.id, site.id, [author.id])
	if w.books and rng.random() < (0.15 if "scriptoria" in civ.techs else 0.03):
		var routes := open_routes(civ)
		if routes:
			var r := w.trade_routes[rng.choice(routes)]
			for way: Array in [[r.a, r.b], [r.b, r.a]]:
				var here := w.books.filter(func(b: Records.Book) -> bool: return way[0] in b.copies and way[1] not in b.copies)
				if here:
					rng.choice(here).copies.append(way[1])
					break
	if "ley_tapping" in civ.techs and rng.random() < 0.01:
		expedition(civ, year)


func expedition(civ: Records.Realm, year: int) -> void:
	var cap := w.sites[civ.capital]
	var vault := nearest_vault(cap.x, cap.y, 14)
	var art: Records.Artifact = null
	for a in w.artifacts:
		if vault and a.site == vault.id and a.lost:
			art = a
			break
	if art == null:
		return
	var leader := notable(civ, "scholar", year)
	var roll := rng.random()
	if roll < 0.55:
		var ruler := w.figures[civ.ruler]
		art.lost = false
		art.site = NOBODY
		art.holder = ruler.id
		art.history.append([year, "recovered from %s by %s" % [vault.name, leader.name]])
		leader.renown += 2
		event(year, "expedition", "%s leads an expedition into %s and returns with the %s (\"%s\") for %s." % [leader.name, vault.name, art.name, art.meaning, ruler.name],
			civ.id, vault.id, [leader.id, ruler.id], NOBODY, NOBODY, art.id)
	elif roll < 0.8:
		event(year, "expedition", "%s leads an expedition into %s. Nobody returns." % [leader.name, vault.name], civ.id, vault.id, [leader.id])
		die(leader, year, "lost in " + vault.name, vault.id)
	else:
		civ.chances.calamity += 0.004
		event(year, "expedition", "The expedition of %s wakes something in %s; the spirit veins of %s grow restless." % [leader.name, vault.name, civ.name],
			civ.id, vault.id, [leader.id])


# ------------------------------------------------------------------- war ----
func strength(civ: Records.Realm) -> float:
	return 1 + 0.15 * int("metallurgy" in civ.techs) + 0.2 * int("steel" in civ.techs) + 0.2 * int("ley_engines" in civ.techs)


func general(civ: Records.Realm, year: int) -> Records.Figure:
	var pool := living_of(civ).filter(func(f: Records.Figure) -> bool: return f.role == "general")
	return Records.largest(pool, func(f: Records.Figure) -> float: return f.skill) if pool else notable(civ, "general", year, civ.capital, 0)


## The two closest sites of two realms: [distance squared, site, site], or nothing.
func nearest_pair(a: Records.Realm, b: Records.Realm) -> Array:
	var best := []
	for s in a.sites:
		for o in b.sites:
			var row := [sdist2(w.sites[s], w.sites[o]), s, o]
			if best.is_empty() or row < best:
				best = row
	return best


func declare(civ: Records.Realm, year: int) -> void:
	var race: Dictionary = people_of[civ.race]
	if year - civ.founded <= 20 or rng.random() >= civ.chances.war * race.aggression:
		return
	var options := []
	for other in w.civilizations:
		if other.id == civ.id or other.fallen != NEVER or year - other.founded <= 20 or truce.get(pair(civ.id, other.id), 0) > year or at_war(civ.id, other.id):
			continue
		var near := nearest_pair(civ, other)
		if near.is_empty() or near[0] > 196 * reach ** 2:
			continue
		var standing: int = civ.relations.get(other.id, 0)
		if standing > 20 and race.aggression < 0.8:
			continue
		var holy: bool = civ.religion != other.religion and culture(civ).piety >= 0.6
		var relic: Records.Artifact = null
		for a in w.artifacts:
			if a.civ == civ.id and a.kind != "relic" and ((a.holder != NOBODY and w.figures[a.holder].civ == other.id) or a.site in other.sites):
				relic = a
				break
		options.append([1 + maxi(0, -standing) / 10.0 + 2 * int(holy) + 2 * int(relic != null), other, near, holy, relic, standing])
	if options.is_empty():
		return
	var pick: Array = rng.weighted(options, options.map(func(o: Array) -> float: return o[0]))
	var enemy: Records.Realm = pick[1]
	var near: Array = pick[2]
	var relic: Records.Artifact = pick[4]
	var standing: int = pick[5]
	var border := w.sites[near[2]]
	var adj := Language.capital(rng.choice(Tables.of("peoples").quality))
	var causes := []
	if race.aggression >= 0.5:
		causes = [["plunder", "for plunder and glory", "The %s War" % adj]]
	else:
		var goods := w.sites[near[1]].resources
		var good: String = goods[0] if goods else "grain"
		causes = [["trade", rng.choice(["over tolls on the %s trade" % good, "after its envoys were turned away", "over the %s of the borderlands" % good]), "The %s War" % adj]]
	if relic:
		causes = [["relic", "to reclaim the " + relic.name, "The War of the " + relic.meaning]]
	elif pick[3]:
		var god := w.deities[w.religions[enemy.religion].deities[0]]
		causes.append(["holy", "to cast down the worship of " + god.name, "The %s Crusade" % god.name])
	if standing < -15:
		causes.append(["grudge", "to avenge old defeats", "The %s Feud" % adj])
	if near[0] <= 36:
		causes.append(["border", "over the border at " + border.name, "The %s War" % border.name])
	var cause: Array = rng.choice(causes)
	var war := Records.War.new()
	war.id = w.wars.size()
	war.name = cause[2]
	if w.wars.any(func(x: Records.War) -> bool: return x.name == cause[2]):
		war.name += " of %d" % year
	war.attacker = civ.id
	war.defender = enemy.id
	war.start = year
	war.cause = cause[1]
	w.wars.append(war)
	var fierce: bool = race.aggression >= 0.7 and cause[0] != "border"          # wars of conquest are fought to the end
	war.wins = {civ.id: 0, enemy.id: 0}
	war.length = rng.randint(3, 12) * (2 if fierce else 1)
	war.margin = 6 if fierce else 3
	for r in w.trade_routes:
		if r.closed == NEVER and war.between(w.sites[r.a].civ, w.sites[r.b].civ):
			close_route(r, year, war.name)
	civ.relations[enemy.id] = standing - 30
	enemy.relations[civ.id] = enemy.relations.get(civ.id, 0) - 30
	var ruler := w.figures[civ.ruler]
	event(year, "war_declared", "%s of %s goes to war against %s %s. It is remembered as %s." % [ruler.name, civ.name, enemy.name, war.cause, war.name],
		civ.id, border.id, [ruler.id], enemy.id, war.id, NOBODY, war.cause)


## Works that lie in a taken place are carried off by the victor. Returns the first of them.
func loot(site: Records.Site, by: Records.Realm, year: int, chance: float) -> Records.Artifact:
	var first: Records.Artifact = null
	for art in w.artifacts:
		if art.site == site.id and art.holder == NOBODY and not art.lost and rng.random() < chance:
			art.site = NOBODY
			art.holder = by.ruler
			art.history.append([year, "taken from %s by %s" % [site.name, by.name]])
			if first == null:
				first = art
	return first


func crowd(civ: Records.Realm) -> int:
	var sum := 0
	for id in civ.sites:
		sum += w.sites[id].population
	return sum


func campaign(war: Records.War, year: int) -> void:
	var a := w.civilizations[war.attacker]
	var d := w.civilizations[war.defender]
	if rng.random() < 0.35:
		a = w.civilizations[war.defender]
		d = w.civilizations[war.attacker]
	var near := nearest_pair(a, d) if rng.random() >= 0.25 else []
	if near and near[0] <= 324 * reach ** 2:
		var base := w.sites[near[1]]
		var target := w.sites[near[2]]
		for id in d.sites:                                  # sometimes another settlement in reach is the prize
			if id != target.id and sdist2(base, w.sites[id]) <= near[0] * 2.5 and rng.random() < 0.3:
				target = w.sites[id]
		var gen := general(a, year)
		var dgen := general(d, year)
		var att := (base.population * 0.6 + 0.15 * crowd(a)) * strength(a) * (0.8 + 0.4 * gen.skill) * rng.uniform(0.6, 1.4)
		var walls := 1 + 0.35 * target.defenses * (0.5 if "siegecraft" in a.techs else 1.0)
		var dfn := (target.population * 0.8 + 0.1 * crowd(d)) * strength(d) * walls * (0.8 + 0.4 * dgen.skill) * rng.uniform(0.7, 1.3)
		var ratio := att / maxf(dfn, 1.0)
		var figs := [gen.id, dgen.id]
		var e: Records.Event
		if ratio < 1.0:
			base.population = int(base.population * rng.uniform(0.8, 0.92))
			e = event(year, "battle", "%s leads %s against %s and is driven off by %s." % [gen.name, a.name, target.name, dgen.name], a.id, target.id, figs, d.id, war.id)
			war.wins[d.id] += 1
			dgen.renown += 1
			if rng.random() < 0.12:
				die(gen, year, "slain before the walls of " + target.name, target.id)
		else:
			war.wins[a.id] += 1
			gen.renown += 1
			if gen.renown == 3:
				gen.titles.append("the " + Language.capital(rng.choice(Tables.of("peoples").quality)))
			if ratio > 1.8 and people_of[a.race].aggression >= 0.6 and rng.random() < 0.45:
				var taken := loot(target, a, year, 0.5)
				e = event(year, "razing", "%s of %s razes %s of %s%s." % [gen.name, a.name, target.name, d.name, " and carries off the " + taken.name if taken else ""],
					a.id, target.id, figs, d.id, war.id, taken.id if taken else NOBODY)
				ruin(target, year, "razed", "razed by %s in %s" % [a.name, war.name])
			elif ratio > 1.25:
				e = conquer(target, a, d, year, war, gen)
			else:
				target.population = int(target.population * rng.uniform(0.7, 0.85))
				var tribute := mini(d.wealth, 5 + d.wealth / 4)
				d.wealth -= tribute
				a.wealth += tribute
				var taken := loot(target, a, year, 0.35)
				e = event(year, "pillage", "%s of %s sacks %s%s." % [gen.name, a.name, target.name, " and carries off the " + taken.name if taken else ""],
					a.id, target.id, figs, d.id, war.id, taken.id if taken else NOBODY)
		war.battles.append(e.id)
	if war.end != NEVER:
		return
	var wa: int = war.wins[war.attacker]
	var wd: int = war.wins[war.defender]
	if year - war.start >= war.length or absi(wa - wd) >= war.margin:
		end_war(war, year, NOBODY if wa == wd else war.attacker if wa > wd else war.defender)


func end_war(war: Records.War, year: int, winner: int, note: String = "") -> void:
	var a := w.civilizations[war.attacker]
	var d := w.civilizations[war.defender]
	war.end = year
	truce[pair(a.id, d.id)] = year + rng.randint(10, 25)
	if note:
		war.outcome = note
		return
	var text := "%s and %s end %s with neither the victor." % [a.name, d.name, war.name]
	war.outcome = "stalemate"
	if winner != NOBODY:
		var won := w.civilizations[winner]
		var loser := d if winner == a.id else a
		var tribute := loser.wealth / 3
		loser.wealth -= tribute
		won.wealth += tribute
		loser.relations[winner] = loser.relations.get(winner, 0) - 15
		war.outcome = "victory of " + won.name
		strain(loser, 0.005, "defeat in " + war.name)
		text = "%s sue for peace and pay tribute to %s; %s ends." % [loser.name, won.name, war.name]
	event(year, "peace", text, a.id, NOBODY, [], d.id, war.id)


func hand_over(site: Records.Site, from: Records.Realm, to: Records.Realm, year: int) -> void:
	from.sites.erase(site.id)
	to.sites.append(site.id)
	site.civ = to.id
	site.owners.append([year, to.id])


func conquer(site: Records.Site, by: Records.Realm, old: Records.Realm, year: int, war: Records.War, gen: Records.Figure) -> Records.Event:
	var was_capital := old.capital == site.id
	var taken := loot(site, by, year, 0.7)
	var e := event(year, "conquest", "%s takes %s from %s for %s%s." % [gen.name, site.name, old.name, by.name, " and seizes the " + taken.name if taken else ""],
		by.id, site.id, [gen.id], old.id, war.id, taken.id if taken else NOBODY)
	hand_over(site, old, by, year)
	site.population = int(site.population * 0.7)
	if site.kind == "capital":
		site.kind = "town"
	for f: Records.Figure in living_of(old):
		if f.site == site.id:
			if f.id == old.ruler and rng.random() < 0.5:
				die(f, year, "slain at the fall of " + site.name, site.id)
			elif old.sites:
				f.site = old.sites[0]
	if was_capital and old.sites and old.sites.size() * 3 <= by.sites.size():
		var rest := sites_of(old)
		for s: Records.Site in rest:                        # the remnant yields once the capital is lost
			hand_over(s, old, by, year)
		event(year, "annexation", "With %s lost, the last %d settlements of %s swear fealty to %s." % [site.name, rest.size(), old.name, by.name],
			by.id, site.id, [], old.id, war.id)
	if old.sites.is_empty():
		fall(old, year, "conquered by " + by.name, site, by)
	elif was_capital:
		move_capital(old, year)
		if not alive(old.ruler):
			succession(old, year)
	return e


static func by_people(s: Records.Site) -> int:
	return s.population


func move_capital(civ: Records.Realm, year: int) -> void:
	var fresh: Records.Site = Records.largest(sites_of(civ), by_people)
	fresh.kind = "capital"
	civ.capital = fresh.id
	fresh.defenses = maxi(fresh.defenses, 1)
	if alive(civ.ruler):
		w.figures[civ.ruler].site = fresh.id
	event(year, "capital_moved", "The court of %s moves to %s." % [civ.name, fresh.name], civ.id, fresh.id)
	strain(civ, 0.006, "the loss of the old capital")


func wars(civ: Records.Realm, year: int) -> void:
	for war in w.wars:
		if war.end == NEVER and war.attacker == civ.id:
			campaign(war, year)
	if civ.fallen == NEVER and not w.wars.any(func(x: Records.War) -> bool: return x.end == NEVER and civ.id in [x.attacker, x.defender]):
		declare(civ, year)


# ------------------------------------------------------------------ ruin ----
func ruin(site: Records.Site, year: int, cause: String, text: String) -> void:
	var civ := w.civilizations[site.civ]
	var was_capital := civ.capital == site.id
	if site.kind != "ruin":
		site.original_kind = site.kind
	site.ruined = year
	site.kind = "ruin"
	site.population = 0
	site.ruin_cause = cause
	site.notes = (site.notes + "; " if site.notes else "") + text
	for id: int in routes_of[site.id].duplicate():
		close_route(w.trade_routes[id], year, site.name + " fell")
	civ.sites.erase(site.id)
	for art in w.artifacts:
		if art.site == site.id and art.holder == NOBODY and not art.lost:
			art.lost = true
			art.history.append([year, "lost in the ruin of " + site.name])
	if cause in ["razed", "arcane_surge", "eruption"]:
		for book in w.books:
			if site.id in book.copies and rng.random() < 0.5:
				book.copies.erase(site.id)
	for f: Records.Figure in living_of(civ):
		if f.site == site.id:
			if cause in SUDDEN and rng.random() < 0.4:
				die(f, year, "killed when %s fell" % site.name, site.id)
			elif civ.sites:
				f.site = civ.sites[0]
	if civ.sites.is_empty():
		fall(civ, year, text, site)
		return
	if was_capital:
		move_capital(civ, year)
	if not alive(civ.ruler):
		succession(civ, year)


func fall(civ: Records.Realm, year: int, cause: String, site: Records.Site, victor: Records.Realm = null) -> void:
	civ.fallen = year
	civ.fall_cause = cause
	event(year, "fall", "%s are no more: %s." % [civ.name, cause], civ.id, site.id, [], victor.id if victor else NOBODY, NOBODY, NOBODY, cause)
	if civ.dynasty != NOBODY:
		end_dynasty(civ, year, "the fall of " + civ.name)
	for art in w.artifacts:
		if art.holder != NOBODY and w.figures[art.holder].civ == civ.id:
			if victor:
				art.holder = victor.ruler
				art.history.append([year, "seized by %s at the fall of %s" % [victor.name, civ.name]])
			else:
				art.holder = NOBODY
				art.site = site.id
				art.lost = true
				art.history.append([year, "lost in the ruin of " + site.name])
	for f: Records.Figure in living_of(civ):
		f.titles.append("exile")
	living[civ.id] = []
	for war in w.wars:
		if war.end == NEVER and civ.id in [war.attacker, war.defender]:
			var other := w.civilizations[war.defender if war.attacker == civ.id else war.attacker]
			end_war(war, year, NOBODY, "%s fell; victory of %s" % [civ.name, other.name] if victor else civ.name + " fell")


# ---------------------------------------------------------------- unrest ----
## A new realm of the same people on part of the land of the old one.
func successor(parent: Records.Realm, sites: Array, year: int, leader: Records.Figure) -> Array:
	var cul := culture(parent)
	var civ := new_realm(people_of[parent.race], year)
	civ.origin = parent.origin
	civ.language = parent.language
	civ.government = parent.government
	civ.ruler_title = parent.ruler_title
	var faiths := sites.map(func(s: Records.Site) -> int: return s.religion)
	var kinds := Records.unique(faiths)
	kinds.sort()
	civ.religion = Records.largest(kinds, func(r: int) -> int: return faiths.count(r))
	civ.domains = parent.domains.duplicate()
	civ.techs = parent.techs.duplicate()
	civ.chances = parent.chances.duplicate()
	civ.chances["collapse"] = 0.0
	w.civilizations.append(civ)
	living[civ.id] = []
	written[civ.id] = written[parent.id].duplicate()
	for s: Records.Site in sites:
		hand_over(s, parent, civ, year)
	var cap: Records.Site = Records.largest(sites, by_people)
	cap.kind = "capital"
	cap.defenses = maxi(1, cap.defenses)
	civ.capital = cap.id
	if leader == null or leader.died != NEVER:
		leader = new_figure(parent, "general", year, rng.randint(adult(civ) + 5, adult(civ) + lifespan(civ) / 3), cap.id)
	leader.site = cap.id
	for f: Records.Figure in living_of(parent):
		if f.id == leader.id or (f.site in civ.sites and f.id != parent.ruler):
			living[parent.id].erase(f.id)
			living[civ.id].append(f.id)
			f.civ = civ.id
	leader.role = "ruler"
	leader.dynasty = NOBODY
	leader.titles.append("%s of %s" % [cul.ruler_title, civ.name])
	civ.ruler = leader.id
	civ.rulers = [leader.id]
	first_opinions(civ)
	civ.relations[parent.id] = -25
	parent.relations[civ.id] = -25
	return [civ, leader, cap]


func unrest(civ: Records.Realm, year: int) -> void:
	if year - civ.founded <= 60 or civ.sites.size() < 3 or rng.random() >= civ.chances.get("collapse", 0.0):
		return
	var cul := culture(civ)
	civ.chances["collapse"] = 0.0
	var reason: String = strain_reason.get(civ.id, "years of misrule")
	var sites := sites_of(civ)
	var cap := w.sites[civ.capital]
	var rebel: Records.Site = Records.largest(sites.filter(func(s: Records.Site) -> bool: return s.id != cap.id), by_people)
	var sides := [[], []]                                   # those nearer to the rebels, and those that stay
	for s: Records.Site in sites:
		sides[0 if s.id != cap.id and sdist2(s, rebel) <= sdist2(s, cap) else 1].append(s)
	var pool := living_of(civ).filter(func(f: Records.Figure) -> bool: return f.role in ["general", "noble", "heir"] and year - f.born >= adult(civ))
	var leader: Records.Figure = Records.largest(pool, func(f: Records.Figure) -> float: return f.skill)
	for s: Records.Site in sites:
		s.population = int(s.population * rng.uniform(0.85, 0.95))
	if sites.size() > 4:
		var small := Records.ordered(sites.filter(func(s: Records.Site) -> bool: return s.id != cap.id and s.id != rebel.id), by_people)
		for s: Records.Site in small.slice(0, rng.randint(0, 2)):
			event(year, "razing", "%s is sacked and burned as %s turn on each other." % [s.name, civ.name], civ.id, s.id, [], NOBODY, NOBODY, NOBODY, reason)
			ruin(s, year, "razed", "sacked in the civil war of %d" % year)
			sides[0].erase(s)
			sides[1].erase(s)
	if rng.random() < 0.5:
		var n: int = sides[0].size()
		var b := successor(civ, sides[0], year, leader)
		event(year, "secession", "After %s, %s and %d other settlements break from %s and form %s under %s." % [reason, b[2].name, n - 1, civ.name, b[0].name, b[1].name],
			b[0].id, b[2].id, [b[1].id], civ.id, NOBODY, NOBODY, reason)
		if cul.government in HEREDITARY:
			new_dynasty(b[0], b[1], year)
		return
	var ruler := w.figures[civ.ruler]
	event(year, "collapse", "After %s, %s break apart in civil war." % [reason, civ.name], civ.id, cap.id, [ruler.id], NOBODY, NOBODY, NOBODY, reason)
	die(ruler, year, "slain in the civil war", cap.id)
	var heirs := []
	for k in range(2):
		var b := successor(civ, sides[k], year, leader if k == 0 else null)
		heirs.append(b)
		event(year, "successor_state", "%s is raised as %s of %s in %s." % [b[1].name, cul.ruler_title, b[0].name, b[2].name], b[0].id, b[2].id, [b[1].id], civ.id)
	for art in w.artifacts:
		if art.holder == ruler.id:
			art.holder = heirs[1][1].id
			art.history.append([year, "taken up by %s of %s" % [heirs[1][1].name, heirs[1][0].name]])
	heirs[0][0].relations[heirs[1][0].id] = -25
	heirs[1][0].relations[heirs[0][0].id] = -25
	fall(civ, year, "broke apart in civil war after " + reason, cap)
	if cul.government in HEREDITARY:
		for b: Array in heirs:
			new_dynasty(b[0], b[1], year)


# ------------------------------------------------------------- disasters ----
## Fewer people; a small settlement that is emptied becomes a ruin.
func hit(site: Records.Site, year: int, loss: float, cause: String = "", text: String = "") -> void:
	site.population = int(site.population * (1 - loss))
	if cause and site.population < 25 and w.civilizations[site.civ].capital != site.id:
		ruin(site, year, cause, text)


func plague(civ: Records.Realm, year: int, routes: int) -> void:
	var sites := sites_of(civ)
	var start: Records.Site = rng.weighted(sites, sites.map(func(s: Records.Site) -> int: return 1 + routes_of[s.id].size()))
	var word := Language.capital(lang(civ).word(rng))
	var name := "he %s %s" % [word, rng.choice(t.ailments)]
	var sick := [start.id]
	var edge := [start.id]
	while edge and sick.size() < 12:
		var id: int = edge.pop_front()
		for r: int in routes_of[id]:
			var route := w.trade_routes[r]
			var other := route.b if route.a == id else route.a
			if other not in sick and rng.random() < 0.6:
				sick.append(other)
				edge.append(other)
	var far := ""
	if sick.size() == 2:
		far = " and travels the trade roads to one other settlement"
	elif sick.size() > 2:
		far = " and travels the trade roads to %d other settlements" % (sick.size() - 1)
	event(year, "plague", "T%s breaks out in %s%s." % [name, start.name, far], civ.id, start.id, [], NOBODY, NOBODY, NOBODY, "carried by traders" if routes else "")
	civ.chances.plague *= 0.7
	strain(civ, 0.002, "t" + name)
	for id: int in sick:
		var s := w.sites[id]
		if s.ruined != NEVER:
			continue
		var owner := w.civilizations[s.civ]
		for f: Records.Figure in living_of(owner):
			if f.site == id and rng.random() < 0.12:
				die(f, year, "t" + name)
		if owner.fallen == NEVER and not alive(owner.ruler):
			succession(owner, year)
		hit(s, year, rng.uniform(0.15, 0.45) * owner.chances.plague_deaths, "plague", "emptied by t" + name)


func calamity(civ: Records.Realm, year: int) -> void:
	var hot := sites_of(civ).filter(func(s: Records.Site) -> bool: return w.f.arcane_flux[tile_of(s)] > 45)
	if hot.is_empty():
		return
	var s: Records.Site = rng.weighted(hot, hot.map(func(x: Records.Site) -> float: return w.f.arcane_flux[tile_of(x)]))
	var engines := "ley_engines" in civ.techs
	var named := "spirit engines" if engines else "vein taps"
	var severity: float = rng.random() * w.f.arcane_flux[tile_of(s)] / 100 * (1.6 if engines else 1.0)
	civ.chances.calamity *= 0.6
	civ.chances["warding_urge"] = 3.0
	var cause := "the %s drew too deep" % named
	if severity > 0.45:
		event(year, "calamity", "The %s of %s tear free; a surge of wild magic destroys the %s." % [named, s.name, s.kind], civ.id, s.id, [], NOBODY, NOBODY, NOBODY, cause)
		ruin(s, year, "arcane_surge", "destroyed by an arcane surge from its own " + named)
	else:
		event(year, "surge", "The %s of %s falter and wild magic scars the %s." % [named, s.name, s.kind], civ.id, s.id, [], NOBODY, NOBODY, NOBODY, cause)
		hit(s, year, rng.uniform(0.1, 0.3))


## A site of the realm that ``fits``, or nothing.
func one_of(civ: Records.Realm, fits: Callable) -> Records.Site:
	var pool := sites_of(civ).filter(fits)
	return rng.choice(pool) if pool else null


func disasters(civ: Records.Realm, year: int) -> void:
	var routes := open_routes(civ).size()
	if rng.random() < civ.chances.plague * (1 + 0.2 * routes ** 0.5):
		plague(civ, year, routes)
	if civ.fallen == NEVER and rng.random() < civ.chances.famine:
		var focus := w.sites[rng.choice(civ.sites)]
		var why: String = rng.choice(["three dry summers", "a year without summer", "blight in the fields", "locusts"])
		event(year, "famine", "Famine strikes the lands around %s after %s." % [focus.name, why], civ.id, focus.id, [], NOBODY, NOBODY, NOBODY, why)
		strain(civ, 0.002, "the famine of %d" % year)
		for s: Records.Site in sites_of(civ):
			if sdist2(s, focus) <= 64:
				hit(s, year, rng.uniform(0.1, 0.25), "famine", "abandoned in the famine of %d" % year)
	var surge: float = civ.chances.calamity * civ.chances.calamity_ward
	if civ.fallen == NEVER and year - civ.founded > 25 and rng.random() < surge:
		calamity(civ, year)
	if civ.fallen == NEVER and rng.random() < 0.007:
		var s := one_of(civ, func(x: Records.Site) -> bool: return w.f.stress[tile_of(x)] >= stress_high)
		if s:
			s.defenses = maxi(0, s.defenses - 1)
			event(year, "earthquake", "The earth shakes under %s." % s.name, civ.id, s.id)
			if culture(civ).architecture in ["hall", "warren", "tower"] and civ.capital != s.id and rng.random() < 0.25:
				ruin(s, year, "earthquake", "brought down by an earthquake")
			else:
				hit(s, year, 0.15)
	if civ.fallen == NEVER and rng.random() < 0.007:
		var s := one_of(civ, func(x: Records.Site) -> bool: return river(tile_of(x)) or coastal(tile_of(x)))
		if s:
			event(year, "flood", "%s floods %s." % ["The river" if river(tile_of(s)) else "The sea", s.name], civ.id, s.id)
			if civ.capital != s.id and s.population < 400 and rng.random() < 0.3:
				ruin(s, year, "flood", "drowned by a flood and never rebuilt")
			else:
				hit(s, year, 0.12)
	if civ.fallen == NEVER and rng.random() < 0.007:
		var s := one_of(civ, func(x: Records.Site) -> bool: return w.f.savagery[tile_of(x)] > 55)
		if s:
			event(year, "beast_attack", "Beasts from the wilds fall upon %s." % s.name, civ.id, s.id)
			if civ.capital != s.id and s.population < 300 and rng.random() < 0.35:
				ruin(s, year, "beast", "overrun by beasts from the wilds")
			else:
				hit(s, year, 0.1)
	if civ.fallen == NEVER:
		for s: Records.Site in sites_of(civ):
			if s.population < 20 and civ.capital != s.id:
				ruin(s, year, "abandoned", "abandoned by its last dwellers")


func eruptions(year: int) -> void:
	for v in w.volcanoes:
		if rng.random() >= 0.003:
			continue
		var near := w.sites.filter(func(s: Records.Site) -> bool: return s.lives() and dist2(s.x, s.y, v.x, v.y) <= 4)
		if near.is_empty():
			continue
		event(year, "eruption", "%s erupts above %s." % [v.name, near[0].name], near[0].civ, near[0].id)
		for s: Records.Site in near:
			if dist2(s.x, s.y, v.x, v.y) <= 2 and rng.random() < 0.6:
				ruin(s, year, "eruption", "buried by the eruption of " + v.name)
			else:
				hit(s, year, 0.4)


# ------------------------------------------------------------------- run ----
func play() -> void:
	precursors()
	plan_foundings()
	var steps: Array[Callable] = [grow, people, discover, expand, trade, faith, works, wars, disasters, unrest]
	for year in range(1, YEARS + 1):
		for race: Dictionary in plan.get(year, []):
			found(race, year)
		eruptions(year)
		for civ: Records.Realm in w.civilizations.duplicate():
			for step in steps:
				if civ.fallen == NEVER:
					step.call(civ, year)
	if w.civilizations and w.civilizations.all(func(c: Records.Realm) -> bool: return c.fallen != NEVER):
		# no world without a living people: the survivors of the last realm gather once more
		var last: Records.Realm = Records.largest(w.civilizations, func(c: Records.Realm) -> Array: return [c.fallen, c.id])
		found(people_of[last.race], YEARS)
	for civ in w.civilizations:
		civ.population = crowd(civ)
	for s in w.sites:
		if s.ruined == NEVER and s.religion != NOBODY:
			w.religions[s.religion].sites += 1
	for book in w.books:
		book.destroyed = book.copies.is_empty()
		book.lost = not book.copies.any(func(id: int) -> bool: return w.sites[id].ruined == NEVER)
