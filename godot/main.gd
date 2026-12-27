extends Node
## The first playable step: a world is made, and the party walks it.
##
## Keyboard: arrows, WASD or the number pad walk (two keys at once go diagonally), M the world map, + and - zoom,
## L look around, N a new world. By touch: hold a finger where the party should go, and use the buttons.

const STEP_EVERY := 0.115            # seconds between steps while a key is held
const FIRST_REPEAT := 0.17           # ... before the second one, so that a tap is one step
const SAVE := "user://journey.json"
const KEYS := {KEY_UP: Vector2i(0, -1), KEY_DOWN: Vector2i(0, 1), KEY_LEFT: Vector2i(-1, 0), KEY_RIGHT: Vector2i(1, 0),
	KEY_W: Vector2i(0, -1), KEY_S: Vector2i(0, 1), KEY_A: Vector2i(-1, 0), KEY_D: Vector2i(1, 0),
	KEY_KP_8: Vector2i(0, -1), KEY_KP_2: Vector2i(0, 1), KEY_KP_4: Vector2i(-1, 0), KEY_KP_6: Vector2i(1, 0),
	KEY_KP_7: Vector2i(-1, -1), KEY_KP_9: Vector2i(1, -1), KEY_KP_1: Vector2i(-1, 1), KEY_KP_3: Vector2i(1, 1)}
const TEXT := Color8(30, 28, 36)
const DIM := Color8(98, 95, 102)

var world: World
var land := LandView.new()
var map := WorldView.new()
var minutes := 8 * 60
var _held := {}                      # physical key -> true
var _taps: Array[Vector2i] = []      # keys that went down: each is a step, however short it was
var _finger: Variant = null          # where the ground is held
var _wait := 0.0
var _going := false
var _region := -1
var _busy := true
var _log: Array[String] = []

var _place := Label.new()
var _words := Label.new()
var _curtain := ColorRect.new()
var _curtain_text := Label.new()
var _panel := PanelContainer.new()
var _seed := LineEdit.new()
var _buttons := HBoxContainer.new()
var _side := 33


func _ready() -> void:
	Tables.warm()
	add_child(land)
	var hud := CanvasLayer.new()
	hud.layer = 5
	add_child(hud)
	map.visible = false
	map.theme = _theme()
	map.picked.connect(func(t: Vector2i) -> void: _say(_describe_tile(t)))
	hud.add_child(map)
	_build_hud(hud)
	var top := CanvasLayer.new()
	top.layer = 50
	add_child(top)
	var sheet := ColorRect.new()
	sheet.set_anchors_preset(Control.PRESET_FULL_RECT)
	sheet.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var paper := ShaderMaterial.new()
	paper.shader = preload("res://view/paper.gdshader")
	paper.set_shader_parameter("paper", Pictures.PAPER)
	sheet.material = paper
	top.add_child(sheet)
	RenderingServer.set_default_clear_color(Color.WHITE)
	var saved := _load()
	if saved:
		_side = saved.side
		await _make(saved.seed, saved.side, saved)
	else:
		await _make(7, _side, {})


func _theme() -> Theme:
	var t := Theme.new()
	t.default_font_size = 18
	for kind: String in ["Label", "Button", "LineEdit"]:
		t.set_color("font_color", kind, TEXT)
	for state: String in ["font_hover_color", "font_pressed_color", "font_focus_color", "font_hover_pressed_color"]:
		t.set_color(state, "Button", TEXT)
	for look: Array in [["normal", Color(1, 1, 1, 0.92)], ["hover", Color8(240, 242, 243)], ["pressed", Color8(224, 230, 236)], ["focus", Color(1, 1, 1, 0)]]:
		t.set_stylebox(look[0], "Button", _box(look[1]))
	t.set_stylebox("normal", "LineEdit", _box(Color8(246, 245, 243)))
	t.set_stylebox("focus", "LineEdit", _box(Color(1, 1, 1, 0)))
	t.set_color("caret_color", "LineEdit", TEXT)
	t.set_stylebox("panel", "PanelContainer", _box(Color.WHITE, 22))
	return t


func _box(colour: Color, room: int = 12) -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = colour
	b.border_color = InkMesh.SUMI
	b.set_border_width_all(2)
	b.set_corner_radius_all(3)
	b.set_content_margin_all(room)
	return b


func _build_hud(hud: CanvasLayer) -> void:
	var frame := MarginContainer.new()
	frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.theme = _theme()
	for side: String in ["left", "right", "top", "bottom"]:
		frame.add_theme_constant_override("margin_" + side, 22)
	hud.add_child(frame)
	_place.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_words.size_flags_vertical = Control.SIZE_SHRINK_END
	_words.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_words.custom_minimum_size.x = 740
	_words.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for l: Label in [_place, _words]:                       # readable on any ground: letters with a rim of paper
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		l.add_theme_color_override("font_outline_color", Color.WHITE)
		l.add_theme_constant_override("outline_size", 9)
		frame.add_child(l)
	_buttons.size_flags_horizontal = Control.SIZE_SHRINK_END
	_buttons.size_flags_vertical = Control.SIZE_SHRINK_END
	_buttons.add_theme_constant_override("separation", 10)
	frame.add_child(_buttons)
	for b: Array in [["Look", _look], ["Map", _toggle_map], ["-", _zoom.bind(-1)], ["+", _zoom.bind(1)], ["New world", _ask]]:
		var button := Button.new()
		button.text = b[0]
		button.custom_minimum_size = Vector2(54, 50)
		button.focus_mode = Control.FOCUS_NONE
		button.pressed.connect(b[1])
		_buttons.add_child(button)

	_curtain.set_anchors_preset(Control.PRESET_FULL_RECT)
	_curtain.color = Color.WHITE
	_curtain_text.set_anchors_preset(Control.PRESET_FULL_RECT)
	_curtain_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_curtain_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_curtain_text.add_theme_font_size_override("font_size", 28)
	_curtain_text.add_theme_color_override("font_color", TEXT)
	_curtain.add_child(_curtain_text)
	hud.add_child(_curtain)

	_panel.theme = _theme()
	_panel.visible = false
	var middle := CenterContainer.new()
	middle.set_anchors_preset(Control.PRESET_FULL_RECT)
	middle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	middle.add_child(_panel)
	hud.add_child(middle)
	var rows := VBoxContainer.new()
	rows.add_theme_constant_override("separation", 14)
	_panel.add_child(rows)
	var title := Label.new()
	title.text = "A new world. The same number always gives the same world."
	rows.add_child(title)
	_seed.placeholder_text = "Number of the world"
	_seed.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_NUMBER
	_seed.max_length = 9
	_seed.text_submitted.connect(func(_t: String) -> void: _begin(33))
	rows.add_child(_seed)
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 10)
	rows.add_child(line)
	for b: Array in [["Tiny", _begin.bind(17)], ["Small", _begin.bind(33)], ["Larger", _begin.bind(65)], ["Stay here", func() -> void: _panel.visible = false]]:
		var button := Button.new()
		button.text = b[0]
		button.custom_minimum_size = Vector2(100, 50)
		button.pressed.connect(b[1])
		line.add_child(button)


# --------------------------------------------------------- worlds ----
func _ask() -> void:
	if _busy:
		return
	_seed.text = str(randi_range(1, 99999))
	_panel.visible = true
	_seed.grab_focus()
	_seed.select_all()


func _begin(side: int) -> void:
	_panel.visible = false
	_side = side
	_make(int(_seed.text) if _seed.text.is_valid_int() else randi_range(1, 99999), side, {})


func _make(seed_value: int, side: int, saved: Dictionary) -> void:
	_busy = true
	_held.clear()
	_curtain.visible = true
	_curtain.modulate.a = 1.0
	map.visible = false
	var made := World.new(seed_value, side)
	for stage: Array in World.STAGES:                       # a frame between the stages, so that the words change
		_curtain_text.text = stage[0] + " ..."
		await get_tree().process_frame
		await get_tree().process_frame
		stage[1].call(made)
	world = made
	map.show_world(world)
	var at := Vector2i(int(saved.get("x", -1)), int(saved.get("y", -1)))
	minutes = int(saved.get("minutes", 8 * 60))
	_log.clear()
	_region = -1
	if at.x < 0:
		at = Vector2i(-1, -1)
		land.enter(world, Vector2i.ZERO)
		at = _dry_ground(world.start_tile())
	land.enter(world, at)
	if saved.has("zoom") and int(saved.zoom) in LandView.ZOOMS:
		land.zoom = int(saved.zoom)
	_curtain_text.text = "The brush touches the paper ..."
	land.hurry = true
	while not land.ready_here():
		await get_tree().process_frame
	land.hurry = false
	_arrive()
	_say("The party stands in %s. Walk with the arrow keys, or hold a finger on the ground." % _in_words(_tile()))
	_busy = false
	_save()
	var tween := create_tween()
	tween.tween_property(_curtain, "modulate:a", 0.0, 0.8)
	tween.tween_callback(func() -> void: _curtain.visible = _busy)


## Dry ground near the middle of a tile.
func _dry_ground(tile: Vector2i) -> Vector2i:
	var c := tile * World.TILE + Vector2i.ONE * (World.TILE / 2)
	c = c / World.CELL * World.CELL + Vector2i.ONE * (World.CELL / 2)
	for r in range(0, World.TILE / 2, 3):
		for d: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1)]:
			var col := land.column(c + d * r)
			if col and not col[0].wet[col[1]]:
				return c + d * r
	return c


func _save() -> void:
	var file := FileAccess.open(SAVE, FileAccess.WRITE)
	if file:
		file.store_string(JSON.stringify({"seed": world.seed_value, "side": world.w, "x": posmod(land.party.x, world.voxels()), "y": land.party.y,
			"minutes": minutes, "zoom": land.zoom}))


func _load() -> Dictionary:
	if not FileAccess.file_exists(SAVE):
		return {}
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(SAVE))
	if not d is Dictionary or not d.has_all(["seed", "side", "x", "y"]):
		return {}
	d.seed = int(d.seed)
	d.side = clampi(int(d.side), 17, 129)
	return d


func _notification(what: int) -> void:
	if what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_WM_CLOSE_REQUEST]:
		_held.clear()
		_finger = null
		if world and not _busy:
			_save()


# --------------------------------------------------------- walking ----
func _unhandled_key_input(event: InputEvent) -> void:
	var key: int = event.physical_keycode if event.physical_keycode else event.keycode
	if not event.pressed:
		_held.erase(key)
		return
	if _busy or _panel.visible:
		if event.keycode == KEY_ESCAPE:
			_panel.visible = false
		return
	if KEYS.has(key):
		if not event.echo:
			_held[key] = true
			if _taps.size() < 4:
				_taps.append(KEYS[key])
		return
	var sign := char(event.unicode)
	if event.echo and sign not in ["+", "-"]:
		return
	if event.keycode == KEY_M or (event.keycode == KEY_ESCAPE and map.visible):
		_toggle_map()
	elif sign in ["+", "="] or event.keycode == KEY_KP_ADD:
		_zoom(1)
	elif sign == "-" or event.keycode == KEY_KP_SUBTRACT:
		_zoom(-1)
	elif event.keycode == KEY_L:
		_look()
	elif event.keycode == KEY_N:
		_ask()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:                      # touches arrive as mouse events too
		if event.button_index == MOUSE_BUTTON_LEFT:
			_finger = event.position if event.pressed else null
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(1)
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(-1)
	elif event is InputEventMouseMotion and _finger != null:
		_finger = event.position


func _way() -> Vector2i:
	var d := Vector2i.ZERO
	for k: int in _held:
		d += KEYS[k]
	d = d.clamp(-Vector2i.ONE, Vector2i.ONE)
	if d != Vector2i.ZERO:
		_taps.clear()
	elif _taps.size():
		d = _taps.pop_front()
	if d == Vector2i.ZERO and _finger != null and not map.visible:
		var to: Vector2 = _finger - land.get_viewport_rect().size / 2
		if to.length() > land.zoom * 0.8:
			var a := roundi(to.angle() / (PI / 4))
			d = Vector2i(roundi(cos(a * PI / 4)), roundi(sin(a * PI / 4)))
	return d


func _process(delta: float) -> void:
	if _busy or _panel.visible:
		return
	_wait -= delta
	if _wait > 0:
		return
	var d := _way()
	if d == Vector2i.ZERO:
		_going = false
		return
	if map.visible:
		map.pan(Vector2(d) * 18)
		_wait = 0.016
		return
	_wait = STEP_EVERY if _going or _held.is_empty() else FIRST_REPEAT
	_going = true
	if not _step(d) and d.x and d.y:                        # along the bank instead of into the water
		if not _step(Vector2i(d.x, 0), true):
			_step(Vector2i(0, d.y), true)


func _step(d: Vector2i, quiet: bool = false) -> bool:
	var to := land.party + d
	var col := land.column(to)
	if col.is_empty():
		_say("The world ends here.")
		return false
	if col[0].wet[col[1]]:
		if not quiet:
			_say("Deep water blocks the way.")
		return false
	land.party = to
	if d.x:
		land.facing = signi(d.x)
	minutes += 1
	_arrive()
	if minutes % 50 == 0:
		_save()
	return true


func _tile() -> int:
	return (land.party.y / World.TILE) * world.w + posmod(land.party.x, world.voxels()) / World.TILE


func _arrive() -> void:
	var tile := _tile()
	if world.f.region[tile] != _region:
		if _region >= 0:
			_say("The party enters %s." % _in_words(tile))
		_region = world.f.region[tile]
	_place.text = "%s\n%s, day %d, %02d:%02d" % [world.region_name(tile), _biome(tile).capitalize(), minutes / 1440 + 1, minutes / 60 % 24, minutes % 60]


func _biome(tile: int) -> String:
	return Biomes.KEYS[world.f.biome[tile]].replace("_", " ")


## The name of a region within a sentence.
func _in_words(tile: int) -> String:
	return world.region_name(tile).replace("The ", "the ")


func _say(text: String) -> void:
	if _log.is_empty() or _log[-1] != text:
		_log.append(text)
	_log = _log.slice(-3)
	_words.text = "\n".join(_log)


# --------------------------------------------------------- looking ----
func _toggle_map() -> void:
	if _busy:
		return
	map.visible = not map.visible
	land.visible = not map.visible
	_finger = null
	if map.visible:
		map.look_at_party(Vector2(posmod(land.party.x, world.voxels()), land.party.y) / World.TILE)
		_say("World %d. Drag to move, + and - to zoom, tap a place to read its name." % world.seed_value)


func _zoom(step: int) -> void:
	if map.visible:
		map.change_zoom(step)
	else:
		land.change_zoom(step)


func _look() -> void:
	if _busy:
		return
	if map.visible:
		_toggle_map()
	var col := land.column(land.party)
	var g: Ground = col[0]
	var seen := {}
	for dy in range(-6, 7):
		for dx in range(-6, 7):
			var at := land.party + Vector2i(dx, dy)
			var c := land.column(at)
			if c:
				var p: Variant = c[0].plants.get(Vector2i(posmod(at.x, 48), posmod(at.y, 48)))
				if p != null:
					seen[p.key.replace("_", " ")] = seen.get(p.key.replace("_", " "), 0) + 1
	var names := seen.keys()
	names.sort_custom(func(a: String, b: String) -> bool: return seen[a] > seen[b])
	var height := (g.surface[col[1]] - World.Z_SEA) * int(World.METERS_PER_Z)
	_say("The ground is %s, about %d m above the sea. %s" % [g.top[col[1]].replace("_", " "), maxi(height, 0),
		"Around here grow " + ", ".join(names.slice(0, 4)) + "." if names else "Nothing grows here."])


func _describe_tile(t: Vector2i) -> String:
	var i := t.y * world.w + t.x
	var text := "%s: %s, %d degrees" % [world.region_name(i), _biome(i), roundi(world.f.temperature[i])]
	if world.f.ocean[i]:
		return text + ", %d m deep." % -world.f.elevation[i]
	text += ", %d m high" % world.f.elevation[i]
	for r in world.rivers:
		if i in r.path:
			text += ", on the " + r.name
			break
	for v in world.volcanoes:
		if v.x == t.x and v.y == t.y:
			text += ", at the foot of " + v.name
	return text + "."
