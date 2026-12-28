extends "res://tests/walk.gd"
## Goes into a natural cave by keys and touch and saves pictures: godot --path godot -s tests/cave_walk.gd -- OUTPUT_DIRECTORY


func _settled() -> void:
	game.land.hurry = true
	while not game.land.ready_here():
		await process_frame
	game.land.hurry = false


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	for h: Hero in game.party.members:
		h.rise_to(9)
		h.hp = h.max_hp
	game._heroes_changed()
	var caves: Caves = game.world.caves()
	var here: Vector2i = game.land.party
	var found := caves.around(here, 1200)
	check("there are caves around the start (%d)" % found.size(), found.size() > 0)
	var m: Vector2i = Records.smallest(found, func(p: Vector2i) -> int: return (p - here).length_squared())
	print("      the nearest lies ", m - here)
	game._tell_stairs()
	check("nobody tells of a cave that was never seen", not game._log.slice(-3).any(func(t: String) -> bool: return "mouth of a cave" in t))
	game._atlas.see(m, 6)
	game._tell_stairs()
	check("looking around tells where", game._log.slice(-3).any(func(t: String) -> bool: return "mouth of a cave" in t))
	game.land.party = m + Vector2i(-4, 0)
	await _settled()
	game._arrive()
	await picture("c0_mouth")
	check("a tap on it means down", game._deed(m) == "down")
	game._tap(m)
	await create_timer(4.0).timeout
	await calm()
	check("the party is in the cave", game.land.depth == 1 and game._life == game._caves)
	check("it is dark around its light", game.land.sight > 4)
	await picture("c1_cave")
	game._cave_light()
	await create_timer(1.0).timeout
	await picture("c2_dark")
	game._cave_light()
	await create_timer(1.0).timeout
	for k in range(40):
		game._live(1 << 40)
	print("      ", game._caves.beings.size(), " creatures around")
	var free: Array[Vector2i] = []
	for x in range(-9, 10):
		for y in range(-7, 8):
			var at: Vector2i = game.land.party + Vector2i(x, y)
			if maxi(absi(x), absi(y)) > 2 and game._caves.is_open(at) and not game._caves.spots.has(at):
				free.append(at)
	free.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return (a - game.land.party).length_squared() < (b - game.land.party).length_squared())
	var all: Array = Tables.of("dire").species
	var put: Array[Life.Being] = []
	var wide := maxi(1, free.size() / all.size())
	for k in range(all.size()):
		if k * wide >= free.size():
			break
		var at := free[k * wide]
		game._caves._put(all[k], int(all[k].level), at, "test", k)
		put.append(game._caves.beings[-1])
	await create_timer(0.3).timeout
	await picture("c3_dire")
	game._cave_light()
	await create_timer(1.0).timeout
	await picture("c3_eyes")
	game._cave_light()
	game.land.sight = 30.0
	await create_timer(1.0).timeout
	await picture("c4_all_dire")
	game._see()
	game._tell_being(put[5])
	await picture("c5_inspect")
	await press(KEY_ESCAPE)
	Knowing.teach(game.party.members[1], "dire_wolf", ["animal"], Knowing.STUDIED, 5)
	game._tell_being(put[5])
	await picture("c6_known")
	await press(KEY_ESCAPE)
	var wolf := put[5]
	for b: Life.Being in put:
		if b != wolf:
			game._caves.spots.erase(Vector2i(b.x, b.y))
	game._caves.beings = [wolf] as Array[Life.Being]
	game._grace = 0
	var far := absi(game._gap(wolf).x) + absi(game._gap(wolf).y)
	for k in range(30):
		game._pass(1)
		await create_timer(0.15).timeout
		if game._fight.battle:
			break
	check("the wolf, %d steps away, came for the party" % far, game._fight.battle != null)
	if game._fight.battle:
		await picture("c7_fight")
		check("it is dark in the fight", game._fight.battle.enc.dark)
		await press(KEY_I)
		await picture("c8_fight_inspect")
		for k in range(60):
			if game._fight.battle == null or game._fight.battle.state() != Battle.ONGOING:
				break
			await press(KEY_ESCAPE if game._scroll.visible else KEY_ENTER)
		await picture("c9_after")
		await press(KEY_ENTER)
		await create_timer(1.0).timeout
	check("the fight is over", game._fight.battle == null)
	game._save()
	var saved: Dictionary = game._load()
	check("the cave is saved", int(saved.depth) == 1)
	game._go_mouth(m)
	await create_timer(4.0).timeout
	await calm()
	check("up again", game.land.depth == 0 and game._life == game._outside and game.land.sight == 0)
	await picture("c10_up")
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
