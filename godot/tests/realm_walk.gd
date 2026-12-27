extends "res://tests/craft_walk.gd"
## The seven realms: rituals, medicines and what is made up for later: godot --path godot -s tests/realm_walk.gd -- OUTPUT_DIRECTORY


## A hero of level 33 has the foundation of Golden Core broken, and climbs again.
func _fall() -> void:
	var h := Hero.create("Fallen", "human", "samurai", {"sex": "male", "seed": 5})
	h.roots = ["fire"]
	var young := {}
	while h.level < 33:
		h.xp = h.xp_for(h.level + 1) + 7
		h.level_up(null)
		if h.level == 12:
			young = {"skills": h.skills.duplicate(), "attributes": h.attributes.duplicate(), "hp": h.max_hp, "points": h.skill_points}
	h.gold = 100000
	var party := Party.new()
	party.add(h)
	while Realms.obstacle(h) == "":
		Realms.ritual(h, h.realm + 1, {}, party)
	h.equip(Rules.item("long_sword"))
	var sword: Dictionary = Rules.item("fate_sword_fire_5")
	h.give(sword)
	check("bound", h.equip(sword) == "" and h.bounds.has("fate_sword_fire"))
	print("      realm %d, %d life, " % [h.realm, h.max_hp], Realms.losses(h, 4))
	var had := h.gold
	print("      ", Realms.fall(h, 4, party))
	check("fallen: level %d, %d life, %d gold paid" % [h.level, h.max_hp, had - h.gold], h.level == 12 and h.realm == 3 and h.highest_level == 12 and had - h.gold == 1800 and h.xp == h.xp_for(12))
	check("as it was", h.skills == young.skills and h.attributes == young.attributes and h.skill_points == young.points)
	check("later medicines are lost", h.boons.keys() == ["2", "3"] and h.broken == 6 and Realms.breakable(h) == [2, 3])
	check("the sword is too strong", h.equipment.weapon == null and h.equip(sword) != "" and Treasure.guardians(h) == [sword] and Treasure.hungry(h).is_empty())
	var ev := []
	var left := Treasure.ward(h, 40, ev)
	check("it wards off once a round: " + ev[0].text, left == 20 and Treasure.ward(h, 40, ev) == 40 and Treasure.energy(h, sword) == 105)
	Treasure.recover(h, 1440)
	check("slowly: %.1f lost" % h.spent.fate_sword_fire, is_equal_approx(h.spent.fate_sword_fire, 7.5))
	var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept, too", kept.broken == 6 and is_equal_approx(kept.spent.fate_sword_fire, h.spent.fate_sword_fire) and kept.before == h.before)
	h.give(Realms.pill("rise_fire_2"))
	print("      ", Realms.ritual(h, 4, Realms.pill("rise_fire_2"), party))
	check("climbs again", h.realm == 4 and h.boons["4"] == ["fire", 2] and h.broken == 6)
	while h.level < 30:
		h.xp = h.xp_for(h.level + 1)
		h.level_up(null)
	while Realms.obstacle(h) == "":
		Realms.ritual(h, h.realm + 1, {}, party)
	check("and is whole again", h.realm == 6 and h.broken == 0 and h.equip(sword) == "")


func _play() -> void:
	var h := Hero.create("Test", "human", "samurai", {"sex": "male", "seed": 5})
	h.element = "fire"
	h.level = 12
	h.highest_level = 12
	h.skill_points = 200
	h.gold = 100000
	h.skills.sword = 25
	h.skills.wand_dagger = 25
	var alone := Party.new()
	alone.add(h)
	check("the first realm, and the sword one ahead", h.realm == 1 and h.tier_obstacle("sword") == "" and h.tier_obstacle("wand_dagger") == "needs the realm of Qi Gathering")
	h.open_tier("sword")
	h.skills.sword = 50
	check("not two ahead", h.tier_obstacle("sword") == "needs the realm of Qi Gathering")
	print("      ", Realms.ritual(h, 2, {}, alone))
	check("the medicine of the house: %d gold left" % h.gold, h.realm == 2 and h.boons["2"] == ["body", 1] and Realms.missed(h) == 0)
	Realms.ritual(h, 3, {}, alone)
	var fire := Realms.pill("rise_fire_1")
	check("made for the hero", Realms.effect(h, 4, Realms.pill("rise_water_2")) == ["body", 1] and Realms.effect(h, 4, Realms.pill("rise_fire_2")) == ["fire", 2] and Realms.effect(h, 4, Realms.pill("rise_fire_3")) == ["fire", 2])
	check("nobody knows the best, until it was asked", not Realms.knows(h, 4, alone) and Realms.advise(h, 4, alone) != "" and Realms.knows(h, 4, alone) and not Realms.knows(h, 5, alone))
	h.give(fire)
	print("      ", Realms.ritual(h, 4, fire, alone))
	check("a poor one blocks nothing", h.realm == 4 and Realms.missed(h) == 4 and h.count("rise_fire_1") == 0 and Realms.boon(h, "might") == 1)
	check("needs level 20", Realms.obstacle(h) == "needs level 20")
	h.give(Realms.pill("rise_fire_2"))
	check("no ritual twice", Realms.ritual(h, 4, Realms.pill("rise_fire_2"), alone) == "" and h.count("rise_fire_2") == 1)
	_fall()
	var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept", kept.realm == 4 and kept.boons == h.boons and kept.max_hp == h.max_hp)
	var risen := Hero.create("Test", "elf", "mage", {"sex": "male", "seed": 5})
	risen.rise_to(33)
	check("who rises by itself climbs, too: %s" % risen.boons, risen.realm == 6)
	for k: String in ["rise_body_1", "rise_body_2", "rise_fire_2", "rise_light_4", "rise_dragon_6"]:
		var r := Crafts.recipe("brewing:" + k)
		print("      %s, %d gold: %s, difficulty %d. %s" % [Rules.item(k).name, Rules.item(k).value, r.needs, r.difficulty(), Realms.effect_text(Realms.of(Rules.item(k)), Realms.grade_of(Rules.item(k)))])
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	var who: Hero = party.members[0]
	who.level = 12
	who.highest_level = 12
	who.xp = 0
	who.gold = 60000
	game._heroes.page = PartyView.GROWTH
	game._heroes.open(0)
	await picture("realm_growth")
	await _tap("The seven realms", game._heroes)
	await picture("realm_table")
	game._scroll.close()
	game._heroes.close()
	var site: Records.Site = game.world.layout.site_in(game._tile())
	var v: ServiceView = game._service
	game._open_town(site, "temple")
	await create_timer(0.4).timeout
	await picture("realm_temple")
	check("asks first", await _tap(who.name + ": Qi", v) and game._scroll.visible and who.realm == 1)
	await picture("realm_ritual")
	check("the ritual", await _tap("Lesser Marrow", game._scroll) and who.realm == 2)
	await _tap(who.name + ": Foundation", v)
	await _tap("Lesser Marrow", game._scroll)
	who.element = "fire"
	who.give(Rules.item("rise_fire_2"))
	who.give(Rules.item("rise_body_2"))
	await _tap(who.name + ": Golden", v)
	await picture("realm_choice")
	check("advice", await _tap("Ask for advice", game._scroll) and Realms.knows(who, 4, party) and game._scroll.visible)
	await picture("realm_advice")
	check("a poor choice", await _tap("Lesser Marrow", game._scroll) and who.realm == 4 and Realms.missed(who) == 4)
	await picture("realm_missed")
	var tall: Hero = party.members[1]
	while tall.level < 14:
		tall.xp = tall.xp_for(tall.level + 1)
		tall.level_up(null)
	who.before.clear()
	while Realms.obstacle(tall) == "":
		Realms.ritual(tall, tall.realm + 1, {}, party)
	who.gold = 60000
	v.show_page()
	await _tap("Break the foundation of " + tall.name, v)
	await picture("realm_foundations")
	await _tap("Golden Core", game._scroll)
	await picture("realm_losses")
	check("asks twice", await _tap("Break the foundation", game._scroll) and tall.level == 14)
	await picture("realm_twice")
	check("and falls", await _tap("Break it", game._scroll) and tall.level == 12 and tall.realm == 3)
	for t in [1, 2, 3]:
		var there := {}
		for week in range(10):
			for k: String in Shop.new("s%d" % week, "alchemist", "x", t, 7, 1).stock:
				if k.begins_with(Realms.PILL):
					there[k.get_slice("_", 2)] = there.get(k.get_slice("_", 2), 0) + 1
		print("      medicines by grade in ten shops of size %d: %s" % [t, there])
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
