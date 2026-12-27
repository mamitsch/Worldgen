extends "res://tests/repute_walk.gd"
## A name for every hero, the homes and lands of the sects, and how deeds are forgotten: godot --path godot -s tests/renown_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var w: World = game.world
	var rep: Renown = game._repute
	var v: ServiceView = game._service
	var all: Array = rep.heroes()
	var a: Hero = all[0]
	var b: Hero = all[1]
	var home: Records.Site = w.layout.site_in(game._tile())
	# what one does and what all do
	rep.earn("site:%d" % home.id, 10, [a])
	print("      ", rep.read_news())
	check("one hero has earned it", rep.earned(a, "site:%d" % home.id) > 9.9 and rep.earned(b, "site:%d" % home.id) == 0)
	rep.speaks = a
	var high := rep.guards.standing(home)
	rep.speaks = b
	check("who speaks counts: %d and %d" % [high, rep.guards.standing(home)], high != rep.guards.standing(home))
	rep.speaks = a
	var sum := 0.0
	for p: Array in rep.parts("site", home):
		sum += p[1]
	check("the sum is the standing: %.1f, %d" % [sum, rep.guards.standing(home)], absf(sum - rep.guards.standing(home)) <= 1.5)
	# time
	for row: Array in [[2, 20], [5, 60], [10, 120], [20, 360], [30, 1080]]:
		check("%d points last %d days" % row, Renown.lasts(row[0]) == row[1] and Renown.lasts(-row[0]) == row[1])
	var then: int = game.minutes
	rep.earn("site:%d" % home.id, 12, [b], true)
	game.minutes = then + 60 * 1440
	check("half is forgotten after half the time: %.1f" % rep.earned(a, "site:%d" % home.id), absf(rep.earned(a, "site:%d" % home.id) - 5) < 0.2)
	game.minutes = then + 121 * 1440
	check("then nobody speaks of it, but of a life saved they do", rep.earned(a, "site:%d" % home.id) == 0 and rep.earned(b, "site:%d" % home.id) >= 12)
	game.minutes = then
	# foes and friends are worked out, not written
	rep.earn("people:dwarf", 40, [a])
	rep.read_news()
	check("elves resent a friend of the dwarves: %.0f" % rep.echoed(a, "elf"), rep.echoed(a, "elf") <= -20 and not a.renown.deeds.has("people:elf"))
	# sects
	var sects := rep.sects
	check("every sect has a home", sects.homes.size() == 8)
	check("and land", sects.homes.keys().all(func(k: String) -> bool: return sects.territory(k).size() >= 1) or w.w < 65)
	var key := "cloud_sword"
	var place: Records.Site = sects.homes[key]
	check("its home is shut: %s" % rep.barred(place), rep.barred(place) != "" and rep.refusal(place) != "" and rep.halls(place).has(key))
	check("too low: %s" % rep.obstacle(key), not rep.join(key))
	a.level = 9
	a.highest_level = 9
	rep.earn("faction:" + key, 45, [a])
	rep.speaks = a
	print("      ", rep.read_news(), " ", rep._name(a, key))
	while rep._name(a, key) < 25:
		rep.earn("faction:" + key, 10, [a])
	check("%s joins alone: %s" % [a.name, rep.obstacle(key)], rep.join(key) and rep.rank(key, a) >= 1 and rep.rank(key, b) == 0)
	a.renown.joined.sect[1] = 1
	a.level = 7
	check("a low member brings no guests: %s" % rep.barred(place), rep.rank(key, a) == 1 and rep.barred(place) != "")
	rep.read_news()
	game._open_town(place, "inn")
	await create_timer(0.3).timeout
	check("only the hall: %s" % [v.doors()], v.visible and not v.doors().has("inn") and v.doors().has("hall:" + key))
	v._go("hall:" + key)
	await picture("home")
	var skill := a.may_learn("sword")
	var before := a.skill("sword")
	a.gold += 500
	if skill:
		v._go("hall:" + key)
		check("practice", await _press("Sword") and a.skill("sword") > before)
		check("once a week", Sects.practice_obstacle(a, "sword", rep.week()) != "")
	a.level = 9
	while rep._name(a, key) < 50:
		rep.earn("faction:" + key, 10, [a])
	check("an inner disciple brings guests", rep.rank(key, a) == 2 and rep.barred(place) == "")
	print("      ", rep.read_news())
	game._open_town(place, "inn")
	await create_timer(0.3).timeout
	check("the inn is open", v.doors().has("inn") or rep.guards.standing(place) <= -50)
	v._go("guards")
	v._speakers()
	await picture("speakers")
	check("a page for the speaker", game._scroll.visible)
	check("%s speaks" % b.name, await _press(b.name) and rep.speaker() == b)
	v.close()
	rep.speaks = a
	# a deed in its land
	var owned: Records.Site = sects.territory(key)[0]
	check("its land listens to it", rep.parts("site", owned).any(func(p: Array) -> bool: return p[0].contains("belongs")) and rep.halls(owned).has(key))
	var with_sect := rep.earned(a, "faction:" + key)
	rep.guards.change(owned, -6)
	check("its guards are disciples", rep.earned(a, "faction:" + key) < with_sect)
	# rank stays, falling out does not
	game.minutes = then + 2000 * 1440
	check("the rank stays when all is forgotten: %.0f" % rep._name(a, key), rep.rank(key, a) == 2 and rep.earned(a, "faction:" + key) == 0)
	game.minutes = then
	# pages
	game._show_reputation()
	await picture("name")
	check("the page", game._scroll.visible)
	check("why", await _press("Cloud Sword") and game._scroll.visible)
	await picture("sum")
	game._names.forgetting()
	await picture("forgetting")
	game._names.all_sects()
	await picture("sects")
	check("a sect", await _press("Cloud Sword"))
	await picture("sect")
	check("its land on the map", await _press("Its land on") and game.map.visible and game.map.sect == key)
	await picture("land")
	game._show_lands("")
	game.map.change_zoom(-9)
	await picture("lands")
	game._toggle_map()
	game._save()
	var kept: Dictionary = game._load()
	check("saved with the hero", kept.party[0].renown.joined.sect[0] == key)
	rep.earn("faction:" + key, -100, [a])
	print("      ", rep.read_news())
	check("cast out", rep.rank(key, a) == 0)
	# trials and lessons
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
