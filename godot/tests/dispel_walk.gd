extends "res://tests/target_walk.gd"
## Barriers, formations and clouds of the foes, and heroes who dispel them: godot --path godot -s tests/dispel_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var titles := {}
	for s: Dictionary in Tables.of("fauna").species + Tables.of("fauna").deep:
		titles[s.key] = s.title
	for key: String in Dispel.WARDS.keys() + Dispel.CLOUDS.keys():
		if not titles.has(key):
			check("there is a " + key, false)
	print("      barriers: ", Words.listing(Dispel.WARDS.keys().map(func(k: String) -> String: return "%s (%s)" % [titles.get(k), Dispel.WARDS[k]])))
	print("      clouds: ", Words.listing(Dispel.CLOUDS.keys().map(func(k: String) -> String: return "%s (%s)" % [titles.get(k), Rules.entry("spells", Dispel.CLOUDS[k]).name])))
	var party: Party = game.party
	for h: Hero in party.members:
		h.rise_to(16)
		h.max_hp *= 4
		h.hp = h.max_hp
	var maker: Hero = party.members[0]
	maker.skills[Talismans.SKILL] = 60
	var v: FightView = game._fight
	var b := Battle.new(party, [_shape("ancient_lich", 16), _shape("bandit_lord", 16), _shape("gas_dragon", 16)], 4)
	var e := b.enc
	check("below Golden Core nobody can do it", not Monster.derive("bandit_lord", "", 11, ["outlaw"]).has("ward"))
	v.begin(b, "grassland", false, "Grassland, morning", "They are waiting.")
	check("nothing to dispel yet", "dispel" not in b.verbs())
	var foes := e.monsters.actors()
	var lich: Monster = foes.filter(func(m: Monster) -> bool: return m.template.key == "ancient_lich")[0]
	var lord: Monster = foes.filter(func(m: Monster) -> bool: return m.template.key == "bandit_lord")[0]
	var dragon: Monster = foes.filter(func(m: Monster) -> bool: return m.template.key == "gas_dragon")[0]
	e._ev = []
	e._lay(lich)
	check("a formation is only being laid", e.weaving and not e.shield)
	check("it can be dispelled before it closes", Dispel.open(e, maker).any(func(x: Array) -> bool: return x[0].kind == "formation"))
	Dispel.undo(e, Dispel.effects(e)[0])
	e._formation()
	check("and then it never closes", not e.shield)
	e._lay(lich)
	e._formation()
	check("or it closes", e.shield.left == Dispel.strength(16, "formation"))
	e.shield = {}
	e._lay(lord)
	var held: int = e.shield.left
	check("a talisman works at once: %d" % held, held > 0)
	var life := lich.hp
	check("it stops a blow", e._stop(maker, lich, 10) == 0 and e.shield.left == held - 10 and lich.hp == life)
	check("nobody is at arm's length", not e.contact(maker, foes[0]))
	check("and what the foes throw goes out", e._stop(lord, maker, 10) == 10)
	dragon.mana = 99
	e._act(dragon, Order.cast(Rules.entry("spells", "poison_gas"), 1, 0))
	check("a cloud lies over the party: %s" % [Dispel.effects(e).map(func(x: Dictionary) -> String: return x.name)], Dispel.effects(e).size() == 2)
	for d: String in ["desk", "phone"]:
		await _device(d)
		v._show()
		await shot("dispel")
		v._order("dispel")
		await shot("dispel_what")
		check("a list of two", v._list == "dispel")
		v._back()
	b.choose("dispel", "0")
	check("the order is given: %s" % [b.orders], b.orders[0][1].kind == Order.UNDO)
	var gone := 0
	var stays := 0
	var order: Order = b.orders[0][1]
	for _k in range(200):
		e.shield = {"left": 50, "most": 50, "level": 16}
		order.item = {"of": e.shield}
		e._ev = []
		e._undo(maker, b.orders[0][1])
		gone += int(not e.shield)
		stays += int(e._ev[0].text.contains("holds"))
	check("it works as often as it says: %d of 200, %d %%" % [gone, Dispel.chance(maker, {"kind": "barrier", "level": 16, "family": Talismans.FAMILY_OF_BARRIER})], absi(gone / 2 - Dispel.chance(maker, {"kind": "barrier", "level": 16, "family": Talismans.FAMILY_OF_BARRIER})) < 12)
	check("each failure is told", stays + gone == 200)
	e.shield = {}
	e.heroes.clouds.clear()
	e._ev = []
	e._undo(maker, b.orders[0][1])
	check("nothing left: %s" % e._ev[0].text, e._ev[0].text.contains("nothing left"))
	# whole fights
	var seen := {}
	for k in range(60):
		var p := Party.ready_made(k)
		for h: Hero in p.members:
			h.rise_to(18)
			h.hp = h.max_hp
			h.skills[Talismans.SKILL] = 40 if h == p.members[0] else 0
		var f := Encounter.against(p, [_wild(["ancient_lich", "bandit_lord", "gas_dragon", "demon_prince"][k % 4])], k)
		for x: FightEvent in f.run():
			for word: String in ["burns a talisman", "lays a formation", "closes. A barrier", "settles", "dispels", "but it holds", "used up"]:
				if x.text.contains(word):
					seen[word] = seen.get(word, 0) + 1
	print("      in 60 fights: ", seen)
	check("all of it happens in fights", seen.size() == 7)
	v.close()
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


func _wild(key: String) -> Array:
	for s: Dictionary in Tables.of("fauna").species + Tables.of("fauna").deep:
		if s.key == key:
			return [s, 18, ""]
	return []
