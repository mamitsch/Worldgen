extends "res://tests/walk.gd"
## Walks through the places of the game and looks whether the right music plays: godot --path godot -s tests/sound_walk.gd
## Like the other walks it throws away the saved journey, so give it a HOME of its own.


func wait(seconds: float) -> void:
	await create_timer(seconds).timeout


func _play() -> void:
	var s := Sounds.me()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	while not game._creation.visible:
		await process_frame
	await wait(1.5)
	check("music while the heroes are made: " + s.piece, s.piece == "beginning" and s.struck > 5)
	game._creation.fill()
	game._creation._set_out()
	while game._busy:
		await process_frame
	await wait(3)
	var site: Records.Site = game.world.layout.site_in(game._tile())
	var here := s.piece
	check("the town has its tune: " + here, here.begins_with("town %d " % site.id))
	var struck := s.struck
	await wait(3)
	check("it goes on", s.struck > struck + 3)
	var other := Composer.town([game.world.seed_value, site.id + 1], "human", 2)
	var again := Composer.town([game.world.seed_value, site.id], Composer.style_of(site.race, Towns.people_of(site.race)), 2)
	check("another town has another", str(other.notes.slice(0, 40)) != str(again.notes.slice(0, 40)))
	check("something of nature is there", s._loops.values().any(func(l: Array) -> bool: return l[1] > 0 and l[0].playing))
	var steps := s.heard
	for k in range(8):
		game._step([Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(0, -1)][k % 4], true)
	await wait(0.3)
	check("steps are heard", s.heard > steps)

	Sounds.muted["Music"] = true
	Sounds.level()
	await wait(2.5)
	check("a test cannot be heard", AudioServer.is_bus_mute(0))
	check("no music when it is muted, but sounds", s.piece == "" and not Sounds.silent("Effects") and AudioServer.is_bus_mute(AudioServer.get_bus_index("Music")) and not AudioServer.is_bus_mute(AudioServer.get_bus_index("Effects")))
	Sounds.muted["Music"] = false
	Sounds.level()
	await wait(1)
	check("the same tune comes back: " + s.piece, s.piece == here)
	check("where it was left", s._at > 2)
	game._sounds.page()
	await wait(0.2)
	check("a page for the volumes", game._scroll.visible)
	game._scroll.close()
	game._keep_settings()
	var kept: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("user://settings.json"))
	check("volumes are kept", kept.sound.volumes.Music == Sounds.volumes.Music)

	var foes: Array = game._life.beings.slice(0, 1) if game._life.beings else []
	if foes:
		var before := s.heard
		game._begin_fight(foes, "An encounter!")
		await wait(1.2)
		check("a fight has its music: " + s.piece, s.piece.begins_with("fight 0"))
		check("and voices", s.heard > before)
		before = s.heard
		for _k in range(40):
			if game._fight.battle.state() != Battle.ONGOING:
				break
			game._fight._do(game._fight.battle.repeat)
			await wait(0.25)
		await wait(1.5)
		check("blows are heard: %d" % (s.heard - before), s.heard > before + 3)
		check("it ends with the fight: '%s'" % s.piece, s.piece == "" or game._fight.battle.state() == Battle.ONGOING)
		if game._fight.battle.state() == Battle.LOST:
			print("the party fell")
			return _end()
		game._fight.left.emit()
	for h: Hero in game.party.members:
		h.level = 30
	var deep: Array = game.world.sites.filter(func(o: Records.Site) -> bool: return Dungeons.has(o))
	if deep:
		game._under(deep[0])
		await wait(1)
		check("a dungeon has its own: " + s.piece, s.piece == "dungeon %d" % deep[0].id)
		var before := s.heard
		for k in range(12):
			if game._delve and game._fight.battle == null:
				game._below_notes(game._delve.move([Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(0, -1)][(k / 3) % 4]))
			await wait(0.05)
		await wait(0.3)
		check("steps below: %d" % (s.heard - before), s.heard > before)
	_end()


func _end() -> void:
	print("all well" if bad == 0 else "%d faults" % bad)
	quit(1 if bad else 0)
