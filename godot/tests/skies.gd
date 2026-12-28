extends "res://tests/walk.gd"
## Fights in many lands, at many hours and looking every way: godot --path godot -s tests/skies.gd -- OUTPUT_DIRECTORY [ways hours nights lands] [number of the world]
## Saves a sheet of eight ways, one of the hours, one of the nights of a month and one of the kinds of land, and takes the time.


func _show(tile: Vector2i, way: Vector2i, minutes: int, street: bool = false) -> Image:
	if game._tile_at() != tile or street:
		game._go_far(game._street(tile) if street else game._dry_ground(tile), "", 0)
		await create_timer(0.1).timeout
		while not game.land.ready_here() or game._curtain.modulate.a < 1:
			await process_frame
		game._lift()
		for _k in range(12):                                 # the land around it as well
			await process_frame
	game._busy = false
	game._curtain.visible = false
	game.minutes = minutes
	game._heading = way
	var shapes := []
	for k in range(3):
		shapes.append(Battle.Shape.new({"key": "wolf", "level": 3, "aspect": ""}))
	var s: Scenery = game._scenery()
	game._fight.begin(Battle.new(game.party, shapes, 4), s, game._name(game._tile()) + ", " + game._clock(), "They come.")
	for _k in range(3):
		await process_frame
	for _k in range(200):
		if game._fight._vista._awaits.is_empty() and Sheet._missing == 0:
			break
		await process_frame
	game._fight._stage.queue_redraw()
	await process_frame
	await RenderingServer.frame_post_draw
	var whole := root.get_texture().get_image()
	var r: Rect2 = game._fight._stage.get_global_rect()
	looked.append(s.took)
	laid.append(game._fight._vista.took)
	game._fight.close()
	return whole.get_region(Rect2i(r))


var looked := []
var laid := []


func _sheet(name: String, pictures: Array, across: int) -> void:
	var one: Vector2i = pictures[0].get_size()
	var all := Image.create_empty(one.x * across, one.y * ceili(pictures.size() / float(across)), false, pictures[0].get_format())
	for k in range(pictures.size()):
		all.blit_rect(pictures[k], Rect2i(Vector2i.ZERO, one), Vector2i(k % across, k / across) * one)
	all.save_png(out.path_join(name + ".png"))


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	var number := 7
	for a: String in OS.get_cmdline_user_args():
		number = int(a) if a.is_valid_int() else number
	game._begin(number, 33, {})
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	print("      ", game.world.heavens.about())
	const WAYS := [Vector2i(0, -1), Vector2i(1, -1), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 1), Vector2i(-1, 1), Vector2i(-1, 0), Vector2i(-1, -1)]
	var args := Array(OS.get_cmdline_user_args().slice(1)).filter(func(a: String) -> bool: return not a.is_valid_int())
	var wants := func(name: String) -> bool: return args.is_empty() or name in args
	var home: Vector2i = game._start
	for d: Vector2i in WAYS + WAYS.map(func(w: Vector2i) -> Vector2i: return w * 2):
		var i: int = (home.y + d.y) * game.world.w + home.x + d.x
		if game.world.layout.site_in(i) == null and not game.world.f.ocean[i] and game.world.f.lake[i] < 0:
			home += d                                        # in the wild
			break
	var rows := []
	if wants.call("ways"):
		for w: Vector2i in WAYS:
			rows.append(await _show(home, w, 1440 * 2 + 16 * 60))
		_sheet("ways", rows, 2)
	rows = []
	if wants.call("hours"):
		for h: float in [5.5, 6.5, 9, 13, 18.5, 20, 20.75, 23]:
			rows.append(await _show(home, Vector2i(1, 0) if h < 12 else Vector2i(0, 1) if h < 14 else Vector2i(-1, 0), 1440 + int(h * 60)))
		_sheet("hours", rows, 2)
	rows = []
	if wants.call("nights"):
		var lat := Heavens.latitude(home.y, game.world.h)
		var best := []                                       # hours at which one looks at several moons at once, and which way
		for at in range(1440, 1440 * 90, 60):
			if at % 1440 >= 300 and at % 1440 < 1290:
				continue
			var lights: Array[Heavens.Orb] = game.world.heavens.lights(at, lat)
			for w: Vector2i in WAYS:
				var way := rad_to_deg(Vector2(-w.y, w.x).angle())
				var there := lights.filter(func(l: Heavens.Orb) -> bool: return l.height > 18 and l.height < 60 and l.lit() > 0.1 and absf(wrapf(l.towards - way, -180, 180)) < 42)
				if there:
					best.append([-there.size(), there.reduce(func(sum: float, l: Heavens.Orb) -> float: return sum + absf(l.lit() - 0.45), 0.0), at, w])
		best.sort()
		var days := {}
		for b: Array in best:
			if days.size() < 8 and not days.has(b[2] / 4320):
				days[b[2] / 4320] = true
				rows.append(await _show(home, b[3], b[2]))
		_sheet("nights", rows, 2)
	rows = []
	if wants.call("lands"):
		var seen := {}
		for y in range(3, game.world.h - 3):
			for x in range(game.world.w):
				var kind: String = Biomes.KEYS[game.world.f.biome[y * game.world.w + x]]
				if not seen.has(kind) and not kind.begins_with("ocean") and kind != "lake" and (x * 7 + y) % 3 == 0:
					seen[kind] = Vector2i(x, y)
		for kind: String in seen:
			rows.append(await _show(seen[kind], WAYS[rows.size() * 3 % 8], 1440 + (10 + rows.size() % 2 * 12) * 60))
		print("      lands: ", ", ".join(seen.keys()))
		_sheet("lands", rows, 2)
		rows = []
		for w: Vector2i in WAYS.slice(0, 4):
			rows.append(await _show(game._start, w, 1440 + 17 * 60, true))
		var v: Dictionary = game.world.volcanoes[0]          # towards a fire mountain, from the nearest land around it
		for w: Vector2i in WAYS:
			var from := Vector2i(posmod(v.x - w.x * 2, game.world.w), v.y - w.y * 2)
			if from.y > 0 and from.y < game.world.h and not game.world.f.ocean[from.y * game.world.w + from.x]:
				rows.append(await _show(from, w, 1440 + 11 * 60))
				rows.append(await _show(from, w, 1440 * 14 + 23 * 60))
				break
		_sheet("town", rows, 2)
	looked.sort()
	laid.sort()
	print("      looking around took %.0f ms, at most %.0f; laying it out %.0f, at most %.0f" % [looked[looked.size() / 2], looked[-1], laid[laid.size() / 2], laid[-1]])
	quit(1 if bad else 0)
