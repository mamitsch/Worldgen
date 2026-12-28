extends "res://tests/walk.gd"
## Pictures of the same places from above and in the slanted view: godot --path godot -s tests/slant.gd -- OUTPUT_DIRECTORY [zoom]
## It needs a window, since pictures are drawn. It also takes the time of a frame in both views.


func _play() -> void:
	var zoom := int(OS.get_cmdline_user_args()[1]) if OS.get_cmdline_user_args().size() > 1 else 28
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	await press(KEY_ENTER)
	await press(KEY_ENTER)
	await calm()
	var walled := OS.get_cmdline_user_args().size() > 2      # a world that has towns with walls
	if walled:
		game._make(3, 65, {"choose": true})
		while not game.map.choosing:
			await process_frame
		await press(KEY_RIGHT)
		await press(KEY_RIGHT)
		await press(KEY_ENTER)
		await create_timer(1.0).timeout
		game._scroll.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Begin here")[0].pressed.emit()
		await _own_party()
		await calm()
		game._scroll.close()
	await _shots(zoom, walled)
	await _doors()
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)


## A place near by from which no house hides the party.
func _clear_of_houses(from: Vector2i) -> Vector2i:
	var layout: Layout = game.world.layout
	for r in range(0, 30):
		for d: Vector2i in [Vector2i(0, r), Vector2i(r, 0), Vector2i(-r, 0), Vector2i(0, -r), Vector2i(r, r), Vector2i(-r, r), Vector2i(-r, -r), Vector2i(r, -r)]:
			var free := true
			for k in range(0, 49):
				var st: Layout.Structure = layout.at(from.x + d.x + k % 7, from.y + d.y + k / 7)
				free = free and (st == null or st.kind not in [Layout.BUILDING, Layout.WALL])
			if free:
				return from + d
	return from


func _shots(zoom: int, walled: bool) -> void:
	var spots := {}
	for tile: Vector2i in ([] if walled else _places()):
		var site: Records.Site = game.world.layout.site_in(tile.y * game.world.w + tile.x)
		if site and site.stands():
			spots["field" if site.kind == "farm" else site.kind] = _clear_of_houses(game._street(tile))
	for s: Records.Site in game.world.sites:
		if walled and s.style == "walled" and s.defenses and s.stands() and not spots.has("gate"):
			for st: Layout.Structure in game.world.layout.of(s):
				if st.kind == Layout.GATE and st.box.size.x == 2:
					var inside := 1 if game.world.layout.at(st.box.position.x, st.box.position.y + 1).kind == Layout.YARD else -1
					spots["gate"] = st.box.position + Vector2i(0, -3 * inside)
					spots["walled"] = _clear_of_houses(st.box.position + Vector2i(-10, 22 * inside))
					break
	print("places: ", spots, " in a world of ", game.world.sites.size(), " sites")
	game._log.clear()
	for name: String in spots:
		for slant: bool in [false, true]:
			if game.land.slant != slant:
				game._toggle_slant()
			game.land.enter(game.world, spots[name])
			if game._atlas:                                   # the pictures show the whole place, not what the party has seen of it
				game._atlas.uncover(Rect2i(spots[name] - Vector2i(70, 70), Vector2i(140, 140)))
			game._arrive()
			game.land.zoom = zoom
			game._log.clear()
			game._say("")
			await create_timer(3.0).timeout
			await picture("%s_%s" % [name, "slant" if slant else "above"])
			var from := Time.get_ticks_usec()
			var frames := 0
			var steps := 0
			while Time.get_ticks_usec() - from < 3000000:      # the view walks east and south, through houses too, as fast as it goes
				if frames % 6 == 0:
					game.land.party += Vector2i(1, 0) if steps % 16 < 8 else Vector2i(0, 1)
					steps += 1
				await process_frame
				frames += 1
			print("%-8s %-6s %5.1f ms a frame while walking, %d nodes" % [name, "slant" if slant else "above", 3000.0 / frames, game.land.get_child_count() + game.land._town.get_child_count() + game.land._high.get_child_count()])


## A house bars the way, and its door lets the party in.
func _doors() -> void:
	if game.land.slant:
		game._toggle_slant()
	for s: Records.Site in game.world.sites:
		if not s.stands() or Halls.has(game.world, s):
			continue
		var inns: Array = game.world.layout.of(s).filter(func(st: Layout.Structure) -> bool: return st.role == "inn" and st.kind == Layout.BUILDING and st.face == 0)
		if inns.is_empty():
			continue
		var inn: Layout.Structure = inns[0]
		game.land.enter(game.world, inn.door + Vector2i(0, 1))
		game._arrive()
		await create_timer(1.0).timeout
		var walked: bool = game._step(Vector2i(0, -1))
		if not walked or game.land.party != inn.door:
			print("      ", walked, " ", game.land.party - inn.door, " ", game._log.slice(-2), " busy ", game._busy, " fight ", game._fight.battle != null)
		check("the party walks up to the door", walked and game.land.party == inn.door)
		check("nothing opens before the door is tried", not game._service.visible)
		check("a step into the door stays outside", not game._step(Vector2i(0, -1)) and game.land.party == inn.door)
		check("and the inn opens", game._service.visible and game._service.service == "inn")
		game._service.close()
		game.land.enter(game.world, Vector2i(inn.box.position.x - 1, inn.box.position.y + 1))
		game._arrive()
		check("the side of the house bars the way", not game._step(Vector2i(1, 0)) and "door" in game._log[-1] and not game._service.visible)
		game.land.enter(game.world, inn.box.get_center())
		game._arrive()
		check("nobody stands in a house", not Layout.solid(game._stands(game.land.party)))
		game.land.enter(game.world, inn.door + Vector2i(-6, -inn.box.size.y - 3))
		game._arrive()
		game._toggle_slant()
		await create_timer(2.0).timeout
		var on: Vector2 = Vector2(640, 400) + game.land.on_screen(Vector2(inn.box.get_center()) + Vector2(0, 1)) - Vector2(0, 20)
		check("a tap on the house means the house", game._stands(game._column_at(on)) == inn)
		await touch(on, 0.1)
		for k in range(200):
			if game._service.visible:
				break
			await create_timer(0.1).timeout
		check("a tap on the inn walks around it to the door and goes in", game._service.visible and game.land.party == inn.door)
		game._service.close()
		return
	print("      no inn with a door to the south")
