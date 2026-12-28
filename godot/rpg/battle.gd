class_name Battle
extends RefCounted
## A fight as the screen runs it: every hero gets an order, then the round plays out. See ``gameui/combat.py``.
##
## What is allowed and what happens is for ``Encounter`` to say. The screen picks somebody first, a foe or a friend, asks ``bars``, ``spells_on`` and
## ``things_on`` what can be done, and then goes ``choose``. Where nobody was picked, or more is to be said, ``pending`` asks for ``power``,
## ``target`` and ``ally``. Each returns the lines there are to tell.

const VERBS := ["fight", "parry", "spell", "use", "run", "switch", "hide", "berserk", "breathe", "exorcise", "dispel", "lay", "inspect", "swap", "tame", "command"]
const ONGOING := "ongoing"
const WON := "won"
const LOST := "lost"
const FLED := "fled"
const MAX_GROUPS := 4
const MAX_PER_GROUP := 9
const AT_GROUP := ["one", "group", "groupN"]
const AT_FOES := ["fight", "inspect", "tame", "exorcise", "breathe", "berserk"]


## An order that still needs a choice.
class Pending:
	var verb: String
	var label: String
	var ask: String                     # "power", "group", "ally"
	var spell := {}
	var item := {}
	var power := 1
	var max_power := 1
	var groups: Array = []              # those that can be picked
	var allies: Array = []               # with "ally": only these, if there are any
	var free: Array = []                # with "swap": the ranks with a free place
	var aim := ""                       # whom the order is for, by the rules


var _eyes: Hero
var party: Party
var enc: Encounter
var sources := {}                       # monster -> the creature of the land it stands for
var orders := {}                        # number of a member -> [what is said of it, Order]
var pending: Pending = null
var focus: Actor = null                 # the foe that is picked on the screen: whoever has no order of its own yet goes for it
var _picked: Actor = null               # whom the player picked before the order
var habits := {}                        # number of a member -> [verb, spell, power, aim] of its last order
var settled := false


## ``creatures``: things with species, level, aspect and hurt, such as ``Life.Being``.
func _init(of: Party, creatures: Array, seed_: int, dark: int = 0, surprised: bool = false, light: Dictionary = {}) -> void:
	party = of
	var kept := []
	var heads := {}
	for c: Variant in creatures:
		var kin := _kin(c)
		if (heads.has(kin) or heads.size() < MAX_GROUPS) and heads.get(kin, 0) < MAX_PER_GROUP:
			heads[kin] = heads.get(kin, 0) + 1
			kept.append(c)
	enc = Encounter.against(party, kept.map(func(c: Variant) -> Array: return [c.species, c.level, c.aspect]), seed_, {"dark": dark, "surprised": surprised}.merged(light))
	enc.award_xp = false                                    # a level waits until the player takes it
	var by_kin := {}
	for g: Array in enc.monsters.groups:
		by_kin[g[0].template.key + "|" + g[0].template.aspect] = g
	var seen := {}
	for c: Variant in kept:
		var kin := _kin(c)
		var foe: Monster = by_kin[kin][seen.get(kin, 0)]
		seen[kin] = seen.get(kin, 0) + 1
		sources[foe] = c
		foe.hp = maxi(1, Rules.rounded(foe.max_hp * (1 - c.hurt)))      # wounds of an earlier fight


## A battle over an encounter that somebody else has set up, such as a dungeon.
static func of(party_: Party, enc_: Encounter) -> Battle:
	var b := Battle.new(party_, [], 0)
	b.enc = enc_
	enc_.home = party_
	enc_.award_xp = false
	return b


static func _kin(c: Variant) -> String:
	return c.species.key + "|" + c.aspect


# -------------------------------------------------------------- state ----
func state() -> String:
	return {"": ONGOING, "party": WON, "monsters": LOST, "fled": FLED}[enc.winner]


## The groups still in the fight, the nearest first: {index, name, one, level, aspect, species, flying, members}. ``index`` stays the same all fight.
func groups() -> Array:
	var out := []
	for i in range(enc.monsters.groups.size()):
		var live: Array = enc.monsters.groups[i].filter(func(m: Actor) -> bool: return m.in_fight())
		if live:
			var t: Dictionary = enc.monsters.groups[i][0].template
			out.append({"index": i, "one": t.name, "name": "%d %s" % [live.size(), t.name if live.size() == 1 else Words.plural(t.name)], "level": t.level,
				"aspect": t.aspect, "species": t.key, "flying": "flying" in t.kinds, "kinds": t.kinds, "members": live})
	return out


func group(index: int) -> Dictionary:
	for g: Dictionary in groups():
		if g.index == index:
			return g
	return {}


## The number of the member who is to receive an order now, -1 for nobody. Those who cannot act are passed over.
func current() -> int:
	if state() == ONGOING:
		for i in range(party.members.size()):
			if not orders.has(i) and party.members[i].can_act():
				return i
	return -1


func options() -> Dictionary:
	return enc.options(party.members[current()])


func verbs() -> Array:
	if current() < 0:
		return []
	var o := options()
	var have := {"fight": o.attack_groups, "parry": true, "spell": o.spells or o.far, "use": o.items or o.barred, "lay": o.lay, "run": true, "switch": o.equip, "hide": o.hide,
		"berserk": o.berserk and o.attack_groups, "breathe": o.breathe, "exorcise": o.dispel, "dispel": o.undo, "inspect": true, "swap": o.swap or o.step, "tame": o.tame, "command": o.command}
	return VERBS.filter(func(v: String) -> bool: return true if have[v] else false)


## Percent chance of the member whose turn it is to win over the most willing beast, of one group or of all.
func tame_chance(index: int = -1) -> int:
	var best := 0
	if current() >= 0:
		for g: Dictionary in groups():
			if index < 0 or g.index == index:
				for m: Actor in g.members:
					best = maxi(best, Beast.chance(party.members[current()], m))
	return best


## A beast in this fight that could follow somebody once it is worn down, for a hint; "" if there is none.
func tame_hint() -> String:
	for g: Dictionary in groups():
		if not Beast.tame_kind(g.members[0]).is_empty() and enc.tameable(party.members[0], g.members).is_empty():
			return "Worn down to half its life, %s can be tamed." % Words.a(g.one.to_lower()) if enc.home.beast_room() > enc.tamed.size() else "%s could be tamed, but there is no room for one more beast." % Words.upper(Words.a(g.one.to_lower()))
	return ""


## Percent chance to get away this round if everyone still to be asked runs too.
func run_chance() -> int:
	var fights_on := orders.values().filter(func(o: Array) -> bool: return o[1].kind != Order.FLEE).size()
	return enc.flee_chance(party.members.filter(func(m: Hero) -> bool: return m.can_act()).size() - fights_on)


func run_note() -> String:
	var chasers := enc.pursuers()
	if chasers.is_empty():
		return "If you run, nobody comes after you."
	var names := {}
	for t: Monster in chasers:
		names[t.template.name] = true
	var sorted_ := names.keys()
	sorted_.sort()
	return "If you run, you will be %s by: %s%s." % ["hunted" if chasers[0].template.nature == "hunter" else "followed", ", ".join(sorted_.slice(0, 2)),
		" and others" if names.size() > 2 else ""]


## By whose knowledge the foes are judged: that of the hero whose turn it is, or was last.
func eyes() -> Hero:
	if current() >= 0:
		_eyes = party.members[current()]
	return _eyes if _eyes else party.members[0]


## How often a hero has studied a group.
func times(index: int, h: Hero) -> int:
	return enc.studied.get(index, {}).get(h, 0)


## How much a hero knows about a group, see ``Lore``.
func facts(index: int, h: Hero = eyes()) -> Dictionary:
	var t: Dictionary = enc.monsters.groups[index][0].template
	return Lore.facts(h, t.key, t.kinds)


## What this hero knows, for a scroll.
func tells(index: int, h: Hero = eyes()) -> Array:
	var foes: Array = enc.monsters.groups[index].filter(func(m: Actor) -> bool: return m.in_fight())
	if foes.is_empty():
		return ["None of them is left."]
	return Lore.tells(sources[foes[0]] if sources.has(foes[0]) else Shape.new(foes[0].template), facts(index, h), party, h, -1, foes)


## A monster of a dungeon, as something one can look at.
class Shape:
	var species: Dictionary
	var level: int
	var aspect: String
	var hurt := 0.0


	func _init(t: Dictionary) -> void:
		species = Dungeon.species(t.key)
		level = t.level
		aspect = t.aspect


## The templates of all that have fallen.
func fallen() -> Array:
	return enc.monsters.actors().filter(func(m: Actor) -> bool: return not m.alive() or enc.was_tamed(m)).map(func(m: Actor) -> Dictionary: return m.template)


var happened: Array = []                 # events nobody has heard of yet, see ``Soundscape``
var _looked := {}                        # hero -> {kind: how often it has studied it in this fight}


## Who studied a group in this round learns from it.
func _learn(events: Array) -> Array:
	var out := []
	for e: FightEvent in events:
		if e.kind == "inspect" and e.actor is Hero:
			var t: Dictionary = enc.monsters.groups[e.amount][0].template
			var seen: Dictionary = _looked.get_or_add(e.actor, {})       # by kind: a second pack of the same shows nothing new either
			var lines: Variant = Knowing.look(e.actor, t.key, t.kinds, Knowing.STUDIED, seen.get(t.key, 0))
			seen[t.key] = seen.get(t.key, 0) + 1
			out += ["%s sees nothing new in them." % e.actor.name] if lines == null else lines
	return out


# --------------------------------------------------- for whom it is ----
## The index of the group of a foe, -1 for anybody else.
func place(who: Actor) -> int:
	return enc.monsters.groups.find_custom(func(g: Array) -> bool: return who in g)


## Why the hero whose turn it is cannot do this to somebody; "" when it can, null when it makes no sense at all.
func bars(verb: String, who: Actor) -> Variant:
	var h := party.members[current()]
	var o := options()
	if (verb in AT_FOES) != (who is Monster) and verb in AT_FOES + ["swap"]:
		return null
	var at := groups().find_custom(func(g: Dictionary) -> bool: return who in g.members)
	match verb:
		"fight", "berserk":
			var w: Variant = h.equipment.weapon
			if verb == "berserk" and not o.berserk:
				return null
			if w and w.ammo and h.shots_left() == 0:
				return "nothing left to shoot" + (", pick %s to switch the weapon" % h.name if o.equip else "")
			return "" if at in o.attack_groups else "too far away for %s" % (Words.a(w.name.to_lower()) if w else "bare hands")
		"inspect":
			return ""
		"breathe":
			return "" if o.breathe else null
		"exorcise":
			return null if not o.dispel else "" if "undead" in who.kinds else "not one of the undead"
		"tame":
			if at in o.tame and Beast.chance(h, who) > 0:        # another one of its pack may be worn down already
				return ""
			return null if Beast.tame_kind(who).is_empty() else "no room for one more beast" if enc.home.beast_room() <= enc.tamed.size() else "too wild, wear it down first"
		"swap":
			return null if who == h and not o.step and not o.swap else "" if who == h or who in o.swap else "stands in the same rank" if who.in_fight() else "has fallen"
	return "" if verb in verbs() else null


## The spells for a foe or a friend: [spell, why not or "", whom it reaches].
func spells_on(who: Actor) -> Array:
	var h := party.members[current()]
	var o := options()
	var out := []
	for s: Array in o.spells + o.far:
		var why: Variant = _suits(s[0], who, h)
		if why != null:
			if why == "" and who is Monster and s[0].target in Ranks.AIMED and Ranks.on:
				var at := groups().find_custom(func(g: Dictionary) -> bool: return who in g.members)
				why = "" if at in enc.aims(h, s[0]) else "too far away. " + Ranks.about(s[0])
			out.append([s[0], why, whom(s[0], who, s[1])])
	return out


## The things for a foe or a friend: [thing, why not or "", whom it reaches].
func things_on(who: Actor) -> Array:
	var h := party.members[current()]
	var o := options()
	var out := []
	for it: Dictionary in o.items + o.barred:
		var s: Dictionary = Rules.entry("spells", it.spell) if it.spell else {"target": "self" if it.effect == "barrier" else "ally", "kind": "", "key": ""}
		var why: Variant = _suits(s, who, h)
		if why != null:
			out.append([it, why if it in o.items else "beyond %s" % h.name, "the whole party" if it.effect == "barrier" else whom(s, who, Magic.item_power(h, it) if it.spell else 1)])
	return out


## "" if this kind of spell can be meant for somebody, null if not, or why not.
static func _suits(s: Dictionary, who: Actor, h: Hero) -> Variant:
	if Magic.hostile(s) != (who is Monster):
		return null
	if who is Monster:
		return ""
	if s.target != "ally":
		return "" if s.target == "party" or who == h else null
	if s.kind == "resurrect":
		return null if who.alive() else ""
	return "" if who.alive() else "has fallen"


## Everybody a spell can reach when it is meant for this one, in words.
func whom(s: Dictionary, who: Actor, power_: int) -> String:
	var n := reached(s, who).size()
	match s.target:
		"one", "ally": return ""
		"self": return "for %s alone" % party.members[current()].name
		"party": return "for the whole party"
		"groupN": return "hits up to %d of %d" % [mini(n, 2 + power_), n] if n > 1 else ""
		"all": return "hits all %d foes" % n if n > 1 else ""
	return "hits all %d of them" % n if n > 1 else ""


func reached(s: Dictionary, who: Actor) -> Array:
	match s.target:
		"one", "ally": return [who]
		"self": return [party.members[current()]]
		"party": return party.members.filter(func(h: Hero) -> bool: return h.in_fight())
		"all": return enc.monsters.standing()
	return group(place(who)).get("members", [])


# ------------------------------------------------------------- orders ----
## Gives the current member an order. ``what``: the key of a spell or a thing.
## ``who``: the foe or friend it is meant for, if one was picked.
func choose(verb: String, what: String = "", who: Actor = null) -> Array:
	var i := current()
	_picked = who
	if i < 0:
		return []
	if verb not in verbs():
		return ["%s cannot %s now." % [party.members[i].name, verb]]
	var o := options()
	var p := Pending.new()
	p.verb = verb
	p.label = verb.capitalize()
	p.ask = "group"
	p.groups = groups().map(func(g: Dictionary) -> int: return g.index)
	match verb:
		"parry", "hide":
			habits[i] = [verb, "", 1, null]
			return _accept(p.label, Order.of(Order.DEFEND if verb == "parry" else Order.HIDE))
		"lay":
			return _accept("Lay a formation", Order.of(Order.LAY))
		"run":
			return _accept("Run", Order.of(Order.FLEE))
		"fight", "berserk":                                 # the rules number the living groups, the nearest first
			p.groups = o.attack_groups.map(func(k: int) -> int: return p.groups[k])
		"spell":
			for s: Array in o.spells:
				if s[0].key == what:
					p.spell = s[0]
					p.max_power = s[1]
			if p.spell.is_empty():
				return ["That spell cannot be cast now."]
			p.label = p.spell.name
			var open := enc.aims(party.members[i], p.spell)
			p.groups = open.map(func(k: int) -> int: return p.groups[k])
			p.ask = "power"
		"use":
			for it: Dictionary in o.items:
				if it.key == what:
					p.item = it
			if p.item.is_empty():
				return ["That cannot be used now."]
			p.label = "Use " + p.item.name
			p.aim = Rules.entry("spells", p.item.spell).target if p.item.spell else "self" if p.item.effect == "barrier" else "ally"
			p.ask = ""
		"dispel":                                           # ``what``: the number in the list of options
			var x: Array = o.undo[clampi(int(what), 0, o.undo.size() - 1)]
			var order := Order.of(Order.UNDO)
			order.item = x[0]
			return _accept("Dispel " + x[0].name, order)
		"command":                                          # ``what``: the number in the list of options
			var c: Array = o.command[clampi(int(what), 0, o.command.size() - 1)]
			var order := Order.of(Order.COMMAND, c[0].of)
			order.command = c[1]
			return _accept("%s: %s" % [c[0].name, Bonds.called(c[1]).to_lower()], order)
		"tame":
			p.groups = o.tame.map(func(k: int) -> int: return p.groups[k])
		"swap":
			p.label = "Change places"
			p.ask = "ally"
			p.allies = o.swap
			p.free = o.step
			if who in o.swap:
				return _finish(p, who)
			pending = p
			return []
		"switch":
			for it: Dictionary in o.equip:
				if it.key == what:
					return _accept("Ready " + it.name, Order.equip(it))
			return _accept("Ready " + o.equip[0].name, Order.equip(o.equip[0]))      # the rules list the best spare weapon first
	return _ask(p)


func _ask(p: Pending) -> Array:
	if p.ask == "power":
		if p.max_power > 1:
			pending = p
			return []
		p.ask = ""
	if p.ask == "":
		var aim: String = p.aim if p.aim else p.spell.target if p.spell else "group"
		p.ask = "group" if aim in AT_GROUP else "ally" if aim == "ally" else "none"
	if p.ask == "group" and _picked is Monster and place(_picked) in p.groups:
		return _finish(p, place(_picked))
	if p.ask == "ally" and _picked is Hero and (p.allies.is_empty() or _picked in p.allies):
		return _finish(p, _picked)
	if p.ask == "group" and p.groups.size() == 1:
		return _finish(p, p.groups[0])
	if p.ask == "none" or p.groups.is_empty():
		return _finish(p, null)
	pending = p
	return []


func power(n: int) -> Array:
	var p := pending
	if p == null or p.ask != "power" or n < 1 or n > p.max_power:
		return []
	pending = null
	p.power = n
	p.ask = ""
	return _ask(p)


func target(index: int) -> Array:
	var p := pending
	if p == null or p.ask != "group" or index not in p.groups or group(index).is_empty():
		return []
	pending = null
	return _finish(p, index)


func ally(member: int) -> Array:
	var p := pending
	if p == null or p.ask != "ally" or member < 0 or member >= party.members.size() or (p.allies and party.members[member] not in p.allies):
		return []
	pending = null
	return _finish(p, party.members[member])


## Walks to a free place in another rank.
func step(rank_: int) -> Array:
	var p := pending
	if p == null or p.verb != "swap" or rank_ not in p.free:
		return []
	pending = null
	return _accept("To the " + Ranks.NAMES[rank_], Order.of(Order.STEP, rank_))


## ``at``: the index of a group, a hero, or null.
func _finish(p: Pending, at: Variant) -> Array:
	var label := p.label
	var s: Dictionary = p.spell if p.spell else Rules.entry("spells", p.item.spell) if p.item.get("spell") else {}
	if at == null and _picked is Monster and s.get("target", "") == "cloud":
		at = place(_picked)
	if p.verb not in ["use", "inspect", "swap", "tame"]:                                # nobody drinks a potion a round without being told
		habits[current()] = [p.verb, p.spell.key if p.spell else "", p.power, party.members.find(at) if at is Hero else at, _picked]
	if at is int:
		var g := group(at)
		label += (" " if p.verb == "inspect" else " at ") + g.one
		at = _picked if _picked in g.members else g.members[0]                                   # an actor names its group even after others have fallen
	elif at is Hero:
		label += (" with " if p.verb == "swap" else " on ") + at.name
	var o := Order.of({"berserk": Order.ATTACK, "fight": Order.ATTACK, "breathe": Order.BREATHE, "exorcise": Order.DISPEL, "inspect": Order.INSPECT, "swap": Order.SWAP, "tame": Order.TAME}.get(p.verb, Order.ATTACK), at)
	o.berserk = p.verb == "berserk"
	if p.verb == "spell":
		o = Order.cast(p.spell, p.power, at)
		if p.max_power > 1:
			label += " (%d)" % p.power
	elif p.verb == "use":
		o = Order.use(p.item, at)
	return _accept(label, o)


## Drops the open choice, or takes back the last order given.
func back() -> void:
	if pending:
		pending = null
	elif orders:
		orders.erase(orders.keys().max())


## Everyone who has no order yet does what they did last, or fights. Healers look for who needs it most.
func repeat() -> Array:
	var texts := []
	pending = null
	for _k in range(party.members.size() - orders.size()):
		var i := current()
		var habit: Array = habits.get(i, ["fight", "", 1, null])
		var verb: String = habit[0]
		var aim: Variant = habit[3]
		if verb == "spell":
			var s := Rules.entry("spells", habit[1])
			var hurt := range(party.members.size()).filter(func(k: int) -> bool: return party.members[k].alive() and party.members[k].hp < party.members[k].max_hp)
			if not options().spells.any(func(o: Array) -> bool: return o[0].key == s.key) or (s.kind == "heal" and hurt.is_empty()):
				verb = "fight"                              # out of points, or nobody to heal
			elif s.kind == "heal" and aim != null:
				aim = Records.smallest(hurt, func(k: int) -> float: return party.members[k].hp / float(party.members[k].max_hp))
		if verb not in verbs():
			verb = "fight" if "fight" in verbs() else "parry"
		var before: Actor = habit[4] if habit.size() > 4 else focus
		texts = choose(verb, habit[1], before if before is Monster and before.in_fight() else null)
		while pending:
			var p := pending
			match p.ask:
				"power": texts = power(mini(habit[2], p.max_power))
				"group": texts = target(aim if aim is int and aim in p.groups and group(aim) else p.groups[0])
				_: texts = ally(aim if aim != null else i)
		if orders.is_empty():                               # the round has been played
			break
	return texts


## Everyone who has no order yet runs.
func run_all() -> Array:
	var texts := []
	pending = null
	for _k in range(party.members.size() - orders.size()):
		texts = choose("run")
		if orders.is_empty():
			break
	return texts


func _accept(label: String, order: Order) -> Array:
	orders[current()] = [label, order]
	return [] if current() >= 0 else play()


## Plays the round with the orders given so far.
func play() -> Array:
	var texts := []
	for _k in range(50):
		var given := {}
		for i: int in orders:
			given[party.members[i]] = orders[i][1]
		orders = {}
		pending = null
		var events := enc.play(given)
		happened.append_array(events)
		texts.append_array(told(events))
		texts.append_array(_learn(events))
		if state() != ONGOING or current() >= 0:
			break
		texts.append("Nobody in the party can act.")
	if state() != ONGOING:                                  # who has changed places keeps the new one
		if enc.swaps:
			party.settle()
			enc.swaps = []
		habits = {}
	return texts


## The rank a member stands in now, from 0 for the front.
func rank(h: Hero) -> int:
	return enc.rank_of(h)


## The numbers of the members as they stand, front first, the fallen where they lie.
func standing() -> Array:
	return enc.heroes.actors().filter(func(m: Actor) -> bool: return m is Hero).map(func(m: Hero) -> int: return party.members.find(m))


static func told(events: Array) -> Array:
	return events.filter(func(e: FightEvent) -> bool: return e.text and e.kind != "skill").map(func(e: FightEvent) -> String: return e.text)


# -------------------------------------------------------------- after ----
## What a won fight brought in, a line each.
func spoils() -> Array:
	if state() != WON:
		return []
	var lines := ["%d experience each%s." % [enc.xp_each, ", %d gold" % enc.gold if enc.gold else ""]]
	for b: Beast in enc.joined:
		lines.append("Tamed: %s." % b.words())
	for l: Array in enc.loot:
		lines.append("%s: %s%s" % [l[2].name if l[2] else "No room for", l[0].name, " x%d" % l[1] if l[1] > 1 else ""])
	return lines


## The creatures of the land that are no more.
func slain() -> Array:
	return sources.keys().filter(func(m: Monster) -> bool: return not m.alive() or enc.was_tamed(m)).map(func(m: Monster) -> Variant: return sources[m])


## [creature, how badly it is hurt from 0 to 1, whether it goes after the party] of those that live.
func survivors() -> Array:
	return sources.keys().filter(func(m: Monster) -> bool: return m.alive() and not enc.was_tamed(m)).map(func(m: Monster) -> Array:
		return [sources[m], 1 - m.hp / float(m.max_hp), state() == FLED and enc.would_follow(m)])
