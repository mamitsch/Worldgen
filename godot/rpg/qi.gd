class_name Qi
extends RefCounted
## Weapon qi: from the second tier of a weapon skill on, a blow carries further than the weapon. Only in the Godot game.
##
## A blow beyond the reach of the weapon costs stamina, once a round for each weapon, and is weaker until Grandmaster. Who is Expert with bows or hidden
## weapons steps back while shooting, so a foe at arm's length no longer spoils the shot. Whether qi is used follows from where everybody stands:
## it needs no order. Later this can become a tree with other branches.

const FURTHER := [0, 1, 2, 2, 3, 3]     # steps beyond the weapon, by tier
const COST := [0, 5, 8, 6, 6, 4]        # stamina
const FORCE := [100, 75, 75, 100, 100, 110]      # percent of the damage of a blow with qi
const SPARE := 8                        # stamina that is left alone
const STEPS := ["", "one rank further", "two ranks further", "two ranks further", "any foe", "any foe"]


static func skill(prof: Dictionary) -> String:
	return prof.skill if prof.skill else "hands_feet"


static func tier(h: Hero, key: String) -> int:
	return 0 if not Ranks.on or h is Beast else mini(5, h.skill_tier(key) + int(Minor.wide(h, key)))


## The ways somebody can strike now, with qi. ``own``: how far the weapon itself reaches.
static func profiles(a: Actor) -> Array:
	var out := a.attack_profiles()
	if not Ranks.on or not a is Hero or a is Beast:
		return out
	for p: Dictionary in out:
		p.own = p.reach
		var t := tier(a, skill(p))
		if FURTHER[t] and a.stamina >= COST[t] + SPARE:
			p.reach = mini(Rules.LONG, p.reach + FURTHER[t])
	return out


static func own(prof: Dictionary) -> int:
	return prof.get("own", prof.reach)


static func steps_back(a: Actor, prof: Dictionary) -> bool:
	return a is Hero and tier(a, skill(prof)) > 0


## "Qi carries it one rank further, for 5 stamina, with 75 % of the damage." or ""
static func words(h: Hero, prof: Dictionary) -> String:
	var t := tier(h, skill(prof))
	if t == 0:
		return ""
	if prof.reach == Rules.LONG:
		return "Shoots at arm's length without a penalty."
	return "Qi reaches %s for %d stamina, with %d %% of the damage." % [STEPS[t], COST[t], FORCE[t]]
