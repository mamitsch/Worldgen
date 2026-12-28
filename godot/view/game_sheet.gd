class_name GameSheet
extends Control
## The page of a small game of skill: a scroll over the dimmed land, with a field to play on, the time, the tries and some buttons.
##
## A game extends it, draws on ``field`` and has its own ``_act``, ``_key`` and ``_leave``:
##
##     open("Catch butterflies", "Tap when they are in the net.", Vector2(640, 384))
##     clock(0.7); tries(2, 5); buttons([["Let go", _leave]])
##
## On a low screen the field stands on the left and everything else beside it.

const LATE := 0.4                       # seconds after ``pause`` in which nothing is taken for an answer: it was meant for the game

var field := Control.new()
var _sheet := PanelContainer.new()
var _split := BoxContainer.new()
var _side := VBoxContainer.new()
var _head := VBoxContainer.new()
var _foot := VBoxContainer.new()
var _title := InkTheme.label("", 23, InkTheme.TEXT, true)
var _words := InkTheme.label("", 17, InkTheme.TEXT, true)
var _state := HBoxContainer.new()
var _clock := InkTheme.bar(1.0, InkTheme.RED, 10)
var _dots := Control.new()
var _row := HFlowContainer.new()
var _tries := Vector2i.ZERO             # left, of how many
var _want := Vector2(640, 384)          # how large the field would like to be
var _deaf := 0.0


func _init() -> void:
	theme = InkTheme.choices()
	visible = false
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_sheet)
	ScrollView.unroll(_sheet)
	_sheet.add_child(_split)
	_split.add_theme_constant_override("separation", 12)
	field.clip_contents = true
	field.mouse_filter = Control.MOUSE_FILTER_IGNORE
	field.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	for b: VBoxContainer in [_side, _head, _foot]:
		b.add_theme_constant_override("separation", 8)
	_head.add_child(_title)
	_head.add_child(_words)
	_words.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_state.add_theme_constant_override("separation", 14)
	_state.add_child(_clock)
	_state.add_child(_dots)
	_dots.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dots.draw.connect(_draw_dots)
	_foot.add_child(_state)
	_row.add_theme_constant_override("h_separation", 8)
	_row.add_theme_constant_override("v_separation", 8)
	_row.alignment = FlowContainer.ALIGNMENT_CENTER
	_foot.add_child(_row)
	_side.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_head.size_flags_vertical = Control.SIZE_EXPAND_FILL


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(InkMesh.SUMI, 0.38))


func open(title: String, words: String, want: Vector2) -> void:
	_title.text = title
	_words.text = words
	_want = want
	visible = true
	fold()


func close() -> void:
	visible = false


func say(words: String) -> void:
	_words.text = words


func clock(share: float) -> void:
	_clock.value = clampf(share, 0, 1)


func tries(left: int, all: int) -> void:
	if Vector2i(left, all) != _tries:
		_tries = Vector2i(left, all)
		_dots.custom_minimum_size = Vector2(18 * all, 18)
		_dots.queue_redraw()


## Those that are left are full of ink.
func _draw_dots() -> void:
	for i in range(_tries.y):
		var at := Vector2(9 + 18 * i, _dots.size.y / 2)
		if i < _tries.x:
			_dots.draw_circle(at, 6, InkMesh.SUMI)
		else:
			_dots.draw_arc(at, 5, 0, TAU, 20, Color(InkMesh.SUMI, 0.45), 1.5, true)


## ``rows``: [text, what it does]. ``keys``: the arrow keys and Enter choose among them.
func buttons(rows: Array, keys: bool = false) -> void:
	InkTheme.clear(_row)
	for r: Array in rows:
		var b := InkTheme.button(r[0], r[1], keys)
		b.custom_minimum_size = Vector2(120, 44)
		_row.add_child(b)
	if keys:
		_row.get_child(0).grab_focus.call_deferred()


## The game is over: whatever is pressed in the next moment was still meant for it.
func pause() -> void:
	_deaf = LATE


## For the size of the screen.
func fold() -> void:
	if not visible:
		return
	for c: Node in [_head, field, _foot, _side]:
		if c.get_parent():
			c.get_parent().remove_child(c)
	_split.vertical = not Pages.low
	var room := size - Vector2(84, 74)                       # the wood and the margins of the paper
	if Pages.low:
		_side.add_child(_head)
		_side.add_child(_foot)
		_split.add_child(field)
		_split.add_child(_side)
		_side.custom_minimum_size.x = clampf(room.x * 0.32, 170, 280)
		room.x -= _side.custom_minimum_size.x + 12
		_words.custom_minimum_size.y = 0
	else:
		for c: Node in [_head, field, _foot]:
			_split.add_child(c)
		_words.custom_minimum_size.y = 74 if Pages.slim else 48      # so that nothing moves when the words change
		room.y -= 200 if Pages.slim else 174
	field.custom_minimum_size = (_want * minf(1.0, minf(room.x / _want.x, room.y / _want.y))).floor()
	_middle()


func _middle() -> void:
	for _k in range(3):                                      # lines break only once their width is known
		_sheet.reset_size()
		_sheet.position = ((size - _sheet.size) / 2).floor()
		await get_tree().process_frame
		if not visible:
			return


func _process(delta: float) -> void:
	if visible:
		_deaf = maxf(0, _deaf - delta)


## The press of a finger counts, not that it lets go: these are games of skill.
func _input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventMouseButton and event.pressed and _deaf > 0:
		accept_event()
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var at := field.get_global_transform().affine_inverse() * (event.position as Vector2)
		if Rect2(Vector2.ZERO, field.size).has_point(at):
			_act(at)
			accept_event()
	elif event is InputEventKey:
		if not event.pressed:
			return
		if _deaf > 0 or event.echo or _key(event):
			accept_event()
		elif event.keycode == KEY_ESCAPE:
			_leave()
			accept_event()


## A finger or the mouse came down on the field.
func _act(_at: Vector2) -> void:
	pass


## Whether the game has made something of a key.
func _key(_event: InputEventKey) -> bool:
	return false


## Escape.
func _leave() -> void:
	close()
