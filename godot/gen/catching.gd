class_name Catching
extends RefCounted
## The game of catching small animals, without anything of the screen: ``step`` lets time pass, ``reach_for`` is a try. Only in the Godot game.
##
## Two of them. What flies is in the air of a field, and a net circles among them in ways that nobody foresees: a try closes it, and who is in it
## is caught. What runs, hops and crawls sits in nine holes and looks out of them for a moment, more of them than one has seen: a try is at one hole.
## Both end when the time or the tries are over, or when all are caught. The more nimble the hero, the wider the net, the longer they stay out of
## their holes, and the more tries. ``view/catch_view.gd`` shows it; ``SmallLife.caught`` tells what it brings.

const ROOM := Vector2(10, 6)             # the field, in lengths of which a bird is about one and a half
const HOLES := Vector2i(3, 3)
const TIME := {true: 12.0, false: 14.0}  # seconds, for what flies and for what does not
const TRIES := {true: 2, false: 4}
const CLOSED := 0.45                     # seconds until the net is open again
const HIDDEN := 3                        # more of them in the holes than one has seen
const LOOKS := 2                         # times that one looks out before it is off through its tunnels
const SPEED := {"flutter": 1.9, "drift": 1.6, "dart": 2.8, "wheel": 3.2, "hop": 2.4}      # lengths a second; birds that hop are up in the air by then
const STAYS := {"scurry": 0.66, "hop": 0.64, "crawl": 0.74}      # seconds out of the hole
const EDGE := 0.7                        # how near to the rim of the field they come


class Quarry:
	var at := Vector2.ZERO
	var way := Vector2.RIGHT
	var turn := 0.0                      # seconds until it changes its mind
	var goal := Vector2.ZERO
	var scared := 0.0
	var looks := 0                       # times it was out of its holes
	var caught := -1.0                   # seconds since then, or -1


var group: SmallLife.Group
var flies := false
var time := 0.0                         # that is left
var whole := 0.0                        # that there was
var tries := 0
var all_tries := 0
var quarry: Array[Quarry] = []
var over := false

var net := ROOM / 2
var wide := 1.0                         # half of the net
var closed := 0.0                       # seconds until it opens again
var _way := Vector2.ZERO
var _goal := ROOM / 2
var _turn := 0.0

var holes: Array[Dictionary] = []       # {who: Quarry or null, out: seconds, stays: seconds}
var stays := 1.0
var _next := 0.6
var _last := -1

var _pace := 1.0
var _rng := RandomNumberGenerator.new()


## ``pace``: how fast things move, 1 for the calm game.
func _init(g: SmallLife.Group, who: Hero, pace: float = 1.0, dice: int = -1) -> void:
	group = g
	_pace = pace
	if dice >= 0:
		_rng.seed = dice
	else:
		_rng.randomize()
	flies = in_the_air(g.kind)
	var nimble := Rules.stat_bonus(who.attr("dex"))
	whole = TIME[flies]
	all_tries = TRIES[flies] + nimble / 3 + (g.many / 4 if flies else 0)
	wide = minf(0.92 + 0.04 * nimble, 1.25)
	stays = STAYS.get(g.kind.move, 1.0) * (1 + minf(0.04 * nimble, 0.3)) / pace
	for i in range(g.many + (0 if flies else HIDDEN)):
		var q := Quarry.new()
		q.at = Vector2(_rng.randf_range(EDGE, ROOM.x - EDGE), _rng.randf_range(EDGE, ROOM.y - EDGE))
		q.goal = q.at
		quarry.append(q)
	if not flies:
		for i in range(HOLES.x * HOLES.y):
			holes.append({"who": null, "out": 0.0, "stays": 0.0})
	time = whole
	tries = all_tries


static func in_the_air(kind: Dictionary) -> bool:
	return kind.has("wings") or kind.move in ["flutter", "drift", "dart", "wheel"]


func caught() -> int:
	return quarry.filter(func(q: Quarry) -> bool: return q.caught >= 0).size()


## The middle of a hole on the field.
static func hole_at(i: int) -> Vector2:
	return (Vector2(i % HOLES.x, i / HOLES.x) + Vector2(0.5, 0.62)) * ROOM / Vector2(HOLES)


static func hole_near(at: Vector2) -> int:
	var c := Vector2i((at / ROOM * Vector2(HOLES)).floor()).clamp(Vector2i.ZERO, HOLES - Vector2i.ONE)
	return c.y * HOLES.x + c.x


## ``live``: whether the clock runs; before and after the game they only move.
func step(delta: float, live: bool = true) -> void:
	for q: Quarry in quarry:
		if q.caught >= 0:
			q.caught += delta
	closed = maxf(0, closed - delta)
	if flies:
		_fly(delta)
	elif live and not over:
		_look_out(delta)
	if live and not over:
		time = maxf(0, time - delta)
		over = time == 0 or caught() == quarry.size() or (tries == 0 and closed == 0)


func _fly(delta: float) -> void:
	var speed: float = SPEED[group.kind.move] * _pace
	var low := Vector2(EDGE, EDGE)
	for q: Quarry in quarry:
		if q.caught >= 0:
			continue
		q.turn -= delta
		q.scared = maxf(0, q.scared - delta)
		if q.turn <= 0 or q.at.distance_to(q.goal) < 0.3:
			q.turn = _rng.randf_range(0.7, 1.9)
			q.goal = Vector2(_rng.randf_range(low.x, ROOM.x - low.x), _rng.randf_range(low.y, ROOM.y - low.y))
			if group.many >= SmallLife.SWARM and _rng.randf() < 0.4:      # a swarm keeps together, more or less
				q.goal = (quarry[_rng.randi() % quarry.size()].at + Vector2(_rng.randf_range(-1.4, 1.4), _rng.randf_range(-1.4, 1.4))).clamp(low, ROOM - low)
		q.way = q.way.lerp(q.at.direction_to(q.goal), minf(1, delta * 4))
		q.at = (q.at + q.way * speed * (1 + q.scared) * delta).clamp(low, ROOM - low)
	if closed > 0:
		return
	_turn -= delta
	if _turn <= 0 or net.distance_to(_goal) < 0.4:
		_turn = _rng.randf_range(0.5, 1.4)
		var free := quarry.filter(func(q: Quarry) -> bool: return q.caught < 0)
		_goal = Vector2(_rng.randf() * ROOM.x, _rng.randf() * ROOM.y)
		if free and _rng.randf() < 0.75:                    # around them, seldom quite where they are
			_goal = free[_rng.randi() % free.size()].at + Vector2.from_angle(_rng.randf() * TAU) * _rng.randf_range(0.2, 1.8)
	_way = _way.lerp(net.direction_to(_goal) * (2.6 + 0.35 * speed) * sqrt(_pace), minf(1, delta * 5))
	net = (net + _way * delta).clamp(Vector2(wide, wide) * 0.7, ROOM - Vector2(wide, wide) * 0.7)


func _look_out(delta: float) -> void:
	for h: Dictionary in holes:
		if h.who:
			h.out += delta
			if h.out >= h.stays:
				h.who = null
	_next -= delta
	if _next > 0:
		return
	_next = _rng.randf_range(0.35, 0.95) / _pace
	var out := holes.map(func(h: Dictionary) -> Quarry: return h.who)
	var below := quarry.filter(func(q: Quarry) -> bool: return q.caught < 0 and q.looks < LOOKS and q not in out)
	if below.is_empty() and out.all(func(q: Quarry) -> bool: return q == null):
		time = 0                                             # nobody is left to wait for
	var free := range(holes.size()).filter(func(i: int) -> bool: return holes[i].who == null and i != _last)
	if below and free and out.filter(func(q: Quarry) -> bool: return q != null).size() < 3:
		_last = free[_rng.randi() % free.size()]
		var q: Quarry = below[_rng.randi() % below.size()]
		q.looks += 1
		holes[_last] = {"who": q, "out": 0.0, "stays": stays * _rng.randf_range(0.8, 1.2)}


## A try: closes the net, or grabs into a hole. How many it caught, or -1 where it was none.
func reach_for(hole: int = -1) -> int:
	if over or tries == 0 or closed > 0:
		return -1
	var got := 0
	if flies:
		tries -= 1
		closed = CLOSED
		for q: Quarry in quarry:
			if q.caught < 0:
				if q.at.distance_to(net) <= wide:
					q.caught = 0.0
					got += 1
				else:
					q.scared = 1.0
		return got
	if hole < 0 or hole >= holes.size():
		return -1
	if holes[hole].who:                                     # only a grab at nothing costs a try
		holes[hole].who.caught = 0.0
		holes[hole].who.at = hole_at(hole)
		holes[hole].who = null
		return 1
	tries -= 1
	return 0
