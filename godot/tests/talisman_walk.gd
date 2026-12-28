extends "res://tests/craft_walk.gd"
## Talismans, the barrier and the camp in a formation: godot --path godot -s tests/talisman_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	for it: Dictionary in Rules.items():
		if it.kind == "scroll":
			print("      ", it.name, ": ", it.about)
	_rules()
	_barrier()
	_camps()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	var who: Hero = party.members[0]
	who.rise_to(14)
	who.realm = 2                                             # the skill counts, not the realm
	who.skills.scribe = 45
	for k: String in ["scroll_heal_wounds", "scroll_bell_1", "scroll_lightning", "scroll_bell_3", Talismans.STONES, Talismans.STONES, "fibre", "fibre", "arcane_dust"]:
		who.give(Rules.item(k))
	game._camp()
	await picture("camp_question")
	check("camps are asked about", await _tap("In a formation", game._scroll))
	await calm()
	check("the stones are used", Talismans.stones(party) == 1 and party.fencing)
	if game._fight.visible:                                   # somebody came after all
		game._fight.visible = false
	await calm()
	game._begin_fight([Battle.Shape.new({"key": "troglodyte", "level": 12, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 12, "aspect": ""})], "To arms!")
	await create_timer(0.6).timeout
	var b: Battle = game._fight.battle
	check("the first hero can lay a formation", "lay" in b.verbs())
	game._fight._order("use")
	await picture("fight_talismans")
	game._fight._back()
	game._fight._order("lay")
	while b.current() > 0:
		game._fight._order("parry")
	await picture("fight_barrier")
	check("a barrier stands", not b.enc.barrier.is_empty())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))


func _hero(cls: String, level: int, realm: int, skill: int) -> Hero:
	var h := Hero.create("Test " + cls, "human", cls, {"sex": "male", "seed": 5})
	h.rise_to(level)
	h.realm = realm
	h.skills.scribe = skill
	return h


func _rules() -> void:
	var plain := _hero("fighter", 1, 1, 0)
	plain.element = ""
	var heal := Rules.item("scroll_heal_wounds")
	var fire := Rules.item("scroll_fireball")
	check("the first rank is for everybody", Talismans.handles(plain, heal))
	check("the second is not", not Talismans.handles(plain, fire))
	plain.skills.scribe = 15
	check("with the skill it is", Talismans.handles(plain, fire) and not Talismans.handles(plain, Rules.item("scroll_nuclear_blast")))
	plain.skills.scribe = 0
	plain.element = "fire"
	check("a root of Fire handles all fire talismans", Talismans.handles(plain, Rules.item("scroll_nuclear_blast")) and not Talismans.handles(plain, Rules.item("scroll_iceball")))
	var mage := _hero("mage", 1, 1, 0)
	mage.skills.fire_magic = 10
	check("so does who has learnt fire magic", Talismans.handles(mage, Rules.item("scroll_nuclear_blast")))
	var party := Party.new()
	party.add(plain)
	for k: String in ["fibre", "fibre", "arcane_dust"]:
		plain.give(Rules.item(k))
	plain.skills.scribe = 20
	var r := Crafts.recipe("scribe:scroll_heal_wounds")
	var look := Crafts.outlook(party, plain, r, false)
	check("a simple talisman can be drawn at Body Tempering: %d %%" % look.chance, look.obstacle == "")
	print("      ", Crafts.craft(party, plain, r, PyRandom.new(4), null, false).text)
	print("      hired: ", [1, 2, 3].map(func(t: int) -> Array: return [Crafts.mastery("scribe", t, "human"), Crafts.mastery("scribe", t, "elf")]))
	print("      at the magic shop: ", Shop.new("a", "magic", "Test", 2, 5, 1).stock.keys().filter(func(k: String) -> bool: return Rules.item(k).kind == "scroll" or k == Talismans.STONES))


func _barrier() -> void:
	for level: int in [6, 12, 20, 40]:
		var h := _hero("mage", level, Realms.at(level), 25)
		print("      level %d: a barrier stops %d for %d stamina, the hero has %d hp and %d stamina" % [level, Talismans.strength(h), Talismans.price(h), h.max_hp, h.max_stamina])
	var low := Party.new()
	low.add(_hero("mage", 5, 2, 14))
	low.members[0].give(Rules.item(Talismans.STONES))
	check("not below the skill for it", not Talismans.can_lay(low.members[0], low))
	low.members[0].skills.scribe = 15
	check("but in any realm with it", Talismans.can_lay(low.members[0], low))
	for how: String in ["none", "lay", "bell"]:
		var lost := 0
		var rounds := 0
		for n in range(40):
			var party := Party.new()
			var h := _hero("mage", 8, 3, 25)
			party.add(h)
			h.give(Rules.item(Talismans.STONES))
			h.give(Rules.item("scroll_bell_1"))
			var b := Battle.new(party, [Battle.Shape.new({"key": "troglodyte", "level": 6, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 6, "aspect": ""})], n)
			var said := []
			if how == "lay":
				said = b.choose("lay")
			elif how == "bell":
				said = b.choose("use", "scroll_bell_1")
			else:
				said = b.choose("parry")
			if n == 0:
				print("      ", how, ": ", said)
				if how == "bell":
					check("at once", b.enc.round_no == 1 and h.count("scroll_bell_1") == 0 and "\n".join(said).contains("barrier"))
				if how == "lay":
					check("the stones are gone, the barrier stands", h.count(Talismans.STONES) == 0 and b.enc.barrier.left == Talismans.strength(h))
					check("nobody is at arm's length", not b.enc.contact(h, b.enc.monsters.actors()[0]))
			while b.state() == Battle.ONGOING and rounds < (n + 1) * 5:
				b.choose("parry")
				rounds += 1
			lost += h.max_hp - h.hp
		print("      %s: %.1f of %d hp lost" % [how, lost / 40.0, _hero("mage", 8, 3, 25).max_hp])


func _camps() -> void:
	var party := Party.new()
	party.add(_hero("mage", 12, 4, 45))
	for _k in range(5):
		party.members[0].give(Rules.item(Talismans.STONES))
	check("a warden", Talismans.warden(party) == party.members[0])
	var came := [0, 0]
	for k in range(2):
		party.fencing = k == 1
		for n in range(400):
			while Talismans.stones(party) < 2:
				party.members[0].give(Rules.item(Talismans.STONES))
			var c := Camp.new(party, n * 1000, 8.0)
			c.fence()
			for _h in range(8):
				if c.disturbed(12, true, false, false):
					came[k] += 1
					break
	check("fewer come: %d and %d of 400 nights" % came, came[1] < came[0] / 2)
