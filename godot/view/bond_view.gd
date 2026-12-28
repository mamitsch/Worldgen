class_name BondView
extends RefCounted
## The pages of spirit beasts and familiars, on a scroll. See ``Companion``.

signal told(text: String)
signal changed

var scroll: ScrollView
var party: Party
var below := false                      # in a dungeon the pouch stays shut and nobody answers a call from another plane


func _init(on: ScrollView) -> void:
	scroll = on


## Everybody and what is bound to them.
func overview() -> void:
	var parts := ["Treasures of fate, spirit beasts and familiars are bound to the soul. A hero can have one of them, a second from the realm of %s on, and a third from %s on, in any mix. But a soul with two bonds grows each of them more slowly than one alone, and with three it takes twice as long and costs twice as much. None of them takes a place in the party, and beasts never attack by themselves. You choose how each one helps; in a fight it takes the turn of its hero to change that. Spirit beasts are tamed in a fight, once they are worn down to half their life. Mages can call familiars from other planes. The beast pouch keeps up to %d more beasts, who rest." % [Realms.called(Bonds.OPENS[1]), Realms.called(Bonds.OPENS[2]), Party.POUCH]]
	for h: Hero in party.members:
		var names := h.companions.map(func(c: Beast) -> String: return "%s (%s, bond %d)" % [c.name, c.people_name(), c.soul]) + h.bounds.keys().map(func(k: String) -> String: return "%s (bond %d)" % [_treasure(k), h.bounds[k]])
		parts.append(InkTheme.choice(h.name, "%s. %s." % [Words.listing(names) if names else "No bonds", Words.upper(Bonds.words(h))], "open", show_hero.bind(h)))
	for b: Beast in party.pouch:
		parts.append(InkTheme.choice(b.name, "%s, in the beast pouch. %s." % [b.people_name(), Companion.state(b)], "give to ...", _give_to.bind(b)))
	scroll.tell("Bonds", parts, 620)


static func _treasure(stem: String) -> String:
	return Rules.item(stem + "_1").name


## All bonds of one hero.
func show_hero(h: Hero) -> void:
	var parts := ["%s. No bond grows deeper than the realm of its hero: %s is in the realm of %s, so bond %d at most. %s" % [Words.upper(Bonds.words(h)), h.name, Realms.called(h.realm), h.realm, Bonds.slower_text(h)]]
	for c: Beast in h.companions:
		parts.append(InkTheme.choice(c.name, "%s, bond %d of 7. %s. %s." % [c.people_name(), c.soul, Bonds.called(c.task), Companion.state(c)], "open", show_one.bind(h, c)))
	var beside := Bonds.helpers(h)
	for k: String in h.bounds:
		var it := Treasure.held(h, k)
		var about := "Bond %d of 7." % h.bounds[k] + (Treasure.fed_text(h, it) if it else " It is not at hand.")
		var one := beside.filter(func(b: Bonds.Helper) -> bool: return b.of is String and b.of == k)
		if one:
			parts.append(InkTheme.choice(_treasure(k), "%s Hovers at the side of its hero. Setting: %s." % [about, Bonds.called(one[0].task).to_lower()], "change ...", _set_treasure.bind(h, one[0])))
		else:
			parts.append(InkTheme.line(_treasure(k), about, ""))
	if not h is Beast and (party.pouch or Familiar.is_mage(h)):
		parts.append(InkTheme.choice("One more bond", "A beast from the pouch%s." % (", or a familiar" if Familiar.is_mage(h) else ""), "bind ...", choose.bind(h)))
	scroll.tell("The bonds of %s" % h.name, parts, 620, [["All heroes", overview]])


func _set_treasure(h: Hero, one: Bonds.Helper) -> void:
	var parts := []
	for t: String in one.tasks:
		parts.append(InkTheme.choice(Bonds.called(t), Bonds.does(h, one, t), "now" if t == one.task else "choose", func() -> void:
			Bonds.settle(h, one.of, t)
			_done("%s: %s." % [one.name, Bonds.called(t).to_lower()])
			show_hero(h)))
	scroll.tell(one.name, parts, 560)


func _give_to(b: Beast) -> void:
	scroll.menu(null, b.name, party.members.filter(func(h: Hero) -> bool: return h.alive() and not h is Beast).map(func(h: Hero) -> Array:
		return [h.name, _bind.bind(b, h)]) + [["Set it free for good", _ask_free.bind(b)]])


## Binds a beast from the pouch; when the hero has no place left, the player picks who makes room.
func _bind(b: Beast, h: Hero, instead: Beast = null) -> void:
	if below:
		return scroll.tell(b.name, ["The beast pouch stays shut down here."], 400)
	var why := Bonds.against(h, b, instead)
	if why and not Bonds.against(h, b, h.companions[0] if h.companions else null):
		return scroll.menu(null, "Who makes room for %s?" % b.name, [["Nobody", show_hero.bind(h)]] + h.companions.map(func(c: Beast) -> Array:
			return ["%s, bond %d%s" % [c.name, c.soul, ", goes home for good" if c is Familiar else ""], _bind.bind(b, h, c)]))
	if why:
		return scroll.tell(b.name, [Words.upper(why) + "."], 460, [["Back", show_hero.bind(h)]])
	party.bind(b, h, instead)
	_done("%s is bound to the soul of %s." % [b.name, h.name])
	show_one(h, b)


func _done(text: String) -> void:
	told.emit(text)
	changed.emit()


## Who could be bound to a hero.
func choose(h: Hero) -> void:
	var parts := []
	for b: Beast in party.pouch:
		parts.append(InkTheme.choice(b.name, "%s from the beast pouch." % b.people_name(), "bind", _bind.bind(b, h)))
	if Familiar.is_mage(h):
		var essence := Rules.item(Rules.table("grades")[0].essence)
		var enough := Crafts.held(party, essence.key) >= Familiar.PRICE
		parts.push_front("A familiar comes from the plane of a spell family that %s knows. To call one takes %d %s; the party has %d." % [h.name, Familiar.PRICE, essence.name, Crafts.held(party, essence.key)])
		for k: Array in Familiar.callable(h):
			var kind: Array = Familiar.KINDS[k[0]]
			var why: String = k[1] if k[1] else "no place for one more bond" if not Bonds.room(h) else "" if enough else "too little %s" % essence.name
			var about := "%s, from %s. Best at: %s." % [Words.upper(kind[3]), kind[1], Companion.TASKS[Companion.BEST[k[0]]][0].to_lower()]
			parts.append(InkTheme.line(kind[0], about, why) if why else InkTheme.choice(kind[0], about, "call", _call.bind(h, k[0])))
	scroll.tell("One more bond for %s" % h.name, parts if parts else ["There is nobody to bind."], 620, [["Back", show_hero.bind(h)]])


func _call(h: Hero, kind: String) -> void:
	if below:
		return scroll.tell(h.name, ["No other plane can be reached from down here."], 400)
	var left := Familiar.PRICE
	for m: Hero in Crafts.members(party):
		left -= m.take(Rules.table("grades")[0].essence, left) if left else 0
	var f := Familiar.summon(kind, h, h.xp + h.gold)
	Companion.give(h, f)
	_done("%s has come to %s." % [f.words(), h.name])
	show_one(h, f)


func show_one(h: Hero, c: Beast) -> void:
	var parts := [Words.upper(c.nature().text) + ".", ["Life", Companion.state(c)], ["Bond", "Level %d of 7%s" % [c.soul, "" if c.soul >= Companion.TOP else ", " + ("sated" if Companion.sated(c, h) else "fed %d %%" % (100 * c.taken / Companion.need(c, h)))]]]
	var medicine := Companion.medicine(c, party)
	if medicine:
		parts.append(InkTheme.choice("Give it the " + medicine.name, "It needs medicine before it can return.", "give", func() -> void:
			Companion.treat(c, party)
			_done("%s has taken the medicine." % c.name)
			show_one(h, c)))
	if Companion.beyond(c, h):
		parts.append("%s is too strong for %s since the foundation broke. Until %s is back in its realm it only stands in the way, and its wounds heal %d times slower: every hit it takes is costly." % [c.name, h.name, h.name, Companion.SLOWER])
	for t: String in Companion.tasks(c).slice(0, 1) if Companion.beyond(c, h) else Companion.tasks(c) + [Bonds.BACK]:
		var now := t == c.task
		parts.append(InkTheme.choice(Bonds.called(t), Companion.words(c, h, t), "now" if now else "choose", func() -> void:
			c.task = t
			_done("%s: %s." % [c.name, Bonds.called(t).to_lower()])
			show_one(h, c)))
	var why := Companion.obstacle(c, h, party)
	var better := "Helps more often and better, and has more life. Takes %d %s and a ritual for %d gold. %s" % [Rules.table("core_pieces"), Companion.essence(c).name, Bonds.ritual(h, c.soul), Bonds.slower_text(h)]
	if why == "":
		parts.append(InkTheme.choice("Raise the bond", better, "raise", func() -> void:
			Companion.raise(c, h, party)
			_done("The bond of %s and %s is of level %d now." % [h.name, c.name, c.soul])
			show_one(h, c)))
	elif c.soul < Companion.TOP:
		parts.append(InkTheme.line("Raise the bond", better, why))
	if not c is Familiar:
		parts.append("Arts: %s to spend." % Words.count(c.art_points(), "point"))
		for a: Dictionary in c.art_choices():
			var deep: int = c.arts.get(a.key, 0)
			var what: String = "%s, depth %d" % [a.name, deep] if deep else a.name
			var shut := c.art_obstacle(a.key)
			var next := Words.upper(c.art_words(a.key, mini(deep + 1, 3))) + "."
			parts.append(InkTheme.line(what, next, shut) if shut else InkTheme.choice(what, next, "learn", func() -> void:
				c.learn_art(a.key)
				_done("%s learns %s." % [c.name, a.name])
				show_one(h, c)))
	var does := [["Another name", func() -> void:
		var old := c.name
		c.name = Names.make(Lattice.rng([c.name, h.xp, h.name]), 1, 2)
		_done("%s answers to %s from now on." % [old, c.name])
		show_one(h, c)]]
	if not below:
		if not c is Familiar and c.rests == 0 and party.pouch.size() < Party.POUCH:
			does.append(["Into the pouch", func() -> void:
				party.unbind(h, c)
				_done("%s rests in the beast pouch." % c.name)
				show_hero(h)])
		does.append(["Set it free" if not c is Familiar else "Send it home", _ask_free.bind(c)])
	does.append(["All bonds", show_hero.bind(h)])
	scroll.tell("%s and %s" % [h.name, c.name], parts, 620, does)


func _ask_free(c: Beast) -> void:
	scroll.menu(null, "Set %s free? It does not return." % c.name, [["Keep it", overview], ["Set it free", func() -> void:
		party.set_free(c)
		_done("%s looks back once, and is gone." % c.name)]])


## Is there something to choose or to do for a companion?
static func owes(h: Hero, party_: Party) -> bool:
	return h.companions.any(func(c: Beast) -> bool: return Companion.obstacle(c, h, party_) == "" or c.open_arts().size() > 0 or not Companion.medicine(c, party_).is_empty())
