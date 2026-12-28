class_name FishView
extends Control
## Fishing: who holds the rod and what is on the hook, the wait, and the struggle at the bar. See ``Fishing`` for the rules.
##
## In the struggle a tap anywhere on the page, the button, Space or Enter pulls. Escape lets the fish go, or leaves.

signal opened
signal cast(who: Hero, bait: Dictionary)            # the line goes out: the game answers with ``bites`` or ``nothing``
signal landed(who: Hero, fish: Dictionary)
signal lost(who: Hero, fish: Dictionary, bait: Dictionary)
signal cleaned(key: String)

enum { CHOOSE, WAIT, PULL, DONE }
const BITES_AFTER := Vector2(1.2, 2.6)              # seconds until something happens
const FLASH := 0.35
const WATER := Color8(112, 156, 186)
const RIPE := Color8(120, 160, 92)

var party: Party
var place := {}                      # {"water", "level", "warmth", "night", "missed"}
var who: Hero
var bait := {}
var state := CHOOSE
var struggle: Fishing.Struggle
var fish := {}
var scroll: ScrollView

var _sheet := PanelContainer.new()
var _rows := VBoxContainer.new()
var _roll: ScrollContainer
var _middle := CenterContainer.new()
var _bar := Bar.new()
var _told := InkTheme.label("", 17, InkTheme.TEXT, true)
var _wait := 0.0
var _then := Callable()
var _calm := 0.0                     # seconds after the end in which a pull that comes late chooses nothing


func _init() -> void:
	theme = InkTheme.choices()
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_middle.set_anchors_preset(Control.PRESET_FULL_RECT)
	_middle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_middle)
	_middle.add_child(_sheet)
	_rows.add_theme_constant_override("separation", 8)
	_roll = InkTheme.roll(_rows)
	_sheet.add_child(_roll)
	_bar.view = self
	_rows.minimum_size_changed.connect(_fit)


func open(party_: Party, place_: Dictionary) -> void:
	party = party_
	place = place_
	if who == null or who not in Fishing.anglers(party):
		who = Fishing.best(party)
	state = CHOOSE
	_told.text = ""
	visible = true
	opened.emit()
	show_page()


func close() -> void:
	if state == WAIT:
		return
	visible = false
	state = CHOOSE
	struggle = null


func fold() -> void:
	if visible:
		_fit()


## As large as what is on it, and no larger than the screen.
func _fit() -> void:
	if not is_inside_tree():
		return
	var small := Pages.slim or Pages.low
	_sheet.add_theme_stylebox_override("panel", InkTheme.box(Color.WHITE, 10 if small else 22))
	var room := get_viewport_rect().size - Vector2(26, 26) - Vector2.ONE * (20 if small else 44)
	_roll.custom_minimum_size = Vector2(minf(620, room.x), minf(_rows.get_combined_minimum_size().y + 12, room.y))
	_bar.custom_minimum_size.y = 118 if Pages.low else 150


# ------------------------------------------------------------------ pages ----
func show_page() -> void:
	if _bar.get_parent():
		_bar.get_parent().remove_child(_bar)
	if _told.get_parent():
		_told.get_parent().remove_child(_told)
	InkTheme.clear(_rows)
	match state:
		CHOOSE: _choose()
		WAIT, PULL: _struggle()
		DONE: _done()
	_fit()


func _button(text: String, does: Callable, in_: Control = _rows) -> Button:
	var b := InkTheme.button(text, does, true)
	in_.add_child(b)
	return b


func _choose() -> void:
	var rod := Fishing.rod(party)
	var have := Fishing.baits(party)
	if not have.any(func(t: Array) -> bool: return t[0].key == bait.get("key", "")):
		bait = have[0][0] if have else {}
	_rows.add_child(InkTheme.label("Fishing in the %s" % Fishing.WATERS[place.water], 23))
	_rows.add_child(_told)
	_told.visible = _told.text != ""
	if rod.is_empty() or bait.is_empty():
		_rows.add_child(InkTheme.label("The party has no fishing rod. General stores sell them." if rod.is_empty() else "The party has no bait. General stores sell worms and dough, and small animals leave better things behind.", 17, InkTheme.TEXT, true))
	var known := _known()
	_rows.add_child(InkTheme.label("Known to live here: %s." % ", ".join(known) if known else "Nobody in the party knows yet what lives here.", 15, InkTheme.DIM, true))
	if place.missed >= Fishing.WARY:
		_rows.add_child(InkTheme.label("Many fish have been taken here, and the rest are wary. Another place, or another day, would be better.", 15, InkTheme.RED, true))
	_rows.add_child(InkTheme.label("Who holds the rod%s" % (": " + rod.name if rod else ""), 16, InkTheme.RED))
	var people := InkTheme.flow()
	for h: Hero in Fishing.anglers(party):
		var b := _button("%s, %d" % [h.name, h.skill(Fishing.SKILL)], func() -> void:
			who = h
			show_page(), people)
		b.toggle_mode = true
		b.set_pressed_no_signal(h == who)
	_rows.add_child(people)
	if have:
		_rows.add_child(InkTheme.label("On the hook", 16, InkTheme.RED))
		var hooks := InkTheme.flow()
		for t: Array in have:
			var b := _button("%s%s" % [t[0].name, "" if t[0].get("lasts", false) else " x %d" % t[1]], func() -> void:
				bait = t[0]
				show_page(), hooks)
			b.toggle_mode = true
			b.set_pressed_no_signal(t[0].key == bait.key)
		_rows.add_child(hooks)
		_rows.add_child(InkTheme.label("%s. Quality %d of 4, for fish that like %s." % [Words.upper(bait.description) if bait.description else bait.name, bait.bait, Fishing.SORTS.get(bait.bait_sort, bait.bait_sort)], 15, InkTheme.DIM, true))
	var catch := Fishing.catch_of(party)
	if catch:
		_rows.add_child(InkTheme.label("The catch", 16, InkTheme.RED))
		var board := InkTheme.flow()
		for t: Array in catch:
			_button("Clean: %s x %d" % [t[0].name, t[1]], func() -> void: cleaned.emit(t[0].key), board)
		_rows.add_child(board)
	var does := InkTheme.flow(10)
	_rows.add_child(does)
	if rod and bait:
		_button("Cast the line", throw_line, does).grab_focus.call_deferred()
	var out := _button("Leave", close, does)
	if rod.is_empty() or bait.is_empty():
		out.grab_focus.call_deferred()


## Names of the fish of this water that somebody has caught before.
func _known() -> Array:
	return Fishing.shoal(place.water, place.level, place.warmth, place.night).map(func(r: Array) -> Dictionary: return r[0]).filter(func(f: Dictionary) -> bool:
		return party.members.any(func(h: Hero) -> bool: return Fishing.record(h, f.key)[0] > 0)).map(func(f: Dictionary) -> String: return f.name)


func _struggle() -> void:
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 12)
	_rows.add_child(top)
	if state == PULL and Fishing.senses(who, fish.key):
		top.add_child(InkTheme.picture(fish.look, 74))
	var words := VBoxContainer.new()
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(words)
	words.add_child(InkTheme.label("The line is out" if state == WAIT else fish.name if Fishing.senses(who, fish.key) else _heft(), 23, InkTheme.TEXT, true))
	words.add_child(_told)
	_told.visible = true
	_rows.add_child(_bar)
	_bar.queue_redraw()
	if state == PULL:
		var b := _button("Pull!", func() -> void: pass)      # the press itself pulls, see ``_input``: to wait until the finger is lifted would be too late
		b.custom_minimum_size.y = 64
		b.focus_mode = Control.FOCUS_NONE
		_rows.add_child(InkTheme.label("Pull while the mark is in the green range: tap, or press Space. Escape lets it go.", 14, InkTheme.DIM, true))


## What a hand on the line can tell of a fish nobody knows.
func _heft() -> String:
	var k: float = fish.strength / float(maxi(1, Fishing.rod(party).get("strength", 1)))
	return "Something small bites" if k < 0.4 else "Something bites" if k < 0.9 else "Something heavy bites" if k < 1.6 else "Something mighty bites"


func _done() -> void:
	if struggle and struggle.won:
		var pic := InkTheme.picture(fish.look, 190 if not Pages.low else 80)
		pic.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		_rows.add_child(pic)
		_rows.add_child(InkTheme.label(fish.name, 23))
	else:
		_rows.add_child(InkTheme.label("Gone" if struggle else "Nothing bites", 23))
	_rows.add_child(_told)
	_told.visible = true
	if struggle and struggle.won:
		_rows.add_child(InkTheme.label(Rules.item(fish.key).about, 15, InkTheme.DIM, true))
	var does := InkTheme.flow(10)
	_rows.add_child(does)
	if Fishing.rod(party) and Fishing.baits(party).any(func(t: Array) -> bool: return t[0].key == bait.key):
		_button("Cast again", throw_line, does).grab_focus.call_deferred()
	_button("Rod, bait and catch", func() -> void:
		if _calm <= 0:
			state = CHOOSE
			_told.text = ""
			show_page(), does)
	_button("Leave", func() -> void:
		if _calm <= 0:
			close(), does)


# --------------------------------------------------------------- the course ----
func throw_line() -> void:
	if state in [WAIT, PULL] or _calm > 0:
		return
	state = WAIT
	struggle = null
	fish = {}
	_told.text = "%s waits." % who.name
	_wait = randf_range(BITES_AFTER.x, BITES_AFTER.y)
	_then = Callable()
	Sounds.play("swing_lash", 0.4, 1.3)
	Sounds.play("water", 0.7, 1.2, 0.35)
	show_page()
	cast.emit(who, bait)


## The answer of the game to a cast. What it is shows when the wait is over.
func nothing(line: String) -> void:
	_then = func() -> void: _finish(line)


func bites(f: Dictionary, s: Fishing.Struggle) -> void:
	_then = func() -> void:
		fish = f
		struggle = s
		state = PULL
		_told.text = ""
		_bar.flash = 0.0
		Sounds.play("water", 1.0, 0.9)
		show_page()


## Something came in between, such as an attack.
func break_off() -> void:
	state = CHOOSE
	struggle = null
	visible = false


func say(line: String) -> void:
	_told.text = line
	_told.visible = line != ""


func _finish(line: String) -> void:
	state = DONE
	_calm = 0.4
	_told.text = line
	show_page()


func _process(delta: float) -> void:
	if not visible:
		return
	_calm = maxf(0.0, _calm - delta)
	if state == WAIT:
		_wait -= delta
		if _wait <= 0 and _then.is_valid():
			var then := _then
			_then = Callable()
			then.call()
	elif state == PULL and not scroll.visible:
		if struggle.pass_time(minf(delta, 0.1)):
			_missed("Too long: the fish takes line.")
	_bar.tick(delta)


func pull() -> void:
	if state != PULL or struggle.over:
		return
	if struggle.pull():
		_bar.good = true
		_bar.flash = FLASH
		Sounds.play("water", 0.8, 1.0 + 0.08 * struggle.done)
		if struggle.over:
			landed.emit(who, fish)
		else:
			say("It comes nearer.")
	else:
		_missed("The line groans.")


func _missed(line: String) -> void:
	_bar.good = false
	_bar.flash = FLASH
	Sounds.play("on_wood", 0.7, 1.4)
	if struggle.over:
		lost.emit(who, fish, bait)
	else:
		say(line)


func _input(event: InputEvent) -> void:
	if not visible or scroll.visible:
		return
	if event is InputEventMouseButton and state == PULL and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		pull()
		get_viewport().set_input_as_handled()
		return
	if not event is InputEventKey or not event.pressed:
		return
	if state in [WAIT, PULL]:
		if not event.echo and state == PULL:
			if event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
				pull()
			elif event.keycode == KEY_ESCAPE:
				struggle.over = true
				lost.emit(who, fish, bait)
		get_viewport().set_input_as_handled()
	elif event.keycode == KEY_ESCAPE:
		close()
		get_viewport().set_input_as_handled()
	elif event.echo and event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER] or _calm > 0:
		get_viewport().set_input_as_handled()


## The bar, the range on it, how near the fish is and what the line still holds.
class Bar extends Control:
	var view: FishView
	var flash := 0.0
	var good := false
	var _time := 0.0

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		size_flags_horizontal = Control.SIZE_EXPAND_FILL

	func tick(delta: float) -> void:
		_time += delta
		flash = maxf(0.0, flash - delta)
		if is_visible_in_tree():
			queue_redraw()

	func _draw() -> void:
		var s := view.struggle
		if view.state != FishView.PULL or s == null:
			_float()
			return
		var ink := InkMesh.SUMI
		var tall := 46.0
		var bar := Rect2(8, size.y / 2 - tall / 2, size.x - 16, tall)
		draw_rect(bar, Color8(248, 245, 236))
		var range_ := Rect2(bar.position.x + s.from * bar.size.x, bar.position.y, s.wide * bar.size.x, tall)
		draw_rect(Rect2(bar.position, Vector2(bar.size.x * s.mark, tall)), Color(FishView.WATER, 0.45))
		draw_rect(range_, Color(FishView.RIPE, 0.75 if s.inside() else 0.45))
		for x: float in [range_.position.x, range_.end.x]:
			draw_line(Vector2(x, bar.position.y - 5), Vector2(x, bar.end.y + 5), Color8(66, 96, 52), 3, true)
		if flash > 0:
			draw_rect(bar, Color(FishView.RIPE if good else InkTheme.RED, 0.6 * flash / FishView.FLASH))
		draw_rect(bar, ink, false, 2.5)
		var at := bar.position.x + bar.size.x * s.mark            # a hook on its line
		draw_line(Vector2(at, bar.position.y - 12), Vector2(at, bar.end.y + 4), ink, 4, true)
		draw_arc(Vector2(at - 6, bar.end.y + 4), 6, 0, PI, 12, ink, 3, true)
		var font := get_theme_default_font()
		var above := bar.position.y - 24
		draw_string(font, Vector2(8, above + 6), "The fish", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, InkTheme.DIM)
		for i in range(s.need):
			var c := Vector2(80 + i * 19, above)
			draw_circle(c, 6.5, FishView.WATER if i < s.done else Color.WHITE, true, -1, true)
			draw_circle(c, 6.5, ink, false, 1.8, true)
		var below := bar.end.y + 26
		draw_string(font, Vector2(8, below + 6), "The line", HORIZONTAL_ALIGNMENT_LEFT, -1, 14, InkTheme.DIM)
		for i in range(s.line):
			draw_line(Vector2(76 + i * 26, below), Vector2(94 + i * 26, below), InkTheme.RED if s.line == 1 else ink, 5, true)

	## A float on the water while nothing bites.
	func _float() -> void:
		var middle := size / 2 + Vector2(0, 14 + 3 * sin(_time * 2.4))
		for k in range(3):
			var r := fposmod(_time * 0.35 + k / 3.0, 1.0)
			draw_set_transform(Vector2(size.x / 2, size.y / 2 + 22), 0, Vector2(1, 0.3))
			draw_circle(Vector2.ZERO, 14 + 100 * r, Color(FishView.WATER, 0.8 * (1 - r)), false, 3, true)
		draw_set_transform(Vector2.ZERO)
		draw_line(middle + Vector2(0, -20), Vector2(size.x * 0.86, 0), Color(InkMesh.SUMI, 0.6), 1.5, true)
		draw_line(middle + Vector2(0, -20), middle + Vector2(0, 14), InkMesh.SUMI, 3, true)
		draw_circle(middle, 9, InkTheme.RED, true, -1, true)
		draw_circle(middle, 9, InkMesh.SUMI, false, 2, true)
