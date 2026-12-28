extends "res://tests/walk.gd"
## Takes quests of every kind by the pages of the game, does them and collects: godot --path godot -s tests/quest_walk.gd -- OUTPUT_DIRECTORY

var book: QuestBook


func _settled() -> void:
	game.land.hurry = true
	while not game.land.ready_here():
		await process_frame
	game.land.hurry = false


func _to(at: Vector2i) -> void:
	game.land.party = at
	await _settled()
	game._arrive()


func _middle(tile: Vector2i) -> Vector2i:
	return tile * World.TILE + Vector2i.ONE * (World.TILE / 2)


func _win() -> void:
	for h: Hero in game.party.members:
		h.hp = h.max_hp
	for m: Monster in game._fight.battle.enc.monsters.actors():
		m.conditions = {"dead": [Rules.PERMANENT, 1]}
	game._fight.battle.enc.winner = "party"
	game._settle()
	game._leave_fight()


## Takes a notice of this kind from any board of the world, whatever week it is.
func _find(kind: String) -> QuestBook.Quest:
	for week in range(12):
		for s: Records.Site in game.world.sites:
			if Towns.tier_of(s) <= 0:
				continue
			for people: bool in [false, true]:
				for q: QuestBook.Quest in (book.people(s, game.party) if people else book.board(s, game.party)):
					if q.kind == kind:
						check("%s: taken" % kind, book.take(q.id, game.party).ok)
						return q
		book.minutes += QuestBook.WEEK
	return null


func _collect(q: QuestBook.Quest) -> void:
	var site: Records.Site = game.world.sites[q.payer]
	var gold := Purse.total(game.party)
	print("      ", book.state(q, game.party, game.land.party, false))
	game._open_town(site, "inn")
	var v: ServiceView = game._service
	await create_timer(0.3).timeout
	check("%s: the town tells of the reward: %s" % [q.kind, v._note.text], v.visible and "reward" in v._note.text)
	v._go("people" if q.person else "board")
	if q.kind == "hunt":
		await picture("reward")
	v._choices[0].pressed.emit()
	check("%s: paid, %d gold" % [q.kind, Purse.total(game.party) - gold], q not in book.open and Purse.total(game.party) == gold + q.gold)
	print("      ", v._note.text)
	v.close()


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	book = game._quests
	await press(KEY_Q)
	check("Q opens the quests, there are none", game._scroll.visible and book.open.is_empty())
	await picture("none")
	await press(KEY_ESCAPE)
	await press(KEY_T)
	await press(KEY_TAB)
	await create_timer(0.4).timeout
	var v: ServiceView = game._service
	check("the mission hall is next to the inn", v.visible and v.service == "board")
	await picture("board")
	var n: int = v._choices.size()
	check("%d notices hang there" % n, n >= 3)
	await press(KEY_ENTER)
	await create_timer(0.4).timeout
	check("Enter takes one: %s" % v._note.text, book.open.size() == 1 and v._choices.size() == n - 1)
	v._choices[0].pressed.emit()
	v._choices[0].pressed.emit()
	await press(KEY_ESCAPE)
	await press(KEY_Q)
	await picture("open")
	await press(KEY_ESCAPE)
	await press(KEY_M)
	check("the map shows them", game.map.marks.size() + game.map.rings.size() == book.open.size())
	await picture("map")
	await press(KEY_M)
	game._save()
	var saved: Dictionary = game._load()
	var again := QuestBook.new(game.world, game._fauna, game._book)
	again.load_from(saved.quests)
	check("they are saved", again.open.map(func(q: QuestBook.Quest) -> Dictionary: return q.to_dict()) == book.open.map(func(q: QuestBook.Quest) -> Dictionary: return q.to_dict()))
	book.open.clear()
	for h: Hero in game.party.members:
		h.rise_to(6)
		h.hp = h.max_hp
	for kind: String in ["hunt", "stray", "cull", "fetch", "ore", "plants", "letter", "clear", "relic", "rescue"]:
		game._grace = 0
		var q := _find(kind)
		check("%s: there is one" % kind, q != null)
		if q == null:
			continue
		game.minutes = book.minutes
		q.deadline = -1
		print("      ", q.title, " / ", q.text)
		match kind:
			"hunt", "stray":
				var t := Time.get_ticks_msec()
				await _to(_middle(q.tile))
				var frames := 0
				while q.den == null and frames < 2000:
					await process_frame
					frames += 1
				var den := book.den_of(q)
				print("      den ", den - game.land.party, " in ", Time.get_ticks_msec() - t, " ms, ", frames, " frames: ", game._log.slice(-3))
				check("%s: its place is marked" % kind, game.land.dens.has(den))
				await _to(den + Vector2i(-5, 0) if not game.land.is_solid(den + Vector2i(-5, 0)) else den)
				await picture("den_" + kind)
				await _to(den + Vector2i(0, 1))
				if kind == "stray" and q.species == "":
					game._meet_den(book.near(game._on_map(game.land.party)))
				else:
					game._meet_den(book.near(game._on_map(game.land.party)))
					await picture("fight_" + kind)
					check("%s: a fight of %d" % [kind, game._fight.battle.enc.monsters.actors().size()], game._fight.battle != null)
					await _win()
			"cull":
				await _to(_middle(q.tile))
				for _k in range(6):
					if q.done():
						break
					game._begin_fight(_brutes(3), "A test.")
					await _win()
			"fetch":
				game.party.members[0].add(Rules.item(q.goods), q.count) if game.party.members[0].has_method("add") else Loot.hand_out(game.party.members, Rules.item(q.goods), q.count)
			"ore", "plants":
				var got := Loot.hand_out(game.party.members, Rules.item(q.goods), q.count)
				check("%s: bought goods do not count" % kind, not book.ready(q, game.party))
				book.gathered(got.map(func(t: Array) -> Array: return [Rules.item(q.goods), t[1], t[0]]))
			"clear", "relic", "rescue":
				var d: Delve = game._book.delve(game.world.sites[q.dungeon], game.party)
				if kind == "clear":
					d.beaten = q.depth
				elif kind == "relic":
					d.state[q.depth].opened[q.room] = true
				else:
					book.advance(q)
					d.over = "left"
				book.check(game.party)
		game._read_news()
		check("%s: only the reward is left" % kind, book.ready(q, game.party))
		await _collect(q)
	var q := _find("letter")
	q.deadline = game.minutes + 30
	game._pass(40)
	check("what is too late is lost: %s" % game._log[-1], q not in book.open)
	print("all well" if bad == 0 else "%d wrong" % bad)
	quit(bad)


func _brutes(n: int) -> Array:
	return range(n).map(func(_i: int) -> Life.Being:
		var b := Life.Being.new()
		b.species = Tables.of("fauna").species.filter(func(k: Dictionary) -> bool: return k.temper == "hostile")[0]
		b.level = 3
		return b)
