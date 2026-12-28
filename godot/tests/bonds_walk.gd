extends "res://tests/craft_walk.gd"
## Several bonds of one soul, their settings, and commanding them in a fight: godot --path godot -s tests/bonds_walk.gd -- OUTPUT_DIRECTORY


func _being(key: String, level: int) -> Life.Being:
	var b := Life.Being.new()
	b.species = Dungeon.species(key)
	b.level = level
	return b


func _beast(h: Hero, key: String, task: String) -> Beast:
	var b := Beast.make(key, h.name, h.companions.size() + 1)
	Companion.give(h, b)
	b.task = task
	return b


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._grace = 1000
	var party: Party = game.party
	for m: Hero in party.members:
		m.bounds = {}
		m.companions = []
	var h: Hero = party.members[0]
	for r in range(1, 8):
		h.realm = r
		check("realm %d: %s" % [r, Bonds.words(h)], Bonds.places(h) == (3 if r == 7 else 2 if r > 3 else 1))
	h.realm = 1
	var tortoise := Beast.make("tortoise", h.name, 1)
	var wolf := Beast.make("wolf", h.name, 2)
	check("the first is bound, the second goes to the pouch", party.welcome(tortoise, h) and h.companions == [tortoise])
	for m: Hero in party.members.slice(1):
		m.bounds = {"fate_ring": 1}
	check("nobody has a place", party.welcome(wolf, h) and party.pouch == [wolf] and party.beast_room() == Party.POUCH - 1)
	var sword := Rules.item("fate_sword_fire_1")
	check("nor for a treasure: " + Treasure.unfit(h, sword), Treasure.unfit(h, sword) != "" and h.equip(sword) != "")
	check("but one can still be found", not Treasure.found(party, Lattice.rng(["t", 1])).is_empty())
	game._show_beasts()
	await picture("all")
	game._bonds._bind(wolf, h)
	await create_timer(0.3).timeout
	await picture("who_makes_room")
	check("one makes room", await _tap(tortoise.name, game._scroll) and h.companions == [wolf] and party.pouch == [tortoise])
	game._scroll.close()
	h.rise_to(12)
	h.realm = 4
	check("a second place", party.bind(tortoise, h) and h.companions.size() == 2)
	wolf.soul = 4
	wolf.taken = 0
	h.gain_xp(1000, false)
	check("at the limit of the realm it takes nothing: %s" % Companion.obstacle(wolf, h, party), wolf.taken == 0 and tortoise.taken == 67)
	check("two bonds: %s" % Bonds.slower_text(h), Bonds.ritual(h, 4) == Bonds.RITUAL[3] * 3 / 2)
	wolf.soul = 5
	party.unbind(h, wolf)
	check("too deep for the realm: " + Bonds.against(h, wolf), not party.bind(wolf, h))
	wolf.soul = 1
	party.bind(wolf, h)
	h.rise_to(40)
	h.realm = 7
	h.bounds = {"fate_sword_fire": 5}
	var blade := Rules.item("fate_sword_fire_5")
	h.give(blade)
	Treasure.release(h)
	check("three kinds at once: %s" % Bonds.words(h), Bonds.helpers(h).size() == 3 and not Bonds.room(h))
	game._show_beasts(h)
	await picture("three")
	check("the sword", await _tap(blade.name, game._scroll))
	await picture("sword")
	check("told to deflect", await _tap("Deflect", game._scroll) and Treasure.task(h, blade) == "deflect" and Treasure.blows(h).is_empty())
	game._scroll.close()
	var again := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept", again.companions.size() == 2 and again.bounds == h.bounds and Treasure.task(again, blade) == "deflect" and Treasure.sides(again).size() == 1)
	# one answer for a blow
	wolf.task = "guard"
	tortoise.task = "guard"
	var most := 0
	var who := {}
	for seed_ in range(12):
		for c: Beast in h.companions:
			c.hp = c.max_hp
			c.rests = 0
		h.hp = h.max_hp
		var e := Encounter.against(party, [[Dungeon.species("orc"), 20, ""], [Dungeon.species("orc"), 20, ""], [Dungeon.species("orc"), 20, ""]], seed_)
		for _r in range(4):
			var row := 0
			for x: FightEvent in e.play({h: Order.of(Order.DEFEND)}):
				if x.kind == "companion":
					row += 1
					who[x.text.get_slice(" ", 0) if "deflect" not in x.text else "sword"] = true
				elif x.kind == "hit":
					row = 0
				most = maxi(most, row)
	check("never two answers to a blow, all three answer: %s" % [who.keys()], most == 1 and who.size() == 3)
	# commanding
	for c: Beast in h.companions:
		c.hp = c.max_hp
		c.rests = 0
	for m: Hero in party.members:
		m.conditions.clear()
		m.hp = m.max_hp
	game._begin_fight([_being("wolf", 8), _being("wolf", 8), _being("wolf", 8)], "A test!")
	var fight: Battle = game._fight.battle
	check("it can command", "command" in fight.verbs())
	await picture("fight")
	await press(KEY_O)
	await picture("command")
	check("the wolf holds back", await _tap("%s: stay back" % wolf.name, game._fight) and fight.current() == 1 and wolf.task == "guard")
	check("others have nobody to command", "command" not in fight.verbs())
	await press(KEY_ENTER)
	check("told in its turn", wolf.task == "back")
	print("      ", Array(game._fight._tale.get_parsed_text().split("\n")).filter(func(t: String) -> bool: return "commands" in t))
	await picture("told")
	# several weapons
	h.companions = []
	h.settings = {}
	h.bounds = {"fate_sword_fire": 5, "fate_axe_metal": 5, "fate_bow_wind": 5}
	h.give(Rules.item("fate_axe_metal_5"))
	h.give(Rules.item("fate_bow_wind_5"))
	Treasure.release(h)
	check("three weapons strike along, each weaker: %s" % [Treasure.blows(h).map(func(b: Dictionary) -> Array: return [b.name, b.share])], Treasure.blows(h).size() == 3 and Treasure.blows(h)[2].share == 25)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
