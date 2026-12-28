extends "res://tests/walk.gd"
## Crosses a creek and a river by the keys: godot --path godot -s tests/water_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	var w: World = game.world
	var b := w.brooks
	check("the party begins on dry land", not land.column(land.party)[0].wet[land.column(land.party)[1]])

	var home := land.party

	# --- something to eat that grows in the water ---
	var food := func(g: Ground, i: int) -> bool:
		var p: Variant = g.plants.get(Vector2i(i % Ground.S, i / Ground.S))
		return g.wet[i] == 1 and p != null and p.kind == "water" and p.food
	var cress := Vector2i(-1, -1)
	for i in range(b.to.size()):
		if cress.x < 0 and b.runs(i) and b._gap(land.party, b.spot[i]).length() < 1500:
			cress = _find(Vector2i(b.spot[i]), food)
	check("something to eat grows in a creek or pond at %s" % cress, cress.x >= 0)
	var shore := cress
	for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, -1), Vector2i(2, 0), Vector2i(-2, 0), Vector2i(0, 2), Vector2i(0, -2)]:
		await _stand(cress + d)
		if game._open(cress + d):
			shore = cress + d
			break
	check("one can stand beside it", shore != cress)
	var plant: Dictionary = land.plant_at(cress)
	check("it is named: %s, %s" % [game._short_name(cress, null), game._tell_ground(cress, true)[1]], "It can be eaten" in game._tell_ground(cress, true)[1])
	await picture("cress")                                  # by now the party has seen where it is
	check("a tap gathers it: %s" % game._deed(cress), game._deed(cress) == "gather")
	game._go_gather(cress)
	for k in range(200):
		if land.plant_at(cress) == null:
			break
		await process_frame
	check("the %s is gathered: %s" % [plant.key, game._log[-1]], land.plant_at(cress) == null)

	await _stand(home)

	# --- a ford, and the deep river beside it ---
	var best := INF
	var ford := Vector2i.ZERO
	for t: int in w.segments:
		for s: PackedFloat64Array in w.segments[t]:
			var k := Brooks.ford_at(w, s)
			var p := Vector2i(Vector2(lerpf(s[0], s[2], k), lerpf(s[1], s[3], k)) * World.TILE)
			var off := b._gap(land.party, p).length()
			if off < best and w.f.temperature[t] > 2:
				best = off
				ford = p + Vector2i(b.to_ford(p))
	var middle := _find(ford, func(g: Ground, i: int) -> bool: return g.water[i] == Ground.RIVER and g.shallow[i] == 1)
	check("there is a ford at %s" % middle, middle.x >= 0)
	await _stand(middle)
	check("nobody is stopped in a ford", game._open(land.party) and game._tell_ground(land.party, true)[0].begins_with("A ford"))
	await picture("ford")
	check("the party wades out of the ford", await _wade())
	var deep := _find(ford, func(g: Ground, i: int) -> bool: return g.water[i] == Ground.RIVER and g.bars(i))
	check("beside it the river is deep", deep.x >= 0 and not game._open(deep))
	for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		for k in range(1, 40):
			if game._open(deep + d * k):
				land.party = deep + d * k
				game._step(-d)
				check("it stops the party, and a ford is named: %s" % game._log[-1], land.party == deep + d * k and "nearest ford" in game._log[-1])
				await _wait_and_picture("deep")
				print("all well" if bad == 0 else "WRONG: %d" % bad)
				quit(bad)
				return
	check("the deep river has a bank", false)
	quit(bad)


func _wait_and_picture(name: String) -> void:
	while not game.land.ready_here():
		await process_frame
	await picture(name)


func _stand(at: Vector2i) -> void:
	game.land.party = at
	await process_frame
	while not game.land.ready_here():
		await process_frame


func _find(from: Vector2i, what: Callable) -> Vector2i:
	for r in range(0, 60):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1):
				if maxi(absi(x), absi(y)) == r:
					var col: Array = game.land.column(from + Vector2i(x, y))
					if col and what.call(col[0], col[1]):
						return from + Vector2i(x, y)
	return Vector2i(-1, -1)


## By the keys to dry land on both sides of a ford.
func _wade() -> bool:
	var land: LandView = game.land
	var from := land.party
	var dry := 0
	for way: Array in [[KEY_UP, KEY_DOWN], [KEY_LEFT, KEY_RIGHT]]:
		dry = 0
		for key: Key in way:
			land.party = from
			for k in range(30):
				await press(key)
				await create_timer(0.2).timeout
				var col := land.column(land.party)
				if not col[0].wet[col[1]]:
					dry += 1
					break
		if dry == 2:
			return true
	return false
