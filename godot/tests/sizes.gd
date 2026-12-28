extends "res://tests/walk.gd"
## Looks at every screen in the sizes of phones, tablets and desks: godot --path godot -s tests/sizes.gd -- OUTPUT_DIRECTORY [name of a device ...]
## Nothing may stick out of the screen or of the roll it lies on, and what is longer than its place has to scroll.

const DEVICES := {"phone": [390, 664, 1.5, "Normal"], "phone_wide": [844, 340, 2.0, "Normal"], "phone_large": [390, 664, 1.5, "Very large"], "phone_wide_large": [844, 340, 2.0, "Large"],
	"tablet": [1180, 760, 1.0, "Normal"], "tablet_upright": [820, 1100, 1.0, "Normal"], "tablet_large": [1180, 760, 1.0, "Very large"], "desk": [1280, 800, 1.0, "Normal"], "desk_small": [1280, 800, 1.0, "Small"]}

var device := ""


func _device(which: String) -> void:
	device = which
	var d: Array = DEVICES[which]
	Pages.density = d[2]
	game._pages.text_size = d[3]
	root.size = Vector2i(int(d[0] * d[2]), int(d[1] * d[2]))
	game._pages.measure()
	await create_timer(0.4).timeout


func shot(name: String) -> void:
	await create_timer(0.5).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join("%s_%s.png" % [device, name]))
	var out_of := _outside(root, root.get_visible_rect(), false, [])
	check("%s: %s fits" % [device, name], out_of.is_empty())
	for line: String in out_of.slice(0, 6):
		print("      ", line)


## What cannot be seen or reached, though it is shown.
func _outside(n: Node, where: Rect2, long: bool, found: Array) -> Array:
	if n is CanvasLayer and not n.visible or n is CanvasItem and not n.visible:
		return found
	if n is Pages.Marks:
		return found
	if n is Control and (n is BaseButton or n is Label or n is LineEdit or n is RichTextLabel) and n.size.x > 1:
		var r: Rect2 = n.get_global_rect()
		if r.position.x < where.position.x - 1.5 or r.end.x > where.end.x + 1.5 or (not long and (r.position.y < where.position.y - 1.5 or r.end.y > where.end.y + 1.5)):
			found.append("%s \"%s\" %s in %s" % [n.get_class(), str(n.get("text")).left(30).replace("\n", " "), r, where])
	if n is ScrollContainer:
		where = n.get_global_rect()
		long = n.vertical_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED or long
	for c in n.get_children():
		_outside(c, where, long, found)
	return found


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	var which: Array = OS.get_cmdline_user_args().slice(1)
	which = which if which else DEVICES.keys()
	for d: String in which:
		await _device(d)
		game._creation.set_way(false)
		await shot("form")
		game._creation.set_way(true)
		game._creation._fate.roll()
		await shot("fate")
		var widest := 0.0
		for _k in range(60):                                # whatever fate brings
			game._creation._fate.roll()
			widest = maxf(widest, game._creation._fate.get_combined_minimum_size().x)
		check("%s: every roll fits, %d wide" % [d, widest], widest <= game._creation._fate.size.x + 1)
		game._creation._ask()
		await shot("form_help")
		game._scroll.close()
	game._creation.set_way(false)
	game._creation.fill()
	await _device(which[0])
	await shot("form_full")
	game._creation._set_out()
	await calm()
	for h: Hero in game.party.members:
		h.gain_xp(1500)
	game._heroes_changed()
	var home := _town_near()
	for d: String in which:
		await _device(d)
		for line in ["The ground is grass on loam. Nearby: a wolf, three deer and a hut with smoke rising from its roof.", "Deep water blocks the way."]:
			game._say(line)
		await shot("land")
		game._scroll.menu(root.get_visible_rect().size * 0.8, "Grass on loam", range(9).map(func(k: int) -> Array: return ["What can be done, %d" % k, func() -> void: pass]))
		await shot("menu")
		game._scroll.close()
		game._help()
		await shot("help")
		game._scroll.close()
		game._choose_size()
		await shot("letters")
		game._scroll.close()
		game._go_menu()
		for page: String in ["", "journeys", "new", "stories", "settings", "bye"]:
			game._front.turn(page)
			await shot("menu_" + (page if page else "main"))
		game._resume()
		game._toggle_map()
		await shot("map")
		game._toggle_map()
		for page in range(6 if Pages.slim else 5):
			game._heroes.page = page
			game._heroes.open(3)
			await shot("sheet%d" % page)
		game._heroes.close()
		game._service.open(home, game._towns, game.party, "inn")
		var doors: Array = game._service.doors()
		if game._quests.open.is_empty():
			for q: QuestBook.Quest in game._quests.board(home.site, game.party).slice(0, 2):
				game._quests.take(q.id, game.party)
		game._service.close()
		var keep: Records.Site = game._keeps.sites.values()[0] if game._keeps.sites else null
		if keep:                                             # a stronghold under siege
			game._keeps.arrive(Vector2i(keep.x, keep.y))
			game._keeps.holds[keep.id].state = Keeps.SIEGE
			game._keeps.holds[keep.id].ends = game.minutes + 600
			game._open_town(keep, "keep")
			await shot("town_keep")
			game._service.close()
		game._show_reputation()
		await shot("reputation")
		game._scroll.close()
		game._show_quests()
		await shot("quests")
		game._scroll.close()
		if game.party.members[0].companions.is_empty():
			game.party.welcome(Beast.make("wolf", "Thorgrim", 5, 3))
			game.party.welcome(Beast.make("crow", "Thorgrim", 6, 3))
		game._show_beasts()
		await shot("beasts")
		game._show_beasts(game.party.members[0])
		await shot("beast")
		game._scroll.close()
		var stone: Waystones.Stone = game._stones.of(home.site)
		game._stones.touch(stone, 0)
		game._open_stone(stone)
		await shot("stone")
		game._scroll.close()
		game._toggle_map()
		var far: Vector2i = game._tile_at()
		for r in range(3, 9):
			for t: Vector2i in Waystones.AROUND:
				if Journey.plan(game.world, game._tile_at(), game._tile_at() + t * r, 1):
					far = game._tile_at() + t * r
		game._picked(far)
		await shot("way")
		game._ask_journey()
		await shot("journey")
		game._scroll.close()
		game._toggle_map()
		for s: String in doors:
			game._service.open(home, game._towns, game.party, s)
			await shot("town_" + s.replace(":", "_"))
			if s == doors[-1] and Pages.slim:
				game._service._aside = true
				game._service.show_page()
				await shot("town_aside")
		game._service.close()
	await _by_water(which)
	for t: Array in [["iron_ore", 12], ["coal", 10], ["healing_herb", 6], ["arcane_dust", 12], ["gemstone", 3]]:
		game.party.members[0].give(Rules.item(t[0]), t[1])
	game.party.members[1].give(Rules.item("fate_pearl_lightning_1"))
	game.party.members[1].give(Rules.item("fate_ring_2"))
	for d: String in which:
		await _device(d)
		game._craft.open(game.party, {"name": home.site.name, "tier": 3})
		for t: Array in CraftView.TABS:
			game._craft.turn(t[0])
			await shot("craft_" + t[0])
			if t[0] == "enchanting":
				for piece: Crafts.Target in Crafts.targets(game.party):
					if Crafts.changes(piece.item):
						game._craft._enchant(piece)
						await shot("craft_enchant")
						game._scroll.close()
						game._craft._look(Crafts.changes(piece.item)[-1], piece)
						await shot("craft_look")
						game._scroll.close()
						break
		game._craft.turn(CraftView.RAISE)
		game._craft._look_treasure(Crafts.targets(game.party).filter(func(t: Crafts.Target) -> bool: return Treasure.shape(t.item) > 0)[0])
		await shot("craft_treasure")
		game._scroll.close()
		game._craft.turn("smithing")
		var long: Crafts.Recipe = Crafts.recipes("smithing", 6)[-1]
		game._craft._show(6)
		await shot("craft_aether")
		game._craft._for_whom(long, null, false)
		await shot("craft_whom")
		game._scroll.close()
		if Pages.slim:
			game._craft._aside = true
			game._craft.show_page()
			await shot("craft_aside")
		game._craft.close()
	await _by_hand(home)
	game._go_below(game._book.dungeons.nearest(game._on_map(game.land.party)))
	await create_timer(0.6).timeout
	await calm()
	for d: String in which:
		await _device(d)
		await shot("below")
		game._ask_stair(game._below)
		await shot("below_sign")
		game._scroll.close()
		game._below_look()
		await shot("below_look")
		game._scroll.close()
		game._below_menu(root.get_visible_rect().size * 0.5)
		await shot("below_menu")
		game._scroll.close()
		game._crawl.show_plan(true)
		await shot("below_plan")
		game._crawl.show_plan(false)
	game._climb_out()
	await calm()
	var hole: Vector2i = game.world.caves().around(game.land.party, 1600)[0]
	await game._pass_through(hole, "", "A cave. It is dark, and the party has only its light. Something may live here.")
	for d: String in which:
		await _device(d)
		await shot("cave")
	await game._pass_through(hole, "", "Daylight.")
	var foes := []
	for key: String in ["wolf", "wolf", "wolf", "giant_wolf", "ice_wolf"]:
		var b := Life.Being.new()
		b.species = Tables.of("fauna").species.filter(func(sp: Dictionary) -> bool: return sp.key == key)[0]
		b.level = 2
		foes.append(b)
	var battle := Battle.new(game.party, foes, 5)
	game._fight.begin(battle, game._scenery(), "Grassland, morning", "Something comes out of the grass, and it is hungry.")
	for d: String in which:
		await _device(d)
		await shot("fight")
		for i in range(6):
			if "spell" in battle.verbs():
				break
			battle.choose("parry")
			game._fight._show()
		game._fight._order("spell")
		await shot("fight_spells")
		game._fight._back()
		game._fight._order("swap")
		await shot("fight_places")
		game._fight._back()
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))


## The pages of fishing, with much bait and a rich catch.
func _by_water(which: Array) -> void:
	var v: FishView = game._fish
	for t: Array in [["rod_horn", 1], ["bait_dough", 20], ["bait_worm", 20], ["lure_feather", 1], ["lure_spoon", 1], ["lure_moon", 1], ["fish_cod", 3], ["fish_salmon", 2], ["fish_pike", 1], ["fish_minnow", 9], ["fish_catfish~48~thunder", 1]]:
		game.party.members[2].give(Rules.item(t[0]), t[1])
	var fish: Dictionary = Fishing.fish("fish_pike")
	for d: String in which:
		await _device(d)
		v.begin(game.party, {"water": "lake", "level": 5, "warmth": 12.0, "night": false, "missed": 9})
		await shot("fishing")
		v.fish = fish
		v.struggle = Fishing.Struggle.new(v.who, fish, Fishing.rod(game.party), v.bait, PyRandom.new(3))
		v.struggle.seconds = 1e6                             # it stays for the picture
		v.state = FishView.PULL
		v.say("The line groans.")
		v.show_page()
		await shot("fishing_pull")
		v.struggle.won = true
		v.fish = Fishing.fish("fish_catfish~48~thunder")      # none has a longer name
		v._finish("%s lands a Ten-Thousand-Year Thunder Whiskered Catfish of 12.4 kg, the heaviest so far. %s improves in Fishing." % [v.who.name, v.who.name])
		await shot("fishing_landed")
		v.close()


## A finger, the wheel and the keys scroll a long page, and a finger that drags over a button does not press it.
func _by_hand(home: Towns.Town) -> void:
	await _device("phone")
	Input.set_emulate_touch_from_mouse(true)                 # the game thinks that this is a touch screen
	game._service.open(home, game._towns, game.party, home.services()[1])
	await create_timer(0.5).timeout
	var roll: ScrollContainer = game._service._roll
	var gold := Purse.total(game.party)
	check("a page opens at its beginning", roll.scroll_vertical == 0)
	var from := roll.get_global_rect().get_center() + Vector2(0, 100)
	print("      a touch screen: ", DisplayServer.is_touchscreen_available())
	for k in range(-1, 12):
		var e: InputEvent
		if k in [-1, 11]:
			e = InputEventScreenTouch.new()
			e.pressed = k == -1
		else:
			e = InputEventScreenDrag.new()
			e.relative = root.get_final_transform().basis_xform(Vector2(0, -15))
		e.position = root.get_final_transform() * (from - Vector2(0, 15 * clampi(k + 1, 0, 11)))
		Input.parse_input_event(e)
		await create_timer(0.03).timeout
	await create_timer(0.3).timeout
	check("a finger drags it (%d)" % roll.scroll_vertical, roll.scroll_vertical > 60)
	check("and buys nothing by that", Purse.total(game.party) == gold)
	Input.set_emulate_touch_from_mouse(false)
	var was := roll.scroll_vertical
	var w := InputEventMouseButton.new()
	w.button_index = MOUSE_BUTTON_WHEEL_DOWN
	w.pressed = true
	w.factor = 1
	w.position = root.get_final_transform() * from
	Input.parse_input_event(w)
	await create_timer(0.2).timeout
	check("the wheel moves it on", roll.scroll_vertical > was)
	await press(KEY_HOME)
	check("Home goes to its beginning", roll.scroll_vertical == 0)
	await press(KEY_PAGEDOWN)
	check("Page down moves it on", roll.scroll_vertical > 100)
	await press(KEY_END)
	check("End goes to its end", roll.scroll_vertical >= Pages._most(roll) - 2)
	game._service.close()
	game._help()
	await create_timer(0.6).timeout
	roll = game._scroll._page
	check("the help opens at its beginning", roll.scroll_vertical == 0)
	for k in range(3):
		await press(KEY_DOWN)
	check("the arrow keys scroll what has no choices", roll.scroll_vertical > 100)
	game._scroll.close()


func _town_near() -> Towns.Town:
	for s: Records.Site in game.world.sites:
		var t: Towns.Town = game._towns.at(s, game.party, game.minutes)
		if t and t.services().size() > 3:
			return t
	return null
