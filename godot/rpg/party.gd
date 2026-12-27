class_name Party
extends RefCounted
## Up to six heroes in marching order, see ``Ranks`` for who stands where. See ``Party`` in ``worldgen/rpg/character.py``.

const SIZE := 6
const POUCH := 3                     # spirit beasts that rest in the beast pouch at most
const FRONT := 3                     # by the rules of the Python game

var members: Array[Hero] = []
var pouch: Array[Hero] = []          # spirit beasts that rest: they neither fight nor learn
var waiting: Array[Hero] = []        # heroes who stay behind, to be found at any inn
var lit := true                      # whether the light is on, see ``Light``
var lamp := ""                       # what gives it; "" for a light nobody counts
var fuel := 0                        # minutes the burning torch has left


static func ready_made(seed_: int) -> Party:
	var out := Party.new()
	for who: Array in Rules.table("party"):
		out.add(Hero.create(who[0], who[1], who[2], {"sex": "female" if Rules.entry("classes", who[2]).sex == "female" else "male", "seed": seed_}))
	return out


func add(h: Hero) -> bool:
	if h == null or members.size() >= SIZE:
		return false
	members.append(h)
	_count()
	return true


func remove(h: Hero) -> void:
	members.erase(h)
	_count()


# ------------------------------------------------ beasts and changing places ----
## How many more spirit beasts can come along, at the side of the party or in the pouch.
func beast_room() -> int:
	return SIZE - members.size() + POUCH - pouch.size()


## A new spirit beast takes a free place, else it rests in the pouch. False when there is no room at all.
func welcome(b: Beast) -> bool:
	if add(b):
		return true
	if pouch.size() >= POUCH:
		return false
	pouch.append(b)
	return true


## Lets a resting beast out. ``instead``: the beast that goes into the pouch for it, in its place.
func call_out(b: Beast, instead: Beast = null) -> bool:
	if instead:
		pouch[pouch.find(b)] = instead
		members[members.find(instead)] = b
		_count()
		return true
	if not add(b):
		return false
	pouch.erase(b)
	return true


func rest(b: Beast) -> bool:
	if pouch.size() >= POUCH or members.size() < 2:
		return false
	remove(b)
	pouch.append(b)
	return true


## The beast goes its own way, for good.
func set_free(b: Beast) -> void:
	pouch.erase(b)
	remove(b)


## Whether a hero may stay at an inn: somebody must be left to lead.
func can_leave(h: Hero) -> bool:
	return not h is Beast and members.any(func(m: Hero) -> bool: return m != h and m.alive() and not m is Beast)


## A hero stays at the inn with everything they carry.
func leave(h: Hero) -> void:
	remove(h)
	waiting.append(h)


func fetch(h: Hero) -> bool:
	if not add(h):
		return false
	waiting.erase(h)
	return true


## Tells the members how many share the packing: in a small party each packs more. Beasts carry nothing.
func _count() -> void:
	var packing := members.filter(func(m: Hero) -> bool: return not m is Beast).size()
	for m in members:
		m.party_of = maxi(1, packing)


## Those with hands, a pack and a purse. If only beasts are left, they must do.
static func handy(of: Array) -> Array:
	var out := of.filter(func(m: Hero) -> bool: return not m is Beast)
	return out if out else of


## Mean level of the living.
func level() -> float:
	return _mean(func(m: Hero) -> int: return m.level)


func speed() -> float:
	return _mean(func(m: Hero) -> int: return m.attr("spd"))


func _mean(of: Callable) -> float:
	var up := members.filter(func(m: Hero) -> bool: return m.alive())
	var sum := 0.0
	for m: Hero in up:
		sum += of.call(m)
	return sum / up.size() if up else 1.0


## The hero of a place changes places with the one ``by`` further back.
func move(at: int, by: int) -> int:
	var to := clampi(at + by, 0, members.size() - 1)
	var h := members[at]
	members[at] = members[to]
	members[to] = h
	return to


func leader() -> Hero:
	for m: Hero in handy(members.filter(func(h: Hero) -> bool: return h.alive())):
		return m
	return members[0]


## Do all who are up see without a light by moonlight (1) or in total darkness (2)?
func sees_in(dark: int) -> bool:
	return members.all(func(m: Hero) -> bool: return not m.alive() or Encounter.BLINDNESS[m.sight()][dark] == 0)


func to_list() -> Array:
	return members.map(func(m: Hero) -> Dictionary: return m.to_dict())


static func from_list(rows: Array) -> Party:
	var out := Party.new()
	for r: Dictionary in rows:
		out.add(Hero.from_dict(r))
	return out
