class_name Journey
extends RefCounted
## A long way over the world map: days on the road, nights in camp, and whom the party meets. See ``worldgen/play/travel.py``.
##
##     var j := Journey.plan(world, from, to, level)        # null, and ``Journey.why`` says why not
##     j.set_out(minutes)
##     while not j.arrived():
##         if j.must_camp(minutes): ...                     # a night by the rules of ``Camp``, then j.camped()
##         elif j.hour(minutes): ...                        # minutes += j.took; true if somebody is met, see j.tile()

const HOURS_PER_TILE := 6.0             # walking time for a tile of easy land
const ROUGH := 1.5                      # times that in marsh, jungle, badlands, sand and snow ...
const MOUNTAIN := 2.0                   # ... and in the mountains
const DAY := 12                         # walking hours between two camps
const PUSH_ON := 2.0                    # with no more than this left the party walks on instead of camping
const BREAK_CAMP := 6                   # hour of the morning at which it walks on
const MEET := 1.0                       # percent per hour of walking ...
const MEET_PER_LEVEL := 0.5
const MEET_MOST := 6.0
const MEET_SETTLED := 0.25
const DETOUR := 0.5                     # hours on land this many times longer count per level it is above the party
const QUIET := 6.0                      # hours of peace after meeting somebody
const NIGHTFALL := 21
const ROUGH_LAND := [Biomes.GLACIER, Biomes.TUNDRA, Biomes.DESERT_SAND, Biomes.BADLANDS, Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE, Biomes.JUNGLE]
const WAYS := [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(1, -1), Vector2i(-1, 1), Vector2i(-1, -1)]

static var why := ""                    # what is in the way of the last journey that could not be planned

var w: World
var path: Array = []                    # tiles from start to goal, both included
var legs: Array = []                    # walking hours from each tile to the next
var leg := 0
var walked := 0.0                       # hours of that leg
var since_camp := 0.0
var quiet := 0.0
var started := 0
var night_left := 0                     # hours of a night cut short by a raid
var took := 0                           # minutes of the last piece of the way
var rng: PyRandom


static func _wet(world: World, t: Vector2i) -> bool:
	var i := t.y * world.w + t.x
	return world.f.ocean[i] or world.f.water[i] == World.WATER_LAKE


## The quickest way on foot around land that is too dangerous for a party of this level, or null.
## ``known``: how well each tile is known (see ``Atlas``); no way leads over what is blank.
static func plan(world: World, from: Vector2i, to: Vector2i, level: float, known: PackedByteArray = PackedByteArray()) -> Journey:
	why = ""
	var j := Journey.new()
	j.w = world
	if from == to:
		why = "The party is there already."
		return null
	if known and not known[to.y * world.w + to.x]:
		why = "The map is blank there. Somebody has to go and see, or sell the party a better map."
		return null
	if world.f.ocean[to.y * world.w + to.x]:
		why = "The party has no ship to cross the sea."
		return null
	if _wet(world, to):
		why = "There is no dry ground to stand on there."
		return null
	var n := world.w * world.h
	var slow := PackedFloat64Array()
	var dread := PackedFloat64Array()
	var wet := PackedByteArray()
	for i in range(n):
		wet.append(int(world.f.ocean[i] or world.f.water[i] == World.WATER_LAKE))
		var b: int = world.f.biome[i]
		slow.append(1.0 if wet[i] else MOUNTAIN if b == Biomes.MOUNTAIN else ROUGH if b in ROUGH_LAND else 1.0)
		dread.append(1.0 + DETOUR * maxf(0.0, world.f.wild_level[i] - level - 1.0))
	var best := PackedFloat64Array()
	best.resize(n)
	best.fill(INF)
	var came := PackedInt32Array()
	came.resize(n)
	came.fill(-1)
	var start := from.y * world.w + from.x
	var goal := to.y * world.w + to.x
	best[start] = 0.0
	var heap := [[0.0, start]]
	while heap:
		var top: Array = Life._pop(heap)
		var i: int = top[1]
		if i == goal:
			break
		if top[0] > best[i]:
			continue
		var x := i % world.w
		var y := i / world.w
		for d: Vector2i in WAYS:
			var ny := y + d.y
			if ny < 0 or ny >= world.h:
				continue
			var k := ny * world.w + posmod(x + d.x, world.w)
			if known and not known[k] or wet[k] or (d.x and d.y and wet[y * world.w + posmod(x + d.x, world.w)] and wet[ny * world.w + x]):
				continue
			var c: float = top[0] + HOURS_PER_TILE * (sqrt(2.0) if d.x and d.y else 1.0) * (slow[i] + slow[k]) / 2 * dread[k]
			if c < best[k] - 1e-9:
				best[k] = c
				came[k] = i
				Life._push(heap, [c, k])
	if came[goal] < 0:
		why = "No way that the party knows leads there. It has to find one, or somebody has to show it one on a map." if known else "No way on foot leads there: water lies between. Only an array stone reaches that land."
		return null
	var at := goal
	while at != start:
		j.path.push_front(Vector2i(at % world.w, at / world.w))
		var before := came[at]
		var straight := at % world.w == before % world.w or at / world.w == before / world.w
		j.legs.push_front(HOURS_PER_TILE * (1.0 if straight else sqrt(2.0)) * (slow[at] + slow[before]) / 2)
		at = before
	j.path.push_front(from)
	return j


func hours() -> float:
	var sum := 0.0
	for h: float in legs:
		sum += h
	return sum


## Camps to expect when the party sets out at a time of the day.
func nights(minutes: int) -> int:
	var left := hours()
	var day := minf(DAY, 0.0 if _is_night(minutes) else ceilf((NIGHTFALL * 60 - minutes % 1440) / 60.0))
	var n := 0
	while left - day > PUSH_ON + 1e-9:
		left -= day
		day = DAY
		n += 1
	return n


## "31 hours on foot, 2 nights in camp".
func words(minutes: int) -> String:
	var n := nights(minutes)
	return Words.count(ceili(hours()), "hour") + " on foot" + (", %s in camp" % Words.count(n, "night") if n else "")


## The most dangerous tile on the way.
func worst() -> Vector2i:
	return Records.largest(path.slice(1), func(t: Vector2i) -> float: return w.f.wild_level[t.y * w.w + t.x])


func set_out(minutes: int) -> void:
	started = minutes
	rng = w.rng(["road", minutes, path[0].x, path[0].y, path[-1].x, path[-1].y])


## The tile the party is in: a border is crossed half-way along a leg.
func tile() -> Vector2i:
	return path[-1] if arrived() else path[leg + int(walked >= legs[leg] / 2)]


## Where it is on the map, in tiles.
func place() -> Vector2:
	if arrived():
		return Vector2(path[-1]) + Vector2(0.5, 0.5)
	var d := Vector2(path[leg + 1] - path[leg])
	d.x -= signf(d.x) * w.w if absf(d.x) > 1 else 0.0       # over the edge of the map
	return Vector2(path[leg]) + Vector2(0.5, 0.5) + d * walked / legs[leg]


func left() -> float:
	var sum := -walked
	for h: float in legs.slice(leg):
		sum += h
	return maxf(0.0, sum)


func arrived() -> bool:
	return leg >= legs.size()


static func _is_night(minutes: int) -> bool:
	return minutes % 1440 < 5 * 60 or minutes % 1440 >= NIGHTFALL * 60


func must_camp(minutes: int) -> bool:
	return left() > PUSH_ON and (since_camp >= DAY - 0.01 or _is_night(minutes))


## Hours until the party walks on after a night, at least those of a full one.
static func sleep_until_morning(minutes: int) -> int:
	return clampi(ceili(posmod(BREAK_CAMP * 60 - minutes % 1440, 1440) / 60.0), Camp.HOURS, 12)


func camped() -> void:
	since_camp = 0.0


func settled() -> bool:
	var s := w.layout.site_in(tile().y * w.w + tile().x)
	return s != null and Towns.tier_of(s) > 0


func danger() -> float:
	return w.f.wild_level[tile().y * w.w + tile().x]


## Percent chance per hour of walking that something meets the party here.
func chance() -> float:
	return clampf(MEET + MEET_PER_LEVEL * danger(), 0, MEET_MOST) * (MEET_SETTLED if settled() else 1.0)


## Up to an hour of walking within one leg. True if somebody may be met.
func hour(peace: bool) -> bool:
	var step := minf(1.0, legs[leg] - walked)
	if DAY - since_camp > 0.01:                             # stop on time in the evening
		step = minf(step, DAY - since_camp)
	var met := quiet <= 0 and not peace and rng.random() * 100 < chance() * step
	took = maxi(1, Rules.rounded(step * 60))
	walked += step
	since_camp += step
	quiet = maxf(0, quiet - step)
	if walked >= legs[leg] - 1e-6:
		leg += 1
		walked = 0.0
	return met


## "2 days and 3 hours".
func since(minutes: int) -> String:
	var h := Rules.rounded((minutes - started) / 60.0)
	var parts := []
	if h / 24:
		parts.append(Words.count(h / 24, "day"))
	if h % 24:
		parts.append(Words.count(h % 24, "hour"))
	return " and ".join(parts) if parts else "a short while"
