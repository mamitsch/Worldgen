extends "res://tests/repute_walk.gd"
## The story of the three friends by the pages of the game: godot --path godot --fixed-fps 60 -s tests/story_walk.gd -- OUTPUT_DIRECTORY
## It begins the story, walks its chapters by the doors of the sect, is found by hunters, is led away by the cat, and faces the master.


## Frames are only drawn for pictures: the test runs on machines without a graphics card. Needs --fixed-fps; take it out if the game gets particles.
func picture(name: String) -> void:
	RenderingServer.render_loop_enabled = true
	await super(name)
	RenderingServer.render_loop_enabled = false


func _end_fight(how: String) -> void:
	var e: Encounter = game._fight.battle.enc
	if how == "party":
		for m: Actor in e.monsters.actors():
			m.hp = 0
			m.die()
		e._share_out()
	else:
		for h: Hero in game.party.members:
			h.hp = 0
			h.die()
	e.winner = how
	game._settle()
	game._leave_fight()
	await create_timer(0.4).timeout


## Walks until something begins a fight, from a place beyond the last houses. Returns the steps it took.
func _walk_out() -> int:
	game.land.party = _open_way(game.land.party + Vector2i(48, 48))
	game._arrive()
	game._grace = 0
	var steps := 0
	for k in range(160):
		if game._fight.battle and game._tale_fight == "":   # something wild was faster
			await _end_fight("party")
			game._grace = 0
		if game._fight.battle:
			return steps
		if game._step(Vector2i(1, 0) if k % 2 == 0 else Vector2i(0, 1), true):
			steps += 1
		if k % 10 == 9:
			await process_frame
	return steps


func _rise(to: int) -> void:
	var rng := Lattice.rng(["story walk"])
	for h: Hero in game.party.members:
		h.gain_xp(h.xp_for(to) - h.xp, false)
		while h.can_level_up():
			h.level_up(rng)
		h.realm = Realms.at(h.level)
		h.hp = h.max_hp


func _play() -> void:
	RenderingServer.render_loop_enabled = false
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._begin(Story.SEED, Story.SIDE, {"tale": true})
	await create_timer(0.5).timeout
	await calm()
	var t: Story = game._tale
	check("a story has begun", t != null and t.step == Story.HOME)
	var w: World = game.world
	var village := t.site(w, t.village)
	var home := t.site(w, t.home)
	var p: Party = game.party
	check("three friends: %s" % [p.members.map(func(h: Hero) -> String: return h.name)], p.members.size() == 3)
	check("and their cat, with %s" % p.members[Story.CAT_OF].name, p.members[Story.CAT_OF].companions.size() == 1 and p.members[Story.CAT_OF].companions[0].name == Story.CAT)
	check("they stand in their village: %s" % village.name, w.layout.site_in(game._tile()) == village)
	check("the story is told", game._scroll.visible)
	await picture("begin")
	game._scroll.close()
	game._show_quests()
	await picture("aim")
	game._scroll.close()
	# they are taken in
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("taken in as disciples", t.step == Story.DISCIPLES and game._scroll.visible)
	await picture("taken_in")
	game._scroll.close()
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("until the work is done the town is a town", game._service.visible)
	game._service.close()
	# two chores, and the tithe
	for h: Hero in p.members:
		h.gold = 100
	t.wins = Story.CHORE_FIGHTS
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("the sect keeps half: %d gold left" % Purse.total(p), t.chores == 1 and Purse.total(p) == 150 and t.wins == 0)
	game._scroll.close()
	_rise(Story.CELLAR_LEVEL)
	t.wins = Story.CHORE_FIGHTS
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("then they are sent to the cellar", t.step == Story.CELLAR)
	await picture("sent_down")
	game._scroll.close()
	# the cellar
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("the cellar is told before the fight", game._scroll.visible and game._fight.battle == null)
	check("Go on", await _press("Go on"))
	await create_timer(0.5).timeout
	check("something comes out of the dark", game._fight.battle != null and game._tale_fight == "cellar")
	await picture("cellar")
	await _end_fight("party")
	check("they flee, and are hunted from tomorrow", t.step == Story.HUNTED and t.hunt_at == game.minutes + Story.FIRST_HUNT - (game.minutes - t.log[-1][0]))
	await picture("fled")
	game._scroll.close()
	game._save()
	var again := Story.from_dict(JSON.parse_string(JSON.stringify(t.to_dict())))
	check("a save keeps the story", again.step == t.step and again.hunt_at == t.hunt_at and again.home == t.home and again.log.size() == t.log.size())
	check("the save holds it", game._load().has("story"))
	# hunters
	game.minutes = t.hunt_at + 1
	var steps := await _walk_out()
	check("hunters find them on the road, after %d steps" % steps, game._fight.battle != null and game._tale_fight == "hunt")
	await picture("hunters")
	var names: Array = game._fight.battle.groups().map(func(g: Dictionary) -> String: return g.name)
	check("outer disciples: %s" % [names], names.any(func(n: String) -> bool: return "Outer Disciple" in n))
	# beaten, and led away
	for h: Hero in p.members:
		h.gold = 80
	await _end_fight("monsters")
	check("the cat leads them away", t.rescues == 1 and p.members.all(func(h: Hero) -> bool: return h.alive() and h.hp >= 1) and not game._end.visible)
	check("poorer: %d gold" % Purse.total(p), Purse.total(p) == 180)
	check("the same band comes again", t.rung == 0 and t.hunt_at > game.minutes)
	await picture("led_away")
	game._scroll.close()
	# a band is beaten
	game.minutes = t.hunt_at + 1
	for h: Hero in p.members:
		h.hp = h.max_hp
	steps = await _walk_out()
	check("found again", game._fight.battle != null)
	var before: int = p.members[0].xp
	await _end_fight("party")
	check("beaten: the next rung, and they have learnt", t.rung == 1 and p.members[0].xp > before)
	game._scroll.close()
	# the master
	t.rung = Story.RUNGS.size()
	_rise(Story.MASTER)
	check("no elder is left", t.elders_left() == 0 and t.master().size() == 1)
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("the gate asks", game._scroll.visible and game._fight.battle == null)
	await picture("gate")
	check("Face him", await _press("Face"))
	await create_timer(0.3).timeout
	check("Go on", await _press("Go on"))
	await create_timer(0.5).timeout
	check("the master", game._fight.battle != null and game._tale_fight == "master")
	await picture("master")
	await _end_fight("party")
	check("the land is free", t.step == Story.FREE and t.hunt_at < 0)
	await picture("free")
	game._scroll.close()
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("and the town is a town again", game._service.visible)
	print("%d WRONG" % bad if bad else "all well")
	quit(int(bad > 0))
