extends "res://tests/walk.gd"
## Nights, array stones and journeys by the pages of the game: godot --path godot -s tests/road_walk.gd -- OUTPUT_DIRECTORY


## Dice that always let somebody come.
class Fated extends PyRandom:
	func random() -> float:
		return 0.0


func _settled() -> void:
	game.land.hurry = true
	while not game.land.ready_here():
		await process_frame
	game.land.hurry = false


func _win() -> void:
	for h: Hero in game.party.members:
		h.hp = h.max_hp
	for m: Monster in game._fight.battle.enc.monsters.actors():
		m.conditions = {"dead": [Rules.PERMANENT, 1]}
	game._fight.battle.enc.winner = "party"
	game._settle()
	game._leave_fight()


func _button(text: String) -> Button:
	for b: Button in game._scroll.find_children("*", "Button", true, false):
		if text in b.text or b.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return text in l.text):
			return b
	return null


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	var stones: Waystones = game._stones
	var home: Records.Site = game.world.layout.site_in(game._tile())
	var s := stones.of(home)
	check("the town has a stone: %s" % s.name, s != null)
	print("      party %s, stone %s" % [game.land.party, s.at])
	var from: Vector2i = game.land.party
	game.land.party = game.land.party + stones.gap(s, game._on_map(game.land.party)) + Vector2i(1, 1)
	await _settled()
	game._arrive()
	check("touched", stones.touched.has(s.id) and game._stone == s and game._descend.visible)
	await picture("stone_day")
	await press(KEY_ENTER)
	check("a list without other stones", game._scroll.visible)
	await picture("stone_empty")
	game._scroll.close()
	# another stone
	var o: Waystones.Stone = null
	for y in range(game.world.h):
		for x in range(game.world.w):
			var c := stones.in_tile(Vector2i(x, y)) if stones.has_stone(Vector2i(x, y)) else null
			if c and c != s and c.site != null and (o == null or stones.distance(s, c) < stones.distance(s, o)):
				o = c
	stones.touch(o, game.minutes)
	party.members[0].gold = 0
	for h: Hero in party.members:
		h.gold = 0
	game._open_stone(s)
	await create_timer(0.2).timeout
	_button(o.site.name).pressed.emit()
	await create_timer(0.2).timeout
	check("no gold, no leap", not game._busy and game._stone == s and "stays silent" in game._log[-1])
	party.members[1].gold = 300
	var cost := stones.toll(s, o)
	game._open_stone(s)
	await picture("stone_list")
	_button(o.site.name).pressed.emit()
	await calm()
	check("leapt to %s for %d gold" % [o.name, cost], game._tile_at() == o.tile and Purse.total(party) == 300 - cost and game._stone == o)
	check("land and creatures are there", game.land.ready_here() and game._life == game._outside and not game._curtain.visible)
	await press(KEY_DOWN, 0.6)
	# night
	for t: Array in [["dusk", 20 * 60], ["night", 23 * 60]]:
		game.minutes = 1440 * 3 + t[1]
		game._arrive()
		game._see()
		await picture(t[0] + "_town")
	print("      moonless %s, light %s" % [game._is_moonless(), Light.text(party)])
	var wild: Vector2i = o.at + Vector2i(230, 0)
	game.land.party = wild
	await _settled()
	game._arrive()
	game._see()
	if party.lit:
		game._cave_light()
	await picture("night_dark")
	await press(KEY_0)
	check("a light: %s" % Light.text(party), party.lit)
	await picture("night_light")
	game._pass(1)
	var fuel := party.fuel
	game._pass(30)
	check("it burns down at night: %s to %s" % [fuel, party.fuel], party.fuel < fuel )
	game.minutes = 1440 * 4 + 12 * 60
	game._see()
	fuel = party.fuel
	game._pass(30)
	check("but not by day", party.fuel == fuel)
	# the road
	game._toggle_map()
	var goal := Vector2i(-1, -1)
	for r in range(3, 9):
		for d: Vector2i in Waystones.AROUND:
			var t: Vector2i = game._tile_at() + d * r
			if goal.x < 0 and t.x >= 0 and t.x < game.world.w and t.y > 0 and t.y < game.world.h:
				var j := Journey.plan(game.world, game._tile_at(), t, party.level())
				if j and j.nights(game.minutes) >= 1:
					goal = t
	game._picked(goal)
	check("a way to %s: %s" % [goal, game._plan.words(game.minutes) if game._plan else Journey.why], game._plan != null and game._set_out.visible)
	await picture("plan")
	await press(KEY_T)
	check("asked first", game._scroll.visible)
	await picture("plan_page")
	_button("Set out").pressed.emit()
	await create_timer(0.9).timeout
	await picture("on_the_road")
	var began: int = game.minutes
	var fights := 0
	var t0 := Time.get_ticks_msec()
	while game._journey and Time.get_ticks_msec() - t0 < 60000:
		await process_frame
		if game._fight.battle and not game._busy:
			fights += 1
			await picture("road_fight")
			_win()
			await create_timer(0.2).timeout
			if game._scroll.visible:
				await picture("halt")
				_button("Travel on").pressed.emit()
			for h: Hero in party.members:
				h.hp = h.max_hp
	await calm()
	check("arrived at %s after %d minutes and %d fights" % [game._tile_at(), game.minutes - began, fights], game._tile_at() == goal and game._journey == null)
	check("on dry ground with the land shown", game.land.visible and not game.map.visible and not game.land.column(game.land.party)[0].wet[game.land.column(game.land.party)[1]])
	await picture("arrived")
	# somebody on the road, and a raid by night
	var back := Journey.plan(game.world, game._tile_at(), o.tile, 99)
	back.set_out(game.minutes)
	back.rng = Fated.new()
	game._quiet = 0
	game.minutes = 1440 * 8 + 9 * 60
	game._journey = back
	game._begin_journey(back)
	t0 = Time.get_ticks_msec()
	while not game._fight.battle and Time.get_ticks_msec() - t0 < 15000:
		await process_frame
	check("somebody is on the road", game._fight.battle != null and game._tile_at() == back.tile())
	await picture("road_fight")
	_win()
	await create_timer(0.3).timeout
	check("on or not", game._scroll.visible and _button("Travel on") != null)
	await picture("halt")
	game._scroll.close()
	Engine.time_scale = 12
	var foes := []
	for k in range(60):
		if foes.is_empty():
			game.minutes = 1440 * (10 + k) + 21 * 60
			game._quiet = 0
			back.night_left = 0
			foes = await game._night_on_road(back)
	check("a raid by night, %d foes, %d hours of sleep left" % [foes.size(), back.night_left], foes.size() > 0 and back.night_left > 0)
	if foes:
		var none: Array = await game._night_on_road(back)
		check("nobody comes twice", none.is_empty() and back.night_left == 0)
	Engine.time_scale = 1
	game._journey = null
	game._arrive()
	# a stop on the way, and back again
	game._toggle_map()
	game._picked(o.tile)
	game._begin_journey(game._plan)
	await create_timer(0.5).timeout
	game._set_out.pressed.emit()
	t0 = Time.get_ticks_msec()
	while game._busy and Time.get_ticks_msec() - t0 < 20000:
		await process_frame
	if game._fight.battle:
		_win()
	else:
		check("stopped on the way", game._journey != null and game._tile_at() == game._journey.tile())
		check("the button says Travel there again", game._set_out.text == "Travel there")
	# from save
	game._save()
	var d: Dictionary = game._load()
	check("stones are kept", d.stones.touched.size() == stones.touched.size())
	var worst := 0
	for k in range(200):
		var u := Time.get_ticks_usec()
		game.land.party.x += 1
		game._feel_stones()
		worst = maxi(worst, Time.get_ticks_usec() - u)
	print("      slowest look for stones %d us" % worst)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
