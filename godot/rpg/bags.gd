class_name Bags
extends RefCounted
## How much fits into a pack: slots, stacks and weight, and the pouches that make room. See ``worldgen/rpg/bags.py``.

const PACK_SLOTS := 12
const PARTY_SLOTS := 72
const MOST_SLOTS := 24
const WORN := 3
const SORTS := {"herb": "herbs and fibre", "ore": "ore and gems", "part": "monster parts, hides and essences"}


static func pack_slots(members: int) -> int:
	return maxi(PACK_SLOTS, mini(MOST_SLOTS, int(Grid.rint(PARTY_SLOTS / float(maxi(1, members))))))


## key -> [item, count] of everything not worn.
static func carried(h: Hero) -> Dictionary:
	var out := {}
	for k: String in h.ammo:
		if h.ammo[k] > 0:
			out[k] = [Rules.item(k), h.ammo[k]]
	for it in h.inventory:
		out[it.key] = [it, out[it.key][1] + 1 if out.has(it.key) else 1]
	return out


## The bags in use: the roomiest first, if somebody holds more than they can use.
static func worn(h: Hero) -> Array:
	return Records.ordered(h.inventory.filter(func(it: Dictionary) -> bool: return it.kind == "bag"), func(b: Dictionary) -> Array: return [-b.slots, b.key]).slice(0, WORN)


## Counts things into the slots of a pack: {used, slots, special: [sort, used, slots], light: the weight that is not felt}.
static func pack(things: Array, bags: Array, own: int = PACK_SLOTS) -> Dictionary:
	var room := {"": 0}
	var in_use := {}
	var inside := {}
	for b: Dictionary in bags:
		room[b.holds] = room.get(b.holds, 0) + b.slots
		in_use[b.key] = in_use.get(b.key, 0) + 1
	var rows := []
	for t: Array in things:
		var it: Dictionary = t[0]
		var n: int = t[1] - (in_use.get(it.key, 0) if it.kind == "bag" else 0)
		if n > 0:
			var need: int = (n + it.stack - 1) / it.stack * it.each
			rows.append([float(it.weight) * n / need, need, it.sort if it.kind != "bag" else ""])
	var used := 0
	var light := 0.0
	for r: Array in Records.ordered(rows, func(r: Array) -> float: return -r[0]):
		var need: int = r[1]
		var sort: String = r[2]
		if sort and room.get(sort, 0) > inside.get(sort, 0):
			var k := mini(need, room[sort] - inside.get(sort, 0))
			inside[sort] = inside.get(sort, 0) + k
			light += r[0] * k
			need -= k
		light += r[0] * mini(need, maxi(0, room[""] - used))
		used += need
	var special := []
	for s: String in SORTS:
		if room.get(s, 0):
			special.append([s, inside.get(s, 0), room[s]])
	return {"used": used, "slots": own + room[""], "special": special, "light": light}


static func space(h: Hero) -> Dictionary:
	return pack(carried(h).values(), worn(h), pack_slots(h.party_of))


## How many more pieces of a thing fit into a pack, by slots and by weight.
static func room_for(h: Hero, it: Dictionary, most: int = 999) -> int:
	if h is Beast:
		return 0
	if it.kind == "bag":
		return maxi(0, WORN - h.inventory.filter(func(i: Dictionary) -> bool: return i.kind == "bag").size())
	var things := carried(h)
	var bags := worn(h)
	var had: int = things[it.key][1] if things.has(it.key) else 0
	var total := h.worn_weight()
	for t: Array in things.values():
		total += t[0].weight * t[1]
	var own := pack_slots(h.party_of)
	var before := pack(things.values(), bags, own)
	var low := 0
	var high := most + 1
	while high - low > 1:
		var mid := (low + high) / 2
		things[it.key] = [it, had + mid]
		var s := pack(things.values(), bags, own)
		if s.used <= maxi(s.slots, before.used) and total + it.weight * mid - s.light <= maxf(h.carrying_capacity(), total - before.light) + 1e-6:
			low = mid
		else:
			high = mid
	return low


## Whether what a hero carries still fits, by slots and by weight, once this bag is gone.
static func can_spare(h: Hero, bag: Dictionary) -> bool:
	var bags := worn(h)
	if h.inventory.filter(func(i: Dictionary) -> bool: return i.kind == "bag").size() > WORN or bag not in bags:
		return true
	bags.erase(bag)
	var things := carried(h)
	things[bag.key] = [bag, things[bag.key][1] - 1]
	var s := pack(things.values(), bags, pack_slots(h.party_of))
	var total: float = h.worn_weight() - s.light
	for t: Array in things.values():
		total += t[0].weight * t[1]
	return s.used <= s.slots and total <= h.carrying_capacity()
