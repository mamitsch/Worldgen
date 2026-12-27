extends "res://tests/walk.gd"
## A save of older rules is told about and kept: godot --path godot -s tests/old_save.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	for p: String in ["user://pause_old.json", "user://journey.json"]:
		if FileAccess.file_exists(p):
			DirAccess.remove_absolute(p)
	var f := FileAccess.open("user://pause.json", FileAccess.WRITE)
	f.store_string(JSON.stringify({"seed": 7, "side": 33, "x": 10, "y": 10, "party": []}))
	f.close()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	await create_timer(0.5).timeout
	check("it is told", game._scroll.visible)
	await picture("told")
	check("it is kept", FileAccess.file_exists("user://pause_old.json"))
	game._scroll.close()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	game._save()
	check("the new one opens", not game._read("user://pause.json").is_empty())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
