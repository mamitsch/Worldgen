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


## Everybody and who is bound to them.
func overview() -> void:
	var parts := ["A hero can bind one companion to the soul. It takes no place and never attacks by itself: you give it a task, and it helps its hero a few times a round. Spirit beasts are tamed in a fight, once they are worn down to half their life. Mages can call a familiar from another plane instead. The beast pouch keeps up to %d more beasts, who rest." % Party.POUCH]
	for h: Hero in party.members:
		var c := h.companion
		if c:
			parts.append(InkTheme.choice("%s: %s" % [h.name, c.name], "%s, bond %d of 7. %s. %s." % [c.people_name(), c.soul, Companion.TASKS[c.task][0], Companion.state(c)], "open", show_one.bind(h)))
		elif Familiar.is_mage(h) or party.pouch:
			parts.append(InkTheme.choice(h.name, "Has no companion.", "bind ...", choose.bind(h)))
		else:
			parts.append(InkTheme.line(h.name, "Has no companion.", ""))
	for b: Beast in party.pouch:
		parts.append(InkTheme.choice(b.name, "%s, in the beast pouch. %s." % [b.people_name(), Companion.state(b)], "give to ...", _give_to.bind(b)))
	scroll.tell("Companions", parts, 620)


func _give_to(b: Beast) -> void:
	scroll.menu(null, b.name, party.members.filter(func(h: Hero) -> bool: return h.alive()).map(func(h: Hero) -> Array:
		return ["%s%s" % [h.name, " (now %s)" % h.companion.name if h.companion else ""], _bind.bind(b, h)]) + [["Set it free for good", _ask_free.bind(b)]])


func _bind(b: Beast, h: Hero) -> void:
	if below:
		return scroll.tell(b.name, ["The beast pouch stays shut down here."], 400)
	party.bind(b, h)
	_done("%s is bound to the soul of %s." % [b.name, h.name])
	show_one(h)


func _done(text: String) -> void:
	told.emit(text)
	changed.emit()


## What a hero without a companion can bind.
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
			var why: String = k[1] if k[1] else "" if enough else "too little %s" % essence.name
			var about := "%s, from %s. Best at: %s." % [Words.upper(kind[3]), kind[1], Companion.TASKS[Companion.BEST[k[0]]][0].to_lower()]
			parts.append(InkTheme.line(kind[0], about, why) if why else InkTheme.choice(kind[0], about, "call", _call.bind(h, k[0])))
	scroll.tell("%s: a companion" % h.name, parts if parts else ["There is nobody to bind."], 620)


func _call(h: Hero, kind: String) -> void:
	if below:
		return scroll.tell(h.name, ["No other plane can be reached from down here."], 400)
	var left := Familiar.PRICE
	for m: Hero in Crafts.members(party):
		left -= m.take(Rules.table("grades")[0].essence, left) if left else 0
	var f := Familiar.summon(kind, h, h.xp + h.gold)
	Companion.give(h, f)
	_done("%s has come to %s." % [f.words(), h.name])
	show_one(h)


func show_one(h: Hero) -> void:
	var c := h.companion
	if c == null:
		return choose(h)
	var parts := [Words.upper(c.nature().text) + ".", ["Life", Companion.state(c)], ["Bond", "Level %d of 7%s" % [c.soul, "" if c.soul >= Companion.TOP else ", " + ("sated" if Companion.sated(c, h) else "fed %d %%" % (100 * c.taken / Companion.need(c, h)))]]]
	var medicine := Companion.medicine(c, party)
	if medicine:
		parts.append(InkTheme.choice("Give it the " + medicine.name, "It needs medicine before it can return.", "give", func() -> void:
			Companion.treat(c, party)
			_done("%s has taken the medicine." % c.name)
			show_one(h)))
	if Companion.beyond(c, h):
		parts.append("%s is too strong for %s since the foundation broke. Until %s is back in its realm it only stands in the way, and its wounds heal %d times slower: every hit it takes is costly." % [c.name, h.name, h.name, Companion.SLOWER])
	for t: String in Companion.tasks(c).slice(0, 1 if Companion.beyond(c, h) else 3):
		var now := t == c.task
		parts.append(InkTheme.choice(Companion.TASKS[t][0], Companion.words(c, h, t), "now" if now else "choose", func() -> void:
			c.task = t
			_done("%s: %s." % [c.name, Companion.TASKS[t][0].to_lower()])
			show_one(h)))
	var why := Companion.obstacle(c, h, party)
	var better := "Helps more often and better, and has more life. Takes %d %s." % [Rules.table("core_pieces"), Companion.essence(c).name]
	if why == "":
		parts.append(InkTheme.choice("Raise the bond", better, "raise", func() -> void:
			Companion.raise(c, h, party)
			_done("The bond of %s and %s is of level %d now." % [h.name, c.name, c.soul])
			show_one(h)))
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
				show_one(h)))
	var does := [["Another name", func() -> void:
		var old := c.name
		c.name = Names.make(Lattice.rng([c.name, h.xp, h.name]), 1, 2)
		_done("%s answers to %s from now on." % [old, c.name])
		show_one(h)]]
	if not below:
		if not c is Familiar and c.rests == 0 and party.pouch.size() < Party.POUCH:
			does.append(["Into the pouch", func() -> void:
				party.unbind(h)
				_done("%s rests in the beast pouch." % c.name)
				overview()])
		does.append(["Set it free" if not c is Familiar else "Send it home", _ask_free.bind(c)])
	scroll.tell("%s and %s" % [h.name, c.name], parts, 620, does)


func _ask_free(c: Beast) -> void:
	scroll.menu(null, "Set %s free? It does not return." % c.name, [["Keep it", overview], ["Set it free", func() -> void:
		party.set_free(c)
		_done("%s looks back once, and is gone." % c.name)]])


## Is there something to choose or to do for a companion?
static func owes(h: Hero, party_: Party) -> bool:
	var c := h.companion
	return c != null and (Companion.obstacle(c, h, party_) == "" or c.open_arts().size() > 0 or not Companion.medicine(c, party_).is_empty())
