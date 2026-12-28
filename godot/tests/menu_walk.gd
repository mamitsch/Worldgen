extends "res://tests/craft_walk.gd"
## The main menu and several journeys side by side: godot --path godot -s tests/menu_walk.gd -- OUTPUT_DIRECTORY


func _names() -> Array:
	return game.party.members.map(func(h: Hero) -> String: return h.name)


## A choice of the menu, by what stands on it.
func _pick(text: String) -> bool:
	for b: Button in game._front._rows.find_children("*", "Button", true, false):
		if b.is_visible_in_tree() and not b.disabled and (b.text == text or b.find_children("*", "Label", true, false).any(func(l: Label) -> bool: return l.text == text)):
			b.pressed.emit()
			await create_timer(0.4).timeout
			return true
	return false


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await create_timer(0.5).timeout
	check("the game begins with the menu", game._front.visible and game.world == null)
	check("nothing to continue yet", not await _pick("Continue"))
	await picture("empty")
	# a new game: the world, the party, the place
	check("a new game", await _pick("New game"))
	await picture("new")
	check("the smallest size", await _pick("Tiny"))
	game._front._number = "11"
	check("the world is made", await _pick("Make this world"))
	await forming()
	check("the world that was asked for", game.world.seed_value == 11 and game.world.w == 17)
	game._go_menu()
	await create_timer(0.5).timeout
	check("back to the menu, and nothing is kept", game._front.visible and Journeys.all().is_empty())
	game._front.begun.emit(7, 33)
	await forming()
	game._creation.fill()
	check("on to the place", await _tap("Choose where to begin", game._creation))
	while not game.map.choosing:
		await process_frame
	check("the journey does not begin by itself", game._busy and game._begin_row.visible)
	check("a place is suggested", game._start == game.world.starts[0] and game._begin_here.text.begins_with("Begin in "))
	await picture("place")
	check("another one", await _tap("Another place", game._begin_row) and game._start == game.world.starts[1])
	await picture("place2")
	game._begin_here.pressed.emit()
	await calm()
	check("it begins there", game._tile_at() == game.world.starts[1] and not game._begin_row.visible and game._buttons.visible)
	var first: String = game._slot
	var one := _names()
	game._step(Vector2i(1, 0))
	game._step(Vector2i(1, 0))
	var at: Vector2i = game.land.party
	# to the menu and back
	await press(KEY_ESCAPE)
	check("Escape opens the menu", game._front.visible and game._busy)
	await picture("menu")
	await press(KEY_ESCAPE)
	check("and closes it", not game._front.visible and not game._busy and game.land.party == at)
	# a story beside it
	game._go_menu()
	check("stories", await _pick("Stories"))
	await picture("stories")
	check("begin it", await _pick("Begin the story"))
	await create_timer(0.5).timeout
	await calm()
	game._scroll.close()
	var second: String = game._slot
	check("two journeys are kept", second != first and Journeys.all().size() == 2 and game._tale != null)
	check("the last one is the first of the list", Journeys.all()[0].id == second and Journeys.all()[0].story == Story.TITLE)
	game._go_menu()
	await _pick("Journeys")
	await picture("journeys")
	game._front._go_on(first)
	await create_timer(0.3).timeout
	await calm()
	check("the first party stands where it was left", _names() == one and game.land.party == at and game._tale == null and game._slot == first)
	# a fall touches only one
	game._save()
	game._fall()
	check("the fallen party has only its stone", not FileAccess.file_exists(Journeys.here(first)) and FileAccess.file_exists(Journeys.here(second)))
	game._go_menu()
	await _pick("Journeys")
	await picture("fallen")
	check("the list says so", Journeys.head(first).fallen_back)
	game._front._go_on(first)
	await create_timer(0.3).timeout
	await calm()
	check("and goes on from there", game._tile_at() == game.world.starts[1] and not game._end.visible and not game._curtain.visible)
	# settings, and deleting
	game._go_menu()
	check("settings", await _pick("Settings"))
	await picture("settings")
	check("the pace can be set", await _pick("Slow") and game._pace == "Slow")
	await _pick("Back")
	game._front._ask_remove(Journeys.head(first))
	await picture("delete")
	check("keep it", await _tap("Close", game._scroll) and Journeys.all().size() == 2)
	game._front._ask_remove(Journeys.head(first))
	check("delete it", await _tap("Delete it", game._scroll) and Journeys.all().size() == 1 and game._slot == "")
	await press(KEY_ESCAPE)
	await press(KEY_ESCAPE)
	check("there is no way back into what was deleted", game._front.visible and Journeys.all().size() == 1)
	game._front.closes = false
	check("quit", await _pick("Quit"))
	await picture("bye")
	await _pick("Back to the main menu")
	check("continue the other one", await _pick("Continue"))
	await calm()
	check("the story goes on", game._tale != null and game._slot == second)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
