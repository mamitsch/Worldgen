extends "res://tests/walk.gd"
## The land through the eyes of the party, by its own keys, with pictures: godot --path godot -s tests/eye_walk.gd -- OUTPUT_DIRECTORY
## It needs a window, since pictures are drawn.


func _settled() -> void:
	game.land.hurry = true
	while not game.land.ready_here():
		await process_frame
	game.land.hurry = false
	await create_timer(2.5).timeout


func _go(to: Vector2i, facing: int) -> void:
	game.land.enter(game.world, to, 0)
	if game._atlas:
		game._atlas.uncover(Rect2i(to - Vector2i(70, 70), Vector2i(140, 140)))
	game._arrive()
	game._eye.look(EyeView.FACES[facing])
	game._log.clear()
	game._say("")
	await _settled()


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._scroll.close()
	var eye: EyeView = game._eye
	eye.on = false                                           # whatever the last player chose
	await process_frame
	await process_frame
	check("the land is seen from above at first", not eye.visible)
	await _settled()
	await picture("e0_above")
	await press(KEY_U)
	await create_timer(3.0).timeout
	check("U shows it through the eyes of the party", eye.visible and eye.on)
	check("the land around it stands (%d chunks, %.1f ms the last)" % [eye._chunks.size(), eye.took], eye._chunks.size() >= 4)
	await picture("e1_eyes")
	var from: Vector2i = game.land.party
	var was := eye.facing
	await press(KEY_RIGHT)
	await create_timer(0.6).timeout
	check("right turns and does not walk", eye.facing == (was + 1) % 4 and game.land.party == from)
	await picture("e2_turned")
	for turn in range(4):                                    # the first way that is free
		from = game.land.party
		await press(KEY_UP)
		await create_timer(0.6).timeout
		if game.land.party != from:
			break
		await press(KEY_RIGHT)
		await create_timer(0.5).timeout
	check("up walks ahead, the way the party looks", game.land.party == from + EyeView.FACES[eye.facing])
	check("and it looks on that way", game._heading == EyeView.FACES[eye.facing])
	from = game.land.party
	await press(KEY_DOWN)
	await create_timer(0.6).timeout
	check("down steps back without turning", game.land.party == from - EyeView.FACES[eye.facing] and game._heading == EyeView.FACES[eye.facing])
	var began := Time.get_ticks_usec()
	var frames := 0
	while Time.get_ticks_usec() - began < 3000000:
		if frames % 12 == 0:
			game._step(EyeView.FACES[eye.facing], true)
		await process_frame
		frames += 1
	print("      %.1f ms a frame while walking, %d pictures stand in the land" % [3000.0 / frames, eye._things.mesh.get_faces().size() / 6 if eye._things.mesh else 0])
	await picture("e3_walked")
	# --- places of every kind ---
	var spots := {}
	for kind: Vector2i in _places():
		spots["land %d" % spots.size()] = game._dry_ground(kind)
	for s: Records.Site in game.world.sites:
		if s.stands() and not Halls.has(game.world, s) and not spots.has(s.kind):
			spots[s.kind] = game._street(Vector2i(s.x, s.y))
	var most := 0
	for name: String in spots:
		for facing: int in [0, 1]:
			await _go(spots[name], facing)
			most = maxi(most, eye.clumped)
			await picture("p_%s_%s" % [name.replace(" ", "_"), EyeView.NAMES[facing]])
	var broad: Array = Strokes.clumps(Strokes.recipe("ink/plant/tree_broad/0"))
	check("a broadleaf tree is a trunk and four clumps of leaves", broad.size() == 5 and broad[0][1].size() == 3)
	check("plants near the party stand in clumps, each at its own depth (%d at most)" % most, most > 0)
	# --- night ---
	game.minutes += (23 * 60 - game.minutes % 1440 + 1440) % 1440
	game._see()
	await create_timer(1.5).timeout
	await picture("n_night")
	game.minutes += 12 * 60
	game._see()
	# --- a cave ---
	var caves: Caves = game.world.caves()
	var found := caves.around(game.land.party, 3000)
	if found:
		var m: Vector2i = Records.smallest(found, func(p: Vector2i) -> int: return (p - game.land.party).length_squared())
		await _go(m + Vector2i(-4, 0), 1)
		await picture("c0_mouth")
		game.land.party = m
		game._arrive()
		await game._use_mouth(m)
		await create_timer(3.0).timeout
		await calm()
		check("the party is in the cave, and still sees through its eyes", game.land.depth == 1 and eye.visible)
		for facing: int in [0, 1, 2, 3]:
			eye.look(EyeView.FACES[facing])
			await create_timer(2.0).timeout
			await picture("c1_cave_%s" % EyeView.NAMES[facing])
	await press(KEY_U)
	await create_timer(1.0).timeout
	check("U leads back", not eye.visible)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
