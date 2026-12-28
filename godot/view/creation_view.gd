class_name CreationView
extends Control
## Who sets out: a ready-made party, or heroes made one by one in the order of Wizardry. See ``gameui/creation.py``.
##
##     var party: Party = await view.form()
##
## A hero is either chosen point by point or rolled by fate, see ``FateView``. A long touch, a right click or the key I tells about a choice.
## Everything can be tapped; with a keyboard the arrow keys go from choice to choice and Enter takes one.

signal _done

const BUYABLE := ["str", "int", "pie", "vit", "dex", "spd", "per"]      # karma is rolled, never bought

var scroll: ScrollView
var menu := Callable()               # leads back to the main menu
var letters := Callable()            # opens the page with the size of the text
var by_fate := false
var _left := false
var party := Party.new()
var rng: PyRandom
# what is chosen for the next hero
var race := "human"
var blood := ""
var element := ""
var technique := "iron_skin"
var sex := "female"
var cls := "fighter"
var bonus := 0
var extra := {}

var _message := InkTheme.label("", 17, InkTheme.DIM, true)
var _slots := VBoxContainer.new()
var _name := LineEdit.new()
var _named := false                  # by the player: then rolling keeps the name
var _choices := {}                   # what is chosen -> {key: Button}
var _rows := {}                      # ... -> the lines on the screen
var _figure := InkTheme.picture("human/fighter/female", 190)
var _points := InkTheme.label("", 17)
var _values := {}                    # attribute -> Label
var _about := VBoxContainer.new()
var _ways := {}                      # false: chosen, true: by fate -> Button
var _made: Array[Control] = []       # what is only there for a hero made by hand
var _fate := FateView.new()
var _opens := VBoxContainer.new()    # which elements, paths and Daos the choice opens
var _told := {}                      # button -> what to tell about it
var _with_beast := {}                # hero -> its spirit beast, and the other way around
var _fill := Button.new()
var _go := Button.new()
var _leaf := Pages.Leaf.new(Vector2(1100, 760))
var _frame := MarginContainer.new()
var _head := BoxContainer.new()
var _side := VBoxContainer.new()
var _starts := BoxContainer.new()


func build(with: ScrollView) -> void:
	scroll = with
	visible = false
	theme = InkTheme.choices()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var paper := ColorRect.new()
	paper.color = Color.WHITE
	paper.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(paper)
	_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_frame)
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 10)
	_frame.add_child(all)
	_head.add_theme_constant_override("separation", 24)
	_head.add_child(InkTheme.label("Who sets out?", 26))
	_message.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_head.add_child(_message)
	all.add_child(_head)
	all.add_child(_leaf)
	var columns := BoxContainer.new()
	columns.add_theme_constant_override("separation", 24)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	columns.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_leaf.add_child(columns)
	_build_party(columns)
	var body := VBoxContainer.new()
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 10)
	columns.add_child(body)
	_build_name(body)
	var made := BoxContainer.new()
	made.add_theme_constant_override("separation", 24)
	made.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(made)
	_build_choices(made)
	_build_hero(made)
	_made = [made]
	_leaf.rows = [columns, made, _fate]
	_fate.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_fate.build(scroll)
	_fate.said.connect(func(text: String) -> void: _message.text = text)
	_fate.changed.connect(func() -> void:
		if not _named:
			_name.text = Names.make(rng))
	body.add_child(_fate)
	var join := _button("Join the party", join_party)
	join.custom_minimum_size.y = 50
	body.add_child(join)
	_leaf.rolls.append_array(_fate.rolls_)


## The screen has another size now.
func fold() -> void:
	for side: String in ["left", "right", "top", "bottom"]:
		_frame.add_theme_constant_override("margin_" + side, 8 if Pages.slim or Pages.low else 20)
	_head.vertical = Pages.slim
	_head.add_theme_constant_override("separation", 0 if Pages.slim else 24)
	_leaf.fold()
	_side.move_child(_slots, _side.get_child_count() - 1 if _leaf.long() else 0)      # on a long page the buttons come first
	_starts.vertical = Pages.slim or not _leaf.long()
	if visible:
		_show()


func _build_party(into: Control) -> void:
	var left := _side
	left.custom_minimum_size.x = 250
	left.add_theme_constant_override("separation", 8)
	into.add_child(left)
	_slots.add_theme_constant_override("separation", 6)
	_slots.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(_slots)
	for b: Array in [[_fill, "", fill], [_go, "Choose where to begin", _set_out]]:
		b[0].text = b[1]
		b[0].custom_minimum_size.y = 50
		b[0].size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b[0].pressed.connect(b[2])
		_starts.add_child(b[0])
	left.add_child(_starts)


## Name and sex, and whether the hero is chosen or rolled.
func _build_name(into: Control) -> void:
	var line := InkTheme.flow()
	into.add_child(line)
	for w: Array in [[false, "Choose a hero"], [true, "Roll by fate"]]:
		_ways[w[0]] = _button(w[1], set_way.bind(w[0]))
		_ways[w[0]].toggle_mode = true
		line.add_child(_ways[w[0]])
	_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name.max_length = 16
	_name.custom_minimum_size.x = 150
	_name.placeholder_text = "Name"
	_name.text_changed.connect(func(text: String) -> void: _named = text != "")
	line.add_child(_name)
	line.add_child(_button("Other name", rename))
	_choices.sex = {}
	for s: String in ["female", "male"]:
		_choices.sex[s] = _button(s.capitalize(), _choose.bind("sex", s))
		_explained(_choices.sex[s], "sex", s)
		line.add_child(_choices.sex[s])
	var ask := _button("?", _ask)
	ask.custom_minimum_size.x = 44
	line.add_child(ask)
	line.add_child(_button("Size of the text", func() -> void: letters.call()))
	line.add_child(_button("Main menu", func() -> void: menu.call()))


## A button that tells about its choice.
func _explained(b: Button, what: String, key: String) -> void:
	b.tooltip_text = Guide.short(what, key)
	_told[b] = [what, key]
	scroll.listen(b, func(_at: Vector2) -> void: _tell(what, key))


func _tell(what: String, key: String) -> void:
	scroll.tell(Guide.title(what, key), Guide.parts(what, key), 540, [["Choose this", _choose.bind(what, key)]] if what in Guide.TABLES else [])


func _ask() -> void:
	scroll.tell("Making a hero", ["Hold a choice, right click it, or press I on it, and a scroll tells what it means.",
		["Choose a hero", "Pick the people, then a profession, and spend the bonus points. Roll the points again as often as you like. Pale professions need more points."],
		["Roll by fate", "People, blood, root, values and sometimes a gift are rolled together. You pick the profession and decide which value goes where. Roll as often as you like, and keep up to four."],
		["Which party?", "Up to six. Two or three who stand in front, somebody who heals, and somebody with talismans go far. If in doubt, take the ready-made party."]])


func set_way(fate: bool) -> void:
	by_fate = fate
	_message.text = "Fate decides who you are. You choose the profession and the place of each value." if fate else "Choose a people, then a profession, and spend the points."
	_show()
	if fate:
		_fate.first.grab_focus()


func _build_choices(into: Control) -> void:
	var middle := VBoxContainer.new()
	middle.add_theme_constant_override("separation", 5)
	var roll := InkTheme.roll(middle)
	_leaf.rolls.append(roll)
	into.add_child(roll)
	for row: Array in [["race", "People", "peoples"], ["blood", "Blood", "bloods"], ["element", "Strong element", "elements"],
			["technique", "Technique of the body", "techniques"], ["cls", "Profession", "classes"]]:
		var part := VBoxContainer.new()
		part.add_theme_constant_override("separation", 3)
		part.add_child(InkTheme.label(row[1], 15, InkTheme.DIM))
		var flow := HFlowContainer.new()
		flow.add_theme_constant_override("h_separation", 6)
		flow.add_theme_constant_override("v_separation", 6)
		part.add_child(flow)
		middle.add_child(part)
		_rows[row[0]] = part
		_choices[row[0]] = {}
		for o: Dictionary in Rules.table(row[2]):
			if row[0] == "blood" and not o.line:
				continue
			var b := _button(Hero.titled(o.name), _choose.bind(row[0], o.key))
			_choices[row[0]][o.key] = b
			_explained(b, row[0], o.key)
			flow.add_child(b)
	_opens.add_theme_constant_override("separation", 2)
	middle.add_child(_opens)


func _build_hero(into: Control) -> void:
	var right := VBoxContainer.new()
	right.custom_minimum_size.x = 330
	right.add_theme_constant_override("separation", 6)
	into.add_child(right)
	var top := HBoxContainer.new()
	right.add_child(top)
	top.add_child(_figure)
	var bought := VBoxContainer.new()
	bought.alignment = BoxContainer.ALIGNMENT_CENTER
	bought.add_theme_constant_override("separation", 8)
	bought.add_child(_points)
	bought.add_child(_button("Roll again", reroll))
	top.add_child(bought)
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 8)
	grid.add_theme_constant_override("v_separation", 3)
	right.add_child(grid)
	for a: String in BUYABLE:
		var word := _button(Rules.ATTRIBUTE_NAMES[a], _tell.bind("attribute", a))
		word.alignment = HORIZONTAL_ALIGNMENT_LEFT
		word.custom_minimum_size.y = 34
		word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_explained(word, "attribute", a)
		grid.add_child(word)
		_values[a] = InkTheme.label("", 18)
		_values[a].custom_minimum_size.x = 30
		_values[a].horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		for part: Control in [_button("-", _add.bind(a, -1)), _values[a], _button("+", _add.bind(a, 1))]:
			if part is Button:
				part.custom_minimum_size = Vector2(46, 34)
			grid.add_child(part)
	var roll := ScrollContainer.new()
	_leaf.rolls.append(roll)
	roll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	roll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_about.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_about.add_theme_constant_override("separation", 3)
	roll.add_child(_about)
	right.add_child(roll)


func _button(text: String, does: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size.y = 40
	b.pressed.connect(does)
	return b


## Shows the screen until a party sets out, or the player goes back to the main menu.
func form() -> Party:
	rng = PyRandom.new(randi())
	party = Party.new()
	_with_beast.clear()
	by_fate = false
	_fate.start(PyRandom.new(randi()))
	_new_hero()
	_message.text = "Take the ready-made party, or make up to six heroes of your own. Hold or right click a choice to read about it."
	visible = true
	_fill.grab_focus()
	_left = false
	await _done
	visible = false
	return null if _left else party


## Nobody sets out: ``form`` gives nothing.
func leave() -> void:
	_left = true
	_done.emit()


func _set_out() -> void:
	if party.members.is_empty():
		_message.text = "Somebody has to go. Make a hero, or take the ready-made party."
	else:
		_done.emit()


# ------------------------------------------------------------- choices ----
func _new_hero() -> void:
	_name.text = Names.make(rng)
	_named = false
	if by_fate:
		_show()
		return
	race = "human"
	blood = ""
	element = ""
	technique = Rules.table("techniques")[0].key
	sex = "female"
	cls = "fighter"
	bonus = Rules.roll_bonus_points(rng)
	_fit_class()
	_show()


func needed(which: String) -> int:
	return Rules.points_needed(race, which, blood)


func eligible(which: String) -> bool:
	var c := Rules.entry("classes", which)
	return (c.sex == null or c.sex == sex) and needed(which) <= bonus


func _fit_class() -> void:
	extra = {}
	if not eligible(cls):
		for c: Dictionary in Rules.table("classes"):
			if eligible(c.key):
				cls = c.key
				return


## The elements to choose the strong root from.
func roots() -> Array:
	var own: Variant = Rules.entry("peoples", race).blood
	return Rules.entry("bloods", blood if blood else own).elements if own else []


## Does this people choose a technique of the body?
func trains() -> bool:
	var p := Rules.entry("peoples", race)
	return p.half or not p.blood


func _choose(what: String, key: String) -> void:
	match what:
		"race":
			race = key
			blood = (blood if blood else Rules.table("bloods").filter(func(b: Dictionary) -> bool: return b.line)[0].key) if Rules.entry("peoples", race).blood == "any" else ""
			_fit_class()
		"blood":
			blood = key
			_fit_class()
		"sex":
			sex = key
			_fate.sex = key
			if not by_fate:
				_fit_class()
		"element", "technique":
			set(what, key)
		"cls":
			if eligible(key):
				cls = key
				extra = {}
				_message.text = ""
			else:
				var c := Rules.entry("classes", key)
				_message.text = "%s takes %s." % [_upper(Rules.a(c.name)),
					"a %s hero" % c.sex if c.sex and c.sex != sex else "%d bonus points" % needed(key)]
	if what in ["race", "blood"]:
		element = roots()[0] if roots().size() > 1 else ""
	_show()


func rename() -> void:
	_name.text = Names.make(rng)
	_named = false


func reroll() -> void:
	bonus = Rules.roll_bonus_points(rng)
	_fit_class()
	_message.text = "%d bonus points." % bonus
	_show()


func _base(a: String) -> int:
	return Rules.starting_attributes(race, blood)[a]


func _value(a: String) -> int:
	return maxi(_base(a), Rules.entry("classes", cls).requirements.get(a, 0)) + extra.get(a, 0)


func remaining() -> int:
	var out := bonus
	for a: String in BUYABLE:
		out -= _value(a) - _base(a)
	return out


func _add(a: String, step: int) -> void:
	var now: int = extra.get(a, 0) + step
	if now >= 0 and (step < 0 or (remaining() > 0 and _value(a) < Rules.rule("attribute_cap"))):
		extra[a] = now
		_show()


# --------------------------------------------------------------- party ----
func join_party() -> void:
	var called := _name.text.strip_edges()
	if party.members.size() >= Party.SIZE:
		_message.text = "The party is full."
		return
	if called == "" or party.members.any(func(m: Hero) -> bool: return m.name == called):
		_message.text = "Give the hero a name that nobody else in the party has."
		return
	if by_fate:
		return _join_fated(called)
	var gives := {}
	for a: String in BUYABLE:
		if _value(a) > _base(a):
			gives[a] = _value(a) - _base(a)
	var h := Hero.create(called, race + (":" + blood if blood else ""), cls, {"sex": sex, "bonus": bonus, "allocate": gives, "seed": rng.below(1 << 30),
		"element": element, "technique": technique if trains() else ""})
	party.add(h)
	_new_hero()
	_message.text = "%s joins the party. %s" % [called, _advice()]


func _join_fated(called: String) -> void:
	var why := _fate.obstacle()
	var g := _fate.fate().gift
	if why:
		_message.text = why
		return
	var made := _fate.fate().create(called, _fate.cls(), _fate.order(), sex, rng.below(1 << 30))
	party.add(made[0])
	if made[1]:
		party.add(made[1])
		_with_beast[made[0]] = made[1]
		_with_beast[made[1]] = made[0]
	_fate.used()
	_new_hero()
	_message.text = "%s joins the party%s. %s" % [called, ", and %s with them" % made[0].companions[0].name if made[0].companions else "", _advice()]


## Completes the party with ready-made companions.
func fill() -> void:
	for who: Array in Rules.table("party"):
		if not party.members.any(func(m: Hero) -> bool: return m.name == who[0] or m.cls_key == who[2]):
			party.add(Hero.create(who[0], who[1], who[2], {"sex": "female" if who[0] in ["Sylwen", "Oomra", "Lirael"] else "male", "seed": rng.below(1 << 30)}))
	_message.text = "The party is ready. Choose where to begin, or tap a hero to send them away again."
	_show()
	_go.grab_focus()


func _dismiss(h: Hero) -> void:
	var gone := [h] + ([_with_beast[h]] if _with_beast.has(h) else [])      # hero and spirit beast go together
	for m: Hero in gone:
		party.remove(m)
		_with_beast.erase(m)
	_message.text = " and ".join(gone.map(func(m: Hero) -> String: return m.name)) + (" leaves the party." if gone.size() == 1 else " leave the party.")
	_show()
	_fill.grab_focus()


func _advice() -> String:
	var n := party.members.size()
	return "A full party is the safest." if n == Party.SIZE else "A small party learns more from every fight and soon outgrows the land around it. Until then it should hunt what lives alone, and go into a dungeon only when it is some levels above it."


# -------------------------------------------------------------- showing ----
func _show() -> void:
	var now := {"race": race, "blood": blood, "element": element, "technique": technique, "sex": sex, "cls": cls}
	for what: String in _choices:
		for key: String in _choices[what]:
			var b: Button = _choices[what][key]
			b.toggle_mode = true
			b.set_pressed_no_signal(now[what] == key)
	for way: bool in _ways:
		_ways[way].set_pressed_no_signal(way == by_fate)
	for part in _made:
		part.visible = not by_fate
	_fate.visible = by_fate
	if by_fate:
		_fate.show_roll()
	_rows.blood.visible = blood != ""
	_rows.element.visible = roots().size() > 1
	_rows.technique.visible = trains()
	for key: String in _choices.element:
		_choices.element[key].visible = key in roots()
	for key: String in _choices.cls:
		_choices.cls[key].modulate.a = 1.0 if eligible(key) else 0.4
	_figure.look = "%s/%s/%s" % [race + (":" + blood if blood else ""), cls, sex]
	_points.text = "%d of %d\npoints left" % [remaining(), bonus]
	for a: String in BUYABLE:
		_values[a].text = str(_value(a))
	InkTheme.clear(_about)
	InkTheme.clear(_opens)
	for row: Array in Guide.dao(race, blood, element, cls):
		_opens.add_child(InkTheme.label(row[0], 14, InkTheme.DIM))
		_opens.add_child(InkTheme.label(row[1], 15, InkTheme.TEXT, true))
	for row: Array in _explain():
		_about.add_child(InkTheme.label(row[0], 15, InkTheme.DIM))
		_about.add_child(InkTheme.label(row[1], 15, InkTheme.TEXT, true))
	InkTheme.clear(_slots)
	for h in party.members:
		var b := _button("", _dismiss.bind(h))
		b.custom_minimum_size.y = 78
		var line := HBoxContainer.new()
		line.set_anchors_preset(Control.PRESET_FULL_RECT)
		line.mouse_filter = Control.MOUSE_FILTER_IGNORE
		line.add_child(InkTheme.picture(h.look(), 74))
		var words := VBoxContainer.new()
		words.alignment = BoxContainer.ALIGNMENT_CENTER
		words.mouse_filter = Control.MOUSE_FILTER_IGNORE
		words.add_theme_constant_override("separation", 0)
		words.add_child(InkTheme.label(h.name, 18))
		words.add_child(InkTheme.label(h.people_name(), 14, InkTheme.DIM))
		words.add_child(InkTheme.label(h.cls().name, 14, InkTheme.DIM))
		line.add_child(words)
		b.add_child(line)
		_slots.add_child(b)
	var full := party.members.size() >= Party.SIZE
	_fill.text = "The ready-made party" if party.members.is_empty() else "Fill up with companions"
	_fill.visible = not full
	_go.modulate.a = 0.4 if party.members.is_empty() else 1.0


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or scroll.visible or not event is InputEventKey or not event.pressed or event.echo or _name.has_focus():
		return
	var on := get_viewport().gui_get_focus_owner()
	if event.keycode == KEY_I and _told.has(on):
		_tell(_told[on][0], _told[on][1])
	elif event.keycode == KEY_I or event.keycode == KEY_H:
		_ask()
	elif event.keycode == KEY_ESCAPE and not by_fate:
		_fill.grab_focus()
	elif not (by_fate and _fate.press(event.keycode)):
		return
	get_viewport().set_input_as_handled()


static func _upper(text: String) -> String:
	return text.left(1).to_upper() + text.substr(1)


## Words on what is chosen: what the profession is about, roots, resistances and the gift, now and later.
func _explain() -> Array:
	var c := Rules.entry("classes", cls)
	var out := []
	var skills: Array = c.primary.filter(func(s: String) -> bool: return s not in Rules.ATTRIBUTES).map(func(s: String) -> String: return Rules.entry("skills", s).name)
	out.append([c.name, "Lives by %s.%s" % [", ".join(skills), "" if not c.spellbooks else " Learns spells from the start." if c.spell_start == 1 else " Learns spells from level %d on." % c.spell_start]])
	var p := Rules.entry("peoples", race)
	if p.blood:
		var b := Rules.entry("bloods", blood if blood else p.blood)
		var changes := Rules.blood_attributes(race, blood)
		if changes.is_empty():
			changes = p.attributes
		out.append([b.name, Guide.changes(changes) + "."])
		if element:
			out.append(["Strong root", Rules.entry("elements", element).name + "."])
		out += Guide.blood(b, 0, p.half).filter(func(row: Array) -> bool: return row[0] != "Roots")
	if trains():
		var t := Rules.entry("techniques", technique)
		out.append([t.name, _upper(t.texts[0]) + "." + ("" if p.blood else " Deepen it or begin another at levels 20 and 40.")])
	return out
