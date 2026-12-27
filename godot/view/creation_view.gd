class_name CreationView
extends Control
## Who sets out: a ready-made party, or heroes made one by one in the order of Wizardry. See ``gameui/creation.py``.
##
##     var party: Party = await view.form()
##
## Everything can be tapped; with a keyboard the arrow keys go from choice to choice and Enter takes one.

signal _done

const BUYABLE := ["str", "int", "pie", "vit", "dex", "spd", "per"]      # karma is rolled, never bought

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
var _choices := {}                   # what is chosen -> {key: Button}
var _rows := {}                      # ... -> the lines on the screen
var _figure := InkTheme.picture("human/fighter/female", 190)
var _points := InkTheme.label("", 17)
var _values := {}                    # attribute -> Label
var _about := VBoxContainer.new()
var _fill := Button.new()
var _go := Button.new()


func _init() -> void:
	visible = false
	theme = InkTheme.choices()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var paper := ColorRect.new()
	paper.color = Color.WHITE
	paper.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(paper)
	var frame := MarginContainer.new()
	frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side: String in ["left", "right", "top", "bottom"]:
		frame.add_theme_constant_override("margin_" + side, 20)
	add_child(frame)
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 10)
	frame.add_child(all)
	var head := HBoxContainer.new()
	head.add_theme_constant_override("separation", 24)
	head.add_child(InkTheme.label("Who sets out?", 28))
	_message.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	head.add_child(_message)
	all.add_child(head)
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 24)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	all.add_child(columns)
	_build_party(columns)
	_build_choices(columns)
	_build_hero(columns)


func _build_party(into: Control) -> void:
	var left := VBoxContainer.new()
	left.custom_minimum_size.x = 250
	left.add_theme_constant_override("separation", 8)
	into.add_child(left)
	_slots.add_theme_constant_override("separation", 6)
	_slots.size_flags_vertical = Control.SIZE_EXPAND_FILL
	left.add_child(_slots)
	for b: Array in [[_fill, "", fill], [_go, "Set out", _set_out]]:
		b[0].text = b[1]
		b[0].custom_minimum_size.y = 50
		b[0].pressed.connect(b[2])
		left.add_child(b[0])


func _build_choices(into: Control) -> void:
	var roll := ScrollContainer.new()
	roll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	roll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	roll.follow_focus = true
	into.add_child(roll)
	var rim := MarginContainer.new()                         # room for the golden rim of the first and the last button
	rim.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for side: String in ["left", "right", "top", "bottom"]:
		rim.add_theme_constant_override("margin_" + side, 5)
	roll.add_child(rim)
	var middle := VBoxContainer.new()
	middle.add_theme_constant_override("separation", 5)
	rim.add_child(middle)
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 6)
	middle.add_child(line)
	_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name.max_length = 16
	_name.placeholder_text = "Name"
	line.add_child(_name)
	line.add_child(_button("Other name", rename))
	_choices.sex = {}
	for s: String in ["female", "male"]:
		_choices.sex[s] = _button(s.capitalize(), _choose.bind("sex", s))
		line.add_child(_choices.sex[s])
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
			flow.add_child(b)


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
		var word := InkTheme.label(Rules.ATTRIBUTE_NAMES[a])
		word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		grid.add_child(word)
		_values[a] = InkTheme.label("", 18)
		_values[a].custom_minimum_size.x = 30
		_values[a].horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		for part: Control in [_button("-", _add.bind(a, -1)), _values[a], _button("+", _add.bind(a, 1))]:
			if part is Button:
				part.custom_minimum_size = Vector2(46, 34)
			grid.add_child(part)
	var roll := ScrollContainer.new()
	roll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	roll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_about.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_about.add_theme_constant_override("separation", 3)
	roll.add_child(_about)
	right.add_child(roll)
	var join := _button("Join the party", join_party)
	join.custom_minimum_size.y = 50
	right.add_child(join)


func _button(text: String, does: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size.y = 40
	b.pressed.connect(does)
	return b


## Shows the screen until a party sets out.
func form() -> Party:
	rng = PyRandom.new(randi())
	party = Party.new()
	_new_hero()
	_message.text = "Take the ready-made party, or make up to six heroes of your own."
	visible = true
	_fill.grab_focus()
	await _done
	visible = false
	return party


func _set_out() -> void:
	if party.members.is_empty():
		_message.text = "Somebody has to go. Make a hero, or take the ready-made party."
	else:
		_done.emit()


# ------------------------------------------------------------- choices ----
func _new_hero() -> void:
	_name.text = Names.make(rng)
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
	var gives := {}
	for a: String in BUYABLE:
		if _value(a) > _base(a):
			gives[a] = _value(a) - _base(a)
	var h := Hero.create(called, race + (":" + blood if blood else ""), cls, {"sex": sex, "bonus": bonus, "allocate": gives, "seed": rng.below(1 << 30),
		"element": element, "technique": technique if trains() else ""})
	party.add(h)
	_new_hero()
	_message.text = "%s joins the party. %s" % [called, _advice()]


## Completes the party with ready-made companions.
func fill() -> void:
	for who: Array in Rules.table("party"):
		if not party.members.any(func(m: Hero) -> bool: return m.name == who[0] or m.cls_key == who[2]):
			party.add(Hero.create(who[0], who[1], who[2], {"sex": "female" if who[0] in ["Sylwen", "Oomra", "Lirael"] else "male", "seed": rng.below(1 << 30)}))
	_message.text = "The party is ready. Set out, or tap a hero to send them away again."
	_show()
	_go.grab_focus()


func _dismiss(h: Hero) -> void:
	party.remove(h)
	_message.text = "%s leaves the party." % h.name
	_show()
	_fill.grab_focus()


func _advice() -> String:
	var n := party.members.size()
	return "A full party is the safest." if n == Party.SIZE else "Experience will be shared, so a small party rises faster, but a pack in the open is dangerous for it."


# -------------------------------------------------------------- showing ----
func _show() -> void:
	var now := {"race": race, "blood": blood, "element": element, "technique": technique, "sex": sex, "cls": cls}
	for what: String in _choices:
		for key: String in _choices[what]:
			var b: Button = _choices[what][key]
			b.toggle_mode = true
			b.set_pressed_no_signal(now[what] == key)
	_rows.blood.visible = blood != ""
	_rows.element.visible = roots().size() > 1
	_rows.technique.visible = trains()
	for key: String in _choices.element:
		_choices.element[key].visible = key in roots()
	for key: String in _choices.cls:
		_choices.cls[key].modulate.a = 1.0 if eligible(key) else 0.4
	_figure.texture = Pictures.hero("%s/%s/%s" % [race + (":" + blood if blood else ""), cls, sex])
	_points.text = "%d of %d\npoints left" % [remaining(), bonus]
	for a: String in BUYABLE:
		_values[a].text = str(_value(a))
	InkTheme.clear(_about)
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
		var called := func(e: String) -> String: return Rules.entry("elements", e).name
		out.append([b.name, "%s. Strong root %s; %s%s%s" % [", ".join(changes.keys().map(func(a: String) -> String: return "%s %+d" % [Rules.ATTRIBUTE_NAMES[a], changes[a]])),
			called.call(element if element else b.elements[0]), " and ".join(b.opposed.map(called)), " half as easy to learn." if p.half else " closed.",
			{"day": "", "night": " Sees by moonlight.", "dark": " Sees in total darkness."}[b.sight]]])
		if p.half:
			out.append(["At birth", _upper(Rules.stage_words(b, 0)) + "."])
		var stages := [[20, 1], [40, 2]] if p.half else [[1, 1], [20, 2], [40, 3]]
		for st: Array in stages:                             # resistances grow evenly and are only named once
			var said := Array(Rules.stage_words(b, st[1]).split("; ")).filter(func(w: String) -> bool: return st == stages[0] or not " resistance " in w)
			out.append(["Level %d" % st[0], _upper("; ".join(said)) + "."])
	if trains():
		var t := Rules.entry("techniques", technique)
		out.append([t.name, _upper(t.texts[0]) + "." + ("" if p.blood else " Deepen it or begin another at levels 20 and 40.")])
	return out
