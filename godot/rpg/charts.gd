class_name Charts
extends RefCounted
## Maps for sale. Only the Godot game has them.
##
## Every village, town and city sells a cheap sketch of the land around it. Better maps show more and cost much more, the more dangerous their land
## is, and cover less of it: a week's offers are drawn around places somewhere near, so the party has to look at what a map covers before it pays.
## What is bought goes into the ``Atlas``.

enum {SKETCH, TRAVEL, SURVEY, MASTER}
const GRADES := [
	{"name": "Rough sketch", "radius": 3.0, "price": 0.15, "shows": "The lie of the land, and where people live."},
	{"name": "Traveller's map", "radius": 2.7, "price": 2.0, "shows": "Land, rivers, bridges, roads and settlements, and how dangerous it is."},
	{"name": "Surveyor's map", "radius": 2.2, "price": 8.0, "shows": "All that a traveller's map shows, and ruins, lairs, caves and array stones, and what creatures were seen."},
	{"name": "Master's chart", "radius": 1.6, "price": 25.0, "shows": "All that a surveyor's map shows, and the exact way into every ruin, lair and cave, and where herbs and ore were gathered."}]
const OFFERS := {1: [SKETCH, TRAVEL], 2: [SKETCH, TRAVEL, TRAVEL, SURVEY], 3: [SKETCH, TRAVEL, TRAVEL, TRAVEL, SURVEY, SURVEY, MASTER]}      # by the size of the place
const BASE := 40.0                      # gold for a map of price 1 in land of level 0 ...
const PER_LEVEL := 25.0                 # ... plus this much per level of its creatures ...
const CURVE := 200.0                    # ... and it rises faster once the level squared nears this
const NEAR := [2.0, 4.5]                # tiles from the place to the middle of a traveller's map
const FAR := 7.0                        # ... and at most to what a better map is drawn around
const DRY := 0.5                        # share of a map that has to be land
const RIM := 0.6                        # tiles from the middle to the rim of a ring around what was seen or gathered
const DEEP := 2                         # levels below the ground whose ore is noted
const ENTRANCE := 14.0                  # columns around a way in that a master's chart uncovers


class Chart:
	var grade: int
	var middle: Vector2                 # in tiles
	var tiles: Array[Vector2i] = []
	var danger := [9, 1]                # the least and the most tier of its land
	var worth := 0.0                    # gold before the seller's terms


	func radius() -> float:
		return GRADES[grade].radius


	func called() -> String:
		return GRADES[grade].name


	## The same map is the same in every shop and every week.
	func key() -> String:
		return "%d:%.1f,%.1f" % [grade, middle.x, middle.y]


var w: World
var atlas: Atlas
var book: DungeonBook
var stones: Waystones
var quests: QuestBook
var _fauna: Fauna
var _seen := {}                         # tiles that were looked at ahead


func _init(atlas_: Atlas, book_: DungeonBook, stones_: Waystones, quests_: QuestBook) -> void:
	w = atlas_.w
	atlas = atlas_
	book = book_
	stones = stones_
	quests = quests_
	_fauna = Fauna.new(w, w.start_tile() * World.TILE, Callable())


# ----------------------------------------------------------- the shelf ----
## The maps a settlement sells in a week, the cheapest kind first.
func offers(site: Records.Site, week: int) -> Array[Chart]:
	var out: Array[Chart] = []
	var home := Vector2(site.x, site.y) + Vector2(0.5, 0.5)
	var rng := w.rng(["maps", site.id, week])
	var turn := rng.random() * TAU
	for grade: int in OFFERS.get(Towns.tier_of(site), []):
		var c: Chart = null
		if grade == SKETCH:
			c = chart(grade, home)
		elif grade >= SURVEY:
			var worth := _worth_drawing(home).filter(func(at: Vector2) -> bool: return out.all(func(o: Chart) -> bool: return o.grade != grade or gap(o.middle, at).length() > 1.5))
			for _k in range(6):
				if worth and c == null:
					c = _dry(chart(grade, rng.choice(worth) + Vector2(rng.random() - 0.5, rng.random() - 0.5)))
		for _k in range(12):
			if c == null:
				turn += TAU * (0.3 + 0.2 * rng.random())
				c = _dry(chart(grade, home + Vector2.from_angle(turn) * lerpf(NEAR[0], NEAR[1], rng.random())))
		if c:
			out.append(c)
	return out


func chart(grade: int, middle: Vector2) -> Chart:
	var c := Chart.new()
	c.grade = grade
	c.middle = Vector2(fposmod(snappedf(middle.x, 0.1), w.w), clampf(snappedf(middle.y, 0.1), 0, w.h))
	c.tiles = atlas.around(c.middle, c.radius())
	var sum := 0.0
	var land := c.tiles.filter(_is_land)
	for t: Vector2i in land:
		var tier: int = w.f.danger[_i(t)]
		c.danger = [mini(c.danger[0], tier), maxi(c.danger[1], tier)]
		sum += Danger.level_of(tier)
	c.worth = GRADES[grade].price * value(sum / maxi(1, land.size()))
	return c


## What a map of price 1 costs where creatures have this level.
static func value(level: float) -> float:
	return (BASE + PER_LEVEL * level) * (1 + level * level / CURVE)


func price(c: Chart, site: Records.Site, party: Party, terms: float = 1.0) -> int:
	var best := 1.1
	for h: Hero in party.members:
		if h.alive() and not h is Beast:
			best = minf(best, Shop.haggle(h))
	return maxi(1, ceili(c.worth * Shop.MARKUP[Towns.tier_of(site)] * terms * best - 1e-9))


func _i(t: Vector2i) -> int:
	return t.y * w.w + t.x


func _is_land(t: Vector2i) -> bool:
	return not w.f.ocean[_i(t)] and w.f.water[_i(t)] != World.WATER_LAKE


func _dry(c: Chart) -> Chart:
	return c if c.tiles.filter(_is_land).size() >= DRY * c.tiles.size() else null


func gap(a: Vector2, b: Vector2) -> Vector2:
	return Vector2(Grid.wrap_delta(b.x - a.x, w.w, w.wrap), b.y - a.y)


## Middles of the tiles near a place where there is something to find.
func _worth_drawing(home: Vector2) -> Array:
	var out := []
	for s: Records.Site in book.dungeons.sites:
		var at := Vector2(s.x, s.y) + Vector2(0.5, 0.5)
		if not s.lives() and gap(home, at).length() <= FAR and gap(home, at).length() >= 1:
			out.append(at)
	return out


# --------------------------------------------------------- what it says ----
## How many of its tiles would be better known than now.
func fresh(c: Chart) -> int:
	var to := Atlas.SKETCH if c.grade == SKETCH else Atlas.CHART
	return c.tiles.filter(func(t: Vector2i) -> bool: return atlas.level(t) < to).size()


## Would it tell the party anything?
func is_news(c: Chart) -> bool:
	return not atlas.bought.has(c.key()) and (c.grade >= SURVEY or fresh(c) > 0)


## Where its land lies, seen from a settlement.
func where(c: Chart, site: Records.Site) -> String:
	var d := gap(Vector2(site.x, site.y) + Vector2(0.5, 0.5), c.middle)
	var wide := "about %d tiles across" % roundi(c.radius() * 2)
	if d.length() < 0.8:
		return "The land around %s, %s." % [site.name, wide]
	return "Land %s to the %s of %s, %s." % [Words.count(maxi(1, roundi(d.length())), "tile"), QuestBook.COMPASS[posmod(roundi(d.angle() / (PI / 4)), 8)], site.name, wide]


func danger_text(c: Chart) -> String:
	var a: int = mini(c.danger[0], c.danger[1])
	var b: int = c.danger[1]
	return "Danger %s of %d: %s." % [str(a) if a == b else "%d to %d" % [a, b], Danger.TIERS, Danger.WORDS[a - 1] if a == b else "%s to %s" % [Danger.WORDS[a - 1], Danger.WORDS[b - 1]]]


# ------------------------------------------------------------- bought ----
## The party pays for a map and reads it. Returns {"ok", "text"}.
func buy(c: Chart, cost: int, party: Party) -> Dictionary:
	if not is_news(c):
		return {"ok": false, "text": "The party knows all of that already."}
	if Purse.total(party) < cost:
		return {"ok": false, "text": "The party cannot pay for that."}
	var shares := Purse.pay(party, cost)
	read(c)
	return {"ok": true, "text": "The party buys %s for %d gold%s. M shows what is on it." % [Words.a(c.called().to_lower()), cost, Purse.shares_text(shares)]}


## All that a map shows is known from now on.
func read(c: Chart) -> void:
	atlas.bought[c.key()] = true
	for t in c.tiles:
		atlas.raise(t, Atlas.SKETCH if c.grade == SKETCH else Atlas.CHART)
	var inside := func(s: Records.Site) -> bool: return Vector2i(s.x, s.y) in c.tiles
	for s: Records.Site in w.sites.filter(inside):
		if s.stands() and s.kind not in ["lair", "precursor_vault"]:
			atlas.places[s.id] = true
	if c.grade < SURVEY:
		return
	for s: Records.Site in book.dungeons.sites.filter(inside):
		atlas.places[s.id] = true
		if c.grade == MASTER:
			var e := book.stair(s)
			if e.z == 0:
				atlas.see(Vector2i(e.x, e.y), ENTRANCE)
	for t in c.tiles:
		var mouth: Variant = w.caves().mouth(t.x, t.y)
		if mouth != null:
			_mark(mouth, "cave", c)
		var stone := stones.in_tile(t)
		if stone and stone.wild() and not stones.touched.has(stone.id):      # every settlement has one, that needs no note
			_mark(stone.at, "array stone", c)
	var taken := []
	for row: Array in _common(c, _creatures, 2 if c.grade == SURVEY else 3, taken):
		atlas.note(row[1], RIM, "%s seen" % Words.plural(row[0]), Atlas.CREATURE)
	if c.grade == MASTER:
		for row: Array in _common(c, _finds.bind(["herb"]), 2, taken):
			atlas.note(row[1], RIM, "%s gathered" % row[0], Atlas.PLANT)
		for row: Array in _common(c, _finds.bind(["ore", "gem"]), 2, taken):
			atlas.note(row[1], RIM, "%s found" % row[0], Atlas.ORE)


## Looks ahead at a piece of the land of the maps on the shelf, so that reading one takes no time. False when there is nothing left to do.
func work(shelf: Array[Chart]) -> bool:
	for c in shelf:
		if c.grade < SURVEY or not is_news(c):
			continue
		for t in c.tiles:
			if not _seen.has(t):
				_seen[t] = true
				w.caves().mouth(t.x, t.y)
				return true
			if c.grade == MASTER and _is_land(t) and quests.look_ahead(t, DEEP):
				return true
	return false


func _mark(at: Vector2i, words: String, c: Chart) -> void:
	atlas.note(Vector2(at) / World.TILE, 0.0, words, Atlas.PLACE)
	if c.grade == MASTER:
		atlas.see(at, ENTRANCE)


## What there is most of on a map: [name, tile] each, where it is most common. ``of``: tile -> {name: how much}. ``taken``: tiles that have a note.
func _common(c: Chart, of: Callable, n: int, taken: Array) -> Array:
	var all := {}
	for t in c.tiles.filter(_is_land):
		var here: Dictionary = of.call(t)
		for name: String in here:
			all.get_or_add(name, []).append([t, here[name]])
	var much := func(name: String) -> Array: return [-all[name].reduce(func(sum: float, r: Array) -> float: return sum + r[1], 0.0), name]
	var out := []
	for name: String in Records.ordered(all.keys(), much).slice(0, n):
		var best: Array = Records.smallest(all[name], func(r: Array) -> Array: return [-r[1] * (0.4 if r[0] in taken else 1.0), r[0].y, r[0].x])
		taken.append(best[0])
		out.append([name, Vector2(best[0]) + Vector2(0.5, 0.5)])
	return out


## The dangerous creatures of a tile with their shares.
func _creatures(t: Vector2i) -> Dictionary:
	var out := {}
	for r: Array in _fauna.shares(_i(t), w.f.wild_level[_i(t)], "land"):
		if not r[0].benign:
			out[r[0].name] = r[1]
	return out


## Materials of some families in a tile, by name. The rarer count for more.
func _finds(t: Vector2i, families: Array) -> Dictionary:
	var out := {}
	for r: Array in quests.found_in(t, DEEP):
		var it := Rules.item(r[0])
		if it.family in families:
			out[it.name.to_lower()] = r[1] * (1.0 + it.level / 5.0)
	return out
