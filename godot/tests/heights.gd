extends "res://tests/walk.gd"
## The land in terraces: pictures of hills, mountains, jungle and towns on slopes, and whether a tap finds the column it is drawn on.
## godot --path godot -s tests/heights.gd -- OUTPUT_DIRECTORY

func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	await press(KEY_ENTER)
	await press(KEY_ENTER)
	await calm()
	var w: World = game.world
	var shots := 0
	var seen := {}
	for t in range(0, w.w * w.h, 7):
		var b: int = w.f.biome[t]
		if b not in [Biomes.MOUNTAIN, Biomes.HILLS, Biomes.JUNGLE] or seen.get(b, 0) >= 2:
			continue
		var at := Vector2i(t % w.w, t / w.w) * World.TILE + Vector2i(300, 300)
		var g: Ground = game.land.ground(LandView.chunk_of(at))
		var lo := 1 << 30
		var hi := -(1 << 30)
		for v in g.surface:
			lo = mini(lo, v); hi = maxi(hi, v)
		if hi - lo < 3:
			continue
		seen[b] = seen.get(b, 0) + 1
		game.land.enter(w, at)
		if game._atlas:
			game._atlas.uncover(Rect2i(at - Vector2i(90, 90), Vector2i(180, 180)))
		game._arrive()
		game.land.zoom = 20
		game._log.clear()
		game._say("")
		while not game.land.ready_here():
			await process_frame
		await create_timer(4.0).timeout
		await picture("hill_%d_%d" % [b, seen[b]])
		print("picture ", b, " range ", hi - lo, " at ", at)
		var c: Vector2i = game.land.party + Vector2i(5, -3)
		var back: Vector2i = game.land.column_at(Vector2(640, 400) + game.land.on_screen(Vector2(c)))
		check("a tap finds the column it is drawn on: %s %s" % [c, back], back == c)
	for s: Records.Site in w.sites:
		if s.lives() and s.rank in ["town", "city"] and not Halls.has(w, s) and shots < 2:
			var yard: Array = w.layout.of(s).filter(func(st: Layout.Structure) -> bool: return st.kind == Layout.YARD)
			if yard.is_empty():
				continue
			var at: Vector2i = yard[0].box.position + Vector2i(yard[0].box.size.x / 2, yard[0].box.size.y + 4)
			var g: Ground = game.land.ground(LandView.chunk_of(at))
			var lo := 1 << 30
			var hi := -(1 << 30)
			for v in g.surface:
				lo = mini(lo, v); hi = maxi(hi, v)
			if hi - lo < 2:
				continue
			shots += 1
			game.land.enter(w, at)
			if game._atlas:
				game._atlas.uncover(Rect2i(at - Vector2i(90, 90), Vector2i(180, 180)))
			game._arrive()
			game.land.zoom = 14
			game._log.clear()
			game._say("")
			while not game.land.ready_here():
				await process_frame
			await create_timer(4.0).timeout
			await picture("hilltown_%d" % shots)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
