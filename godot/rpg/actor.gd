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


func attr(_key: String) -> int:
	return 0


func skill(_key: String) -> int:
	return 0


func legend(_skill: String) -> int:
	return 0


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
