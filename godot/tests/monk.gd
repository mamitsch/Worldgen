extends SceneTree
## What the Monk may hold, how it dodges, and that older journeys go on: godot --headless --path godot -s tests/monk.gd

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var h := Hero.create("Lu", "human", "monk", {"sex": "male", "seed": 3})
	var fits := func(who: Hero) -> Array: return Rules.items().filter(func(it: Dictionary) -> bool: return it.kind == "weapon" and who.can_use(it)).map(func(it: Dictionary) -> String: return it.key.get_slice("_plus", 0))
	var may := {}
	for k: String in fits.call(h):
		may[k] = true
	print("      a monk holds: ", may.keys())
	check("a staff and throwing stars", h.can_use(Rules.item("quarterstaff")) and h.can_use(Rules.item("bo")) and h.can_use(Rules.item("shuriken")))
	check("made staves too", h.can_use(Rules.item(Forge.key_of(Rules.item("bo"), 3, 0, 2))))
	check("no dagger, spear, halberd or sling", not ["dagger", "spear", "halberd", "sling", "javelin"].any(func(k: String) -> bool: return h.can_use(Rules.item(k))))
	check("daggers are not learnt", not h.may_learn("wand_dagger"))
	var ninja := Hero.create("Ko", "human", "ninja", {"sex": "male", "seed": 3})
	check("others hold what they held", ninja.can_use(Rules.item("dagger")) and ninja.can_use(Rules.item("spear")))
	var old: Dictionary = JSON.parse_string(JSON.stringify(h.to_dict()))
	old.equipment.weapon = "spear"
	old.skills.wand_dagger = 21
	old.skill_points = 2
	var back := Hero.from_dict(old)
	check("an older journey: the spear goes into the pack", back.equipment.weapon == null and back.count("spear") == 1)
	check("and what was learnt about daggers comes back as points", back.skill_points == 9 and not back.skills.has("wand_dagger"))
	h.rise_to(20)
	check("it steps aside more often with each level: %d" % Monk.dodge(h), Monk.dodge(h) == 21 and Monk.dodge(ninja) == 0)
	h.add_condition("asleep", 3)
	check("but not asleep", Monk.dodge(h) == 0)
	h.cure("asleep")
	var steps := 0
	var hits := 0
	for k in range(60):
		h.hp = h.max_hp
		h.conditions.clear()
		var e := Encounter.new([h], [[Monster.spawn(Monster.derive("ogre", "Ogre", 14, ["giant"], "large", [1, 1]), Lattice.rng(["ogre", k]))]], k)
		for _r in range(4):
			if e.winner == "":
				for ev: FightEvent in e.play({}):
					steps += int(ev.kind == "miss" and "meets nothing" in ev.text)
					hits += int(ev.kind == "hit" and ev.target == h)
	check("in fights it does: %d of %d blows" % [steps, steps + hits], steps > 0.1 * (steps + hits) and steps < 0.35 * (steps + hits))
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
