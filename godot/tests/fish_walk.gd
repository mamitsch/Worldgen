extends "res://tests/craft_walk.gd"
## Fishing by the pages of the game: godot --path godot -s tests/fish_walk.gd -- OUTPUT_DIRECTORY


## Puts the party on the bank of a river or lake and returns a column of water within reach.
func _to_water() -> Vector2i:
	var w: World = game.world
	for tile in range(w.w * w.h):
		if w.f.ocean[tile] or not w.segments.has(tile) or w.f.temperature[tile] < 6 or w.f.temperature[tile] > 16 or w.f.wild_level[tile] > 3:
			continue
		for k in range(256):
			var c := Vector2i(tile % w.w, tile / w.w) * (World.TILE / Ground.S) + Vector2i(k % 16, k / 16)
			if (k % 16 + k / 16) % 2:
				continue
			var g := Ground.new(w, c.x, c.y)
			g.work()
			for i in range(3 * Ground.S, g.wet.size() - 3 * Ground.S):
				if g.wet[i] and i % Ground.S > 3 and i % Ground.S < 44 and not g.wet[i - 1] and not g.wet[i - 2] and not g.wet[i - Ground.S - 1]:
					var at := c * Ground.S + Vector2i(i % Ground.S, i / Ground.S)
					game.land.enter(w, at + Vector2i(-3, 0))
					game.land.hurry = true
					while not game.land.ready_here():
						await process_frame
					game.land.hurry = false
					game._arrive()
					return at
	return Vector2i(-1, -1)


func _until(state: int) -> void:
	for _k in range(300):
		if game._fish.state == state:
			return
		await process_frame


## Pulls at the right moments, by key or by touch.
func _pull_all(by_touch: bool) -> void:
	var v: FishView = game._fish
	for _k in range(6000):
		if v.state != FishView.PULL:
			return
		if absf(v.struggle.mark - v.struggle.from - v.struggle.wide / 2) < v.struggle.wide * 0.3:
			if by_touch:
				await touch(Vector2(640, 420), 0.02)
			else:
				await press(KEY_SPACE)
		await process_frame


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var v: FishView = game._fish
	var party: Party = game.party
	var at := await _to_water()
	check("water: %s, a %s" % [at, game._water_at(at)], game._water_at(at) != "")
	var wades: bool = game.land.column(at)[0].shallow[game.land.column(at)[1]] == 1
	check("without a rod the party %s" % ("wades in" if wades else "goes no further"), (game._deed(at) == "no") != wades)
	game._tap(at)
	print("      ", game._log[-1])
	party.members[0].give(Rules.item("rod_bamboo"))
	party.members[1].give(Rules.item("bait_worm"), 12)
	party.members[1].give(Rules.item("lure_feather"))
	check("with one a tap fishes", game._deed(at) == "fish")
	await picture("fish_land")
	await press(KEY_I)
	for _k in range(100):
		if v.visible:
			break
		await create_timer(0.1).timeout
	check("the key leads to the bank", v.visible and v.state == FishView.CHOOSE)
	await picture("fish_choose")
	var worms := party.pieces("bait_worm") + party.pieces("lure_feather")
	var clock: int = game.minutes
	v.bait = Rules.item("bait_worm")
	v.show_page()
	var caught := 0
	for n in range(8):
		if not await _tap("Cast", v):
			await create_timer(0.5).timeout
			await _tap("Cast", v)
		check("the line is out", v.state == FishView.WAIT)
		if n == 0:
			await create_timer(0.4).timeout
			await RenderingServer.frame_post_draw
			root.get_texture().get_image().save_png(out.path_join("fish_wait.png"))
		while v.state == FishView.WAIT:
			await process_frame
		if v.state == FishView.PULL:
			print("      %s, %d pulls, range %.2f, %.1f s" % [v.fish.name, v.struggle.need, v.struggle.wide, v.struggle.seconds])
			if caught == 0:
				v.pull() if v.struggle.inside() else null
				await create_timer(0.25).timeout
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(out.path_join("fish_pull.png"))
			await _pull_all(n % 2 == 1)
			if v.struggle.won:
				caught += 1
				if caught == 1:
					await picture("fish_landed")
		print("      ", v._told)
		await create_timer(0.5).timeout
	check("%d fish in %d casts" % [caught, 8], caught > 0)
	check("time has passed", game.minutes >= clock + 8 * Fishing.MINUTES)
	check("the place remembers it", game._fished.size() == 1)
	check("bait is used up", party.pieces("bait_worm") + party.pieces("lure_feather") < worms)
	await _tap("Rod, bait", v)
	await picture("fish_catch")
	var food := Camp.portions(party)
	check("the catch is cleaned", await _tap("Clean", v) and Camp.portions(party) > food)
	# it gets away
	for by: String in ["Let go", "Escape"]:
		for _n in range(12):
			await _tap("Cast", v)
			while v.state == FishView.WAIT:
				await process_frame
			if v.state == FishView.PULL:
				break
			await create_timer(0.5).timeout
		var line := v.struggle.line
		if by == "Escape":
			await press(KEY_ESCAPE)
		else:
			await create_timer(0.2).timeout                  # until the page has its place
			await touch(v._row.get_child(1).get_global_rect().get_center(), 0.05)
		check("%s lets it go: %s" % [by, v._told], v.state == FishView.DONE and not v.struggle.won and v.struggle.line == line)
		await create_timer(0.5).timeout
	await press(KEY_ESCAPE)
	check("and then leaves", not v.visible)
	game._heroes.open(0) if game._heroes.has_method("open") else game._open_sheet(0)
	game._heroes._fish(Fishing.best(party))
	await picture("fish_book")
	game._scroll.close()
	game._heroes.close()
	game._save()
	var had: Dictionary = game._fished.duplicate(true)
	await _once_more()
	check("a saved journey remembers the water", game._fished == had)
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
