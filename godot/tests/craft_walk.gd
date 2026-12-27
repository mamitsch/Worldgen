extends "res://tests/repute_walk.gd"
## The workbench by the pages of the game: godot --path godot -s tests/craft_walk.gd -- OUTPUT_DIRECTORY


func _tap(text: String, in_: Node) -> bool:
	for b: Button in in_.find_children("*", "Button", true, false):
		if b.is_queued_for_deletion() or not b.is_visible_in_tree():
			continue
		if b.text.begins_with(text) or b.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text.begins_with(text)):
			b.pressed.emit()
			await create_timer(0.3).timeout
			return true
	return false


func _worked() -> void:
	for _k in range(400):
		await create_timer(0.1).timeout
		if not game._busy:
			return


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var v: CraftView = game._craft
	var party: Party = game.party
	var home: Records.Site = game.world.layout.site_in(game._tile())
	game._open_town(home, "inn")
	check("a way from the houses to the bench", await _tap("Workshop", game._service) and v.visible and not game._service.visible)
	print("      at ", v.place)
	var smith: Hero = party.members[0]
	for h: Hero in party.members:
		for c: String in Crafts.ALL:
			h.skills[c] = 60
		h.level = 20
		h.gold = 4000
	for t: Array in [["iron_ore", 12], ["coal", 10], ["healing_herb", 6], ["arcane_dust", 12], ["gemstone", 3]]:
		(smith if t[0] in ["iron_ore", "arcane_dust"] else party.members[4]).give(Rules.item(t[0]), t[1])      # no pack holds it all
	v.turn("brewing")
	await picture("craft_brew")
	var r := Crafts.recipe("brewing:heal_potion")
	var had := party.pieces("heal_potion")
	var clock: int = game.minutes
	check("a page about the work", await _tap(r.name, v) and game._scroll.visible)
	await picture("craft_look")
	check("made", await _tap("Make it", game._scroll))
	await _worked()
	print("      ", v._note.text)
	check("a potion, and %d minutes gone" % (game.minutes - clock), party.pieces("heal_potion") == had + 1 and game.minutes == clock + r.minutes and v.visible)
	check("its worth is remembered", party.made_worth("heal_potion").size() == 1)
	# gear, for somebody
	v.place = {"name": home.name, "tier": 2}                       # as in a town
	v.turn("smithing")
	await picture("craft_smith")
	v._show(3)
	await picture("craft_star_iron")
	v._show(1)
	var sword := Crafts.recipe("smithing:short_sword:1")
	check("a sword", await _tap(sword.name, v) and await _tap("Make it", game._scroll))
	await create_timer(0.3).timeout
	await picture("craft_whom")
	check("asked for whom", await _tap(smith.name, game._scroll))
	await _worked()
	print("      ", v._note.text)
	var made := smith.inventory.filter(func(i: Dictionary) -> bool: return i.key.begins_with("short_sword"))
	check("it is in the right pack", made.size() > 0 and Crafts.held(party, "iron_ore") < 12)
	# enchanted
	v.turn("enchanting")
	await picture("craft_pieces")
	var t: Crafts.Target = Crafts.targets(party).filter(func(o: Crafts.Target) -> bool: return o.owner == smith and o.slot == "weapon" and Crafts.changes(o.item).size() > 0)[0]
	v._enchant(t)
	await picture("craft_enchant")
	check("a plus", await _tap("Enchant to +1", game._scroll))
	await picture("craft_enchant_look")
	check("enchanted", await _tap("Enchant it", game._scroll))
	await _worked()
	print("      ", v._note.text)
	check("worn as before", smith.equipment.weapon != null and (smith.equipment.weapon.bonus == 1 and smith.equipment.weapon.magical or v._note.text.contains("fails")))
	# hired
	smith.give(Rules.item("healing_herb"), 4)
	v.turn("brewing")
	var gold := Purse.total(party)
	check("a hired hand", await _tap(r.name, v) and await _tap("Hire", game._scroll))
	await _worked()
	print("      ", v._note.text)
	check("is paid", Purse.total(party) < gold and v._note.text.contains("craftsman"))
	# taken apart
	v.turn(CraftView.SALVAGE)
	await picture("craft_apart")
	var n := smith.inventory.size()
	v._apart(Crafts.targets(party).filter(func(o: Crafts.Target) -> bool: return o.owner == smith and o.slot == "" and Crafts.salvage_of(o.item).size() > 0)[0])
	check("taken apart", await _tap("Take it apart", game._scroll))
	await _worked()
	print("      ", v._note.text)
	check("the piece is gone", smith.inventory.size() == n - 1)
	# what is self-made sells for its materials, also in a loaded journey
	game._save()
	var kept: Dictionary = game._load()
	check("kept in a saved journey", kept.made == party.made and int(kept.works) == game._works)
	var shop := Shop.new("x", "alchemist", "A shop", 3, 1, 0)
	var potion := Rules.item("heal_potion")
	check("a shop pays less for own work: %d, not %d" % [shop.offer(potion, smith, 1, party), shop.offer(potion, smith)], shop.offer(potion, smith, 1, party) <= shop.offer(potion, smith))
	v.close()
	check("back on the land", game._heroes.visible and not game._busy)
	# in the open there is no forge
	v.open(party, {"name": "", "tier": 0})
	v.turn("smithing")
	await picture("craft_open")
	check("no smithing in the open", v._choices.size() > 0 and Crafts.outlook(party, smith, sword, false).obstacle.contains("forge"))
	v.close()
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
