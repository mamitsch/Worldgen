class_name Skirmish
extends Encounter
## A fight the party has no part in: guards against a pack. Both sides play themselves; no experience and no loot. See ``worldgen/rpg/skirmish.py``.
##
##     var s := Skirmish.new(guards, [pack, ...], seed); s.run(40)


func _init(defenders: Array, attackers: Array, seed_: int, dark_: bool = false) -> void:
	super([], attackers, seed_, {"rng": Lattice.rng(["encounter", seed_, defenders.size()]), "surprised": true})
	members = defenders
	ranks = false
	heroes = Host.new([defenders.slice(0, Party.FRONT), defenders.slice(Party.FRONT)])
	var levels := 0
	for m: Actor in defenders:
		levels += m.level
	party_level = Rules.rounded(levels / float(defenders.size()))
	dark = dark_ and not monsters.actors().any(func(t: Actor) -> bool: return Encounter._is_any(t, LIGHT_BEARERS))
	gloom = 0


func _finish() -> void:
	heroes.clouds.clear()
	monsters.clouds.clear()
