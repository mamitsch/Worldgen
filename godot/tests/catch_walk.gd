extends "res://tests/walk.gd"
## Catching small animals on the screen, by finger and by keyboard, on a desk, a tablet and phones. Pictures of it:
## godot --path godot -s tests/catch_walk.gd -- OUTPUT_DIRECTORY


func _put(key: String, many: int) -> SmallLife.Group:
	var g := SmallLife.Group.new()
	g.kind = Tables.of("small").filter(func(k: Dictionary) -> bool: return k.key == key)[0]
	g.key = "show %d %d" % [many, game._small._time]
	g.many = many
	g.at = game._on_map(game.land.party + Vector2i(1, 0))
	game._small.groups.clear()
	game._small.groups[game._on_map(game.land.party) / SmallLife.PATCH] = g
	return g


## A finger that comes down and goes at once.
func _finger(at: Vector2) -> void:
	for down in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE_BUTTON_LEFT
		e.pressed = down
		e.position = at
		e.global_position = at
		root.push_input(e, true)
		await process_frame


func _spot(v: CatchView, at: Vector2) -> Vector2:
	return v.field.get_global_transform() * (at * v._unit())


## Plays until it is over, by touch or by keys.
func _catch(v: CatchView, touches: bool, name: String) -> void:
	var c := v.game
	var shot := false
	for _t in range(2000):
		if c.over:
			break
		if c.flies:
			var there := c.quarry.filter(func(q: Catching.Quarry) -> bool: return q.caught < 0 and q.at.distance_to(c.net) < c.wide * 0.8).size()
			if there and c.closed == 0:
				if touches:
					await _finger(_spot(v, Vector2(1, 1)))
				else:
					await press(KEY_SPACE)
		else:
			for i in range(c.holes.size()):
				if c.holes[i].who and c.holes[i].out > 0.15 and (shot or _t > 20):
					if not shot:
						shot = true
						await picture(name + "_out")
					if touches:
						await _finger(_spot(v, Catching.hole_at(i)))
					else:
						await press(CatchView.DIGITS[i])
					break
		if not shot and c.flies and c.caught():
			shot = true
			await picture(name + "_net")
		await process_frame
	await create_timer(1.1).timeout


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._grace = 1 << 30
	while not game.land.ready_here():
		await process_frame
	var v: CatchView = game._catch
	var xp: Array = game.party.members.map(func(m: Hero) -> int: return m.xp)

	var g := _put("butterflies", 6)
	await create_timer(1.1).timeout
	await press(KEY_U)
	check("U opens the page of catching", v.visible and v._state_of == CatchView.READY)
	await create_timer(0.5).timeout
	await picture("c_begin")
	var was: int = game.minutes
	await press(KEY_ESCAPE)
	check("Escape before it begins leaves them in peace", not v.visible and g in game._small.groups.values() and game.minutes == was)
	await press(KEY_U)
	await press(KEY_SPACE)
	check("Space begins", v._state_of == CatchView.LIVE)
	var at: Vector2i = game.land.party
	await press(KEY_RIGHT, 0.3)
	check("the party stands still meanwhile", game.land.party == at)
	await _catch(v, false, "c_fly")
	check("some were caught with Space, and it is told: %s" % game._log[-1], v.game.caught() > 0 and " catches " in game._log[-1] and v._words.text == game._log[-1])
	await picture("c_told")
	check("time has passed, and they are gone", game.minutes >= was + 5 and g not in game._small.groups.values())
	await press(KEY_ENTER)
	check("Enter goes on", not v.visible)

	g = _put("mouse", 3)
	await create_timer(1.1).timeout
	game._menu(place_of(game.land.party + Vector2i(1, 0)))
	await create_timer(0.4).timeout
	await picture("c_menu")
	var found: Array = game._scroll._rows.get_children().filter(func(b: Node) -> bool: return b is Button and b.text == "Catch")
	check("the menu has Attack and Catch", found.size() == 1 and game._scroll._rows.get_children().any(func(b: Node) -> bool: return b is Button and b.text == "Attack"))
	await _finger(found[0].get_global_rect().get_center())
	for _t in range(120):
		if v.visible:
			break
		await process_frame
	await create_timer(0.3).timeout
	await _finger(_spot(v, Vector2(5, 3)))
	check("a tap begins", v._state_of == CatchView.LIVE and v.game.tries == v.game.all_tries)
	await _catch(v, true, "c_holes")
	check("mice were caught by tapping: %s" % game._log[-1], v.game.caught() > 0 and " catches " in game._log[-1])
	await _finger(v._row.get_child(0).get_global_rect().get_center())
	check("Go on by tapping", not v.visible)

	_put("beetles", 3)
	await create_timer(0.3).timeout
	await press(KEY_U)
	await press(KEY_SPACE)
	await _catch(v, false, "c_keys")
	check("the numbers of the holes do as well: %s" % game._log[-1], v.game.caught() > 0)
	await press(KEY_ESCAPE)
	_put("sparrows", 7)
	await press(KEY_U)
	await press(KEY_SPACE)
	await press(KEY_ESCAPE)
	check("Escape during the game ends it, and they are gone: %s" % game._log[-1], v._state_of == CatchView.OVER and "catches nothing" in game._log[-1])
	await create_timer(0.5).timeout
	await press(KEY_ESCAPE)
	check("and closes the page", not v.visible)
	check("nobody got experience for it", game.party.members.map(func(m: Hero) -> int: return m.xp) == xp)

	for s: Array in [["tablet", Vector2i(1180, 820)], ["phone", Vector2i(390, 844)], ["phone_low", Vector2i(844, 390)]]:
		root.size = s[1]
		await create_timer(0.5).timeout
		for kind: Array in [["fireflies", 8], ["mouse", 3], ["swallows", 7]]:
			_put(kind[0], kind[1])
			game._begin_catch(game._small.groups.values()[0])
			await press(KEY_SPACE)
			if v.game.flies:
				await create_timer(0.6).timeout
			else:
				while not v.game.holes.any(func(h: Dictionary) -> bool: return h.who and h.out > 0.15):
					await process_frame
			var r := v._sheet.get_global_rect()
			check("%s, %s: the page fits and holes are large enough (%d x %d, field %d x %d)" % [s[0], kind[0], r.size.x, r.size.y, v.field.size.x, v.field.size.y], Rect2(Vector2.ZERO, v.size).encloses(r) and v.field.size.x / 3 >= 88 and v.field.size.y / 3 >= 44)
			await picture("c_%s_%s" % [s[0], kind[0]])
			v.close()
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)
