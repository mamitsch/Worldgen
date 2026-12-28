extends "res://tests/walk.gd"
## Goes into a dungeon by keys and touch and saves pictures: godot --path godot -s tests/crawl.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	for h: Hero in game.party.members:
		h.rise_to(6)
		h.hp = h.max_hp
	var all: Dungeons = game._book.dungeons
	var site: Records.Site = all.nearest(Vector2i(posmod(game.land.party.x, game.world.voxels()), game.land.party.y))
	var e := all.entrance_of(site)
	print("stair of ", site.name, " ", e)
	if e.z == 0:
		game.land.party = Vector2i(e.x + 1, e.y + 3)             # before the stair no house stands
		game.land.hurry = true
		while not game.land.ready_here():
			await process_frame
		game.land.hurry = false
		await picture("d0_stair")
		check("a tap on the stair means down", game._deed(Vector2i(e.x, e.y)) == "down")
		game._tap(Vector2i(e.x, e.y))
		await create_timer(2.5).timeout
		check("the sign is shown", game._scroll.visible)
		await picture("d1_sign")
		await press(KEY_ENTER)
		await create_timer(1.5).timeout
	else:
		game._go_below(site)
		await create_timer(1.5).timeout
	await calm()
	check("the party is below", game._delve != null and game._crawl.visible)
	await picture("d2_first")
	var d: Delve = game._delve
	var was := d.pos
	var looked: int = game._crawl.facing
	await press(KEY_UP)
	await create_timer(0.4).timeout
	check("a step ahead", d.pos == was + CrawlView.FACES[looked] or d.fight != null)
	await press(KEY_RIGHT)
	await create_timer(0.4).timeout
	check("a turn to the right", game._crawl.facing == (looked + 1) % 4)
	await touch(Vector2(100, 400), 0.05)
	await create_timer(0.4).timeout
	check("a tap on the left side turns back", game._crawl.facing == looked)
	await picture("d3_step")
	await press(KEY_M)
	await picture("d4_plan")
	await press(KEY_M)
	await press(KEY_L)
	await picture("d5_look")
	await press(KEY_ESCAPE)
	await press(KEY_0)
	await picture("d6_dark")
	await press(KEY_0)
	var n := 0
	var fights := 0
	var shots := {}
	while game._delve and n < 900 and fights < 6:             # explores by itself, as the plan would let one
		n += 1
		if game._fight.battle:
			fights += 1
			await picture("d7_fight%d" % fights)
			var k := 0
			while game._fight.battle and game._fight.battle.state() == Battle.ONGOING and k < 60:
				await press(KEY_ENTER)
				k += 1
			await press(KEY_ENTER)
			await create_timer(0.3).timeout
			for h: Hero in game.party.members:
				if h.alive():
					h.hp = h.max_hp
			continue
		if game._busy or d.over:
			await process_frame
			if game._end.visible:
				break
			continue
		for f: Dictionary in d.features():
			var gap: Vector2i = f.at - d.pos
			if not shots.has(f.kind) and gap != Vector2i.ZERO and gap.length() < 3.2 and (gap.x == 0 or gap.y == 0) and d.path_to(f.at).size() == absi(gap.x + gap.y):
				shots[f.kind] = true
				game._crawl.facing = CrawlView.FACES.find(gap.sign())
				game._crawl.refresh(true)
				await picture("d8_" + f.kind)
				if f.kind in ["chest", "stair_down", "fountain"]:
					while game._delve and d.pos != f.at and not d.fight:
						game._crawl._go(gap.sign())
						await create_timer(0.3).timeout
					await picture("d8_%s_here" % f.kind)
					if f.kind == "chest" and "open chest" in d.actions():
						await press(KEY_I)
						await picture("d9_who")
						await press(KEY_ENTER)
						await press(KEY_O)
						await create_timer(0.4).timeout
				break
		if game._fight.battle or d.fight:
			await create_timer(0.3).timeout
			continue
		var known := d.here().seen.keys().filter(func(p: Vector2i) -> bool: return d.passable(p) and not d.here().spent_traps.has(p) and not shots.has(p) and p != d.pos and d.path_to(p))
		if known.is_empty():
			break
		var to: Vector2i = Records.smallest(known, func(p: Vector2i) -> int: return (p - d.pos).length_squared())
		shots[to] = true
		game._crawl.walk_to(to)
		var waited := 0
		while (game._crawl._way or game._crawl._moving and game._crawl._moving.is_running()) and game._fight.battle == null and waited < 200:
			await process_frame
			waited += 1
	print("explored: ", d.here().seen.size(), " tiles, ", fights, " fights, over: ", d.over, " ", shots.keys().filter(func(k: Variant) -> bool: return k is String))
	if game._delve and game._fight.battle == null:
		var before := JSON.stringify(d.to_dict())
		game._save_at_stone()
		game._again()
		await calm()
		check("the journey goes on in the dungeon", game._delve != null and JSON.stringify(game._delve.to_dict()) == before)
		await picture("e1_again")
		d = game._delve
		d.pos = d.floor_().up
		game._below_shown()
		await press(KEY_E)
		await create_timer(1.0).timeout
		check("out again", game._delve == null and game.land.visible)
		await picture("e2_out")
	print("%d things are wrong" % bad if bad else "all well")
	quit(int(bad > 0))
