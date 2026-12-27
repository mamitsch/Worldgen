extends "res://tests/quest_walk.gd"
## Reputation, town guards, sects and their work by the pages of the game: godot --path godot -s tests/repute_walk.gd -- OUTPUT_DIRECTORY


func _press(text: String) -> bool:
	for b: Button in game._service.find_children("*", "Button", true, false) + game._scroll.find_children("*", "Button", true, false):
		if b.is_queued_for_deletion() or not b.is_visible_in_tree():
			continue
		if b.text.begins_with(text) or b.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text.begins_with(text)):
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
	book = game._quests
	var rep: Reputation = game._repute
	var v: ServiceView = game._service
	var home: Records.Site = game.world.layout.site_in(game._tile())
	game._show_reputation()
	await picture("reputation")
	check("a page about reputation", game._scroll.visible)
	game._scroll.close()
	var halls := rep.halls(home)
	print("      %s, halls %s, standing %d, %s" % [home.name, halls, rep.guards.standing(home), rep.guards.text(home)])
	check("a hall in the first town", halls.size() > 0)
	game._open_town(home, "inn")
	var key: String = halls[0]
	v._go("guards")
	await picture("guards")
	v._go("hall:" + key)
	await picture("hall")
	var work := book.work(home, key, game.party)
	check("work in the hall: %s" % [work.map(func(q: QuestBook.Quest) -> String: return q.title)], work.size() > 0 and v._choices.size() >= work.size())
	var q: QuestBook.Quest = work[0]
	check("taken", await _press(q.title) and q in book.open)
	var before := rep.faction(key)
	var gold := Purse.total(game.party)
	if q.kind in QuestBook.GOODS:
		game.party.members[0].inventory.append_array([])
		for _k in range(q.count):
			game.party.members[0].add_item(Rules.item(q.goods), 1)
		q.progress = q.count
	else:
		q.progress = q.count
	if q.kind != "letter":
		v._go("hall:" + key)
		check("the reward waits in the hall", book.due(home, game.party).has(q) and q.desk() == v.service)
		await _press(q.title)
		check("paid: %s" % v._note.text, Purse.total(game.party) > gold and rep.faction(key) > before + 5)
		await picture("hall_paid")
	# to join
	check("nobody joins at once", rep.obstacle(key) != "" or rep.faction(key) >= Reputation.JOIN)
	while rep.obstacle(key).begins_with("It takes"):
		rep.change_faction(key, 6)
	rep.read_news()
	v._go("hall:" + key)
	check("joined", await _press("Join the") and rep.rank(key) >= 1)
	print("      ", v._note.text)
	rep.wages[key] = rep.week()
	v._go("hall:" + key)
	await picture("member")
	gold = Purse.total(game.party)
	check("a wage", await _press("Collect the wage") and Purse.total(game.party) == gold + Renown.PAY)
	print("      ", v._note.text)
	check("only once", rep.wage(key) == 0)
	# kept in a saved journey
	game._save()
	var kept: Dictionary = game._load()
	var others := Party.new()
	for d: Dictionary in kept.party:
		others.add(Hero.from_dict(d))
	var again := Renown.new(game.world, Guards.new(game.world), others)
	again.now = rep.now
	again.load_from(kept.reputation)
	check("kept in a saved journey", again.rank(key) == rep.rank(key) and absf(again.faction(key) - rep.faction(key)) < 0.01 and again.wage(key) == rep.wage(key))
	v._go("hall:" + key)
	await _press("Leave the")
	check("asked before leaving", game._scroll.visible)
	for b: Button in game._scroll.find_children("*", "Button", true, false):
		if b.text == "Leave" and not b.is_queued_for_deletion():
			b.pressed.emit()
	await create_timer(0.3).timeout
	check("left again", rep.rank(key) == 0)
	v.close()
	# guards
	var life: Life = game._life
	var pack: Array = life.wanderers(game._tile(), 3, false, PyRandom.new(5))
	for i in range(pack.size()):
		var b: Life.Being = pack[i]
		b.x = posmod(game.land.party.x + 3 + i, game.world.voxels())
		b.y = game.land.party.y + 4
		b.group = "pack"
		b.uid = 900000 + i
		b.trail = life.time + 600
		life.beings.append(b)
	life._find_spots()
	game._log.clear()
	var ready := rep.guards.ready(home)
	game._call_guards()
	print("      " + "\n      ".join(game._log))
	check("the guards deal with a pack of %d %s" % [pack.size(), pack[0].species.name], rep.guards.watches.has(home.id) and pack.all(func(b: Life.Being) -> bool: return b.dead or b.trail == 0.0 or b.hurt > 0))
	print("      guards %d before, %d now" % [ready, rep.guards.ready(home)])
	await picture("clash")
	# a bad name
	rep.guards.change(home, -90)
	rep.read_news()
	game._open_town(home, "inn")
	await create_timer(0.3).timeout
	check("shut out, but for work: %s" % [v.doors()], v.visible and v.service == "board" and "inn" not in v.doors())
	v._go("guards")
	await picture("shut")
	v.close()
	var low := rep.guards.standing(home)
	game.minutes += Renown.LONG * 1440
	check("anger fades: %d, then %d" % [low, rep.guards.standing(home)], rep.guards.standing(home) > low + 30)
	game._show_reputation()
	await picture("reputation_later")
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
