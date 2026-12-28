class_name ScrollView
extends Control
## A menu for what was held or clicked with the right button, and a scroll that tells about it. Both lie over everything else.
##
##     scroll.menu(at, "Wolf", [["Attack", _attack], ["What is it?", _tell]])
##     scroll.tell("Wolf", ["A grey hunter.", ["Level", "3"]])
##     scroll.listen(button, func(at: Vector2) -> void: scroll.tell(...))      # right click or long touch on a control
##
## Arrow keys and Enter choose; Escape or a tap beside it closes.

const HOLD := 0.45                   # seconds until a touch is a long one
const SLACK := 14.0                  # pixels a finger may move in that time
const WOOD := Color8(112, 74, 52)

var _sheet := PanelContainer.new()
var _rows := VBoxContainer.new()
var _page := ScrollContainer.new()
var _before: Control = null          # who had the keys
var _touch := {}                     # the touch that may become a long one: {who, at, does, serial}
var _serial := 0


func _init() -> void:
	theme = InkTheme.choices()
	visible = false
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_sheet)
	unroll(_sheet)
	_page.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_page.follow_focus = true
	_sheet.add_child(_page)
	_rows.add_theme_constant_override("separation", 7)
	_rows.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_page.add_child(_rows)


## Makes a sheet look like a scroll: old paper, and wood at both ends.
static func unroll(sheet: PanelContainer) -> void:
	var box := InkTheme.box(Color8(252, 249, 240), 20)
	box.set_border_width_all(1)
	box.shadow_color = Color(InkMesh.SUMI, 0.25)
	box.shadow_size = 12
	sheet.add_theme_stylebox_override("panel", box)
	sheet.draw.connect(_draw_rollers.bind(sheet))
	sheet.resized.connect(sheet.queue_redraw)


static func _draw_rollers(sheet: Control) -> void:
	for y: float in [0.0, sheet.size.y]:
		var bar := Rect2(-12, y - 7, sheet.size.x + 24, 14)
		sheet.draw_rect(bar, WOOD)
		sheet.draw_rect(bar, InkMesh.SUMI, false, 1.5)
		for x: float in [-20.0, sheet.size.x + 12]:
			sheet.draw_rect(Rect2(x, y - 4, 8, 8), InkMesh.SUMI)


func _open(wide: float) -> void:
	if not visible:
		_before = get_viewport().gui_get_focus_owner()
	visible = true
	InkTheme.clear(_rows)
	_rows.custom_minimum_size.x = minf(wide, size.x - 78)
	_page.scroll_vertical = 0


## Shows the sheet as large as what is on it, near a point or in the middle.
func _place(at: Variant) -> void:
	_sheet.modulate.a = 0.0
	await get_tree().process_frame                           # lines break only once their width is known
	var high := -1.0
	for _k in range(8):                                      # and what holds them takes some frames to follow
		await get_tree().process_frame
		if not visible:
			return
		var now := _rows.get_combined_minimum_size().y
		if is_equal_approx(now, high):
			break
		high = now
	var room := size - Vector2(78, 76 if Pages.low else 90)
	_page.custom_minimum_size = Vector2(_rows.custom_minimum_size.x + 12, minf(_rows.get_combined_minimum_size().y, room.y))
	_sheet.reset_size()
	_page.set_deferred("scroll_vertical", 0)                 # the keys are on the last button, but one reads from the top
	var spot: Vector2 = (size - _sheet.size) / 2 if at == null else at + Vector2(14, -20)
	_sheet.position = spot.clamp(Vector2(20, 14), (size - _sheet.size - Vector2(20, 14)).max(Vector2(20, 14)))
	_sheet.pivot_offset = _sheet.size / 2
	_sheet.scale.y = 0.2
	var t := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	t.tween_property(_sheet, "scale:y", 1.0, 0.18)
	t.tween_property(_sheet, "modulate:a", 1.0, 0.12)


## ``entries``: [text, what it does].
func menu(at: Variant, title: String, entries: Array) -> void:
	_open(250)
	_rows.add_child(InkTheme.label(title, 18, InkTheme.TEXT, true))
	for e: Array in entries:
		var b := InkTheme.button(e[0], func() -> void:
			close()
			e[1].call(), true)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_rows.add_child(b)
	_rows.get_child(1).grab_focus.call_deferred()
	_place(at)


## ``parts``: texts, or [what, about it], or controls. ``wide`` for a page with much on it. ``does``: buttons besides Close, [text, what it does].
func tell(title: String, parts: Array, wide: float = 460, does: Array = []) -> void:
	_open(wide)
	_rows.add_child(InkTheme.label(title, 23, InkTheme.TEXT, true))
	for p: Variant in parts:
		if p is Control:
			_rows.add_child(p)
		elif p is Array:
			var line := HBoxContainer.new()
			line.add_theme_constant_override("separation", 12)
			var head := InkTheme.label(p[0], 15, InkTheme.RED, true)
			head.custom_minimum_size.x = _rows.custom_minimum_size.x * 0.24
			head.size_flags_horizontal = Control.SIZE_FILL
			head.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
			var about := InkTheme.label(p[1], 17, InkTheme.TEXT, true)
			about.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			line.add_child(head)
			line.add_child(about)
			_rows.add_child(line)
		elif p:
			_rows.add_child(InkTheme.label(p, 17, InkTheme.TEXT, true))
	for e: Array in does:
		_rows.add_child(InkTheme.button(e[0], func() -> void:
			close()
			e[1].call(), true))
	var b := InkTheme.button("Close", close, true)
	_rows.add_child(b)
	b.grab_focus.call_deferred()
	_place(null)


func close() -> void:
	visible = false
	if is_instance_valid(_before) and _before and _before.is_visible_in_tree():
		_before.grab_focus()
	_before = null


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		close()
		accept_event()


func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey or not event.pressed:
		return
	match event.keycode:
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT, KEY_TAB, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END:
			return
		KEY_ESCAPE, KEY_H, KEY_X, KEY_I, KEY_BACKSPACE:
			close()
	get_viewport().set_input_as_handled()


# -------------------------------------------------------- long touch ----
## Calls ``does`` with the place on the screen when a control is clicked with the right button or held for a while.
func listen(who: Control, does: Callable) -> void:
	who.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton:
			if event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
				who.accept_event()
				does.call(event.global_position)
			elif event.button_index == MOUSE_BUTTON_LEFT:
				if event.pressed:
					hold(event.global_position, func(at: Vector2) -> void:
						if is_instance_valid(who) and who.is_visible_in_tree():
							if who is Button and not who.disabled:          # so that letting go does not press it as well
								who.disabled = true
								who.set_deferred("disabled", false)
							does.call(at))
				else:
					let_go()
		elif event is InputEventMouseMotion:
			moved(event.global_position))


## A touch has begun; if it stays where it is, ``does`` is called.
func hold(at: Vector2, does: Callable) -> void:
	_serial += 1
	_touch = {"at": at, "serial": _serial}
	var mine := _serial
	await get_tree().create_timer(HOLD).timeout
	if _touch and _touch.serial == mine:
		_touch = {}
		does.call(at)


func let_go() -> void:
	_touch = {}


## True once the finger has left the place where it came down.
func moved(at: Vector2) -> bool:
	if _touch and at.distance_to(_touch.at) > SLACK:
		_touch = {}
	return _touch.is_empty()
