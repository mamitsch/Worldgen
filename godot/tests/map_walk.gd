extends "res://tests/walk.gd"
## Maps for sale and the notes on the map of the party: godot --path godot -s tests/map_walk.gd -- OUTPUT_DIRECTORY


func _gold(n: int) -> void:
	for h: Hero in game.party.members:
		h.gold = 0
	game.party.members[0].gold = n


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var atlas: Atlas = game._atlas
	var w: World = game.world
	var home: Records.Site = w.layout.site_in(game._tile())
	var purse := Purse.total(game.party)
	# --- the shelves of all places ---
	var charts: Charts = game._service.charts
	var costs := {}
	var all := {}
	var twice := 0
	var began := Time.get_ticks_usec()
	var shops := 0
	for s: Records.Site in w.sites:
		if Towns.tier_of(s) == 0:
			continue
		shops += 1
		var list := charts.offers(s, 3)
		for c in list:
			all.get_or_add(c.grade, []).append(c)
			costs.get_or_add(c.grade, []).append(charts.price(c, s, game.party))
			twice += int(list.filter(func(o: Charts.Chart) -> bool: return o.key() == c.key()).size() > 1)
	print("      a shelf takes %d microseconds" % ((Time.get_ticks_usec() - began) / shops))
	for g: int in all:
		costs[g].sort()
		print("      %s: %d, %d to %d gold, half below %d, %d to %d tiles" % [Charts.GRADES[g].name, all[g].size(), costs[g][0], costs[g][-1], costs[g][costs[g].size() / 2],
			all[g].map(func(c: Charts.Chart) -> int: return c.tiles.size()).min(), all[g].map(func(c: Charts.Chart) -> int: return c.tiles.size()).max()])
	check("all four kinds are sold somewhere, none twice on a shelf", all.size() == 4 and twice == 0)
	check("better maps cover less", Charts.GRADES.all(func(g: Dictionary) -> bool: return g.radius <= Charts.GRADES[0].radius) and all[Charts.MASTER][0].tiles.size() * 2 < all[Charts.TRAVEL][0].tiles.size())
	check("a shelf stays for its week", charts.offers(home, 3).map(func(c: Charts.Chart) -> String: return c.key()) == charts.offers(home, 3).map(func(c: Charts.Chart) -> String: return c.key()))
	var calm_ := charts.price(charts.chart(Charts.SURVEY, Vector2(home.x, home.y)), home, game.party)
	var heart: Vector3i = Records.smallest(w.hearts, func(h: Vector3i) -> int: return -h.z)
	var wild := charts.price(charts.chart(Charts.SURVEY, Vector2(heart.x, heart.y)), home, game.party)
	check("dangerous land is dearer: %d at home, %d around a heart of danger %d" % [calm_, wild, heart.z], wild > 3 * calm_)
	# --- in the shop ---
	var town: Towns.Town = game._towns.at(home, game.party, game.minutes)
	game._service.standing_at = game._map_spot()
	game._service.open(town, game._towns, game.party, "maps")
	check("maps have a door of their own", "maps" in game._service.doors())
	await picture("maps")
	var shelf := charts.offers(home, game._quests.week())
	var sketch: Charts.Chart = shelf[0]
	var cost := charts.price(sketch, home, game.party, game._repute.terms(home, "maps")[0])
	check("the party can afford a sketch of the land around it easily: %d of %d gold" % [cost, purse], cost * 10 < purse and sketch.grade == Charts.SKETCH)
	var fresh := charts.fresh(sketch)
	var before := Purse.total(game.party)
	game._service._choices[0].pressed.emit()
	await create_timer(0.3).timeout
	check("it is paid and read: %d new tiles" % fresh, fresh > 5 and Purse.total(game.party) == before - cost and charts.fresh(sketch) == 0 and sketch.tiles.all(func(t: Vector2i) -> bool: return atlas.level(t) >= Atlas.SKETCH))
	check("nobody buys it again", not charts.is_news(sketch) and not charts.buy(sketch, 1, game.party).ok)
	await picture("maps_bought")
	_gold(3)
	check("no map without gold", not charts.buy(charts.chart(Charts.SURVEY, sketch.middle), 100, game.party).ok and Purse.total(game.party) == 3)
	game._service.close()
	# --- what the better ones show ---
	var near: Array = game._book.dungeons.sites.filter(func(s: Records.Site) -> bool: return not s.lives() and not atlas.places.has(s.id) and game._book.stair(s).z == 0)
	var ruin: Records.Site = Records.smallest(near, func(s: Records.Site) -> float: return charts.gap(sketch.middle, Vector2(s.x, s.y)).length())
	var spot := Vector2(ruin.x, ruin.y) + Vector2(0.5, 0.5)
	var e: Vector3i = game._book.stair(ruin)
	charts.read(charts.chart(Charts.TRAVEL, spot))
	check("a traveller's map says nothing of %s" % ruin.name, not atlas.shows(ruin) and atlas.level(Vector2i(ruin.x, ruin.y)) == Atlas.CHART and atlas.notes.is_empty())
	charts.read(charts.chart(Charts.SURVEY, spot))
	check("a surveyor's map shows it, but not the way in", atlas.shows(ruin) and not atlas.knows(Vector2i(e.x, e.y)))
	check("and what creatures were seen: %s" % ", ".join(atlas.notes.map(func(n: Array) -> String: return n[2])), atlas.notes.any(func(n: Array) -> bool: return n[3] == Atlas.CREATURE))
	var master: Array[Charts.Chart] = [charts.chart(Charts.MASTER, spot)]
	var steps := 0
	var worst := 0
	began = Time.get_ticks_usec()
	while charts.work(master):
		worst = maxi(worst, Time.get_ticks_usec() - began)
		began = Time.get_ticks_usec()
		steps += 1
	print("      a master's chart is made ready in %d steps of at most %d ms" % [steps, worst / 1000])
	began = Time.get_ticks_usec()
	charts.read(charts.chart(Charts.MASTER, spot))
	print("      reading a master's chart takes %d ms" % ((Time.get_ticks_usec() - began) / 1000))
	check("a master's chart shows the way in", atlas.knows(Vector2i(e.x, e.y)))
	check("and where herbs and ore are: %s" % ", ".join(atlas.notes.map(func(n: Array) -> String: return n[2])), atlas.notes.any(func(n: Array) -> bool: return n[3] == Atlas.PLANT) or atlas.notes.any(func(n: Array) -> bool: return n[3] == Atlas.ORE))
	# --- its own notes ---
	var had := atlas.notes.size()
	var here: Vector2 = game._map_spot()
	game._note_finds([[Rules.item("ghost_orchid"), 2, null]], Atlas.PLANT)
	check("the party notes what it gathers", atlas.notes.size() == had + 1 and "ghost orchid gathered" in atlas.noted(game._tile_at()))
	atlas.note(here + Vector2(0.5, 0), Atlas.OWN, "ghost orchid gathered", Atlas.PLANT)
	check("what is close by is one ring", atlas.notes.size() == had + 1 and is_equal_approx(atlas.notes[-1][1], 0.25 + Atlas.OWN))
	atlas.note(here + Vector2(4, 0), Atlas.OWN, "ghost orchid gathered", Atlas.PLANT)
	check("what is far is another", atlas.notes.size() == had + 2)
	var foe: Life.Being = null
	for b: Life.Being in game._life.beings:
		foe = b
	if foe:
		game._begin_fight([foe], "An encounter!")
		check("and what it meets: %s" % atlas.notes[-1][2], atlas.noted(game._tile_at()).any(func(t: String) -> bool: return t.ends_with(" seen")))
		game._fight.battle = null
		game._fight.visible = false
	check("the map tells of it: %s" % game._describe_tile(game._tile_at()), "ghost orchid gathered" in game._describe_tile(game._tile_at()))
	await press(KEY_M)
	await picture("map")
	game.map._closer = 1.0
	game.map.refresh()
	var sign: Vector2 = game.map.size / 2 + (Vector2(home.x, home.y) + Vector2(0.5, 0.5) - game.map._held()) * game.map._scale()
	var free: Array = Waystones.AROUND.slice(0, 4).filter(func(d: Vector2i) -> bool: return not w.sites.any(func(o: Records.Site) -> bool: return Vector2i(o.x, o.y) == Vector2i(home.x, home.y) + d))
	var beside: Vector2i = Vector2i(home.x, home.y) + free[0]
	var off: Vector2 = Vector2(free[0]) * game.map._scale() * 0.52
	print("      %.1f pixels a tile, %s has no sign" % [game.map._scale(), beside])
	check("a finger beside a small sign means it", game.map._meant(beside, sign + off) == Vector2i(home.x, home.y))
	check("a finger far from it does not", game.map._meant(beside, sign + off * 4) != Vector2i(home.x, home.y))
	game.map._closer = 4.0
	check("from close by it means the very tile", game.map._meant(beside, sign + off) == beside)
	game.map._closer = 1.0
	game.map.refresh()
	await picture("map_far")
	game.map._centre = spot
	for k in range(3):
		game.map.change_zoom(1)
	await picture("map_near")
	await press(KEY_M)
	var again := Atlas.new(w)
	again.load_from(JSON.parse_string(JSON.stringify(atlas.to_dict())))
	check("all of it is saved", again.bought == atlas.bought and again.notes.size() == atlas.notes.size() and again.noted(game._tile_at()) == atlas.noted(game._tile_at()))
	# --- the shelf of a city ---
	_gold(5000)
	for s: Records.Site in w.sites:
		if Towns.tier_of(s) == 3:
			game._service.open(game._towns.at(s, game.party, game.minutes), game._towns, game.party, "maps")
			await picture("maps_city")
			break
	print("all well" if bad == 0 else "%d wrong" % bad)
	quit(bad)
