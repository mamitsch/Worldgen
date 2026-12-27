extends "res://tests/craft_walk.gd"
## The skills of this game: godot --path godot -s tests/skill_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	var all: Array = Rules.table("skills").map(func(s: Dictionary) -> String: return s.key)
	check("%d skills" % all.size(), all.size() == 38)
	print("      ", ", ".join(Rules.table("skills").map(func(s: Dictionary) -> String: return s.name)))
	for c: Dictionary in Rules.table("classes"):
		var lost: Array = (c.learns + c.skills + c.primary).filter(func(k: String) -> bool: return k not in all and k not in Rules.ATTRIBUTES)
		check("%s learns %d" % [c.name, c.learns.size()], lost.is_empty())
	for p: Dictionary in Rules.table("paths"):
		check("path of %s: %s" % [p.name, p.skills], p.skills.all(func(k: String) -> bool: return k in all))
	for it: Dictionary in Rules.items():
		if it.kind == "weapon" and it.skill not in all:
			check("%s has no skill" % it.name, false)
	check("no guns", not Rules.items().any(func(it: Dictionary) -> bool: return "musket" in it.key or it.ammo == "shot"))
	check("no recipe for shot", not Crafts.all().keys().any(func(k: String) -> bool: return "shot" in k and "slingshot" not in k or "musket" in k))
	for c: String in ["fighter", "priest", "mage", "thief", "monk", "ninja", "bishop"]:
		var h := Hero.create("Test", "human", c, {"sex": "male", "seed": 5})
		print("      %s holds %s; ahead in %s" % [c, ", ".join(["battle_axe", "mace", "sling", "throwing_knife", "shuriken", "javelin", "stone", "long_sword"].filter(func(k: String) -> bool: return Rules.has_item(k) and h.can_use(Rules.item(k)))), SkillList.ahead(h)])
	for c: String in ["thief", "alchemist", "ninja", "samurai"]:
		var h := Hero.create("Test", "human", c, {"sex": "male", "seed": 5})
		h.rise_to(20)
		var row := {}
		for k: String in h.skills:
			row[Rules.entry("skills", k).name] = h.skill(k)
		print("      ", c, " ", row)
		check("nothing spent on what does nothing", h.skill("diplomacy") == 0)
	_things()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	var who: Hero = party.members[0]
	who.gold = 5000
	for k: String in ["ring_of_leeches", "long_sword_plus1", "fate_sword_fire_1"]:
		who.give(Unknown.veil(Rules.item(k)))
	game._heroes.page = 1
	game._heroes.open(0)
	await picture("skills_page")
	game._heroes.page = 0
	game._heroes.open(0)
	await picture("unknown_pack")
	await _tap("Unknown Jian", game._heroes)
	await picture("unknown_look")
	game._scroll.close()
	who.skills.artifacts = 90
	print("      ", who.inventory.map(func(i: Dictionary) -> String: return i.name))
	who.take(Unknown.veil(Rules.item("long_sword_plus1")).key)
	game._heroes.open(0)
	check("a treasure can be looked at", await _tap("Unknown Jian", game._heroes))
	await picture("unknown_treasure")
	game._scroll.close()
	who.skills.artifacts = 0
	game._heroes.close()
	game._open_town(game.world.layout.site_in(game._tile()), "temple")
	await create_timer(0.4).timeout
	await picture("unknown_temple")
	check("the temple knows", await _tap("Unknown Ring", game._service) and who.count("ring_of_leeches") == 1)
	game._service.close()
	await calm()
	game._go_below(game._book.dungeons.nearest(Vector2i(posmod(game.land.party.x, game.world.voxels()), game.land.party.y)))
	await create_timer(1.5).timeout
	await calm()
	var d: Delve = game._delve
	for n: int in [0, 20, 60, 90, 100]:
		who.skills.mapping = n
		who.skills.scouting = n
		who.tiers.mapping = 4 if n == 100 else 0
		who.tiers.scouting = who.tiers.mapping
		print("      Mapping %d: step %d, %d things, %d rooms, %d felt" % [n, d.mapping(), d.charted().size(), d.outlined().size(), d.felt().size()])
		if n in [0, 60, 100]:
			await press(KEY_M)
			await picture("map_%d" % n)
			await press(KEY_M)
	check("a legend sees the whole floor", d.outlined().size() + 1 >= d.floor_().rooms.size() - 1 and d.felt().size() == d.floor_().packs.size())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))


func _things() -> void:
	var party := Party.new()
	var h := Hero.create("Test", "human", "fighter", {"sex": "male", "seed": 5})
	h.gold = 5000
	party.add(h)
	var counts := {}
	var rng := PyRandom.new(3)
	for k in range(60):
		for t: Array in Loot.treasure_chest(4 + k / 2, rng).items:
			if Unknown.hides(t[0]):
				counts[t[0].name] = counts.get(t[0].name, 0) + 1
				var real := Unknown.real(t[0])
				if not real.magical or not Rules.has_item(t[0].key) or "+" in t[0].name:
					check("veiled " + real.name, false)
	print("      ", counts)
	for it: Dictionary in Rules.items() + Rules.table("fated"):
		Unknown.veil(Rules.item(it.key) if Unknown.secret(it) else it)
	var ring := Unknown.veil(Rules.item("ring_of_leeches"))
	var blade := Unknown.veil(Rules.item("long_sword_plus1"))
	print("      %s: %s | %s: %s" % [ring.name, ring.about, blade.name, blade.about])
	h.give(ring)
	h.give(blade)
	check("a stranger to magic: " + Unknown.study(party, ring)[0], true)
	h.skills.artifacts = 12
	check("a warning: " + Unknown.study(party, ring)[0], "cursed" in Unknown.study(party, ring)[0])
	h.skills.artifacts = 60
	check("a master knows: " + Unknown.study(party, blade)[0], Unknown.study(party, blade)[1])
	var orb := Unknown.veil(Rules.item("fate_sword_fire_2"))
	check("no treasure: " + Unknown.study(party, orb)[0], not Unknown.study(party, orb)[1] and h.equip(orb) != "")
	check("the smith knows no rings", Unknown.trade("weapons", blade) and not Unknown.trade("weapons", ring) and Unknown.trade("magic", ring))
	print("      ", Unknown.pay(party, h, blade, false).text, " %d gold left" % h.gold)
	check("known now", h.count("long_sword_plus1") == 1 and h.count(blade.key) == 0)
	check("put on, it bites", h.equip(ring) == "" and h.equipment.accessory.cursed and h.unequip("accessory") != "")
	h.give(blade)
	var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept unknown", kept.inventory.any(func(i: Dictionary) -> bool: return i.key == blade.key and i.name == blade.name))
