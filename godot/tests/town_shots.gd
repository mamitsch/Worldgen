extends "res://tests/walk.gd"
## Pictures of towns of every people in a real world: godot --path godot -s tests/town_shots.gd -- OUTPUT_DIRECTORY SEED SIDE [zoom] [what ...]
## What: a people, a people and a rank ("human/village"), "gate", "mountain", "halls", "stone". "eyes=1" before them
## shows what follows through the eyes of the party, looking east (0 north, 2 south, 3 west), "fight=1" the land behind a fight there. It needs a window, and tells how long the frames take.


func _play() -> void:
	var args := OS.get_cmdline_user_args()
	var zoom := int(args[3]) if args.size() > 3 else 28
	RenderingServer.render_loop_enabled = false              # nothing is drawn but the last frames before each picture
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	while not game._front.visible and not game._creation.visible:
		await process_frame
	game._begin(int(args[1]), int(args[2]), {})
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var mode := ""
	var way := Vector2i.ZERO
	for what: String in args.slice(4):
		if "=" in what:
			mode = what.get_slice("=", 0)
			way = EyeView.FACES[int(what)]
			continue
		var spot := _find(what)
		if spot.is_empty():
			print("no ", what)
			continue
		game.land.enter(game.world, spot[0], int(spot[1]))
		if game._atlas:
			game._atlas.uncover(Rect2i(spot[0] - Vector2i(70, 70), Vector2i(140, 140)))
		game._arrive()
		game.land.zoom = zoom
		game.land.clear = 200.0
		game._log.clear()
		game._say("")
		if mode == "eyes":
			game._eye.on = true
			game._eye.look(way)
		await create_timer(4.0 if mode else 1.6).timeout
		RenderingServer.render_loop_enabled = true
		for k in range(30):
			await process_frame
		if mode == "fight":
			game._heading = way
			var foes := [Battle.Shape.new({"key": "wolf", "level": 3, "aspect": ""})]
			game._fight.begin(Battle.new(game.party, foes, 4), game._scenery(), "", "They come.")
			for k in range(60):
				await process_frame
		var from := Time.get_ticks_usec()
		for k in range(10):
			await process_frame
		print("%-16s %5.1f ms a frame, slowest house %5.1f ms" % [what, (Time.get_ticks_usec() - from) / 10000.0, game.land.slowest])
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(out.path_join("%s-%s.png" % [mode if mode else "town", what.replace("/", "-")]))
		if mode == "fight":
			game._fight.close()
		RenderingServer.render_loop_enabled = false
	quit()


func _find(what: String) -> Array:
	var w: World = game.world
	for s: Records.Site in w.sites:
		if not s.stands():
			continue
		var built: Array = w.layout.of(s)
		if what == "gate":
			for st: Layout.Structure in built:
				if st.kind == Layout.GATE and st.box.size.x == 2:
					return [st.box.position + Vector2i(0, 3), false]
		elif what == "mountain":
			if Halls.has(w, s):
				return [Halls.gate_of(s) + Vector2i(0, 5), false]
		elif what == "stone":
			var o: Waystones.Stone = game._stones.of(s) if s.rank == "city" else null
			if o:
				return [o.at + Vector2i(2, 2), false]
		elif what == "halls":
			if Halls.has(w, s) and s.rank == "city":
				return [built.filter(func(st: Layout.Structure) -> bool: return st.kind == Layout.BUILDING and st.role == "inn")[0].door, true]
		elif s.race == what.get_slice("/", 0) and not Halls.has(w, s) and (not "/" in what or s.rank == what.get_slice("/", 1)):
			var houses := built.filter(func(st: Layout.Structure) -> bool: return st.kind == Layout.BUILDING and st.level == 0)
			if houses.size() < 4:
				continue
			var c := Vector2i.ZERO
			for st: Layout.Structure in houses:
				c += st.door / houses.size()
			houses.sort_custom(func(a: Layout.Structure, b: Layout.Structure) -> bool: return (a.door - c).length_squared() < (b.door - c).length_squared())
			return [houses[0].door, false]
	return []
