extends "res://tests/target_walk.gd"
## Treasures of the crafts, late weapons and the own Dao: godot --path godot -s tests/tool_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var party: Party = game.party
	for of: String in Treasure.TOOLS:
		var h: Hero = party.members[0]
		var it := Rules.item("fate_tool_%s_3" % of)
		h.skills.erase(of)
		check("%s needs the craft: %s" % [it.name, Treasure.unsuited(h, it)], Treasure.unsuited(h, it) != "")
		h.skills[of] = 40
		check("and suits then", Treasure.unsuited(h, it) == "")
		h.inventory.append(it)
		check("loose it gives nothing", Treasure.helps(h, of) == 0)
		h.bounds = {Treasure.stem(it): 3}
		check("bound it does: %s" % it.about, Treasure.helps(h, of) == 3)
		check("it can be raised: %s, %s" % [Treasure.needs(it), Treasure.next(it).about], Treasure.craft(it) == "enchanting")
		h.level = 40
		var tried := false
		for r: Crafts.Recipe in Crafts.recipes(of):
			var with := Crafts.outlook(party, h, r).chance as int
			h.bounds = {}
			var alone := Crafts.outlook(party, h, r).chance as int
			h.bounds = {Treasure.stem(it): 3}
			if with != mini(100, alone + 15 * int(alone > 0)):
				check("%s: %d with, %d alone" % [r.name, with, alone], false)
			tried = tried or with == alone + 15
		check("fifteen percent more", tried)
		h.inventory.erase(it)
		h.bounds = {}
	# how good are the pieces?
	var smith: Hero = party.members[0]
	smith.skills.smithing = 60
	for bond: int in [0, 1, 3, 5, 7]:
		smith.bounds = {"fate_tool_smithing": bond} if bond else {}
		smith.inventory = smith.inventory.filter(func(i: Dictionary) -> bool: return i.kind != "tool")
		if bond:
			smith.inventory.append(Rules.item("fate_tool_smithing_%d" % bond))
		var r: Crafts.Recipe = Records.smallest(Crafts.recipes("smithing").filter(func(x: Crafts.Recipe) -> bool: return x.gear), func(x: Crafts.Recipe) -> int: return absi(x.difficulty() - 50))
		var got := [0, 0, 0, 0]
		var failed := 0
		for k in range(400):
			for n: Array in r.needs:
				for key: String in Crafts.serves(n[0]).slice(0, 1):
					smith.give(Rules.item(key), n[1])
			var bag := smith.inventory.duplicate()
			var w := Crafts.craft(party, smith, r, Lattice.rng(["tool", k]), null, true, false, smith)
			if w.ok:
				got[Crafts.parts(w.item).quality] += 1
			else:
				failed += 1
			smith.inventory = bag.filter(func(i: Dictionary) -> bool: return i.kind == "tool")
			smith.skills.smithing = 60
		print("      %s, bond %d: %d failed, plain/fine/superior/masterwork %s of 400" % [r.name, bond, failed, got])
	# found
	var kinds := {}
	for h: Hero in party.members:
		h.bounds = {}
		h.inventory.clear()
	for k in range(400):
		var it := Treasure.found(party, Lattice.rng(["found", k]))
		kinds[it.kind] = kinds.get(it.kind, 0) + 1
	check("about a quarter of what is found is for a craft: %s" % [kinds], kinds.get("tool", 0) in range(70, 130))
	# weapons
	for s in range(1, 8):
		var it := Rules.item("fate_sword_fire_%d" % s)
		print("      bond %d: %s" % [s, it.about])
	# the own Dao
	var own := Hero.create("Test", "human", "fighter", {"sex": "male", "seed": 5})
	own.path = "blade"
	own.minor = []
	for bond: int in [0, 1, 4, 7]:
		own.equipment.weapon = Rules.item("fate_sword_fire_%d" % bond) if bond else Rules.item("long_sword")
		own.bounds = {"fate_sword_fire": bond} if bond else {}
		own.rise_to(20)
		var rng := Lattice.rng(["dao"])
		var blows := 0
		own.skills.sword = 20
		while own.skill("sword") < 40 and blows < 100000:
			own.use_skill("sword", rng)
			blows += 1
		print("      sword from 20 to 40 with bond %d: %d blows, pace %.1f" % [bond, blows, Treasure.pace(own, "sword")])
	own.path = "wind"
	check("not in another Dao", Treasure.pace(own, "sword") == 1.0)
	own.path = "blade"
	check("nor for another weapon", Treasure.pace(own, "mace_flail") == 1.0)
	own.skills.sword = own.skill_ceiling("sword")
	check("and it passes no trial", not range(500).any(func(_k: int) -> bool: return own.use_skill("sword", Lattice.rng([_k]))))
	# as the player sees it
	var h: Hero = party.members[0]
	h.skills.brewing = 40
	h.skills.smithing = 0
	h.realm = 5
	h.inventory.append(Rules.item("fate_tool_brewing_5"))
	h.bounds = {"fate_tool_brewing": 5}
	check("from bond 5 on the cauldron flies at its side", Treasure.release(h) and Treasure.sides(h).size() == 1 and Treasure.helps(h, "brewing") == 5)
	game._show_party() if game.has_method("_show_party") else await press(KEY_V)
	await picture("sheet")
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
