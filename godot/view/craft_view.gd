class_name CraftView
extends Control
## The workbench: smithing, leatherworking, brewing, enchanting, talismans, and taking things apart. In a settlement there is a forge and craftsmen for hire,
## in the open everything but smithing can be done.
##
## Keys: Tab goes to the next craft, left and right to the next hero, up and down along the page, Enter looks at a piece of work, G turns to the
## next kind of stuff, A shows everything or only what can be made now, Escape or J goes out again.

signal opened
signal raise(target: Crafts.Target, by: Hero)      # a treasure is left in the workshop; no hero: a master is paid
signal fetched(row: Dictionary)
signal work(recipe: Crafts.Recipe, who: Hero, target: Crafts.Target, hired: bool, to: Hero)      # no recipe: the target is taken apart

const SALVAGE := "salvage"
const RAISE := "treasures"
const TABS := [["smithing", "Smithing"], ["leatherworking", "Leather"], ["brewing", "Alchemy"], ["enchanting", "Enchanting"], ["scribe", "Talismans"], [SALVAGE, "Take apart"], [RAISE, "Treasures"]]
const GRADES := [[1, "Plain"], [2, "Silver"], [3, "Star iron"], [4, "Rune"], [5, "Adamant"], [6, "Aether"], [0, "Other"]]
const SOURCES := "Ore comes from digging and from veins in dungeons, herbs from gathering, hides from beasts, essences from creatures of magic and from magic things taken apart. Shops sell the simpler ones."

var scroll: ScrollView
var party: Party
var place := {}                      # where the bench stands: {"name", "tier", "id"}, tier 0 in the open
var now := Callable()                # the minute it is
var craft := "brewing"
var grade := 1                       # which gear is listed; 0: ammunition and other small things
var ready_only := false
var who: Hero
var busy := false                    # the work goes on behind the curtain

var _choices: Array[Button] = []
var _left := VBoxContainer.new()
var _side: ScrollContainer
var _sheet := PanelContainer.new()
var _aside := false                  # on a slim screen: the page about the party and its materials is open
var _tabs := HFlowContainer.new()
var _roll := ScrollContainer.new()
var _rows := VBoxContainer.new()
var _note := InkTheme.label("", 16, InkTheme.TEXT, true)


func _init() -> void:
	theme = InkTheme.choices()
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_sheet.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_sheet)
	var all := VBoxContainer.new()
	all.add_theme_constant_override("separation", 8)
	_sheet.add_child(all)
	var top := HBoxContainer.new()
	all.add_child(top)
	_tabs.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for way: String in ["h_separation", "v_separation"]:
		_tabs.add_theme_constant_override(way, 6)
	top.add_child(_tabs)
	var out := InkTheme.button("Leave", close)
	out.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	top.add_child(out)
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 18)
	columns.size_flags_vertical = Control.SIZE_EXPAND_FILL
	all.add_child(columns)
	_left.add_theme_constant_override("separation", 7)
	_side = InkTheme.roll(_left)
	columns.add_child(_side)
	_rows.add_theme_constant_override("separation", 4)
	columns.add_child(InkTheme.roll(_rows, _roll))
	all.add_child(_note)


## The screen has another size now.
func fold() -> void:
	InkTheme.spread(_sheet)
	_side.custom_minimum_size.x = 0.0 if Pages.slim else 285.0
	_side.size_flags_horizontal = Control.SIZE_EXPAND_FILL if Pages.slim else Control.SIZE_FILL
	_aside = _aside and Pages.slim
	if visible:
		show_page()


func open(who_: Party, place_: Dictionary) -> void:
	party = who_
	place = place_
	_aside = false
	visible = true
	opened.emit()
	turn(craft)


func close() -> void:
	if not busy:
		visible = false


func say(text: String) -> void:
	_note.text = text


## To another craft, with the ablest hero at the bench.
func turn(to: String) -> void:
	craft = to
	_aside = false
	if to not in [SALVAGE, RAISE]:
		who = Crafts.best(party, to)
	elif who == null or who not in Crafts.members(party):
		who = Crafts.best(party, "enchanting")
	say("")
	show_page()


func pick(h: Hero) -> void:
	who = h
	_aside = false
	say("")
	show_page()


func _graded() -> bool:
	return craft in ["smithing", "leatherworking"]


func _forge() -> bool:
	return place.tier > 0


func _input(event: InputEvent) -> void:
	if not visible or scroll.visible or not event is InputEventKey or not event.pressed:
		return
	var up := Crafts.members(party)
	match event.keycode if not busy else KEY_NONE:
		KEY_LEFT: pick(up[posmod(up.find(who) - 1, up.size())])
		KEY_RIGHT: pick(up[posmod(up.find(who) + 1, up.size())])
		KEY_TAB:
			var at := TABS.find_custom(func(t: Array) -> bool: return t[0] == craft)
			turn(TABS[posmod(at + (-1 if event.shift_pressed else 1), TABS.size())][0])
		KEY_G when _graded():
			_show(GRADES[posmod(GRADES.find_custom(func(g: Array) -> bool: return g[0] == grade) + (-1 if event.shift_pressed else 1), GRADES.size())][0])
		KEY_A: _filter()
		KEY_ESCAPE, KEY_J: close()
		KEY_UP, KEY_DOWN when _choices.is_empty():
			_roll.scroll_vertical += 60 if event.keycode == KEY_DOWN else -60
		KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END:
			return
		_:
			var i: int = event.keycode - KEY_1
			if not busy and i >= 0 and i < party.members.size() and party.members[i] in up:
				pick(party.members[i])
	get_viewport().set_input_as_handled()


func _show(which: int) -> void:
	grade = which
	show_page()


func _filter() -> void:
	ready_only = not ready_only
	show_page()


# --------------------------------------------------------------- page ----
func show_page() -> void:
	InkTheme.clear(_tabs)
	InkTheme.clear(_left)
	InkTheme.clear(_rows)
	_choices.clear()
	if Pages.slim:
		_tab(who.name, _aside, func() -> void:
			_aside = not _aside
			show_page())
	_side.visible = _aside or not Pages.slim
	_roll.visible = not _side.visible or not Pages.slim
	if Pages.slim or Pages.low:
		_tab(_called(craft) + "  ...", not _aside, func() -> void:
			scroll.menu(null, "The workbench", TABS.map(func(t: Array) -> Array: return [t[1], turn.bind(t[0])])))
	else:
		for t: Array in TABS:
			_tab(t[1], t[0] == craft, turn.bind(t[0]))
	_show_left()
	if craft == SALVAGE:
		_show_salvage()
	elif craft == RAISE:
		_show_treasures()
	elif craft == "enchanting":
		_show_pieces()
	else:
		_show_recipes()
	if _choices:
		_focus_first.call_deferred()
	Pages.to_top(_roll)


## The page once more after a deed, with the keys where they were.
func again() -> void:
	var down := _roll.scroll_vertical
	if who not in Crafts.members(party):
		who = Crafts.members(party)[0]
	show_page()
	for _k in range(4):
		await get_tree().process_frame
	_roll.scroll_vertical = down


func _focus_first() -> void:
	if _choices and _choices[0].is_inside_tree() and not _choices[0].is_queued_for_deletion():
		_choices[0].grab_focus()


func _called(key: String) -> String:
	return TABS[TABS.find_custom(func(t: Array) -> bool: return t[0] == key)][1]


func _tab(text: String, on: bool, does: Callable, into: Control = _tabs) -> void:
	var b := InkTheme.button(text, does)
	b.toggle_mode = true
	b.set_pressed_no_signal(on)
	into.add_child(b)


func _tell(text: String) -> void:
	_rows.add_child(InkTheme.label(text, 16, InkTheme.DIM, true))


func _choice(called: String, about: String, end: String, does: Callable, can: bool = true) -> void:
	var b := InkTheme.choice(called, about, end, does, can)
	_rows.add_child(b)
	_choices.append(b)
	scroll.listen(b, func(_at: Vector2) -> void: does.call())


func _pair(what: String, value: String) -> void:
	var line := HBoxContainer.new()
	var word := InkTheme.label(what, 16, InkTheme.DIM)
	word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(word)
	line.add_child(InkTheme.label(value, 16))
	_left.add_child(line)


func _show_left() -> void:
	_left.add_child(InkTheme.label("The workbench", 23))
	_left.add_child(InkTheme.label("%s: a forge, and craftsmen for hire" % place.name if _forge() else "In the open: no forge, no craftsmen", 15, InkTheme.DIM, true))
	if _forge():
		for c: String in Crafts.ALL:
			var able := Crafts.mastery(c, place.tier, place.get("people", ""))
			_pair("Best at %s here" % _called(c).to_lower(), str(able) if able else "nobody")
	_left.add_child(InkTheme.label("Who works?", 19))
	for h: Hero in Crafts.members(party):
		var b := InkTheme.button("", pick.bind(h))
		b.toggle_mode = true
		b.set_pressed_no_signal(h == who)
		b.custom_minimum_size.y = 49
		var row := HBoxContainer.new()
		row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 5)
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_theme_constant_override("separation", 8)
		row.add_child(InkTheme.picture(h.look(), 44))
		var colour := Color.WHITE if h == who else InkTheme.TEXT
		var words := InkTheme.label(h.name, 15, colour)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.clip_text = true
		row.add_child(words)
		row.add_child(InkTheme.label("level %d" % h.level if craft in [SALVAGE, RAISE] else "%s %d" % [Rules.entry("skills", craft).name, h.skill(craft)], 15, colour))
		b.add_child(row)
		_left.add_child(b)
	_pair("Gold of the party", str(Purse.total(party)))
	_left.add_child(InkTheme.label("Materials", 19))
	var all := Crafts.materials(party)
	for t: Array in all:
		_pair(t[0].name, str(t[1]))
	if all.is_empty():
		_left.add_child(InkTheme.label("None yet.", 15, InkTheme.DIM))
	_left.add_child(InkTheme.label(SOURCES, 14, InkTheme.DIM, true))


func _show_recipes() -> void:
	if _graded():
		var ways := InkTheme.flow(6)
		_rows.add_child(ways)
		for g: Array in GRADES:
			_tab(g[1], g[0] == grade, _show.bind(g[0]), ways)
	var also := InkTheme.flow(6)
	_rows.add_child(also)
	_tab("Only what can be made now", ready_only, _filter, also)
	if craft == "smithing" and not _forge():
		_tell("Smithing needs the forge of a settlement.")
	var any := false
	for r: Crafts.Recipe in Crafts.recipes(craft, grade if _graded() else -1):
		var look := Crafts.outlook(party, who, r, _forge())
		var can: bool = look.obstacle == ""
		if ready_only and not can:
			continue
		any = true
		var needs := ", ".join(look.needs.map(func(n: Dictionary) -> String: return "%d %s" % [n.need, n.name]))
		_choice(r.name + (" x%d" % r.count if r.count > 1 else ""), needs + ("." if can else ". " + Words.upper(look.obstacle) + "."), "%d %%" % look.chance if can else "level %d" % r.level, _look.bind(r, null), can)
	if not any:
		_tell("Nothing of this can be made now. Turn off the choice above to see everything and what it takes.")


func _show_pieces() -> void:
	_tell("A piece takes a plus and one rune. Pick a piece to see what can be put into it.")
	var any := false
	for t: Crafts.Target in Crafts.targets(party):
		var all := Crafts.changes(t.item)
		if all.is_empty():
			continue
		any = true
		var now := all.filter(func(r: Crafts.Recipe) -> bool: return Crafts.outlook(party, who, r, _forge()).obstacle == "").size()
		_choice(t.item.name, t.item.about, _owner(t), _enchant.bind(t), now > 0)
	if not any:
		_tell("The party has nothing that takes an enchantment.")


func _owner(t: Crafts.Target) -> String:
	return t.owner.name + (", worn" if t.slot else "")


func _show_salvage() -> void:
	_tell("The piece is destroyed, and a part of what it is made of stays. Worn things have to be taken off first.")
	var any := false
	for t: Crafts.Target in Crafts.targets(party):
		var what := Crafts.salvage_of(t.item) if t.slot == "" else []
		if what:
			any = true
			_choice(t.item.name, "Gives about %d x %s. %s" % [what[2], Rules.item(what[1]).name, t.item.about], t.owner.name, _apart.bind(t))
	if not any:
		_tell("Nothing in the packs can be taken apart.")


# --------------------------------------------------------- treasures ----
func _show_treasures() -> void:
	_tell("A treasure of fate is bound to one soul. It takes a twentieth of its hero's experience until it is sated, less when the hero has more bonds. Then a master can deepen the bond by a level, for materials and some days in the workshop.")
	for row: Dictionary in party.raising:
		var it := Rules.item(row.key)
		var here: bool = row.site == place.get("id", -1)
		var done: bool = now.call() >= row.ready
		_choice(it.name, "In the workshop of %s, for %s." % [row.where, row.owner], "fetch it" if here and done else Treasure.wait_text(row, now.call()), func() -> void:
			if here and done:
				fetched.emit(row)
			else:
				say("The %s is in %s, %s." % [it.name, row.where, Treasure.wait_text(row, now.call())]), here and done)
	var any := not party.raising.is_empty()
	for t: Crafts.Target in Crafts.targets(party):
		var s := Treasure.shape(t.item)
		if s == 0:
			continue
		any = true
		var full := s >= Treasure.TOP
		var why := Treasure.obstacle(party, t.owner, t.item)
		var end := "not bound" if Treasure.loose(t.owner, t.item) else "full grown" if full else "sated" if Treasure.sated(t.owner, t.item) else "%d %%" % (100 * Treasure.fed(t.owner, t.item) / Treasure.need(t.owner, t.item))
		_choice(t.item.name, "%s. Soul bond %d of %d%s." % [_owner(t), s, Treasure.TOP, "" if full else ", " + (why if why else "ready to be raised")], end, _look_treasure.bind(t), why == "")
	if not any:
		_tell("The party has no treasure of fate. Some heroes are born with one, and now and then a boss in a dungeon has slept on one.")


func _look_treasure(t: Crafts.Target) -> void:
	var it := t.item
	if Treasure.shape(it) >= Treasure.TOP:
		return scroll.tell(it.name, [it.about], 540)
	var next := Treasure.next(it)
	var why := Treasure.obstacle(party, t.owner, it)
	var parts: Array = [it.about, ["Next level", next.about],
		["Hunger", "It has taken %d of %d experience." % [Treasure.fed(t.owner, it), Treasure.need(t.owner, it)] + (" It has to be worn to feed." if Treasure.ONLY_WORN and t.slot == "" and it.slot and not Treasure.sated(t.owner, it) else "")],
		["It takes", ", ".join(Treasure.needs(it).map(func(n: Array) -> String: return "%d %s (you have %d)" % [n[1], Rules.item(n[0]).name, Crafts.held(party, n[0])])) + ", and %s in the workshop." % Words.count(Treasure.days(it), "day")]]
	if why:
		parts.append(["Not yet", Words.upper(why) + "."])
	var does := []
	var none := Treasure.no_master(it, place.tier, place.get("people", ""))
	var rite := Bonds.ritual(t.owner, Treasure.shape(it))
	var cost := Treasure.price(it) + rite
	if none == "" and cost > Purse.total(party):
		none = "the master asks for %d gold, and the party has %d" % [cost, Purse.total(party)]
	parts.append(["The ritual", "%d gold, whoever does the work. %s" % [rite, Bonds.slower_text(t.owner)]])
	parts.append(["The master", "A master here does it for %d gold, the ritual included." % cost if none == "" else Words.upper(none) + "."])
	if why == "" and none == "":
		does.append(["Leave it with the master, %d gold" % cost, func() -> void: raise.emit(t, null)])
	var able := Treasure.is_master(who, it)
	parts.append([who.name, "%s %d, and the work needs about %d%s" % [Rules.entry("skills", Treasure.craft(it)).name, who.skill(Treasure.craft(it)), Gather.difficulty(Treasure.level(it)),
		": master enough to do it for the price of the ritual." if able and _forge() else ". It also takes the forge of a settlement." if able else "."]])
	if why == "" and able and _forge() and rite <= Purse.total(party):
		does.append(["Let %s do it, %d gold" % [who.name, rite], func() -> void: raise.emit(t, who)])
	scroll.tell(it.name, parts, 620, does)


# --------------------------------------------------- one piece of work ----
static func hours(n: int) -> String:
	return " ".join([("%d h" % (n / 60)) if n >= 60 else "", ("%d min" % (n % 60)) if n % 60 or n < 60 else ""]).strip_edges()


## The enchantments a piece takes, each with what it costs.
func _enchant(t: Crafts.Target) -> void:
	var parts: Array = [t.item.about]
	for r: Crafts.Recipe in Crafts.changes(t.item):
		var look := Crafts.outlook(party, who, r, _forge())
		var rune := Rules.entry("runes", r.change[1]) if r.change[0] == "rune" else {}
		var b := InkTheme.choice(r.name, ("%s. " % Words.upper(rune.text) if rune else "") + ", ".join(look.needs.map(func(n: Dictionary) -> String: return "%d %s" % [n.need, n.name])) + ".",
			"%d %%" % look.chance if look.obstacle == "" else "level %d" % r.level, func() -> void:
				scroll.close()
				_look(r, t), look.obstacle == "")
		parts.append(b)
	scroll.tell("%s, %s" % [t.item.name, _owner(t)], parts, 700)


func _look(r: Crafts.Recipe, t: Crafts.Target) -> void:
	var look := Crafts.outlook(party, who, r, _forge())
	var result := Crafts.changed(r, t.item) if t else Rules.item(r.makes)
	var parts: Array = [result.about]
	parts.append(["It takes", ", ".join(look.needs.map(func(n: Dictionary) -> String: return "%d %s (you have %d)" % [n.need, n.name, n.have])) + "."])
	parts.append([who.name, "%s %d, and the work needs about %d. " % [Rules.entry("skills", r.craft).name, look.skill, look.difficulty]
		+ ("%d %% to succeed, in %s." % [look.chance, hours(r.minutes)] if look.obstacle == "" else Words.upper(look.obstacle) + ".")])
	if look.bond:
		parts.append([Treasure.TOOLS[r.craft][0], "Bond %d: %d %% of that comes from it%s." % [look.bond, Treasure.SURE * look.bond, ", and the piece is likely to be finer" if r.gear else ""]])
	parts.append(["If it fails", "Half of the materials are lost" + (", never the piece." if t else ".")])
	if r.gear:
		parts.append(["If it goes well", "Great skill makes finer pieces."])
	if t == null and result.kind != "material":
		parts.append(["For sale", "A shop pays for self-made goods only what the materials are worth."])
	var lost := Crafts.rune_lost(r, t.item) if t else ""
	if lost:
		parts.append(["The old rune", "The piece carries the rune %s. It holds only one: the old one is lost." % lost])
	var does := []
	if look.obstacle == "":
		does.append([("Enchant it" if t else "Make it"), _for_whom.bind(r, t, false)])
	var h := Crafts.hire(r, place.tier, place.get("people", "")) if _forge() else {"price": 0, "obstacle": "craftsmen for hire live in settlements"}
	if h.obstacle == "" and look.lacks:
		h.obstacle = "the materials are yours to bring"
	elif h.obstacle == "" and h.price > Purse.total(party):
		h.obstacle = "it costs %d gold, and the party has %d" % [h.price, Purse.total(party)]
	parts.append(["For hire", "A craftsman here does it for %d gold with your materials. The work is sure, but plain." % h.price if h.obstacle == "" else Words.upper(h.obstacle) + "."])
	if h.obstacle == "":
		does.append(["Hire, %d gold" % h.price, _for_whom.bind(r, t, true)])
	scroll.tell(result.name + (" x%d" % r.count if r.count > 1 else ""), parts, 620, does)


## A new piece to wear or wield needs an owner: ask before.
func _for_whom(r: Crafts.Recipe, t: Crafts.Target, hired: bool) -> void:
	var up := Crafts.members(party)
	if t or not r.gear and not (Rules.item(r.makes).slot and not Rules.item(r.makes).stackable) or up.size() < 2:
		work.emit(r, who, t, hired, null)
		return
	var it := Rules.item(r.makes)
	var entries := [["Whoever it suits best", func() -> void: work.emit(r, who, t, hired, null)]]
	for h: Hero in up:
		var has: Variant = h.equipment.get(it.slot)
		var words := "no room" if Bags.room_for(h, it) < 1 else "cannot use it" if not h.can_use(it) else "has nothing there" if has == null else "has %s" % has.name
		entries.append(["%s, %s" % [h.name, words], func() -> void: work.emit(r, who, t, hired, h)])
	scroll.menu.call_deferred(null, "Who is it for?", entries)


func _apart(t: Crafts.Target) -> void:
	var what := Crafts.salvage_of(t.item)
	var skill: String = Rules.entry("skills", what[0]).name
	scroll.tell(t.item.name, [t.item.about, ["It gives", "about %d x %s. The piece is destroyed." % [what[2], Rules.item(what[1]).name]], [who.name, "%s %d helps to save more." % [skill, who.skill(what[0])]]], 540,
		[["Take it apart", func() -> void: work.emit(null, who, t, false, null)]])
