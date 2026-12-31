class_name MenuView
extends Control
## The main menu: go on with a journey, set out on a new one, begin a story, settings, and quit.
##
## It only asks; ``main.gd`` does what is chosen. While it is open the world stands still.

signal opened(id: String)            # go on with this journey
signal closed                        # back to the journey that is still open behind the menu
signal begun(seed_value: int, side: int)
signal told_story
signal tried(level: int, safe: bool)       # to the test world
signal removed(id: String)

const SIZES := [["Tiny", 17], ["Small", 33], ["Larger", 65]]
const WIDE := 720.0

var scroll: ScrollView
var settings := Callable()           # gives the controls of the page of settings; takes what shows the page again
var running := ""                    # the journey that is open behind the menu
var closes := not (OS.has_feature("web") or OS.has_feature("ios"))      # whether the game can end itself
var page := ""                       # "", "journeys", "new", "stories", "trial", "settings", "bye"

var _frame := MarginContainer.new()
var _rows := VBoxContainer.new()
var _roll := ScrollContainer.new()
var _picture := Backdrop.new()
var _number := ""                    # of the world to make
var _side := 33
var _level: int = TestWorld.LEVELS[1]        # of the party for the test world
var _safe := true


func build(with: ScrollView) -> void:
	scroll = with
	visible = false
	theme = InkTheme.choices()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var paper := ColorRect.new()
	paper.color = Color.WHITE
	paper.set_anchors_preset(Control.PRESET_FULL_RECT)
	paper.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(paper)
	add_child(_picture)
	_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_frame)
	_rows.add_theme_constant_override("separation", 10)
	_frame.add_child(InkTheme.roll(_rows, _roll))
	_roll.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN


func open(which: String = "") -> void:
	visible = true
	turn(which)


func turn(which: String) -> void:
	if which == "new" and page != "new":
		_number = str(randi_range(1, 99999))
	page = which
	fold()


## The screen or the text has another size now, or there is something else to show.
func fold() -> void:
	if not visible:
		return
	var room := get_viewport_rect().size
	var small := Pages.slim or Pages.low
	var edge := 10 if small else 48
	for side: String in ["left", "right", "top", "bottom"]:
		_frame.add_theme_constant_override("margin_" + side, edge)
	_picture.visible = page in ["", "bye"] and not Pages.slim
	var column := minf(room.x * 0.5, 480.0) if _picture.visible else WIDE
	_roll.custom_minimum_size.x = minf(column, room.x - 2 * edge)
	_picture.position = Vector2(edge + column, 0)
	_picture.size = room - Vector2(edge + column, 0)
	InkTheme.clear(_rows)
	match page:
		"journeys": _journeys()
		"new": _new()
		"stories": _stories()
		"trial": _trial()
		"settings": _settings()
		"bye": _bye()
		_: _first()
	Pages.to_top(_roll)


## The keys are on this choice, unless the page has changed again since.
func _hold(b: Control) -> void:
	if is_instance_valid(b) and b.is_inside_tree():
		b.grab_focus()


func _title(text: String) -> void:
	_rows.add_child(InkTheme.label(text, 30 if Pages.slim or Pages.low else 44 if page == "" else 34, InkTheme.TEXT, true))


func _back() -> Button:
	var b := InkTheme.button("Back", turn.bind(""), true)
	b.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	b.custom_minimum_size.x = 120
	_rows.add_child(b)
	return b


# ------------------------------------------------------------ pages ----
func _first() -> void:
	_title(ProjectSettings.get_setting("application/config/name"))
	var kept := Journeys.all()
	var next := kept.filter(func(h: Dictionary) -> bool: return h.id == running)
	if next.is_empty():
		next = kept.filter(_opens)
	if next:
		_rows.add_child(InkTheme.tall_choice("Continue", "%s. %s" % [_who(next[0]), _where(next[0])], "", _go_on.bind(next[0].id)))
	if kept:
		_rows.add_child(InkTheme.tall_choice("Journeys", "All that are kept: go on with one of them, or delete it.", str(kept.size()), turn.bind("journeys")))
	_rows.add_child(InkTheme.tall_choice("New game", "A new party, in a new world or in one you know.", "", turn.bind("new")))
	_rows.add_child(InkTheme.tall_choice("Stories", "A tale with a party and a world of its own.", "", turn.bind("stories")))
	_rows.add_child(InkTheme.tall_choice(TestWorld.TITLE, "Every dungeon and everything else the game has, close together, to try it out.", "", turn.bind("trial")))
	_rows.add_child(InkTheme.tall_choice("Settings", "Music and sounds, size of the text, pace of the world.", "", turn.bind("settings")))
	_rows.add_child(InkTheme.tall_choice("Quit", "The journey is kept as it is now." if running else "All journeys are kept.", "", _quit))
	_hold.call_deferred(_rows.get_child(1))


static func _opens(h: Dictionary) -> bool:
	return not h.get("broken", false) and not h.old


static func _who(h: Dictionary) -> String:
	return "%s, level %d" % [Words.listing(h.names), roundi(h.level)] if h.names else "Nobody"


static func _where(h: Dictionary) -> String:
	var minutes := int(h.minutes)
	var when := "day %d, %02d:%02d" % [minutes / 1440 + 1, minutes / 60 % 24, minutes % 60]
	return Words.upper("%s, %s" % [h.place, when] if h.place else when) + "."


func _journeys() -> void:
	_title("Journeys")
	_back()
	for h: Dictionary in Journeys.all():
		_rows.add_child(_journey(h))
	var first: Control = _rows.get_child(2).get_child(0) if _rows.get_child_count() > 2 else _rows.get_child(1)
	_hold.call_deferred(first)


## One of them: who travels, where they are, and when they were last played.
func _journey(h: Dictionary) -> Control:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 8)
	var b := Button.new()
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.pressed.connect(_go_on.bind(h.id))
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 2)
	all.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if h.get("broken", false):
		all.add_child(InkTheme.label("A journey that cannot be read", 18, InkTheme.TEXT, true))
	else:
		if h.looks:
			var faces := InkTheme.flow(4)
			faces.mouse_filter = Control.MOUSE_FILTER_IGNORE
			for look: String in h.looks:
				faces.add_child(InkTheme.picture(look, 40 if Pages.slim else 52))
			all.add_child(faces)
		all.add_child(InkTheme.label(_who(h), 18, InkTheme.TEXT, true))
		if h.story:
			all.add_child(InkTheme.label(h.story, 15, InkTheme.RED, true))
		all.add_child(InkTheme.label(_where(h) + (" The party has fallen and goes on from its last array stone." if h.fallen_back else ""), 15, InkTheme.TEXT, true))
		all.add_child(InkTheme.label("World %d. Last played on %s." % [int(h.world), _date(h.played)], 14, InkTheme.DIM, true))
		if h.old:
			all.add_child(InkTheme.label("The rules of the game have changed too much since: this version cannot open it.", 14, InkTheme.RED, true))
	b.disabled = not _opens(h)
	all.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	b.add_child(all)
	InkTheme.fit(b, all)
	line.add_child(b)
	var away := InkTheme.button("Delete", _ask_remove.bind(h), true)
	away.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	line.add_child(away)
	return line


static func _date(unix: float) -> String:
	var t := Time.get_datetime_dict_from_unix_time(int(unix) + int(Time.get_time_zone_from_system().bias) * 60)
	return "%04d-%02d-%02d, %02d:%02d" % [t.year, t.month, t.day, t.hour, t.minute]


func _ask_remove(h: Dictionary) -> void:
	scroll.tell("Delete this journey for good?", [_who(h) + "." if h.has("names") else ""], 420, [["Delete it", func() -> void:
		Journeys.remove(h.id)
		if h.id == running:
			running = ""
		removed.emit(h.id)
		turn("journeys" if Journeys.all() else "")]])


func _go_on(id: String) -> void:
	if id == running:
		closed.emit()
	else:
		opened.emit(id)


func _new() -> void:
	_title("New game")
	_back()
	_rows.add_child(InkTheme.label("First the world, then the party, then the place where it begins.", 17, InkTheme.TEXT, true))
	_rows.add_child(InkTheme.label("Number of the world", 19, InkTheme.RED))
	_rows.add_child(InkTheme.label("The same number and size always give the same world.", 15, InkTheme.DIM, true))
	var line := InkTheme.flow(8)
	var number := LineEdit.new()
	number.text = _number
	number.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_NUMBER
	number.max_length = 9
	number.custom_minimum_size = Vector2(150, 44)
	number.text_changed.connect(func(t: String) -> void: _number = t)
	number.text_submitted.connect(func(_t: String) -> void: _begin())
	line.add_child(number)
	line.add_child(InkTheme.button("Another number", func() -> void:
		_number = str(randi_range(1, 99999))
		number.text = _number, true))
	_rows.add_child(line)
	var sizes := {}
	var known := {}                                          # worlds the player has been to
	for h: Dictionary in Journeys.all():
		if not h.get("broken", false) and not h.story:
			known[Vector2i(int(h.world), int(h.side))] = true
	if known:
		_rows.add_child(InkTheme.label("Or a world you have been to", 15, InkTheme.DIM, true))
		var worlds := InkTheme.flow(8)
		for w: Vector2i in known.keys().slice(0, 6):
			var named := SIZES.filter(func(s: Array) -> bool: return s[1] == w.y)
			worlds.add_child(InkTheme.button("%d%s" % [w.x, ", " + named[0][0].to_lower() if named else ""], func() -> void:
				_number = str(w.x)
				number.text = _number
				_side = w.y
				for side: int in sizes:
					sizes[side].set_pressed_no_signal(side == _side), true))
		_rows.add_child(worlds)
	_rows.add_child(InkTheme.label("Size", 19, InkTheme.RED))
	var choice := InkTheme.flow(8)
	for s: Array in SIZES:
		var b := InkTheme.button(s[0], func() -> void:
			_side = s[1]
			for side: int in sizes:
				sizes[side].set_pressed_no_signal(side == _side), true)
		b.toggle_mode = true
		b.set_pressed_no_signal(s[1] == _side)
		b.custom_minimum_size.x = 100
		sizes[s[1]] = b
		choice.add_child(b)
	_rows.add_child(choice)
	var go := InkTheme.button("Make this world", _begin, true)
	go.custom_minimum_size.y = 54
	_rows.add_child(go)
	_hold.call_deferred(go)


func _begin() -> void:
	begun.emit(int(_number) if _number.is_valid_int() else randi_range(1, 99999), _side)


func _stories() -> void:
	_title("Stories")
	_back()
	_rows.add_child(InkTheme.label(Story.TITLE, 22, InkTheme.RED, true))
	var faces := InkTheme.flow(6)
	for f: Array in Story.FRIENDS:
		faces.add_child(InkTheme.picture("%s/%s/%s" % [f[1], f[2], f[3]], 90))
	_rows.add_child(faces)
	var names := Story.FRIENDS.map(func(f: Array) -> String: return f[0])
	_rows.add_child(InkTheme.label("%s grew up in the same village, and %s the cat grew up with them. This spring they are old enough to ask the %s to take them in." % [Words.listing(names), Story.CAT, Story.SECT], 17, InkTheme.TEXT, true))
	_rows.add_child(InkTheme.label("For a party of three. The world, the party and the place where it begins are given. All other journeys are kept.", 15, InkTheme.DIM, true))
	var go := InkTheme.button("Begin the story", func() -> void: told_story.emit(), true)
	go.custom_minimum_size.y = 54
	_rows.add_child(go)
	_hold.call_deferred(go)


func _trial() -> void:
	_title(TestWorld.TITLE)
	_back()
	_rows.add_child(InkTheme.label("All twelve kinds of dungeon, a town of every people, bridges, lakes, cliffs, caves, ore and dangerous land lie around one city. A list takes the party to each of them at once.", 17, InkTheme.TEXT, true))
	_rows.add_child(InkTheme.label("Six ready heroes with good gear and much gold set out. All other journeys are kept.", 15, InkTheme.DIM, true))
	_rows.add_child(InkTheme.label("Level of the party", 19, InkTheme.RED))
	_rows.add_child(InkTheme.label("The dungeons begin at level 2 and grow harder up to level 27.", 15, InkTheme.DIM, true))
	var line := InkTheme.flow(8)
	var levels := {}
	for level: int in TestWorld.LEVELS:
		var b := InkTheme.button(str(level), func() -> void:
			_level = level
			for l: int in levels:
				levels[l].set_pressed_no_signal(l == level), true)
		b.toggle_mode = true
		b.set_pressed_no_signal(level == _level)
		b.custom_minimum_size.x = 70
		levels[level] = b
		line.add_child(b)
	_rows.add_child(line)
	_rows.add_child(InkTheme.label("When the party is beaten", 19, InkTheme.RED))
	var ends := InkTheme.flow(8)
	var both: Array[Button] = []
	for row: Array in [["It gets up again", true], ["The game is over", false]]:
		var b := InkTheme.button(row[0], func() -> void:
			_safe = row[1]
			both[0].set_pressed_no_signal(_safe)
			both[1].set_pressed_no_signal(not _safe), true)
		b.toggle_mode = true
		b.set_pressed_no_signal(row[1] == _safe)
		both.append(b)
		ends.add_child(b)
	_rows.add_child(ends)
	var go := InkTheme.button("Go to the test world", func() -> void: tried.emit(_level, _safe), true)
	go.custom_minimum_size.y = 54
	_rows.add_child(go)
	_hold.call_deferred(go)


func _settings() -> void:
	_title("Settings")
	var back := _back()
	for c: Control in settings.call(turn.bind("settings")):
		_rows.add_child(c)
	_hold.call_deferred(back)


## A page of a browser cannot close itself, and an app on an iPad should not.
func _quit() -> void:
	if closes:
		get_tree().quit()
	else:
		turn("bye")


func _bye() -> void:
	_title("Until next time")
	_rows.add_child(InkTheme.label("Your journeys are kept on this device. You can close this %s now." % ("tab" if OS.has_feature("web") else "app"), 18, InkTheme.TEXT, true))
	var b := InkTheme.button("Back to the main menu", turn.bind(""), true)
	_rows.add_child(b)
	_hold.call_deferred(b)


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or scroll.visible or not event is InputEventKey or not event.pressed or event.keycode != KEY_ESCAPE:
		return
	if page:
		turn("")
	elif running and not event.echo:
		closed.emit()
	get_viewport().set_input_as_handled()


## A dragon in ink beside the menu, as soon as it is painted.
class Backdrop extends Control:
	const WHO := "dragon"

	func _init() -> void:
		mouse_filter = MOUSE_FILTER_IGNORE

	func _ready() -> void:
		Studio.me().painted.connect(_painted)
		resized.connect(queue_redraw)

	func _painted(_name: String) -> void:
		queue_redraw()

	func _draw() -> void:
		var side := minf(size.x, size.y) * 0.94
		var box := Rect2((size - Vector2(side, side)) / 2, Vector2(side, side))
		var fine := Studio.picture(BeastView.strokes(WHO), Studio.pixels(self, side))
		if fine:
			draw_texture_rect(fine, box, false)
