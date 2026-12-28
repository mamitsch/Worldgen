extends "res://tests/sizes.gd"
## Fights in which somebody is picked first, by taps and keys: godot --path godot -s tests/target_walk.gd -- OUTPUT_DIRECTORY


func _tap_at(at: Vector2) -> void:
	for down: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = MOUSE_BUTTON_LEFT
		e.position = root.get_final_transform() * at
		e.global_position = e.position
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(0.08).timeout


func _shape(key: String, level: int) -> Battle.Shape:
	return Battle.Shape.new({"key": key, "level": level, "aspect": ""})


func _press_order(verb: String) -> Button:
	for b: Button in game._fight._orders.find_children("*", "Button", true, false):
		if not b.is_queued_for_deletion() and b.text.begins_with(verb):
			return b
	return null


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	for h: Hero in party.members:
		h.rise_to(6)
		Minor.decide(h)
		h.hp = h.max_hp
		h.give(Rules.item("heal_potion"), 2)
	party.members[0].give(Rules.item("fire_bomb"))
	party.members[1].hp = 4
	var v: FightView = game._fight
	for d: String in ["desk", "phone", "phone_wide", "tablet"]:
		await _device(d)
		var b := Battle.new(party, [_shape("orc", 5), _shape("orc", 5), _shape("orc", 5), _shape("undead_kobold", 5), _shape("wolf", 5), _shape("wolf", 5)], 4)
		v.begin(b, "grassland", false, "Grassland, morning", "They come over the hill.")
		await shot("target")
		var first: Actor = v._aimed
		check("%s: a foe in reach is picked at the start: %s" % [d, first.name], first is Monster and b.bars("fight", first) == "")
		# another one of the same group, by a tap
		var g: Dictionary = b.group(b.place(first))
		var other: Actor = g.members[-1]
		await _tap_at(v._stage.global_position + v._spots[other].get_center())
		check("a tap picks another one: %s" % other.name, v._aimed == other and b.orders.is_empty())
		await _tap_at(v._stage.global_position + v._spots[other].get_center())
		check("a second tap attacks it", b.orders.size() == 1 and b.orders[0][1].target == other)
		check("the next hero has a foe, too", v._aimed is Monster and b.current() == 1)
		# somebody of the party
		v._tapped(1)
		await shot("target_self")
		check("orders for oneself", _press_order("Use") != null and _press_order("Switch") != null and _press_order("Attack") == null)
		v._tapped(0)
		await create_timer(0.2).timeout
		check("orders for a friend", _press_order("Use") != null and not _press_order("Use").disabled and _press_order("Inspect") == null)
		v._tapped(1)
		v._order("use")
		await shot("target_use")
		check("a potion for oneself", b.things_on(v._aimed).any(func(r: Array) -> bool: return r[0].key == "heal_potion" and r[1] == ""))
		v._do(b.choose.bind("use", "heal_potion", party.members[1]))
		check("goes to the one who is picked", b.orders[1][1].target == party.members[1])
		# the keys
		if d == "desk":
			var was: Actor = v._aimed
			await press(KEY_RIGHT)
			check("the arrows pick", v._aimed != was and v._aimed is Monster)
			await press(KEY_TAB)
			check("Tab to oneself", v._aimed == party.members[b.current()])
			await press(KEY_TAB)
			check("and back to the foe", v._aimed is Monster)
			await press(KEY_2)
			check("a number picks a group", v._aimed in b.groups()[1].members)
		while b.current() >= 0 and party.members[b.current()].spells.is_empty():
			v._order("parry")
		if b.current() >= 0 and b.orders:
			v._order("spell")
			await shot("target_spell")
			var h: Hero = party.members[b.current()]
			for r: Array in b.spells_on(v._aimed):
				print("      ", h.name, ": ", r[0].name, " / ", r[1], " / ", r[2])
			v._back()
		# someone falls before its turn
		var gone: Actor = b.groups()[0].members[0]
		var e: Encounter = b.enc
		var o := Order.of(Order.ATTACK, gone)
		gone.hp = 0
		gone.add_condition("dead", 1)
		e._ev = []
		e._turn_to(party.members[0], o)
		check("another foe of the same kind instead: %s" % [e._ev.map(func(x: FightEvent) -> String: return x.text)], o.target != gone and o.target in e.monsters.group_of(gone))
		for h: Hero in party.members:
			h.hp = h.max_hp
		party.members[1].hp = 4
		v.close()
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
