class_name Herbs
extends RefCounted
## Plants that hide, what heroes learn about them, and simple remedies. Only in the Godot game.
##
## What tonics, pastes and potions are made of does not show from afar: healing plants, roots with Qi and orchids. Trees, scrub and what can be
## eaten do. The best herbalist of the party notices the others from near by: the better the skill and the knowledge of that very plant, the farther away and
## the more of them. A little luck is left for everybody, for rare plants as well. What was noticed stays visible. To notice and to gather teaches as inspecting a creature does: the plant itself, its family and the skill Herbalism, see ``Learning``.
##
## Whether a plant can be noticed is settled once for each: to walk around it again and again does not help, to know more does.

const SKILL := "herbalism"
const STAYS := {"healing_herb": 0.8, "mana_root": 0.35, "ghost_orchid": 0.5, "food": 0.35}      # share of the plants of the Python game that grow here
const HIDDEN := ["healing_herb", "mana_root", "ghost_orchid"]
const FAMILIES := {"healing_herb": "Healing plants", "mana_root": "Qi plants", "ghost_orchid": "Orchids and moss of spirits", "fibre": "Plants for fibre", "food": "Plants to eat"}
const RARE := "Rare growths"
const LUCK := 0.05                      # chance to notice any plant within LUCK_REACH, whatever one knows
const LUCK_REACH := 3
const SIGHT := 3                        # columns from which plants are noticed, and one more for every PER_COLUMN points of the skill
const PER_COLUMN := 10
const SEARCH_REACH := 10                # ... when the party searches on purpose
const SEARCH_MORE := 0.2
const WANTED := 0.5                     # more for a plant a quest asks for, and as far as in a search: somebody has told what it looks like
enum { NOTICED, GATHERED }
const TEACHES := [[3.0, 1.0, 0.15], [5.0, 2.0, 0.4]]      # points for the plant, for the family, for the skill
const EASY := [12, 30]                  # points above what a plant takes: from there on it teaches the skill half, and a fifth
## Crushed or steeped anywhere by who knows a little: key, name, material, pieces, gold, what it does, power, about.
const SIMPLES := [
	["simple_paste", "Healing Paste", "healing_herb", 1, 3, "paste", 5, "Crushed healing plants. Closes 5 points of wounds"],
	["simple_antidote", "Bitter Tonic", "healing_herb", 2, 6, "antidote", 2, "Healing plants in hot water. Ends a weak poison and takes 2 from the strength of a strong one"],
	["simple_mana", "Root Tonic", "mana_root", 1, 8, "mana", 2, "A steeped root. Gives back 2 spell points in every realm"]]
const SIMPLE := "simple_"

static var _simples := {}


# ------------------------------------------------------- where they are ----
## Does this kind of plant hide?
static func hides(plant: Dictionary) -> bool:
	return Ranks.on and not plant.tree and plant.gives in HIDDEN


## What a plant is counted as: what it gives, or "food".
static func sort_of(plant: Dictionary) -> String:
	return plant.gives if plant.gives else "food" if plant.food else ""


## There are fewer of them than in the Python game.
static func missing(plant: Dictionary, gx: int, gy: int, seed_: int) -> bool:
	return Ranks.on and not plant.tree and STAYS.has(sort_of(plant)) and Lattice.point(gx, gy, 2, seed_) >= STAYS[sort_of(plant)]


## Who looks for plants.
static func eye(party: Party) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.alive() and not h is Beast)
	return Records.largest(able, func(h: Hero) -> int: return Gather.ability(h, SKILL)) if able else null


static func reach(h: Hero, search: bool = false) -> int:
	return maxi(SEARCH_REACH if search else LUCK_REACH, SIGHT + h.skill(SKILL) / PER_COLUMN)


## Chance to notice a plant so many columns away.
static func chance(h: Hero, plant: Dictionary, far: int, search: bool = false, wanted: bool = false) -> float:
	var sort := sort_of(plant)
	var hard := Gather.difficulty(Rules.item(plant.gives).level if plant.gives else 1)
	var sure := 0.2 + (Gather.ability(h, SKILL) - hard) / 60.0 + of_plant(h, plant.key) / 150.0 + of_family(h, sort) / 300.0
	sure = clampf(sure, 0.0, 0.95) + (SEARCH_MORE if search else 0.0) + (WANTED if wanted else 0.0)
	var near := 1.0 - maxf(0, far - 1) / float(reach(h, search or wanted))
	return maxf(sure * near, LUCK if far <= LUCK_REACH else 0.0)


## ``at``: the column on the map.
static func notices(h: Hero, plant: Dictionary, at: Vector2i, far: int, seed_: int, search: bool = false, wanted: bool = false) -> bool:
	return Lattice.point(at.x, at.y, 3, seed_) < chance(h, plant, far, search, wanted)


# ------------------------------------------------------- what they teach ----
static func of_plant(h: Hero, key: String) -> float:
	return h.lore.get("plants", {}).get(key, 0.0)


static func of_family(h: Hero, sort: String) -> float:
	return h.lore.get("herbs", {}).get(sort, 0.0)


## Percent on top of the chance to gather it whole.
static func to_pick(h: Hero, plant: Dictionary) -> int:
	return int(of_plant(h, plant.key) / 5 + of_family(h, sort_of(plant)) / 10) if Ranks.on else 0


## A lesson. ``key``: the plant, or the material when it grows in a dungeon. True when the skill rose.
static func teach(h: Hero, key: String, sort: String, level: int, how: int) -> bool:
	if h is Beast or not h.alive() or not h.may_learn(SKILL):
		return false
	var top := float(h.skill_ceiling(SKILL))
	var a := Learning.deepen(h.lore.get_or_add("plants", {}), key, of_plant(h, key), TEACHES[how][0], top)
	var b := Learning.deepen(h.lore.get_or_add("herbs", {}), sort, of_family(h, sort), TEACHES[how][1], top)
	if not a and not b:
		return false                                        # nothing left to learn from it at this tier
	var above := h.skill(SKILL) - Gather.difficulty(level)
	return Learning.grow(h, SKILL, TEACHES[how][2] * (1.0 if above <= EASY[0] else 0.5 if above <= EASY[1] else 0.2)) > 0


## What a hero knows: [name of the family, points, [[plant, points], ...]], the best known first.
static func book(h: Hero) -> Array:
	var out := []
	var sorts := {}
	for p: Dictionary in Tables.of("flora") + Tables.of("water_plants"):
		sorts[p.key] = sort_of(p)
	for sort: String in h.lore.get("herbs", {}):
		var of: Array = h.lore.get("plants", {}).keys().filter(func(k: String) -> bool: return sorts.get(k, k) == sort and of_plant(h, k) >= 1)
		out.append([FAMILIES.get(sort, RARE), of_family(h, sort), Records.ordered(of.map(func(k: String) -> Array: return [k.replace("_", " "), of_plant(h, k)]), func(k: Array) -> Array: return [-k[1], k[0]])])
	return Records.ordered(out, func(r: Array) -> Array: return [-r[1], r[0]])


# ------------------------------------------------------ simple remedies ----
static func is_simple(key: String) -> bool:
	return key.begins_with(SIMPLE)


static func simple(key: String) -> Dictionary:
	if not _simples.has(key):
		var s: Array = SIMPLES[SIMPLES.find_custom(func(r: Array) -> bool: return r[0] == key)]
		var it: Dictionary = Rules.entry("items", "heal_potion").duplicate(true)
		it.merge({"key": key, "name": s[1], "level": 1, "value": s[4], "spell": null, "effect": s[5], "power": s[6], "weight": 0.1, "about": s[7] + ". Worth %d gold." % s[4], "description": s[7]}, true)
		_simples[key] = it
	return _simples[key]


## Who can make them, or null.
static func maker(party: Party) -> Hero:
	var h := eye(party)
	return h if h and h.skill(SKILL) >= SkillList.LEAST else null


## What the party has the plants for: rows of SIMPLES.
static func possible(party: Party) -> Array:
	return SIMPLES.filter(func(s: Array) -> bool: return Crafts.held(party, s[2]) >= s[3]) if maker(party) else []


## Makes one for a hero. Returns what is said about it, "" if nothing came of it.
static func make(party: Party, key: String, to: Hero) -> String:
	var row: Array = possible(party).filter(func(s: Array) -> bool: return s[0] == key)
	if row.is_empty():
		return ""
	Crafts._spend(party, row[0][2], row[0][3])
	var it := Rules.item(key)
	var got := Loot.hand_out([to], it, 1)
	if got[0][0] == null:
		to.give(Rules.item(row[0][2]), row[0][3])
		return ""
	return "%s makes %s for %s." % [maker(party).name, Words.a(it.name), to.name if to != maker(party) else "the pack"]
