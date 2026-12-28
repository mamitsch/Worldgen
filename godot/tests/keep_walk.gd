extends "res://tests/quest_walk.gd"
## A stronghold and its siege, saving at array stones, a fallen party, and what knowing a creature is good for:
## godot --path godot -s tests/keep_walk.gd -- OUTPUT_DIRECTORY


func _choose(text: String) -> bool:
	for b: Button in game._service.find_children("*", "Button", true, false) + game._scroll.find_children("*", "Button", true, false):
		if not b.is_queued_for_deletion() and b.is_visible_in_tree() and (b.text.begins_with(text) or b.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text.begins_with(text))):
			b.pressed.emit()
			await create_timer(0.3).timeout
			return true
	return false


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	check("a new journey has a save to go back to", FileAccess.file_exists(Journeys.stone(game._slot)) and FileAccess.file_exists(Journeys.here(game._slot)))
	book = game._quests
	var keeps: Keeps = game._keeps
	var v: ServiceView = game._service
	var site: Records.Site = keeps.sites.values()[0]
	await _to(game._street(Vector2i(site.x, site.y)))
	game._pass(1)
	var h: Keeps.Hold = keeps.holds.get(site.id)
	check("news of the stronghold: %s" % [game._log], h != null)
	if h == null:
		return quit(1)
	game._open_town(site, "keep")
	await create_timer(0.3).timeout
	check("the walls come first: %s" % [v.doors()], v.service == "keep" and v.doors()[0] == "keep" and "inn" in v.doors())
	await picture("calm")
	# a night binds the party
	for m: Hero in game.party.members:
		m.gold += 500
	game._open_town(site, "inn")
	await create_timer(0.2).timeout
	v._choices[0].pressed.emit()
	await create_timer(1.0).timeout
	await calm()
	check("pledged", h.pledged_until > game.minutes)
	h.pressure = 100.0
	game._pass(1)
	print("      ", game._log)
	var duty: Array = book.open.filter(func(q: QuestBook.Quest) -> bool: return q.kind == "defend")
	check("a host marches, and it is a duty", h.state == Keeps.WARNED and duty.size() == 1)
	game._show_quests()
	await picture("duty")
	game._scroll.close()
	# the pages after a saved journey
	game._save()
	var k2 := Keeps.new(game.world, book)
	k2.now = keeps.now
	k2.load_from(game._load().keeps)
	check("kept in a saved journey", k2.text(site) == keeps.text(site) and k2.bound(site))
	game.minutes = h.due
	game._pass(1)
	check("the siege begins", h.state == Keeps.SIEGE)
	game._open_town(site, "inn")
	await create_timer(0.3).timeout
	check("nobody serves: %s" % [v.doors()], v.service == "keep" and v.doors() == ["keep", "guards"])
	await picture("siege")
	var waves := keeps.waves(site)
	for i in range(waves):
		check("wave %d" % (i + 1), await _choose("Meet the wave"))
		check("a fight on the walls: %s" % [game._fight.battle.groups().map(func(g: Dictionary) -> String: return g.name) if game._fight.battle else []], game._fight.battle != null)
		if i in [0, waves - 1]:
			await picture("wave_%d" % (i + 1))
		for m: Hero in game.party.members:
			m.hp = m.max_hp
		_win()
		await create_timer(0.4).timeout
		if i == 0:
			check("back in the yard", v.visible and v.service == "keep")
			await picture("between")
	check("the host is beaten: %s" % [game._log], h.state == Keeps.CALM and keeps.deeds(site) >= Keeps.DEFENDED and not duty[0] in book.open)
	await picture("beaten")
	v.close()
	h.standing = 60
	check("free beds", game._towns.room_price(game._towns.at(site, game.party, game.minutes), game._towns.rooms(game._towns.at(site, game.party, game.minutes))[0], game.party) == 0)
	# saving
	await _to(game._dry_ground(Vector2i(site.x, site.y) + Vector2i(1, 0)))
	var before := FileAccess.get_file_as_string(Journeys.stone(game._slot))
	game._stone = null
	game._save_here()
	check("no save out here: %s" % game._log[-1], FileAccess.get_file_as_string(Journeys.stone(game._slot)) == before)
	var s: Waystones.Stone = game._stones.in_tile(Vector2i(site.x, site.y))
	await _to(s.at + Vector2i(1, 0))
	game._feel_stones()
	check("at a stone", game._stone != null)
	game._open_stone(game._stone)
	await picture("stone")
	check("saved at the stone", await _choose("Save the journey") and FileAccess.get_file_as_string(Journeys.stone(game._slot)) != before)
	var here: Vector2i = game._on_map(game.land.party)
	var gold := Purse.total(game.party)
	Purse.give(game.party, 1000)
	await _to(game.land.party + Vector2i(12, 0))
	game._save()
	var left: Dictionary = game._load()
	check("leaving keeps the very place", int(left.x) == game._on_map(game.land.party).x and int(left.x) != here.x)
	game._fall()
	await picture("fallen")
	check("a fallen party has no place to go on from", not FileAccess.file_exists(Journeys.here(game._slot)) and int(game._load().x) == here.x)
	game._again()
	await create_timer(0.5).timeout
	await calm()
	check("back at the stone, with the gold of then: %s, %s" % [game._on_map(game.land.party), here], game._on_map(game.land.party) == here and Purse.total(game.party) == gold)
	# knowledge
	var who: Hero = game.party.members[0]
	var wolf := Monster.spawn(Monster.template_of(Dungeon.species("wolf"), 3), PyRandom.new(1))
	wolf.hp = 1
	var was := [Beast.chance(who, wolf), Knowing.to_crit(who, wolf), Knowing.to_harvest([who], wolf)]
	who.lore = {"kinds": {"wolf": 80.0}, "families": {Knowing.family_of("wolf").key: 50.0}, "part": 0.0}
	var now := [Beast.chance(who, wolf), Knowing.to_crit(who, wolf), Knowing.to_harvest([who], wolf)]
	check("knowledge pays: tame, crit, harvest %s, then %s" % [was, now], now[0] > was[0] or was[0] == 90 and now[1] == 10 and now[2] > 1.5)
	var many := []
	for i in range(400):
		many.append(Monster.spawn(wolf.template, PyRandom.new(i)))
	var got := []
	for by: Array in [[], [who]]:
		var n := 0
		for t: Array in Loot.of_fallen(many, PyRandom.new(9), by).items:
			n += t[1]
		got.append(n)
	check("400 wolves give %d parts, and %d to one who knows them" % got, got[1] > got[0])
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
