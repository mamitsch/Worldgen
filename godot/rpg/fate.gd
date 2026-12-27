class_name Fate
extends RefCounted
## A hero rolled by fate: people, blood, root, training of the body, seven values and perhaps a gift. See ``worldgen/rpg/fate.py``.
##
##     var fate := Fate.roll(rng)
##     var order := fate.arrange("samurai")                 # {"str": 14, "spd": 13, ...}
##     var made := fate.create("Ling", "samurai", order, "female", 1)      # [the hero, its spirit beast or null]
##
## The player picks the profession and which attribute each value belongs to. Gifts of fate grow with whoever carries them.

const ORDER := ["str", "int", "pie", "vit", "dex", "spd", "per"]      # karma is rolled as well, but stays karma
const DICE := 2
const SIDES := 6
const PLUS := 3
const WAYS := ["vit", "spd", "dex", "str", "int", "pie", "per"]

static var _chances := {}

var people: String
var blood := ""                      # of a Yao or half-Yao
var element := ""                    # the strong root
var technique := ""
var values: Array = []               # in the order of ``ORDER``, until somebody arranges them
var karma := 0
var gift := {}                       # {kind, key, name, text}


# ------------------------------------------------------------- rolling ----
static func roll(rng: PyRandom) -> Fate:
	var f := Fate.new()
	var weights: Dictionary = Rules.table("people_weight")
	f.people = rng.weighted(weights.keys(), weights.values())
	var p := Rules.entry("peoples", f.people)
	if p.blood == "any":
		f.blood = _any_blood(rng)
	if p.blood:
		f.element = rng.choice(Rules.entry("bloods", f.line()).elements)
	if p.half or not p.blood:
		f.technique = rng.choice(Rules.table("techniques")).key
	f.karma = rng.randint(3, 15)
	f.gift = f._roll_gift(rng)
	while true:                                              # until the values are good for at least one profession
		f.values = ORDER.map(func(_a: String) -> int:
			var v := PLUS
			for _k in range(DICE):
				v += rng.randint(1, SIDES)
			return v)
		if f.total() >= Rules.table("least") and f.total() <= Rules.table("most") and f.classes():
			return f
	return f


static func _any_blood(rng: PyRandom) -> String:
	var lines: Array = Rules.table("bloods").filter(func(b: Dictionary) -> bool: return b.line)
	return rng.weighted(lines, lines.map(func(b: Dictionary) -> int: return 1 if b.key in Rules.table("rare_bloods") else 3)).key


func _roll_gift(rng: PyRandom) -> Dictionary:
	var chance: Dictionary = Rules.table("gifts").duplicate()
	if people == "human":
		chance.blood = Rules.table("human_blood")
	var sum: int = chance.values().reduce(func(a: int, b: int) -> int: return a + b)
	var kind: String = rng.weighted(chance.keys() + [""], chance.values() + [100 - sum])
	match kind:
		"": return {}
		"blood": return _blood_gift(rng)
		"beast":
			var b: Dictionary = rng.weighted(Rules.table("beasts"), Rules.table("beasts").map(func(k: Dictionary) -> int:
				return k.weight * (4 if k.key == blood else 2 if element and k.element == element else 1)))
			return {"kind": kind, "key": b.key, "name": b.name, "text": b.text + ("; stands by its hero" if Ranks.on else "; takes a place in the party")}
	var key := "fate_ring_1"
	if kind != "ring":                                       # mostly of the own root, never of an element the blood is closed to
		var shut: Array = Rules.entry("bloods", line()).opposed if line() else []
		var e: String = rng.weighted(Rules.table("elements"), Rules.table("elements").map(func(k: Dictionary) -> int:
			return 0 if k.key in shut else 6 if k.key == element else 1)).key
		key = "fate_pearl_%s_1" % e if kind == "pearl" else "fate_%s_%s_1" % [rng.choice(Rules.table("fate_weapons")), e]
	var it := Rules.item(key)
	var text: String = it.description
	if kind == "weapon":
		text = "damage %s; %s" % [it.damage, text]
		for p: Dictionary in Rules.table("paths"):
			if it.skill in p.skills:
				text = "for the %s path; %s" % [p.name, text]
				break
	return {"kind": kind, "key": key, "name": it.name, "text": text}


func _blood_gift(rng: PyRandom) -> Dictionary:
	var p := Rules.entry("peoples", people)
	if not p.blood:                                          # a human takes in blood late, and only by a treasure
		var it := Rules.item("fate_blood_" + _any_blood(rng))
		return {"kind": "blood", "key": it.key, "name": it.name, "text": it.description}
	var called: String = Rules.entry("bloods", line()).name
	if p.half:
		return {"kind": "blood", "key": "", "name": "Wakeful Blood", "text": "the %s blood is awake from birth and can become pure at level 20, ancestral at 40" % called}
	return {"kind": "blood", "key": "", "name": "Mark of the Ancestor",
		"text": "+1 to what the %s blood is strong in; it becomes pure and ancestral without essence and without the trial" % called}


# -------------------------------------------------------------- values ----
## The bloodline or ancestry, "" for humans.
func line() -> String:
	var own: Variant = Rules.entry("peoples", people).blood
	return blood if blood else own if own else ""


## "Human", "Fox Yao", "Ape Half-Yao".
func origin() -> String:
	return (Rules.entry("bloods", blood).name + " " if blood else "") + Hero.titled(Rules.entry("peoples", people).name)


## The roll in a few words.
func label() -> String:
	return "%s, %d%s" % [origin(), total(), ", " + gift.name if gift else ""]


func total() -> int:
	return values.reduce(func(a: int, b: int) -> int: return a + b, 0)


## Percent of all rolls whose values add up to less.
func luck() -> int:
	var sum := 0.0
	for s: int in _sums():
		sum += _chances[s] if s < total() else 0.0
	return Rules.rounded(100 * sum)


## How likely each sum of the seven values is.
static func _sums() -> Dictionary:
	if _chances:
		return _chances
	var out := {PLUS * ORDER.size(): 1.0}
	for _k in range(DICE * ORDER.size()):
		var new := {}
		for s: int in out:
			for side in range(1, SIDES + 1):
				new[s + side] = new.get(s + side, 0.0) + out[s] / SIDES
		out = new
	var whole := 0.0
	for s: int in out.keys():
		if s < Rules.table("least") or s > Rules.table("most"):
			out.erase(s)
		else:
			whole += out[s]
	for s: int in out:
		out[s] /= whole
	_chances = out
	return out


## What people and blood add to or take from an attribute.
func change(a: String) -> int:
	return Rules.starting_attributes(people, blood)[a] - Rules.table("human")[a] + int(a in _marked())


## A half whose blood does not sleep until level 20?
func wakeful() -> bool:
	return Rules.entry("peoples", people).half and gift and gift.kind == "blood"


## Attributes that the mark of the ancestor raises: those the blood is strong in.
func _marked() -> Array:
	var p := Rules.entry("peoples", people)
	if p.half or not p.blood or gift.is_empty() or gift.kind != "blood":
		return []
	var more := Rules.blood_attributes(people, blood)
	if more.is_empty():
		more = p.attributes
	return more.keys().filter(func(a: String) -> bool: return more[a] > 0)


func attributes(order: Dictionary) -> Dictionary:
	var out := {}
	for a: String in ORDER:
		out[a] = clampi(order[a] + change(a), 1, Rules.rule("attribute_cap"))
	return out


## The least value for each attribute that lets the profession in.
func _needs(cls: String) -> Dictionary:
	var asks: Dictionary = Rules.entry("classes", cls).requirements
	var out := {}
	for a: String in ORDER:
		out[a] = asks[a] - change(a) if asks.get(a, 0) > 1 else 0
	return out


static func _fits(needs: Array, have: Array) -> bool:
	needs = needs.duplicate()
	have = have.duplicate()
	needs.sort()
	have.sort()
	return range(needs.size()).all(func(i: int) -> bool: return have[i] >= needs[i])


func allows(cls: String) -> bool:
	return _fits(_needs(cls).values(), values)


func classes() -> Array:
	return Rules.table("classes").map(func(c: Dictionary) -> String: return c.key).filter(allows)


## Attributes that an arrangement leaves too low for a profession: attribute -> what it needs.
func missing(cls: String, order: Dictionary) -> Dictionary:
	var now := attributes(order)
	var asks: Dictionary = Rules.entry("classes", cls).requirements
	var out := {}
	for a: String in asks:
		if now.has(a) and now[a] < asks[a]:
			out[a] = asks[a]
	return out


## The best values on what the profession lives by, as far as its other demands allow.
func arrange(cls: String) -> Dictionary:
	var needs := _needs(cls)
	var possible := allows(cls)
	var left := values.duplicate()
	left.sort()
	left.reverse()
	var first: Array = Rules.entry("classes", cls).primary.filter(func(a: String) -> bool: return a in ORDER)
	var put := {}
	for a: String in first + WAYS.filter(func(w: String) -> bool: return w not in first):
		var others: Array = ORDER.filter(func(b: String) -> bool: return not put.has(b) and b != a).map(func(b: String) -> int: return needs[b])
		var at := -1
		var spare := -1                                      # more than the attribute can hold is still better than a closed door
		for i in range(left.size()):
			var rest := left.duplicate()
			rest.remove_at(i)
			var fits: bool = left[i] >= needs[a] and _fits(others, rest)
			if fits and spare < 0:
				spare = i
			if (left[i] + change(a) <= Rules.rule("attribute_cap") or i == left.size() - 1) and (not possible or fits):
				at = i
				break
		put[a] = left.pop_at(at if at >= 0 else spare)
	var out := {}
	for a: String in ORDER:
		out[a] = put[a]
	return out


## The profession that suits the roll best: strong in what it lives by, and with a use for the gift.
func advice() -> String:
	return Records.largest(classes(), func(key: String) -> float:
		var c := Rules.entry("classes", key)
		var now := attributes(arrange(key))
		var first: Array = c.primary.filter(func(a: String) -> bool: return a in ORDER)
		var sum := 0
		for a: String in first:
			sum += now[a]
		var asks := 0
		for v: int in c.requirements.values():
			asks += v
		var skill: String = Rules.item(gift.key).skill if gift and gift.kind == "weapon" else ""
		var usable: bool = skill != "" and skill in c.learns
		return sum / float(first.size()) + asks / 25.0 + 2 * int(usable) + 2 * int(usable and skill in c.primary))


# -------------------------------------------------------------- create ----
## [the hero of level 1, the spirit beast that comes along or null]
func create(name: String, cls: String, order: Dictionary, sex: String, seed_: int) -> Array:
	var all := attributes(order)
	all.kar = karma
	var h := Hero.create(name, people, cls, {"sex": sex, "seed": seed_, "blood": blood, "element": element, "technique": technique, "attributes": all})
	return [h, _bestow(h, seed_) if h else null]


func _bestow(h: Hero, seed_: int) -> Beast:
	if gift.is_empty():
		return null
	if gift.kind == "beast":
		var b := Beast.make(gift.key, h.name, seed_)
		if not Ranks.on:
			return b
		Companion.give(h, b)
		return null
	if gift.key:
		var it := Rules.item(gift.key)
		h.give(it)
		if Ranks.on and Treasure.shape(it) and (it.kind != "weapon" or (h.can_use(it) and "unarmed" not in h.abilities)):
			Treasure.bind(h, it)                             # what fate gives fits; what the hero cannot use waits for somebody else
		if it.ammo and not h.count("arrow"):
			h.give(Rules.item("arrow"), 60)
		if it.kind == "accessory" or (it.kind == "weapon" and h.can_use(it) and "unarmed" not in h.abilities):
			h.equip(it)
	elif wakeful():
		h.wake_blood()
	else:
		h.insights.ancestors_mark = true
	return null


# --------------------------------------------------------------- gifts ----
## The shape a gift has for a bearer of this level. It never shrinks.
static func grown(it: Dictionary, level: int) -> Dictionary:
	var stage: String = it.key.get_slice("_", it.key.count("_"))
	if not it.fated or not stage.is_valid_int():
		return it
	var now: int = Rules.table("growth").filter(func(need: int) -> bool: return level >= need).size()
	return Rules.item(it.key.trim_suffix(stage) + str(now)) if now > int(stage) else it


## Brings the gifts a hero carries to its level. Returns the names of those that grew.
static func grow(h: Hero) -> Array:
	var names := []
	for slot: String in h.equipment:
		if h.equipment[slot]:
			var new := grown(h.equipment[slot], h.level)
			if new.key != h.equipment[slot].key:
				h.equipment[slot] = new
				names.append(new.name)
				_deepen(h, new)
	for i in range(h.inventory.size()):
		var new := grown(h.inventory[i], h.level)
		if new.key != h.inventory[i].key:
			h.inventory[i] = new
			names.append(new.name)
			_deepen(h, new)
	return names


static func _deepen(h: Hero, it: Dictionary) -> void:
	if h.bounds.has(Treasure.stem(it)):
		Treasure.bind(h, it)
