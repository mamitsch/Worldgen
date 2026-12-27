extends "res://tests/walk.gd"
## Small things: waiting, a warning before a night with poison, passing on and leaving things, where the next master lives, the ruined halls of a
## city below a mountain, and creatures that stay wounded over a save: godot --path godot -s tests/last_walk.gd -- OUTPUT_DIRECTORY


func _press(code: int, letter: String = "") -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code as Key
		e.physical_keycode = code as Key
		e.unicode = letter.unicode_at(0) if letter else 0
		e.pressed = down
		Input.parse_input_event(e)
		await process_frame


func _buttons(under: Node) -> Array:
	return under.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.is_visible_in_tree())


func _choose(text: String) -> bool:
	for b: Button in _buttons(game._scroll):
		if text in b.text:
			b.pressed.emit()
			await create_timer(0.2).timeout
			return true
	print("      no button ", text, " among ", _buttons(game._scroll).map(func(b: Button) -> String: return b.text))
	return false


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var h: Hero = game.party.members[0]
	var o: Hero = game.party.members[1]
	var was: int = game.minutes
	await _press(KEY_PERIOD, ".")
	check("ten minutes go by", game.minutes >= was + 10 and game._log.any(func(t: String) -> bool: return "waits a while" in t))

	h.hp = 1
	h.add_condition("poisoned", 400)
	game._camp()
	await create_timer(0.3).timeout
	await picture("l0_warning")
	check("a night with poison is warned of", game._scroll.visible and not game._busy)
	await _choose("Not now")
	check("and can be put off", not game._scroll.visible and not game._busy)
	h.cure("poisoned")
	h.hp = h.max_hp

	var view: PartyView = game._heroes
	var stuff: Array = ["copper_ore", "iron_ore", "coal"].map(func(k: String) -> Dictionary: return Rules.item(k))
	for it: Dictionary in stuff:
		h.give(it, 5)
	var had: int = o.count(stuff[0].key)
	view.page = 0
	view.open(0)
	view._parting(Vector2(500, 300), h, stuff[0], h.count(stuff[0].key))
	await create_timer(0.3).timeout
	await picture("l1_menu")
	await _choose("Pass 1 of them on")
	await _choose(o.name)
	check("one piece goes over", o.count(stuff[0].key) == had + 1 and h.count(stuff[0].key) == 4)
	view._parting(Vector2(500, 300), h, stuff[1], 5)
	await _choose("Leave all 5 here")
	check("five lie on the ground", h.count(stuff[1].key) == 0 and game._piles.here(game._spot(game.land.party)).any(func(r: Array) -> bool: return r[0].key == stuff[1].key and r[1] == 5))
	view._parting(Vector2(500, 300), h, {}, 0)
	await _choose("Leave them all here")
	check("all materials can be left at once", stuff.all(func(i: Dictionary) -> bool: return h.count(i.key) == 0))
	await create_timer(0.3).timeout
	await picture("l2_gear")

	h.rise_to(40)
	h.realm = Realms.TOP
	for tier: String in ["trainer", "trial"]:
		var said := ""
		for s: Dictionary in Rules.table("skills"):
			for p: Dictionary in Rules.table("paths"):
				if s.key in p.skills:
					h.path = p.key
			if h.may_learn(s.key):
				for t in range(2, Rules.table("tiers").size()):
					h.skills[s.key] = 0
					h.tiers[s.key] = t
					h.skills[s.key] = h.skill_ceiling(s.key)
					h.skill_points = 99
					if h.tier_obstacle(s.key) == "needs a " + tier and said == "":
						said = s.name + ":" + game._way_up(h, s.key)
				h.skills[s.key] = 1
				h.tiers[s.key] = 0
		print("      ", said)
		check("where the next %s is" % tier, said.length() > 30)
	view.close()

	await _wounds()
	await _ruin()


## A wounded pack on the trail of the party is still both after the game was left.
func _wounds() -> void:
	while game._life.beings.is_empty() or game._life.busy():
		await process_frame
	var b: Life.Being = game._life.beings[0]
	var uid := b.uid
	b.hurt = 0.4
	b.trail = game.minutes + 500.0
	b.lessons[game.party.members[1]] = 2
	var at := Vector2i(b.x, b.y)
	game._save()
	var saved: Dictionary = game._load()
	check("the save tells of it", saved.marks.has(str(uid)))
	game._make(int(saved.seed), int(saved.side), saved)
	await calm()
	for _k in range(400):
		if game._life.beings.any(func(c: Life.Being) -> bool: return c.uid == uid):
			break
		await process_frame
	var back: Array = game._life.beings.filter(func(c: Life.Being) -> bool: return c.uid == uid)
	check("it is there once", back.size() == 1)
	if back:
		var c: Life.Being = back[0]
		print("      hurt %.2f, %s from where it was" % [c.hurt, Vector2i(c.x, c.y) - at])
		check("wounded, on the trail and known", c.hurt > 0.35 and c.trail > game.minutes and c.lessons.get(game.party.members[1], 0) == 2)


func _ruin() -> void:
	game._make(3, 65, {"party": game.party.to_list(), "fed": 0, "x": -1, "edition": World.EDITION})
	await calm()
	var w: World = game.world
	var found := w.sites.filter(func(s: Records.Site) -> bool: return s.kind == "ruin" and Halls.has(w, s))
	check("a city below a mountain has fallen", found.size() > 0)
	if found.is_empty():
		return
	var s: Records.Site = found[0]
	print("      ", s.name, ", once ", s.original_kind)
	var gate := Halls.gate_of(s)
	game.land.enter(w, gate + Vector2i(0, 6))
	game._bring_to_life()
	game._arrive()
	game.land.zoom = 28
	await create_timer(2.0).timeout
	await picture("l3_gate")
	game._tell_stairs()
	print("      ", game._log.slice(-2))
	for h: Hero in game.party.members:
		h.rise_to(12)
		h.hp = h.max_hp
	for k in range(6):
		if game.land.depth == 0 and not game._busy:
			game._step(Vector2i.UP)
			await create_timer(0.1).timeout
	await calm()
	check("walking into the gate leads down", game.land.depth == 1)
	check("nobody guards it, and it is dark", not game._in_city() and game.land.sight > 0)
	await create_timer(2.0).timeout
	await picture("l4_ruin")
	print("      ", game._place.text.replace("\n", " / "))
	for k in range(40):
		game._live(1 << 40)
		await process_frame
	print("      ", game._caves.beings.size(), " creatures: ", game._caves.beings.map(func(b: Life.Being) -> String: return b.species.key))
	check("something lives there", game._caves.beings.size() > 0)
	var e: Vector3i = game._book.stair(s)
	check("the stair to its dungeon is inside", e.z == 1)
	game.land.zoom = 10
	game.land.enter(w, Vector2i(e.x, e.y + 1), 1)
	game._arrive()
	check("and within reach there", game._stair_site == s)
	game.land.sight = 0.0
	await create_timer(4.0).timeout
	await picture("l5_wide")
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
