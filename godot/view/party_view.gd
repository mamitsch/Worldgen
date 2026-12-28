class_name PartyView
extends Control
## The party while it travels: a strip with everybody, and a sheet for each hero with gear, skills, spells and body.
##
## On the last page a hero takes a new level and spends what it brought.
##
## Keys on a sheet: left and right go to the next hero, Tab to the next page, up and down along it, Enter puts something on or takes
## it off, Escape or C closes. On a touch screen everything has a button.

signal changed                       # somebody put something on, or the order of the party is another one
signal opened
signal spent(lines: Array)            # a spell or a potion took a minute, and this came of it
signal companion(whose: Hero)        # its page
signal told(line: String)            # somebody has grown
signal left(items: Array)            # [item, pieces, null] of what somebody puts on the ground

const PAGES := ["Gear", "Skills", "Spells", "Body", "Growth"]
const GROWTH := 4
const HERO := 5                      # on a slim screen what else stands at the side has a page of its own
const HELPS := ["heal", "cure", "stamina", "resurrect"]      # kinds of spells that are of use outside a fight
const GROUPS := [["Pouches", ["bag"]], ["Weapons and ammunition", ["weapon", "ammo"]], ["Armour", ["armor", "shield"]], ["Jewellery", ["accessory"]],
	["Pills, talismans and tools", ["potion", "bomb", "scroll", "wand", "instrument", "tool", "rod", "treasure"]], ["Supplies and light", ["supply", "light"]],
	["Trophies and materials", ["trophy", "material"]]]

var scroll: ScrollView               # for the menu of a hero
var hint: Callable                   # (hero, skill) -> where a full skill can be taken further, or ""
var party: Party
var at := 0
var page := 0

var _choices: Array[Button] = []      # of the page, from top to bottom
var _strip := HBoxContainer.new()
var _sheet := PanelContainer.new()
var _left := VBoxContainer.new()
var _side: ScrollContainer
var _who := InkTheme.label("", 18)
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
	add_child(_sheet)
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 8)
	_sheet.add_child(all)
	var tabs := InkTheme.flow()
	all.add_child(tabs)
	for i: int in [HERO] + range(PAGES.size()):
		_tabs[i] = _button("Hero" if i == HERO else PAGES[i], turn_to.bind(i))
		_tabs[i].toggle_mode = true
		tabs.add_child(_tabs[i])
	_who.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_who.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_who.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	tabs.add_child(_who)
	for b: Array in [["<", _next.bind(-1)], [">", _next.bind(1)], ["Close", close]]:
		tabs.add_child(_button(b[0], b[1]))
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 18)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	all.add_child(columns)
	_left.add_theme_constant_override("separation", 6)
	_side = InkTheme.roll(_left)
	columns.add_child(_side)
	_rows.add_theme_constant_override("separation", 4)
	columns.add_child(InkTheme.roll(_rows, _roll))
	all.add_child(_note)


## The screen has another size now.
func fold() -> void:
	InkTheme.spread(_sheet)
	_side.custom_minimum_size.x = 0.0 if Pages.slim else 320.0
	_side.size_flags_horizontal = Control.SIZE_EXPAND_FILL if Pages.slim else Control.SIZE_FILL
	_tabs[HERO].visible = Pages.slim
	if page == HERO and not Pages.slim:
		page = 0
	_strip.offset_top = 6.0 if Pages.slim or Pages.low else 18.0
	_strip.offset_right = -6.0 if Pages.slim or Pages.low else -20.0
	if party:
		refresh()


## Width that the strip of heroes takes, and its height.
func strip_size() -> Vector2:
	return _strip.get_combined_minimum_size() + Vector2(-_strip.offset_right, _strip.offset_top)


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
		var small := Pages.slim or Pages.low
		b.custom_minimum_size = Vector2(minf(60, (size.x - 42) / 6) if small else 76.0, 74 if small else 96)
		b.tooltip_text = "%s, level %d %s" % [h.name, h.level, h.cls().name]
		var box := VBoxContainer.new()
		box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 5)
		box.mouse_filter = Control.MOUSE_FILTER_IGNORE
		box.add_theme_constant_override("separation", 1)
		var figure := InkTheme.picture(h.look(), 38 if small else 56)
		figure.modulate.a = 1.0 if h.alive() else 0.35
		box.add_child(figure)
		var name_ := InkTheme.label(h.name, 12 if small else 13)
		name_.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		name_.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		name_.clip_text = true
		if owes(h) or BondView.owes(h, party):
			name_.text = "Level!" if h.can_level_up() else "Grow!" if owes(h) else "Bonds!"      # where there is something to do
			name_.add_theme_color_override("font_color", InkTheme.RED)
		box.add_child(name_)
		box.add_child(InkTheme.bar(h.hp / float(h.max_hp), InkTheme.RED, 6))
		b.add_child(box)
		_strip.add_child(b)
		scroll.listen(b, _menu.bind(i))
	if _sheet.visible:
		_show()


func _menu(spot: Vector2, i: int) -> void:
	var h := party.members[i]
	var entries := range(PAGES.size()).map(func(k: int) -> Array: return [PAGES[k] + (" (something to choose)" if k == GROWTH and owes(h) else ""), func() -> void:
		page = k
		open(i)])
	if h.companions or h.bounds or Familiar.is_mage(h):
		entries.append(["Bonds" + (" (something to choose)" if BondView.owes(h, party) else ""), companion.emit.bind(h)])
	entries.append(["Change places ...", _places.bind(spot, i)])
	scroll.menu(spot, "%s, level %d %s" % [h.name, h.level, h.cls().name], entries)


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


## Whether a hero has something to choose on the page of growth.
func owes(h: Hero) -> bool:
	if h is Beast:
		return h.alive() and (h.open_arts() or h.meal(party.members) > 0)
	return h.alive() and (h.can_level_up() or (h.spell_picks > 0 and not h.learnable_spells().is_empty()) or (h.element == "" and not h.element_options().is_empty()) or not Minor.options(h).is_empty()
		or h.body_obstacle(party.members) == "" or h.skills.keys().any(func(k: String) -> bool: return not h.branch_options(k).is_empty())
		or (h.skill_points > 0 and Rules.table("skills").any(func(s: Dictionary) -> bool: return _can_study(h, s) or h.tier_obstacle(s.key) == "")))


static func _can_study(h: Hero, s: Dictionary) -> bool:
	return s.by_study and h.may_learn(s.key) and h.study_room(s.key) > 0


func open_growth() -> void:
	var waits := range(party.members.size()).filter(func(i: int) -> bool: return owes(party.members[i]))
	page = GROWTH
	open(waits[0] if waits else at)


func turn_to(i: int) -> void:
	page = posmod(i, PAGES.size() + int(Pages.slim))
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
		KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END:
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
	_choices.clear()
	_show_hero(h)
	_who.text = h.name
	_side.visible = page == HERO or not Pages.slim
	_roll.visible = page != HERO
	if page == HERO:
		return
	[_show_gear, _show_skills, _show_spells, _show_body, _show_growth][page].call(h)
	if _choices:
		_choices[0].grab_focus.call_deferred()
	Pages.to_top(_roll)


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
	if not h is Beast:
		_pair(_left, "Gold", str(h.gold))
		_pair(_left, "Load", "%.0f of %.0f" % [h.load_felt(), h.carrying_capacity()], InkTheme.RED if h.encumbrance() else InkTheme.TEXT)
		_pair(_left, "Pack", "%d of %d slots" % [space.used, space.slots])
	if not h is Beast:
		_pair(_left, "Realm", Realms.called(h.realm))
	_pair(_left, "Place", "%d, %s" % [h.place + 1, Ranks.NAMES[Ranks.of(h.place)]])
	var order := HBoxContainer.new()
	order.add_theme_constant_override("separation", 6)
	for b: Array in [["Change places", func() -> void: _places(_left.get_global_rect().get_center(), at)], ["Best order", _arrange]]:
		var button := _button(b[0], b[1])
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		order.add_child(button)
	_left.add_child(order)
	if h.companions or h.bounds or Familiar.is_mage(h):
		for c: Beast in h.companions:
			_pair(_left, "Companion", "%s, %s" % [c.name, "resting" if c.rests else Bonds.called(c.task).to_lower()], InkTheme.RED if BondView.owes(h, party) else InkTheme.TEXT)
		_left.add_child(_button("Bonds: %d of %d" % [Bonds.taken(h), Bonds.places(h)], companion.emit.bind(h)))


## Who may stand elsewhere: outside a fight it costs nothing.
func _places(spot: Vector2, i: int) -> void:
	var entries := []
	var h := party.members[i]
	for k in range(Party.SIZE):
		if k != h.place:
			var there := party.at_place(k)
			entries.append(["%d, %s: %s" % [k + 1, Ranks.NAMES[Ranks.of(k)], there.name if there else "free"], func() -> void:
				party.put(h, k)
				at = party.members.find(h)
				_moved()])
	entries.append(["Best order for all", _arrange])
	scroll.menu(spot, "%s, place %d (%s), goes to" % [h.name, h.place + 1, Ranks.NAMES[Ranks.of(h.place)]], entries)


func _arrange() -> void:
	var h := party.members[at]
	Ranks.arrange(party)
	at = party.members.find(h)
	_moved()


func _moved() -> void:
	changed.emit()
	refresh()


func _head(text: String) -> void:
	var l := InkTheme.label(text, 19)
	l.add_theme_constant_override("line_spacing", 0)
	_rows.add_child(l)


# -------------------------------------------------------------- pages ----
func _show_gear(h: Hero) -> void:
	_head("In a fight")
	for p: Dictionary in h.attack_profiles():
		var often: int = p.attacks * p.swings
		_rows.add_child(InkTheme.line(p.name, "%s damage, %d %% to hit%s" % [Rules.dice_text(p.dice), roundi(h.to_hit_base() + p.to_hit), ", up to %d times a round" % often if often > 1 else ""] + (". " + Qi.words(h, p)).trim_suffix(". ")))
	for b: Dictionary in Treasure.blows(h):
		_rows.add_child(InkTheme.line(b.name, "%s damage, strikes along %s a round%s" % [Rules.dice_text(b.dice), Treasure.often(b.attacks), "" if b.share == 100 else " with %d %% of its strength" % b.share]))
	if h is Beast:
		_rows.add_child(InkTheme.label("A beast wears nothing and carries nothing. Its arts are on the page Growth.", 15, InkTheme.DIM, true))
		return
	_head("Worn")
	var bare := []
	for slot: String in Rules.SLOTS:
		var it: Variant = h.equipment[slot]
		if it == null:
			bare.append(slot.replace("accessory2", "second accessory"))
			continue
		_choice(slot.replace("2", "").capitalize() + ": " + it.name + _times(h.ammo.get(it.key, 1)), it.about + Treasure.fed_text(h, it), "take off", _take_off.bind(h, slot))
		if it.stackable:
			scroll.listen(_choices[-1], _parting.bind(h, it, h.ammo.get(it.key, 1)))
	for it: Dictionary in Treasure.sides(h):
		_choice("At its side: " + it.name, "%s%s Setting: %s." % [it.about, Treasure.fed_text(h, it), Bonds.called(Treasure.task(h, it)).to_lower()], "change ...", companion.emit.bind(h))
	if bare:
		_rows.add_child(InkTheme.label("Nothing on: %s." % ", ".join(bare), 14, InkTheme.DIM, true))
	var things := Bags.carried(h)
	if things:
		_rows.add_child(InkTheme.label("Hold or right-click a thing in the pack to pass it on or to leave it behind.", 14, InkTheme.DIM, true))
	var simples := Herbs.possible(party) if h.alive() else []
	if simples:
		_head("From the plants of the party")
		for s: Array in simples:
			_choice(s[1], "%s. Takes %d of %d %s." % [s[7], s[3], Crafts.held(party, s[2]), Rules.item(s[2]).name], "make", _make_simple.bind(h, s[0]))
	var catch := Fishing.catch_of(party) if h.alive() else []
	if catch:
		_head("The catch of the party")
		for t: Array in catch:
			_choice(t[0].name + _times(t[1]), Rules.item(t[0].key).about, "clean", _clean.bind(t[0].key))
	for group: Array in GROUPS:
		var said := false
		for t: Array in things.values():
			if t[0].kind not in group[1] or (t[0].stackable and h.equipment.values().has(t[0])):
				continue
			if not said:
				_head(group[0])
				said = true
				var all: Array = things.values().filter(func(o: Array) -> bool: return o[0].kind == "material")
				if "material" in group[1] and all.size() > 1:
					_choice("All materials", "%d kinds, to pass on or to leave behind at once." % all.size(), "move ...", func() -> void: _parting(get_global_mouse_position(), h, {}, 0))
			var it: Dictionary = t[0]
			_gear_row(h, it, t[1])
			scroll.listen(_choices[-1], _parting.bind(h, it, t[1]))


func _gear_row(h: Hero, it: Dictionary, n: int) -> void:
	if h.alive() and Encounter.usable(it) and (it.effect in ["mana", "paste", "antidote"] or (it.spell and Rules.entry("spells", it.spell).kind in HELPS)):
		_choice(it.name + _times(n), it.about, "use", _use.bind(h, it))
	else:
		if it.effect and it.effect.begins_with("blood:"):
			var why := h.blood_obstacle()
			_choice(it.name, it.about, why if why else "take in", func() -> void:
				if h.take_in_blood(it.effect.get_slice(":", 1)):
					h.take(it.key)
					_tell("", "%s takes in the blood." % h.name)
				else:
					_tell(why, ""))
			return
		if Unknown.hides(it):
			_choice(it.name, it.about, "look ...", _look_at.bind(h, it))
			return
		if Realms.is_pill(it):
			_choice(it.name + _times(n), it.about, "pass on ...", _pass_on.bind(h, it))
			return
		if it.kind == "ammo":
			var w: Variant = h.equipment.weapon
			var fits: bool = w != null and w.ammo == it.ammo
			var now: bool = fits and h.ammo_for(w).key == it.key
			_choice(it.name + _times(n), it.about + (" %s shoots these now." % h.name if now else ""), "" if now else "shoot these" if fits else "pass on ...", _load.bind(h, it) if fits else _pass_on.bind(h, it))
			return
		if Treasure.loose(h, it):
			_choice(it.name, it.about + Treasure.fed_text(h, it), "bind ...", _bond.bind(h, it))
			return
		var use := h.can_use(it)
		_choice(it.name + _times(n), it.about + Treasure.fed_text(h, it), "" if not it.slot else "put on" if use else "pass on ...", _put_on.bind(h, it) if use else _pass_on.bind(h, it))


static func _times(n: int) -> String:
	return " x%d" % n if n > 1 else ""


## A line that can be pressed. Without ``does`` it only tells about itself.
func _choice(called: String, about: String, does: String, on_press: Callable) -> void:
	var b := InkTheme.choice(called, about, does, on_press if does else func() -> void: _note.text = about)
	_rows.add_child(b)
	_choices.append(b)


func _put_on(h: Hero, it: Dictionary) -> void:
	_tell(h.equip(it), "%s: %s." % [h.name, it.name])


func _load(h: Hero, it: Dictionary) -> void:
	h.loaded = it.key
	_tell("", "%s shoots the %s from now on." % [h.name, it.name])


## A found thing nobody knows. The best expert of the party has a look; other ways to find out are named.
func _look_at(h: Hero, it: Dictionary) -> void:
	var said := Unknown.study(party, it)
	var parts := [it.about, said[0]]
	if said[1]:
		it = Unknown.reveal(h, it)
		changed.emit()
		refresh()
		return scroll.tell(it.name, [said[0], it.about] + ([["It suits", _suited(it)]] if Treasure.shape(it) else []))
	var by := Unknown.caster(party)
	if by:
		parts.append(InkTheme.choice("Identify", "%s casts the spell." % by.name, "cast", func() -> void:
			scroll.close()
			var s := Rules.entry("spells", "identify")
			var told := Magic.cast_in_camp(by, s, 1, by, party)
			if told.any(func(e: FightEvent) -> bool: return e.kind == "utility"):
				var now := Unknown.reveal(h, it)
				_done([])
				scroll.tell(now.name, [now.about] + ([["It suits", _suited(now)]] if Treasure.shape(now) else []))
			else:
				_done(told)))
	parts.append("Temples can tell what it is, and so can shops that deal in such things.")
	var does := []
	if not Treasure.shape(Unknown.real(it)):
		parts.append("Whoever puts it on finds out, but what is cursed does not come off again.")
		if h.alive() and h.can_use(it):
			does.append(["%s puts it on" % h.name, func() -> void:
				var no := h.equip(it)
				var now := Unknown.real(it)
				_tell(no, "It is %s. %s" % [now.name, now.about])])
	does.append(["Pass it on ...", _pass_on.bind(h, it)])
	scroll.tell(it.name, parts, 500, does)


func _suited(it: Dictionary) -> String:
	var fits := party.members.filter(func(m: Hero) -> bool: return m.alive() and Treasure.unfit(m, it) == "").map(func(m: Hero) -> String: return m.name)
	return Words.listing(fits) if fits else "nobody in the party"


## A treasure that belongs to nobody yet: what it would mean to bind it, and to whom it could go instead.
func _bond(h: Hero, it: Dictionary) -> void:
	var why := Treasure.unfit(h, it)
	var does := []
	if why == "" and h.alive():
		does.append(["Bind it to %s for good" % h.name, func() -> void:
			var no := h.equip(it) if it.slot else ""
			if no == "":
				Treasure.bind(h, it)
			_tell(no, "The %s is bound to the soul of %s." % [it.name, h.name])])
	if party.members.any(func(m: Hero) -> bool: return m != h and not m is Beast):
		does.append(["Pass it on ...", _pass_on.bind(h, it)])
	scroll.tell(it.name, [it.about, ["Bond", "A treasure binds itself to one soul, once and for good. It can never be sold or passed on after that, and it takes one of the places a soul has for bonds: %s. Bound, it takes a twentieth of the hero's experience until it is sated, and can then be raised." % Bonds.words(h)],
		[h.name, CreationView._upper(why) + "." if why else "It suits %s." % h.name],
		["It suits", _suited(it)]], 540, does)


## What can be done with a thing besides using it: some or all of it goes to somebody else or on the ground. Without a thing all materials.
func _parting(spot: Vector2, h: Hero, it: Dictionary, n: int) -> void:
	var rows: Array = [[it, n]] if it else Bags.carried(h).values().filter(func(t: Array) -> bool: return t[0].kind == "material")
	var entries := []
	var counts := [1] if n == 1 else [0] if not it else [1, n] if n < 4 else [1, n / 2, n]
	for k: int in counts:
		var some: String = "" if counts.size() == 1 else "%d of them " % k if k < n else "all %d " % n
		entries.append(["Pass %son ..." % some, _pass_to.bind(spot, h, rows, k)])
	for k: int in counts:
		var some: String = "it " if n == 1 else "them all " if not it else "%d of them " % k if k < n else "all %d " % n
		entries.append(["Leave %shere" % some, _leave.bind(h, rows, k)])
	if it and Treasure.shape(Unknown.real(it)):
		entries = [["Pass it on ...", _pass_to.bind(spot, h, rows, 1)]]      # nobody loses such a thing by a slip of the finger
	scroll.menu(spot, it.name + _times(n) if it else "All materials", entries)


## ``n`` pieces of each, 0 for all.
func _pass_to(spot: Vector2, h: Hero, rows: Array, n: int) -> void:
	var entries := []
	for m in party.members:
		if m == h or m is Beast or not m.alive():
			continue
		var fits := func(r: Array) -> int: return mini(n if n else r[1], Bags.room_for(m, r[0]))
		if not rows.any(func(r: Array) -> bool: return fits.call(r) > 0):
			continue
		entries.append([m.name, func() -> void:
			var short := false
			for r: Array in rows:
				var goes: int = fits.call(r)                    # counted anew, because every kind takes room
				short = short or goes < (n if n else r[1])
				if goes > 0 and not (r[0].kind == "bag" and not Bags.can_spare(h, r[0])):
					m.give(r[0], h.take(r[0].key, goes))
				elif goes > 0:
					return _tell("%s needs the %s for what is in it" % [h.name, r[0].name], "")
			_tell("", "%s passes %s to %s.%s" % [h.name, "the " + rows[0][0].name if rows.size() == 1 else "materials", m.name, " There was no room for the rest." if short else ""])])
	if entries.is_empty():
		return _tell("nobody else has room for it", "")
	scroll.menu(spot, "Pass on to", entries)


func _leave(h: Hero, rows: Array, n: int) -> void:
	var gone := []
	for r: Array in rows:
		if r[0].kind == "bag" and not Bags.can_spare(h, r[0]):
			return _tell("%s needs the %s for what is in it" % [h.name, r[0].name], "")
		gone.append([r[0], h.take(r[0].key, n if n else r[1]), null])
	left.emit(gone)
	_tell("", "%s leaves %s on the ground, where it stays for a day." % [h.name, "the " + rows[0][0].name if rows.size() == 1 else "all that"])


## Hands a thing from the pack to somebody else.
func _pass_on(h: Hero, it: Dictionary) -> void:
	var entries := party.members.filter(func(m: Hero) -> bool: return m != h and not m is Beast and Bags.room_for(m, it) > 0).map(func(m: Hero) -> Array:
		var fits := Treasure.unfit(m, it) == "" if Treasure.shape(it) else m.can_use(it)
		return [m.name + (" (can use it)" if fits else ""), func() -> void:
			if it.kind == "bag" and not Bags.can_spare(h, it):
				return _tell("%s needs the %s for what is in it" % [h.name, it.name], "")
			h.take(it.key)
			m.give(it)
			_tell("", "%s passes the %s to %s." % [h.name, it.name, m.name])])
	if entries.is_empty():
		return _tell("nobody else has room for it", "")
	scroll.menu(get_global_mouse_position(), "Pass the %s to" % it.name, entries)


func _take_off(h: Hero, slot: String) -> void:
	_tell(h.unequip(slot), "")


func _tell(why: String, else_: String) -> void:
	changed.emit()
	refresh()
	_note.text = CreationView._upper(why) + "." if why else else_


func _show_skills(h: Hero) -> void:
	if h is Beast:
		_rows.add_child(InkTheme.label("A beast has no skills. It learns arts, on the page Growth.", 15, InkTheme.DIM, true))
		return
	if h.skill_points:
		_rows.add_child(InkTheme.label("%d skill points to spend." % h.skill_points, 16))
	_choice("Creatures", "What %s has learnt about them by inspecting and defeating." % h.name, "read", _creatures.bind(h))
	_choice("Plants", "What %s has learnt about them by finding and gathering." % h.name, "read", _herbs.bind(h))
	_choice("Ores", "What %s has learnt about them by finding and digging." % h.name, "read", _ores.bind(h))
	_choice("Fish", "What %s has caught, and how heavy it was." % h.name, "read", _fish.bind(h))
	_choice("Skills of knowledge", "What Mapping, Spirit Sense, Artifacts and others tell at their higher tiers.", "read", func() -> void: scroll.tell("Skills of knowledge", SkillList.HIGHER))
	var groups := {}
	for s: Dictionary in Rules.table("skills"):
		if h.skill(s.key) or h.may_learn(s.key):
			groups.get_or_add(s.category, []).append(s)
	for category: String in groups:
		_head({"weaponry": "Weapons", "physical": "Body", "academic": "Learning", "personal": "Inner strength", "craft": "Crafts"}.get(category, category.capitalize()))
		for s: Dictionary in groups[category]:
			var next := h.next_tier(s.key)
			var shut := Realms.shut(h, s.key, h.skill_tier(s.key) + 1) if next and h.skill(s.key) else ""
			var line := InkTheme.line(s.name, Words.upper(s.use) + "." + (" %s %s." % [next.name, shut] if shut else ""), Rules.table("tiers")[h.skill_tier(s.key)].name if h.skill(s.key) else "")
			var bar := InkTheme.bar(h.skill(s.key) / 100.0, InkTheme.TEXT)
			bar.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
			bar.custom_minimum_size.x = 110
			var value := InkTheme.label(str(h.skill(s.key)), 16, InkTheme.TEXT if h.skill(s.key) else InkTheme.DIM)
			value.custom_minimum_size.x = 34
			value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			for part: Control in [bar, value]:
				InkTheme.head(line).add_child(part)
				InkTheme.head(line).move_child(part, 1)
			_rows.add_child(line)


## The families and kinds a hero knows.
func _creatures(h: Hero) -> void:
	var parts := ["Mythology %d, %s. At this tier a family or a kind can be known up to %d." % [h.skill(Knowing.SKILL), Rules.table("tiers")[h.skill_tier(Knowing.SKILL)].name, Knowing.ceiling(h)]]
	for row: Array in Knowing.book(h):
		var why: String = {"blood": "The blood knows them. ", "dao": "The Dao is close to them. "}.get(row[2], "")
		parts.append(["%s, %d" % [Words.upper(row[0]), row[1]], why + (", ".join(row[3].map(func(k: Array) -> String: return "%s %d" % k)) + "." if row[3] else "No kind of them in particular.")])
	parts.insert(1, "Who knows a creature well tames it more easily, gets more hides, trophies and essence out of it, and lands critical hits on it more often.")
	if parts.size() == 2:
		parts.append("Nothing yet. Inspect creatures from near by, study them in a fight, and defeat them.")
	scroll.tell("%s and the creatures" % h.name, parts)


func _herbs(h: Hero) -> void:
	var parts := ["Herbalism %d, %s. At this tier a plant or a family can be known up to %d." % [h.skill(Herbs.SKILL), Rules.table("tiers")[h.skill_tier(Herbs.SKILL)].name, h.skill_ceiling(Herbs.SKILL)],
		"Many plants hide. The best herbalist of the party notices them, up to %d steps away for %s, and those it knows well more often. To notice and to gather them teaches." % [Herbs.reach(h), h.name]]
	for row: Array in Herbs.book(h):
		parts.append(["%s, %d" % [row[0], row[1]], ", ".join(row[2].map(func(k: Array) -> String: return "%s %d" % k)) + "." if row[2] else "No plant of them in particular."])
	if parts.size() == 2:
		parts.append("Nothing yet.")
	scroll.tell("%s and the plants" % h.name, parts)


func _ores(h: Hero) -> void:
	var parts := ["Mining %d, %s. At this tier an ore or a family can be known up to %d." % [h.skill(Ores.SKILL), Rules.table("tiers")[h.skill_tier(Ores.SKILL)].name, h.skill_ceiling(Ores.SKILL)],
		"A search shows what lies in the ground up to %d levels down. Who does not know an ore sees only reddish earth or dark rock. It can be dug up all the same, but half is lost. To find ore one knows teaches, and to dig teaches more." % (Gather.SHALLOW + h.skill(Ores.SKILL) / 2)]
	var known: Array = Tables.of("veins").ore_of.keys().filter(func(m: String) -> bool: return Ores.knows(h, m)).map(func(m: String) -> String: return m.replace("_", " "))
	parts.append(["%s can tell" % h.name, Words.upper(", ".join(known)) + "."])
	for row: Array in Ores.book(h):
		parts.append(["%s, %d" % [row[0], row[1]], ", ".join(row[2].map(func(k: Array) -> String: return "%s %d" % k)) + "." if row[2] else "None of them in particular."])
	scroll.tell("%s and the ores" % h.name, parts)


func _fish(h: Hero) -> void:
	var parts := ["Fishing %d, %s. Tap water to fish in it, with a rod and bait in the pack." % [h.skill(Fishing.SKILL), Rules.table("tiers")[h.skill_tier(Fishing.SKILL)].name],
		"The mark runs along a bar: a pull counts while it is in the green range. Skill, bait and knowing the fish make that range wider, Dexterity and Speed make the mark slower, and a stronger rod needs fewer pulls.",
		"Fish are as strong as the land they live in: older and larger where it is dangerous. Some are steeped in an element and hold a reagent for alchemy beside their meat."]
	for row: Array in Fishing.book(h):
		parts.append([row[0].name, "%d caught, the heaviest %s kg. Known %d of 100. Lives in: %s. Likes %s." % [row[2], str(row[3]), row[1], ", ".join(row[0].waters.map(func(w: String) -> String: return Fishing.WATERS[w])), " and ".join(row[0].likes.map(func(k: String) -> String: return Fishing.SORTS[k]))]])
	if parts.size() == 3:
		parts.append("Nothing caught yet.")
	scroll.tell("%s and the fish" % h.name, parts)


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
				if h.alive() and s.kind in HELPS and h.max_power(s) > 0:
					_choice(s.name, CreationView._upper(s.about) + ". " + (Ranks.about(s) + "." if Ranks.about(s) else ""), "cast, %d points" % s.cost, _cast.bind(h, s))
				else:
					_rows.add_child(InkTheme.line(s.name, CreationView._upper(s.about) + ". " + (Ranks.about(s) + "." if Ranks.about(s) else ""), "level %d, %d points" % [s.level, s.cost]))


func _show_body(h: Hero) -> void:
	_head("Blood and body")
	if h.blood:
		var b := Rules.entry("bloods", h.blood)
		_rows.add_child(InkTheme.line("%s: %s, %s" % ["Bloodline" if b.line else "Ancestry", b.name, Hero.STAGES[h.blood_stage]], ("" if h.blood_stage else "Wakes at level %d; " % Rules.table("steps")[1][0]) + Rules.stage_words(b, h.blood_stage) + "."))
	for t: String in h.techniques:
		var row := Rules.entry("techniques", t)
		_rows.add_child(InkTheme.line("%s, depth %d" % [row.name, h.techniques[t]], CreationView._upper(row.texts[h.techniques[t] - 1]) + "."))
	_rows.add_child(InkTheme.line("Sees", Rules.SIGHT[h.sight()] + "."))
	if h.body_options():
		_head("The next step, at level %d" % Rules.table("steps")[h.body_steps][0])
		for o: Dictionary in h.body_options():
			_rows.add_child(InkTheme.line(o.name, CreationView._upper(o.text) + "."))
	_head("Resistance in percent")
	var names := []
	for r: String in Rules.REALMS:
		names.append("%s %d" % [r, h.resist(r)])
	_rows.add_child(InkTheme.label(CreationView._upper(", ".join(names)) + ".", 16, InkTheme.TEXT, true))
	if h is Beast:
		return
	_head("The Dao")
	var called := func(e: String) -> String: return Rules.entry("elements", e).name
	if h.roots[0]:
		_rows.add_child(InkTheme.line("Roots", "Strong in %s; %s %s." % [called.call(h.roots[0]), " and ".join(h.roots.slice(1).map(called)), "closed" if h.closed_elements() else "half as easy to learn"]))
	_rows.add_child(InkTheme.line("Element", "%s: %s." % [called.call(h.element), Rules.entry("elements", h.element).text] if h.element else "To be chosen at level %d." % Hero.ELEMENT_LEVEL))
	_rows.add_child(InkTheme.line("Path", Rules.entry("paths", h.path).name + "." if h.path else "To be chosen in a temple, from level %d on." % Hero.PATH_LEVEL))
	if Minor.pure(h) or h.minor:
		_rows.add_child(InkTheme.line("Minor Dao", Minor.words(h)))
	if h.second:
		_rows.add_child(InkTheme.line("Second Dao", "%s%s." % [called.call(h.second[0]), ", path of " + Rules.entry("paths", h.second[1]).name if h.second.size() > 1 else ""]))


# ------------------------------------------------- spells and potions ----
## Who needs a spell or a potion most.
func _needy(h: Hero, kind: String) -> Hero:
	var all := party.members
	var share := func(m: Hero) -> float: return m.hp / float(m.max_hp)
	match kind:
		"resurrect":
			all = all.filter(func(m: Hero) -> bool: return not m.alive())
			return all[0] if all else h
		"cure":
			var ill := all.filter(func(m: Hero) -> bool: return m.alive() and m.conditions.keys().any(func(c: String) -> bool: return c in Rules.AILMENTS))
			return Records.smallest(ill, share) if ill else h
		"poison":
			var ill := all.filter(func(m: Hero) -> bool: return m.alive() and m.has("poisoned"))
			return Records.smallest(ill, share) if ill else h
		"stamina":
			share = func(m: Hero) -> float: return m.stamina / float(maxi(1, m.max_stamina))
		"mana":                                             # the drinker, if a caster; else whoever is driest
			share = func(m: Hero) -> float:
				var now := 0
				var most := 0
				for r: String in m.sp:
					now += m.sp[r][0]
					most += m.sp[r][1]
				return now / float(most) if most else 2.0
			if share.call(h) < 2:
				return h
	return Records.smallest(all.filter(func(m: Hero) -> bool: return m.alive()), share)


func _cast(h: Hero, s: Dictionary) -> void:
	_done(Magic.cast_in_camp(h, s, 1, _needy(h, s.kind), party))


func _use(h: Hero, it: Dictionary) -> void:
	_done(Magic.use_in_camp(h, it, _needy(h, {"mana": "mana", "paste": "heal", "antidote": "poison"}[it.effect] if not it.spell else Rules.entry("spells", it.spell).kind), party))


func _make_simple(h: Hero, key: String) -> void:
	var said := Herbs.make(party, key, h)
	if said:
		spent.emit([said])
	_again(said if said else "There is no room for it.")


func _clean(key: String) -> void:
	var said := Fishing.clean(party, key)
	if said:
		spent.emit([said])
	_again(said if said else "There is no room for it.")


func _done(events: Array) -> void:
	var lines := Battle.told(events)
	spent.emit(lines)
	_again(" ".join(lines))


## The page once more after a choice, with the keys where they were.
func _again(note: String) -> void:
	var held := _choices.find(get_viewport().gui_get_focus_owner())
	var down := _roll.scroll_vertical
	refresh()
	_note.text = note
	if held >= 0 and _choices:
		_choices[mini(held, _choices.size() - 1)].grab_focus.call_deferred()
		_stay(down)


func _stay(down: int) -> void:
	for _k in range(4):
		await get_tree().process_frame
	_roll.scroll_vertical = down


# ------------------------------------------------------------- growth ----
func _show_growth(h: Hero) -> void:
	if not h.alive():
		_rows.add_child(InkTheme.label("%s is dead." % h.name, 16))
		return
	if h.can_level_up():
		_choice("Reach level %d" % (h.level + 1), "More life, a better attribute, skill points and for some a new spell.", "take", _level.bind(h))
	else:
		_rows.add_child(InkTheme.label("%d more experience for level %d." % [maxi(0, h.xp_for(h.level + 1) - h.xp), h.level + 1], 16, InkTheme.DIM))
	if h is Beast:
		return _show_beast(h)
	if owes(h) and not h.can_level_up():
		_choice("Decide for me", "%s spends points and picks spells as an experienced player would." % h.name, "do it", _decide.bind(h))
	_head("Realm: %s, %d of %d" % [Realms.called(h.realm), h.realm, Realms.TOP])
	if h.boons:
		_rows.add_child(InkTheme.label("Medicine has given: %s." % Realms.taken_text(h), 15, InkTheme.DIM, true))
	if h.realm < Realms.TOP:
		var why := Realms.obstacle(h)
		var known := Realms.knows(h, h.realm + 1, party)
		_rows.add_child(InkTheme.line("Next: " + Realms.called(h.realm + 1), "A ritual in a temple or the hall of a sect, with a medicine." + (" Best: grade %d, %s, for %s." % [
			Realms.top_grade(h.realm + 1), Realms.GRADES[Realms.top_grade(h.realm + 1) - 1], " or ".join(Realms.nature(h).map(Realms.named))] if known else ""), why if why else "ready"))
	_choice("The seven realms", "What each of them needs and opens.", "read", func() -> void: scroll.tell("The seven realms", Realms.words(), 600))
	if h.spell_picks > 0 and h.learnable_spells():
		_head("New spells: %d to learn" % h.spell_picks)
		for s: Dictionary in h.learnable_spells():
			_choice(s.name, CreationView._upper(s.about) + ". " + (Ranks.about(s) + "." if Ranks.about(s) else ""), "%s, level %d" % [s.realm, s.level], _grow.bind(h, func() -> bool: return h.learn_spell(s.key), "%s learns %s." % [h.name, s.name]))
	if h.element == "" and h.element_options():
		_head("The Dao: which element?")
		for e: Dictionary in h.element_options():
			_choice(e.name, CreationView._upper(e.text) + ".", "follow", _grow.bind(h, func() -> bool: return h.choose_element(e.key), "%s follows the Dao of %s." % [h.name, e.name]))
	if h.path == "" and h.path_options():
		_rows.add_child(InkTheme.label("%s can choose a path for the Dao now, at the shrine of any temple." % h.name, 15, InkTheme.TEXT, true))
	if Minor.options(h):
		_head("The minor Dao of humans")
		_rows.add_child(InkTheme.label("One weapon or one spell to be better with than others." if h.minor.is_empty() else "Widen it, or begin another.", 15, InkTheme.DIM, true))
		for o: Dictionary in Minor.options(h):
			_choice(o.name, CreationView._upper(o.text) + ".", "follow", _grow.bind(h, func() -> bool: return Minor.choose(h, o.key), "%s follows a minor Dao: %s." % [h.name, o.name.trim_prefix("Widen: ")]))
	if Minor.second_elements(h) or Minor.second_paths(h):
		_rows.add_child(InkTheme.label("%s can follow a second Dao now, at the shrine of any temple." % h.name, 15, InkTheme.TEXT, true))
	for k: String in h.skills:
		for b: Dictionary in h.branch_options(k):
			if b == h.branch_options(k)[0]:
				_head("%s: which way?" % Rules.entry("skills", k).name)
			_choice(b.name, CreationView._upper(b.text) + ".", "become", _grow.bind(h, func() -> bool: return h.choose_branch(b.key), "%s becomes %s." % [h.name, Rules.a(b.name)]))
	if h.body_options() and h.highest_level >= Rules.table("steps")[h.body_steps][0]:
		var why := h.body_obstacle(party.members)
		_head("The body, %d points" % h.body_price())
		for o: Dictionary in h.body_options():
			if why:
				_rows.add_child(InkTheme.line(o.name, CreationView._upper(o.text) + ".", why))
			else:
				_choice(o.name, CreationView._upper(o.text) + ".", "take", _grow.bind(h, func() -> bool: return h.train_body(o.key, party.members), "%s breaks through." % h.name))
	_head("Skills: %d points to spend" % h.skill_points)
	for s: Dictionary in Rules.table("skills"):
		var t := h.next_tier(s.key)
		if h.tier_obstacle(s.key) == "":
			_choice("%s, %d" % [s.name, h.skill(s.key)], "Full. The next tier is %s." % t.name, "open for %d" % h.tier_price(s.key),
				_grow.bind(h, func() -> bool: return h.open_tier(s.key), "%s is now %s in %s." % [h.name, t.name, s.name]))
		elif h.skill_points > 0 and _can_study(h, s):
			_choice("%s, %d of %d" % [s.name, h.skill(s.key), h.skill_ceiling(s.key)], s.use, "+%d" % mini(h.per_point(s.key), h.study_room(s.key)),
				_grow.bind(h, func() -> bool: return h.train(s.key) > 0, ""))
		elif h.skill_points > 0 and Learning.words(h, s.key):
			_rows.add_child(InkTheme.line("%s, %d of %d" % [s.name, h.skill(s.key), h.skill_ceiling(s.key)], Learning.words(h, s.key)))
		elif h.may_learn(s.key) and h.skill(s.key) and h.skill(s.key) >= h.skill_ceiling(s.key) and t:
			_rows.add_child(InkTheme.line("%s, %d" % [s.name, h.skill(s.key)], "Full. The next tier, %s, %s.%s" % [t.name, h.tier_obstacle(s.key), hint.call(h, s.key) if hint else ""]))


## The arts of a spirit beast and what its core asks for.
func _show_beast(b: Beast) -> void:
	_rows.add_child(InkTheme.label("%s, %s. It grows by itself; you choose its arts and feed its core." % [b.people_name(), b.nature().text], 15, InkTheme.DIM, true))
	_head("Arts: %d point%s to spend" % [b.art_points(), "" if b.art_points() == 1 else "s"])
	for a: Dictionary in b.art_choices():
		var deep: int = b.arts.get(a.key, 0)
		var why := b.art_obstacle(a.key)
		var what: String = "%s, depth %d" % [a.name, deep] if deep else a.name
		var next := CreationView._upper(b.art_words(a.key, mini(deep + 1, 3))) + "."
		if why:
			_rows.add_child(InkTheme.line(what, next, why))
		else:
			_choice(what, next, "learn", _grow.bind(b, func() -> bool: return b.learn_art(a.key), "%s learns %s." % [b.name, a.name]))
	_head("The core")
	if b.core:
		_rows.add_child(InkTheme.label(CreationView._upper(b.core_words(b.core)) + ".", 15, InkTheme.TEXT, true))
	var meal := b.meal(party.members)
	if meal:
		_choice("Feed on " + Rules.item(Rules.table("grades")[meal - 1].essence).name, CreationView._upper(b.core_words(meal)) + ".", "feed",
			_grow.bind(b, func() -> bool: return b.feed(party.members), "The core of %s is refined." % b.name))
	else:
		_rows.add_child(InkTheme.label(b.hunger() + ".", 15, InkTheme.DIM, true))


func _level(h: Hero) -> void:
	var up := h.level_up(null, false)
	Sounds.sting("level")
	var line := "%s reaches %s." % [h.name, Hero.gains_text(up)]
	told.emit(line)
	changed.emit()
	_again(line)


func _decide(h: Hero) -> void:
	var rng := Lattice.rng(["decide", h.name, h.level, h.xp])
	for key: String in h._pick_spells(h.learnable_spells(), mini(h.spell_picks, h.learnable_spells().size()), rng) if h.spell_picks else []:
		h.learn_spell(key)
	h.auto_train(rng)
	Minor.decide(h)
	h.open_tier(Knowing.SKILL)
	changed.emit()
	_again("%s has decided." % h.name)


func _grow(h: Hero, does: Callable, line: String) -> void:
	if does.call():
		if line:
			told.emit(line)
		changed.emit()
		_again(line if line else "%d points left." % h.skill_points)
