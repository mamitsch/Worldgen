extends SceneTree
## What heroes learn about creatures: godot --headless --path godot -s tests/knowing.gd


var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	var keys := {}
	var fauna: Dictionary = Tables.of("fauna")
	for s: Dictionary in fauna.species + fauna.deep:
		keys[s.key] = Knowing.family_of(s.key, [s.kind]).key
	check("every creature has a family (%d)" % keys.size(), keys.values().all(func(f: String) -> bool: return f != ""))
	var party := Party.ready_made(7)
	print(party.members.map(func(h: Hero) -> String: return "%s %s %s %s" % [h.name, h.cls_key, h.blood, h.element]))
	for h: Hero in party.members:
		h.lore = {}
		h.skills.erase("mythology")
	var wolf := Knowing.family_of("wolf")
	var h := party.members[0]
	for n in range(400):
		Knowing.teach(h, "wolf", [], Knowing.STUDIED)
	check("the first tier ends at 25", Knowing.of_kind(h, "wolf") == 25 and Knowing.of_family(h, wolf) == 25)
	print("      skill ", h.skill("mythology"), " after wolves only")
	Knowing.teach(h, "deer", [], Knowing.STUDIED, 1.0)
	check("other creatures still teach", Knowing.of_kind(h, "deer") > 0)
	check("a cousin is known by the family only", Knowing.of_kind(h, "ice_wolf") == 0 and Lore.facts(h, "ice_wolf", []).has("level_about") and not Lore.facts(h, "ice_wolf", []).has("special"))
	check("the very kind shows what is special", Lore.facts(h, "wolf", []).has("special") and not Lore.facts(h, "wolf", []).has("life_exact"))
	var one := party.members[2]
	one.lore = {}
	Knowing.look(one, "bear", [], Knowing.STUDIED, 0)
	var after: Dictionary = one.lore.duplicate(true)
	var saw := Lore.facts(one, "bear", []).size()
	var told: Variant = Knowing.look(one, "bear", [], Knowing.STUDIED, 1)
	check("a second look teaches only if it shows more: %s" % [told], (told == null and one.lore == after) or Lore.facts(one, "bear", []).size() > saw)
	check("and at last nothing", Knowing.look(one, "bear", [], Knowing.STUDIED, Knowing.LESSONS) == null)
	h.skills.mythology = 25
	h.level = 3
	h.highest_level = 3
	h.skill_points = 5
	h.realm = 3                                              # tiers belong to realms
	check("the next tier opens for points", h.tier_obstacle("mythology") == "" and h.open_tier("mythology") and Knowing.ceiling(h) == 50)
	for n in range(400):
		Knowing.teach(h, "wolf", [], Knowing.STUDIED)
	check("and teaches more", Knowing.of_kind(h, "wolf") == 50)
	h.blood = "wolf"
	h.lore = {}
	check("wolf blood knows wolves from birth", Knowing.of_family(h, wolf) == 15 and Knowing.pace(h, wolf) == 2 * Knowing.pace(h, Knowing.family_of("bear")) or h.element in Knowing.family_of("bear").elements)
	check("the others know nothing of it", Knowing.of_kind(party.members[1], "wolf") == 0 and not Lore.facts(party.members[1], "wolf", []).has("special"))
	Knowing.beaten(party, [Monster.template_of(Dungeon.species("ogre"), 4)])
	check("a victory teaches everybody", party.members.all(func(m: Hero) -> bool: return Knowing.of_kind(m, "ogre") > 0))
	for who: Hero in party.members:                          # how long it takes
		who.blood = ""
		who.element = ""
		who.lore = {}
		who.skills.mythology = 0
		var n := 0
		while who.skill("mythology") < 25 and n < 2000:
			Knowing.teach(who, keys.keys()[n % 40], [], Knowing.STUDIED if n % 3 == 0 else Knowing.BEATEN, 1.0 if n % 3 == 0 else 3.0)
			n += 1
		print("      %s reaches 25 after %d fights with one look in three" % [who.cls_key, n])
	for m: float in [7.0, 60.0, 340.0]:
		print("      ", m, ": ", Lore.span(m, 0.5, "wolf"), ", ", Lore.span(m, 0.25, "bear"), ", ", Lore.span(m, 0.1, "orc"))
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
