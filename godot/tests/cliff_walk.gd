extends "res://tests/walk.gd"
## Climbs up and down cliffs, falls, jumps and walks around them: godot --path godot -s tests/cliff_walk.gd -- OUTPUT_DIRECTORY [SEED]


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await process_frame
	game._begin(int(OS.get_cmdline_user_args()[1]) if OS.get_cmdline_user_args().size() > 1 else 7, 33, {})
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	game._eye.on = false                                     # an earlier run may have left it on
	var spots := _cliffs()                                   # [height, foot, top], the highest first
	check("there are cliffs in the mountains: %d" % spots.size(), spots.size() > 0)
	var tall: Array = spots[0]

	# --- by the keys: once warns, twice asks ---
	await _stand(tall[1])
	await picture("foot")
	check("a cliff parts foot and top: %d levels" % tall[0], game._cliff(tall[1], tall[2]) == tall[0] and game._cliff(tall[2], tall[1]) == -tall[0])
	var d: Vector2i = tall[2] - tall[1]
	game._log.clear()
	game._taps.append(_key(d))
	await _until(func() -> bool: return not game._log.is_empty())
	check("the cliff stops the party and says so: %s" % [game._log], land.party == tall[1] and "A cliff rises here" in "".join(game._log) and not game._scroll.visible)
	await create_timer(0.5).timeout                          # a key that is held down does not ask
	game._taps.append(_key(d))
	await _until(func() -> bool: return game._scroll.visible)
	check("once more, and it asks", game._scroll.visible and land.party == tall[1])
	await picture("ask")
	game._scroll.close()
	_heal()
	var before: Array = _hits()
	game._climb(tall[2], "climb", [null, Callable(), 0, false])
	await create_timer(0.8).timeout
	check("the party is on top: %s" % [game._log.slice(-4)], land.party == tall[2])
	await picture("top")
	_heal()
	before = _hits()
	game._climb(tall[1], "jump", [null, Callable(), 0, false])
	var after: Array = _hits()
	check("a jump hurts everybody: %s, then %s" % [before, after], land.party == tall[1] and range(before.size()).all(func(k: int) -> bool: return after[k] < before[k]))
	check("but kills nobody who is well", after.all(func(n: int) -> bool: return n > 0))
	await create_timer(0.5).timeout
	if game._fight.battle:
		game._fight.close()

	# --- odds ---
	var h: Hero = game.party.members[0]
	var bare := Climb.chance(h, 6, false)
	h.inventory.append(Rules.item(Climb.ROPE))
	check("a rope helps: %d%%, then %d%%" % [bare, Climb.chance(h, 6, Climb.rope(game.party))], Climb.rope(game.party) and Climb.chance(h, 6, true) > bare)
	check("the general store sells it", Shop.is_staple(Rules.item(Climb.ROPE)) and Shop.kind_of(Rules.item(Climb.ROPE)) == "general")
	print("      odds for %d levels with a rope: %s" % [tall[0], game.party.members.map(func(m: Hero) -> String: return "%s %d%%" % [m.name, Climb.chance(m, tall[0], true)])])

	# --- a tap beyond a cliff leads around it, or to its foot, where it asks ---
	LandView.step_time = 0.02
	RenderingServer.render_loop_enabled = false              # nobody looks at these walks
	var around := 0
	var asked := 0
	var tried := []                                          # one of each piece of land, as they come
	var pieces := {}
	spots.sort_custom(func(a: Array, b: Array) -> bool: return hash(a[1]) < hash(b[1]))
	for s: Array in spots:
		if tried.size() < 8 and not pieces.has(s[1] / 48):
			pieces[s[1] / 48] = true
			tried.append(s)
	for s: Array in tried:
		_heal()
		await _stand(s[1])
		game._walk_to(s[2])
		var began := Time.get_ticks_msec()
		var steps := 0
		var last: Vector2i = s[1]
		var longest := 0
		var tick := Time.get_ticks_msec()
		while Time.get_ticks_msec() - began < 40000 and land.party != s[2] and not game._scroll.visible and game._goal != null and game._fight.battle == null:
			await process_frame
			longest = maxi(longest, Time.get_ticks_msec() - tick)
			tick = Time.get_ticks_msec()
			game._life.beings.clear()
			game._life.spots.clear()
			if land.party != last:
				steps += 1
				last = land.party
		var how := "around it" if land.party == s[2] else "asks" if game._scroll.visible else "STUCK"
		print("      from %s to %s, %d levels: %d steps, %s, %.1f s, longest frame %d ms" % [s[1], s[2], s[0], steps, how, (Time.get_ticks_msec() - began) / 1000.0, longest])
		around += int(land.party == s[2])
		asked += int(game._scroll.visible)
		game._scroll.close()
		game._still()
	check("%d of %d cliffs are walked around, at %d the party asks whether to climb" % [around, tried.size(), asked], around > 0 and around + asked == tried.size())

	# --- through the eyes of the party ---
	RenderingServer.render_loop_enabled = true
	await _stand(tall[1])
	var away: Vector2i = tall[1]                             # some steps back from the foot, to see the whole face
	for k in range(6):
		if game._open(away - d) and not game._cliff(away, away - d):
			away -= d
	await _stand(away)
	game._heading = d
	game._toggle_eye()
	await create_timer(3.0).timeout
	await picture("eyes")
	await _stand(tall[1])
	await create_timer(1.5).timeout
	await picture("eyes_near")
	await _stand(tall[2])
	await create_timer(1.5).timeout
	game._eye.turn(2)
	await create_timer(1.0).timeout
	await picture("eyes_down")
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)


## Waits for something to happen, some seconds at most.
func _until(what: Callable) -> void:
	var began := Time.get_ticks_msec()
	while not what.call() and Time.get_ticks_msec() - began < 6000:
		await process_frame
	await process_frame


## The step of a key that leads one column on.
func _key(d: Vector2i) -> Vector2i:
	for y in range(-1, 2):
		for x in range(-1, 2):
			if (x or y) and game.land.way_of(Vector2(x, y)) == d:
				return Vector2i(x, y)
	return Vector2i.ZERO


func _hits() -> Array:
	return game.party.members.map(func(m: Hero) -> int: return m.hp)


func _heal() -> void:
	for m: Hero in game.party.members:
		m.conditions.clear()
		m.hp = m.max_hp


func _stand(at: Vector2i) -> void:
	game.land.enter(game.world, at)
	if game._atlas:
		game._atlas.uncover(Rect2i(at - Vector2i(90, 90), Vector2i(180, 180)))
	game._life.beings.clear()
	game._life.spots.clear()
	game._arrive()
	await process_frame
	while not game.land.ready_here():
		await process_frame


func _cliffs() -> Array:
	var w: World = game.world
	var out := []
	var looked := 0
	for t in range(0, w.w * w.h):
		if w.f.ocean[t] or (w.f.biome[t] != Biomes.MOUNTAIN and w.f.slope[t] < 1100) or t % 3:
			continue
		looked += 1
		if looked > 6:
			break
		for c: Vector2i in [Vector2i(5, 5), Vector2i(11, 6)]:
			var chunk := Vector2i(t % w.w, t / w.w) * 16 + c
			var g: Ground = game.land.ground(chunk)
			for y in range(3, 45, 2):
				for x in range(3, 45, 2):
					var at := chunk * 48 + Vector2i(x, y)
					for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
						var h: int = Ground.cliff(g, y * 48 + x, g, (y + d.y) * 48 + x + d.x)
						if h > 0 and game._open(at) and game._open(at + d):
							out.append([h, at, at + d])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	return out
