class_name SmallGame
extends RefCounted
## What small animals leave behind, see ``SmallLife``: bait for fishing, and reagents that alchemists use. Only in the Godot game.
##
## ``bait`` of an item says how good a bait it is, from 1 to 4, and ``bait_sort`` who likes it: "insect", "meat" or "glow". Reagents have neither.

const BAITS := [                        # key, name, gold, weight, bait, sort, what it is
	["small_cricket", "Live Cricket", 1, 0.02, 1, "insect", "kept in a box of bark"],
	["small_dragonfly", "Dragonfly", 3, 0.02, 2, "insect", "fish leap out of the water for it"],
	["small_grubs", "Bee Grubs", 5, 0.05, 3, "insect", "fat and sweet, out of a wild comb"],
	["small_golden_cricket", "Golden Cricket", 40, 0.02, 4, "insect", "one in a hundred, and no fish can resist it"],
	["small_meat", "Scrap of Meat", 2, 0.05, 2, "meat", "of a mouse or a small bird"],
	["small_firefly", "Firefly in a Reed", 6, 0.02, 3, "glow", "it still shines, also under water"]]
const REAGENTS := [                     # key, name, gold, weight, what it is
	["small_wing_dust", "Wing Dust", 5, 0.02, "from butterflies and moths, it has caught a little Qi"],
	["small_shell", "Lacquer Shell", 4, 0.05, "of a beetle, hard and light"],
	["small_honey", "Wild Honey", 4, 0.1, "it keeps for years, and what is stirred into it as well"],
	["small_feather", "Small Feather", 2, 0.01, "what flew remembers being light"]]
const BREWS := [                        # other ways to things that alchemists know: what is made, ingredients
	["stamina_potion", "small_honey 2"], ["heal_potion", "healing_herb 1 small_honey 1"], ["sneeze_powder", "small_wing_dust 2"],
	["mana_potion", "mana_root 1 small_wing_dust 2"], ["haste_potion", "mana_root 1 small_feather 4"], ["ironskin_draught", "ghost_orchid 1 small_shell 5"]]


## Adds the things to the catalogue.
static func add_items(map: Dictionary) -> void:
	for b: Array in BAITS:
		_add(map, b[0], b[1], b[2], b[3], "Bait for fishing: %s" % b[6], "general", {"bait": b[4], "bait_sort": b[5]})
	for r: Array in REAGENTS:
		_add(map, r[0], r[1], r[2], r[3], "A reagent for alchemy: %s" % r[4], "alchemist", {})


static func _add(map: Dictionary, key: String, name_: String, gold: int, weight: float, about: String, trade: String, more: Dictionary) -> void:
	var it: Dictionary = map.healing_herb.duplicate(true)
	it.merge({"key": key, "name": name_, "value": gold, "weight": weight, "level": 1, "trade": trade, "family": "", "stack": 20, "description": about, "about": "%s. 20 to a slot, worth %d gold." % [about, gold]}, true)
	it.merge(more)
	map[key] = it


## Whether shops may have it: nobody sells a golden cricket.
static func sold(key: String) -> bool:
	return key != "small_golden_cricket"


## [key, item, needs] of recipes that take what small animals leave.
static func recipes() -> Array:
	return BREWS.map(func(b: Array) -> Array: return ["brewing:small:" + b[0], Rules.item(b[0]), Crafts._needs(b[1])])
