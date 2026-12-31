extends "res://tests/menu_walk.gd"
## The test world, played: from the menu to every sight, into every dungeon, beaten and up again: godot --path godot -s tests/trial_walk.gd -- OUTPUT_DIRECTORY


## Nothing is drawn between the pictures: without a graphics chip that takes most of the time.
func picture(name: String) -> void:
	RenderingServer.render_loop_enabled = true
	await super(name)
	RenderingServer.render_loop_enabled = false


func _settle() -> void:
	while game._busy:
		await process_frame
	await process_frame


func _go(s: TestWorld.Sight) -> void:
	game._scroll.close()
	await game._go_to_sight(s)
	await _settle()


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await create_timer(0.5).timeout
	await picture("front")
	check("on the front page", await _pick(TestWorld.TITLE))
	check("a level", await _pick("20"))
	await picture("choice")
	var from := Time.get_ticks_msec()
	check("set out", await _pick("Go to the test world"))
	await _settle()
	print("      ready after %d ms" % (Time.get_ticks_msec() - from))
	var w: World = game.world
	var t := w.trial
	check("in the first town", t != null and game._site_here() == t.home and game._among_people())
	check("six heroes of level 20 with gold", game.party.members.size() == 6 and game.party.members.all(func(h: Hero) -> bool: return h.level == 20 and h.gold == TestWorld.GOLD))
	await create_timer(1.0).timeout
	check("told what it is", game._scroll.visible)
	await picture("told")
	game._scroll.close()
	await picture("begin")
	await press(KEY_F9)
	check("the list opens", game._scroll.visible)
	await picture("places")
	await create_timer(0.3).timeout
	var chosen := t.sights[16]                            # with the keyboard, down a list longer than the screen
	for _k in range(16):
		await press(KEY_DOWN)
	await press(KEY_ENTER)
	await _settle()
	check("the arrows and Enter lead to %s" % chosen.name, game.land.party == chosen.at)
	game._scroll.close()
	await press(KEY_M)
	check("the map opens", game.map.visible)
	for _k in range(6):
		await press(KEY_PLUS)
	await picture("map")
	await press(KEY_M)
	for s: TestWorld.Sight in t.sights:
		await _go(s)
		check("%s: %s" % [s.group, s.name], game.land.party == s.at and game.land.depth == 0 and not game._busy and not game._fight.battle)
		if s.group != "Dungeons":
			if s.group == "Towns and places":
				var here := game._site_here() as Records.Site
				check("      it is the place itself, and serves the party", here.name == s.name and game._repute.refusal(here) == "")
				if Towns.tier_of(here) > 0:
					game._visit()
					await create_timer(0.1).timeout
					check("      it has rooms or shops", game._service.visible or Halls.has(w, here))
					game._service.close()
			await picture(s.name.to_lower().replace(" ", "_"))
	for id: int in t.dungeons:
		var site := w.sites[id]
		var row: Array = t.dungeons[id]
		var s: TestWorld.Sight = t.sights.filter(func(o: TestWorld.Sight) -> bool: return o.group == "Dungeons" and o.about.begins_with(game._book.dungeons.title(site)))[0]
		await _go(s)
		var e: Vector3i = game._book.stair(site)
		if e.z:
			await game._pass_through(Halls.gate_of(site), "", "")
			game.land.enter(w, Vector2i(e.x, e.y), 1)
			game._arrive()
		check("%s: its stair is here" % s.name, game._stair_site == site)
		await game._go_below(site)
		await _settle()
		check("      the right one", game._delve != null and game._delve.dungeon.theme == row[0] and game._delve.dungeon.depth() == TestWorld.FLOORS and roundi(game._delve.dungeon.surface_level) == row[1])
		game._delve.over = "defeat"                          # beaten there
		for h: Hero in game.party.members:
			h.die()
		game._fall()
		await _settle()
		check("      beaten, and up again outside", game._delve == null and game.party.members.all(func(h: Hero) -> bool: return h.alive() and h.hp == h.max_hp) and not game._end.visible)
	await _go(t.sights[0])
	for s in t.places:
		if s.lives() and Towns.tier_of(s) > 0:
			var began := Time.get_ticks_msec()
			var quests: Array = game._quests.board(s, game.party)
			check("work in %s: %d, %d ms" % [s.name, quests.size(), Time.get_ticks_msec() - began], quests.size() > 0 or Towns.tier_of(s) < 2)
	var at: Vector2i = game.land.party
	game._save()
	check("the journey says where it plays", Journeys.all()[0].story == TestWorld.TITLE)
	await _once_more()
	check("it goes on in the test world", game.world.trial != null and game.world.trial.safe and game.land.party == at and game._places.visible)
	game._begin(TestWorld.SEED, TestWorld.SIDE, {"trial": {"level": 1, "safe": false}})
	await _settle()
	game._scroll.close()
	for h: Hero in game.party.members:
		h.die()
	game._fall()
	check("whoever wants to can fall for good", game._end.visible and game.party.members[0].level == 1)
	game._end.visible = false
	game._begin(7, 17, {})
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await _settle()
	check("other worlds have no list", game.world.trial == null and not game._places.visible)
	await press(KEY_F9)
	check("nor a key for it", not game._scroll.visible)
	print("%d wrong" % bad)
	quit(bad)
