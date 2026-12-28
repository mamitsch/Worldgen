class_name Ores
extends RefCounted
## Telling ores apart, what heroes learn about them, and what they look like to who cannot. Only in the Godot game.
##
## Reddish earth may be iron ore, bauxite or just clay. A search shows everybody that something lies in the ground, but only who knows enough tells what.
## The skill Mining covers both, to know ore and to dig it properly, as Herbalism does for plants. What nobody knows can be dug up all the same: half of it
## is thrown away with the rubble, and in the hand it proves to be what it is, which teaches that ore, its family and the skill, see ``Learning``.
## Who gives a quest for ore shows a piece of it: then the party knows it when it sees it.

const SKILL := "mining"
const PLAIN := ["lignite", "bituminous_coal", "native_copper", "rock_crystal", "peat"]      # everybody knows these
const TRICKY := {"bauxite": 6, "garnierite": 6, "bismuthinite": 6, "sphalerite": 4, "tetrahedrite": 4, "clay": 5, "kaolinite": 5, "rock_salt": 4, "obsidian": 4}      # points more, or all it takes for what is no ore
const LOOKS := {
	"reddish earth": ["hematite", "limonite", "bauxite", "clay"], "heavy dark rock": ["magnetite", "cassiterite", "sphalerite", "star_iron"],
	"grey gleaming rock": ["galena", "tetrahedrite", "bismuthinite", "native_silver", "native_platinum"], "greenish rock": ["malachite", "garnierite", "jade", "emerald"],
	"rock with a yellow glitter": ["native_gold"], "yellow crust": ["brimstone"], "white crust": ["saltpeter", "rock_salt", "kaolinite"],
	"red stones": ["garnet", "ruby"], "clear stones": ["rock_crystal", "topaz", "diamond", "opal"], "blue and violet stones": ["amethyst", "sapphire"],
	"black glass": ["void_glass", "obsidian"], "strange shining rock": ["mana_salt", "sunstone", "aether_crystal", "adamantine"]}
const FAMILIES := {"ore": "Ores of metal", "rock": "Coal, salts and earths", "gem": "Gems", "arcane": "Stones with Qi"}
enum { SEEN, DUG }
const TEACHES := [[2.0, 1.0, 0.4], [6.0, 2.0, 1.1]]       # points for the ore, for its family, for the skill

static var _looks := {}


# ---------------------------------------------------------- who knows ----
static func of_ore(h: Hero, mineral: String) -> float:
	return h.lore.get("ores", {}).get(mineral, 0.0)


static func of_family(h: Hero, family: String) -> float:
	return h.lore.get("rocks", {}).get(family, 0.0)


static func family(mineral: String) -> String:
	var style: String = Tables.of("materials").grounds[mineral].style
	return style if FAMILIES.has(style) else "rock"


## Level of what a mineral gives; 0 for what gives nothing.
static func level(mineral: String) -> int:
	var of: Dictionary = Tables.of("veins").ore_of
	return Rules.item(of[mineral][0]).level if of.has(mineral) else 0


## What it takes to tell a mineral: 0 when everybody can.
static func needs(mineral: String) -> int:
	if mineral in PLAIN or look(mineral) == "":
		return 0
	return TRICKY.get(mineral, 0) + (Gather.difficulty(level(mineral)) if level(mineral) else 0)


static func knows(h: Hero, mineral: String) -> bool:
	return h.skill(SKILL) + of_ore(h, mineral) + of_family(h, family(mineral)) / 2 >= needs(mineral)


## Can the party tell what this is? ``wanted``: materials of which it was shown a piece.
static func known(party: Party, mineral: String, wanted: Array = []) -> bool:
	if not Ranks.on or needs(mineral) == 0:
		return true
	if Tables.of("veins").ore_of.get(mineral, []).any(func(k: String) -> bool: return k in wanted):
		return true
	return party.members.any(func(h: Hero) -> bool: return h.alive() and not h is Beast and knows(h, mineral))


## What a mineral looks like to who does not know it, or "" for common rock and soil.
static func look(mineral: String) -> String:
	if _looks.is_empty():
		for l: String in LOOKS:
			for m: String in LOOKS[l]:
				_looks[m] = l
	return _looks.get(mineral, "")


## Its name, or what it looks like.
static func called(party: Party, mineral: String, wanted: Array = []) -> String:
	return mineral.replace("_", " ") if known(party, mineral, wanted) else look(mineral)


## The most common mineral that gives a material, "" for what comes from no ore.
static func mineral_of(material: String) -> String:
	var of: Dictionary = Tables.of("veins").ore_of
	for m: String in of:
		if of[m][0] == material:
			return m
	return ""


# ------------------------------------------------------- what they teach ----
## A lesson. True when the skill rose.
static func teach(h: Hero, mineral: String, how: int) -> bool:
	if h is Beast or not h.alive() or not h.may_learn(SKILL):
		return false
	var top := float(h.skill_ceiling(SKILL))
	var a := Learning.deepen(h.lore.get_or_add("ores", {}), mineral, of_ore(h, mineral), TEACHES[how][0], top)
	var b := Learning.deepen(h.lore.get_or_add("rocks", {}), family(mineral), of_family(h, family(mineral)), TEACHES[how][1], top)
	if not a and not b:
		return false                                        # nothing left to learn from it at this tier
	var above := h.skill(SKILL) - Gather.difficulty(level(mineral))
	return Learning.grow(h, SKILL, TEACHES[how][2] * (1.0 if above <= Herbs.EASY[0] else 0.5 if above <= Herbs.EASY[1] else 0.2)) > 0


## What a hero knows: [name of the family, points, [[mineral, points], ...]], the best known first.
static func book(h: Hero) -> Array:
	var out := []
	for f: String in h.lore.get("rocks", {}):
		var of: Array = h.lore.get("ores", {}).keys().filter(func(k: String) -> bool: return family(k) == f and of_ore(h, k) >= 1)
		out.append([FAMILIES[f], of_family(h, f), Records.ordered(of.map(func(k: String) -> Array: return [k.replace("_", " "), of_ore(h, k)]), func(k: Array) -> Array: return [-k[1], k[0]])])
	return Records.ordered(out, func(r: Array) -> Array: return [-r[1], r[0]])
