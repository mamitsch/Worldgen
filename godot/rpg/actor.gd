class_name Actor
extends RefCounted
## What heroes and monsters have in common in a fight. See ``worldgen/rpg/actor.py``.

var name := "?"
var level := 1
var hp := 1
var max_hp := 1
var stamina := 1
var max_stamina := 1
var conditions := {}                 # name -> [rounds left or Rules.PERMANENT, strength]
var fled := false
var abilities: Array = []
var immune: Array = []
var kinds: Array = []
var summoned := false


func attr(_key: String) -> int:
	return 0


func skill(_key: String) -> int:
	return 0


func legend(_skill: String) -> int:
	return 0


# What only heroes have, see ``Hero``: a monster answers like this.
func attack_profiles() -> Array:
	return []


func to_hit_base() -> float:
	return 0.0


## The spells the actor knows and can pay for.
func castable() -> Array:
	return []


func max_power(_spell: Dictionary) -> int:
	return 0


func spell_points(_realm: String) -> int:
	return 0


func pay(_spell: Dictionary, _power: int) -> void:
	pass


## Practice after a success. True when the skill has grown.
func use_skill(_key: String, _rng: PyRandom, _lessons: int = 1) -> bool:
	return false


## The version of a skill the actor has chosen.
func branch(_skill: String) -> String:
	return ""


func spell_mods(_spell: Dictionary) -> Dictionary:
	return {}


func killing_blow(_is_helpless: bool = false, _hidden: bool = false) -> int:
	return 0


func dao_mod(_key: String) -> int:
	return 0


func higher_dao() -> String:
	return ""


## [condition or null, percent chance] that a higher Dao adds to the hits of a weapon.
func dao_strike() -> Array:
	return [null, 0]


## The stage of a gift of the blood, 0 without it.
func gift(_key: String) -> int:
	return 0


func body_mod(_key: String) -> int:
	return 0


func worn_mod(_key: String) -> int:
	return 0


## The harm this actor's killing blow leaves on a foe that survives it.
func wound() -> String:
	return "weakened"


## Bosses and unique monsters: no single blow or spell kills them outright, it wounds them.
func deathless() -> bool:
	return false


func crit_immune() -> bool:
	return false


## Is the spell mixed by an alchemist rather than spoken? Such spells never fail, silenced or not.
func mixes(_spell: Dictionary) -> bool:
	return false


func stealth() -> int:
	return -1


## Hit points regained at the end of each round, or lost if negative.
func regen() -> int:
	return 1 + level / 6 if "regeneration" in abilities else 0


## Can this actor still learn from a foe? ``measure``: the level that counts instead, if it is lower.
func is_worthy(foe: Actor, measure: float = INF) -> bool:
	return foe.level >= minf(measure, level) - Rules.rule("worthy_levels")


func initiative(rng: PyRandom) -> int:
	var v := 2 * attr("spd") + attr("dex") + level / 2 + rng.randint(1, 10)
	return v + skill("snake_speed") / 10 + [0, 5, 15][legend("snake_speed")] + 10 * int(has("hasted")) - 10 * int(has("slowed"))


func base_armor_class() -> int:
	return 10


func base_resist(_realm: String) -> int:
	return 0


func has(cond: String) -> bool:
	return conditions.has(cond)


func strength(cond: String) -> int:
	return conditions[cond][1] if conditions.has(cond) else 0


## False when the actor is immune.
func add_condition(cond: String, turns: int, power: int = 1) -> bool:
	if cond in immune or not alive():
		return false
	var old: Array = conditions.get(cond, [])
	if old:
		turns = Rules.PERMANENT if Rules.PERMANENT in [old[0], turns] else maxi(old[0], turns)
		power = maxi(power, old[1])
	conditions[cond] = [turns, power]
	if cond in Rules.HELPLESS:
		conditions.erase("hidden")
	return true


func cure(cond: String) -> bool:
	return conditions.erase(cond)


func alive() -> bool:
	return not conditions.has("dead")


## Still counts for its side: alive, present and not turned to stone.
func in_fight() -> bool:
	return alive() and not fled and not conditions.has("stoned")


func helpless() -> bool:
	return Rules.HELPLESS.any(has)


func can_act() -> bool:
	return in_fight() and not helpless()


func armor_class() -> int:
	var ac := base_armor_class()
	ac += strength("armormelt") - strength("blessed") - strength("armored") - 2 * strength("empowered")
	ac += 4 * int(has("blinded")) + 2 * int(has("irritated")) + 2 * int(has("slowed")) + 3 * int(has("berserk"))
	return ac - 2 * int(has("hasted")) - 2 * int(has("defending")) - 3 * int(has("blinking"))


func resist(realm: String) -> int:
	return base_resist(realm) + strength("ward:" + realm) + strength("ward:all") - 10 * strength("weakened")


func take_damage(amount: int) -> int:
	amount = maxi(0, amount)
	hp -= amount
	if amount:
		conditions.erase("asleep")
	if hp <= 0:
		die()
	return amount


func die() -> void:
	hp = 0
	conditions = {"dead": [Rules.PERMANENT, 1]}


func heal(amount: int) -> int:
	if not alive():
		return 0
	var before := hp
	hp = mini(max_hp, hp + maxi(0, amount))
	return hp - before


## True when the actor has just passed out from exhaustion.
func spend_stamina(amount: int) -> bool:
	stamina = maxi(0, stamina - amount)
	if stamina == 0 and alive() and not has("asleep"):
		add_condition("asleep", 3)
		stamina = maxi(1, max_stamina / 5)
		return true
	return false


func restore_stamina(amount: int) -> int:
	var before := stamina
	stamina = mini(max_stamina, stamina + maxi(0, amount))
	return stamina - before


## End of a round: counts the durations down and returns the conditions that ended.
func tick_conditions() -> Array:
	var ended := []
	for c: String in conditions.keys():
		if conditions[c][0] == Rules.PERMANENT:
			continue
		conditions[c][0] -= 1
		if conditions[c][0] <= 0:
			conditions.erase(c)
			ended.append(c)
	return ended
