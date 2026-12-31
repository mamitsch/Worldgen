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
	# --- touching what stands in the land ---
	await _go(spots["land 6"], 0)
	var dots := Vector2(eye._room.size) / eye.size
	var herb: Array = []
	for spot: Array in eye._spots:
		var gap: Vector2i = spot[0] - game.land.party
		if gap.length() > 2.5 and gap.length() < 12 and mini(absi(gap.x), absi(gap.y)) * 3 < maxi(absi(gap.x), absi(gap.y)) and game._reaps(spot[0]) and (herb.is_empty() or gap.length() < (herb[0] - game.land.party).length()):
			herb = spot
	check("a herb grows near the party (%d things can be touched)" % eye._spots.size(), not herb.is_empty())
	if herb:
		var to: Vector2i = herb[0] - game.land.party
		eye.look(Vector2i(signi(to.x), 0) if absi(to.x) > absi(to.y) else Vector2i(0, signi(to.y)))
		await create_timer(1.5).timeout
		var at: Vector2 = eye._camera.unproject_position(herb[1] + Vector3(0, herb[3] * 0.4, 0)) / dots
		var hit: Array = eye.pick(at)
		check("a touch on its picture meets a plant", hit.size() == 2 and hit[1] and game._reaps(hit[0]))
		var had: int = game.party.pack.size() if "pack" in game.party else -1
		for down: bool in [true, false]:
			var e := InputEventMouseButton.new()
			e.button_index = MOUSE_BUTTON_LEFT
			e.pressed = down
			e.position = at
			e.global_position = at
			eye._gui_input(e)
		check("and the party sets out to gather it", game._goal != null and game._work.is_valid() and game._deed_sign == "gather")
		var goal: Variant = game._goal
		await create_timer(6.0).timeout
		await calm()
		check("which it does", game._goal == null and (goal == null or game._plant_at(goal) == null or not game._reaps(goal)))
		print("      ", game._log[-1] if game._log else "")
	var ground: Array = eye.pick(Vector2(eye.size.x * 0.5, eye.size.y * 0.8))
	check("a touch on the ground meets the ground before the party", ground.size() == 2 and not ground[1] and Vector2(ground[0] - game.land.party).dot(Vector2(EyeView.FACES[eye.facing])) > 0)
	check("and a touch on the sky nothing", eye.pick(Vector2(eye.size.x * 0.5, eye.size.y * 0.05)).is_empty() or eye.pick(Vector2(eye.size.x * 0.5, eye.size.y * 0.05))[1])
	# --- a bridge ---
	if game.world.bridges and game.world.bridges.all():
		var b: Bridges.Bridge = game.world.bridges.all()[0]
		await _go(b.middle(), 1 if b.along == 0 else 0)
		check("on a bridge the party stands on its deck, above the water", is_equal_approx(eye._level(game.land.party.x, game.land.party.y), game.land._deck(game.land.party)))
		await picture("b_bridge")
	# --- a cliff ---
	var w: World = game.world
	var cliff: Array = []
	for t in range(0, w.w * w.h, 3):
		if cliff or w.f.ocean[t] or (w.f.biome[t] != Biomes.MOUNTAIN and w.f.slope[t] < 1100):
			continue
		var chunk := Vector2i(t % w.w, t / w.w) * 16 + Vector2i(5, 5)
		var g: Ground = game.land.ground(chunk)
		for y in range(3, 45, 2):
			for x in range(3, 45, 2):
				for k in range(4):
					var d: Vector2i = EyeView.FACES[k]
					if cliff.is_empty() and Ground.cliff(g, y * 48 + x, g, (y + d.y) * 48 + x + d.x) > 1 and game._open(chunk * 48 + Vector2i(x, y)) and game._open(chunk * 48 + Vector2i(x, y) - d * 2):
						cliff = [chunk * 48 + Vector2i(x, y) - d * 2, k, chunk * 48 + Vector2i(x, y) + d]
	if cliff:
		await _go(cliff[0], cliff[1])
		await picture("k_cliff")
		var wall: Array = eye.pick(Vector2(eye.size.x * 0.5, eye.size.y * 0.6))
		check("a touch at a cliff meets its face or the ground before it: %s" % [wall], wall.size() == 2 and Vector2(wall[0] - game.land.party).dot(Vector2(EyeView.FACES[eye.facing])) > 0)
		eye.tapped.emit(cliff[2])
		await create_timer(4.0).timeout
		check("and a touch on its top sends the party on its way, or has it ask: %s" % [game._log.slice(-1)], game.land.party != cliff[0] or game._scroll.visible or game._goal != null)
		game._scroll.close()
		game._still()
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
