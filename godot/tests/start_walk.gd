extends "res://tests/craft_walk.gd"
## The page of a place where a journey may begin, and what a fight teaches: godot --path godot -s tests/start_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._make(3, 65, {"choose": true})
	await forming()
	game._creation.fill()
	game._creation._set_out()
	while not game.map.choosing:
		await process_frame
	game.map.picked.emit(game.world.starts[1])
	await create_timer(0.3).timeout
	check("one tap tells about a place", game._scroll.visible and game._start == game.world.starts[1])
	await picture("place")
	check("look at the others", await _tap("Close", game._scroll) and not game._scroll.visible and game.map.choosing)
	await press(KEY_RIGHT)
	await press(KEY_ENTER)
	await picture("place2")
	check("begin", await _tap("Begin here", game._scroll))
	await calm()
	check("nothing is rolled: no scroll at the beginning", not game._scroll.visible)
	var w: World = game.world
	var told := {}
	for t: Vector2i in w.starts:
		var site := w.layout.site_in(t.y * w.w + t.x)
		if site:
			told[Rumour.of(w, game._fauna, site)] = true
	print("      ", "\n      ".join(told.keys().slice(0, 6)))
	check("%d rumours for %d places" % [told.size(), w.starts.size()], told.size() > w.starts.size() / 2)
	# what a fight teaches
	for level: int in [1, 3, 6, 9, 12, 20, 35]:
		var last := 0.0
		var row := []
		for foe: int in range(maxi(1, level - 6), level + 9):
			var xp: float = Monster.derive("x", "x", foe, [], "medium", [2, 3]).xp * Rules.xp_share(level, foe)
			row.append("%d: %d" % [foe - level, xp])
			if xp < last - 1 and foe > 2:
				check("a stronger one is worth more", false)
			last = xp
		print("      level %d: %s" % [level, ", ".join(row)])
	var p := Party.ready_made(5)
	for h: Hero in p.members:
		h.rise_to(5)
	var won := func(heads: int, foe: int, down: int) -> int:
		var e := Encounter.against(p, range(heads).map(func(_k: int) -> Array: return [Tables.of("fauna").species.filter(func(c: Dictionary) -> bool: return c.key == "wolf")[0], foe, ""]), 3)
		e.award_xp = false
		for m: Actor in e.monsters.actors():
			m.hp = 0
			m.add_condition("dead", 1)
		for h: Hero in p.members.slice(6 - down):
			h.hp = 0
			h.add_condition("dead", 1)
		e._share_out()
		for h: Hero in p.members:
			h.conditions.clear()
			h.hp = h.max_hp
		return e.shares[p.members[0]]
	check("who falls does not make the others learn more", won.call(3, 5, 0) == won.call(3, 5, 3))
	check("two are worth more than one", won.call(2, 5, 0) > won.call(1, 5, 0))
	check("a stronger pack is worth clearly more: %d, %d, %d" % [won.call(3, 5, 0), won.call(3, 6, 0), won.call(3, 7, 0)], won.call(3, 6, 0) > 1.3 * won.call(3, 5, 0))
	var h: Hero = p.members[0]
	check("one fight never teaches more than one level", won.call(9, 20, 0) <= h.xp_for(6) - h.xp_for(5))
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
