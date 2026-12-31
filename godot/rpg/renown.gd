class_name Renown
extends Reputation
## Reputation in the Godot game: every hero has a name of their own, and one of them speaks for the party.
##
## Only deeds are stored, with the hero who did them: how much, when, and how long they are remembered. A small deed is forgotten within weeks, a great
## one after years, and some never. Everything else is worked out when it is needed: what a people hears of its places and sects, what its friends and
## foes make of that, what a sect thinks of the friends of its rival. Heroes join sects and organizations alone.
##
##     rep.speaks = hero; rep.parts("site", site) -> [[what, how much], ...]; rep.paid(quest)

const MEMORY := [[3, 20], [8, 60], [15, 120], [25, 360]]      # a deed of less than so many points is forgotten after so many days ...
const LONG := 1080                                  # ... and a greater one after three years
const FOREVER := -1
const QUESTS := {"letter": 5, "ore": 6, "plants": 6, "fetch": 6, "stray": 6, "cull": 8, "hunt": 10, "relic": 12, "rescue": 12, "clear": 15}
const LIFE_SAVED := ["rescue"]                      # nobody forgets who brought them home
const OWNED := 0.5                                  # share of a name with a sect that counts in its territory
const COMPANION := -5.0                             # for each companion of a people that is hated here; 0 turns it off
const TALK := 0.1                                   # with Diplomacy at 100 prices are so much better ...
const TELLS := 0.25                                 # ... good deeds count so much more, and bad ones less
const TALKS := 3                                    # lessons in Diplomacy for a quest that is paid
const PAY := 5                                      # gold a week for each rank and level of a member

var sects: Sects
var speaks: Hero = null                             # who was chosen to speak; see ``speaker``


func _init(world: World, guards_: Guards, who: Party) -> void:
	super(world, guards_, who)
	sects = Sects.new(world)
	guards.heard = func(_s: Records.Site, _b: float) -> void: pass
	guards.renown = self
	if guards.keeps:
		guards.keeps.heard = guards.heard
		guards.keeps.renown = self


func heroes() -> Array:
	return party.members.filter(func(m: Hero) -> bool: return m.alive() and not m is Beast)


func speaker() -> Hero:
	if speaks and speaks.alive() and speaks in party.members:
		return speaks
	var up := heroes()
	return up[0] if up else Party.handy(party.members)[0]


# -------------------------------------------------------------- deeds ----
static func lasts(size: float) -> int:
	for row: Array in MEMORY:
		if absf(size) < row[0]:
			return row[1]
	return LONG


## What is left of a deed [size, minute, days it is remembered].
func _left(d: Array) -> float:
	return float(d[0]) if d[2] == FOREVER else d[0] * clampf(1 - (now.call() - d[1]) / (1440.0 * d[2]), 0.0, 1.0)


## What a hero has earned with a group: "people:elf", "site:12", "faction:cloud_sword" or "quarter:12".
func earned(h: Hero, group: String) -> float:
	var sum := 0.0
	for d: Array in h.renown.get("deeds", {}).get(group, []):
		sum += _left(d)
	return _bound(sum)


## [what never fades, days until the rest is forgotten]
func memory(h: Hero, group: String) -> Array:
	var stays := 0.0
	var days := 0
	for d: Array in h.renown.get("deeds", {}).get(group, []):
		if d[2] == FOREVER:
			stays += d[0]
		else:
			days = maxi(days, ceili(d[2] - (now.call() - d[1]) / 1440.0))
	return [stays, days]


func _write(h: Hero, group: String, by: float, forever: bool) -> void:
	var minute: int = now.call()
	var days := FOREVER if forever else lasts(by)
	var all: Array = h.renown.get_or_add("deeds", {}).get_or_add(group, []).filter(func(d: Array) -> bool: return absf(_left(d)) >= 0.05)
	for d: Array in all:                                    # the small change of one day is one deed
		if d[2] == days and (forever or minute - d[1] < 1440) and signf(d[0]) == signf(by):
			d[0] = clampf(d[0] + by, -100, 100)
			h.renown.deeds[group] = all
			return
	h.renown.deeds[group] = all + [[by, minute, days]]


## Some heroes have done something for a group, or against it. One line tells what that means for the one who speaks.
func earn(group: String, by: float, who: Array = heroes(), forever: bool = false) -> void:
	if who.is_empty() or by == 0:
		return
	var teller: Hero = speaker() if speaker() in who else who[0]
	var outer := _moved == null
	if outer:
		_moved = {"teller": teller, "before": _all(teller)}
	_look(_moved.before, _moved.teller, group)
	by *= 1 + signf(by) * TELLS * speaker().skill("diplomacy") / 100.0
	for h: Hero in who:
		_write(h, group, by, forever)
	if not outer:
		return
	_settle_up()


## Everybody of the party has had this name from the beginning; nobody tells of it.
func grant(group: String, by: float) -> void:
	for h: Hero in heroes():
		_write(h, group, by, true)


func _settle_up() -> void:
	var h: Hero = _moved.teller
	var before: Dictionary = _moved.before
	var after := _all(h)
	_moved = null
	var shown := []
	for called: String in after:
		var by := Rules.rounded(after[called] - before.get(called, after[called]))
		if by:
			shown.append("%s %+d" % [Words.upper(called), by])
	if shown:
		news.append("Reputation of %s: %s." % [h.name, ", ".join(shown)])
	_expel()


## A group without a line of its own is looked at before the deed.
func _look(before: Dictionary, h: Hero, group: String) -> void:
	var id := group.get_slice(":", 1)
	match group.get_slice(":", 0):
		"site": before.get_or_add(w.sites[int(id)].name, _site(h, w.sites[int(id)]))
		"quarter": before.get_or_add("half people of " + w.sites[int(id)].name, _quarter(h, w.sites[int(id)]))
		"faction":
			before.get_or_add(about(id).name, _faction(h, id))
			if about(id).rival:
				before.get_or_add(about(about(id).rival).name, _faction(h, about(id).rival))


## Every standing of a hero that has a line of its own, by name: groups with deeds, all peoples, and the sects concerned.
func _all(h: Hero) -> Dictionary:
	var out := {}
	for p: String in known_peoples():
		out[name_of(p)] = _people(h, p)
	for f: Dictionary in all_factions():
		if h.renown.get("deeds", {}).has("faction:" + f.key) or (f.rival and h.renown.get("deeds", {}).has("faction:" + f.rival)):
			out[f.name] = _faction(h, f.key)
	for s: Records.Site in places(h):
		out[s.name] = _site(h, s)
	for s: Records.Site in places(h, "quarter:"):
		out["half people of " + s.name] = _quarter(h, s)
	return out


## The places a hero has a name in.
func places(h: Hero, kind: String = "site:") -> Array:
	return h.renown.get("deeds", {}).keys().filter(func(g: String) -> bool: return g.begins_with(kind) and absf(earned(h, g)) >= 0.05).map(func(g: String) -> Records.Site: return w.sites[int(g.get_slice(":", 1))])


# ---------------------------------------------------------- standings ----
## What a people has heard of a hero from its own: deeds for itself, and a share of those for its places, sects and organizations.
func heard(h: Hero, who: String) -> float:
	var own := 0.0
	var told := 0.0
	for g: String in h.renown.get("deeds", {}):
		var id := g.get_slice(":", 1)
		match g.get_slice(":", 0):
			"people": own += earned(h, g) if id == who else 0.0
			"faction": told += earned(h, g) if about(id).people == who else 0.0
			"quarter": told += earned(h, g) if who == HALF else 0.0
			"site": told += earned(h, g) if Towns.people_of(w.sites[int(id)].race) == who else 0.0
	return _bound(own + TOLD * told)


## What friends and foes of a people make of a hero's name with others.
func echoed(h: Hero, who: String) -> float:
	var sum := 0.0
	var all: Dictionary = Rules.table("echo")
	for from: String in all:
		for e: Array in all[from]:
			sum += heard(h, from) * e[1] if e[0] == who else 0.0
	return clampf(sum, -ASIDE, ASIDE)


func birth(h: Hero, who: String, fair: bool = false) -> float:
	var own := Towns.people_of(h.race)
	var likes: float = Rules.table("regard").get("%s|%s" % [who, own], 10 if own == who else 0) * (Towns.FAIR if fair and own == HALF else 1.0)
	return likes * (1 - TRUST * _perk(h, "trust")) if likes < 0 else likes


## Companions of a people that is hated here.
func company(h: Hero, who: String) -> float:
	return COMPANION * heroes().filter(func(m: Hero) -> bool: return m != h and birth(m, who) < 0).size()


func _people(h: Hero, who: String) -> float:
	return _bound(birth(h, who) + company(h, who) + heard(h, who) + echoed(h, who))


func _lord(h: Hero, site: Records.Site) -> float:
	return OWNED * earned(h, "faction:" + sects.owner(site)) if sects.owner(site) else 0.0


func _base(h: Hero, site: Records.Site) -> float:
	if site.race == "":
		return _lord(h, site)
	var own := Towns.people_of(site.race)
	return _bound(birth(h, own, site.quarter == "fair" and own != HALF) + company(h, own) + heard(h, own) + echoed(h, own) + _lord(h, site))


func _site(h: Hero, site: Records.Site) -> float:
	return _bound(_base(h, site) + earned(h, "site:%d" % site.id))


func _quarter(h: Hero, site: Records.Site) -> float:
	return _bound(_people(h, HALF) + earned(h, "quarter:%d" % site.id))


func _faction(h: Hero, key: String) -> float:
	return _bound(_people(h, about(key).people) + _own(h, key))


func _own(h: Hero, key: String) -> float:
	return earned(h, "faction:" + key) + (RIVAL * earned(h, "faction:" + about(key).rival) if about(key).rival else 0.0)


## The sum behind a standing of the speaker: [[what, how much], ...]. ``kind``: "people", "faction", "site" or "quarter".
func parts(kind: String, what: Variant, h: Hero = speaker()) -> Array:
	var who: String = what if kind == "people" else about(what).people if kind == "faction" else HALF if kind == "quarter" else Towns.people_of(what.race)
	var out := []
	match kind:
		"faction":
			out.append(["Earned with it", earned(h, "faction:" + what)])
			if about(what).rival:
				out.append(["Friend or foe of its rival, the %s" % about(about(what).rival).name, RIVAL * earned(h, "faction:" + about(what).rival)])
		"site", "quarter":
			out.append(["Earned here", earned(h, "%s:%d" % [kind, what.id])])
			if kind == "site" and sects.owner(what):
				out.append(["The place belongs to the %s" % about(sects.owner(what)).name, _lord(h, what)])
	out.append(["Birth", birth(h, who, kind == "site" and what.quarter == "fair" and who != HALF)])
	out.append(["Companions whom they do not like", company(h, who)])
	out.append(["Heard from their own", heard(h, who)])
	out.append(["Heard from friends and foes", echoed(h, who)])
	return out.filter(func(p: Array) -> bool: return absf(p[1]) >= 0.5)


func born(who: String, fair: bool = false) -> float:
	return birth(speaker(), who, fair)


func blood(who: String, fair: bool = false) -> float:
	return birth(speaker(), who, fair)


func people(who: String) -> float:
	return _people(speaker(), who)


func regard_in(site: Records.Site) -> float:
	return _base(speaker(), site)


func quarter(site: Records.Site) -> float:
	return _quarter(speaker(), site)


func faction(key: String) -> float:
	return _faction(speaker(), key)


func terms(site: Records.Site, kind: String, shop: Shop = null) -> Array:
	var out := super(site, kind, shop)
	var talk := TALK * speaker().skill("diplomacy") / 100.0
	return [maxf(Towns.CHEAPEST, out[0] * (1 - talk)), minf(Towns.PAYS_MOST, out[1] * (1 + talk))]


# ------------------------------------------------------- sect homes ----
func halls(site: Records.Site) -> Array:
	var out: Array = super(site)
	var lord := sects.owner(site)
	return [lord] + out if lord and lord not in out and Towns.tier_of(site) > 0 else out


## Why the home of a sect lets the party in no further than the hall at its gate, or "".
func barred(site: Records.Site) -> String:
	var key := sects.home_of(site)
	if key not in Sects.SECLUDED or heroes().any(func(m: Hero) -> bool: return rank(key, m) >= Sects.GUESTS):
		return ""
	var guests := rank_name(key, Sects.GUESTS)
	var in_ := heroes().filter(func(m: Hero) -> bool: return rank(key, m) > 0)
	if in_:
		return "%s is the home of the %s. As %s, %s may use its hall, but bring no guests. That takes the rank of %s." % [site.name, about(key).name, Words.a(rank_name(key, rank(key, in_[0]))), in_[0].name, guests]
	return "%s is the home of the %s, which lets nobody in but members and the guests of %s. Only the hall at the gate receives strangers." % [site.name, about(key).name, Words.a(guests)]


func refusal(site: Records.Site, shop: Shop = null) -> String:
	var why := barred(site)
	return why if why else super(site, shop)


# ------------------------------------------------------ what happened ----
func change_faction(key: String, by: float, who: Array = heroes()) -> void:
	earn("faction:" + key, by, who)


func change_quarter(site: Records.Site, by: float) -> void:
	earn("quarter:%d" % site.id, by)


## Members who are present. Without any, whoever speaks has done the work in the party's name.
func workers(key: String) -> Array:
	var own := heroes().filter(func(m: Hero) -> bool: return rank(key, m) > 0)
	return own if own else [speaker()]


func paid(q: QuestBook.Quest) -> void:
	if heroes().is_empty():
		return
	var h: Hero = speaker() if q.faction == "" or speaker() in workers(q.faction) else workers(q.faction)[0]
	_moved = {"teller": h, "before": _all(h)}
	var size: float = QUESTS.get(q.kind, Guards.HELPED)
	var forever := q.kind in LIFE_SAVED
	if q.faction:
		for m: Hero in workers(q.faction):
			for book: Array in [["worked", _of(m, "worked").get(q.faction, 0) + 1], ["wages", week()]]:
				_of(m, book[0])[q.faction] = book[1]
		change_faction(q.faction, TASK, workers(q.faction))
		if Guards.full(w.sites[q.giver]):
			earn("site:%d" % q.giver, TASK_TOWN)
	elif q.people and Towns.people_of(q.people) == HALF:
		earn("quarter:%d" % q.payer, size, heroes(), forever)
	elif Guards.full(w.sites[q.payer]):
		earn("site:%d" % q.payer, size, heroes(), forever)
	_settle_up()
	if speaker().use_skill("diplomacy", w.rng(["talk", now.call(), q.id]), TALKS):
		news.append("%s has learnt something about Diplomacy: %d." % [speaker().name, speaker().skill("diplomacy")])


func lost(q: QuestBook.Quest) -> void:
	if q.faction:
		change_faction(q.faction, FAILED, workers(q.faction))


# --------------------------------------------------------- membership ----
static func _of(h: Hero, what: String) -> Dictionary:
	return h.renown.get_or_add(what, {})


func _plain(key: String) -> float:
	return _name(speaker(), key)


## What a sect goes by when it takes somebody in or casts them out: companions do not matter for that, nor what envoys have smoothed over.
func _name(h: Hero, key: String) -> float:
	var who: String = about(key).people
	var own := Towns.people_of(h.race)
	return _bound(Rules.table("regard").get("%s|%s" % [who, own], 10 if own == who else 0) + heard(h, who) + echoed(h, who) + _own(h, key))


## A rank that was reached stays, even when the deeds behind it are forgotten. Only who falls out with the sect loses it.
func rank(key: String, who: Hero = null) -> int:
	var h := who if who else speaker()
	var held: Array = h.renown.get("joined", {}).get(about(key).kind, ["", 0])
	if held[0] != key:
		return 0
	while held[1] < RANKS.size() and h.level >= RANKS[held[1]][1] and _name(h, key) >= RANKS[held[1]][0]:
		held[1] += 1
		news.append("%s is %s of the %s now." % [h.name, rank_name(key, held[1]), about(key).name])
	return held[1]


func _perk(h: Hero, perk: String) -> int:
	var n := 0
	for held: Array in h.renown.get("joined", {}).values():
		n += held[1] if about(held[0]).perk == perk else 0
	return n


func perk_rank(perk: String) -> int:
	return _perk(speaker(), perk)


func bounty(q: QuestBook.Quest) -> int:
	var held: Array = speaker().renown.get("joined", {}).values()
	var ranks := 0
	for k: Array in held:
		ranks += k[1] if about(k[0]).perk == "bounty" and q.kind in about(k[0]).work else 0
	return Rules.rounded(q.gold * PERK * ranks)


func obstacle(key: String) -> String:
	var h := speaker()
	var f := about(key)
	var held: Array = h.renown.get("joined", {}).get(f.kind, [""])
	if held[0] == key:
		return "%s is a member." % h.name
	if held[0]:
		return "%s already belongs to the %s." % [h.name, about(held[0]).name]
	if h.level < Sects.TAKES.get(key, 1):
		return "It takes nobody below level %d." % Sects.TAKES[key]
	return "It takes a standing of %d to join, and %s has %d. Work for the hall raises it." % [JOIN, h.name, Rules.rounded(_name(h, key))] if _name(h, key) < JOIN else ""


func join(key: String) -> bool:
	if obstacle(key):
		return false
	var h := speaker()
	var f := about(key)
	_of(h, "joined")[f.kind] = [key, 1]
	news.append("%s joins the %s. The rank is %s." % [h.name, f.name, rank_name(key, 1)])
	if f.rival:
		change_faction(f.rival, JOINED_RIVAL, [h])
	return true


func leave(key: String) -> void:
	var h := speaker()
	if rank(key, h):
		_of(h, "joined").erase(about(key).kind)
		news.append("%s leaves the %s." % [h.name, about(key).name])
		change_faction(key, LEFT, [h])


func _expel() -> void:
	for h: Hero in heroes():
		for kind: String in h.renown.get("joined", {}).keys():
			var key: String = h.renown.joined[kind][0]
			if _name(h, key) < 0:
				news.append("The %s casts %s out." % [about(key).name, h.name])
				h.renown.joined.erase(kind)


func wage(key: String) -> int:
	var h := speaker()
	return PAY * rank(key, h) * h.level if rank(key, h) and _of(h, "wages").has(key) and _of(h, "last_wage").get(key, -1) < week() else 0


func take_wage(key: String) -> int:
	var gold := wage(key)
	if gold:
		var h := speaker()
		h.gold += gold
		_of(h, "last_wage")[key] = week()
		_of(h, "wages").erase(key)
		news.append("The %s pays %s a wage of %d gold." % [about(key).name, h.name, gold])
	return gold


# --------------------------------------------------------------- save ----
## The deeds are kept with the heroes.
func to_dict() -> Dictionary:
	return {"speaks": party.members.find(speaks)}


func load_from(d: Dictionary) -> void:
	var k := int(d.get("speaks", -1))
	speaks = party.members[k] if k >= 0 and k < party.members.size() else null
