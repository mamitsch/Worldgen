extends "res://tests/walk.gd"
## The fog of war: what the party has not seen is blank, on the land and on the map: godot --path godot -s tests/fog_walk.gd -- OUTPUT_DIRECTORY


func _to(at: Vector2i) -> void:
	game.land.party = at
	game.land.hurry = true
	while not game.land.ready_here():
		await process_frame
	game.land.hurry = false
	game._arrive()


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var atlas: Atlas = game._atlas
	var here: Vector2i = game._tile_at()
	await picture("home")
	check("the party knows the land around it and its home", atlas.knows(game.land.party) and atlas.level(here) == Atlas.SEEN and atlas.shows(game.world.layout.site_in(game._tile())))
	check("the horizon is sketched, what lies behind is blank", atlas.level(here + Vector2i(1, 0)) == Atlas.SKETCH and atlas.level(here + Vector2i(3, 0)) == Atlas.BLANK)
	await press(KEY_M)
	await picture("map_home")
	game._picked(here + Vector2i(4, 0))
	check("no way leads over blank paper: %s" % game._log[-1], game._plan == null and "blank" in game._log[-1])
	await press(KEY_M)
	# --- on the land ---
	var out: Vector2i = _open_way(game.land.party + Vector2i(0, 160))
	await _to(out)
	var sees: float = game._sight()
	check("the party sees %d columns" % sees, atlas.knows(out + Vector2i(int(sees) - 3, 0)) and not atlas.knows(out + Vector2i(int(sees) + 6, 0)))
	check("nobody can tell what is in the fog", game._deed(out + Vector2i(int(sees) + 8, 0)) == "walk")
	await picture("land")
	for k in range(25):
		await _to(out + Vector2i(k, 0))
	check("what was seen stays on the map", atlas.knows(out - Vector2i(int(sees) - 4, 0)))
	await picture("land_later")
	game._zoom(-1)
	game._zoom(-1)
	game._zoom(-1)
	await picture("land_far")
	game._zoom(1)
	game._zoom(1)
	game._zoom(1)
	var b: Life.Being = null
	for o: Life.Being in game._life.beings:
		if game._gap(o).length() > sees + 2:
			b = o
	check("creatures beyond that are not told of", b == null or game._being_near(game.land.party + game._gap(b)) == null)
	game.minutes = 23 * 60
	game._arrive()
	check("at night it sees less: %.1f" % game._sight(), game._sight() < sees)
	await picture("night")
	game.minutes = 36 * 60
	game._arrive()
	# --- quests ---
	var book: QuestBook = game._quests
	var kinds := {}
	for week in range(8):
		for s: Records.Site in game.world.sites:
			if Vector2(s.x - here.x, s.y - here.y).length() < 9 and Towns.tier_of(s) > 0:
				for q: QuestBook.Quest in book.board(s, game.party):
					if not kinds.has(q.kind) and q.tile != here and (q.kind != "letter" or atlas.level(q.tile) < Atlas.CHART):
						kinds[q.kind] = q
		if kinds.has("letter") and kinds.has("hunt"):
			break
		book.minutes += QuestBook.WEEK
	for kind: String in ["letter", "hunt"]:
		var q: QuestBook.Quest = kinds.get(kind)
		check("there is a %s" % kind, q != null)
		if q == null:
			continue
		q.deadline = -1
		book.give(q)
		game._read_news()
		if kind == "letter":
			check("the way of the letter is drawn", atlas.ways[q.id][-1] == q.tile and atlas.level(q.tile) >= Atlas.CHART and atlas.shows(game.world.sites[q.payer]))
			game._plan_to(q.tile)
			check("the party can travel there: %s" % game._log[-1], q.giver != game.world.layout.site_in(game._tile()).id or game._plan != null)
			game._clear_plan()
		else:
			var r := Atlas.ring(q)
			check("the hunt is a ring around its land", game.map.rings.size() == 1 and (Vector2(q.tile) + Vector2(0.5, 0.5)).distance_to(r[0]) < r[1])
	await press(KEY_M)
	game.map.change_zoom(1)
	await picture("map_quests")
	await press(KEY_M)
	# --- what is kept ---
	game._save()
	var saved: Dictionary = game._load()
	var again := Atlas.new(game.world)
	again.load_from(saved.atlas)
	print("      the save has %d bytes for it, of %d" % [JSON.stringify(saved.atlas).length(), JSON.stringify(saved).length()])
	check("all of it is saved", again.tiles == atlas.tiles and again.places == atlas.places and again.ways == atlas.ways and again.knows(out) and not again.knows(out + Vector2i(0, 90)))
	saved.erase("atlas")
	await game._make(saved.seed, saved.side, saved)
	check("an older journey opens with its home uncovered", game._atlas.knows(game.land.party) and game._atlas.level(here) == Atlas.SEEN and game._atlas != atlas)
	# --- what it costs ---
	var t := Time.get_ticks_usec()
	for k in range(200):
		game._atlas.see(out + Vector2i(k, 40), 18)
	print("      a step takes %d microseconds" % ((Time.get_ticks_usec() - t) / 200))
	t = Time.get_ticks_usec()
	for k in range(50):
		game._atlas.picture(Rect2i(out / 48 - Vector2i(3, 3), Vector2i(8, 6)))
	print("      the picture of the fog takes %d microseconds" % ((Time.get_ticks_usec() - t) / 50))
	print("all well" if bad == 0 else "%d wrong" % bad)
	quit(bad)
