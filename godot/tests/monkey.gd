extends SceneTree
## Random keys and taps on the real game: godot --path godot -s tests/monkey.gd -- SEED STEPS LEVEL
## It plays with the saves of whoever runs it, so give it a HOME of its own. What counts is that
## no script error shows and that nothing stays stuck.
var game: Node
var rng := RandomNumberGenerator.new()
const KEYSET := [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_W, KEY_A, KEY_S, KEY_D,
	KEY_ENTER, KEY_ENTER, KEY_ESCAPE, KEY_ESCAPE, KEY_SPACE, KEY_TAB, KEY_L, KEY_Z, KEY_C, KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_V, KEY_R,
	KEY_PERIOD, KEY_F, KEY_G, KEY_E, KEY_B, KEY_P, KEY_T, KEY_J, KEY_Q, KEY_F5, KEY_O, KEY_K, KEY_0, KEY_X, KEY_H, KEY_M, KEY_I, KEY_U, KEY_Y,
	KEY_COMMA, KEY_PLUS, KEY_MINUS, KEY_7, KEY_8, KEY_9, KEY_BACKSPACE, KEY_DELETE, KEY_PAGEDOWN, KEY_PAGEUP, KEY_HOME, KEY_END]

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	rng.seed = int(args[0])
	if not load("res://tests/walk.gd").clear_saves():
		quit(1)
		return
	Pages.density = 1.0
	_play.call_deferred(int(args[1]), int(args[2]))

func key(k: Key) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = k
		e.physical_keycode = k
		e.unicode = k if k < 128 else 0
		e.pressed = down
		Input.parse_input_event(e)
		await process_frame
		await process_frame

func click(at: Vector2, button: int) -> void:
	for down: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.button_index = button
		e.position = at
		e.global_position = at
		e.pressed = down
		Input.parse_input_event(e)
		await process_frame
		await process_frame

func sig() -> String:
	var g := game
	var where := "fight" if g._fight.battle else "delve" if g._delve else "map" if g.map.visible else "land"
	var over := "scroll" if g._scroll.visible else "sheet" if g._heroes.is_open() else "service" if g._service.visible else "craft" if g._craft.visible else "menu" if g._front.visible else "creation" if g._creation.visible else "end" if g._end.visible else ""
	return "%s/%s busy=%s" % [where, over, g._busy]

func _play(steps: int, boost: int) -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	game._front.closes = false                               # a tap on Quit is not the end
	game._begin(7, 33, {})
	while not game._creation.visible:
		await process_frame
	await create_timer(0.3).timeout
	await key(KEY_ENTER)
	await create_timer(0.3).timeout
	await key(KEY_ENTER)
	while game._busy:
		await process_frame
	if boost > 1:
		for h: Hero in game.party.members:
			h.rise_to(boost)
			h.gold += 20000
		game._heroes_changed()
	var seen := {}
	var last := ""
	var same := 0
	var worst := 0
	var falls := 0
	var size := Vector2(root.size)
	for n in range(steps):
		var r := rng.randf()
		if game._end.visible:
			falls += 1
		var over: bool = game._scroll.visible or game._heroes.is_open() or game._service.visible or game._craft.visible or game._front.visible
		if over and rng.randf() < 0.12:
			await key(KEY_ESCAPE)
		elif r < 0.72:
			# walking gets a share of its own, so that the party comes around
			var k: Key = KEYSET[rng.randi() % KEYSET.size()] if rng.randf() < 0.6 else [KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT][(n / 40) % 4]
			await key(k)
		elif r < 0.93:
			await click(Vector2(rng.randf() * size.x, rng.randf() * size.y), MOUSE_BUTTON_LEFT)
		elif r < 0.97:
			await click(Vector2(rng.randf() * size.x, rng.randf() * size.y), MOUSE_BUTTON_RIGHT)
		else:
			await create_timer(0.3).timeout
		var waited := 0
		while game._busy and not game._end.visible and not game._creation.visible and not game._front.visible and not game.map.visible and waited < 3600:
			await process_frame
			waited += 1
		if waited >= 3600:
			print("STUCK busy for 3600 frames at step %d: %s, curtain '%s', log %s" % [n, sig(), game._curtain_text.text, game._log.slice(-3)])
			break
		var s := sig() + " %s %d" % [game.land.party, game.minutes]
		same = same + 1 if s == last else 0
		worst = maxi(worst, same)
		if same == 400:
			print("NO CHANGE for 400 inputs at step %d: %s  log %s" % [n, s, game._log.slice(-3)])
		last = s
		seen[sig()] = seen.get(sig(), 0) + 1
		if n % 500 == 0:
			print("step %d: %s, minutes %d, level %.1f, alive %d, falls %d, fights %d" % [n, s, game.minutes, game.party.level() if game.party else 0.0, game.party.members.filter(func(h: Hero) -> bool: return h.alive()).size() if game.party else 0, falls, game._fights])
	print("seen: ", seen)
	print("longest without change: ", worst)
	print("MONKEY DONE")
	quit()
