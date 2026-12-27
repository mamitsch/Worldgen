class_name PartyView
extends Control
## The party while it travels: a strip with everybody, and a sheet for each hero with gear, skills, spells and body.
##
## Keys on a sheet: left and right go to the next hero, Tab to the next page, up and down along it, Enter puts something on or takes
## it off, Escape or C closes. On a touch screen everything has a button.

signal changed                       # somebody put something on, or the order of the party is another one
signal opened

const PAGES := ["Gear", "Skills", "Spells", "Body"]
const GROUPS := [["Pouches", ["bag"]], ["Weapons and ammunition", ["weapon", "ammo"]], ["Armour", ["armor", "shield"]], ["Jewellery", ["accessory"]],
	["Pills, talismans and tools", ["potion", "bomb", "scroll", "wand", "instrument", "treasure"]], ["Supplies and light", ["supply", "light"]],
	["Trophies and materials", ["trophy", "material"]]]

var party: Party
var at := 0
var page := 0

var _strip := HBoxContainer.new()
var _sheet := PanelContainer.new()
var _left := VBoxContainer.new()
var _tabs := {}
var _roll := ScrollContainer.new()
var _rows := VBoxContainer.new()
var _note := InkTheme.label("", 15, InkTheme.DIM, true)


func _init() -> void:
	theme = InkTheme.choices()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_strip.add_theme_constant_override("separation", 6)
	_strip.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	_strip.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_strip.offset_top = 18
	_strip.offset_right = -20
	_strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_strip)
	_build_sheet()


func _build_sheet() -> void:
	_sheet.visible = false
	_sheet.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side: int in [SIDE_LEFT, SIDE_TOP]:
		_sheet.set_offset(side, 24)
	for side: int in [SIDE_RIGHT, SIDE_BOTTOM]:
		_sheet.set_offset(side, -24)
	add_child(_sheet)
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 28)
	_sheet.add_child(columns)
	_left.custom_minimum_size.x = 310
	_left.add_theme_constant_override("separation", 6)
	columns.add_child(_left)
	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 10)
	columns.add_child(right)
	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 6)
	right.add_child(tabs)
	for i in range(PAGES.size()):
		_tabs[i] = _button(PAGES[i], turn_to.bind(i))
		_tabs[i].toggle_mode = true
		tabs.add_child(_tabs[i])
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tabs.add_child(gap)
	for b: Array in [["<", _next.bind(-1)], [">", _next.bind(1)], ["Close", close]]:
		tabs.add_child(_button(b[0], b[1]))
	_roll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_roll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_roll.follow_focus = true
	right.add_child(_roll)
	var rim := MarginContainer.new()
	rim.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for side: String in ["left", "right", "top", "bottom"]:
		rim.add_theme_constant_override("margin_" + side, 5)
	_roll.add_child(rim)
	_rows.add_theme_constant_override("separation", 4)
	rim.add_child(_rows)
	right.add_child(_note)


func _button(text: String, does: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(54, 44)
	b.focus_mode = Control.FOCUS_NONE
	b.pressed.connect(does)
	return b


func show_party(p: Party) -> void:
	party = p
	at = clampi(at, 0, party.members.size() - 1)
	refresh()


func refresh() -> void:
	InkTheme.clear(_strip)
	for i in range(party.members.size()):
		var h := party.members[i]
		var b := _button("", open.bind(i))
		b.custom_minimum_size = Vector2(76, 96)
		b.tooltip_text = "%s, level %d %s" % [h.name, h.level, h.cls().name]
		var box := VBoxContainer.new()
		box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 5)
		box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		box.add_theme_constant_override("separation", 1)
		var figure := InkTheme.picture(h.look(), 56)
		figure.modulate.a = 1.0 if h.alive() else 0.35
		box.add_child(figure)
		var name_ := InkTheme.label(h.name, 13)
		name_.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		name_.clip_text = true
		box.add_child(name_)
		box.add_child(InkTheme.bar(h.hp / float(h.max_hp), InkTheme.RED, 6))
		b.add_child(box)
		_strip.add_child(b)
	if _sheet.visible:
		_show()


# ------------------------------------------------------------- sheet ----
func is_open() -> bool:
	return _sheet.visible


func open(i: int) -> void:
	at = clampi(i, 0, party.members.size() - 1)
	_sheet.visible = true
	_strip.visible = false
	opened.emit()
	_note.text = ""
	_show()


func close() -> void:
	_sheet.visible = false
	_strip.visible = true


func turn_to(i: int) -> void:
	page = posmod(i, PAGES.size())
	_note.text = ""
	_show()


func _next(step: int) -> void:
	at = posmod(at + step, party.members.size())
	_note.text = ""
	_show()


func _input(event: InputEvent) -> void:
	if not _sheet.visible or not event is InputEventKey or not is_visible_in_tree():
		return
	if not event.pressed:
		return                                               # whoever noted that a key went down has to hear that it is up again
	match event.keycode:
		KEY_LEFT: _next(-1)
		KEY_RIGHT: _next(1)
		KEY_TAB: turn_to(page + (-1 if event.shift_pressed else 1))
		KEY_ESCAPE, KEY_C: close()
		KEY_UP, KEY_DOWN when _roll.get_viewport().gui_get_focus_owner() == null:
			_roll.scroll_vertical += 60 if event.keycode == KEY_DOWN else -60
		KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			return
		_:
			if event.keycode >= KEY_1 and event.keycode < KEY_1 + party.members.size():
				_next(event.keycode - KEY_1 - at)
	get_viewport().set_input_as_handled()


func _show() -> void:
	var h := party.members[at]
	for i: int in _tabs:
		_tabs[i].set_pressed_no_signal(i == page)
	InkTheme.clear(_left)
	InkTheme.clear(_rows)
	_show_hero(h)
	[_show_gear, _show_skills, _show_spells, _show_body][page].call(h)
	_roll.scroll_vertical = 0


func _pair(into: Control, what: String, value: String, colour: Color = InkTheme.TEXT) -> void:
	var line := HBoxContainer.new()
	var word := InkTheme.label(what, 16, InkTheme.DIM)
	word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(word)
	line.add_child(InkTheme.label(value, 16, colour))
	into.add_child(line)


func _show_hero(h: Hero) -> void:
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 10)
	top.add_child(InkTheme.picture(h.look(), 150))
	var words := VBoxContainer.new()
	words.alignment = BoxContainer.ALIGNMENT_CENTER
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	words.add_child(InkTheme.label(h.name, 24))
	words.add_child(InkTheme.label(h.people_name(), 16, InkTheme.DIM))
	words.add_child(InkTheme.label(h.cls().name, 16, InkTheme.DIM, true))
	words.add_child(InkTheme.label("Level %d" % h.level, 16, InkTheme.DIM))
	top.add_child(words)
	_left.add_child(top)
	for b: Array in [["Life", h.hp, h.max_hp, InkTheme.RED], ["Stamina", h.stamina, h.max_stamina, Color8(110, 140, 96)],
			["Experience", h.xp, h.xp_for(h.level + 1), InkTheme.GOLD]]:
		_pair(_left, b[0], "%d of %d" % [b[1], b[2]])
		_left.add_child(InkTheme.bar(b[1] / float(maxi(1, b[2])), b[3]))
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 22)
	_left.add_child(grid)
	for a: String in Rules.ATTRIBUTES:
		var cell := VBoxContainer.new()
		cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_pair(cell, Rules.ATTRIBUTE_NAMES[a], str(h.attr(a)))
		grid.add_child(cell)
	var space := Bags.space(h)
	_pair(_left, "Armour class (low is good)", str(h.armor_class()))
	_pair(_left, "Gold", str(h.gold))
	_pair(_left, "Load", "%.0f of %.0f" % [h.load_felt(), h.carrying_capacity()], InkTheme.RED if h.encumbrance() else InkTheme.TEXT)
	_pair(_left, "Pack", "%d of %d slots" % [space.used, space.slots])
	_pair(_left, "Place", "%s row, %s" % ["front" if at < Party.FRONT else "back", ["first", "second", "third", "fourth", "fifth", "sixth"][at]])
	var order := HBoxContainer.new()
	order.add_theme_constant_override("separation", 6)
	for b: Array in [["Forward", -1], ["Back", 1]]:
		var button := _button(b[0], _move.bind(b[1]))
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		order.add_child(button)
	_left.add_child(order)


func _move(step: int) -> void:
	at = party.move(at, step)
	changed.emit()
	refresh()


func _head(text: String) -> void:
	var l := InkTheme.label(text, 19)
	l.add_theme_constant_override("line_spacing", 0)
	_rows.add_child(l)


## A line of a page: what it is called, what is told of it, and a word at the right end.
func _line(what: String, about: String, end: String = "", wide: int = 230) -> HBoxContainer:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 12)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var word := InkTheme.label(what, 16)
	word.custom_minimum_size.x = wide
	line.add_child(word)
	line.add_child(InkTheme.label(about, 14, InkTheme.DIM, true))
	if end:
		line.add_child(InkTheme.label(end, 16))
	return line


# -------------------------------------------------------------- pages ----
func _show_gear(h: Hero) -> void:
	_head("In a fight")
	for p: Dictionary in h.attack_profiles():
		var often: int = p.attacks * p.swings
		_rows.add_child(_line(p.name, "%s damage, %d %% to hit%s" % [Rules.dice_text(p.dice), roundi(h.to_hit_base() + p.to_hit), ", up to %d times a round" % often if often > 1 else ""]))
	_head("Worn")
	var first: Button = null
	var bare := []
	for slot: String in Rules.SLOTS:
		var it: Variant = h.equipment[slot]
		if it == null:
			bare.append(slot.replace("accessory2", "second accessory"))
			continue
		var b := _thing(it, slot.replace("2", "").capitalize() + ": " + it.name + _times(h.ammo.get(it.key, 1)), "take off", _take_off.bind(h, slot))
		first = first if first else b
	if bare:
		_rows.add_child(InkTheme.label("Nothing on: %s." % ", ".join(bare), 14, InkTheme.DIM, true))
	var things := Bags.carried(h)
	for group: Array in GROUPS:
		var said := false
		for t: Array in things.values():
			if t[0].kind not in group[1] or (t[0].stackable and h.equipment.values().has(t[0])):
				continue
			if not said:
				_head(group[0])
				said = true
			var b := _thing(t[0], t[0].name + _times(t[1]), "" if not t[0].slot else "put on" if h.can_use(t[0]) else "cannot use", _put_on.bind(h, t[0]))
			first = first if first else b
	if first:
		first.grab_focus.call_deferred()


static func _times(n: int) -> String:
	return " x%d" % n if n > 1 else ""


func _thing(it: Dictionary, called: String, does: String, on_press: Callable) -> Button:
	var b := Button.new()
	b.pressed.connect(on_press if does else func() -> void: _note.text = it.about)
	var line := _line(called, it.about, does, 270)
	line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	b.add_child(line)
	b.custom_minimum_size.y = 58 if it.about.length() > 62 else 42
	_rows.add_child(b)
	return b


func _put_on(h: Hero, it: Dictionary) -> void:
	_tell(h.equip(it), "%s: %s." % [h.name, it.name])


func _take_off(h: Hero, slot: String) -> void:
	_tell(h.unequip(slot), "")


func _tell(why: String, else_: String) -> void:
	changed.emit()
	refresh()
	_note.text = CreationView._upper(why) + "." if why else else_


func _show_skills(h: Hero) -> void:
	if h.skill_points:
		_rows.add_child(InkTheme.label("%d skill points to spend." % h.skill_points, 16))
	var groups := {}
	for s: Dictionary in Rules.table("skills"):
		if h.skill(s.key) or h.may_learn(s.key):
			groups.get_or_add(s.category, []).append(s)
	for category: String in groups:
		_head({"weaponry": "Weapons", "physical": "Body", "academic": "Learning", "personal": "Inner strength", "craft": "Crafts"}.get(category, category.capitalize()))
		for s: Dictionary in groups[category]:
			var line := _line(s.name, s.use, Rules.table("tiers")[h.skill_tier(s.key)].name if h.skill(s.key) else "")
			var bar := InkTheme.bar(h.skill(s.key) / 100.0, InkTheme.TEXT)
			bar.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
			bar.custom_minimum_size.x = 110
			var value := InkTheme.label(str(h.skill(s.key)), 16, InkTheme.TEXT if h.skill(s.key) else InkTheme.DIM)
			value.custom_minimum_size.x = 34
			value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			for part: Control in [bar, value]:
				line.add_child(part)
				line.move_child(part, 1)
			_rows.add_child(line)


func _show_spells(h: Hero) -> void:
	if h.spells.is_empty():
		var start: int = h.cls().spell_start
		_rows.add_child(InkTheme.label("%s knows no spells%s." % [h.name, "" if not h.cls().spellbooks else ", but will learn them from level %d on" % start], 16, InkTheme.TEXT, true))
	for realm: String in Rules.REALMS:
		var known: Array = Records.ordered(h.spells.keys().map(func(k: String) -> Dictionary: return Rules.entry("spells", k)).filter(func(s: Dictionary) -> bool: return s.realm == realm),
			func(s: Dictionary) -> Array: return [s.level, s.name])
		if known:
			_head("%s, %d of %d points" % [realm.capitalize(), h.sp[realm][0], h.sp[realm][1]])
			for s: Dictionary in known:
				_rows.add_child(_line(s.name, CreationView._upper(s.about) + ".", "level %d, %d points" % [s.level, s.cost]))


func _show_body(h: Hero) -> void:
	_head("Blood and body")
	if h.blood:
		var b := Rules.entry("bloods", h.blood)
		_rows.add_child(_line("%s: %s, %s" % ["Bloodline" if b.line else "Ancestry", b.name, Hero.STAGES[h.blood_stage]], ("" if h.blood_stage else "Wakes at level %d; " % Rules.table("steps")[1][0]) + Rules.stage_words(b, h.blood_stage) + "."))
	for t: String in h.techniques:
		var row := Rules.entry("techniques", t)
		_rows.add_child(_line("%s, depth %d" % [row.name, h.techniques[t]], CreationView._upper(row.texts[h.techniques[t] - 1]) + "."))
	_rows.add_child(_line("Sees", Rules.SIGHT[h.sight()] + "."))
	if h.body_options():
		_head("The next step, at level %d" % Rules.table("steps")[h.body_steps][0])
		for o: Dictionary in h.body_options():
			_rows.add_child(_line(o.name, CreationView._upper(o.text) + "."))
	_head("Resistance in percent")
	var names := []
	for r: String in Rules.REALMS:
		names.append("%s %d" % [r, h.resist(r)])
	_rows.add_child(InkTheme.label(CreationView._upper(", ".join(names)) + ".", 16, InkTheme.TEXT, true))
	_head("The Dao")
	var called := func(e: String) -> String: return Rules.entry("elements", e).name
	if h.roots[0]:
		_rows.add_child(_line("Roots", "Strong in %s; %s %s." % [called.call(h.roots[0]), " and ".join(h.roots.slice(1).map(called)), "closed" if h.closed_elements() else "half as easy to learn"]))
	_rows.add_child(_line("Element", "%s: %s." % [called.call(h.element), Rules.entry("elements", h.element).text] if h.element else "To be chosen at level %d." % Hero.ELEMENT_LEVEL))
	_rows.add_child(_line("Path", Rules.entry("paths", h.path).name + "." if h.path else "To be chosen at level %d." % Hero.PATH_LEVEL))
