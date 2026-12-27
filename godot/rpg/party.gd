class_name Party
extends RefCounted
## Up to six heroes in marching order, see ``Ranks`` for who stands where. See ``Party`` in ``worldgen/rpg/character.py``.

const SIZE := 6
const POUCH := 3                     # spirit beasts that rest in the beast pouch at most
const FRONT := 3                     # by the rules of the Python game

var members: Array[Hero] = []
var pouch: Array[Hero] = []          # spirit beasts that rest: they neither fight nor learn
var waiting: Array[Hero] = []        # heroes who stay behind, to be found at any inn
var fencing := false                 # lays a formation around its camps when it can, see ``Talismans``
var lit := true                      # whether the light is on, see ``Light``
var lamp := ""                       # what gives it; "" for a light nobody counts
var fuel := 0                        # minutes the burning torch has left
var raising: Array = []              # treasures left in a workshop, see ``Treasure``: {key, site, ready, owner}
var fortune := {}                    # {key, site}: the luck of the place where its journey began, see ``Fortune``
var made := {}                       # item key -> what each self-made piece is worth to a shop, the lowest first


static func ready_made(seed_: int) -> Party:
	var out := Party.new()
	for who: Array in Rules.table("party"):
		out.add(Hero.create(who[0], who[1], who[2], {"sex": "female" if Rules.entry("classes", who[2]).sex == "female" else "male", "seed": seed_}))
	return out


func add(h: Hero) -> bool:
	if h == null or members.size() >= SIZE:
		return false
	members.append(h)
	settle()
	_count()
	return true


# ------------------------------------------------------------- places ----
## Everybody has a place of its own, and the members are kept in their order.
func settle() -> void:
	var held := {}
	for m in members:
		if m.place < 0 or m.place >= SIZE or held.has(m.place):
			m.place = range(SIZE).filter(func(k: int) -> bool: return not members.any(func(o: Hero) -> bool: return o.place == k))[0]
		held[m.place] = true
	members.sort_custom(func(a: Hero, b: Hero) -> bool: return a.place < b.place)


func at_place(k: int) -> Hero:
	for m in members:
		if m.place == k:
			return m
	return null


## Puts a hero into a place; whoever stands there takes the old one.
func put(h: Hero, k: int) -> void:
	var there := at_place(k)
	if there:
		there.place = h.place
	h.place = k
	settle()


func remove(h: Hero) -> void:
	members.erase(h)
	_count()


# ------------------------------------------------ beasts and changing places ----
## How many more spirit beasts can come along, at the side of the party or in the pouch.
func beast_room() -> int:
	if Ranks.on:
		return members.filter(func(m: Hero) -> bool: return m.alive() and Bonds.room(m)).size() + POUCH - pouch.size()
	return SIZE - members.size() + POUCH - pouch.size()


## A new spirit beast takes a free place, else it rests in the pouch. False when there is no room at all.
## ``by``: who has tamed it. By the rules of the Godot game it is bound to one of the heroes, and only what nobody has room for goes to the pouch.
func welcome(b: Beast, by: Hero = null) -> bool:
	if Ranks.on:
		for h: Hero in [by] + members if by else members:
			if Bonds.room(h) and (h == by or not Familiar.is_mage(h)):
				Companion.give(h, b)
				return true
	elif add(b):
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
		b.place = instead.place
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


## A beast from the pouch is bound to a hero. ``instead``: the one that makes room for it: it goes into the pouch, a familiar back to its plane.
func bind(b: Beast, h: Hero, instead: Beast = null) -> bool:
	if Bonds.against(h, b, instead):
		return false
	pouch.erase(b)
	if instead:
		h.companions.erase(instead)
		if not instead is Familiar:
			pouch.append(instead)
	Companion.give(h, b)
	return true


func unbind(h: Hero, c: Beast) -> bool:
	if c is Familiar or c.rests or pouch.size() >= POUCH :
		return false
	h.companions.erase(c)
	pouch.append(c)
	return true


## The beast goes its own way, for good.
func set_free(b: Beast) -> void:
	pouch.erase(b)
	for h in members:
		h.companions.erase(b)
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


func leader() -> Hero:
	for m: Hero in handy(members.filter(func(h: Hero) -> bool: return h.alive())):
		return m
	return members[0]


## Do all who are up see without a light by moonlight (1) or in total darkness (2)?
func sees_in(dark: int) -> bool:
	return members.all(func(m: Hero) -> bool: return not m.alive() or Encounter.BLINDNESS[m.sight()][dark] == 0)


# ------------------------------------------------------ self-made things ----
## How many of an item the party has, worn ones included.
func pieces(key: String) -> int:
	var n := 0
	for m in members:
		n += m.count(key) + m.equipment.values().filter(func(i: Variant) -> bool: return i != null and i.key == key and not i.stackable).size()
	return n


## The worth of every self-made piece of an item the party has at hand, the lowest first.
func made_worth(key: String) -> Array:
	return made[key].slice(0, pieces(key)) if made.has(key) else []


func note_made(key: String, worth: float, n: int = 1) -> void:
	var row: Array = made.get_or_add(key, [])
	for _k in range(n):
		row.append(worth)
	row.sort()


## Some pieces leave the party; self-made ones go first.
func forget_made(key: String, n: int = 1) -> void:
	if made.has(key):
		made[key] = made[key].slice(n)
		if made[key].is_empty():
			made.erase(key)


## Forgets self-made pieces that are used up. ``elsewhere``: item key -> pieces left lying, which stay self-made.
func prune_made(elsewhere: Dictionary = {}) -> void:
	for key: String in made.keys():
		var n: int = pieces(key) + elsewhere.get(key, 0)
		for h in waiting:
			n += h.count(key) + h.equipment.values().filter(func(i: Variant) -> bool: return i != null and i.key == key and not i.stackable).size()
		made[key] = made[key].slice(0, n)
		if made[key].is_empty():
			made.erase(key)


func to_list() -> Array:
	return members.map(func(m: Hero) -> Dictionary: return m.to_dict())


static func from_list(rows: Array) -> Party:
	var out := Party.new()
	for r: Dictionary in rows:
		out.add(Hero.from_dict(r))
	return out
