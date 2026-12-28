extends "res://tests/walk.gd"
## Small animals on the screen: a tap goes and strikes at them, F strikes at what is near, and they are gone after that also when the game is left and
## begun again. Pictures of them by day and by night, and what they cost: godot --path godot -s tests/small_walk.gd -- OUTPUT_DIRECTORY


## Half of the frames take no longer than this, in milliseconds.
func _pace(seconds: float) -> float:
	var frames := []
	var last := Time.get_ticks_usec()
	var end := last + int(seconds * 1e6)
	while last < end:
		await process_frame
		frames.append((Time.get_ticks_usec() - last) / 1000.0)
		last = Time.get_ticks_usec()
	frames.sort()
	return frames[frames.size() / 2]


## Puts one of each kind around the party, for the picture.
func _show_all(kinds: Array, r: float) -> void:
	game._small.groups.clear()
	var n := 0
	for k: Dictionary in kinds:
		var g := SmallLife.Group.new()
		g.kind = k
		g.key = "show %d %d" % [n, game._small._time]
		g.many = int(k.group[1])
		var a := TAU * n / kinds.size()
		g.at = game._on_map(game.land.party + Vector2i(roundi(cos(a) * r * 1.5), roundi(sin(a) * r * 0.85)))
		game._small.groups[game._on_map(game.land.party) / SmallLife.PATCH + Vector2i(3 if n / 7 else -3, n % 7 - 3)] = g      # patches the game holds on to, but does not fill
		n += 1


func _nearest() -> SmallLife.Group:
	for _k in range(60):
		await process_frame
	return game._small.near(game.land.party, 12)


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	var start := land.party
	var xp: Array = game.party.members.map(func(m: Hero) -> int: return m.xp)
	var struck := 0
	game._grace = 1 << 30                                    # no fights meanwhile
	for k in range(40):                                      # from place to place, until two taps have found somebody
		if struck == 2:
			break
		land.party = start + Vector2i(24 * (k % 7 - 3), 24 * (k / 7 - 3))
		if land.column(land.party)[0].wet[land.column(land.party)[1]] or game._stands(land.party):
			continue
		var g: SmallLife.Group = await _nearest()
		if g == null or game._being_near(land.party + game._small.gap(land.party, g)):
			continue
		while not land.ready_here() or land.shown != Vector2(land.party):
			await process_frame
		var at: Vector2i = land.party + game._small.gap(land.party, g)
		if game._deed(at) != "attack":
			continue
		await create_timer(0.6).timeout
		await picture("s_before_%d" % struck)
		var was: int = game.minutes
		await touch(root.get_visible_rect().size / 2 + Vector2(at - land.party) * land.zoom, 0.1)
		for _t in range(400):
			if g.struck() or game._goal == null:
				break
			await process_frame
		if not g.struck():                                   # something barred the way
			print("      ", game._log[-1])
			continue
		await create_timer(0.25).timeout
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out.path_join("s_struck_%d.png" % struck))
		struck += 1
		print("      ", game._log[-1])
		check("a tap goes there and strikes, without a fight (%s)" % g.kind.key, game._fight.battle == null and game.minutes > was and g.key in game._small.gone and not game._small.groups.values().has(g))
		await create_timer(1.8).timeout
		check("and they are gone from the land", land.small._troops.keys().all(func(o: SmallLife.Group) -> bool: return o != g))
	check("two taps found somebody", struck == 2)
	check("nobody got experience for it", game.party.members.map(func(m: Hero) -> int: return m.xp) == xp)
	var kinds: Array = Tables.of("small")
	_show_all([kinds[0]], 0.7)
	await create_timer(0.7).timeout
	await press(KEY_F)
	check("F strikes at what is near: %s" % game._log[-1], " strikes at " in game._log[-1])
	_show_all([kinds[4]], 3)
	await create_timer(0.5).timeout
	var one: SmallLife.Group = game._small.near(land.party, 9)
	game._menu(root.get_visible_rect().size / 2 + Vector2(game._small.gap(land.party, one)) * land.zoom)
	await picture("s_menu")
	await press(KEY_ESCAPE)
	var gone: Array = game._small.gone.keys()
	game._save()
	await _once_more()
	land = game.land
	check("the game remembers where they are gone", gone.filter(func(k: String) -> bool: return not k.begins_with("show")).all(func(k: String) -> bool: return k in game._small.gone))
	land.party = start
	await create_timer(1.0).timeout
	game.set_process(false)                                  # nobody else moves, for the pictures and for the time
	game._small.groups.clear()
	await create_timer(1.5).timeout
	var bare := await _pace(2.5)
	_show_all(kinds.filter(func(k: Dictionary) -> bool: return k.when != "night"), 6)
	await create_timer(1.5).timeout
	var full := await _pace(2.5)
	print("      half of the frames within %.1f ms without them and %.1f ms with %d groups in view" % [bare, full, land.small._troops.size()])
	await picture("s_day")
	land.night = 0.66
	land.glow = 9.0
	land.clear = 9.0
	_show_all(kinds.filter(func(k: Dictionary) -> bool: return k.when != "day"), 5)
	await create_timer(1.5).timeout
	await picture("s_night")
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)
