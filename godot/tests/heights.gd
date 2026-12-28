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
	var hidden := false                                      # a stair behind higher ground is covered by it
	for need: int in [2, 1]:
		for t in range(0, w.w * w.h, 3):
			if hidden or w.f.biome[t] not in [Biomes.MOUNTAIN, Biomes.HILLS, Biomes.JUNGLE]:
				continue
			var corner := Vector2i(t % w.w, t / w.w) * World.TILE + Vector2i(288, 288)
			var g: Ground = game.land.ground(LandView.chunk_of(corner))
			for i in range(48 * 40):
				var x := i % 48
				var y := i / 48
				if x > 40 or hidden or g.wet[i] or g.level[(y + 1) * 48 + x + 1] - g.level[i] < need:
					continue
				var at := LandView.chunk_of(corner) * 48 + Vector2i(x, y)
				game.land.enter(w, at + Vector2i(-3, 3))
				if game._atlas:
					game._atlas.uncover(Rect2i(at - Vector2i(90, 90), Vector2i(180, 180)))
				game._arrive()
				game.land.zoom = 40
				game.land.stairs = [Vector3i(at.x, at.y, 0)]
				game._log.clear()
				game._say("")
				while not game.land.ready_here():
					await process_frame
				await create_timer(4.0).timeout
				var marks: Array = game.land._marks.get_children().filter(func(n: Node2D) -> bool: return n.visible and n.get_meta("what", [""])[0] == "stair")
				check("the ground before a stair in the hills is painted over it", marks.size() == 1 and marks[0].get_children().any(func(n: Node) -> bool: return n is MeshInstance2D))
				check("and over a creature that stands there", game.land._beasts.hills.call(at).size() > 0)
				await picture("stair_behind_hill")
				hidden = true
	if not hidden:
		print("      no column of the mountains of this world lies two levels below the one before it")
	var done := false
	for s: Records.Site in w.sites:                          # higher ground before a place covers its streets
		if done or not s.lives() or Halls.has(w, s):
			continue
		for st: Layout.Structure in w.layout.of(s):
			if st.kind not in [Layout.YARD, Layout.FIELD] or st.level != 0 or done:
				continue
			var foot: int = game.land._foot(st)
			for k in range(2, st.box.size.x - 2, 3):
				var at := Vector2i(st.box.position.x + k, st.box.end.y + 1)
				var col: Array = game.land.column(at)
				if col[0].level[col[1]] <= foot or col[0].wet[col[1]]:
					continue
				game.land.enter(w, at + Vector2i(2, 4))
				if game._atlas:
					game._atlas.uncover(Rect2i(at - Vector2i(90, 90), Vector2i(180, 180)))
				game._arrive()
				game.land.zoom = 28
				game._log.clear()
				game._say("")
				while not game.land.ready_here():
					await process_frame
				await create_timer(4.0).timeout
				var node: Node2D = game.land._built.get(st)
				check("the higher ground before the %s of %s is painted over it" % [st.label, s.name], node != null and node.get_children().any(func(n: Node) -> bool: return str(n.name).begins_with("hills")))
				await picture("hill_before_streets")
				done = true
				break
	if not done:
		print("      no place of this world has higher ground right before its streets or fields")
	var sunk := 0                                            # a place stands on the highest ground under it
	var places := 0
	for s: Records.Site in w.sites.slice(0, 300):
		if not s.lives() or Halls.has(w, s):
			continue
		for st: Layout.Structure in w.layout.of(s):
			if st.kind == Layout.BUILDING and st.level == 0:
				places += 1
				var col: Array = game.land.column(st.box.get_center())
				sunk += int(col[0].level[col[1]] > game.land._foot(st))
				break
	check("of %d places none lies lower than the ground under its first house (%d do)" % [places, sunk], places > 20 and sunk == 0)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
