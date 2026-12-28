extends "res://tests/craft_walk.gd"
## Tames beasts by the pages of the game, gives them tasks, moves them to the pouch, and calls a familiar: godot --path godot -s tests/beast_walk.gd -- OUTPUT_DIRECTORY


func _being(key: String, level: int) -> Life.Being:
	var b := Life.Being.new()
	b.species = Dungeon.species(key)
	b.level = level
	return b


## Fights this creature until somebody has tamed it.
func _tame(key: String) -> Beast:
	game._begin_fight([_being(key, 2), _being(key, 2)], "A test!")
	var fight: Battle = game._fight.battle
	check("%s: it cannot be tamed while it is strong" % key, "tame" not in fight.verbs())
	check("%s: but there is a hint: %s" % [key, fight.tame_hint()], fight.tame_hint() != "")
	await picture("hint_" + key)
	for m: Monster in fight.enc.monsters.actors():
		m.hp = 1
	game._fight._do(func() -> Array: return [])
	await create_timer(0.3).timeout
	check("%s: worn down it can, %d %%" % [key, fight.tame_chance()], "tame" in fight.verbs() and fight.tame_chance() > 0)
	await picture("tame_" + key)
	for _round in range(30):
		for h: Hero in game.party.members:
			h.hp = h.max_hp
		if fight.state() != Battle.ONGOING:
			break
		if "tame" in fight.verbs() and fight.enc.tamed.is_empty():
			await press(KEY_T)
			if fight.pending:
				await press(KEY_1)
		else:
			await press(KEY_F if fight.enc.tamed else KEY_P)
			if fight.pending:
				await press(KEY_1)
	check("%s: the fight is over and the beast is here (%s)" % [key, fight.state()], fight.enc.joined.size() >= 1)
	await picture("joined_" + key)
	print("      ", fight.spoils())
	game._leave_fight()
	for b: Beast in fight.enc.joined.slice(1):               # two heroes may have spoken to two of them at once
		game.party.set_free(b)
	return fight.enc.joined[0]


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._grace = 1000
	var party: Party = game.party
	await press(KEY_K)
	check("K tells about beasts", game._scroll.visible)
	await picture("none")
	await press(KEY_ESCAPE)
	for h: Hero in party.members:
		h.rise_to(5)
		h.hp = h.max_hp
	var wolf: Beast = await _tame("wolf")
	var h: Hero = party.members.filter(func(m: Hero) -> bool: return wolf in m.companions)[0]
	check("the wolf is bound to %s: %s" % [h.name, wolf.words()], party.members.size() == 6 and wolf.level == h.level and wolf.task == "counter")
	await press(KEY_K)
	await picture("list")
	await press(KEY_ESCAPE)
	game._show_beasts(h)
	await _tap(wolf.name, game._scroll)
	await picture("wolf")
	check("another task", await _tap("Guard", game._scroll) and wolf.task == "guard")
	check("an art", await _tap("Iron Hide", game._scroll) and wolf.arts.get("iron_hide", 0) == 1)
	h.gain_xp(1000000, false)
	h.rise_to(8)
	h.give(Rules.item(Companion.essence(wolf).key), 8)
	var purses := party.members.map(func(m: Hero) -> int: return m.gold)
	for m: Hero in party.members:
		m.gold = 0
	check("without gold no ritual: %s" % Companion.obstacle(wolf, h, party), "gold" in Companion.obstacle(wolf, h, party))
	for i in range(purses.size()):
		party.members[i].gold = purses[i] + 100
	check("fed: %s" % Companion.obstacle(wolf, h, party), Companion.obstacle(wolf, h, party) == "")
	game._show_beasts(h)
	await _tap(wolf.name, game._scroll)
	await picture("raise")
	check("the bond rises", await _tap("Raise the bond", game._scroll) and wolf.soul == 2 and wolf.taken == 0 and Purse.total(party) == purses.reduce(func(a: int, b: int) -> int: return a + b, 0) + 600 - Bonds.RITUAL[0])
	game._scroll.close()
	var ev := []
	Companion.hurt(wolf, h, 1000, ev)
	check("beaten, it rests: %s | %s" % [ev[0].text, Companion.state(wolf)], wolf.rests == 2880 and Companion.awake(h).is_empty())
	game._show_beasts(h)
	await _tap(wolf.name, game._scroll)
	await picture("resting")
	game._scroll.close()
	game._save()
	var again: Hero = Party.from_list(game._load().party).members.filter(func(m: Hero) -> bool: return m.companions.size() > 0)[0]
	check("saved", again.companions[0].words() == wolf.words() and again.companions[0].rests == wolf.rests and again.companions[0].soul == 2 and again.companions[0].task == "guard")
	Companion.pass_time(party, 2880)
	check("and it is back", Companion.awake(h) == [wolf] and wolf.hp == wolf.max_hp)
	wolf.soul = 5
	Companion.hurt(wolf, h, 1000, ev)
	Companion.pass_time(party, 100000)
	check("a strong one needs medicine: " + Companion.state(wolf), Companion.awake(h).is_empty())
	h.give(Rules.item(Companion.MEDICINE[5]))
	Companion.treat(wolf, party)
	Companion.pass_time(party, 10)
	check("with it, it is well", Companion.awake(h) == [wolf])
	wolf.soul = 2
	party.unbind(h, wolf)
	check("in the pouch", party.pouch == [wolf] and h.companions.is_empty())
	party.bind(wolf, h)
	var mage: Hero = party.members.filter(func(m: Hero) -> bool: return Familiar.is_mage(m) and m != h)[0]      # the wolf stays with its hero
	for c: Beast in mage.companions.duplicate():
		party.set_free(c)
	mage.bounds = {}
	mage.skills.fire_magic = 40
	mage.give(Rules.item(Rules.table("grades")[0].essence), 9)
	game._show_beasts(mage)
	await picture("bonds_mage")
	await _tap("One more bond", game._scroll)
	await picture("call")
	check("a familiar comes", await _tap("Salamander", game._scroll) and mage.companions[0] is Familiar)
	await picture("familiar")
	game._scroll.close()
	print("      ", mage.companions[0].words(), ", ", mage.companions[0].max_hp, " life")
	game._heroes.open(party.members.find(mage))
	await picture("sheet")
	game._heroes.close()
	for task: String in Companion.BEASTS + Companion.FAMILIARS:
		_measure(party, h, mage, task)
	game._begin_fight([_being("wolf", 8), _being("wolf", 8), _being("wolf", 8)], "A test!")
	await picture("fight")
	print("all well" if bad == 0 else "%d wrong" % bad)
	quit(bad)


## Does each task do something in a real fight?
func _measure(party: Party, h: Hero, mage: Hero, task: String) -> void:
	var said := {}
	for seed_ in range(12):
		var p := Party.from_list(JSON.parse_string(JSON.stringify(party.to_list())))
		var front: Hero = p.members.filter(func(m: Hero) -> bool: return m.name == h.name)[0]      # whoever stands in the back is hardly hit
		for m: Hero in p.members:
			if m.place == 0:
				m.place = front.place
		front.place = 0
		for m: Hero in p.members:
			m.hp = m.max_hp
			if m.companions:
				m.companions[0].rests = 0
				m.companions[0].hp = m.companions[0].max_hp
				if (m.name == mage.name) == (task in Companion.FAMILIARS) and (m.name in [mage.name, h.name]):
					m.companions[0].task = task
		var e := Encounter.against(p, [[Dungeon.species("orc"), 8, ""], [Dungeon.species("orc"), 8, ""], [Dungeon.species("orc"), 8, ""], [Dungeon.species("fire_elemental"), 8, ""]], seed_)
		for _r in range(12):
			for x: FightEvent in e.play():
				for m: Hero in p.members:
					if m.companions and m.companions[0].task == task and x.text.begins_with(m.companions[0].name):
						said[x.text] = true
	if task == "ward":                                      # few foes of this place know magic
		var ev := []
		mage.companions[0].task = task
		Companion.new_round(mage)
		check("ward: half of a spell of 20 is left", Companion.share(mage, 20, "ward", ev) == 10 and ev.size() == 1 and Companion.share(mage, 20, "ward", ev) == 20)
		return
	check("%s: %s" % [task, said.keys().slice(0, 2)], not said.is_empty())
