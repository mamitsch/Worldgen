class_name FishView
extends GameSheet
## Fishing: who holds the rod and what is on the hook, the wait, and the struggle at the bar. See ``Fishing`` for the rules.
##
## In the struggle a tap anywhere but on "Let go", Space or Enter pulls. Escape lets the fish go, or leaves.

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

var _rows := VBoxContainer.new()     # the page on which rod and bait are chosen; the others are those of ``GameSheet``
var _roll: ScrollContainer
var _bar := Bar.new()
var _look := CenterContainer.new()   # the fish: small beside the bar, large when it is landed
var _about := InkTheme.label("", 15, InkTheme.DIM, true)
var _told := ""
var _left := VBoxContainer.new()      # on a low screen: the field, and the buttons below it
var _wait := 0.0
var _then := Callable()


func _init() -> void:
	super()
	_rows.add_theme_constant_override("separation", 8)
	_roll = InkTheme.roll(_rows)
	_sheet.add_child(_roll)
	_bar.view = self
	field.add_child(_bar)
	field.add_child(_look)
	_bar.set_anchors_preset(Control.PRESET_FULL_RECT)
	_look.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_head.add_child(_about)
	_left.alignment = BoxContainer.ALIGNMENT_CENTER
	_state.visible = false               # the bar itself shows what the line holds
	_rows.minimum_size_changed.connect(fold)


func begin(party_: Party, place_: Dictionary) -> void:
	party = party_
	place = place_
	if who == null or who not in Fishing.anglers(party):
		who = Fishing.best(party)
	state = CHOOSE
	_told = ""
	visible = true
	opened.emit()
	show_page()


func close() -> void:
	if state == WAIT:
		return
	visible = false
	state = CHOOSE
	struggle = null


## The page of choices is as large as what is on it, the others have a field as wide as the screen allows, for the bar does not shrink.
func fold() -> void:
	if not visible or not is_inside_tree():
		return
	_split.visible = state != CHOOSE
	_roll.visible = state == CHOOSE
	var room := size - Vector2(84, 74)
	if state == CHOOSE:
		_roll.custom_minimum_size = Vector2(minf(620, room.x), minf(_rows.get_combined_minimum_size().y + 12, room.y))
		_middle()
		return
	if Pages.low:
		room.x -= clampf(room.x * 0.32, 170, 280) + 12
	_want = Vector2(minf(620, room.x), 190 if _won() and not Pages.low and not Pages.slim else 150)
	_title.visible = not ((Pages.low or Pages.slim) and _won())             # the words name it as well
	if _left.get_parent():
		_split.remove_child(_left)
		_row.reparent(_foot, false)
	super()
	if Pages.low:
		_split.add_child(_left)
		_split.move_child(_left, 0)
		field.reparent(_left, false)
		_row.reparent(_left, false)


func _won() -> bool:
	return state == DONE and struggle != null and struggle.won


# ------------------------------------------------------------------ pages ----
func show_page() -> void:
	InkTheme.clear(_rows)
	InkTheme.clear(_look)
	_about.visible = false
	buttons([])
	match state:
		CHOOSE: _choose()
		WAIT, PULL: _struggle()
		DONE: _done()
	fold()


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
	if _told:
		_rows.add_child(InkTheme.label(_told, 17, InkTheme.TEXT, true))
	if rod.is_empty() or bait.is_empty():
		_rows.add_child(InkTheme.label("The party has no fishing rod. General stores sell them." if rod.is_empty() else "The party has no bait. General stores sell worms and dough, and small animals leave better things behind.", 17, InkTheme.TEXT, true))
	var known := _known()
	_rows.add_child(InkTheme.label("Known to live here: %s." % ", ".join(known) if known else "Nobody in the party knows yet what lives here.", 15, InkTheme.DIM, true))
	_rows.add_child(InkTheme.label("The fish are as strong as the land around them, about level %d." % maxi(1, Rules.rounded(place.level)), 15, InkTheme.DIM, true))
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
	var known := state == PULL and Fishing.senses(who, fish.key)
	open("The line is out" if state == WAIT else fish.name if known else _heft(), _told if _told else "Pull while the mark is in the green range: tap, or press Space.", _want)
	if known:
		_look.add_child(InkTheme.picture(fish.look, 48))
		_look.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE)
	if state == PULL:
		buttons([["Pull!", func() -> void: pass], ["Let go", _leave]])      # the press itself pulls, see ``_input``: to wait until the finger is lifted would be too late
		for b: Button in _row.get_children():
			b.focus_mode = Control.FOCUS_NONE
		_row.get_child(0).custom_minimum_size = Vector2(150 if Pages.slim else 300, 48 if Pages.low else 60)


## What a hand on the line can tell of a fish nobody knows.
func _heft() -> String:
	var k: float = fish.strength / float(maxi(1, Fishing.rod(party).get("strength", 1)))
	return "Something small bites" if k < 0.4 else "Something bites" if k < 0.9 else "Something heavy bites" if k < 1.6 else "Something mighty bites"


func _done() -> void:
	open(fish.name if _won() else "Gone" if struggle else "Nothing bites", _told, _want)
	if _won():
		_look.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		_look.add_child(InkTheme.picture(fish.look, 150 if Pages.low or Pages.slim else 190))
		_about.text = Rules.item(fish.key).about
		_about.visible = not Pages.low
	var does := [["Rod, bait and catch", _back], ["Leave", close]]
	if Fishing.rod(party) and Fishing.baits(party).any(func(t: Array) -> bool: return t[0].key == bait.key):
		does.push_front(["Cast again", throw_line])
	buttons(does, true)


func _back() -> void:
	state = CHOOSE
	_told = ""
	show_page()


# --------------------------------------------------------------- the course ----
func throw_line() -> void:
	if state in [WAIT, PULL] or _deaf > 0:
		return
	state = WAIT
	struggle = null
	fish = {}
	_told = "%s waits." % who.name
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
		_told = ""
		_bar.flash = 0.0
		Sounds.play("water", 1.0, 0.9)
		show_page()


## Something came in between, such as an attack.
func break_off() -> void:
	state = CHOOSE
	struggle = null
	visible = false


func say(line: String) -> void:
	_told = line
	super(line)


func _finish(line: String) -> void:
	state = DONE
	pause()
	_told = line
	show_page()


func _process(delta: float) -> void:
	super(delta)
	if not visible:
		return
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
	if event is InputEventMouseButton and event.pressed:
		if _deaf > 0:
			accept_event()
		elif state == PULL and event.button_index == MOUSE_BUTTON_LEFT and not _row.get_child(1).get_global_rect().has_point(event.position):
			pull()
			accept_event()
	elif event is InputEventKey and event.pressed:
		var goes: bool = event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]
		if event.keycode == KEY_ESCAPE and not event.echo and _deaf <= 0:
			_leave()
		elif state == PULL and goes and not event.echo:
			pull()
		elif state not in [WAIT, PULL] and _deaf <= 0 and not (event.echo and goes):
			return
		accept_event()


func _leave() -> void:
	if state == PULL:
		struggle.over = true
		lost.emit(who, fish, bait)
	else:
		close()


## The bar, the range on it, how near the fish is and what the line still holds.
class Bar extends Control:
	var view: FishView
	var flash := 0.0
	var good := false
	var _time := 0.0

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func tick(delta: float) -> void:
		_time += delta
		flash = maxf(0.0, flash - delta)
		if is_visible_in_tree():
			queue_redraw()

	func _draw() -> void:
		var s := view.struggle
		if view.state != FishView.PULL or s == null:
			if not view._won():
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
		if view.state != FishView.WAIT:
			return
		draw_line(middle + Vector2(0, -20), Vector2(size.x * 0.86, 0), Color(InkMesh.SUMI, 0.6), 1.5, true)
		draw_line(middle + Vector2(0, -20), middle + Vector2(0, 14), InkMesh.SUMI, 3, true)
		draw_circle(middle, 9, InkTheme.RED, true, -1, true)
		draw_circle(middle, 9, InkMesh.SUMI, false, 2, true)
