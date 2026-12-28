extends "res://tests/craft_walk.gd"
## Treasures of fate are fed and raised: godot --path godot -s tests/treasure_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	# how it goes for heroes who always wear theirs
	for cls: String in ["fighter", "mage", "lord"]:
		var h := Hero.create("Test", "human", cls, {"sex": "male", "seed": 5})
		var alone := Hero.create("Test", "human", cls, {"sex": "male", "seed": 5})
		h.equipment.accessory = Rules.item("fate_pearl_fire_1")
		h.bounds = {"fate_pearl_fire": 1}
		var at := []
		var total := 0
		while h.level < 49:
			var step: int = maxi(1, (h.xp_for(h.level + 1) - h.xp_for(h.level)) / 12)
			total += step
			h.gain_xp(step)
			h.realm = Realms.at(h.level)
			alone.gain_xp(step)
			var it: Dictionary = h.equipment.accessory
			if Treasure.shape(it) < Treasure.TOP and Treasure.sated(h, it) and h.level >= Treasure.level(it):
				at.append(h.level)
				h.equipment.accessory = Treasure.next(it)
				h.bounds.fate_pearl_fire += 1
		check("%s: raised at levels %s, level 49 when one without a treasure is at %d" % [cls, at, alone.level], at.size() == 6 and range(6).all(func(i: int) -> bool: return at[i] <= Rules.table("growth")[i + 1] + 1) and alone.level in [49, 50])
	for key: String in ["fate_sword_fire_1", "fate_bow_wind_3", "fate_staff_fire_4", "fate_pearl_fire_2", "fate_ring_5", "fate_axe_metal_6"]:
		var it := Rules.item(key)
		print("      %s to shape %d: level %d, %d gold, %d days, %s, a master in %s" % [it.name, Treasure.shape(it) + 1, Treasure.level(it), Treasure.price(it), Treasure.days(it), Treasure.needs(it), [1, 2, 3].filter(func(t: int) -> bool: return Treasure.no_master(it, t) == "")])
	for people: String in ["dwarf", "elf", "yao", "human", "goblin"]:
		print("      %s: " % people, Crafts.ALL.map(func(c: String) -> Array: return [c] + [1, 2, 3].map(func(t: int) -> int: return Crafts.mastery(c, t, people))))
	check("every treasure can be raised to its last shape somewhere", ["sword_fire", "bow_fire", "pearl_fire", "ring"].all(func(k: String) -> bool: return Crafts.CRAFTS_OF.keys().any(func(p: String) -> bool: return Treasure.no_master(Rules.item("fate_%s_6" % k), 3, p) == "")))
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var v: CraftView = game._craft
	var party: Party = game.party
	var home: Records.Site = game.world.layout.site_in(game._tile())
	var h: Hero = party.members[0]
	h.equipment.weapon = Rules.item("fate_sword_fire_1")
	h.fed = {}
	h.bounds = {"fate_sword_fire": 1}
	h.gain_xp(100, false)
	check("at the limit of the realm it takes nothing", h.fed.is_empty() and h.xp == 100)
	h.xp = 0
	h.realm = 3
	h.gain_xp(100, false)
	check("bound it takes a twentieth: %s" % [h.fed], h.fed.fate_sword_fire_1 == 5 and h.xp == 95)
	h.unequip("weapon")
	h.gain_xp(100, false)
	check("in the pack too", h.fed.fate_sword_fire_1 == 10 and h.xp == 190)
	var other: Hero = party.members[1]
	other.bounds = {}
	other.realm = 2
	other.give(Rules.item("fate_ring_2"))
	other.gain_xp(100, false)
	check("what is bound to nobody takes nothing", other.fed.is_empty())
	game._open_sheet(1)
	check("the ring asks before it is bound", await _tap("Spatial Ring", game._heroes) and game._scroll.visible and other.bounds.is_empty())
	await picture("treasure_bond")
	check("bound for good", await _tap("Bind it", game._scroll) and other.bounds == {"fate_ring": 2} and Treasure.unfit(other, Rules.item("fate_pearl_fire_1")) != "")
	var d := Hero.from_dict(JSON.parse_string(JSON.stringify(other.to_dict())))
	check("the bond is kept", d.bounds == {"fate_ring": 2})
	game._heroes.close()
	var names := []
	for i in range(8):
		var it := Treasure.found(party, Lattice.rng(["t", i]))
		names.append(it.get("name", ""))
	check("treasures to be found: %s" % [names], "" not in names)
	var gifted := 0
	var free := 0
	for i in range(400):
		var f := Fate.roll(Lattice.rng(["gift", i]))
		if f.gift.get("kind") == "beast" or not f.gift.get("key") or Treasure.shape(Rules.item(f.gift.key)) == 0:
			continue
		var sex: Variant = Rules.entry("classes", f.advice()).sex
		var made: Hero = f.create("Test", f.advice(), f.arrange(f.advice()), sex if sex else "male", i)[0]
		if made:
			gifted += 1
			free += int(made.bounds.is_empty())
	check("%d of 400 rolls with a treasure, %d not bound at once" % [gifted, free], gifted > 40 and free < gifted / 2)
	game._open_sheet(0)
	game._heroes.close()
	h.equip(Rules.item("fate_sword_fire_1"))
	game._open_sheet(0)
	await picture("treasure_sheet")
	game._heroes.close()
	h.level = 8
	h.highest_level = 8
	h.xp = 0
	h.gain_xp(200000, false)
	check("sated, and the party is told: %s" % [h.news], h.news.size() == 1 and Treasure.sated(h, h.equipment.weapon) and h.xp == 200000 - Treasure.need(h, h.equipment.weapon) + 10)
	h.gold = 5000
	v.place = {"name": home.name, "tier": 3, "id": home.id}
	v.open(party, v.place)
	v.turn(CraftView.RAISE)
	await picture("treasure_list")
	check("lacks the materials", await _tap("Red Ember", v) and game._scroll.visible)
	await picture("treasure_lacks")
	check("so it cannot be left", not await _tap("Leave it", game._scroll))
	game._scroll.close()
	for n: Array in Treasure.needs(h.equipment.weapon):
		h.give(Rules.item(n[0]), n[1])
	v.again()
	await _tap("Red Ember", v)
	await picture("treasure_look")
	var gold := Purse.total(party)
	check("left with the master", await _tap("Leave it", game._scroll) and party.raising.size() == 1 and h.equipment.weapon == null and Purse.total(party) == gold - 320 - Bonds.ritual(h, 1))
	print("      ", v._note.text)
	await picture("treasure_left")
	await _tap("Red Ember", v)
	check("not done yet: %s" % v._note.text, party.raising.size() == 1)
	game._save()
	check("kept in a saved journey", Rules.whole(game._load().raising) == party.raising)
	game.minutes += 24 * 60
	v.show_page()
	check("fetched", await _tap("Red Ember", v) and party.raising.is_empty() and h.equipment.weapon != null and h.equipment.weapon.key == "fate_sword_fire_2")
	print("      ", v._note.text)
	await picture("treasure_back")
	check("hungry again", not Treasure.sated(h, h.equipment.weapon))
	v.close()
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
