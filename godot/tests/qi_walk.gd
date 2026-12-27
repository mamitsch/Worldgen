extends "res://tests/craft_walk.gd"
## Weapon qi, the Daos of humans and independent treasures: godot --path godot -s tests/qi_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	_qi()
	_minor()
	_treasures()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	for race: String in ["human", "dwarf"]:
		game._creation._choose("race", race)
		await picture("birth_" + race)
	game._creation.set_way(true)
	game._creation._fate.roll()
	await picture("birth_fate")
	game._creation.set_way(false)
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	var human := _hero("human", "fighter", 24, 5)
	human.name = "Wei"
	human.element = "fire"
	human.path = ""
	human.tiers.sword = 2
	human.place = 2
	party.members[2] = human
	game._heroes.page = PartyView.GROWTH
	game._heroes.open(2)
	await picture("growth_minor")
	check("a minor Dao is chosen on the page", await _tap("Sword", game._heroes) and human.minor == [["sword", false]])
	await picture("growth_widen")
	game._heroes.close()
	game._open_town(game.world.layout.site_in(game._tile()), "temple")
	await create_timer(0.4).timeout
	check("the temple has a shrine", await _tap("The shrine: Wei", game._service))
	await picture("shrine")
	check("a path is chosen", await _tap("Path of Blade", game._scroll) and human.path == "blade")
	await _tap("The shrine: Wei", game._service)
	await picture("shrine_second")
	check("a second element", await _tap("Second Dao: Wind", game._scroll) and human.second == ["wind"])
	await _tap("The shrine: Wei", game._service)
	check("a second path", await _tap("Second path: Shadow", game._scroll) and human.second == ["wind", "shadow"])
	game._service.close()
	await calm()
	game._begin_fight([Battle.Shape.new({"key": "troglodyte", "level": 12, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 12, "aspect": ""})], "To arms!")
	await create_timer(0.6).timeout
	while game._fight.battle.current() < 2:
		game._fight._order("parry")
	await picture("fight_qi")
	check("the third reaches them with a sword", "fight" in game._fight.battle.verbs())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))


func _hero(race: String, cls: String, level: int, realm: int) -> Hero:
	var h := Hero.create("Test", race, cls, {"sex": "male", "seed": 5})
	h.rise_to(level)
	h.realm = realm
	h.minor = []
	return h


func _fight(h: Hero, place: int, seed_: int) -> Battle:
	var party := Party.new()
	h.place = place
	party.add(h)
	h.place = place
	h.hp = h.max_hp
	h.stamina = h.max_stamina
	return Battle.new(party, [Battle.Shape.new({"key": "troglodyte", "level": 10, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 10, "aspect": ""})], seed_)


func _qi() -> void:
	for tier in range(4):
		var row := []
		for place: int in [0, 2, 4]:
			var h := _hero("dwarf", "fighter", 14, 4)
			h.skills.sword = [20, 45, 70, 95][tier]
			h.tiers.sword = tier
			var mate := _hero("dwarf", "fighter", 14, 4)
			var hurt := 0
			var cost := 0
			var reached := false
			for n in range(60):
				var party := Party.new()
				party.add(mate)
				party.add(h)
				mate.place = 0
				h.place = place if place else 1
				mate.hp = mate.max_hp
				h.hp = h.max_hp
				h.stamina = h.max_stamina
				var b := Battle.new(party, [Battle.Shape.new({"key": "troglodyte", "level": 14, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 14, "aspect": ""})], n)
				reached = not b.enc.options(h).attack_groups.is_empty()
				var before := 0
				for m: Actor in b.enc.monsters.actors():
					before += m.hp
				b.enc.play({mate: Order.of(Order.DEFEND), h: Order.of(Order.ATTACK, 0)})
				for m: Actor in b.enc.monsters.actors():
					before -= maxi(0, m.hp)
				hurt += before
				cost += h.max_stamina - h.stamina
			row.append("%s %.1f damage, %.1f stamina" % ["reaches" if reached else "no", hurt / 60.0, cost / 60.0])
			check("tier %d from place %d" % [tier, place + 1], reached == (place / 2 <= [0, 1, 2, 2][tier]))
		print("      tier %d from the front, the middle, the back: %s" % [tier, "; ".join(row)])


func _minor() -> void:
	check("only humans", Minor.options(_hero("dwarf", "fighter", 1, 1)).is_empty() and Minor.options(_hero("half_elf", "fighter", 1, 1)).is_empty())
	var h := _hero("human", "fighter", 1, 1)
	print("      ", Minor.options(h).map(func(o: Dictionary) -> String: return "%s: %s" % [o.name, o.text]))
	var was: Dictionary = h.attack_profiles()[0]
	check("a weapon", Minor.choose(h, h.equipment.weapon.skill))
	var now: Dictionary = h.attack_profiles()[0]
	check("hits better, harder", now.to_hit == was.to_hit + 10 and now.dice[2] == was.dice[2] + 1)
	check("one only", not Minor.choose(h, "hands_feet"))
	h.realm = 3
	check("widened at Foundation", Minor.choose(h, h.equipment.weapon.skill) and Minor.wide(h, h.equipment.weapon.skill) and Minor.left(h) == 0)
	h.realm = 5
	check("another at Nascent Soul", Minor.choose(h, "hands_feet"))
	var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
	check("kept", kept.minor == h.minor)
	var mage := _hero("human", "mage", 6, 3)
	var spell: String = mage.spells.keys().filter(func(k: String) -> bool: return Magic.hostile(Rules.entry("spells", k)))[0]
	check("a spell: %s" % spell, Minor.choose(mage, spell) and Minor.power(mage, Rules.entry("spells", spell)) == 1)
	var ev := Magic.cast(mage, Rules.entry("spells", "heal_wounds"), 1, [mage], PyRandom.new(1), true)
	check("other spells are as before", ev[0].amount == 1)


func _treasures() -> void:
	for key: String in ["fate_sword_fire", "fate_pearl_fire"]:
		var h := _hero("human", "fighter", 34, 6)
		h.element = "fire"
		h.equip(Rules.item("long_sword"))
		h.give(Rules.item(key + "_4"))
		check("%s binds" % key, h.equip(h.inventory[-1]) == "")
		var party := Party.new()
		party.add(h)
		for slot: String in h.equipment:
			if h.equipment[slot] and h.equipment[slot].key.begins_with(key):
				h.equipment[slot] = null
		var row := {"key": key + "_5", "site": 1, "where": "Test", "ready": 0, "owner": h.name}
		party.raising.append(row)
		print("      ", Treasure.fetch(party, row, 10).text)
		check("at its side", Treasure.sides(h).map(func(i: Dictionary) -> String: return i.key) == [key + "_5"] and not h.count(key + "_5"))
		var kept := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
		check("kept", Treasure.sides(kept).map(func(i: Dictionary) -> String: return i.key) == [key + "_5"])
		var seen := {}
		for n in range(12):
			for e: FightEvent in _fight(h, 0, n).enc.play({h: Order.of(Order.ATTACK, 0)}):
				if e.kind in ["along", "companion"] and not seen.has(e.kind):
					seen[e.kind] = e.text
		print("      ", seen)
		check("it helps", seen.has("along" if "sword" in key else "companion"))
