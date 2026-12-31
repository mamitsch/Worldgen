extends "res://tests/walk.gd"
## The walls of every kind of dungeon and of the caves, as pictures: godot --path godot -s tests/walls.gd -- OUTPUT_DIRECTORY [THEME ... | caves | city]
## It needs a window, since pictures are drawn. Without a graphics chip it is much faster with --fixed-fps 60: only the frames of a picture are drawn then.


## Where the party stands and how it looks for the pictures: down the longest passage, and across a hall.
func _outlooks(d: Delve) -> Array:
	var floor_ := d.floor_()
	var best := {}
	for y in range(1, floor_.size - 1):
		for x in range(1, floor_.size - 1):
			var p := Vector2i(x, y)
			if d.shown(p) != Dungeon.FLOOR:
				continue
			for i in range(4):
				var f := CrawlView.FACES[i]
				var side := CrawlView.FACES[(i + 1) % 4]
				var k := 0
				while k < 7 and d.shown(p + f * k) == Dungeon.FLOOR:
					k += 1
				var tight := d.shown(p + side) == Dungeon.WALL and d.shown(p - side) == Dungeon.WALL
				var at_wall := k == 1 and d.shown(p + f) == Dungeon.WALL
				var doors := range(1, k + 1).filter(func(n: int) -> bool: return d.shown(p + f * n) in [Dungeon.DOOR, Dungeon.LOCKED]).size()
				for row: Array in [["passage", k + 5 * int(tight)], ["hall", (k if not tight and k in [3, 4] else 0) + 3 * doors], ["wall", 5 * int(at_wall) + int(d.shown(p + f + side) == Dungeon.WALL) + int(d.shown(p + f - side) == Dungeon.WALL)]]:
					if row[1] > best.get(row[0], [0])[0]:
						best[row[0]] = [row[1], p, i]
	return best.keys().map(func(n: String) -> Array: return [n, best[n][1], best[n][2]])


## Nothing is drawn between the pictures. Needs --fixed-fps; to be taken out if the game ever gets particles on the graphics chip.
func picture(name: String) -> void:
	await create_timer(1.2).timeout
	RenderingServer.render_loop_enabled = true
	for _k in range(5):
		await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))
	RenderingServer.render_loop_enabled = "--fixed-fps" not in OS.get_cmdline_args()


func _play() -> void:
	RenderingServer.render_loop_enabled = "--fixed-fps" not in OS.get_cmdline_args()
	var only := OS.get_cmdline_user_args().slice(1)
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._eye.on = false                                     # whatever the last player chose
	await process_frame
	await process_frame
	if only.is_empty() or "caves" in only:
		await _in_caves()
	if only.is_empty() or "city" in only:
		await _in_a_city()
	var themes: Array = Dungeon.table().looks.keys().filter(func(t: String) -> bool: return only.is_empty() or t in only)
	if themes:
		await _in_dungeons(themes)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))


func _in_caves() -> void:
	var caves: Caves = game.world.caves()
	var found := caves.around(game.land.party, 3000)
	check("there is a cave", not found.is_empty())
	if found.is_empty():
		return
	var m: Vector2i = Records.smallest(found, func(p: Vector2i) -> int: return (p - game.land.party).length_squared())
	game.land.enter(game.world, m, 0)
	game._arrive()
	await game._use_mouth(m)
	await create_timer(1.5).timeout
	await calm()
	game._say("")
	await picture("cave_above")
	await press(KEY_U)
	var eye: EyeView = game._eye
	for facing in range(4):
		eye.look(EyeView.FACES[facing])
		await picture("cave_%s" % EyeView.NAMES[facing])
	# --- the longest way one can look in the cave ---
	var life: CaveLife = game._caves
	var best := [0, m, 0]
	for y in range(-14, 15):
		for x in range(-14, 15):
			for i in range(4):
				var p := m + Vector2i(x, y)
				var k := 0
				while k < 9 and life.is_open(p + EyeView.FACES[i] * k):
					k += 1
				if k > best[0] and k < 9:
					best = [k, p, i]
	game.land.party = best[1]
	game.land.shown = Vector2(best[1])
	game._arrive()
	eye.look(EyeView.FACES[best[2]])
	await create_timer(0.8).timeout
	await picture("cave_far")
	# --- ore in the rock, wherever this cave has a wall ---
	var face := [m, 0]
	for y in range(-9, 10):
		for x in range(-9, 10):
			for i in range(4):
				var p := m + Vector2i(x, y)
				if life.is_open(p) and range(-1, 2).all(func(k: int) -> bool: return not life.is_open(p + EyeView.FACES[i] + EyeView.FACES[(i + 1) % 4] * k)):
					face = [p, i]
	for k in range(-1, 2):
		var col: Array = game.land.column(face[0] + EyeView.FACES[face[1]] + EyeView.FACES[(face[1] + 1) % 4] * k)
		col[0].top[col[1]] = ["malachite", "hematite", "amethyst"][k + 1]
	eye._forget()
	game.land.party = face[0]
	game.land.shown = Vector2(face[0])
	game._arrive()
	eye.look(EyeView.FACES[face[1]])
	await picture("cave_ore")
	var rock: Array = eye.pick(eye.size * Vector2(0.5, 0.5))
	check("a touch on the rock ahead meets it: %s from %s to %s" % [rock, face[0], face[0] + EyeView.FACES[face[1]]], rock == [face[0] + EyeView.FACES[face[1]], true])
	await press(KEY_U)
	game.land.enter(game.world, m, 0)
	game._arrive()
	await calm()


## A city under the mountains.
func _in_a_city() -> void:
	var home: Vector2i = game.land.party
	await press(KEY_U)
	var eye: EyeView = game._eye
	var deep: Array = game.world.sites.filter(func(s: Records.Site) -> bool: return Halls.has(game.world, s) and s.lives())
	if deep:
		var h: Halls = game.world.layout.halls_of(deep[0])
		game.land.enter(game.world, h.corner + h.middle(), 1)
		game._arrive()
		await create_timer(3.0).timeout
		eye.look(EyeView.FACES[0])
		await picture("city_market")
		check("a touch on the roof meets nothing", eye.pick(eye.size * Vector2(0.5, 0.03)).is_empty())
		check("a touch on the ground meets the ground", eye.pick(eye.size * Vector2(0.5, 0.9)).slice(1) == [false])
		game.land.enter(game.world, h.corner + Vector2i(h.side / 2, 9), 1)
		game._arrive()
		await create_timer(3.0).timeout
		await picture("city_hall")
		eye.look(EyeView.FACES[1])
		await picture("city_hall_aside")
		eye.on = false
		await picture("city_above")
		eye.on = true
	await press(KEY_U)
	game.land.enter(game.world, home, 0)
	game._arrive()
	await calm()


func _in_dungeons(themes: Array) -> void:
	var all: Dungeons = game._book.dungeons
	game._go_below(all.nearest(Vector2i(posmod(game.land.party.x, game.world.voxels()), game.land.party.y)))
	await create_timer(1.5).timeout
	await calm()
	var d: Delve = game._delve
	check("the party is below", d != null)
	for y in range(d.floor_().size):
		for x in range(d.floor_().size):
			d.here().seen[Vector2i(x, y)] = true
	var looks := _outlooks(d)
	for theme: String in themes:
		d.dungeon.theme = theme
		for row: Array in looks:
			d.pos = row[1]
			game._crawl.facing = row[2]
			game._crawl._seen_at = []
			game._crawl.refresh(true)
			var t := Time.get_ticks_usec()
			game._crawl._build()
			print("%s %s: built in %.1f ms" % [theme, row[0], (Time.get_ticks_usec() - t) / 1000.0])
			await picture("%s_%s" % [theme, row[0]])
