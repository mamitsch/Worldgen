class_name InkTheme
extends RefCounted
## Buttons, sheets and letters as ink on paper.

const TEXT := Color8(30, 28, 36)
const DIM := Color8(98, 95, 102)
const GOLD := Color8(228, 184, 96)
const RED := Color8(176, 66, 52)


static func make() -> Theme:
	var t := Theme.new()
	t.default_font_size = 18
	for kind: String in ["Label", "Button", "LineEdit"]:
		t.set_color("font_color", kind, TEXT)
	for state: String in ["font_hover_color", "font_pressed_color", "font_focus_color", "font_hover_pressed_color"]:
		t.set_color(state, "Button", TEXT)
	for look: Array in [["normal", Color(1, 1, 1, 0.92)], ["hover", Color8(240, 242, 243)], ["pressed", Color8(224, 230, 236)], ["focus", Color(1, 1, 1, 0)]]:
		t.set_stylebox(look[0], "Button", box(look[1]))
	t.set_stylebox("normal", "LineEdit", box(Color8(246, 245, 243)))
	t.set_stylebox("focus", "LineEdit", box(Color(1, 1, 1, 0)))
	t.set_color("caret_color", "LineEdit", TEXT)
	t.set_stylebox("panel", "PanelContainer", box(Color.WHITE, 22))
	var track := _bar(Color(InkMesh.SUMI, 0.07))
	track.content_margin_left = 4
	track.content_margin_right = 4
	t.set_stylebox("scroll", "VScrollBar", track)
	for look: Array in [["grabber", 0.35], ["grabber_highlight", 0.55], ["grabber_pressed", 0.7]]:
		t.set_stylebox(look[0], "VScrollBar", _bar(Color(InkMesh.SUMI, look[1])))
	return t


## For screens with many choices: what is chosen is painted in ink, and a golden rim shows where the keys are.
static func choices() -> Theme:
	var t := make()
	t.default_font_size = 16
	for look: Array in [["normal", Color.WHITE], ["hover", Color8(240, 242, 243)], ["pressed", TEXT], ["hover_pressed", TEXT]]:
		var b := box(look[1], 8)
		b.set_border_width_all(1)
		b.content_margin_left = 12
		b.content_margin_right = 12
		t.set_stylebox(look[0], "Button", b)
	var shut := box(Color(1, 1, 1, 0), 8)
	shut.border_color = Color8(205, 202, 198)
	shut.set_border_width_all(1)
	t.set_stylebox("disabled", "Button", shut)
	t.set_color("font_disabled_color", "Button", Color8(170, 167, 165))
	var rim := box(Color(1, 1, 1, 0), 8)
	rim.border_color = GOLD
	rim.set_border_width_all(4)
	rim.set_expand_margin_all(2)
	t.set_stylebox("focus", "Button", rim)
	t.set_stylebox("focus", "LineEdit", rim)
	t.set_color("font_pressed_color", "Button", Color.WHITE)
	t.set_color("font_hover_pressed_color", "Button", Color.WHITE)
	t.set_stylebox("background", "ProgressBar", _bar(Color8(232, 230, 226)))
	t.set_stylebox("fill", "ProgressBar", _bar(DIM))
	return t


static func _bar(colour: Color) -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = colour
	b.set_corner_radius_all(2)
	return b


static func box(colour: Color, room: int = 12) -> StyleBoxFlat:
	var b := StyleBoxFlat.new()
	b.bg_color = colour
	b.border_color = InkMesh.SUMI
	b.set_border_width_all(2)
	b.set_corner_radius_all(3)
	b.set_content_margin_all(room)
	return b


static func button(text: String, does: Callable, keys: bool = false) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(54, 44)
	b.focus_mode = Control.FOCUS_ALL if keys else Control.FOCUS_NONE
	b.pressed.connect(does)
	return b


static func label(text: String, size: int = 16, colour: Color = TEXT, wraps: bool = false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", colour)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if wraps:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


## A line of a page: what it is called, what is told of it, and a word at the right end.
## On a narrow screen what is told stands below; ``head`` is the part with what it is called.
static func line(what: String, about: String, end: String = "", wide: int = 230) -> BoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var word := label(what, 16, TEXT, Pages.close)
	if not Pages.close:
		word.custom_minimum_size.x = wide
	row.add_child(word)
	var told := label(about, 14, DIM, true)
	if not Pages.close:
		row.add_child(told)
	if end:
		var last := label(end, 16, TEXT, end.length() > 24)
		last.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		row.add_child(last)
	if not Pages.close:
		return row
	var both := VBoxContainer.new()
	both.add_theme_constant_override("separation", 1)
	both.mouse_filter = Control.MOUSE_FILTER_IGNORE
	both.add_child(row)
	if about:
		both.add_child(told)
	return both


static func head(line_: BoxContainer) -> BoxContainer:
	return line_.get_child(0) if line_ is VBoxContainer else line_


## Such a line that can be pressed. ``can``: false for what is out of reach; pressing it then tells why.
static func choice(what: String, about: String, end: String, does: Callable, can: bool = true) -> Button:
	var b := Button.new()
	b.pressed.connect(does)
	var row := line(what, about, end, 270)
	row.modulate.a = 1.0 if can else 0.45
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	b.add_child(row)
	fit(b, row)
	return b


## A button as tall as what lies on it.
static func fit(b: Button, what: Control, least: float = 42, room: float = 16) -> void:
	var grow := func() -> void: b.custom_minimum_size.y = maxf(least, what.get_combined_minimum_size().y + room)
	what.minimum_size_changed.connect(grow)
	grow.call()


static func bar(share: float, colour: Color, height: int = 8) -> ProgressBar:
	var p := ProgressBar.new()
	p.show_percentage = false
	p.max_value = 1.0
	p.step = 0.0
	p.value = clampf(share, 0, 1)
	p.custom_minimum_size.y = height
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_theme_stylebox_override("fill", _bar(colour))
	p.add_theme_stylebox_override("background", _bar(Color8(226, 224, 220)))
	return p


static func picture(look: String, size: int) -> TextureRect:
	var t := TextureRect.new()
	t.texture = Pictures.hero(look)
	t.self_modulate = Pictures.tint(look)
	var steeped := Pictures.steeped(look)
	if steeped:                                             # the signs of its element lie over it
		var signs := Signs.of(steeped[0], steeped[1])
		if signs and signs[1]:
			var over := MeshInstance2D.new()
			over.mesh = signs[1]
			over.texture = Signs.soft()
			over.scale = Vector2(size, size)
			t.resized.connect(func() -> void:
				var n := minf(t.size.x, t.size.y)
				over.scale = Vector2(n, n)
				over.position = (t.size - over.scale) / 2)
			t.add_child(over)
	t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	t.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	t.custom_minimum_size = Vector2(size, size)
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return t


## Buttons beside each other, on as many lines as they take.
static func flow(gap: int = 6) -> HFlowContainer:
	var f := HFlowContainer.new()
	f.add_theme_constant_override("h_separation", gap)
	f.add_theme_constant_override("v_separation", gap)
	f.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return f


## A roll with room for the golden rim of what lies on it.
static func roll(what: Control, roll_: ScrollContainer = null) -> ScrollContainer:
	if roll_ == null:
		roll_ = ScrollContainer.new()
	roll_.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	roll_.follow_focus = true
	roll_.size_flags_vertical = Control.SIZE_EXPAND_FILL
	roll_.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var rim := MarginContainer.new()
	rim.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for side: String in ["left", "right", "top", "bottom"]:
		rim.add_theme_constant_override("margin_" + side, 5)
	what.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	rim.add_child(what)
	roll_.add_child(rim)
	return roll_


## The sheet of paper of a page that fills the screen: narrow edges on a small one.
static func spread(sheet: PanelContainer) -> void:
	var small := Pages.slim or Pages.low
	var edge := 5.0 if small else 24.0
	for side: int in [SIDE_LEFT, SIDE_TOP]:
		sheet.set_offset(side, edge)
	for side: int in [SIDE_RIGHT, SIDE_BOTTOM]:
		sheet.set_offset(side, -edge)
	sheet.add_theme_stylebox_override("panel", box(Color.WHITE, 9 if small else 22))


static func clear(box_: Node) -> void:
	for c in box_.get_children():
		box_.remove_child(c)
		c.queue_free()
