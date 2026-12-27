extends "res://tests/walk.gd"
## Tames beasts by the pages of the game, and moves them between party and pouch: godot --path godot -s tests/beast_walk.gd -- OUTPUT_DIRECTORY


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
	check("the party is full, so the wolf rests in the pouch: %s" % wolf.words(), wolf in party.pouch and wolf.level == 2)
	await press(KEY_T)
	var v: ServiceView = game._service
	check("at the inn", v.visible and v.service == "inn")
	var stays: Hero = party.members[5]
	for b in v._choices:
		if b.get_child(0).find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text == "Leave %s here" % stays.name):
			b.pressed.emit()
			break
	await create_timer(0.4).timeout
	check("a hero stays there", stays in party.waiting and party.members.size() == 5)
	v._roll.scroll_vertical = 10000
	await picture("inn")
	await press(KEY_ESCAPE)
	await press(KEY_K)
	await picture("list")
	await press(KEY_ESCAPE)
	game._show_beast(wolf)
	await picture("wolf")
	game._scroll.close()
	game._change_beast(func() -> bool: return party.call_out(wolf), "out")
	check("the wolf walks along", wolf in party.members and party.pouch.is_empty())
	game._show_beast(wolf)
	await picture("wolf_out")
	game._scroll.close()
	game._save()
	var saved: Dictionary = game._load()
	check("all are saved", saved.waiting.size() == 1 and Hero.from_dict(saved.waiting[0]).name == stays.name and saved.party.size() == 6)
	var fox: Beast = await _tame("fox")
	check("the fox rests in the pouch", fox in party.pouch)
	game._change_beast(func() -> bool: return party.call_out(fox, wolf), "changed")
	check("they have changed places", fox in party.members and wolf in party.pouch)
	game._save()
	saved = game._load()
	var again: Hero = Hero.from_dict(saved.pouch[0])
	check("the pouch is saved", again is Beast and again.words() == wolf.words())
	party.set_free(fox)
	check("fetching the hero", party.fetch(stays) and party.waiting.is_empty() and party.members.size() == 6)
	var dire: Dictionary = Dungeon.species("dire_wolf") if Tables.of("dire").species.any(func(s: Dictionary) -> bool: return s.key == "dire_wolf") else {}
	if dire:
		var m := Monster.spawn(Monster.template_of(dire, 5, ""), PyRandom.new(1))
		m.hp = 1
		var p: Hero = party.members[0]
		check("a dire wolf is of the blood of wolves, and shy: %d %%" % Beast.chance(p, m), Beast.tame_kind(m).key == "wolf")
	print("all well" if bad == 0 else "%d wrong" % bad)
	quit(bad)
