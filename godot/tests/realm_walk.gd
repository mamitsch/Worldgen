extends "res://tests/craft_walk.gd"
## The seven realms: breakthroughs with pills and in a temple, flaws and mending: godot --path godot -s tests/realm_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	var h := Hero.create("Test", "human", "samurai", {"sex": "male", "seed": 5})
	h.element = "fire"
	h.level = 12
	h.highest_level = 12
	h.skill_points = 200
	h.skills.sword = 25
	h.skills.wand_dagger = 25
	check("the first realm, and the sword one ahead", h.realm == 1 and h.tier_obstacle("sword") == "" and h.tier_obstacle("wand_dagger") == "needs the realm of Qi Gathering")
	h.open_tier("sword")
	h.skills.sword = 50
	check("not two ahead: %s" % h.tier_obstacle("sword"), h.tier_obstacle("sword") == "needs the realm of Qi Gathering")
	print("      ", Realms.step(h, Realms.pill("rise_2")))
	print("      ", Realms.step(h))
	check("the first realms take any pill or a temple", h.realm == 3 and h.flaws.is_empty())
	check("only what suits", Realms.suits(h, 4, Realms.pill("rise_4_fire")) and not Realms.suits(h, 4, Realms.pill("rise_4_water")) and not Realms.suits(h, 4, Realms.pill("rise_4")) and not Realms.suits(h, 4))
	print("      ", Realms.step(h, Realms.pill("rise_4_water")))
	h.path = "blade"
	h.skills.wand_dagger = 75
	h.tiers.wand_dagger = 2
	h.skills.sword = 75
	h.tiers.sword = 2
	check("a flaw stops the path, not the rest: %s, %s" % [h.tier_obstacle("sword", true), h.tier_obstacle("wand_dagger", true)], h.tier_obstacle("sword", true).contains("flaw") and h.tier_obstacle("wand_dagger", true) == "")
	check("needs level 20", Realms.obstacle(h) == "needs level 20")
	var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept", kept.realm == 4 and kept.flaws == [4])
	var risen := Hero.create("Test", "elf", "mage", {"sex": "male", "seed": 5})
	risen.rise_to(33)
	check("who rises by itself does it well", risen.realm == 6 and risen.flaws.is_empty())
	for k: String in ["rise_2", "rise_4", "rise_4_fire", "rise_6_light", "rise_7_metal"]:
		var r := Crafts.recipe("brewing:" + k)
		print("      %s, %d gold: %s, difficulty %d" % [Rules.item(k).name, Rules.item(k).value, r.needs, r.difficulty()])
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
	who.give(Rules.item("rise_2"))
	game._heroes.page = PartyView.GROWTH
	game._heroes.open(0)
	await picture("realm_growth")
	check("asks first", await _tap("Break through to Qi", game._heroes) and game._scroll.visible and who.realm == 1)
	await picture("realm_ask")
	check("broken through", await _tap("Take it", game._scroll) and who.realm == 2 and who.count("rise_2") == 0)
	await _tap("The seven realms", game._heroes)
	await picture("realm_table")
	game._scroll.close()
	game._heroes.close()
	var site: Records.Site = game.world.layout.site_in(game._tile())
	var v: ServiceView = game._service
	game._open_town(site, "temple")
	await create_timer(0.4).timeout
	await picture("realm_temple")
	check("a night in the temple", await _tap(who.name + ": Foundation", v) and who.realm == 3 and who.flaws.is_empty())
	check("the next one warns", await _tap(who.name + ": Golden", v) and game._scroll.visible and who.realm == 3)
	await picture("realm_warning")
	check("a flaw", await _tap("Do it all the same", game._scroll) and who.realm == 4 and who.flaws == [4])
	await picture("realm_flaw")
	var of: Array = Realms.nature(who)
	if of.is_empty():
		who.element = "fire"
		of = ["fire"]
	who.give(Rules.item(Realms.key(4, of[0])))
	v._again()
	check("mended: %d gold left" % Purse.total(party), await _tap("Mend the flaw", v) and who.flaws.is_empty() and Purse.total(party) > 30000)
	await picture("realm_mended")
	for t in [1, 2, 3]:
		var there := {}
		for week in range(10):
			for k: String in Shop.new("s%d" % week, "alchemist", "x", t, 7, 1).stock:
				if k.begins_with(Realms.PILL):
					there[k] = there.get(k, 0) + 1
		print("      pills in ten shops of size %d: %s" % [t, there])
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))

