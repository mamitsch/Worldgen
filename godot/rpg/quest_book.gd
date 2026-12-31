class_name QuestBook
extends RefCounted
## Jobs that settlements pay for: the notices on their boards, the people who need help, and what the party has taken. See ``worldgen/quests.py``.
##
##     var q := book.board(site, party)[0]; book.take(q.id)
##     ...                                        # play: ``near``, ``slain``, ``beaten``, ``gathered`` and ``check`` move them
##     if book.fulfilled(q, site, party): book.claim(q, site, party)
##
## Everything is drawn from what is really there: the danger of the land, its creatures, the dungeons and the other settlements within reach.

const BOARD := ["hunt", "cull", "clear", "letter", "fetch", "relic", "ore", "plants"]
const PEOPLE := ["stray", "rescue", "hunt"]
const GOODS := ["fetch", "ore", "plants"]
const CRAFT := {"ore": ["mining", ["ore", "gem"]], "plants": ["herbalism", ["herb", "fibre"]]}      # skill it takes, families of material
const PETS := [["dog", "attack_dog", ["Bramble", "Rusk", "Old Tom", "Button", "Ash"]], ["goat", "mountain_goat", ["Clover", "Thistle", "Butter", "Nettle"]],
	["horse", "horse", ["Chestnut", "Barley", "Swift", "Duchess"]]]
const FOLK := ["a farmer", "a widow", "a tanner", "a baker's child", "an old soldier", "a midwife", "a pedlar", "a miller", "a ferryman", "a novice of the temple"]
const RELICS := ["silver chalice", "signet ring", "prayer book", "bronze mask", "marriage crown", "ledger", "ivory flute", "map case", "funeral urn", "seal of office"]
const COMPASS := ["east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east"]
const WEEK := 7 * 1440

const NOTICES := [0, 3, 4, 6]            # on the board of a hamlet (none), village, town, city
const WORK := 2                          # pieces of work in the hall of a sect or an organization
const CALLERS := [0.0, 0.6, 1.0, 1.6]    # people who need help in a week, on average, in the same places
const MAX_OPEN := 8                      # quests a party can carry at once
const LEVEL_SHARE := 0.4                 # most of a level that one quest pays a member
const REACH := 25                        # tiles within which a board looks for work
const NEAR := [2, 8]                     # ... but in the Godot game what is no letter lies within so many: at first, and at most ...
const NEAR_LEVELS := 4                   # ... one more for so many levels of the party. A tile is half a day on foot
const WAY_PAY := 0.15                    # more gold and experience for each day of travel after the first ...
const WAY_PAY_MAX := 0.75                # ... up to this. Only in the Godot game
const PER_LEVEL := 1.5                   # which target a board prefers: the lowest sum. Per level between target and party ...
const PER_LEVEL_ABOVE := 3.0             # ... more for each level the target is more than one above the party ...
const PER_TILE := 0.35                   # ... per tile of distance ...
const WHIM := 3.0                        # ... and up to this much by chance, so that boards differ
const GUARDS := 2                        # least number of its kind around a hunted monster
const DEN := [30, 70]                    # steps from the middle of its tile to the den of a hunted monster
const DEN_REACH := 3                     # steps from the den at which it attacks
const CULL := [6, 9]                     # monsters to slay, more where packs are larger
const CULL_AROUND := 1                   # tiles around the target that count as well
const GOLD := {"hunt": [40, 25], "cull": [30, 20], "clear": [80, 50], "letter": [15, 5], "fetch": [20, 5], "ore": [20, 8], "plants": [20, 8], "relic": [60, 35],
	"stray": [20, 15], "rescue": [80, 45]}                                      # base and per level
const GOODS_PRICE := 1.2                 # of the value of the goods, on top; a shop pays half of it
const FETCH := [3, 6]
const GATHER := [6, 10]                  # pieces of ore or plants; half of it for things worth more than ``DEAR``
const DEAR := 25
const COMMON := 0.1                      # least share of a material among what its skill finds in the tile
const PROSPECTS := 3                     # tiles a board looks at for ore or plants
const GOLD_PER_HOUR := 2.0               # of the way a letter goes
const MONSTERS := {"hunt": 8, "cull": 6, "clear": 15, "letter": 3, "fetch": 4, "ore": 4, "plants": 4, "relic": 10, "stray": 5, "rescue": 13}    # experience, in ordinary monsters
const URGENT := {"hunt": 0.4, "cull": 0.4, "clear": 0.0, "letter": 0.6, "fetch": 0.3, "ore": 0.3, "plants": 0.3, "relic": 0.0, "stray": 0.5, "rescue": 0.5}
const URGENT_DAYS := 5
const URGENT_GOLD := 1.5
const ITEM_CHANCE := {"hunt": 0.35, "clear": 1.0, "relic": 0.5, "rescue": 0.6}


class Quest:
	var id := 0
	var kind := ""
	var giver := -1                      # the settlement whose board it hung on
	var payer := -1                      # the one that pays: the giver, or where the letter goes
	var title := ""
	var text := ""
	var level := 1                       # of a party it suits
	var gold := 0
	var xp := 0                          # for the whole party, see ``shares``
	var item: Array = []                 # [key, pieces] on top
	var tile := Vector2i.ZERO            # where to go
	var person := ""                     # who asks for it, where it is not the board
	var species := ""                    # hunt: what the monster is; stray: what has cornered the animal
	var name := ""                       # of the monster, the animal, the relic or the leader of the lost party
	var look := ""                       # stray: the species whose picture the animal has
	var goods := ""
	var foe_level := 0
	var guards := 0
	var den: Variant = null              # Vector2i, once the party has been near
	var count := 1
	var progress := 0
	var dungeon := -1
	var depth := 0
	var room := -1                       # relic: the chest; rescue: the room
	var days := 0                        # urgent: days the party has once it takes the quest
	var deadline := -1
	var people := ""                     # the half people of who asks, where it is one
	var assault := 0                     # defend: number of the host, see ``Keeps``
	var faction := ""                    # the sect or organization whose hall gave it out

	## The page of the town where it is paid.
	func desk() -> String:
		return "hall:" + faction if faction and kind != "letter" else "people" if person else "board"

	## The deed is done. Letters and goods are never done before they are handed over.
	func done() -> bool:
		return kind != "letter" and kind not in GOODS and progress >= count

	func to_dict() -> Dictionary:
		var out := {}
		for p: Dictionary in get_script().get_script_property_list():
			if p.usage & PROPERTY_USAGE_SCRIPT_VARIABLE:
				var v: Variant = get(p.name)
				out[p.name] = [v.x, v.y] if v is Vector2i else v
		return out

	static func from_dict(d: Dictionary) -> Quest:
		var q := Quest.new()
		for key: String in d:
			if key not in q:
				continue
			var v: Variant = d[key]
			q.set(key, null if v == null else Vector2i(int(v[0]), int(v[1])) if key in ["tile", "den"] else [v[0], int(v[1])] if key == "item" and v else int(v) if v is float else v)
		return q


var w: World
var fauna: Fauna
var dungeons: DungeonBook
var reputation: Reputation = null        # who keeps halls where; may be missing
var atlas: Atlas = null                  # what the party has seen; without it nothing is hidden
var keeps: Keeps = null                  # what strongholds say of their sieges
var minutes := 0                         # the clock; whoever owns it sets it before a call
var news: Array = []                     # [quest, "taken", "found", "done", "paid", "failed" or "dropped"] nobody has read yet
var open: Array[Quest] = []              # taken and not paid yet, oldest first
var finished := 0
var boards := {}                         # "board 12" or "people 12" -> [week, notices]
var _next := 1
var _roads := {}                         # [from, to, level] -> hours on foot
var _danger: Danger = null
var _grounds := {}                       # chunk -> Ground of the surface, worked out for the boards and dens
var _making: Ground = null               # ... the one in work
var _trying := false                     # a rehearsal: nothing is worked out, what is missing is noted
var _missing := []                       # what a rehearsal could not do without: [chunk, how deep to look for ore, or -1]
var _finds := {}                         # [chunk, depth] -> {material: how often it was seen}
var _tried := {}                         # what is ready
var _lands := {}                         # site -> the land that can be reached from it on foot


func _init(world: World, of: Fauna, dungeons_: DungeonBook) -> void:
	w = world
	fauna = of
	dungeons = dungeons_


# ---------------------------------------------------------- beforehand ----
## The ground of a chunk of the map; null in a rehearsal that has to wait for it.
func _ground(c: Vector2i) -> Ground:
	if not _grounds.has(c):
		if _trying:
			if _missing.is_empty():
				_missing.append([c, -1])
			return null
		var g := Ground.new(w, c.x, c.y)
		g.work()
		_grounds[c] = g
	return _grounds[c]


## Notices for ore and plants and the dens of monsters need a look at the ground, which takes a while. This does a little of it (``budget`` in
## microseconds) for the settlement the party is in, or null, and for the dens of a tile. Returns the quests whose den has been found.
func prepare(site: Records.Site, tile: Vector2i, party: Party, budget: int) -> Array:
	if _making:
		if _making.work(budget):
			_grounds[Vector2i(_making.cx, _making.cy)] = _making
			_making = null
		return []
	if _missing:
		var m: Array = _missing[-1]
		if not _grounds.has(m[0]):
			_making = Ground.new(w, m[0].x, m[0].y)
			return []
		_missing.pop_back()
		if m[1] >= 0:
			_look(m[0], m[1])
		return []
	for q: Quest in dens(tile):
		if q.den == null:
			var at: Variant = _rehearse(func() -> Variant: return _dig(q))
			if at != null:
				q.den = at
				return [q]
			return []
	for hall: String in [""] + (reputation.halls(site) if reputation else []) if site and has_board(site) else []:
		var key := "hall %d:%s" % [site.id, hall] if hall else "board %d" % site.id
		var mark := [key, week()] if hall else [site.id, week()]
		if _tried.has(mark) or (boards.has(key) and boards[key][0] == week()):
			continue
		var next := _next
		_rehearse(func() -> Variant: return work(site, hall, party) if hall else board(site, party))
		_next = next
		boards.erase(key)
		if _missing.is_empty():
			_tried[mark] = true
		return []
	if _grounds.size() > 60:
		_grounds.clear()
	return []


func _rehearse(what: Callable) -> Variant:
	_trying = true
	_missing.clear()
	var out: Variant = what.call()
	_trying = false
	return out if _missing.is_empty() else null


func _dry(at: Vector2i) -> bool:
	if at.y < 0 or at.y >= w.h * World.TILE:
		return false
	if w.cliffs and w.cliffs.rough(at):                      # nobody has to climb for a quest
		return false
	var x := posmod(at.x, w.voxels())
	var g := _ground(Vector2i(x, at.y) / World.CHUNK)
	return g != null and not g.wet[at.y % World.CHUNK * World.CHUNK + x % World.CHUNK]


# --------------------------------------------------------------- boards ----
func week() -> int:
	return minutes / WEEK


## Days until new notices go up.
func days_left() -> int:
	return ceili((WEEK - minutes % WEEK) / 1440.0)


static func has_board(site: Records.Site) -> bool:
	return NOTICES[maxi(0, Towns.tier_of(site))] > 0


## The notices of a settlement. They are written when the party first reads them in a week.
func board(site: Records.Site, party: Party) -> Array:
	var key := "board %d" % site.id
	if not boards.has(key) or boards[key][0] != week():
		boards[key] = [week(), []]                          # empty while it is written, see ``_busy``
		var rng := w.rng(["quest-board", site.id, week()])
		var first: String = rng.choice(["hunt", "cull"])        # something to fight close by comes first
		var rest := BOARD.filter(func(k: String) -> bool: return k != first)
		rng.shuffle(rest)
		boards[key][1] = _write(site, party, rng, [first] + rest, NOTICES[maxi(0, Towns.tier_of(site))])
	return boards[key][1]


## What the people of a settlement ask for this week; often nothing.
func people(site: Records.Site, party: Party) -> Array:
	var key := "people %d" % site.id
	if boards.has(key) and boards[key][0] == week():
		return boards[key][1]
	boards[key] = [week(), []]
	var rng := w.rng(["quest-people", site.id, week()])
	var mean: float = CALLERS[maxi(0, Towns.tier_of(site))]
	var n := int(mean) + int(rng.random() < fmod(mean, 1))
	if n == 0:
		return []
	var notices := _write(site, party, rng, rng.sample(PEOPLE, PEOPLE.size()), n)
	boards[key][1] = notices
	var who := rng.sample(FOLK, notices.size())
	var halves := Towns.halves_of(site)
	for i in range(notices.size()):
		var q: Quest = notices[i]
		q.person = "%s, %s" % [w.language(site.race).person(rng)[0], who[i]] if site.race else who[i]
		if halves and q.id % 3 == 0:
			q.people = halves[0]
			for r: Dictionary in Tables.of("peoples").races:
				if r.key == q.people:
					q.person += ", half " + r.folk.trim_prefix("half-")
		if q.kind == "hunt":
			q.text += " " + rng.choice(["It killed my brother.", "It took my child's father. I want to hear that it is dead.",
				"The watch does nothing. I pay out of my own pocket."])
	return notices


## What the hall of a sect or an organization in a settlement wants done this week.
func work(site: Records.Site, faction: String, party: Party) -> Array:
	var key := "hall %d:%s" % [site.id, faction]
	if not boards.has(key) or boards[key][0] != week():
		boards[key] = [week(), []]
		boards[key][1] = _write(site, party, w.rng(["quest-hall", site.id, faction, week()]), Reputation.about(faction).work + ["cull"], WORK)
		for q: Quest in boards[key][1]:
			q.faction = faction
	return boards[key][1]


func _write(site: Records.Site, party: Party, rng: PyRandom, order: Array, wanted: int) -> Array:
	var level := party.level()
	if not _lands.has(site.id):
		if _danger == null:
			_danger = Danger.new(w)
		_lands[site.id] = _danger.landmass(PackedInt32Array([site.y * w.w + site.x]))
	var land: PackedByteArray = _lands[site.id]
	var out: Array = []
	for k in range(2 * wanted):                             # where one kind finds nothing the next takes its place
		if out.size() == wanted or _trying and _missing:
			break
		var kind: String = order[k % order.size()]
		var q: Quest = _material(kind, site, party, level, land, rng, out) if CRAFT.has(kind) else call("_" + kind, site, party, level, land, rng, out)
		if q:
			out.append(q)
	return out


## All quests that already have a target: taken, on other boards, or written a moment ago.
func _busy(notices: Array) -> Array:
	var out: Array = open.duplicate()
	for b: Array in boards.values():
		if b[0] == week():
			out += b[1]
	return out + notices


# ----------------------------------------------------------- where to go ----
## Tiles from a to b, the short way around the planet.
func offset(a: Vector2i, b: Vector2i) -> Vector2i:
	return Vector2i(posmod(b.x - a.x + w.w / 2, w.w) - w.w / 2, b.y - a.y)


static func _far(d: Vector2i) -> float:
	return sqrt(d.x * d.x + d.y * d.y)


## "4 tiles north-east", or "" for the same tile.
func way(a: Vector2i, b: Vector2i) -> String:
	var d := offset(a, b)
	var n := maxi(absi(d.x), absi(d.y))
	return "%s %s" % [Words.count(n, "tile"), COMPASS[posmod(Rules.rounded(atan2(d.y, d.x) / (PI / 4)), 8)]] if n else ""


## Tiles within which a board looks for a target: a new party stays around the place where it began.
func _reach(level: float) -> int:
	return clampi(NEAR[0] + int(level) / NEAR_LEVELS, NEAR[0], NEAR[1]) if Ranks.on else REACH


## Hours on foot between two tiles for a party of a level; -1 where no way leads.
func hours(a: Vector2i, b: Vector2i, level: float) -> float:
	var key := [a, b, int(level)]
	if not _roads.has(key):
		var road := Roads.plan(w, a, b, level)
		_roads[key] = road.hours if road else -1.0
	return _roads[key]


## "about 2 days of travel", "close by"; "" where no way leads.
func travel(a: Vector2i, b: Vector2i, level: float) -> String:
	var much := hours(a, b, level)
	if much < 0:
		return ""
	var halves := roundi(2 * much / Roads.HOURS_PER_DAY)
	if halves == 0:
		return "close by"
	if halves == 1:
		return "about half a day of travel"
	return "about %s of travel" % ("%d and a half days" % (halves / 2) if halves % 2 and halves < 8 else Words.count(roundi(halves / 2.0), "day"))


## The way from the place that gives a quest to its target.
func way_there(q: Quest, party: Party) -> String:
	var from := w.sites[q.giver]
	return travel(Vector2i(from.x, from.y), q.tile, party.level())


func _cost(site: Records.Site, tile: Vector2i, target: float, level: float, rng: PyRandom) -> float:
	return PER_LEVEL * absf(target - level) + PER_LEVEL_ABOVE * maxf(0.0, target - level - 1) + PER_TILE * _far(offset(Vector2i(site.x, site.y), tile)) + rng.random() * WHIM


func _wild(tile: Vector2i) -> float:
	return w.f.wild_level[tile.y * w.w + tile.x]


## Wild tiles within reach on foot, the best target first. ``above``: levels of the foe above the land.
func _wilds(site: Records.Site, level: float, land: PackedByteArray, rng: PyRandom, notices: Array, above: int) -> Array:
	var taken := {}
	for s in w.sites:
		if Towns.tier_of(s) > 0:
			taken[Vector2i(s.x, s.y)] = true
	for q: Quest in _busy(notices):
		if q.kind in ["hunt", "cull", "stray"]:
			taken[q.tile] = true
	var found := []
	var reach := _reach(level)
	for y in range(maxi(0, site.y - reach), mini(w.h, site.y + reach + 1)):
		for x in range(w.w):
			var at := Vector2i(x, y)
			if not land[y * w.w + x] or taken.has(at) or offset(Vector2i(site.x, site.y), at).length_squared() > reach * reach:
				continue
			found.append([_cost(site, at, _wild(at) + above, level, rng), x, y])
	found.sort()
	return found.map(func(r: Array) -> Vector2i: return Vector2i(r[1], r[2]))


func region(tile: Vector2i) -> String:
	var id: int = w.f.region[tile.y * w.w + tile.x]
	var name_: String = w.regions[id].name if id >= 0 and id < w.regions.size() else "the wilds"
	return "t" + name_.substr(1) if name_.begins_with("The ") else name_


## [species, share] of what attacks people in a tile.
func _hostile(tile: Vector2i, wild: float) -> Array:
	return fauna.shares(tile.y * w.w + tile.x, maxf(1.0, wild), "land").filter(func(r: Array) -> bool: return not r[0].benign)


static func _by_level(rng: PyRandom, pool: Array) -> Dictionary:
	return rng.weighted(pool.map(func(r: Array) -> Dictionary: return r[0]), pool.map(func(r: Array) -> float: return r[1] * r[0].level))


## Heads a hostile pack has at least, on average, in land of this level; 0 where packs stay as they are.
static func heads_of(level: float) -> float:
	return Fauna.between(level, Danger.LEVELS, Danger.HEADS) if level >= Danger.LEVELS[Danger.HEADS_FROM - 1] else 0.0


# ------------------------------------------------------------- the kinds ----
func _quest(kind: String, site: Records.Site, level: int, party: Party, rng: PyRandom, more: Dictionary, gold: int = 0, days: int = 0) -> Quest:
	var q := Quest.new()
	q.kind = kind
	q.giver = site.id
	q.payer = site.id
	q.level = level
	for key: String in more:
		q.set(key, more[key])
	if rng.random() < URGENT[kind]:
		q.days = days if days else URGENT_DAYS + ceili(2 * _far(offset(Vector2i(site.x, site.y), q.tile)))
		q.text += " It cannot wait longer than %s." % Words.count(q.days, "day")
	var far := 1.0
	if Ranks.on:                                            # a long walk is work too
		far += clampf(WAY_PAY * (hours(Vector2i(site.x, site.y), q.tile, party.level()) / Roads.HOURS_PER_DAY - 1), 0, WAY_PAY_MAX)
	q.gold = Rules.rounded((GOLD[kind][0] + GOLD[kind][1] * level + gold) * far * rng.uniform(0.9, 1.1) * (URGENT_GOLD if q.days else 1.0) / 10) * 10
	if rng.random() < ITEM_CHANCE.get(kind, 0.0):
		for _k in range(6):                                 # better something that somebody in the party can use
			var t := Loot.random_item(level + 1, rng, ["weapon", "armor", "shield", "accessory", "wand"], false)
			q.item = [t[0].key, t[1]]
			if party.members.any(func(m: Hero) -> bool: return m.can_use(t[0])):
				break
	q.id = _next
	q.xp = MONSTERS[kind] * Monster.derive("quest", "quest", level, [], "medium", [2, 3]).xp
	if far > 1:
		q.xp = Rules.rounded(q.xp * far)
	_next += 1
	return q


func _hunt(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	for tile: Vector2i in _wilds(site, level, land, rng, notices, 1).slice(0, 8):
		var wild := _wild(tile)
		var pool := _hostile(tile, wild)
		if pool.is_empty():
			continue
		var species: String = _by_level(rng, pool).key
		var name_ := Dungeon.unique_name(rng, species).get_slice(",", 0)
		var foe := maxi(1, Rules.rounded(wild)) + 1
		var text := "%s called %s has its den in %s, %s of here. It does not live alone. " % [Words.upper(Words.a(Dungeon.called(species))), name_, region(tile), way(Vector2i(site.x, site.y), tile)]
		text += rng.choice(["Nobody who went there alone has come back.", "It has taken cattle all season, and now it takes people.", "The road past it is no longer safe.",
			"The hunters of the village refuse to go near it." if Towns.tier_of(site) == 1 else "The watch has put a price on its head."])
		return _quest("hunt", site, foe, party, rng, {"title": "Slay " + name_, "text": text, "tile": tile, "species": species, "name": name_, "foe_level": foe,
			"guards": maxi(GUARDS, Rules.rounded(heads_of(wild) - Danger.HEADS[0]))})
	return null


func _cull(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var named := _busy(notices).map(func(q: Quest) -> String: return q.title)
	for tile: Vector2i in _wilds(site, level, land, rng, notices, 0).slice(0, 40):
		var title := "Thin out the monsters of " + region(tile)
		var wild := _wild(tile)
		var pool := [] if title in named else _hostile(tile, wild)
		if pool.is_empty():
			continue
		var n := Rules.rounded(rng.randint(CULL[0], CULL[1]) * maxf(1.0, heads_of(wild) / Danger.HEADS[0]))
		var common := pool.slice(0, 2).map(func(r: Array) -> String: return Dungeon.called(r[0].key))
		return _quest("cull", site, maxi(1, Rules.rounded(wild)), party, rng, {"title": title, "tile": tile, "count": n,
			"text": "Monsters roam %s, %s of here: %s, and worse. Slay %d of any kind, there or in the land right around it." % [region(tile), way(Vector2i(site.x, site.y), tile), " and ".join(common), n]})
	return null


## The places with a dungeon that can be reached and that no other quest of this kind leads to.
func _depths(site: Records.Site, level: float, land: PackedByteArray, kind: String, notices: Array) -> Array:
	var reach := _reach(level)
	var taken := _busy(notices).filter(func(q: Quest) -> bool: return q.kind == kind).map(func(q: Quest) -> int: return q.dungeon)
	return dungeons.dungeons.sites.filter(func(s: Records.Site) -> bool:
		return s.id not in taken and land[s.y * w.w + s.x] and offset(Vector2i(site.x, site.y), Vector2i(s.x, s.y)).length_squared() <= reach * reach)


func _clear(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var found := []
	for s: Records.Site in _depths(site, level, land, "clear", notices):
		var deep := dungeons.beaten(s.id) + 3
		if deep <= dungeons.dungeons.floors(s):
			found.append([_cost(site, Vector2i(s.x, s.y), dungeons.surface_level(s) + deep + Dungeon.BOSS_READY, level, rng), s.id, deep])
	if found.is_empty():
		return null
	found.sort()
	var s: Records.Site = w.sites[found[0][1]]
	var deep: int = found[0][2]
	var d := dungeons.delve(s, party).dungeon
	var f := d.floor_at(deep)
	var boss: String = f.packs[f.boss].name.get_slice(",", 0)
	var name_ := _where(site, s, d)
	return _quest("clear", site, d.recommended(deep), party, rng, {"title": "Clear " + name_.left(name_.rfind(", ")), "tile": Vector2i(s.x, s.y), "name": boss, "dungeon": s.id, "depth": deep,
		"text": "%s rules floor %d of %s. Clear the way down and slay it." % [boss, deep, name_]})


func _letter(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var taken := _busy(notices).filter(func(q: Quest) -> bool: return q.kind == "letter").map(func(q: Quest) -> int: return q.payer)
	var here := Vector2i(site.x, site.y)
	var found := []
	for s in w.sites:
		var there := Vector2i(s.x, s.y)
		if s.id not in taken and there != here and has_board(s) and land[s.y * w.w + s.x] and offset(here, there).length_squared() <= REACH * REACH:
			found.append([_cost(site, there, level, level, rng), s.id])
	found.sort()
	for r: Array in found.slice(0, 4):
		var s := w.sites[r[1]]
		var there := Vector2i(s.x, s.y)
		var road := Roads.plan(w, here, there, level)
		if road.is_empty():
			continue
		var worst := maxi(1, Rules.rounded(road.path.map(_wild).max()))
		var what: String = rng.choice(["A sealed letter", "A small locked box", "A bundle of contracts", "A letter with a black seal", "A physician's parcel"])
		return _quest("letter", site, worst, party, rng, {"title": "Carry a letter to " + s.name, "tile": there, "payer": s.id,
			"text": "%s must reach %s, %s of here, %s. The board there pays on delivery." % [what, s.name, way(here, there), Roads.words(road)]},
			Rules.rounded(GOLD_PER_HOUR * road.hours), URGENT_DAYS + ceili(road.hours / 12))
	return null


func _fetch(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var taken := _busy(notices).filter(func(q: Quest) -> bool: return q.kind == "fetch").map(func(q: Quest) -> String: return q.goods)
	var trophies: Dictionary = Rules.table("trophies")
	for tile: Vector2i in _wilds(site, level, land, rng, notices, 0).slice(0, 8):
		var wild := _wild(tile)
		var pool := fauna.shares(tile.y * w.w + tile.x, maxf(1.0, wild), "land").filter(func(r: Array) -> bool: return trophies.has(r[0].key) and trophies[r[0].key] not in taken)
		if pool.is_empty():
			continue
		var species: String = _by_level(rng, pool).key
		var it := Rules.item(trophies[species])
		var n := rng.randint(FETCH[0], FETCH[1])
		var text := "%s needs %d pieces of %s. Look for the %s in %s, %s of here. Where they come from does not matter." % [rng.choice(["A trader", "The armourer", "An alchemist", "A collector"]), n,
			it.name.to_lower(), Dungeon.called(species), region(tile), way(Vector2i(site.x, site.y), tile)]
		return _quest("fetch", site, maxi(1, Rules.rounded(wild)), party, rng, {"title": "Bring %d x %s" % [n, it.name], "text": text, "tile": tile, "goods": it.key, "count": n}, Rules.rounded(GOODS_PRICE * it.value * n))
	return null


## [material, how often it was seen] at a few spots of a tile, the most common first.
func found_in(tile: Vector2i, deep: int) -> Array:
	var seen := {}
	for c in _spots(tile):
		if _trying and not _finds.has([c, deep]):
			_missing.append([c, deep])
			continue
		var here := _look(c, deep)
		for key: String in here:
			seen[key] = seen.get(key, 0) + here[key]
	return Records.ordered(seen.keys(), func(k: String) -> Array: return [-seen[k], k]).map(func(k: String) -> Array: return [k, seen[k]])


static func _spots(tile: Vector2i) -> Array[Vector2i]:
	var n := World.TILE / World.CHUNK
	var out: Array[Vector2i] = []
	for at: Vector2i in [Vector2i(n / 4, n / 4), Vector2i(3 * n / 4, n / 4), Vector2i(n / 4, 3 * n / 4), Vector2i(3 * n / 4, 3 * n / 4)]:
		out.append(tile * n + at)
	return out


## Looks at one spot of a tile that ``found_in`` will ask for. False if it has seen them all.
func look_ahead(tile: Vector2i, deep: int) -> bool:
	for c in _spots(tile):
		if not _finds.has([c, deep]):
			_look(c, deep)
			return true
	return false


## What the ground of a chunk holds and what grows on it.
func _look(c: Vector2i, deep: int) -> Dictionary:
	if not _finds.has([c, deep]):
		var seen := {}
		for s: Veins.Seam in w.veins().seams(c * World.CHUNK + Vector2i.ONE * (World.CHUNK / 2), deep, World.CHUNK / Veins.PATCH / 2 - 1, {}, _ground):
			var key: String = Gather.ores_of(s.mineral)[0]
			seen[key] = seen.get(key, 0) + 1
		for p: Dictionary in _ground(c).plants.values():
			if p.gives and p.gives != "wood":
				seen[p.gives] = seen.get(p.gives, 0) + 1
		_finds[[c, deep]] = seen
	return _finds[[c, deep]]


## Something that lies or grows in a tile nearby and that the best gatherer of the party is up to.
func _material(kind: String, site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var skill: String = CRAFT[kind][0]
	var living := Party.new()
	living.members.assign(party.members.filter(func(m: Hero) -> bool: return m.alive()))
	if living.members.is_empty():
		return null
	var who := Gather.best(living, skill)
	var taken := (open + notices).map(func(q: Quest) -> String: return q.goods)
	for tile: Vector2i in _wilds(site, level, land, rng, notices, 0).slice(0, PROSPECTS):
		var found := found_in(tile, Gather.reach(living)).filter(func(r: Array) -> bool: return Rules.item(r[0]).family in CRAFT[kind][1])
		var total := 0
		for r: Array in found:
			total += r[1]
		if _trying and _missing:
			return null
		var pool := found.filter(func(r: Array) -> bool: return r[1] >= COMMON * total and r[0] not in taken and not Gather.too_hard(who, skill, Rules.item(r[0]).level))
		if pool.is_empty():
			continue
		var it := Rules.item(rng.choice(pool)[0])
		var n := rng.randint(GATHER[0], GATHER[1])
		n = n if it.value <= DEAR else (n + 1) / 2
		var asks: String = rng.choice(["The smith", "A caravan", "The masons' guild"] if kind == "ore" else ["The apothecary", "The temple", "A healer"] if it.family == "herb"
			else ["A weaver", "A rope maker", "A caravan"])
		var stones := []
		var ore_of: Dictionary = Tables.of("veins").ore_of
		for m: String in ore_of if kind == "ore" else {}:
			if ore_of[m][0] == it.key:
				stones.append(m.replace("_", " "))
		var text := "%s needs %d pieces of %s%s. %s %s, %s of here, but any other place will do. The party has to %s itself. Goods from a shop do not count." % [asks, n, it.name.to_lower(),
			" (%s)" % " or ".join(stones) if stones and stones != [it.name.to_lower()] else "", "It lies in the ground of" if kind == "ore" else "It grows in", region(tile),
			way(Vector2i(site.x, site.y), tile), "dig it up" if kind == "ore" else "gather it"]
		if Ranks.on and kind == "ore":
			text += " The party is shown a piece, to know it by."
		return _quest(kind, site, maxi(1, Rules.rounded(_wild(tile))), party, rng, {"title": "%s %d x %s" % ["Dig up" if kind == "ore" else "Gather", n, it.name], "text": text, "tile": tile,
			"goods": it.key, "count": n}, Rules.rounded(GOODS_PRICE * it.value * n))
	return null


## The best dungeon whose next three floors hold something for ``pick(floor, what the party knows of it)``: [site, dungeon, floor, picked], or [].
func _below(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array, kind: String, pick: Callable) -> Array:
	var found := []
	for s: Records.Site in _depths(site, level, land, kind, notices):
		var top := dungeons.beaten(s.id) + 1
		if top < dungeons.dungeons.floors(s):
			found.append([_cost(site, Vector2i(s.x, s.y), dungeons.surface_level(s) + top + 1, level, rng), s.id, top])
	found.sort()
	for r: Array in found.slice(0, 4):
		var s := w.sites[r[1]]
		var delve := dungeons.delve(s, party)
		for deep: int in rng.sample([r[2], r[2] + 1], 2):    # above the floor of the boss
			var options: Array = pick.call(delve.dungeon.floor_at(deep), delve.state[deep])
			if options:
				return [s, delve.dungeon, deep, rng.choice(options)]
	return []


## A dungeon within a sentence, with the way there.
func _where(site: Records.Site, s: Records.Site, d: Dungeon) -> String:
	var how := way(Vector2i(site.x, site.y), Vector2i(s.x, s.y))
	return "%s, %s" % ["t" + d.name.substr(1) if d.name.begins_with("The ") else "the " + d.name, how + " of here" if how else "right below this town" if s.id == site.id else "close by"]


func _relic(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var hit := _below(site, party, level, land, rng, notices, "relic", func(f: Dungeon.Floor, known: Delve.Known) -> Array:
		var out := []
		for at: Vector2i in f.chests:
			if not known.opened.has(f.chests[at].id) and not f.rooms.any(func(r: Dungeon.Room) -> bool: return r.kind == "secret" and r.box.has_point(at)):
				out.append(f.chests[at].id)
		return out)
	if hit.is_empty():
		return null
	var what: String = rng.choice(RELICS)
	return _quest("relic", site, hit[1].recommended(hit[2]), party, rng, {"title": "Bring back the " + what, "tile": Vector2i(hit[0].x, hit[0].y), "name": what, "dungeon": hit[0].id, "depth": hit[2], "room": hit[3],
		"text": "%s was lost in %s. It lies in a chest on floor %d, unless the master of the place has taken it for its hoard." % [Words.upper(Words.a(what)), _where(site, hit[0], hit[1]), hit[2]]})


func _stray(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var pet: Array = rng.choice(PETS)
	for tile: Vector2i in _wilds(site, level, land, rng, notices, 0).slice(0, 8):
		var wild := maxi(1, Rules.rounded(_wild(tile)))
		var name_: String = rng.choice(pet[2])
		var pool := _hostile(tile, wild) if rng.random() < 0.7 else []      # else it is only frightened
		var foe: String = rng.weighted(pool.map(func(r: Array) -> String: return r[0].key), pool.map(func(r: Array) -> float: return r[1])) if pool else ""
		var guards := rng.randint(2, 4) if foe else 0
		return _quest("stray", site, wild, party, rng, {"title": "Find %s, a lost %s" % [name_, pet[0]], "tile": tile, "name": name_, "look": pet[1], "species": foe, "foe_level": wild, "guards": guards,
			"text": "My %s %s has run away. Somebody saw %s in %s, %s of here. Please bring %s home." % [pet[0], name_, name_, region(tile), way(Vector2i(site.x, site.y), tile), name_]})
	return null


func _rescue(site: Records.Site, party: Party, level: float, land: PackedByteArray, rng: PyRandom, notices: Array) -> Quest:
	var hit := _below(site, party, level, land, rng, notices, "rescue", func(f: Dungeon.Floor, _known: Delve.Known) -> Array:
		return f.rooms.filter(func(r: Dungeon.Room) -> bool: return r.kind == "room").map(func(r: Dungeon.Room) -> int: return r.id))
	if hit.is_empty():
		return null
	var name_: String = w.language(site.race).person(rng)[0] if site.race else "Aldric"
	return _quest("rescue", site, hit[1].recommended(hit[2]), party, rng, {"title": "Rescue the party of " + name_, "tile": Vector2i(hit[0].x, hit[0].y), "name": name_, "dungeon": hit[0].id, "depth": hit[2], "room": hit[3], "count": 2,
		"text": "%s went down into %s, with three friends, and has not come back. They wanted to reach floor %d. Find them and lead them out." % [name_, _where(site, hit[0], hit[1]), hit[2]]})


# ---------------------------------------------------------------- taking ----
func find(id: int) -> Quest:
	for q in open:
		if q.id == id:
			return q
	return null


## Takes a notice off its board, or promises somebody to help: {ok, text}.
func take(id: int, party: Party) -> Dictionary:
	for b: Array in boards.values():
		for q: Quest in b[1]:
			if q.id == id:
				if open.size() >= MAX_OPEN:
					return {"ok": false, "text": "The party already has %d quests. Finish or drop one first." % MAX_OPEN}
				b[1].erase(q)
				if q.days:
					q.deadline = minutes + q.days * 1440
				open.append(q)
				news.append([q, "taken"])
				check(party)                                # its dungeon may have been cleared meanwhile
				return {"ok": true, "text": "The party takes a quest: %s.%s" % [q.title, " %s %s left for it." % [Words.count(q.days, "day"), "is" if q.days == 1 else "are"] if q.days else ""]}
	return {"ok": false, "text": "That notice is gone."}


## Hands the party a quest that hangs on no board. It is taken however many the party has.
func give(q: Quest) -> void:
	q.id = _next
	_next += 1
	open.append(q)
	news.append([q, "taken"])


## A quest is lost. What it costs is for the giver to say.
func fail(q: Quest) -> void:
	open.erase(q)
	news.append([q, "failed"])


## The deed is done and the reward is paid on the spot. Returns what to tell.
func finish(q: Quest, party: Party) -> String:
	advance(q, q.count)
	return claim(q, w.sites[q.payer], party).text


## Gives a quest up. It does not go back on the board.
func drop(q: Quest) -> void:
	open.erase(q)
	news.append([q, "dropped"])


# -------------------------------------------------------------- progress ----
func advance(q: Quest, steps: int = 1) -> void:
	var was := q.done()
	var before := q.progress
	q.progress = mini(q.count, q.progress + steps)
	if q.done() and not was:
		news.append([q, "done"])
	elif q.kind == "rescue" and q.progress > before:
		news.append([q, "found"])


## Hours until an urgent quest is lost; -1 if it can wait, or if it only waits to be paid.
func hours_left(q: Quest) -> int:
	return -1 if q.deadline < 0 or q.done() else maxi(0, ceili((q.deadline - minutes) / 60.0))


## Drops the quests that are out of time. What is done stays done.
func expire() -> void:
	for q: Quest in open.duplicate():
		if q.deadline >= 0 and not q.done() and minutes >= q.deadline:
			open.erase(q)
			news.append([q, "failed"])


## Looks at the dungeons.
func check(party: Party) -> void:
	for q: Quest in open:
		if q.kind in ["clear", "relic", "rescue"] and not q.done():
			var far := _progress_below(q, party)
			if far != q.progress:
				advance(q, far - q.progress)


## How far a quest in a dungeon has come. Once the boss below the floor is dead, what was looked for turns up in its hall: the way back up is closed then.
func _progress_below(q: Quest, party: Party) -> int:
	var delve := dungeons.visited(w.sites[q.dungeon], party)
	if delve == null:
		return q.progress
	var free := delve.beaten >= (q.depth + 2) / 3 * 3
	match q.kind:
		"clear": return q.count if free else 0
		"relic": return q.count if free or delve.state[q.depth].opened.has(q.room) else 0
	if q.progress == 0 and (free or (delve.over == "" and delve.fight == null and delve.depth == q.depth and delve.dungeon.floor_at(q.depth).rooms[q.room].box.has_point(delve.pos))):
		return 1
	return 2 if q.progress and delve.over == "left" else q.progress


## Monsters (templates) have fallen in a tile, outside of dungeons. Returns the quests this brought further.
func slain(tile: Vector2i, fallen: Array) -> Array:
	var n := fallen.filter(func(t: Dictionary) -> bool: return not Dungeon.species(t.key).get("benign", false)).size()
	var out := []
	for q: Quest in open if n else []:
		var d := offset(q.tile, tile)
		if q.kind == "cull" and not q.done() and maxi(absi(d.x), absi(d.y)) <= CULL_AROUND:
			advance(q, n)
			out.append(q)
	return out


## Column of the den of a hunted monster. The first call looks at the ground and settles it.
func den_of(q: Quest) -> Vector2i:
	if q.den == null:
		q.den = _dig(q)
	return q.den


## A dry spot that can be reached in a straight line from the dry middle of the tile, where travellers arrive.
func _dig(q: Quest) -> Vector2i:
	var rng := w.rng(["quest-den", q.id, q.tile.x, q.tile.y])
	var c := (q.tile * World.TILE + Vector2i.ONE * (World.TILE / 2)) / World.CELL * World.CELL + Vector2i.ONE * (World.CELL / 2)
	var middle := c
	var steps := [Vector2i.ZERO] + Roads.WAYS.slice(0, 4) + [Vector2i(1, 1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1)]
	var found := false
	for r in range(0, World.TILE / 2, 6):
		for d: Vector2i in steps:
			if _dry(c + d * r):
				middle = c + d * r
				found = true
				break
		if found:
			break
	var best := middle
	var best_far := 0
	var turn := rng.random() * 2 * PI
	for k in range(8):
		var a := turn + k * PI / 4
		var goal := rng.randint(DEN[0], DEN[1])
		var far := 0
		while far < goal and _dry(_ray(middle, a, far + 1)):
			far += 1
		if far > best_far:
			best = _ray(middle, a, far)
			best_far = far
		if far == goal:
			break
	return Vector2i(posmod(best.x, w.voxels()), best.y)


static func _ray(from: Vector2i, a: float, far: int) -> Vector2i:
	return from + Vector2i(Rules.rounded(far * cos(a)), Rules.rounded(far * sin(a)))


## The hunts whose monster is still alive in a tile, and the animals lost there.
func dens(tile: Vector2i) -> Array:
	return open.filter(func(q: Quest) -> bool: return q.kind in ["hunt", "stray"] and not q.done() and q.tile == tile)


## Columns from a place to the den of a hunted monster.
func gap(q: Quest, at: Vector2i) -> Vector2i:
	var d := den_of(q) - at
	return Vector2i(posmod(d.x + w.voxels() / 2, w.voxels()) - w.voxels() / 2, d.y)


## The hunt whose monster notices a party at this column, or the lost animal that does.
func near(at: Vector2i) -> Quest:
	for q: Quest in dens(at / World.TILE):
		if q.den == null:                                    # nobody has looked at the ground yet, see ``prepare``
			continue
		var d := gap(q, at)
		if maxi(absi(d.x), absi(d.y)) <= DEN_REACH:
			return q
	return null


## The fight against a hunted monster and whatever keeps it company, sized for the party as in a dungeon.
func encounter(q: Quest, party: Party, seed_: int, dark: int) -> Encounter:
	var rng := Lattice.rng(["quest-fight", seed_])
	var scale := Delve.pack_scale(party.members.filter(func(m: Hero) -> bool: return m.alive()).size(), party.members.size())
	var spawn := func(t: Dictionary, n: int) -> Array: return range(n).map(func(_i: int) -> Monster: return Monster.spawn(t, rng))
	if q.kind == "stray":                                    # only what has cornered it; it fights with nobody
		return Encounter.new(party.members, [spawn.call(Delve.monster_template(q.species, q.foe_level), maxi(1, Rules.rounded(q.guards * scale)))], seed_, {"dark": dark})
	var heads := Rules.rounded(q.guards * scale)
	var groups := [spawn.call(Delve.monster_template(q.species, maxi(1, q.foe_level - 1)), heads)] if heads else []
	groups.append(spawn.call(Delve.monster_template(q.species, q.foe_level, true, q.name, null, sqrt(scale)), 1))
	return Encounter.new(party.members, groups, seed_, {"dark": dark})


## The hunted monster is dead, or the lost animal safe.
func beaten(q: Quest) -> void:
	advance(q, q.count)


# --------------------------------------------------------------- telling ----
func payer_name(q: Quest) -> String:
	var where: String = w.sites[q.payer].name
	if q.kind == "defend":
		return "the garrison of " + where
	return "%s in %s" % [q.person.get_slice(",", 0), where] if q.person else "the hall of the %s in %s" % [Reputation.about(q.faction).name, where] if q.desk().begins_with("hall") else "the mission hall of " + where


func _toward(a: Vector2i, b: Vector2i, party: Party) -> String:
	var how := way(a, b)
	var long := travel(a, b, party.level()) if how and Ranks.on else ""
	return "%s, %s" % [how, long] if long else how


## Where a quest stands and where to go next. ``at``: the column of the party; ``below``: it is in a dungeon.
func state(q: Quest, party: Party, at: Vector2i, below: bool) -> String:
	var tile := Vector2i(posmod(at.x, w.voxels()), at.y) / World.TILE
	var payer := w.sites[q.payer]
	if q.kind == "defend":
		var there := way(tile, q.tile)
		return "%s%s" % [keeps.text(payer) if keeps else "", " Go %s." % there if there else " The party is there."]
	if q.kind != "letter" and ready(q, party):
		var home := _toward(tile, Vector2i(payer.x, payer.y), party)
		return "%sCollect the reward %s %s, %s." % ["Done. " if q.done() else "The party has all %d. " % q.count,
			"from %s in" % q.person.get_slice(",", 0) if q.person else "at the hall of the %s in" % Reputation.about(q.faction).name if q.faction else "at the mission hall of", payer.name, home if home else "right here"]
	var text := ""
	if q.kind in GOODS:
		text = "%d of %d %s. " % [carried(q, party), q.count, "gathered" if CRAFT.has(q.kind) else "in the packs"]
	elif q.kind == "rescue" and q.progress:
		text = "Found. Lead them out. "
	elif q.kind == "cull":
		text = "%d of %d slain. " % [q.progress, q.count]
	if q.tile != tile:
		return text + "Go %s." % _toward(tile, q.tile, party)
	if CRAFT.has(q.kind):
		return text + ("Searching the ground (E) shows where to dig (B)." if q.kind == "ore" else "Searching the ground (E) shows what grows here, G gathers it.")
	if q.kind in ["hunt", "stray"] and not below:
		var d := gap(q, at)
		if atlas and not atlas.knows(den_of(q)):
			return text + ("Its trail leads %s." if q.kind == "hunt" else "Small tracks lead %s.") % _wind(d)
		return text + "%s is %s." % ["The den" if q.kind == "hunt" else q.name, _steps(d)]
	if q.dungeon >= 0:
		if below:
			return text + ("" if q.progress else "Look on floor %d." % q.depth)
		var e := dungeons.stair(w.sites[q.dungeon])
		var d := Vector2i(posmod(e.x - at.x + w.voxels() / 2, w.voxels()) - w.voxels() / 2, e.y - at.y)
		if atlas and not atlas.knows(at + d):
			return text + "The way down must be somewhere to the %s." % _wind(d)
		return text + "The way down is %s." % _steps(d)
	return text + ("Hand it in at the mission hall." if q.kind == "letter" else "The party is there.")


static func _wind(d: Vector2i) -> String:
	return COMPASS[posmod(roundi(Vector2(d).angle() / (PI / 4)), 8)]


static func _steps(d: Vector2i) -> String:
	var n := maxi(absi(d.x), absi(d.y))
	return "%s %s" % [Words.count(n, "step"), COMPASS[posmod(roundi(Vector2(d).angle() / (PI / 4)), 8)]] if n else "right here"


# ---------------------------------------------------------------- reward ----
## The materials that open quests ask for and of which the party was shown a piece.
func shown() -> Array:
	return open.filter(func(q: Quest) -> bool: return CRAFT.has(q.kind)).map(func(q: Quest) -> String: return q.goods)


## Pieces of the wanted goods that the living carry. Of ore and plants only what they gathered for it.
static func carried(q: Quest, party: Party) -> int:
	var n := 0
	for m: Hero in party.members:
		n += m.count(q.goods) if m.alive() else 0
	return mini(n, q.progress) if CRAFT.has(q.kind) else n


## The party has dug or picked something: [item, pieces, ...]. A piece counts for one quest, the oldest first.
func gathered(items: Array) -> void:
	for t: Array in items:
		var n: int = t[1]
		for q in open:
			if CRAFT.has(q.kind) and q.goods == t[0].key:
				var used := mini(n, q.count - q.progress)
				q.progress += used
				n -= used


## Whether only the way to the one who pays is left.
func ready(q: Quest, party: Party) -> bool:
	return q.done() or q.kind == "letter" or (q.kind in GOODS and carried(q, party) >= q.count)


## Whether this settlement pays for the quest now.
func fulfilled(q: Quest, site: Records.Site, party: Party) -> bool:
	return q.payer == site.id and ready(q, party)


func due(site: Records.Site, party: Party) -> Array:
	return open.filter(func(q: Quest) -> bool: return fulfilled(q, site, party))


## Item -> pieces that quests ask for, so that nobody sells them by accident.
func wanted() -> Dictionary:
	var out := {}
	for q in open:
		if q.kind in GOODS:
			out[q.goods] = out.get(q.goods, 0) + q.count
	return out


## Experience for each living member, divided by their number. One quest never pays more than ``LEVEL_SHARE`` of the way to the next level.
static func shares(q: Quest, party: Party) -> Dictionary:
	var up := party.members.filter(func(m: Hero) -> bool: return m.alive())
	var out := {}
	for m: Hero in up:
		out[m] = int(minf(q.xp * Rules.few(party.members.size()) * Rules.xp_share(m.level, q.level, party.members.size()) / (party.members.size() if Ranks.on else up.size()), LEVEL_SHARE * (m.xp_for(m.level + 1) - m.xp_for(m.level))))
	return out


## "120 gold, 85 experience each, Long Sword".
static func reward(q: Quest, party: Party) -> String:
	var all := shares(q, party)
	var sum := 0
	for m: Hero in all:
		sum += all[m]
	var parts := ["%d gold" % q.gold]
	if q.xp:
		parts.append("%d experience each" % Rules.rounded(sum / float(maxi(1, all.size()))))
	if q.item and Rules.has_item(q.item[0]):
		parts.append(Words.stack(Rules.item(q.item[0]), q.item[1]))
	return ", ".join(parts)


## Collects the reward: {ok, text, items: [item, pieces, hero or null]}. The level itself is taken by the player.
func claim(q: Quest, site: Records.Site, party: Party) -> Dictionary:
	var up := party.members.filter(func(m: Hero) -> bool: return m.alive())
	if q not in open or not fulfilled(q, site, party) or up.is_empty():
		return {"ok": false, "text": "There is nothing to collect for that here."}
	var left := q.count if q.kind in GOODS else 0
	for m: Hero in up:
		left -= m.take(q.goods, left) if left else 0
	var text := "%s: done. The party receives %s." % [q.title, reward(q, party)]
	var all := shares(q, party)
	for m: Hero in all:
		m.gain_xp(all[m], m is Beast)                       # a beast grows by itself
	var purses := Party.handy(up)
	for i in range(purses.size()):
		purses[i].gold += q.gold / purses.size() + int(i < q.gold % purses.size())
	var items := []
	if q.item and Rules.has_item(q.item[0]):
		var it := Rules.item(q.item[0])
		for t: Array in Loot.hand_out(up, it, q.item[1]):
			items.append([it, t[1], t[0]])
			text += " " + Loot.handed_text(it, t[0], t[1])
	open.erase(q)
	finished += 1
	news.append([q, "paid"])
	return {"ok": true, "text": text, "items": items}


# ------------------------------------------------------------------ save ----
func to_dict() -> Dictionary:
	var plain := func(all: Array) -> Array: return all.map(func(q: Quest) -> Dictionary: return q.to_dict())
	var out := {}
	for key: String in boards:
		if boards[key][0] == week():
			out[key] = [boards[key][0], plain.call(boards[key][1])]
	return {"next": _next, "finished": finished, "open": plain.call(open), "boards": out}


func load_from(d: Dictionary) -> void:
	_next = int(d.get("next", 1))
	finished = int(d.get("finished", 0))
	open.assign(d.get("open", []).map(func(q: Dictionary) -> Quest: return Quest.from_dict(q)))
	boards.clear()
	for key: String in d.get("boards", {}):
		boards[key] = [int(d.boards[key][0]), d.boards[key][1].map(func(q: Dictionary) -> Quest: return Quest.from_dict(q))]
