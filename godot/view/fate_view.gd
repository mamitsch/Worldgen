class_name FateView
extends BoxContainer
## The part of the character creation on which fate rolls a hero. See ``gameui/fateroll.py`` and ``fateview.py``.
##
## People, blood, root, training, the seven values and the gift are fixed. Free are the profession and the place of each value.
## Rolls can be leafed back through, and a few kept aside.

signal changed                       # another roll, another profession: the figure and the name may follow
signal said(text: String)

const HISTORY := 500
const KEEP := 4

var rng: PyRandom
var sex := "female"
var scroll: ScrollView
var rolls: Array = []                # {fate, cls, order}: the choices stay with the roll
var at := -1
var kept: Array = []
var count := 0
var wish := ""                       # a profession picked by hand; rolls that allow it start with it
var picked := ""                     # the attribute whose value is about to change places

var _figure := InkTheme.picture("human/fighter/female", 150)
var _origin := VBoxContainer.new()
var _gift := Button.new()
var _about := VBoxContainer.new()
var _classes := {}
var _advice := InkTheme.label("", 15, InkTheme.DIM, true)
var _values := {}                    # attribute -> [Button, value, change, total]
var _luck := InkTheme.label("", 15, InkTheme.DIM, true)
var _kept := VBoxContainer.new()
var _keep := Button.new()
var _back := Button.new()
var _next := Button.new()
var rolls_: Array[ScrollContainer] = []      # the part that has a roll of its own when there is room
var first := Button.new()            # who gets the keys first


func build(with: ScrollView) -> void:
	scroll = with
	add_theme_constant_override("separation", 22)
	_build_origin()
	_build_classes()
	_build_values()


func _build_origin() -> void:
	var left := VBoxContainer.new()
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.add_theme_constant_override("separation", 8)
	add_child(left)
	var line := InkTheme.flow()
	left.add_child(line)
	first.text = "Roll (R)"
	for b: Array in [[_back, "Earlier (B)", leaf.bind(-1)], [first, "Roll (R)", roll], [_next, "Later (N)", leaf.bind(1)], [_keep, "Keep (K)", keep]]:
		b[0].text = b[1]
		b[0].custom_minimum_size.y = 48
		b[0].size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b[0].pressed.connect(b[2])
		line.add_child(b[0])
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 10)
	left.add_child(top)
	top.add_child(_figure)
	_origin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_origin.alignment = BoxContainer.ALIGNMENT_CENTER
	_origin.add_theme_constant_override("separation", 3)
	top.add_child(_origin)
	_gift.pressed.connect(_tell_gift)
	scroll.listen(_gift, func(_at: Vector2) -> void: _tell_gift())
	left.add_child(_gift)
	var page := ScrollContainer.new()
	page.size_flags_vertical = Control.SIZE_EXPAND_FILL
	page.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_about.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_about.add_theme_constant_override("separation", 2)
	page.add_child(_about)
	left.add_child(page)
	rolls_ = [page]


func _build_classes() -> void:
	var middle := VBoxContainer.new()
	middle.custom_minimum_size.x = 205
	middle.add_theme_constant_override("separation", 1)
	add_child(middle)
	middle.add_child(InkTheme.label("Profession", 15, InkTheme.DIM))
	for c: Dictionary in Rules.table("classes"):
		var b := Button.new()
		b.text = c.name
		b.toggle_mode = true
		b.add_theme_font_size_override("font_size", 14)
		b.pressed.connect(set_class.bind(c.key))
		b.tooltip_text = Guide.short("cls", c.key)
		scroll.listen(b, func(_at: Vector2) -> void: tell("cls", c.key))
		_classes[c.key] = b
		middle.add_child(b)


func _build_values() -> void:
	var right := VBoxContainer.new()
	right.custom_minimum_size.x = 270
	right.add_theme_constant_override("separation", 3)
	add_child(right)
	right.add_child(InkTheme.label("Rolled, by birth, together", 15, InkTheme.DIM))
	for a: String in Fate.ORDER:
		var b := Button.new()
		b.toggle_mode = true
		b.custom_minimum_size.y = 38
		b.pressed.connect(swap.bind(a))
		b.tooltip_text = Guide.short("attribute", a)
		scroll.listen(b, func(_at: Vector2) -> void: tell("attribute", a))
		var line := HBoxContainer.new()
		line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
		line.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(line)
		var word := InkTheme.label(Rules.ATTRIBUTE_NAMES[a])
		word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(word)
		_values[a] = [b, word]
		for size_: int in [16, 14, 18]:
			var l := InkTheme.label("", size_, InkTheme.DIM if size_ == 14 else InkTheme.TEXT)
			l.custom_minimum_size.x = 34
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			line.add_child(l)
			_values[a].append(l)
		right.add_child(b)
	right.add_child(_luck)
	right.add_child(_advice)
	_kept.add_theme_constant_override("separation", 3)
	right.add_child(_kept)


func tell(what: String, key: String) -> void:
	var does := []
	if what == "cls":
		does = [["Take this profession", set_class.bind(key)]]
	scroll.tell(Guide.title(what, key), Guide.parts(what, key), 540, does)


func _tell_gift() -> void:
	var g := fate().gift
	if g.is_empty():
		scroll.tell("No gift of fate", ["About every other roll brings one: a weapon that can be raised again and again, a pearl of a Dao, a spatial ring, a spirit beast, or something in the blood."])
		return
	var parts := Guide.parts("gift", g.kind)
	parts.push_front(Words.upper(g.text) + ".")
	if g.kind == "beast":
		var b := Rules.entry("beasts", g.key)
		parts += [["Its blood", Words.upper(Rules.entry("bloods", g.key).texts[0]) + "."],
			["Its spells", ", ".join(b.spells.map(func(s: Array) -> String: return "%s from level %d" % [Rules.entry("spells", s[0]).name, s[1]])) + "."] if b.spells else ["Its way", "It fights with tooth and claw."]]
	elif g.kind == "weapon":
		var it := Rules.item(g.key)
		parts.append(["Who uses it", Guide._names("classes", func(c: Dictionary) -> bool: return it.skill in c.learns) + "."])
		parts.append(["At level 48", Rules.item(g.key.left(-1) + "7").about])
	scroll.tell(g.name, parts, 540)


# --------------------------------------------------------------- rolls ----
func fate() -> Fate:
	return rolls[at].fate


func cls() -> String:
	return rolls[at].cls


func order() -> Dictionary:
	return rolls[at].order


func start(with: PyRandom) -> void:
	rng = with
	rolls = []
	kept = []
	count = 0
	wish = ""
	_roll()


func _roll() -> void:
	var f := Fate.roll(rng)
	var c := wish if wish and f.allows(wish) and _for_sex(wish) else _advised(f)
	rolls.append({"fate": f, "cls": c, "order": f.arrange(c)})
	if rolls.size() > HISTORY:
		rolls.pop_front()
	at = rolls.size() - 1
	picked = ""
	count += 1


func _for_sex(c: String) -> bool:
	return Rules.entry("classes", c).sex in [null, sex]


## What suits a roll best and is open to the chosen sex.
func _advised(f: Fate) -> String:
	var best := f.advice()
	return best if _for_sex(best) else f.classes().filter(_for_sex)[0] if f.classes().any(_for_sex) else best


func roll() -> void:
	_roll()
	var g := fate().gift
	said.emit("Roll %d: %s" % [count, g.name + "!" if g else "no gift this time."])
	changed.emit()
	show_roll()


func leaf(step: int) -> void:
	if at + step < 0 or at + step >= rolls.size():
		said.emit("There is no earlier roll." if step < 0 else "That was the latest roll.")
		return
	at += step
	picked = ""
	said.emit("Roll %d of %d." % [at + 1, rolls.size()])
	changed.emit()
	show_roll()


func keep() -> void:
	if rolls[at] in kept:
		kept.erase(rolls[at])
		said.emit("Let go.")
	elif kept.size() >= KEEP:
		said.emit("Only %d rolls can be kept. Let one go first." % KEEP)
	else:
		kept.append(rolls[at])
		said.emit("Kept. Roll on, it waits below the values.")
	show_roll()


func recall(i: int) -> void:
	var r: Dictionary = kept[i]
	if not rolls.any(func(o: Dictionary) -> bool: return is_same(o, r)):
		rolls.append(r)
	for k in range(rolls.size()):
		if is_same(rolls[k], r):
			at = k
	picked = ""
	said.emit("This one was kept.")
	changed.emit()
	show_roll()


## This one has joined the party: nobody is born twice.
func used() -> void:
	var gone: Dictionary = rolls[at]
	rolls = rolls.filter(func(r: Dictionary) -> bool: return not is_same(r, gone))
	kept = kept.filter(func(r: Dictionary) -> bool: return not is_same(r, gone))
	_roll()


func set_class(key: String) -> void:
	var name_: String = Rules.entry("classes", key).name
	wish = key
	if not _for_sex(key):
		said.emit("Only women can become %ss." % name_)
	elif not fate().allows(key):
		said.emit("These values cannot make %s. The next roll that can will start as one." % Words.a(name_))
	else:
		rolls[at].cls = key
		rolls[at].order = fate().arrange(key)
		picked = ""
		said.emit("The values are arranged for %s. Swap them as you like." % Words.a(name_))
	changed.emit()
	show_roll()


## First the one attribute, then the other: their values change places.
func swap(a: String) -> void:
	if picked == "":
		picked = a
		said.emit("%s: now pick the attribute to swap it with." % Rules.ATTRIBUTE_NAMES[a])
	else:
		var o := order()
		var v: int = o[picked]
		o[picked] = o[a]
		o[a] = v
		picked = ""
		said.emit(obstacle() if obstacle() else "Swapped.")
	show_roll()


## Why the hero cannot be made as it stands, "" when it can.
func obstacle() -> String:
	if not _for_sex(cls()):
		return "Only women can become %ss." % Rules.entry("classes", cls()).name
	var short := fate().missing(cls(), order())
	if short.is_empty():
		return ""
	return "%s needs %s." % [Words.upper(Words.a(Rules.entry("classes", cls()).name)), ", ".join(short.keys().map(func(a: String) -> String: return "%s %d" % [Rules.ATTRIBUTE_NAMES[a], short[a]]))]


# ------------------------------------------------------------- showing ----
func look() -> String:
	var f := fate()
	return "%s/%s/%s" % [f.people + (":" + f.blood if f.blood else ""), cls(), sex]


func show_roll() -> void:
	var f := fate()
	var p := Rules.entry("peoples", f.people)
	_figure.texture = Pictures.hero(look())
	InkTheme.clear(_origin)
	_origin.add_child(InkTheme.label(f.origin(), 24, InkTheme.TEXT, true))
	for row: Array in [["race", f.people, "People", Hero.titled(p.name)], ["blood", f.blood, "Blood", Rules.entry("bloods", f.blood).name if f.blood else ""],
			["element", f.element, "Strong root", Rules.entry("elements", f.element).name if f.element else ""],
			["technique", f.technique, "Training", Rules.entry("techniques", f.technique).name if f.technique else ""], ["attribute", "kar", "Karma", str(f.karma)]]:
		if row[1] == "":
			continue
		var b := Button.new()
		b.text = "%s: %s" % [row[2], row[3]]
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size.y = 28
		b.add_theme_font_size_override("font_size", 14)
		b.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS      # a tap tells it in full
		b.tooltip_text = Guide.short(row[0], row[1])
		b.pressed.connect(tell.bind(row[0], row[1]))
		_origin.add_child(b)
	InkTheme.clear(_gift)
	var line := HBoxContainer.new()
	line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	line.add_theme_constant_override("separation", 10)
	_gift.add_child(line)
	InkTheme.fit(_gift, line, 44)
	if f.gift:
		if f.gift.kind == "beast":
			line.add_child(InkTheme.picture("beast:%s/0/female" % f.gift.key, 72))
		var words := VBoxContainer.new()
		words.mouse_filter = Control.MOUSE_FILTER_IGNORE
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.add_theme_constant_override("separation", 0)
		words.add_child(InkTheme.label(Rules.table("gift_words")[f.gift.kind], 13, InkTheme.RED))
		words.add_child(InkTheme.label(f.gift.name, 19, InkTheme.TEXT, true))
		var text := InkTheme.label(Words.upper(f.gift.text) + ".", 14, InkTheme.DIM, true)
		words.add_child(text)
		line.add_child(words)
	else:
		line.add_child(InkTheme.label("No gift of fate", 16, InkTheme.DIM))
	InkTheme.clear(_about)
	for part: Array in _story(f, p):
		_about.add_child(InkTheme.label(part[0], 14, InkTheme.RED))
		_about.add_child(InkTheme.label(part[1], 15, InkTheme.TEXT, true))
	var best := f.advice()
	for key: String in _classes:
		var b: Button = _classes[key]
		b.set_pressed_no_signal(key == cls())
		b.modulate.a = 1.0 if f.allows(key) and _for_sex(key) else 0.4
		b.text = Rules.entry("classes", key).name + (" *" if key == best else "")
	_advice.text = "* The profession that suits this roll best." + (" You wish for: %s." % Rules.entry("classes", wish).name if wish and wish != cls() else "")
	var now := f.attributes(order())
	var short := f.missing(cls(), order())
	for a: String in _values:
		var v: Array = _values[a]
		v[0].set_pressed_no_signal(a == picked)
		var change := f.change(a)
		v[2].text = str(order()[a])
		v[3].text = "%+d" % change if change else ""
		v[4].text = str(now[a])
		for l: Label in v.slice(1):
			l.add_theme_color_override("font_color", Color.WHITE if a == picked else InkTheme.DIM if l == v[3] else InkTheme.TEXT)
		if a in short and a != picked:
			v[4].add_theme_color_override("font_color", InkTheme.RED)
	_luck.text = "Sum %d, better than %d of 100 rolls. Pick two values to swap them." % [f.total(), f.luck()]
	_keep.text = "Let go (K)" if rolls[at] in kept else "Keep (K)"
	_back.disabled = at == 0
	_next.disabled = at == rolls.size() - 1
	InkTheme.clear(_kept)
	if kept:
		_kept.add_child(InkTheme.label("Kept, %d of %d" % [kept.size(), KEEP], 15, InkTheme.DIM))
	for i in range(kept.size()):
		var b := Button.new()
		b.text = kept[i].fate.label()
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		b.custom_minimum_size.y = 32
		b.add_theme_font_size_override("font_size", 14)
		b.toggle_mode = true
		b.set_pressed_no_signal(is_same(kept[i], rolls[at]))
		b.pressed.connect(recall.bind(i))
		_kept.add_child(b)


## What the birth gives, now and later.
func _story(f: Fate, p: Dictionary) -> Array:
	var out := []
	if f.line():
		out = Guide.blood(Rules.entry("bloods", f.line()), 0, p.half and not f.wakeful())
	if f.technique:
		out.append(["Training", Words.upper(Rules.entry("techniques", f.technique).texts[0]) + "."])
	return out


## Keys of this screen. False when it is not one of them.
func press(key: Key) -> bool:
	match key:
		KEY_R: roll()
		KEY_B: leaf(-1)
		KEY_N: leaf(1)
		KEY_K: keep()
		_: return false
	return true
