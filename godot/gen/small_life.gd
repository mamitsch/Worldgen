class_name SmallLife
extends RefCounted
## Mice, small birds, butterflies and whatever crawls, hums and hops. Only in the Godot game, see ``data/small.json``.
##
## They are no ``Life.Being``: they do not hunt, flee or fight, and they stay where they are until somebody strikes at them. One stroke decides, see
## ``strike``: they are hit and die, or they get away and are gone. Of a swarm some may be hit, never all. That teaches nothing and brings no
## experience, but now and then bait or a reagent is left, see ``SmallGame``.
##
## Whether anybody is on a patch of the land depends on the seed, the patch and the time alone, so there is nothing to save but where they are gone.
## At nightfall and in the morning others come.

const PATCH := 16                       # columns a side
const AROUND := 2                       # patches on each side of the party's own that are looked after
const SHARE := {true: 0.30, false: 0.42}      # of the patches with somebody on them, by night and by day
const COLD := 0.5                       # ... of that in freezing land
const WATER := 3                        # columns from the water at most, for those who live by it
const SWARM := 3                        # and more are never all hit
const CARE := 1.25                      # so much likelier one that was caught alive leaves something
const NUMBERS := ["no", "a", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


class Group:
	var key := ""
	var kind := {}
	var at := Vector2i.ZERO             # as the map counts columns
	var many := 1
	var hits: Array[bool] = []          # who was hit, once somebody has struck at them

	func struck() -> bool:
		return not hits.is_empty()


var groups := {}                        # patch of the map -> Group, or null where nobody is
var gone := {}                          # keys of those that were hit or got away, of the present day or night
var _w: World
var _time := -1


func _init(world: World) -> void:
	_w = world


func load_from(kept: Array) -> void:
	for key: String in kept:
		gone[key] = true


## Which day or night it is, counted through; the days are the odd ones.
static func time_of(minutes: int) -> int:
	return (minutes + 180) / 1440 * 2 + int((minutes + 180) % 1440 >= 480)


## Looks after the patches around the party. Costs next to nothing where nothing has changed.
func tend(land: LandView, minutes: int) -> void:
	if land.depth:
		groups.clear()
		return
	var time := time_of(minutes)
	if time != _time:
		_time = time
		groups.clear()
		for key: String in gone.keys():
			if int(key.get_slice(" ", 2)) != time:
				gone.erase(key)
	var here := Vector2i(floori(float(land.party.x) / PATCH), floori(float(land.party.y) / PATCH))
	var around := _w.voxels() / PATCH
	for p: Vector2i in groups.keys():
		if absi(posmod(p.x - here.x + around / 2, around) - around / 2) > AROUND + 1 or absi(p.y - here.y) > AROUND + 1:
			groups.erase(p)
	for y in range(here.y - AROUND, here.y + AROUND + 1):
		for x in range(here.x - AROUND, here.x + AROUND + 1):
			var p := Vector2i(posmod(x, around), y)
			if not groups.has(p) and land.has_ground(LandView.chunk_of(Vector2i(x, y) * PATCH)):
				groups[p] = _settle(land, Vector2i(x, y), p)
				return                                       # one a frame


func _settle(land: LandView, patch: Vector2i, p: Vector2i) -> Group:
	var key := "%d %d %d" % [p.x, p.y, _time]
	if gone.has(key):
		return null
	var rng := Lattice.rng(["small", _w.seed_value, p.x, p.y, _time])
	var tile := p.y * PATCH / World.TILE * _w.w + p.x * PATCH / World.TILE
	var warm: float = _w.f.temperature[tile]
	if rng.random() > SHARE[_time % 2 == 0] * (COLD if warm < 0 else 1.0):
		return null
	var at := patch * PATCH + Vector2i(rng.randint(1, PATCH - 2), rng.randint(1, PATCH - 2))
	var tries := 0
	while not _fits(land, at):
		tries += 1
		if tries == 6:
			return null
		at = patch * PATCH + Vector2i(rng.randint(1, PATCH - 2), rng.randint(1, PATCH - 2))
	var home := "town" if _w.layout.sites_on(p * PATCH / World.CHUNK) else Biomes.KEYS[_w.f.biome[tile]]
	var wet := _by_water(land, at)
	var kinds := kinds_for(home, warm, _time % 2 == 0, wet)
	if kinds.is_empty():
		return null
	var g := Group.new()
	g.key = key
	g.kind = rng.weighted(kinds, kinds.map(func(k: Dictionary) -> int: return int(k.weight)))
	g.many = rng.randint(int(g.kind.group[0]), int(g.kind.group[1]))
	g.at = Vector2i(posmod(at.x, _w.voxels()), at.y)
	return g


## Who can be met there. ``home``: a kind of land, or "town".
static func kinds_for(home: String, warm: float, night: bool, by_water: bool) -> Array:
	return Tables.of("small").filter(func(k: Dictionary) -> bool:
		return home in k.habitats and k.when != ("day" if night else "night") and k.temp[0] <= warm and warm <= k.temp[1] and (by_water or not k.get("water", false)))


## On dry open ground, and not where a tap is meant for a plant.
func _fits(land: LandView, at: Vector2i) -> bool:
	var col := land.column(at)
	if col.is_empty() or col[0].wet[col[1]]:
		return false
	var st := _w.layout.at(posmod(at.x, _w.voxels()), at.y, 0)
	if st and st.kind not in [Layout.YARD, Layout.FIELD]:
		return false
	for d: Vector2i in [Vector2i(2, 0), Vector2i(-2, 0), Vector2i(0, 2), Vector2i(0, -2), Vector2i(2, 2), Vector2i(-2, -2), Vector2i(2, -2), Vector2i(-2, 2)]:
		if Layout.solid(_w.layout.at(posmod(at.x + d.x, _w.voxels()), at.y + d.y, 0)):
			return false                                     # they need some room, and no house to vanish into
	var p: Variant = land.plant_at(at)
	return p == null or Gather.use(p) == ""


func _by_water(land: LandView, at: Vector2i) -> bool:
	for d: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
		for r in range(1, WATER + 1):
			var c := at + d * r
			if land.has_ground(LandView.chunk_of(c)):
				var col := land.column(c)
				if col and col[0].wet[col[1]]:
					return true
	return false


## From a column to a group, the short way around the planet.
func gap(from: Vector2i, g: Group) -> Vector2i:
	return Vector2i(posmod(g.at.x - from.x + _w.voxels() / 2, _w.voxels()) - _w.voxels() / 2, g.at.y - from.y)


## The nearest group within some columns, or null.
func near(at: Vector2i, r: int) -> Group:
	var best: Group = null
	var least := INF
	for g: Group in groups.values():
		if g:
			var d := gap(at, g)
			if maxi(absi(d.x), absi(d.y)) <= r and d.length() < least:
				least = d.length()
				best = g
	return best


## "a mouse", "three mice", "a flock of sparrows".
static func words(g: Group) -> String:
	if g.many == 1:
		return Words.a(g.kind.one)
	return "%s of %s" % [Words.a(g.kind.word), g.kind.many] if g.kind.has("word") else "%s %s" % [NUMBERS[g.many], g.kind.many]


# ------------------------------------------------------------ the stroke ----
## Who strikes: the most nimble.
static func striker(party: Party) -> Hero:
	return Records.largest(party.members.filter(func(m: Hero) -> bool: return m.alive()), func(m: Hero) -> int: return m.attr("dex"))


## Percent for each of them to be hit. In a swarm nobody can aim at one.
static func chance(who: Hero, g: Group) -> int:
	return clampi((int(g.kind.catch) + 4 * Rules.stat_bonus(who.attr("dex"))) / (2 if g.many >= SWARM else 1), 5, 90)


## Strikes at a group, which is gone after that. {text, items: [item, count, who has it], hits}
func strike(party: Party, g: Group, minutes: int) -> Dictionary:
	var rng := Lattice.rng(["strike", _w.seed_value, g.at.x, g.at.y, minutes])
	var who := striker(party)
	var percent := chance(who, g)
	var hits := 0
	for i in range(g.many):
		g.hits.append(rng.randint(1, 100) <= percent and (g.many < SWARM or hits < g.many - 1))
		hits += int(g.hits[-1])
	_leaves(g)
	var text := "%s strikes at %s: " % [who.name, words(g)]
	var off := "fly off" if Catching.in_the_air(g.kind) else "get away"
	if hits == 0:
		return {"text": text + ("it gets away." if g.many == 1 else "%s %s." % ["both" if g.many == 2 else "they all", off]), "items": [], "hits": 0}
	text += "it is dead." if g.many == 1 else "both are dead." if hits == g.many else "%s dead, the %s." % ["one is" if hits == 1 else NUMBERS[hits] + " are", "rest %s" % off if g.many - hits > 1 else "other one gets away"]
	var items := []
	for f: Array in g.kind.finds:                           # one kind of thing at most
		if rng.randint(1, 100) > int(f[1]):
			continue
		items = Gather._share(party, [[f[0], 1 if f[1] < 10 else mini(hits, 3)]])
		text += " %s: %s." % [f[2], Gather._names(items)]
		break
	return {"text": text, "items": items, "hits": hits}


func _leaves(g: Group) -> void:
	gone[g.key] = true
	for p: Vector2i in groups.keys():
		if groups[p] == g:
			groups[p] = null


## What it brings to have caught ``n`` of a group in the game of ``Catching``. Alive and whole, each of them is worth looking at by itself, so this
## brings more than a stroke. The others are gone as well. {text, items: [item, count, who has it], hits}
func caught(party: Party, g: Group, n: int, minutes: int) -> Dictionary:
	var rng := Lattice.rng(["catch", _w.seed_value, g.at.x, g.at.y, minutes])
	var who := striker(party)
	var air := Catching.in_the_air(g.kind)
	_leaves(g)
	var text := "%s catches %s" % [who.name, "nothing." if n == 0 else "%s %s." % [NUMBERS[n], g.kind.one if n == 1 else g.kind.many]]
	if n < g.many:
		text += " The %s %s." % ["last one" if n and g.many - n == 1 else "rest" if n else g.kind.one if g.many == 1 else g.kind.many, ("flies off" if air else "gets away") if g.many - n == 1 else "fly off" if air else "get away"]
	for i in range(g.many - n):                             # these are seen making off
		g.hits.append(false)
	g.many = g.hits.size()
	var finds := {}
	for _i in range(n):
		for f: Array in g.kind.finds:
			if rng.randint(1, 100) <= int(f[1] * (1.0 if f[1] < 10 else CARE)):
				finds[f] = finds.get(f, 0) + 1
				break
	var items := []
	for f: Array in finds:
		var got := Gather._share(party, [[f[0], finds[f]]])
		items.append_array(got)
		text += " %s: %s." % [f[2], Gather._names(got)]
	return {"text": text, "items": items, "hits": n}
