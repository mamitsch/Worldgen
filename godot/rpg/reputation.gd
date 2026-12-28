class_name Reputation
extends RefCounted
## What the world thinks of the party: peoples, settlements, sects and organizations. See ``worldgen/play/reputation.py``.
##
## Every standing runs from -100 to 100 and has two parts: birth (peoples like or dislike each other) and deeds. A deed for a place or a faction is
## told among its people for a part of its worth; friends of that people like it, foes resent it. Prices follow the standing, and at -50 nobody serves
## the party. A bad name fades with time. The party can join one sect and one organization; its rank there gives a benefit and a wage.
##
##     rep.paid(quest); rep.join("cloud_sword"); for line in rep.read_news(): ...

const HALF := "half"
const TOLD := 0.3                           # share of a deed for a place or a faction that its people credits
const ASIDE := 40.0                         # side effects alone move no standing beyond this, either way
const FADES := 0.25                         # a day, with a people or a faction
const QUARTER_FADES := 1.0
const TASK := 6                             # for work done for a faction ...
const TASK_TOWN := 3                        # ... and with the town whose hall gave it
const FAILED := -5
const RIVAL := -0.5                         # share of a deed for a faction that its rival takes amiss
const JOIN := 25                            # standing it takes to join
const RANKS := [[0, 1], [50, 8], [75, 16], [95, 25]]      # [standing, party level] of each rank
const JOINED_RIVAL := -20
const LEFT := -30
const PERK := 0.05                          # benefit for each rank ...
const TRUST := 0.15                         # ... and the share of bad blood that is forgiven
const WAGE := 20                            # gold for each rank and party level, for a week with work done
const HALLS := [0, 1, 1, 2]                 # by the tier of a settlement; a capital has one more
const WEEK := 7 * 1440
const CHEAPER := {"inn": "inns", "temple": "temples", "school": "lessons", "general": "general stores", "weapons": "weaponsmiths", "armor": "armourers",
	"alchemist": "alchemists", "magic": "talisman pavilions"}
const WORK := {"hunt": "hunts", "cull": "thinning out monsters", "letter": "letters", "relic": "lost relics", "clear": "clearing dungeons", "fetch": "monster parts",
	"ore": "ore", "plants": "plants"}

var w: World
var guards: Guards
var party: Party
var now := func() -> int: return 0          # the minute it is
var peoples := {}                           # deeds, by people ...
var factions := {}                          # ... by faction ...
var quarters := {}                          # ... and in the half people quarter of a settlement
var joined := {}                            # "sect" or "organization" -> the one the party belongs to
var worked := {}                            # faction -> pieces of work done
var wages := {}                             # faction -> week for which the wage is earned and not paid
var last_wage := {}
var seen := 0
var news: Array = []
var _there := {}
var _moved: Variant = null                  # while a deed is worked out: name -> change
var _halls := {}


func _init(world: World, guards_: Guards, who: Party) -> void:
	w = world
	guards = guards_
	party = who
	for p: String in [HALF, "human", "dwarf", "elf", "yao"]:
		_there[p] = true
	for s: Records.Site in w.sites:
		if s.race and Towns.tier_of(s) > 0:
			_there[Towns.people_of(s.race)] = true
	guards.regard = regard_in
	guards.heard = _heard
	if guards.keeps:
		guards.keeps.regard = regard_in
		guards.keeps.heard = _heard


static func all_factions() -> Array:
	return Rules.table("factions")


static func about(key: String) -> Dictionary:
	return Rules.entry("factions", key)


static func is_faction(key: String) -> bool:
	return all_factions().any(func(f: Dictionary) -> bool: return f.key == key)


static func name_of(people_: String) -> String:
	if people_ == HALF:
		return "half people"
	return Rules.table("people_names").get(people_, people_.capitalize())


# ------------------------------------------------------------- halls ----
## The factions that keep a hall in a settlement. Follows from the world: each settles where its people live, never beside its rival.
func halls(site: Records.Site) -> Array:
	if _halls.is_empty():
		_settle()
	return _halls.get(site.id, [])


func halls_of(key: String) -> Array:
	return w.sites.filter(func(s: Records.Site) -> bool: return key in halls(s))


func _settle() -> void:
	var places := w.sites.filter(func(s: Records.Site) -> bool: return s.kind != "stronghold" and Towns.tier_of(s) > 0)
	var homes := places.filter(func(s: Records.Site) -> bool: return Towns.tier_of(s) >= Towns.TOWN)
	if homes.size() < all_factions().size() / 2:            # a world with few towns: its villages have halls, too
		homes += places.filter(func(s: Records.Site) -> bool: return Towns.tier_of(s) == Towns.VILLAGE)
	var rng := w.rng(["faction-halls"])
	var count := {}
	_halls = {-1: []}
	for s: Records.Site in Records.ordered(homes, func(h: Records.Site) -> Array: return [-Towns.tier_of(h), h.id]):
		for _k in range(HALLS[Towns.tier_of(s)] + int(s.kind == "capital" and Towns.tier_of(s) >= Towns.TOWN)):
			var keys := []
			var fits := []
			for f: Dictionary in all_factions():
				var pull: float = _pull(f, s) / (1 + count.get(f.key, 0))
				if pull > 0:
					keys.append(f.key)
					fits.append(pull)
			if keys.is_empty():
				break
			var key: String = rng.weighted(keys, fits)
			_halls.get_or_add(s.id, []).append(key)
			count[key] = count.get(key, 0) + 1
	for f: Dictionary in all_factions():                    # those nobody has drawn
		if count.get(f.key, 0) or homes.is_empty():
			continue
		var best: Records.Site = Records.largest(homes, func(s: Records.Site) -> Array: return [_pull(f, s), -_halls.get(s.id, []).size(), Towns.tier_of(s), -s.id])
		if _pull(f, best) > 0:
			_halls.get_or_add(best.id, []).append(f.key)


## How well a faction fits a place, 0 where it cannot be.
func _pull(f: Dictionary, s: Records.Site) -> float:
	var here: Array = _halls.get(s.id, [])
	if f.key in here or (f.rival and f.rival in here):
		return 0.0
	var own := Towns.people_of(s.race)
	if own == f.people:
		return 4.0
	var of := 0
	var everybody := 0
	for r: String in s.residents:
		everybody += s.residents[r]
		of += s.residents[r] if Towns.people_of(r) == f.people else 0
	if of:
		return 1.0 + 3.0 * (of / float(maxi(1, everybody)))
	var likes: float = Rules.table("regard").get("%s|%s" % [own, f.people], 0)
	return 0.0 if likes <= -40 else 0.5 if f.people == HALF else 0.4 + likes / 50 if likes >= 0 else 0.15


# --------------------------------------------------------- standings ----
func born(people_: String, fair: bool = false) -> float:
	return Towns.born(people_, party, fair) if Party.handy(party.members) else 0.0


## The same after what the envoys of a faction have done about it.
func blood(people_: String, fair: bool = false) -> float:
	var likes := born(people_, fair)
	return likes * (1 - TRUST * perk_rank("trust")) if likes < 0 else likes


func people(people_: String) -> float:
	_fade()
	return _bound(blood(people_) + peoples.get(people_, 0.0))


## What the people of a settlement brings to its standing.
func regard_in(site: Records.Site) -> float:
	if site.race == "":
		return 0.0
	_fade()
	var own := Towns.people_of(site.race)
	return _bound(blood(own, site.quarter == "fair" and own != HALF) + peoples.get(own, 0.0))


func quarter(site: Records.Site) -> float:
	return _bound(people(HALF) + quarters.get(site.id, 0.0))


func faction(key: String) -> float:
	return _bound(people(about(key).people) + factions.get(key, 0.0))


## A shop of half people in a town of others?
static func in_quarter(site: Records.Site, shop: Shop) -> bool:
	return shop != null and shop.quarter != "" and Towns.people_of(site.race) != HALF


func with_service(site: Records.Site, shop: Shop = null) -> float:
	return quarter(site) if in_quarter(site, shop) else float(guards.standing(site))


## Why this service is closed to the party, or "".
func refusal(site: Records.Site, shop: Shop = null) -> String:
	if not in_quarter(site, shop):
		return guards.refusal(site)
	return "" if quarter(site) > Towns.CLOSED else "The half people of %s want nothing to do with the party. Work for them may mend that." % site.name


## [factor on prices, factor on what it pays] for "inn", "temple", "school" or the kind of a shop, benefits included.
func terms(site: Records.Site, kind: String, shop: Shop = null) -> Array:
	var s := with_service(site, shop)
	var buy := (1 - s * (Towns.DEARER if s < 0 else Towns.CHEAPER)) * (1 - PERK * perk_rank(kind))
	var sell := (1 + s * (Towns.PAYS_LESS if s < 0 else Towns.PAYS_MORE)) * (1 + PERK * perk_rank("sell"))
	return [maxf(Towns.CHEAPEST, buy), minf(Towns.PAYS_MOST, sell)]


## Factor on the tolls of array stones.
func toll() -> float:
	return 1 - PERK * perk_rank("stone")


## Gold a member gets on top for a quest of this kind.
func bounty(q: QuestBook.Quest) -> int:
	var ranks := 0
	for k: String in joined.values():
		ranks += rank(k) if about(k).perk == "bounty" and q.kind in about(k).work else 0
	return Rules.rounded(q.gold * PERK * ranks)


# ------------------------------------------------------------- deeds ----
func _begin() -> bool:
	if _moved != null:
		return false
	_moved = {}
	return true


## Tells all the changes one deed made in one line. Deeds within deeds join the outer one.
func _end(outer: bool) -> void:
	if not outer:
		return
	var shown: Array = _moved.keys().filter(func(n: String) -> bool: return absf(_moved[n]) >= 0.5).map(func(n: String) -> String: return "%s %+d" % [Words.upper(n), Rules.rounded(_moved[n])])
	_moved = null
	if shown:
		news.append("Reputation: %s." % ", ".join(shown))


func _note(called: String, by: float) -> void:
	if _moved != null:
		_moved[called] = _moved.get(called, 0.0) + by


func _heard(site: Records.Site, by: float) -> void:
	var outer := _begin()
	_note(site.name, by)
	if site.race:
		_tell_people(Towns.people_of(site.race), by * TOLD)
	_end(outer)


func _tell_people(who: String, by: float) -> void:
	var before: float = peoples.get(who, 0.0)
	peoples[who] = _bound(before + by)
	_note(name_of(who), peoples[who] - before)
	for e: Array in Rules.table("echo").get(who, []):
		if _there.has(e[0]):
			_aside(peoples, e[0], by * e[1], name_of(e[0]))


func _aside(book: Dictionary, key: String, by: float, called: String) -> void:
	var before: float = book.get(key, 0.0)
	book[key] = maxf(before + by, minf(before, -ASIDE)) if by < 0 else minf(before + by, maxf(before, ASIDE))
	_note(called, book[key] - before)


## The party has pleased or angered a faction; its people and its rival hear of it.
func change_faction(key: String, by: float) -> void:
	var f := about(key)
	var outer := _begin()
	_fade()
	var before: float = factions.get(key, 0.0)
	factions[key] = _bound(before + by)
	_note(f.name, factions[key] - before)
	if f.rival:
		_aside(factions, f.rival, by * RIVAL, about(f.rival).name)
	_tell_people(f.people, by * TOLD)
	_end(outer)
	_expel()


func change_quarter(site: Records.Site, by: float) -> void:
	var outer := _begin()
	_fade()
	var before: float = quarters.get(site.id, 0.0)
	quarters[site.id] = _bound(before + by)
	_note("half people of " + site.name, quarters[site.id] - before)
	_tell_people(HALF, by * TOLD)
	_end(outer)


## A quest has been done and paid.
func paid(q: QuestBook.Quest) -> void:
	var outer := _begin()
	if q.faction:
		worked[q.faction] = worked.get(q.faction, 0) + 1
		wages[q.faction] = week()
		change_faction(q.faction, TASK)
		if Guards.full(w.sites[q.giver]):
			guards.change(w.sites[q.giver], TASK_TOWN)
	elif q.people and Towns.people_of(q.people) == HALF:
		change_quarter(w.sites[q.payer], Guards.HELPED)
	else:
		guards.helped(w.sites[q.payer])
	_end(outer)


## Work for a faction was given up or came too late.
func lost(q: QuestBook.Quest) -> void:
	if q.faction:
		change_faction(q.faction, FAILED)


# -------------------------------------------------------- membership ----
func week() -> int:
	return now.call() / WEEK


func level() -> float:
	var alive := party.members.filter(func(m: Hero) -> bool: return m.alive())
	var sum := 0
	for m: Hero in alive:
		sum += m.level
	return sum / float(alive.size()) if alive else 1.0


## 1 .. 4 for a member, 0 for everybody else. It follows standing and level, up and down.
func rank(key: String, _who: Hero = null) -> int:
	if key not in joined.values():
		return 0
	var s := _plain(key)                                    # without "trust", which would ask for this very rank
	var n := 1
	for r: Array in RANKS.slice(1):
		n += int(s >= r[0] and level() >= r[1])
	return n


func _plain(key: String) -> float:
	var who: String = about(key).people
	return _bound(_bound(born(who) + peoples.get(who, 0.0)) + factions.get(key, 0.0))


## The rank in a joined faction that gives this benefit, else 0.
func perk_rank(perk: String) -> int:
	var n := 0
	for k: String in joined.values():
		n += rank(k) if about(k).perk == perk else 0
	return n


static func rank_name(key: String, n: int) -> String:
	return Rules.table("faction_ranks")[about(key).kind][n - 1] if n else ""


func title(key: String) -> String:
	return rank_name(key, rank(key))


## Why the party cannot join now, or "".
func obstacle(key: String) -> String:
	var f := about(key)
	if key in joined.values():
		return "The party is a member."
	if joined.has(f.kind):
		return "The party already belongs to the %s." % about(joined[f.kind]).name
	return "It takes a standing of %d to join. Work for the hall raises it." % JOIN if _plain(key) < JOIN else ""


func join(key: String) -> bool:
	if obstacle(key):
		return false
	var f := about(key)
	joined[f.kind] = key
	news.append("The party joins the %s. Its rank is %s." % [f.name, title(key)])
	if f.rival:
		var outer := _begin()
		_aside(factions, f.rival, JOINED_RIVAL, about(f.rival).name)
		_end(outer)
		_expel()
	return true


func leave(key: String) -> void:
	if joined.get(about(key).kind) == key:
		joined.erase(about(key).kind)
		news.append("The party leaves the %s." % about(key).name)
		change_faction(key, LEFT)


func _expel() -> void:
	for kind: String in joined.keys():
		if _plain(joined[kind]) < 0:
			news.append("The %s casts the party out." % about(joined[kind]).name)
			joined.erase(kind)


## Gold that waits for a member at a hall: one wage a week, if it has worked since the last.
func wage(key: String) -> int:
	return Rules.rounded(WAGE * rank(key) * level()) if rank(key) and wages.has(key) and last_wage.get(key, -1) < week() else 0


func take_wage(key: String) -> int:
	var gold := wage(key)
	if gold:
		Purse.give(party, gold)
		last_wage[key] = week()
		wages.erase(key)
		news.append("The %s pays the party a wage of %d gold." % [about(key).name, gold])
	return gold


## What a rank gives, in words. Without one: that of the party, or of the first rank for others.
func benefit(key: String, n: int = 0) -> String:
	var f := about(key)
	n = n if n else maxi(1, rank(key))
	var share := "%d %%" % Rules.rounded(PERK * n * 100)
	if CHEAPER.has(f.perk):
		return "%s are %s cheaper" % [CHEAPER[f.perk], share]
	match f.perk:
		"sell": return "shops pay %s more" % share
		"stone": return "tolls at array stones are %s lower" % share
		"bounty": return "%s more gold for %s, whoever pays" % [share, " and ".join(f.work.map(func(k: String) -> String: return WORK[k]))]
	return "bad blood counts %d %% less everywhere" % Rules.rounded(TRUST * n * 100)


# ----------------------------------------------------------- reports ----
## The peoples worth a line.
func known_peoples() -> Array:
	return Rules.table("people_names").keys().filter(func(p: String) -> bool: return _there.has(p))


func read_news() -> Array:
	var out := news
	news = []
	return out


func _fade() -> void:
	var t: int = now.call()
	if t <= seen:
		return
	var days := (t - seen) / 1440.0
	seen = t
	for row: Array in [[peoples, FADES], [factions, FADES], [quarters, QUARTER_FADES]]:
		for k: Variant in row[0]:
			if row[0][k] < 0:
				row[0][k] = minf(0.0, row[0][k] + days * row[1])


static func _bound(v: float) -> float:
	return clampf(v, -100, 100)


# -------------------------------------------------------------- save ----
func to_dict() -> Dictionary:
	_fade()
	return {"peoples": peoples, "factions": factions, "quarters": quarters, "joined": joined, "worked": worked, "wages": wages, "last_wage": last_wage, "seen": seen}


## An empty one is a journey from before there was any of this.
func load_from(d: Dictionary) -> void:
	seen = int(d.get("seen", now.call()))
	peoples = d.get("peoples", {})
	factions = d.get("factions", {})
	joined = d.get("joined", {})
	for id: Variant in d.get("quarters", {}):
		quarters[int(id)] = float(d.quarters[id])
	for f: Array in [[worked, "worked"], [wages, "wages"], [last_wage, "last_wage"]]:
		for k: String in d.get(f[1], {}):
			f[0][k] = int(d[f[1]][k])
