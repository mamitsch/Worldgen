class_name Monk
extends RefCounted
## What sets the Monk apart. Only in the Godot game.
##
## A Monk trusts in bare hands. Of all weapons it takes only a staff, throwing stars and darts. What it lacks in armour it makes up by not being there: some
## blows that would hit meet nothing (``dodge``). ``tests/fighters.gd`` compares it with the other fighting professions.

const KEY := "monk"
const WEAPONS := ["quarterstaff", "bo", "staff_of_doom", "fate_staff", "shuriken", "poison_dart"]
const DROPPED := "wand_dagger"          # a skill it does not learn here
static var step := [5.0, 0.8]           # percent of the blows that hit it steps out of: at first, and for each level. A variable for ``fighters.gd``


static func is_one(a: Actor) -> bool:
	return Ranks.on and a is Hero and a.cls_key == KEY


## May somebody of this profession hold it? Others are not limited here.
static func holds(cls: String, it: Dictionary) -> bool:
	return cls != KEY or it.kind != "weapon" or WEAPONS.any(func(w: String) -> bool: return it.key.get_slice("~", 0) == w or it.key.begins_with(w + "_"))


static func dodge(a: Actor) -> int:
	return Rules.rounded(step[0] + step[1] * a.level) if is_one(a) and not a.helpless() else 0


## Weapons of an older journey that it does not hold any more go into the pack, and what was learnt about daggers comes back as skill points.
static func settle(h: Hero) -> void:
	if not is_one(h):
		return
	for slot: String in ["weapon", "offhand"]:
		var it: Variant = h.equipment[slot]
		if it != null and not h.can_use(it):
			h.equipment[slot] = null
			if not it.stackable:
				h.inventory.append(it)
	if h.skills.has(DROPPED):
		h.skill_points += h.skills[DROPPED] / int(Rules.rule("study_per_point"))
		h.skills.erase(DROPPED)
		h.tiers.erase(DROPPED)
