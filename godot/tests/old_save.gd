extends "res://tests/walk.gd"
## The journey from before there could be more than one becomes the first in the menu, and one of older rules is shown and kept, but not opened:
## godot --path godot -s tests/old_save.gd -- OUTPUT_DIRECTORY


func _again_from_start() -> void:
	game.queue_free()
	await process_frame
	await process_frame
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await create_timer(0.5).timeout


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var names: Array = game.party.members.map(func(h: Hero) -> String: return h.name)
	var at: Vector2i = game.land.party
	var body := FileAccess.get_file_as_string(Journeys.stone(game._slot)).get_slice("\n", 1)
	Journeys.remove(game._slot)
	game._slot = ""
	for path: String in Journeys.BEFORE:
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_string(body)
		f.close()
	await _again_from_start()
	var all := Journeys.all()
	check("the one journey of before is the first of the menu", all.size() == 1 and all[0].names == names and not Journeys.BEFORE.any(FileAccess.file_exists))
	await picture("adopted")
	game._front._go_on(all[0].id)
	await calm()
	check("and goes on where it was", game.land.party == at and game.party.members[0].name == names[0])
	# older rules
	var f := FileAccess.open(Journeys.BEFORE[1], FileAccess.WRITE)
	f.store_string(JSON.stringify({"seed": 7, "side": 33, "x": 10, "y": 10, "party": []}))
	f.close()
	await _again_from_start()
	var old := Journeys.all().filter(func(h: Dictionary) -> bool: return h.old)
	check("one of older rules is kept", old.size() == 1 and Journeys.all().size() == 2)
	game._front.turn("journeys")
	await picture("old")
	check("but not opened", Journeys.read(old[0].id).is_empty())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
