extends SceneTree
## Plays the game by its own keys and saves pictures: godot --path godot -s tests/walk.gd -- OUTPUT_DIRECTORY
## It needs a window, since pictures are drawn.

var out := ""
var game: Node
var bad := 0


func _init() -> void:
	out = OS.get_cmdline_user_args()[0]
	DirAccess.remove_absolute("user://journey.json")
	_play.call_deferred()


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func press(key: Key, seconds: float = 0.0) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = key
		e.physical_keycode = key
		e.unicode = key if key < 128 else 0
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(maxf(seconds, 0.05)).timeout


func touch(at: Vector2, seconds: float) -> void:
	for down: bool in [true, false]:
		var e := InputEventScreenTouch.new()
		e.position = root.get_final_transform() * at
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(seconds).timeout


func picture(name: String) -> void:
	await create_timer(1.2).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))


func calm() -> void:
	while game._busy:
		await process_frame
	await create_timer(1.0).timeout


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await calm()
	await picture("land")
	var at: Vector2i = game.land.party
	await press(KEY_RIGHT)
	await create_timer(0.3).timeout
	check("a tap is one step east", game.land.party == at + Vector2i(1, 0) or game._log[-1].begins_with("Deep"))
	at = game.land.party
	for k in range(3):
		await press(KEY_LEFT)
	await create_timer(0.5).timeout
	check("three quick taps are three steps", game.land.party == at + Vector2i(-3, 0))
	at = game.land.party
	await touch(Vector2(1100, 400), 1.0)
	check("a finger to the right walks east", game.land.party.x >= at.x + 4 and game.land.party.y == at.y)
	at = game.land.party
	await press(KEY_S, 1.5)
	check("holding S walks south", game.land.party.y >= at.y + 5)
	await press(KEY_M)
	check("M opens the map", game.map.visible)
	await picture("map")
	await press(KEY_M)
	check("M closes it", not game.map.visible)
	await press(KEY_L)
	check("L looks around", game._log[-1].begins_with("The ground is"))
	await press(KEY_PLUS)
	await picture("close")
	for k in range(3):
		await press(KEY_MINUS)
	await create_timer(2.0).timeout
	await picture("wide")
	at = game.land.party
	game._save()
	game.queue_free()
	await process_frame
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await calm()
	check("the journey goes on where it ended", game.land.party == at)
	var i := 0
	for tile: Vector2i in _places():
		game.land.enter(game.world, game._dry_ground(tile))
		game.land.zoom = 20
		await create_timer(2.5).timeout
		await picture("place%d" % i)
		i += 1
	print("frames per second: ", Engine.get_frames_per_second())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)


## A mountain, a river, a cold place and a wet one.
func _places() -> Array:
	var w: World = game.world
	var found := {}
	for i in range(w.w * w.h):
		var kind := ""
		if w.f.biome[i] == Biomes.MOUNTAIN:
			kind = "mountain"
		elif w.f.water[i] == World.WATER_RIVER:
			kind = "river"
		elif w.f.biome[i] in [Biomes.TAIGA, Biomes.TUNDRA]:
			kind = "cold"
		elif w.f.biome[i] in [Biomes.SWAMP, Biomes.MARSH, Biomes.MANGROVE]:
			kind = "wet"
		if kind and not found.has(kind):
			found[kind] = Vector2i(i % w.w, i / w.w)
	return found.values()
