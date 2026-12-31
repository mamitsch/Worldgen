class_name Danger
extends RefCounted
## Danger zones: where the world is tame, where it is deadly, and where a party can begin. See ``worldgen/stages/danger.py``.
##
## Every tile has a tier from 1 (farmland) to 9 (land that only the strongest ever leave), laid out like mountains around the
## hearts, each with a dungeon under it. The tier sets the level of the monsters.

const TIERS := 9
const LEVELS := [2.0, 3.0, 5.0, 7.0, 10.0, 13.0, 17.0, 20.0, 23.0]     # monster level of the land per tier
const HEADS := [3.0, 3.0, 3.0, 3.0, 3.0, 3.5, 4.0, 5.0, 6.5]           # ... and the heads of its packs
const HEADS_FROM := 3                   # below this tier a loner stays alone
const FLOORS_PER_TIER := 3
const WORDS := ["peaceful", "watchful", "restless", "dangerous", "perilous", "deadly", "dreadful", "nightmarish", "apocalyptic"]
const REACH := 9                        # tiles: beyond this places and hearts have no say
const LAIR_NAMES := [["Black", "Howling", "Drowned", "Ashen", "Hungry", "Silent", "Broken", "Crimson", "Blind", "Weeping", "Thorned", "Hollow", "Pale",
	"Rusted", "Shivering", "Gnawed", "Sunken", "Nameless", "Burning", "Moonless"],
	["Maw", "Pit", "Chasm", "Throat", "Barrow", "Gullet", "Rift", "Den", "Sink", "Stair", "Well", "Cleft"]]

const HEARTS := [[9, 1.0], [8, 1.0], [7, 2.0], [6, 3.0], [5, 6.0], [4, 7.0], [3, 5.0]]      # per 400 tiles of land in reach
const GREAT := 7                        # hearts from this tier on keep away from each other
const SLOPE := [[8, 2.0], [6, 1.6], [1, 1.4]]       # tiers lost per tile, from this tier up
const RAGGED := 0.35
const CALM := 0.62                      # share of the land that is tier 1 before hearts are set ...
const WILD := 0.10                      # ... and the share that is tier 3
const START_SHARE := 1.0 / 45.0
const MIN_STARTS := 4
const START_RADIUS := 1.5
const START_SLOPE := 1.5
const SETTLED := {"city": 2, "town": 2, "village": 3, "hamlet": 4}      # highest tier at a living place
const SETTLED_SLOPE := 2.0
const INN_DISTANCE := 4.0
const REST_SLOPE := [2, 4]
const REST_DISTANCE := 3.0
const GROW_WITHIN := 4                  # tiles on foot from a start to land of tier 2 or more
const SUMMIT_AREA := 60

var w: World
var dry := PackedByteArray()
var reach := PackedByteArray()
var area := 0                           # tiles in reach
var wildness: PackedFloat64Array
var _ground: PackedFloat64Array         # how wild the land is before hearts are set
var _lust: PackedFloat64Array           # where a heart would like to lie
var _ragged: PackedFloat64Array


static func run(world: World) -> void:
	Danger.new(world).lay()


## Monster level of the land in a zone.
static func level_of(tier: int) -> float:
	return LEVELS[clampi(tier, 1, TIERS) - 1]


## The tier whose monster level is nearest.
static func tier_of(level: float) -> int:
	var best := 0
	for i in range(TIERS):
		if absf(LEVELS[i] - level) < absf(LEVELS[best] - level):
			best = i
	return best + 1


static func max_floors(tier: int) -> int:
	return FLOORS_PER_TIER * clampi(tier, 1, TIERS)


static func has_inn(s: Records.Site) -> bool:
	return s.stands() and s.rank in ["city", "town", "village"]


func _init(world: World) -> void:
	w = world
	var n := w.w * w.h
	dry.resize(n)
	for i in range(n):
		dry[i] = int(not w.f.ocean[i] and w.f.water[i] != World.WATER_LAKE)
	reach = reachable()
	for v in reach:
		area += v
	wildness = Fauna.wildness(w)
	var wild := Grid.normalize(wildness)
	_ground = noise("danger-ground", 6.0)
	_lust = noise("danger-hearts", 4.0)
	_ragged = noise("danger-edge", 2.4)
	for i in range(n):
		_ground[i] = wild[i] + 0.4 * _ground[i]
		_lust[i] = wild[i] + 0.35 * _lust[i]
		_ragged[i] = 1.0 + RAGGED * (2.0 * _ragged[i] - 1.0)
	for s in w.sites:                                       # a heart lies in the wilds, or better under an old ruin or vault
		if not _lived_in(s):
			_lust[s.y * w.w + s.x] += 0.5


static func _lived_in(s: Records.Site) -> bool:
	return s.stands() and s.kind != "precursor_vault"


func noise(key: String, tiles: float) -> PackedFloat64Array:
	return Grid.normalize(w.fbm(key, maxi(w.h, w.w) / tiles, 2))


## Lays the zones out, tamer or bolder after what was wrong, until the world has what a game needs.
func lay() -> void:
	var tame := 0
	var bold := 0
	var rough := 0
	var best := []
	for _try in range(6):
		var laid := lay_out(tame, bold, rough)
		var wrong := faults(laid)
		if best.is_empty() or wrong.size() < best[0]:
			best = [wrong.size(), laid]
		if wrong.is_empty():
			break
		tame += int("wild" in wrong)
		rough += int("starts" in wrong)
		bold += int("low" in wrong or "gap" in wrong)
	w.f.danger = best[1][0]
	w.hearts.assign(best[1][1])
	w.starts.assign(best[1][2])
	var level := Grid.filled(w.w * w.h, 0.0)
	for i in range(level.size()):
		level[i] = LEVELS[w.f.danger[i] - 1]
	w.f.wild_level = level
	_dig_lairs()


# ---------------------------------------------------------------- land ----
const JOINED := 5                       # from this edition of the world on land with an inn but no city is joined with the rest


## The largest place with an inn on every landmass that has no city: its array stone knows those of the cities, as they know each other.
static func gateways(world: World) -> Array[Records.Site]:
	var out: Array[Records.Site] = []
	if world.edition < JOINED:
		return out
	var seen := PackedByteArray()                            # land with a city, then land that has its gateway
	seen.resize(world.w * world.h)
	var homes: Array = world.sites.filter(func(s: Records.Site) -> bool: return has_inn(s) and not Roads._wet(world, s.y * world.w + s.x))
	for s: Records.Site in Records.ordered(homes, func(o: Records.Site) -> Array: return [["city", "town", "village"].find(o.rank), -o.population, o.id]):
		var tile := s.y * world.w + s.x
		if seen[tile]:
			continue
		if s.rank != "city":
			out.append(s)
		seen[tile] = 1
		var todo := [tile]
		while todo:
			var at: int = todo.pop_back()
			for d in Roads.WAYS.slice(0, 4):
				var n := Roads._beside(world, at % world.w, at / world.w, d)
				if n >= 0 and not seen[n] and not Roads._wet(world, n):
					seen[n] = 1
					todo.append(n)
	return out


## Land a party can get to: the waystones of the cities know each other, and from there it goes on foot.
func reachable() -> PackedByteArray:
	var from := PackedInt32Array()
	for s in gateways(w):
		from.append(s.y * w.w + s.x)
	for s in w.sites:
		if s.stands() and s.rank == "city" and dry[s.y * w.w + s.x]:
			from.append(s.y * w.w + s.x)
	if from:
		return landmass(from)
	var best := []                                          # no city at all: the landmass with the most places to start
	var seen := {}
	for s in w.sites:
		var tile := s.y * w.w + s.x
		if not has_inn(s) or not dry[tile] or seen.has(tile):
			continue
		var part := landmass(PackedInt32Array([tile]))
		var row := [0, 0]
		for o in w.sites:
			row[0] += int(has_inn(o) and part[o.y * w.w + o.x])
		for i in range(part.size()):
			if part[i]:
				seen[i] = true
				row[1] += 1
		if best.is_empty() or best[0] < row:
			best = [row, part]
	return best[1] if best else dry


## All dry land that can be walked to from the given tiles.
func landmass(from: PackedInt32Array) -> PackedByteArray:
	var part := PackedByteArray()
	part.resize(dry.size())
	for t in from:
		part[t] = 1
	var todo := from.duplicate()
	while todo:
		var at := todo[-1]
		todo.resize(todo.size() - 1)
		for n in _beside(at):
			if dry[n] and not part[n]:
				part[n] = 1
				todo.append(n)
	return part


func _beside(tile: int) -> PackedInt32Array:
	var x := tile % w.w
	var y := tile / w.w
	var out := PackedInt32Array([y * w.w + posmod(x + 1, w.w), y * w.w + posmod(x - 1, w.w)])
	if y + 1 < w.h:
		out.append(tile + w.w)
	if y > 0:
		out.append(tile - w.w)
	return out


## [tile, distance] of the tiles within ``REACH`` of a place.
func around(x: int, y: int) -> Array:
	var out := []
	for ty in range(maxi(0, y - REACH), mini(w.h, y + REACH + 1)):
		for d in range(-mini(REACH, (w.w - 1) / 2), mini(REACH, w.w / 2) + 1):
			out.append([ty * w.w + posmod(x + d, w.w), sqrt(d * d + (ty - y) * (ty - y))])
	return out


func apart(a: Vector2i, b: Vector2i) -> float:
	var dx := absi(a.x - b.x)
	dx = mini(dx, w.w - dx)
	return sqrt(dx * dx + (a.y - b.y) * (a.y - b.y))


## Tiles to walk over land to the nearest land of tier 2 or more; one more than ``GROW_WITHIN`` where it is farther.
func _steps_to_growth(zones: PackedInt32Array) -> PackedInt32Array:
	var out := PackedInt32Array()
	out.resize(zones.size())
	var edge := PackedInt32Array()
	for i in range(zones.size()):
		out[i] = GROW_WITHIN + 1
		if zones[i] >= 2 and dry[i]:
			out[i] = 0
			edge.append(i)
	for n in range(1, GROW_WITHIN + 1):
		var next := PackedInt32Array()
		for tile in edge:
			for t in _beside(tile):
				if dry[t] and out[t] > n:
					out[t] = n
					next.append(t)
		edge = next
	return out


# -------------------------------------------------------------- layout ----
## Places with an inn in mild, tame country, spread over the world. Best first.
func _pick_starts(bold: int) -> Array[Records.Site]:
	var homes: Array[Records.Site] = []
	var cost := {}
	var near := {}
	for s in w.sites:
		var tile := s.y * w.w + s.x
		if has_inn(s) and reach[tile]:
			homes.append(s)
			near[s.id] = INF
			cost[s.id] = ({"city": 0.0, "town": 0.6, "village": 1.6}[s.rank] + 1.5 * int(w.f.biome[tile] in [Biomes.MOUNTAIN, Biomes.GLACIER, Biomes.TUNDRA])
				+ 0.5 * wildness[tile] + absf(w.f.temperature[tile] - 13.0) / 12.0)
	var want := maxi(2, maxi(MIN_STARTS, int(Grid.rint(area * START_SHARE))) - bold)
	var chosen: Array[Records.Site] = []
	while homes and chosen.size() < want:
		var best: Records.Site = Records.smallest(homes, func(s: Records.Site) -> Array:
			return [cost[s.id] + 4.0 * maxf(0.0, 1.0 - near[s.id] / 6.0), s.id])       # not all in one valley
		homes.erase(best)
		chosen.append(best)
		for s in homes:
			near[s.id] = minf(near[s.id], apart(Vector2i(s.x, s.y), Vector2i(best.x, best.y)))
	return chosen


## One try: [zones, hearts, starts].
func lay_out(tame: int, bold: int, rough: int) -> Array:
	var n := w.w * w.h
	var rng := NpRandom.new(w.seeded(["danger", tame] + ([bold, rough] if bold or rough else [])))
	var homes := _pick_starts(bold)
	# how high the danger may rise at most: low at the places, climbing with the distance
	var lid := Grid.filled(n, TIERS)
	var bare := Grid.filled(n, TIERS)                       # only inns and starts count here
	for s in w.sites:
		if not s.stands() or not SETTLED.has(s.rank):
			continue
		var inn := has_inn(s)
		for t: Array in around(s.x, s.y):
			lid[t[0]] = minf(lid[t[0]], SETTLED[s.rank] + SETTLED_SLOPE * t[1])
			if inn and t[1] < INN_DISTANCE:
				bare[t[0]] = minf(bare[t[0]], lid[t[0]])
	for s in homes:
		for t: Array in around(s.x, s.y):
			var held := 1.0 + START_SLOPE * maxf(0.0, t[1] - START_RADIUS)
			lid[t[0]] = minf(lid[t[0]], held)
			bare[t[0]] = minf(bare[t[0]], held)
	# the ground everything stands on: tiers 1 to 3 after the wildness of the land
	var zones := Grid.filled(n, 1.0)
	var land := PackedFloat64Array()
	for i in range(n):
		if dry[i]:
			land.append(_ground[i])
	if land:
		var lo := Grid.quantile(land, CALM * 0.7 ** rough)
		var hi := Grid.quantile(land, 1.0 - WILD)
		for i in range(n):
			zones[i] += int(_ground[i] > lo) + int(_ground[i] > hi)
	var hearts := _set_hearts(rng, zones, lid, bare, tame, bold) if homes else []
	var out := PackedInt32Array()
	out.resize(n)
	for i in range(n):
		out[i] = clampi(int(Grid.rint(minf(zones[i], lid[i]))), 1, TIERS)
	for h: Vector3i in hearts:
		out[h.y * w.w + h.x] = h.z
	return [out, hearts, _open_starts(homes, out)]


## The peaks of danger, the highest first. Raises ``zones`` around them.
func _set_hearts(rng: NpRandom, zones: PackedFloat64Array, lid: PackedFloat64Array, bare: PackedFloat64Array, tame: int, bold: int) -> Array:
	var n := w.w * w.h
	var rows := rng.jumps(w.h, w.w)
	var cols := rng.jumps(w.w)
	var free := reach.duplicate()
	for s in w.sites:
		if _lived_in(s):
			free[s.y * w.w + s.x] = 0
	var fame := Grid.filled(n, 0.0)                         # near a great heart: the next one lies elsewhere
	var hearts := []
	for h: Array in HEARTS:
		var tier: int = h[0]
		var much: float = h[1] * area / 400.0 * 0.75 ** tame * 1.3 ** bold
		var few := maxi(int(much) + int(rng.random() < fmod(much, 1.0)), int(tier >= TIERS - 1))
		for _k in range(few):
			var roof := lid
			var lift := 0.25
			var top := _highest(free, roof, lift, tier)
			var doomed := hearts.is_empty() and top < tier      # no such wilds here: the farms around the highest heart are lost
			if doomed:
				roof = bare
				top = _highest(free, roof, lift, tier)
				if top < tier:                                  # an inn at every corner: a small, steep zone
					lift = 2.25
					top = _highest(free, roof, lift, tier)
			if top < 3:
				break
			var at := _liked(rng, free, roof, lift, tier, top, fame, rows, cols)
			rng.leap(rows[w.h - 1])
			var x := at % w.w
			var y := at / w.w
			hearts.append(Vector3i(x, y, top))
			var slope := 1.0
			for s: Array in SLOPE:
				if top >= s[0]:
					slope = s[1]
					break
			for t: Array in around(x, y):
				var i: int = t[0]
				var d: float = t[1]
				if doomed and d <= (top - 1) / slope:
					lid[i] = bare[i]
				if top >= GREAT:
					fame[i] = maxf(fame[i], 1.5 * maxf(0.0, 1.0 - d / REACH))
				if d < maxf(1.5, 0.7 * (top - 1) / slope):      # hearts do not crowd each other
					free[i] = 0
				zones[i] = maxf(zones[i], top - slope * maxf(0.0, d - 0.3) * (_ragged[i] if d > 0 else 1.0))
	return hearts


## The highest tier up to ``tier`` a heart could have on free land under a roof.
static func _highest(free: PackedByteArray, roof: PackedFloat64Array, lift: float, tier: int) -> int:
	var top := 0
	for i in range(free.size()):
		if free[i] and roof[i] + lift >= top + 1:
			top = mini(tier, floori(roof[i] + lift))
			if top == tier:
				break
	return top


## The tile a heart of tier ``top`` lies in: the wildest, with some luck. Every tile has a random number of its own, but only those
## that could win are asked for it.
func _liked(rng: NpRandom, free: PackedByteArray, roof: PackedFloat64Array, lift: float, tier: int, top: int, fame: PackedFloat64Array,
		rows: Array[NpRandom.Jump], cols: Array[NpRandom.Jump]) -> int:
	var spots := PackedInt32Array()
	var most := -INF
	for i in range(free.size()):
		if free[i] and mini(tier, floori(roof[i] + lift)) == top:
			spots.append(i)
			most = maxf(most, _lust[i] - (fame[i] if top >= GREAT else 0.0))
	var best := -1
	var score := -INF
	for i in spots:
		var base := _lust[i] - (fame[i] if top >= GREAT else 0.0)
		if base + 0.35 < maxf(most, score):
			continue
		var y := i / w.w
		var v := base + 0.35 * rng.peek(rows[y - 1] if y > 0 else null, cols[i % w.w])
		if v > score:
			score = v
			best = i
	return best


## The places a party can begin in: those held tame, and others that turned out mild, with room and quiet neighbours.
func _open_starts(homes: Array[Records.Site], zones: PackedInt32Array) -> Array:
	var walk := _steps_to_growth(zones)                     # no use to start where there is nothing to grow on
	var starts := {}
	for s: Records.Site in Records.ordered(homes, func(o: Records.Site) -> int: return int(o.rank == "village")):
		var tile := s.y * w.w + s.x
		if zones[tile] == 1 and walk[tile] <= GROW_WITHIN:
			starts[Vector2i(s.x, s.y)] = true
	for s: Records.Site in Records.ordered(w.sites, func(o: Records.Site) -> Array: return [int(o.rank == "village"), o.id]):
		var tile := s.y * w.w + s.x
		if not (has_inn(s) and reach[tile] and zones[tile] == 1 and walk[tile] <= GROW_WITHIN):
			continue
		var here := Vector2i(s.x, s.y)
		if starts.keys().any(func(t: Vector2i) -> bool: return apart(here, t) < REST_DISTANCE):
			continue
		var quiet := true
		for t: Array in around(s.x, s.y):
			if dry[t[0]] and (t[1] < 1.5 and zones[t[0]] > REST_SLOPE[0] or t[1] < 2.5 and zones[t[0]] > REST_SLOPE[1]):
				quiet = false
				break
		if quiet:
			starts[here] = true
	return starts.keys()


## A dungeon entrance under every heart that has no ruin or vault of its own.
func _dig_lairs() -> void:
	var rng := NpRandom.new(w.seeded(["lairs"]))
	var taken := {}
	var names := {}
	for s in w.sites:
		taken[Vector2i(s.x, s.y)] = true
		names[s.name] = true
	for h in w.hearts:
		if taken.has(Vector2i(h.x, h.y)):
			continue
		var s := Records.Site.new()
		for _k in range(50):
			s.name = LAIR_NAMES[0][rng.below(LAIR_NAMES[0].size())]
			s.name += " " + LAIR_NAMES[1][rng.below(LAIR_NAMES[1].size())]
			if not names.has(s.name):
				break
		names[s.name] = true
		s.id = w.sites.size()
		s.kind = "lair"
		s.x = h.x
		s.y = h.y
		s.notes = "heart of a zone of danger %d" % h.z
		w.sites.append(s)


# --------------------------------------------------------------- check ----
## What a layout lacks for a game.
func faults(laid: Array) -> Array[String]:
	var zones: PackedInt32Array = laid[0]
	var out: Array[String] = []
	var inns := 0
	for s in w.sites:
		inns += int(has_inn(s) and reach[s.y * w.w + s.x])
	if laid[2].size() < maxi(1, mini(MIN_STARTS - 1, inns)):
		out.append("starts")
	var low := 0
	var high := 0
	for i in range(zones.size()):
		if reach[i]:
			low += int(zones[i] <= 2)
			high += int(zones[i] >= 8)
	var all := maxi(1, area)
	if low < 0.35 * all or high > 0.08 * all:
		out.append("wild")
	var tops: Array = laid[1].map(func(h: Vector3i) -> int: return h.z)
	tops.sort()
	if all >= SUMMIT_AREA and (tops.is_empty() or tops[-1] < TIERS):
		out.append("low")
	var level: float = LEVELS[1] + FLOORS_PER_TIER          # what the catacombs of the starts and their surroundings teach
	for t: int in tops:
		if level_of(t) > level + 1 and "gap" not in out:
			out.append("gap")
		level = maxf(level, level_of(t) + max_floors(t))
	return out
