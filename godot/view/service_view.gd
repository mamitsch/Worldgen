class_name ServiceView
extends Control
## An inn, the shops, the temple and the masters of a place, one page each.
##
## Keys: Tab goes to the next door, left and right to the next hero, up and down along the page, Enter buys, sells or pays, S turns from
## buying to selling, Escape or T goes out again. On a touch screen everything has a button; hold a thing, or click it with the right
## button, to look at it closely.

signal opened
var names: RenownView = null            # the pages of reputation
signal changed                       # gold, gear or life of the party
signal told(line: String)
signal night(room: Dictionary, until_morning: bool)      # a room is paid for
signal served                         # the party has used an inn, a shop, a temple or a master
signal defend                         # it climbs the walls of a stronghold
signal left_over(items: Array)         # a reward nobody had room for
signal bench                          # the party goes to the workshops
signal sheet(hero: int)              # the party wants to look at its gear

const COMMON := ["inn", "temple", "board", "people", "guards", "keep", "maps"]      # no single hero deals here, nor in the halls of factions
const GROUPS := [["Supplies and light", ["supply", "light"]], ["Pouches", ["bag"]], ["Weapons", ["weapon"]], ["Ammunition", ["ammo"]], ["Armour", ["armor", "shield"]], ["Jewellery", ["accessory"]],
	["Pills, talismans and tools", ["potion", "bomb", "scroll", "wand", "instrument", "tool", "rod", "treasure"]], ["Trophies and materials", ["trophy", "material"]]]

var scroll: ScrollView
var town: Towns.Town = null
var towns: Towns
var party: Party
var quests: QuestBook = null
var reputation: Reputation = null
var charts: Charts = null           # the maps for sale
var _shelf: Array[Charts.Chart] = []
var standing_at := Vector2.ZERO      # where the party is on the map, in tiles
var service := "inn"                 # one of ``doors()``
var at := 0                          # the hero who trades
var selling := false
var until_morning := true
var now := Callable()                # the minute it is

var _choices: Array[Button] = []
var _left := VBoxContainer.new()
var _side: ScrollContainer
var _sheet := PanelContainer.new()
var _aside := false                  # on a slim screen: the page about the house and the party is open
var _tabs := HFlowContainer.new()
var _roll := ScrollContainer.new()
var _rows := VBoxContainer.new()
var _note := InkTheme.label("", 16, InkTheme.TEXT, true)
var _wear := InkTheme.button("", _put_on)
var _bought := {}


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
	var foot := HBoxContainer.new()
	foot.add_theme_constant_override("separation", 12)
	all.add_child(foot)
	foot.add_child(_note)
	foot.add_child(_wear)


## The screen has another size now.
func fold() -> void:
	InkTheme.spread(_sheet)
	_side.custom_minimum_size.x = 0.0 if Pages.slim else 285.0
	_side.size_flags_horizontal = Control.SIZE_EXPAND_FILL if Pages.slim else Control.SIZE_FILL
	_aside = _aside and Pages.slim
	if visible:
		show_page()


func is_open() -> bool:
	return visible


func open(in_: Towns.Town, books: Towns, who: Party, which: String) -> void:
	town = in_
	towns = books
	party = who
	service = which
	selling = false
	at = _able(at, 0)
	_aside = false
	visible = true
	opened.emit()
	_say("")
	show_page()


func close() -> void:
	visible = false


## The next hero in a direction who can trade: alive, and with hands.
func _able(from: int, step: int) -> int:
	var n := party.members.size()
	for k in range(n):
		var i := posmod(from + (k + 1) * step if step else from + k, n)
		if party.members[i].alive() and not party.members[i] is Beast:
			return i
	return from


func _hero() -> Hero:
	return party.members[at]


func say(text: String) -> void:
	_say(text)


## One more line under what was said last.
func say_more(text: String) -> void:
	_note.text += ("\n" if _note.text else "") + text


func _say(text: String, bought: Dictionary = {}) -> void:
	_note.text = text
	_bought = bought
	_wear.visible = not bought.is_empty()
	if bought:
		_wear.text = "Put it on"


## What there is in this place: its services, and where work is to be had. Who is not served any more still finds work.
func doors() -> Array:
	var all := town.services().filter(func(s: String) -> bool: return refusal(s) == "")
	if keeps() and keeps().has(town.site):
		if keeps().refusal(town.site):
			return ["keep", "guards"]                          # it gives no work either
		all.push_front("keep")
	if quests and QuestBook.has_board(town.site):
		all.insert(mini(all.find("inn") + 1, all.size()), "board")
		if quests.people(town.site, party) or quests.due(town.site, party).any(func(q: QuestBook.Quest) -> bool: return q.person != ""):
			all.insert(all.find("board") + 1, "people")
	if charts and Towns.tier_of(town.site) > 0 and refusal("maps") == "":
		all.append("maps")
	if reputation:
		all += reputation.halls(town.site).map(func(k: String) -> String: return "hall:" + k)
		if Guards.full(town.site):
			all.append("guards")
	return all


func keeps() -> Keeps:
	return reputation.guards.keeps if reputation else null


## Why a house is closed to the party, or "".
func refusal(which: String) -> String:
	return reputation.refusal(town.site, town.shop(which)) if reputation else "closed" if Towns.standing(town.site, party) <= Towns.CLOSED else ""


## No single hero deals here.
func _is_common() -> bool:
	return service in COMMON or service.begins_with("hall:")


func _go(which: String) -> void:
	service = which
	_aside = false
	selling = false
	_say("")
	show_page()


func _next(step: int) -> void:
	at = _able(at, step)
	_say("")
	show_page()


func _turn() -> void:
	if town.shop(service):
		selling = not selling
		_say("")
		show_page()


func _input(event: InputEvent) -> void:
	if not visible or scroll.visible or not event is InputEventKey or not event.pressed:
		return
	match event.keycode:
		KEY_LEFT: _next(-1)
		KEY_RIGHT: _next(1)
		KEY_TAB:
			var all := doors()
			_go(all[posmod(all.find(service) + (-1 if event.shift_pressed else 1), all.size())])
		KEY_S: _turn()
		KEY_C: _gear()
		KEY_J: _work_there()
		KEY_ESCAPE, KEY_T: close()
		KEY_UP, KEY_DOWN when _choices.is_empty():
			_roll.scroll_vertical += 60 if event.keycode == KEY_DOWN else -60
		KEY_UP, KEY_DOWN, KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END:
			return
		_:
			var i: int = event.keycode - KEY_1
			if i >= 0 and i < party.members.size() and _able(i, 0) == i:
				_next(0) if i == at else _pick(i)
	get_viewport().set_input_as_handled()


func _pick(i: int) -> void:
	at = i
	_aside = false
	_say("")
	show_page()


func _work_there() -> void:
	close()
	bench.emit()


func _gear() -> void:
	close()
	sheet.emit(at)


# -------------------------------------------------------------- page ----
func _focus_first() -> void:
	if _choices and _choices[0].is_inside_tree() and not _choices[0].is_queued_for_deletion():      # the page may have been drawn anew by now
		_choices[0].grab_focus()


func show_page() -> void:
	town = towns.at(town.site, party, now.call())              # its prices follow what the party has done
	InkTheme.clear(_tabs)
	InkTheme.clear(_left)
	InkTheme.clear(_rows)
	_choices.clear()
	if Pages.slim:
		var b := InkTheme.button("Party" if _is_common() else _hero().name, func() -> void:
			_aside = not _aside
			show_page())
		b.toggle_mode = true
		b.set_pressed_no_signal(_aside)
		_tabs.add_child(b)
	_side.visible = _aside or not Pages.slim
	_roll.visible = not _side.visible or not Pages.slim
	if Pages.slim or Pages.low:                              # one button for all houses
		var one := InkTheme.button(_door(service) + "  ...", func() -> void:
			scroll.menu(null, town.site.name, doors().map(func(s: String) -> Array: return [_door(s), _go.bind(s)]) + [["Workshop", _work_there]]))
		one.toggle_mode = true
		one.button_pressed = not _aside
		if Pages.slim and one.get_theme_font("font").get_string_size(one.text, HORIZONTAL_ALIGNMENT_LEFT, -1, one.get_theme_font_size("font_size")).x > 220:
			one.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS      # the names of some sects are too long for a phone
			one.text = _door(service)
			one.custom_minimum_size.x = 240
		_tabs.add_child(one)
	for s: String in doors() if not (Pages.slim or Pages.low) else []:
		var b := InkTheme.button(_door(s), _go.bind(s))
		b.toggle_mode = true
		b.set_pressed_no_signal(s == service and not _aside)
		_tabs.add_child(b)
	if not (Pages.slim or Pages.low):
		_tabs.add_child(InkTheme.button("Workshop", _work_there))
	_show_left()
	match service:
		"inn": _show_inn()
		"temple": _show_temple()
		"school": _show_masters()
		"board", "people": _show_work()
		"guards": _show_guards()
		"keep": _show_keep()
		"maps": _show_maps()
		var hall when hall.begins_with("hall:"): _show_hall(hall.trim_prefix("hall:"))
		_: _show_shop(town.shop(service))
	if _choices:
		_focus_first.call_deferred()
	Pages.to_top(_roll)


## What stands over the door of a house.
func _door(s: String) -> String:
	if s.begins_with("hall:"):
		return Reputation.about(s.trim_prefix("hall:")).name
	var shop := town.shop(s)
	return {"guards": "Garrison" if keeps() and keeps().has(town.site) else "Town guard", "keep": "The walls", "inn": "Inn", "temple": "Temple", "school": "Masters", "board": "Mission hall", "people": "People", "maps": "Maps"}.get(s, "") if shop == null else "Corner market" if shop.quarter else shop.about().name


## The page once more after a deed, with the keys where they were.
func _again() -> void:
	var held := _choices.find(get_viewport().gui_get_focus_owner())
	var down := _roll.scroll_vertical
	show_page()
	if held >= 0 and _choices:
		_choices[mini(held, _choices.size() - 1)].grab_focus.call_deferred()
	for _k in range(4):
		await get_tree().process_frame
	_roll.scroll_vertical = down


func _pair(what: String, value: String) -> void:
	var line := HBoxContainer.new()
	var word := InkTheme.label(what, 16, InkTheme.DIM)
	word.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.add_child(word)
	line.add_child(InkTheme.label(value, 16))
	_left.add_child(line)


func _speakers() -> void:
	names.rep = reputation
	names.here = town.site
	names.choose(func() -> void:
		service = service if service in doors() else doors()[0]
		changed.emit()
		_again())


func _show_left() -> void:
	_left.add_child(InkTheme.label(_door(service) if _is_common() and service not in ["inn", "temple", "people"] else "People in need" if service == "people" else Words.upper(town.name_of(service)), 23, InkTheme.TEXT, true))
	var shop := town.shop(service)
	var keeper: String = shop.keeper if shop else town.inn_keeper if service == "inn" else town.priest if service == "temple" else ""
	_left.add_child(InkTheme.label("%s%s" % [town.site.name, ", " + {"inn": "kept by %s", "temple": "led by %s"}.get(service, "%s behind the counter") % keeper if keeper else ""], 15, InkTheme.DIM, true))
	_pair("Gold of the party", str(Purse.total(party)))
	_pair("Supplies", Camp.supplies_text(party).get_slice(",", 0))
	if shop:
		_pair("Gold of the shop", str(shop.gold))
	var s := _standing(shop)
	if reputation is Renown:
		_pair("%s is" % reputation.speaker().name, "%s (%+d)" % [Towns.standing_word(s), s] if s else "neutral")
		_left.add_child(InkTheme.button("Somebody else speaks", _speakers))
	else:
		_pair("The party is", "%s (%+d)" % [Towns.standing_word(s), s] if s else "neutral")
	if not _is_common():
		_left.add_child(InkTheme.label("Who %s?" % ("learns" if service == "school" else "sells" if selling else "buys"), 19))
		for i in range(party.members.size()):
			var h := party.members[i]
			if h is Beast:
				continue
			var b := InkTheme.button("", _pick.bind(i))
			b.toggle_mode = true
			b.disabled = not h.alive()
			b.set_pressed_no_signal(i == at)
			b.custom_minimum_size.y = 49
			var row := HBoxContainer.new()
			row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 5)
			row.mouse_filter = Control.MOUSE_FILTER_IGNORE
			row.add_theme_constant_override("separation", 8)
			row.add_child(InkTheme.picture(h.look(), 44))
			var colour := Color.WHITE if i == at else InkTheme.TEXT if h.alive() else InkTheme.DIM
			var words := InkTheme.label("%s, %s" % [h.name, h.cls().name], 15, colour)
			words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			words.clip_text = true
			row.add_child(words)
			row.add_child(InkTheme.label(str(h.gold), 15, colour))
			b.add_child(row)
			_left.add_child(b)
		var space := Bags.space(_hero())
		_pair("Pack", "%d of %d slots" % [space.used, space.slots])
		_pair("Load", "%.0f of %.0f" % [_hero().load_felt(), _hero().carrying_capacity()])
	else:
		_left.add_child(InkTheme.label("The party", 19))
		for h: Hero in party.members:
			_pair(h.name, "%d of %d" % [h.hp, h.max_hp] if h.alive() else "dead")
			_left.add_child(InkTheme.bar(h.hp / float(h.max_hp), InkTheme.RED, 6))
	_left.add_child(InkTheme.button("Heroes and their gear", _gear))


## What whoever serves here thinks of the party.
func _standing(shop: Shop) -> int:
	if reputation == null:
		return Towns.standing(town.site, party)
	return roundi(reputation.faction(service.trim_prefix("hall:")) if service.begins_with("hall:") else reputation.with_service(town.site, shop))


func _head(text: String) -> void:
	_rows.add_child(InkTheme.label(text, 19))


func _tell(text: String) -> void:
	_rows.add_child(InkTheme.label(text, 16, InkTheme.DIM, true))


func _choice(called: String, about: String, end: String, does: Callable, can: bool = true, into: Control = null) -> Button:
	var b := InkTheme.choice(called, about, end, does, can)
	(into if into else _rows).add_child(b)
	_choices.append(b)
	return b


## Something came of it, or not.
func _done(r: Dictionary, bought: Dictionary = {}) -> void:
	_say(r.text, bought)
	if r.ok:
		told.emit(r.text)
		if not _is_common() or service in ["temple", "maps"]:
			served.emit()
		changed.emit()
	_again()


# --------------------------------------------------------------- inn ----
func _show_inn() -> void:
	var hours := Towns.night(now.call(), until_morning)
	var wakes: int = (now.call() / 60 + hours[0] + hours[1]) % 24
	_head("Rooms for the night")
	_tell("Nobody disturbs the guests of an inn, and supper is part of it.")
	for room: Dictionary in towns.rooms(town):
		var cost := towns.room_price(town, room, party)
		_choice(room.name, room.description, "%d gold" % cost if cost else "free", func() -> void:
			var r := towns.take_room(town, room, party)
			if not r.ok:
				return _done(r)
			told.emit(r.text)
			served.emit()                                   # before the night, in which a rider may come
			night.emit(room, until_morning)
			for line: String in r.cured:
				told.emit(line), cost <= Purse.total(party))
	_head("When to rise")
	for way: bool in [true, false]:
		var h := Towns.night(now.call(), way)
		if way or h != Towns.night(now.call(), true):
			var b := _choice("In the morning" if way else "As soon as rested", ("%d hours by the fire, then " % h[0] if h[0] else "") + "%d hours of sleep, up at about %d o'clock." % [h[1], (now.call() / 60 + h[0] + h[1]) % 24],
				"chosen" if way == until_morning else "choose", func() -> void:
					until_morning = way
					_again())
			b.focus_mode = Control.FOCUS_ALL
	if wakes >= 20 or wakes < 5:
		_tell("It will still be dark then.")
	_show_companions()


## Who stays at the inn, and who comes along again.
func _show_companions() -> void:
	_head("Companions")
	_tell("Who stays here keeps all they carry, learns nothing meanwhile, and is found again at any inn.")
	var full := party.members.size() >= Party.SIZE
	for h: Hero in party.waiting:
		_choice("Fetch %s" % h.name, "%s, level %d.%s" % [h.cls().name, h.level, " The party is full." if full else ""], "fetch", _companion.bind(party.fetch.bind(h), "%s comes along again." % h.name), not full)
	for h: Hero in party.members:
		if h is Beast:
			_choice("Let %s rest" % h.name, "In the beast pouch, which holds %d." % Party.POUCH, "rest", _companion.bind(party.rest.bind(h), "%s rests in the beast pouch." % h.name), party.pouch.size() < Party.POUCH)
		else:
			_choice("Leave %s here" % h.name, "%s, level %d." % [h.cls().name, h.level], "stay", _companion.bind(func() -> bool:
				party.leave(h)
				return true, "%s stays behind and will be found at any inn." % h.name), party.can_leave(h))


func _companion(does: Callable, words: String) -> void:
	var r := {"ok": does.call(), "text": words}
	at = _able(clampi(at, 0, party.members.size() - 1), 0)
	if r.ok:
		_done(r)


# -------------------------------------------------------------- work ----
## The board, or the people who need help: first what is to be collected, then the notices.
func _show_work() -> void:
	var site := town.site
	var people := service == "people"
	var hall := service.trim_prefix("hall:") if service.begins_with("hall:") else ""
	var due := quests.due(site, party).filter(func(q: QuestBook.Quest) -> bool: return q.desk() == service)
	if due:
		_head("A reward is waiting")
	for q: QuestBook.Quest in due:
		_choice(q.title, QuestBook.reward(q, party), "collect", _collect.bind(q))
	_head("Who needs help" if people else "Work" if hall else "Notices")
	var rows := quests.people(site, party) if people else quests.work(site, hall, party) if hall else quests.board(site, party)
	if rows.is_empty():
		_tell("Nobody needs help just now." if people else "Nothing hangs here any more.")
	for q: QuestBook.Quest in rows:
		_choice(q.title, "%s\n%s" % ["%s: %s" % [q.person, q.text] if people else q.text, "%sReward: %s." % ["Distance: %s. " % quests.way_there(q, party) if quests.way_there(q, party) else "", QuestBook.reward(q, party)]],
			"level %d%s" % [q.level, ", hard" if q.level > party.level() + 2 else ""], func() -> void: _done(quests.take(q.id, party)))
	_tell("%s%s" % ["The party has %d of at most %d quests." % [quests.open.size(), QuestBook.MAX_OPEN], "" if people else " New %s in %s." % ["work" if hall else "notices", Words.count(quests.days_left(), "day")]])


## While somebody looks at the maps, what is on them is made ready.
func _process(_delta: float) -> void:
	if visible and service == "maps" and charts:
		charts.work(_shelf)


## Maps of the land somewhere near. An outline beside each says what it covers, for the rest is what the party pays for.
func _show_maps() -> void:
	var site := town.site
	_head("Maps for sale")
	_tell("The ring in each outline is the land the map covers. The house is %s, the gold dot the party, and grey is land it knows. Better maps show more of less land, and dangerous land is dear." % site.name)
	var factor: float = reputation.terms(site, "maps")[0] if reputation else 1.0
	_shelf = charts.offers(site, quests.week())
	for c in _shelf:
		var cost := charts.price(c, site, party, factor)
		var news := charts.is_news(c)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		_rows.add_child(row)
		row.add_child(ChartSample.new(charts, c, site, standing_at, Vector2(112, 92) if Pages.slim else Vector2(164, 118)))
		var n := charts.fresh(c)
		var parts := ["%s %s" % [charts.where(c, site), "%d of its %d tiles are new to the party." % [n, c.tiles.size()] if news else "The party has this map." if charts.atlas.bought.has(c.key()) else "The party knows all of that already."], charts.danger_text(c), Charts.GRADES[c.grade].shows]
		var b := InkTheme.tall_choice(c.called(), "\n".join(parts), "%d gold" % cost if news else "known", func() -> void: _done(charts.buy(c, cost, party)), news and cost <= Purse.total(party))
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(b)
		_choices.append(b)
	_tell("New maps in %s." % Words.count(quests.days_left(), "day"))


## The hall of a sect or an organization: what it gives its members, and its work.
func _show_hall(key: String) -> void:
	var f := Reputation.about(key)
	_tell("%s %s of the %s.%s" % [f.text, Words.upper(Words.a(f.kind)), Reputation.name_of(f.people), " Rival: the %s." % Reputation.about(f.rival).name if f.rival else ""])
	var own := reputation as Renown
	var who := own.speaker().name if own else "The party"
	var home := own != null and own.sects.home_of(town.site) == key
	if home:
		_tell("This is its home.%s" % (" " + own.barred(town.site) if own.barred(town.site) else ""))
	var rank := reputation.rank(key)
	if rank:
		_head("%s is %s" % [who, Words.a(reputation.title(key))])
		_tell("%s.%s" % [Words.upper(reputation.benefit(key)), " There is no higher rank." if rank == Reputation.RANKS.size() else " Next rank, %s, at a standing of %d and %slevel %d." % [
			Reputation.rank_name(key, rank + 1), Reputation.RANKS[rank][0], "" if own else "party ", Reputation.RANKS[rank][1]]])
		if home:
			_teach(key, rank)
		var wage := reputation.wage(key)
		_choice("Collect the wage", "Once a week, for members who have done some work." if wage else "Nothing waits. It is paid once a week to members who have done some work.", "%d gold" % wage,
			func() -> void: _faction(reputation.take_wage(key) > 0), wage > 0)
		_choice("Leave the %s" % f.name, "The benefits end, and the standing there falls by %d." % -Reputation.LEFT, "leave", func() -> void:
			scroll.tell("Leave the %s?" % f.name, ["The benefits end, and the standing there falls by %d." % -Reputation.LEFT], 420, [["Leave", func() -> void:
				reputation.leave(key)
				_faction(true)]]))
	else:
		var why := reputation.obstacle(key)
		_choice("Join the %s" % f.name, "Members: %s, more with every rank, and a weekly wage. %s" % [reputation.benefit(key), why if why else "%s may join." % who], "join", func() -> void: _faction(reputation.join(key)), why == "")
	if f.kind == "sect":
		_rituals(key)
	_show_work()


## What the masters of a sect teach a member in its home: lessons for half the price, practice once a week, and from high ranks on the trials.
func _teach(key: String, rank: int) -> void:
	var h: Hero = (reputation as Renown).speaker()
	var week := reputation.week()
	_head("The masters of the sect teach %s" % h.name)
	_tell("Lessons cost half here. Once a week a member may practise one skill with the disciples. %s has %d skill points." % [h.name, h.skill_points])
	var gold := Purse.total(party)
	for k: String in Sects.TEACHES[key]:
		var s := Rules.entry("skills", k)
		var next := h.next_tier(k)
		if not h.may_learn(k):
			_rows.add_child(InkTheme.line("%s" % s.name, s.use, "not for %s" % Rules.a(h.cls().name)))
			continue
		if next and Sects.TRIALS.has(next.key) and h.trial_open(k):
			var asks: Array = Sects.TRIALS[next.key]
			_choice("%s: trial" % s.name, "The elders put %s to the test. Whoever passes can open the %s tier." % [h.name, next.name.to_lower()] if rank >= asks[0] else "The trial for the %s tier is only for %s." % [next.name.to_lower(), Words.a(Reputation.rank_name(key, asks[0]))],
				"%d gold" % asks[1], func() -> void: _done(Sects.trial(h, k, next, party)), rank >= asks[0] and asks[1] <= gold)
		elif Towns.lesson_obstacle(h, k) == "":
			var cost := ceili(towns.lesson_price(town) * Sects.LESSON)
			_choice("%s: lesson" % s.name, "%s becomes %s." % [h.name, Rules.a(next.name)], "%d gold, %d points" % [cost, h.tier_price(k)], func() -> void: _done(towns.teach(town, h, k, party, Sects.LESSON)), cost <= gold)
		var why := Sects.practice_obstacle(h, k, week)
		if why:
			_rows.add_child(InkTheme.line("%s, %d" % [s.name, h.skill(k)], s.use, why))
		else:
			_choice("%s, %d" % [s.name, h.skill(k)], "Practice with the disciples: %d points." % mini(Sects.PRACTICE, h.skill_ceiling(k) - h.skill(k)), "%d gold" % Sects.practice_price(h),
				func() -> void: _done(Sects.practise(h, k, week, party)), Sects.practice_price(h) <= gold)


func _faction(ok: bool) -> void:
	if ok:
		_done({"ok": true, "text": " ".join(reputation.read_news())})


## The yard of a stronghold: how things stand, what the party owes, and the way onto the walls.
func _show_keep() -> void:
	var site := town.site
	var k := keeps()
	var fight := k.can_fight(site)
	_head("Danger zone %d" % k.danger(site))
	_rows.add_child(InkTheme.label(k.text(site), 17, InkTheme.TEXT if k.state(site) == Keeps.CALM else InkTheme.RED, true))
	if k.duty(site):
		_rows.add_child(InkTheme.label(k.duty(site), 17, InkTheme.RED if k.bound(site) else InkTheme.TEXT, true))
	if k.refusal(site) and not fight:
		_rows.add_child(InkTheme.label(k.refusal(site), 17, InkTheme.RED, true))
	if fight:
		_choice("Storm the gate" if k.state(site) == Keeps.FALLEN else "Meet the wave",
			"Between two waves the healers patch the party up, and it can leave this page to cast and to use pills. The next wave does not wait for a night's sleep.",
			"wave %d of %d" % [k.waves_beaten(site) + 1, k.waves(site)], func() -> void: defend.emit())
	_tell("A host comes in %d waves with monsters up to level %d and a warlord at the end. Recommended from level %d." % [k.waves(site), k.top_level(site), k.top_level(site) + 2])
	_tell("A defence pays %d gold and raises the reputation of the party here. A broken promise lowers it, and at %d the gates stay closed. From %d on the beds are free. Every pack beaten nearby delays the next host." % [
		k.reward(site), Keeps.CLOSED, Keeps.HONOURED])


## Who keeps watch over the place, and what it thinks of the party.
func _show_guards() -> void:
	var site := town.site
	var g := reputation.guards
	_head(g.text(site))
	var gone := Guards.full(site) - g.ready(site)
	if gone:
		_tell("%d of %d have fallen and are still to be replaced." % [gone, Guards.full(site)])
	for why: String in [reputation.refusal(site)] + town.shops.filter(func(s: Shop) -> bool: return Reputation.in_quarter(site, s)).map(func(s: Shop) -> String: return reputation.refusal(site, s)):
		if why:
			_rows.add_child(InkTheme.label(why, 17, InkTheme.RED, true))
	if site.race:
		var pct := roundi((Towns.factors(g.standing(site))[0] - 1) * 100)
		_rows.add_child(InkTheme.line("What the %s think" % Reputation.name_of(Towns.people_of(site.race)), "By birth and by what they have heard of the party.", "%+d" % roundi(reputation.regard_in(site))))
		_rows.add_child(InkTheme.line("Deeds for this place", "Quests done, and guards who fell.", "%+d" % roundi(g.deeds(site))))
		_rows.add_child(InkTheme.line("Prices", "They follow the reputation.", "%d %% %s" % [absi(pct), "higher" if pct > 0 else "lower"] if pct else "ordinary"))
	_tell("The guards attack monsters that follow the party into town, one squad of %d after the other. Every guard who dies or is badly wounded lowers the reputation of the party. At %d only the mission hall, the halls of sects and the array stone are left to it. Quests for the town raise it, please its people and may annoy their foes. %s" % [Guards.SQUAD, Towns.CLOSED,
		"Every deed is forgotten in time, good or bad, great ones last." if reputation is Renown else "A bad name fades with time."])


func _collect(q: QuestBook.Quest) -> void:
	var more := reputation.bounty(q) if reputation else 0
	var r := quests.claim(q, town.site, party)
	if r.ok:
		if more:
			Purse.give(party, more)
			r.text += " As a member the party gets %d gold on top." % more
		left_over.emit(r.items)
		var up := party.members.filter(func(h: Hero) -> bool: return h.alive() and h.can_level_up()).map(func(h: Hero) -> String: return h.name)
		if up:
			r.text += " Ready for a new level: %s." % Words.listing(up)
	if service not in doors():                               # nobody else needs help here
		service = "board"
	_done(r)


# -------------------------------------------------------------- shop ----
func _show_shop(s: Shop) -> void:
	var ways := HBoxContainer.new()
	ways.add_theme_constant_override("separation", 8)
	for way: bool in [false, true]:
		var b := InkTheme.button("Sell" if way else "Buy", func() -> void:
			selling = way
			_say("")
			show_page())
		b.toggle_mode = true
		b.custom_minimum_size.x = 110
		b.set_pressed_no_signal(way == selling)
		ways.add_child(b)
	_rows.add_child(ways)
	if s.kind == "magic":
		for h: Hero in party.members:
			if h.alive() and h.equipment.values().any(func(it: Variant) -> bool: return it != null and it.cursed):
				_choice("Free %s of a curse" % h.name, "What is cursed crumbles to dust.", "%d gold" % s.uncurse_price(h), func() -> void: _done(s.uncurse(party, h)), s.uncurse_price(h) <= Purse.total(party))
	_unknown(func(it: Dictionary) -> bool: return Unknown.trade(s.kind, it), false)
	if selling:
		return _show_selling(s)
	var rows := s.listing(_hero(), party)
	if rows.is_empty():
		_tell("The shelves are empty.")
	for group: Array in GROUPS:
		var of := rows.filter(func(r: Dictionary) -> bool: return r.item.kind in group[1])
		if of:
			_head(group[0])
		for r: Dictionary in of:
			var it: Dictionary = r.item
			var words: String = it.name + (" x%d" % r.pieces if r.pieces > 1 else "")
			var about: String = ("Second hand. " if r.used else "") + it.about + ("" if r.usable else " Not for %s." % Rules.a(_hero().cls().name))
			var b := _choice(words, about, "%d gold" % r.price, func() -> void:
				var got := s.buy(party, _hero(), it.key, r.used)
				_done(got, it if got.ok and it.slot and _hero().can_use(it) else {}), r.affordable)
			scroll.listen(b, func(_at: Vector2) -> void: _inspect(it, "%d gold. %d on the shelf." % [r.price, r.stock]))


func _show_selling(s: Shop) -> void:
	var bags := party.members.any(func(h: Hero) -> bool: return h.alive() and Bags.carried(h).values().any(func(t: Array) -> bool: return t[0].kind == "trophy" and s.offer(t[0], h) > 0))
	if bags:
		_choice("All trophies of the party", "Hides, fangs and glands from everybody's pack, the dearest first, as long as the shop has gold.", "sell", func() -> void: _done(s.sell_trophies(party, quests.wanted() if quests else {})))
	var rows := s.buying(_hero(), party)
	if rows.is_empty():
		_tell("%s carries nothing this shop wants. What is worn has to be taken off first." % _hero().name)
	for group: Array in GROUPS:
		var of := rows.filter(func(r: Dictionary) -> bool: return r.item.kind in group[1])
		if of:
			_head(group[0])
		for r: Dictionary in of:
			var it: Dictionary = r.item
			var line := HBoxContainer.new()
			line.add_theme_constant_override("separation", 6)
			_rows.add_child(line)
			var b := _choice(it.name + (" x%d" % r.held if r.held > 1 else ""), ("Your own work: only the materials are paid. " if r.made else "") + it.about, "%d gold" % r.offer, func() -> void: _done(s.sell(_hero(), it.key, 1, party)), true, line)
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			scroll.listen(b, func(_at: Vector2) -> void: _inspect(it, "The shop pays %d gold for one." % r.offer))
			if r.held > 1:
				var all := InkTheme.button("All", func() -> void: _done(s.sell(_hero(), it.key, r.held, party)))
				line.add_child(all)


## A thing in the hand, beside what the hero wears in its place.
func _inspect(it: Dictionary, price: String) -> void:
	var h := _hero()
	var parts := [it.about, price]
	if it.slot:
		var worn: Variant = h.equipment.get(it.slot)
		parts.append(["%s wears" % h.name, "nothing there" if worn == null else "%s. %s" % [worn.name, worn.about]])
		if not h.can_use(it):
			parts.append("It is not for %s." % Rules.a(h.cls().name))
		var others := party.members.filter(func(m: Hero) -> bool: return not m is Beast and m.can_use(it)).map(func(m: Hero) -> String: return m.name)
		parts.append(["Of use to", ", ".join(others) if others else "nobody in the party"])
	scroll.tell(it.name, parts)


func _put_on() -> void:
	var it := _bought
	var why := _hero().equip(it)
	_done({"ok": why == "", "text": Words.upper(why) + "." if why else "%s puts on: %s." % [_hero().name, it.name]})


# ------------------------------------------------- temple and masters ----
func _show_temple() -> void:
	_tell("The priests call the dead back to life: %d gold a level up to level %d, %d more for each level above. Every %d days they help a party that cannot pay for whatever it has. Each death costs a point of vitality." % [
		Towns.RAISE_NOVICE, Towns.NOVICE, Towns.RAISE, Towns.ALMS_DAYS])
	var fallen := party.members.filter(func(h: Hero) -> bool: return not h.alive())
	if fallen.is_empty():
		_tell("All of the party are alive.")
	for h: Hero in fallen:
		var r := towns.raising(town, h, party, now.call())
		_choice("Raise %s" % h.name, "Level %d. " % h.level + ("The party cannot pay the full %d gold, and the priests take pity." % r.full if r.alms else ""), "%d gold" % r.price if r.price else "for nothing",
			func() -> void: _done(towns.raise_dead(town, h, party, now.call())), r.affordable)
	_unknown(func(_it: Dictionary) -> bool: return true, true)
	for h: Hero in party.members:
		if h.alive() and not h is Beast and (h.path_options() or Minor.second_elements(h) or Minor.second_paths(h)):
			_choice("The shrine: %s" % h.name, "Follows %s and %s." % [Rules.entry("elements", h.element).name, Rules.entry("paths", h.path).name] if h.path else "A path can be chosen now, to join the Dao of %s." % Rules.entry("elements", h.element).name, "look ..." if h.path else "choose ...", _shrine.bind(h))
	_rituals("")


## Found things that this house can identify.
func _unknown(knows: Callable, temple: bool) -> void:
	var rows := Unknown.carried(party).filter(func(r: Array) -> bool: return knows.call(r[1]))
	if rows and temple:
		_head("Unknown things")
	for r: Array in rows:
		var cost := Unknown.price(r[1], temple)
		_choice(r[1].name, "%s carries it. %s" % [r[0].name, "The priests see what it is." if temple else "They know such things here."], "identify, %d gold" % cost,
			func() -> void: _done(Unknown.pay(party, r[0], r[1], temple)), cost <= Purse.total(party))


## Breakthroughs, in a temple or in the hall of a sect.
func _rituals(sect: String) -> void:
	_head("Rituals")
	_tell("A ritual opens the next realm to whoever is ready for it, and the medicine taken with it strengthens for good.")
	for h: Hero in party.members.filter(func(m: Hero) -> bool: return m.alive() and not m is Beast):
		var member := sect != "" and reputation.rank(sect, h) > 0
		if Realms.obstacle(h) == "":
			_choice("%s: %s" % [h.name, Realms.called(h.realm + 1)], "A breakthrough. First you see what each medicine would do.", "%d gold" % Realms.price(h.realm + 1, member), _ritual.bind(h, h.realm + 1, member))
		elif h.realm < Realms.TOP:
			_rows.add_child(InkTheme.line("%s: %s" % [h.name, Realms.called(h.realm + 1)], "Is in the realm of %s." % Realms.called(h.realm), Realms.obstacle(h)))
	for h: Hero in party.members.filter(func(m: Hero) -> bool: return m.alive() and Realms.breakable(m).size() > 0):
		var member := sect != "" and reputation.rank(sect, h) > 0
		_choice("Break the foundation of %s" % h.name, "For whoever wants to climb again with better medicine. First you see what is lost.", "look ...", _foundations.bind(h, member))


## Which medicine? The best one is only named when the party knows it, see ``Realms.knows``.
func _ritual(h: Hero, realm: int, member: bool) -> void:
	var cost := Realms.price(realm, member)
	var known := Realms.knows(h, realm, party)
	var had := Purse.total(party)
	var rich := cost <= had
	var parts := ["Which medicine does %s take? The ritual costs %d gold; the party has %d. Every medicine opens the realm. They differ in what else they give, for good." % [h.name, cost, had]]
	var hold := func(it: Dictionary) -> void:
		scroll.close()
		_done({"ok": true, "text": Realms.ritual(h, realm, it, party, member)})
	for it: Dictionary in Realms.at_hand(party) + [{}]:
		var what: Dictionary = it if it else Realms.pill(Realms.key(Realms.BODY, 1))
		var does := Realms.effect(h, realm, it)
		var text := Words.upper(Realms.effect_text(does[0], does[1])) + "."
		if it.is_empty():
			text = "The house has this one, for everybody. " + text
		elif Realms.of(it) != does[0]:
			text = "It was made for somebody else. " + text
		elif Realms.grade_of(it) > does[1]:
			text = "Too strong for this realm, part of it is lost. " + text
		parts.append(InkTheme.choice(what.name, text, "take", hold.bind(it)) if rich else InkTheme.line(what.name, text, "too little gold"))
	if known:
		parts.append("The best for this realm:")
		for what: String in Realms.nature(h):
			parts.append([Realms.pill(Realms.key(what, Realms.top_grade(realm))).name, Words.upper(Realms.effect_text(what, Realms.top_grade(realm))) + "."])
	else:
		parts.append("There may be a better one.")
		var fee := Realms.advice_price(realm)
		if fee <= had:
			parts.append(InkTheme.choice("Ask for advice", "Those who hold the ritual know which medicine is best for %s." % h.name, "%d gold" % fee, func() -> void:
				var line := Realms.advise(h, realm, party)
				_done({"ok": true, "text": line})
				_ritual(h, realm, member)))
	parts.append("A ritual cannot be repeated. For a better medicine later, the foundation would have to be broken and the way climbed again.")
	scroll.tell("%s: %s" % [h.name, Realms.called(realm)], parts, 600)


## Which realm shall fall?
## Where a hero finds or changes its Dao: the path that joins the element, and for pure humans a second pair.
func _shrine(h: Hero) -> void:
	var named := func(p: Dictionary) -> String: return ", ".join(p.skills.map(func(k: String) -> String: return Rules.entry("skills", k).name))
	var higher := func(e: String, p: String) -> String:
		for r: Dictionary in Rules.table("higher"):
			if r.element == e and r.path == p:
				return " Can become the Dao of %s: %s." % [r.name, r.text]
		return ""
	var turn := "%d points" % Hero.CHANGE_PRICE
	var able := h.path == "" or h.skill_points >= Hero.CHANGE_PRICE
	var parts := ["The skills of a path cost a fifth less and grow half again as fast. With the right element and a legendary skill of the path both become a higher Dao."]
	if h.path:
		parts.append("%s follows %s and %s. Turning to another path or element costs %d skill points, %s has %d." % [h.name, Rules.entry("elements", h.element).name, Rules.entry("paths", h.path).name, Hero.CHANGE_PRICE, h.name, h.skill_points])
	for p: Dictionary in h.path_options():
		var about: String = named.call(p) + "." + higher.call(h.element, p.key)
		parts.append(InkTheme.choice("Path of " + p.name, about, turn if h.path else "walk", func() -> void:
			_follow(h.choose_path(p.key), "%s walks the path of %s." % [h.name, p.name])) if able else InkTheme.line("Path of " + p.name, about, turn))
	for e: Dictionary in h.element_options() if h.path else []:
		var about: String = Words.upper(e.text) + "." + higher.call(e.key, h.path)
		parts.append(InkTheme.choice("Dao of " + e.name, about, turn, func() -> void:
			_follow(h.choose_element(e.key), "%s follows the Dao of %s." % [h.name, e.name])) if able else InkTheme.line("Dao of " + e.name, about, turn))
	if Minor.second_elements(h):
		parts.append("As a pure human in the realm of %s, %s can follow a second Dao beside the first. It never becomes a higher one, and it is chosen once and for all." % [Realms.called(h.realm), h.name])
	for e: Dictionary in Minor.second_elements(h):
		parts.append(InkTheme.choice("Second Dao: " + e.name, Words.upper(e.text) + ".", "follow", func() -> void:
			h.second = [e.key]
			h._refresh()
			_follow(true, "%s follows the Dao of %s as well." % [h.name, e.name])))
	for p: Dictionary in Minor.second_paths(h):
		parts.append(InkTheme.choice("Second path: " + p.name, named.call(p) + ".", "walk", func() -> void:
			h.second.append(p.key)
			_follow(true, "%s walks the path of %s as well." % [h.name, p.name])))
	scroll.tell("The Dao of %s" % h.name, parts, 640)


func _follow(ok: bool, line: String) -> void:
	scroll.close()
	_done({"ok": ok, "text": line if ok else "The shrine stays silent."})


func _foundations(h: Hero, member: bool) -> void:
	var parts := ["Whoever has the foundation of a realm broken falls back to the level at which it began, and all later realms fall with it. The way up is the same as before, with new rituals and new medicines."]
	for realm: int in Realms.breakable(h):
		var had: Array = h.boons.get(str(realm), [Realms.BODY, 1])
		var more := " Something better was possible." if Realms.knows(h, realm, party) and had[1] < Realms.top_grade(realm) else ""
		parts.append(InkTheme.choice(Realms.called(realm), "Back to level %d. It gave: %s.%s" % [Realms.level(realm), Realms.effect_text(had[0], had[1]), more], "%d gold ..." % Realms.break_price(realm, member), _losses.bind(h, realm, member)))
	scroll.tell("The foundation of %s" % h.name, parts, 600)


func _losses(h: Hero, realm: int, member: bool) -> void:
	var cost := Realms.break_price(realm, member)
	var parts := ["This is lost for good:"] + Realms.losses(h, realm)
	parts.append("This stays: all things and gold, reputation, what %s knows of creatures, treasures and companions. If they are too strong for the lower realm, they only ward off blows until %s is back there, and they recover very slowly." % [h.name, h.name])
	var had := Purse.total(party)
	parts.append(InkTheme.choice("Break the foundation of %s" % Realms.called(realm), "You are asked once more.", "%d gold ..." % cost, func() -> void:
		scroll.tell("Break it?", ["%s falls from level %d to %d. Nothing brings that back." % [h.name, h.level, Realms.level(realm)]], 460, [["Break it", func() -> void:
			_done({"ok": true, "text": Realms.fall(h, realm, party, member)})]])) if cost <= had else InkTheme.line("Break the foundation of %s" % Realms.called(realm), "The party has %d gold." % had, "%d gold" % cost))
	scroll.tell("%s: %s" % [h.name, Realms.called(realm)], parts, 600)


func _show_masters() -> void:
	var h := _hero()
	_tell("Practice alone leads a skill only so far. A master opens the next tier, for gold and for skill points. %s has %d of these." % [h.name, h.skill_points])
	var cost := towns.lesson_price(town)
	for key: String in town.masters:
		var s := Rules.entry("skills", key)
		var why := Towns.lesson_obstacle(h, key)
		var next := h.next_tier(key)
		if why:
			_rows.add_child(InkTheme.line("%s, %d" % [s.name, h.skill(key)], s.use, why))
		else:
			_choice("%s, %d" % [s.name, h.skill(key)], "%s becomes %s." % [h.name, Rules.a(next.name)], "%d gold, %d points" % [cost, h.tier_price(key)], func() -> void: _done(towns.teach(town, h, key, party)), cost <= Purse.total(party))
