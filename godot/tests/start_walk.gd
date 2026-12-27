extends "res://tests/craft_walk.gd"
## The page of a place where a journey may begin, and every kind of luck: godot --path godot -s tests/start_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	check("a journey that nobody chose a place for has no luck", game.party.fortune.is_empty())
	game._make(3, 65, {"choose": true})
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
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	check("its luck is told", game._scroll.visible and not game.party.fortune.is_empty())
	await picture("luck")
	game._scroll.close()
	var w: World = game.world
	var site: Records.Site = w.layout.site_in(game._tile())
	game._save()
	check("and kept", Rules.whole(game._load().fortune) == game.party.fortune)
	var drawn := {}
	for s: Records.Site in w.sites:
		drawn[Fortune._roll(w, s)] = drawn.get(Fortune._roll(w, s), 0) + 1
	check("all kinds are there: %s" % [drawn], drawn.size() == Fortune.ALL.size())
	for key: String in Fortune.ALL:
		var p := Party.ready_made(5)
		Camp.outfit(p)
		var gold := Purse.total(p)
		var things := p.members.map(func(h: Hero) -> int: return h.inventory.size())
		var told := Fortune.befall(p, w, site, key)
		print("      ", key, ": ", told)
		check("%s: gold %d to %d, learns %.1f, pays %.2f, prices %.2f, %d more notices" % [key, gold, Purse.total(p), Fortune.learns(p), Fortune.pays(p, site), Fortune.prices(p, site), Fortune.work(p, site)],
			(Fortune.ALL[key][0] < 0) == (Fortune.learns(p) > 1) and Fortune.prices(p, w.sites[(site.id + 1) % w.sites.size()]) == 1)
		if key == "find":
			check("something was found", p.members.map(func(h: Hero) -> int: return h.inventory.size()) != things)
		var towns := Towns.new(w)
		var plain := Party.ready_made(5)
		var t := towns.at(site, plain, 480).terms.inn[0] as float
		check("the inn", is_equal_approx(towns.at(site, p, 480).terms.inn[0], t * Fortune.prices(p, site)))
		var book := QuestBook.new(w, game._fauna, game._book)
		var a := book.board(site, p).size()
		var b := QuestBook.new(w, game._fauna, game._book).board(site, plain).size()
		check("%d notices instead of %d" % [a, b], a - b == Fortune.work(p, site))
		game._fauna.unrest = Fortune.unrest(p)
		var level: float = game._fauna.danger_at(game.land.party + Vector2i(150, 0))
		game._fauna.unrest = 0.0
		var before: float = game._fauna.danger_at(game.land.party + Vector2i(150, 0))
		check("creatures of level %.1f instead of %.1f" % [level, before], (level > before) == (key == "restless"))
		for h: Hero in p.members:
			h.rise_to(Fortune.UNTIL)
		check("used up at level %d" % Fortune.UNTIL, Fortune.learns(p) == 1 and Fortune.prices(p, site) == 1 and Fortune.unrest(p) == 0)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
