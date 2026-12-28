class_name Talismans
extends RefCounted
## Talismans and formations, one skill for both. Only in the Godot game.
##
## A talisman is a spell on paper: used once, and at once. It has a rank from 1 to 4, by the level of its spell. The first rank works for everybody. A
## higher one needs the skill, or somebody who is at home in that kind of magic: who has learnt fire magic or has the root of Fire handles every fire
## talisman. Whoever can handle a talisman never misreads it.
##
## A formation is laid down with array stones. That takes the rest of the round, and then it lasts. It takes nothing but the skill: from 15 on there is the barrier: it stops the
## blows, shots and breath meant for the party, whoever stands where, and is used up by what it stops. Magic goes through. While it stands no foe is at
## arm's length. From 40 on one can be laid around a camp: few find it, nobody is taken asleep, and the barrier already stands.

const SKILL := "scribe"
const NEEDS := [0, 15, 40, 65]          # of the skill, for each rank
const STONES := "array_stones"
const BARRIER_SKILL := 15               # for a barrier in a fight ...
const CAMP_SKILL := 40                  # ... and for a formation around a camp
const FOUND := 0.25                     # of the usual danger, for a camp in a formation
const LEGEND := 1.5
const FAMILY_OF_BARRIER := "divine_magic"
## Talismans the Python game does not have: key, name, spell, level, gold, power.
const MORE := [
	["scroll_heal_wounds", "Mending Talisman", "heal_wounds", 2, 80, 3], ["scroll_dispel_undead", "Corpse Banishing Talisman", "dispel_undead", 3, 160, 2],
	["scroll_haste", "Swift Wind Talisman", "haste", 5, 340, 2], ["scroll_hold_monsters", "Binding Seal", "hold_monsters", 5, 320, 2],
	["scroll_iceball", "Frost Talisman", "iceball", 6, 480, 2], ["scroll_whirlwind", "Gale Talisman", "whirlwind", 6, 480, 2],
	["scroll_lightning", "Thunder Talisman", "lightning", 8, 850, 2], ["scroll_anti_magic", "Silencing Seal", "anti_magic", 8, 800, 2],
	["scroll_zap_undead", "Grave Seal", "zap_undead", 11, 1700, 2]]
## Barriers on paper: key, name, level, gold, what they stop, rank.
const BELLS := [["scroll_bell_1", "Golden Bell Talisman", 7, 650, 24, 2], ["scroll_bell_2", "Greater Golden Bell Talisman", 16, 2600, 70, 3], ["scroll_bell_3", "Immortal Golden Bell Talisman", 28, 9000, 160, 4]]


# ------------------------------------------------------------- things ----
## Adds the things of this skill to the catalogue.
static func add_items(map: Dictionary) -> void:
	var like: Dictionary = map.scroll_fireball
	for m: Array in MORE:
		var it := like.duplicate(true)
		it.merge({"key": m[0], "name": m[1], "spell": m[2], "level": m[3], "value": m[4], "power": m[5]}, true)
		map[it.key] = it
	for b: Array in BELLS:
		var it := like.duplicate(true)
		it.merge({"key": b[0], "name": b[1], "spell": null, "effect": "barrier", "level": b[2], "value": b[3], "power": b[4]}, true)
		map[it.key] = it
	for it: Dictionary in map.values():
		if it.kind == "scroll":
			var does: String = "Raises a barrier that stops %d damage" % it.power if it.effect == "barrier" else "Releases %s at power %d" % [Rules.entry("spells", it.spell).name.to_lower(), it.power]
			it.about = "%s. Rank %d%s. %d to a slot, worth %d gold." % [does, rank(it), needs_text(it), it.stack, it.value]
	var stones: Dictionary = map.arcane_dust.duplicate(true)
	stones.merge({"key": STONES, "name": "Array Stones", "level": 4, "value": 60, "weight": 0.5, "description": "carved stones, laid down as a formation", "family": "",
		"about": "One set makes one formation. 5 to a slot, worth 60 gold."}, true)
	map[STONES] = stones


static func rank(it: Dictionary) -> int:
	if it.effect == "barrier":
		return BELLS[BELLS.find_custom(func(b: Array) -> bool: return b[0] == it.key)][5]
	return Rules.entry("spells", it.spell).level / 2 + 1


static func family(it: Dictionary) -> String:
	return Rules.entry("spells", it.spell).family if it.spell else FAMILY_OF_BARRIER


## ": needs Talismans 15 or fire magic", "" for the first rank.
static func needs_text(it: Dictionary) -> String:
	return "" if rank(it) == 1 else ": needs the skill at %d, or %s" % [NEEDS[rank(it) - 1], Rules.entry("skills", family(it)).name]


## Is this kind of magic at home in somebody, by learning or by the root?
static func at_home(h: Hero, family_: String) -> bool:
	return h.skill(family_) >= SkillList.LEAST or [h.element, h.strong_root()].any(func(e: String) -> bool: return Realms.MAGIC.get(e, "") == family_)


static func handles(h: Hero, it: Dictionary) -> bool:
	return not Ranks.on or it.kind != "scroll" or h.skill(SKILL) >= NEEDS[rank(it) - 1] or at_home(h, family(it))


## [key, needs, minutes, pieces] of what can be made: paper and essence for a talisman, a gem and essence for stones.
static func recipes() -> Array:
	var out := [[STONES, [["gemstone", 1], ["arcane_dust", 2]], 60, 3]]
	for it: Dictionary in Rules.items():
		if it.kind == "scroll":
			var r := rank(it)
			out.append([it.key, [["fibre", 2], [Crafts.of_grade("essence", r), 1 + int(r > 1)]], 20 + 20 * r, 1])
	return out


# --------------------------------------------------------- formations ----
static func stones(party: Party) -> int:
	return Crafts.held(party, STONES) if party else 0


static func can_lay(h: Hero, party: Party) -> bool:
	return Ranks.on and h.skill(SKILL) >= BARRIER_SKILL and stones(party) > 0


## What a barrier laid by somebody stops.
static func strength(h: Hero) -> int:
	return Rules.rounded((8 + 3 * h.level) * (0.75 + 0.25 * SkillList.step(h, SKILL)) * (LEGEND if h.legend(SKILL) else 1.0))


static func price(h: Hero) -> int:
	return 6 + h.level / 2


## Who can lay a formation around a camp, or null.
static func warden(party: Party) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.can_act() and h.skill(SKILL) >= CAMP_SKILL)
	return Records.largest(able, func(h: Hero) -> int: return strength(h)) if able and stones(party) else null
