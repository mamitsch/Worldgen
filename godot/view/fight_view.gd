class_name FightView
extends Control
## The fight seen from the party: the groups of monsters on the ground of the land, the orders and what came of them, the heroes below.
##
## Keys: the letter on a button gives that order, a number picks a power, a group or a friend, Enter lets everybody do what they did last,
## Shift and R makes all run, Backspace takes an order back. By touch: the buttons, the groups and the heroes themselves.

signal decided                      # the fight is over; whoever listens settles it and may ``tell`` more
signal left                         # the player goes on

const KEYS := {KEY_F: "fight", KEY_P: "parry", KEY_S: "spell", KEY_U: "use", KEY_R: "run", KEY_W: "switch", KEY_H: "hide", KEY_B: "berserk", KEY_A: "breathe", KEY_D: "exorcise", KEY_I: "inspect", KEY_C: "swap", KEY_T: "tame", KEY_L: "lay", KEY_O: "command"}
const ALWAYS := ["fight", "parry", "spell", "use", "run", "inspect"]
const TITLES := {"won": "Victory", "lost": "Defeat", "fled": "Escaped"}
const BLOOD := Color8(168, 32, 38)
const PIXELS := {"tiny": 90.0, "small": 112.0, "medium": 136.0, "large": 184.0, "huge": 250.0}      # height of a picture in the front row
const RANKS := [1.0, 0.84, 0.7, 0.6]
const HORIZON := 0.36
const SHAKE := 0.45                 # seconds a wounded figure shows it

var scroll: ScrollView
var battle: Battle = null
var _ground: Texture2D = null
var _list := ""                     # what is picked from a list now: "spell", "use", "switch" or "command"
var _boxes := {}                    # index of a group -> where it stands
var _stood := {}                    # ... -> [the middle of its feet, size of a picture], also when nobody is left
var _hurt := {}                     # actor -> seconds left
var _pressed := -1                  # the group a finger came down on
var _sign := HintView.new()
var _before := {}                   # actor -> hit points when the round began

var _stage := Control.new()
var _title := InkTheme.label("", 24, BLOOD)
var _where := InkTheme.label("", 16, InkTheme.DIM)
var _packs := VBoxContainer.new()
var _tale := RichTextLabel.new()
var _tale_roll := ScrollContainer.new()
var _orders := VBoxContainer.new()
var _orders_roll := ScrollContainer.new()
var _strip := HBoxContainer.new()
var _upper := HBoxContainer.new()    # the stage, and on a low screen the orders beside it
var _over := VBoxContainer.new()     # the stage and what is told below it
var _lower := BoxContainer.new()
var _edge := MarginContainer.new()


func _init() -> void:
	visible = false
	theme = InkTheme.choices()
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var paper := ColorRect.new()
	paper.color = Color.WHITE
	paper.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(paper)
	var all := VBoxContainer.new()
	all.set_anchors_preset(Control.PRESET_FULL_RECT)
	all.add_theme_constant_override("separation", 0)
	add_child(all)
	_upper.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_upper.add_theme_constant_override("separation", 6)
	all.add_child(_upper)
	_over.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_over.add_theme_constant_override("separation", 4)
	_upper.add_child(_over)
	_stage.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_stage.clip_contents = true
	_stage.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_stage.draw.connect(_draw_stage)
	Studio.me().painted.connect(func(_what: String) -> void: _stage.queue_redraw())
	_stage.gui_input.connect(_touched)
	_over.add_child(_stage)
	for l: Array in [[_title, Control.PRESET_TOP_LEFT, 58, 14], [_where, Control.PRESET_TOP_RIGHT, -18, 18]]:
		l[0].set_anchors_and_offsets_preset(l[1])
		l[0].position = Vector2(l[2], l[3])
		l[0].grow_horizontal = Control.GROW_DIRECTION_BEGIN if l[2] < 0 else Control.GROW_DIRECTION_END
		l[0].add_theme_color_override("font_outline_color", Color.WHITE)
		l[0].add_theme_constant_override("outline_size", 8)
		_stage.add_child(l[0])
	_packs.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 12)
	_packs.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_packs.add_theme_constant_override("separation", 3)
	_packs.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.add_child(_packs)
	all.add_child(_edge)
	var low := VBoxContainer.new()
	low.add_theme_constant_override("separation", 6)
	_edge.add_child(low)
	low.add_child(_lower)
	_tale.fit_content = true
	_tale.scroll_active = false
	InkTheme.roll(_tale, _tale_roll)
	_tale.resized.connect(func() -> void: _tale_roll.set_deferred("scroll_vertical", 1000000))      # the last line is the news
	_tale.add_theme_color_override("default_color", InkTheme.TEXT)
	_tale.add_theme_font_size_override("normal_font_size", 15)
	_orders.add_theme_constant_override("separation", 8)
	InkTheme.roll(_orders, _orders_roll)
	_strip.add_theme_constant_override("separation", 6)
	low.add_child(_strip)
	_sign.z_index = 1
	_stage.add_child(_sign)
	_stage.mouse_exited.connect(func() -> void: _sign.show_sign("", Vector2.ZERO, false))


## The screen has another size now: what is told and the orders lie side by side below the stage; on a slim screen below each other; on a low
## one the orders stand beside the stage.
func fold() -> void:
	var beside := Pages.low and size.x > size.y * 1.4
	for part: Control in [_tale_roll, _orders_roll]:
		if part.get_parent():
			part.get_parent().remove_child(part)
	(_over if beside else _lower).add_child(_tale_roll)
	(_upper if beside else _lower).add_child(_orders_roll)
	_lower.vertical = Pages.slim
	_where.visible = not Pages.slim
	_lower.visible = not beside
	_lower.add_theme_constant_override("separation", 6 if Pages.slim else 18)
	_lower.custom_minimum_size.y = 0.0 if beside else size.y * 0.5 if Pages.slim else 250.0
	_tale_roll.size_flags_vertical = Control.SIZE_FILL if beside else Control.SIZE_EXPAND_FILL
	_tale_roll.size_flags_stretch_ratio = 0.45 if Pages.slim else 0.6
	_tale_roll.custom_minimum_size.y = 66.0 if beside else 0.0
	_orders_roll.size_flags_horizontal = Control.SIZE_FILL if beside else Control.SIZE_EXPAND_FILL
	_orders_roll.custom_minimum_size.x = size.x * 0.46 if beside else 0.0
	for side: String in ["left", "right", "top", "bottom"]:
		_edge.add_theme_constant_override("margin_" + side, 5 if beside or Pages.slim else 12)
	if battle:
		_show()


## Opens the screen. ``ground``: the kind of land, "grassland"; ``where``: words for the corner.
func begin(b: Battle, ground: String, night: bool, where: String, intro: String, picture: Texture2D = null) -> void:
	battle = b
	var file := "res://art/grounds/%s%s.jpg" % [ground, "_night" if night else ""]
	_ground = load(file if ResourceLoader.exists(file) else "res://art/grounds/grassland%s.jpg" % ("_night" if night else "")) if picture == null else picture
	_where.text = where
	_tale.clear()
	_hurt.clear()
	_stood.clear()
	_list = ""
	visible = true
	tell([intro] + Battle.told(b.enc.opening))
	_after([])


func close() -> void:
	visible = false
	battle = null


func tell(lines: Array) -> void:
	for line: String in lines:
		_tale.add_text(line + "\n")


# ------------------------------------------------------------- orders ----
## Something was ordered: tells what a round brought, or shows what is asked next.
func _after(lines: Array) -> void:
	_list = ""
	if lines and battle.orders.is_empty() and battle.pending == null:
		for a: Actor in _before:
			if a.hp < _before[a]:
				_hurt[a] = SHAKE
	tell(lines)
	if battle.state() == Battle.ONGOING and battle.current() < 0:
		var more := battle.play()                           # nobody can take an order: the round plays itself
		if more:
			return _after(more)
	if battle.state() != Battle.ONGOING and not battle.settled:
		battle.settled = true
		decided.emit()
	_show()


func _do(call: Callable) -> void:
	_before = {}
	for a: Actor in battle.enc.heroes.actors() + battle.enc.monsters.actors():
		_before[a] = a.hp
	var round_ := battle.enc.round_no
	var studied: Dictionary = battle.enc.studied.duplicate(true)
	var lines: Array = call.call()
	if battle.enc.round_no > round_:
		_tale.push_color(BLOOD)
		_tale.add_text("Round %d\n" % battle.enc.round_no)
		_tale.pop()
	_after(lines)
	if battle.state() == Battle.ONGOING:
		var seen := []
		for i: int in battle.enc.studied:
			for h: Hero in battle.enc.studied[i]:
				if battle.times(i, h) != studied.get(i, {}).get(h, 0) and battle.group(i):
					seen.append([i, h])
		if seen.size() == 1:
			_tell(seen[0][0], seen[0][1])
		elif seen:                                          # what each of them has found out, one below the other
			var parts := []
			for s: Array in seen:
				parts.append(InkTheme.label("%s: %s" % [s[1].name, battle.group(s[0]).name], 20, BLOOD, true))
				parts += battle.tells(s[0], s[1])
			scroll.tell("What %s see" % Words.listing(seen.map(func(s: Array) -> String: return s[1].name)), parts)


func _tell(i: int, h: Hero = battle.eyes()) -> void:
	scroll.tell(battle.group(i).name, battle.tells(i, h))


## What can be done about a group.
func _menu(at: Vector2, i: int) -> void:
	var g := battle.group(i)
	if g.is_empty():
		return
	var entries := []
	if battle.current() >= 0 and battle.pending == null and _list == "":
		var h := battle.party.members[battle.current()]
		if _reaches(i):
			entries.append(["%s fights them" % h.name, _aim.bind("fight", i)])
		if battle.times(i, h) < Knowing.LESSONS:
			entries.append(["%s studies them (a turn)" % h.name, _aim.bind("inspect", i)])
	entries.append(["What %s knows" % battle.eyes().name, _tell.bind(i)])
	scroll.menu(at, g.name, entries)


func _reaches(i: int) -> bool:
	var there := battle.groups()
	return "fight" in battle.verbs() and battle.options().attack_groups.any(func(k: int) -> bool: return there[k].index == i)


## An order for a group that was picked first.
func _aim(verb: String, i: int) -> void:
	_do(func() -> Array:
		var lines := battle.choose(verb)
		return battle.target(i) if battle.pending else lines)


func _order(verb: String) -> void:
	if verb not in battle.verbs():
		return
	var o := battle.options()
	if verb == "spell" or (verb == "use" and (o.items.size() != 1 or o.barred)) or (verb == "switch" and o.equip.size() > 1) or verb == "command":
		_list = verb
		_show()
	else:
		_do(battle.choose.bind(verb, o.items[0].key if verb == "use" else ""))


func _back() -> void:
	if _list:
		_list = ""
	else:
		battle.back()
	_show()


func _pick(n: int) -> void:
	var p := battle.pending
	if p == null:
		return
	match p.ask:
		"power": _do(battle.power.bind(n))
		"ally": _do(battle.step.bind(n - 1 - Party.SIZE) if n > Party.SIZE else battle.ally.bind(n - 1))
		"group":
			var there := battle.groups()
			if n <= there.size():
				_do(battle.target.bind(there[n - 1].index))


func _input(event: InputEvent) -> void:
	if battle == null or scroll.visible or not event is InputEventKey or not event.pressed:
		return
	var key: Key = event.keycode
	if battle.state() != Battle.ONGOING:
		if key in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE] and not event.echo:
			left.emit()
	elif key in [KEY_BACKSPACE, KEY_ESCAPE]:
		_back()
	elif _list:
		if key in [KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_TAB, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END]:
			return                                           # the list has the keys
	elif event.echo:
		pass
	elif battle.pending:
		if key >= KEY_1 and key <= KEY_9:
			_pick(key - KEY_1 + 1)
	elif key in [KEY_ENTER, KEY_KP_ENTER]:
		_do(battle.repeat)
	elif key == KEY_R and event.shift_pressed:
		_do(battle.run_all)
	elif KEYS.has(key):
		_order(KEYS[key])
	get_viewport().set_input_as_handled()


## The group under a place on the stage, the nearest first; -1 for none.
func _group_at(at: Vector2) -> int:
	for g: Dictionary in battle.groups():
		if _boxes.has(g.index) and _boxes[g.index].has_point(at):
			return g.index
	return -1


## What a tap on a group does now.
func _deed(i: int) -> String:
	if i < 0 or battle.state() != Battle.ONGOING:
		return ""
	if battle.pending:
		return "" if battle.pending.ask != "group" else "no" if i not in battle.pending.groups else "inspect" if battle.pending.verb == "inspect" else "attack"
	return "" if _list or battle.current() < 0 else "attack" if _reaches(i) else "look"


func _touched(event: InputEvent) -> void:
	if battle == null or battle.state() != Battle.ONGOING:
		return
	if event is InputEventMouseMotion:
		var by_touch: bool = event.device == InputEvent.DEVICE_ID_EMULATION
		_sign.show_sign(_deed(_group_at(event.position)) if not by_touch or _pressed >= 0 else "", event.position, by_touch)
		if _pressed >= 0 and scroll.moved(event.global_position):
			_pressed = -1
	elif event is InputEventMouseButton:
		var i := _group_at(event.position)
		if event.button_index == MOUSE_BUTTON_RIGHT and event.pressed and i >= 0:
			_menu(event.global_position, i)
		elif event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
			_pressed = i
			if i >= 0:
				_sign.show_sign(_deed(i), event.position, event.device == InputEvent.DEVICE_ID_EMULATION)
				scroll.hold(event.global_position, func(at: Vector2) -> void:
					if _pressed == i and battle:
						_pressed = -1
						_sign.show_sign("", at, false)
						_menu(at, i))
		elif event.button_index == MOUSE_BUTTON_LEFT:
			scroll.let_go()
			var deed := _deed(i)
			var was := _pressed
			_pressed = -1
			_sign.show_sign("", event.position, false)
			if i < 0 or was != i:
				return
			if battle.pending and deed in ["attack", "inspect"]:
				_do(battle.target.bind(i))
			elif deed == "attack":
				_aim("fight", i)
			elif deed == "look":
				_tell(i)


# ------------------------------------------------------------ showing ----
func _show() -> void:
	var state := battle.state()
	_title.text = TITLES[state] if TITLES.has(state) else "Round %d" % (battle.enc.round_no + 1)
	_show_groups()
	_show_heroes()
	InkTheme.clear(_orders)
	_orders_roll.scroll_vertical = 0
	if state != Battle.ONGOING:
		_show_end(state)
	elif battle.current() >= 0:
		var h := battle.party.members[battle.current()]
		var p := battle.pending
		var said: String = {"spell": "which spell?", "use": "use what?", "switch": "which weapon?", "command": "who does what?"}.get(_list, "what now?")
		if p:
			said = "%s: %s" % [p.label, {"power": "how much power?", "group": "which one?" if p.verb == "tame" else "at which group?", "ally": "where to?" if p.verb == "swap" else "for whom?"}[p.ask]]
		_orders.add_child(InkTheme.label("%s, %s" % [h.name, said], 18 if Pages.slim or Pages.low else 20, InkTheme.TEXT, true))
		if _list:
			_show_list(h)
		elif p:
			_show_pending(p)
		else:
			_show_verbs(h)
	_stage.queue_redraw()


func _flow() -> HFlowContainer:
	var f := InkTheme.flow(6 if Pages.slim or Pages.low else 8)
	_orders.add_child(f)
	return f


func _wide(text: String, does: Callable, into: Control) -> Button:
	var b := InkTheme.button(text, does)
	b.custom_minimum_size = Vector2(80, 44) if Pages.slim or Pages.low else Vector2(112, 50)
	into.add_child(b)
	return b


func _show_verbs(h: Hero) -> void:
	var can := battle.verbs()
	var flow := _flow()
	for v: String in Battle.VERBS:
		if v in can or v in ALWAYS:
			var called := "Change places" if v == "swap" else "Formation" if v == "lay" else "Command a bond" if v == "command" else v.capitalize()
			var words: String = called if Pages.slim or Pages.low else "%s  (%s)" % [called, OS.get_keycode_string(KEYS.find_key(v))]
			_wide(words + ("  %d %%" % battle.run_chance() if v == "run" else "  %d %%" % battle.tame_chance() if v == "tame" else ""), _order.bind(v), flow).disabled = v not in can
	_wide("Back", _back, flow).disabled = battle.orders.is_empty()
	_wide(("All as before" if battle.habits else "All fight") + ("" if Pages.slim or Pages.low else "  (Enter)"), func() -> void: _do(battle.repeat), flow)
	_wide("All run", func() -> void: _do(battle.run_all), flow)
	var ways := h.attack_profiles().map(func(p: Dictionary) -> String: return "%s, %s damage" % [p.name, Rules.dice_text(p.dice)])
	var shots := h.shots_left()
	_orders.add_child(InkTheme.label("Attack: %s%s." % ["; ".join(ways), ", %d shots left" % shots if shots >= 0 else ""], 14, InkTheme.DIM, true))
	var qi := h.attack_profiles().map(func(p: Dictionary) -> String: return Qi.words(h, p)).filter(func(t: String) -> bool: return t != "")
	if qi:
		_orders.add_child(InkTheme.label(qi[0], 14, InkTheme.DIM, true))
	_orders.add_child(InkTheme.label(battle.run_note(), 14, InkTheme.DIM, true))
	if battle.tame_hint() and "tame" not in can:
		_orders.add_child(InkTheme.label(battle.tame_hint(), 14, InkTheme.DIM, true))


func _show_pending(p: Battle.Pending) -> void:
	var flow := _flow()
	match p.ask:
		"power":
			for n in range(1, p.max_power + 1):
				_wide("%d  (%d %s)" % [n, n * p.spell.cost, p.spell.realm], _pick.bind(n), flow)
		"group":
			var there := battle.groups()
			for k in range(there.size()):
				if there[k].index in p.groups:
					_wide("%d  %s%s" % [k + 1, there[k].name, "  %d %%" % battle.tame_chance(there[k].index) if p.verb == "tame" else ""], _pick.bind(k + 1), flow)
		"ally":
			for k in range(battle.party.members.size()):
				if (p.allies.is_empty() and p.verb != "swap") or battle.party.members[k] in p.allies:
					_wide("%d  %s%s" % [k + 1, battle.party.members[k].name, ", " + Ranks.NAMES[battle.rank(battle.party.members[k])] if p.verb == "swap" else ""], _pick.bind(k + 1), flow)
			for r: int in p.free:
				_wide("%d  %s, a free place" % [r + 1 + Party.SIZE, Ranks.NAMES[r].capitalize()], _pick.bind(r + 1 + Party.SIZE), flow)
	_wide("Back", _back, flow)


func _show_list(h: Hero) -> void:
	var o := battle.options()
	var rows := []
	match _list:
		"spell":
			for s: Array in Records.ordered(o.spells, func(s: Array) -> Array: return [int(not Magic.hostile(s[0])), -s[0].level, s[0].name]):
				rows.append([s[0].key, s[0].name, s[0].about + _range(s[0]), "%s %d of %d" % [s[0].realm, s[0].cost, h.sp[s[0].realm][0]]])
			for s: Array in Records.ordered(o.far, func(s: Array) -> Array: return [-s[0].level, s[0].name]):
				rows.append(["", s[0].name, "%s stands too far back. %s" % [h.name, Ranks.about(s[0])], "out of reach"])
		"use":
			for it: Dictionary in o.items:
				rows.append([it.key, it.name, it.about, "%d left" % h.count(it.key)])
			for it: Dictionary in o.barred:
				rows.append(["", it.name, it.about, "beyond %s" % h.name])
		"switch":
			for it: Dictionary in o.equip:
				rows.append([it.key, it.name, it.about, ""])
		"command":
			for i in range(o.command.size()):
				var c: Array = o.command[i]
				rows.append([str(i), "%s: %s" % [c[0].name, Bonds.called(c[1]).to_lower()], c[2], "now: " + Bonds.called(c[0].task).to_lower()])
	_wide("Back", _back, _orders).size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 4)
	_orders.add_child(box)
	var verb := _list
	for r: Array in rows:
		var b := InkTheme.button("", func() -> void: _do(battle.choose.bind(verb, r[0])), true)
		b.disabled = r[0] == ""
		var line := InkTheme.line(r[1], r[2], r[3], 190)
		line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 8)
		b.add_child(line)
		InkTheme.fit(b, line)
		box.add_child(b)
	box.get_child(0).grab_focus.call_deferred()
	Pages.to_top(_orders_roll)


func _show_end(state: String) -> void:
	_orders.add_child(InkTheme.label({"won": "The fight is won.", "lost": "The party has fallen. Its story ends here.", "fled": "The party got away."}[state], 20, InkTheme.TEXT, true))
	_wide("Go on  (Enter)", left.emit, _orders)
	_orders.add_child(InkTheme.label("\n".join(battle.spoils()), 16, InkTheme.TEXT, true))


func _show_groups() -> void:
	InkTheme.clear(_packs)
	var stands := battle.enc.barrier
	var there := battle.groups()
	for k in range(there.size()):
		var g: Dictionary = there[k]
		var weak := ""
		var known := battle.facts(g.index)
		for a: Dictionary in Rules.table("aspects"):
			if a.key == g.aspect and known.has("magic"):
				for r: String in a.resist:
					weak = ", weak to " + r if a.resist[r] < 0 else weak
		var l := InkTheme.label("%d  %s, %s%s" % [k + 1, g.name, Lore.level_words(g.level, known, battle.party.level(), Lore.beyond(Dungeon.species(g.species), g.members[0].template)), weak], 14 if Pages.slim or Pages.low else 17)
		l.add_theme_color_override("font_outline_color", Color.WHITE)
		l.add_theme_constant_override("outline_size", 8)
		_packs.add_child(l)
	if stands:
		var l := InkTheme.label("Barrier around the party: %d of %d left" % [stands.left, stands.most], 14 if Pages.slim or Pages.low else 17, Color8(140, 98, 20))
		l.add_theme_color_override("font_outline_color", Color.WHITE)
		l.add_theme_constant_override("outline_size", 8)
		_packs.add_child(l)


func _show_heroes() -> void:
	InkTheme.clear(_strip)
	var now := battle.current()
	var small := Pages.slim or Pages.low
	var before := 0
	for i: int in battle.standing():                         # as they stand, with a gap between the ranks
		var h := battle.party.members[i]
		var rank := battle.rank(h)
		if rank != before and rank < Ranks.NAMES.size():
			var gap := Control.new()
			gap.custom_minimum_size.x = 2 if small else 14
			gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
			_strip.add_child(gap)
			before = rank
		var cell := InkTheme.button("", _tapped.bind(i))
		cell.custom_minimum_size = Vector2(0, 62 if small else 86)
		cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		cell.size_flags_stretch_ratio = 1.0
		if i == now:
			var rim := InkTheme.box(Color8(250, 246, 234), 8)
			rim.border_color = InkTheme.GOLD
			rim.set_border_width_all(4)
			cell.add_theme_stylebox_override("normal", rim)
			cell.add_theme_stylebox_override("hover", rim)
		var line := HBoxContainer.new()
		line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 6)
		line.mouse_filter = Control.MOUSE_FILTER_IGNORE
		line.add_theme_constant_override("separation", 6)
		var figure := InkTheme.picture(h.look(), 64)
		figure.modulate.a = 1.0 if h.alive() else 0.3
		figure.visible = not small
		line.add_child(figure)
		var words := VBoxContainer.new()
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		words.alignment = BoxContainer.ALIGNMENT_CENTER
		words.add_theme_constant_override("separation", 1 if small else 3)
		words.mouse_filter = Control.MOUSE_FILTER_IGNORE
		line.add_child(words)
		for t: Array in [[h.name, 13 if small else 15, InkTheme.TEXT], [_note(h, i), 12, BLOOD if _ailing(h) and not battle.orders.has(i) else InkTheme.DIM]]:
			var l := InkTheme.label(t[0], t[1], t[2])
			l.clip_text = true
			l.add_theme_constant_override("line_spacing", 0)
			l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			words.add_child(l)
		words.add_child(InkTheme.bar(h.hp / float(h.max_hp), InkTheme.RED, 7))
		words.add_child(InkTheme.bar(h.stamina / float(maxi(1, h.max_stamina)), Color8(110, 140, 96), 5))
		for c: Beast in Companion.awake(h):                     # what stands at its side
			words.add_child(InkTheme.bar(c.hp / float(c.max_hp), InkTheme.GOLD, 4))
		cell.add_child(line)
		_strip.add_child(cell)


static func _ailing(h: Hero) -> Array:
	return h.conditions.keys().filter(func(c: String) -> bool: return c in Rules.AILMENTS or c == "dead")


## Under the name of a hero: its order, what ails it, or how much life it has.
func _note(h: Hero, i: int) -> String:
	if not h.alive():
		return "dead"
	if battle.orders.has(i):
		return battle.orders[i][0]
	var ails := _ailing(h)
	if _wide_strip():
		return "%s, %d of %d%s" % [Ranks.NAMES[battle.rank(h)], h.hp, h.max_hp, ", " + ", ".join(ails) if ails else ""]
	return "%d of %d%s" % [h.hp, h.max_hp, ", " + ", ".join(ails) if ails else ""]


func _wide_strip() -> bool:
	return not (Pages.slim or Pages.low)


## The range of a spell, behind what it does.
func _range(s: Dictionary) -> String:
	var text := Ranks.about(s)
	return ". " + text if text else ""


func _tapped(i: int) -> void:
	if battle.pending and battle.pending.ask == "ally":
		_do(battle.ally.bind(i))


# -------------------------------------------------------------- stage ----
func _process(delta: float) -> void:
	if battle == null or _hurt.is_empty():
		return
	for a: Actor in _hurt.keys():
		_hurt[a] -= delta
		if _hurt[a] <= 0:
			_hurt.erase(a)
	_stage.queue_redraw()


func _draw_stage() -> void:
	if battle == null:
		return
	var size_ := _stage.size
	var much := maxf(size_.x / _ground.get_width(), size_.y / _ground.get_height())
	var whole := Vector2(_ground.get_size()) * much
	_stage.draw_texture_rect(_ground, Rect2(Vector2((size_.x - whole.x) / 2, 0), whole), false)
	var horizon := whole.y * HORIZON
	var there := battle.groups()
	var floor_ := size_.y - 34.0
	_boxes.clear()
	for i: int in _stood:
		var n: float = _stood[i][1]
		for k in range(battle.enc.monsters.groups[i].filter(func(m: Actor) -> bool: return not m.alive()).size()):
			_blot(_stood[i][0] + Vector2((k * 0.8 - 0.4) * n * 0.7 * (1 if k % 2 else -1), k % 3 * 5), n * 0.16, i * 17 + k, 0.55)
	var wall := battle.enc.barrier
	for rank in range(there.size() - 1, -1, -1):            # the back rows first, the front one last and largest
		var g: Dictionary = there[rank]
		var deep := rank / maxf(1, there.size() - 1)
		var base := lerpf(floor_, horizon + size_.y * 0.10, deep * (0.9 if there.size() > 2 else 0.7))
		var side := 0.0 if there.size() == 1 else size_.x * (0.12 if rank % 2 == 0 else -0.13)
		_draw_pack(g, rank, base, side)
	if wall:                                                # a wall between the party and them, fainter as it is used up
		var strong: float = 0.25 + 0.6 * wall.left / float(wall.most)
		for k in range(3):
			_stage.draw_arc(Vector2(size_.x / 2, size_.y - 22 + size_.x * 1.6), size_.x * 1.6 - 8 * k, PI * 1.3, PI * 1.7, 64, Color(InkTheme.GOLD, strong / (k + 1)), 5 - k, true)


func _draw_pack(g: Dictionary, rank: int, base: float, side: float) -> void:
	var wide := _stage.size.x
	var count: int = g.members.size()
	var n: float = minf(PIXELS[g.members[0].template.size] * RANKS[mini(rank, 3)] * _stage.size.y / 430.0, (wide - 16) * 1.25 / count)
	var step := minf(n * 0.98, (wide - 16 - n) / maxf(1, count - 1))
	var from := clampf(wide / 2 + side - (n + step * (count - 1)) / 2, 8, wide - 8 - n - step * (count - 1)) + n / 2
	var box := Rect2(from - n / 2, base - n, n + step * (count - 1), n + 14)
	_boxes[g.index] = box
	_stood[g.index] = [Vector2(clampf(wide / 2 + side, n, wide - n), base), n]
	if battle.pending and battle.pending.ask == "group" and g.index in battle.pending.groups:
		_stage.draw_set_transform(Vector2(box.get_center().x, base), 0, Vector2(1, minf(0.3, n * 0.36 / box.size.x)))
		_stage.draw_circle(Vector2.ZERO, box.size.x * 0.52, Color(InkTheme.GOLD, 0.55), false, 5, true)
		_stage.draw_set_transform(Vector2.ZERO)
	var bird: bool = g.flying and (("animal" not in g.kinds and "giant" not in g.kinds) or "bat" in g.species)
	var dots := Studio.pixels(_stage, n)
	for k in range(count):
		var m: Monster = g.members[k]
		var at := Vector2(from + k * step, base)
		if _hurt.has(m):
			at.x += sin(_hurt[m] * 60) * 7 * _hurt[m] / SHAKE
		if bird:
			_stage.draw_set_transform(at, 0, Vector2(1, 0.22))
			_stage.draw_circle(Vector2.ZERO, n * 0.3, Color(InkMesh.SUMI, 0.2), true, -1, true)
			_stage.draw_set_transform(Vector2.ZERO)
		var tint := BeastView.DIRE if m.template.has("art") else BeastView.tint(g.aspect)
		if m.has("hidden"):
			tint.a = 0.4
		Signs.draw(_stage, g.species, g.aspect, Rect2(at.x - n / 2, base - n + (-n / 14 if bird else n / 8), n, n), tint, BeastView.place(g.species), dots)
		var wound := 1 - m.hp / float(m.max_hp)
		if wound > 0.02:
			_blot(at + Vector2(n * 0.05, -n * 0.38), n * 0.1 * sqrt(wound), k * 31 + g.index, 0.75)
		var bar := Rect2(at.x - n / 4, base + 9, n / 2, 6)
		_stage.draw_rect(bar, Color.WHITE)
		_stage.draw_rect(Rect2(bar.position, Vector2(maxf(1, bar.size.x * (1 - wound)), bar.size.y)), BLOOD)
		_stage.draw_rect(bar.grow(1), InkMesh.SUMI, false, 1.5)


## A splash of blood: one drop and some smaller ones around it.
func _blot(at: Vector2, r: float, key: int, thick: float) -> void:
	_stage.draw_circle(at, r, Color(BLOOD, thick), true, -1, true)
	for j in range(5):
		var a := key * 1.7 + j * 1.31
		_stage.draw_circle(at + Vector2(cos(a), sin(a) * 0.6) * r * (1.2 + 0.35 * (j * 7 + key) / 5.0 - 0.35 * floorf((j * 7 + key) / 5.0)), r * (0.4 - 0.05 * j), Color(BLOOD, thick), true, -1, true)
