extends "res://tests/target_walk.gd"
## What the playtest of 2026-12-28 found, played: godot --path godot -s tests/played_walk.gd -- OUTPUT_DIRECTORY


func _inside(b: Control, of: Control) -> bool:
	return of.get_global_rect().grow(1).encloses(b.get_global_rect())


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	await _device("tablet")
	var party: Party = game.party
	# a creature right beside the party after the journey was left and taken up again
	game._save()
	game._again()
	await calm()
	party = game.party
	check("the creatures know where the party stands after a journey is taken up again", game._life.party == game._on_map(game.land.party))
	var one := Life.Being.new()
	one.uid = 987654
	one.species = Dungeon.species("wolf")
	one.level = 1
	one.aspect = ""
	one.group = "test"
	var beside: Vector2i = game._on_map(game.land.party + Vector2i(1, 0))
	one.x = beside.x
	one.y = beside.y
	game._life.beings.append(one)
	game._life.party = Vector2i.ZERO
	game._attack()
	await calm()
	check("F attacks it", game._fight.battle != null)
	if game._fight.battle:
		game._fight.close()
	# the orders of a fight on a tablet and a desk
	var v: FightView = game._fight
	for h: Hero in party.members:
		h.rise_to(6)
		Minor.decide(h)
		h.hp = h.max_hp
	var archer: Hero = party.members[0]
	var bow: Dictionary = Rules.items().filter(func(it: Dictionary) -> bool: return it.kind == "weapon" and it.ammo == "arrow" and it.hands == 2)[0]
	for d: String in ["tablet", "desk"]:
		await _device(d)
		var b := Battle.new(party, [_shape("orc", 5), _shape("orc", 5), _shape("wolf", 5)], 4)
		v.begin(b, "grassland", false, "Grassland, morning", "They come over the hill.")
		await shot("played_orders")
		check("%s: the whole second row can be seen" % d, ["Parry", "Run", "Back", "All fight", "All run"].all(func(t: String) -> bool: return _press_order(t) != null and _inside(_press_order(t), v._orders_roll)))
		v._would.assign(party.members)                      # a spell for the whole party under the finger, while the foes are drawn
		v._stage.queue_redraw()
		await shot("played_ring")
		check("a ring around heroes has no place for foes", b.groups()[0].members[0] not in v._would and party.members[0] in v._would)
		v.close()
	archer.equipment.offhand = null
	archer.equipment.weapon = bow
	archer.ammo.clear()
	archer.give(Rules.item("dagger"))
	var b := Battle.new(party, [_shape("orc", 5)], 4)
	check("without arrows it says what to do: %s" % b.bars("fight", b.groups()[0].members[0]), archer.name in b.bars("fight", b.groups()[0].members[0]))
	# of a pack only the wolf that is worn down can be tamed
	b = Battle.new(party, [_shape("wolf", 5), _shape("wolf", 5)], 4)
	var pack: Array = b.groups()[0].members
	pack[0].hp = 1
	check("the worn down wolf can be tamed, the other one not: %s" % b.bars("tame", pack[1]), b.bars("tame", pack[0]) == "" and b.bars("tame", pack[1]) not in ["", null])
	# long pages are as high as what is on them, as far as there is room
	await _device("tablet")
	game._scroll.tell("A long way", range(3).map(func(k: int) -> Array: return ["Day %d" % k, "A road through the hills, with a word about everything that may be met on it. ".repeat(3)]))
	await create_timer(0.8).timeout
	var page: ScrollContainer = game._scroll._page
	check("nothing is cut off while there is room: %d of %d" % [page.size.y, game._scroll._rows.get_combined_minimum_size().y], page.size.y >= minf(game._scroll._rows.get_combined_minimum_size().y, game._scroll.size.y - 90) - 1)
	await shot("played_page")
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
