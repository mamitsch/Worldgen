class_name Towns
extends RefCounted
## Which inn, shops, temple and masters each place has, and what they take. See ``worldgen/play/services.py``, ``temple.py``, ``trainers.py``
## and the part of ``reputation.py`` that comes with birth: peoples like or dislike each other, and prices follow.
##
## Everything follows from the world. The changing part, shelves and purses, is kept here for the length of a journey.

enum { NONE, VILLAGE, TOWN, CITY }
const INN_MARKUP := {VILLAGE: 1.0, TOWN: 1.0, CITY: 1.5}
const MORNING := 7                      # inns wake their guests at this hour
const MOST_HOURS := 12                  # nobody sleeps longer in one go
const RAISE_NOVICE := 40                # gold for each level up to NOVICE to call back the dead ...
const NOVICE := 5
const RAISE := 100                      # ... and for each one above it
const ALMS_DAYS := 3                    # this often a party that cannot pay is helped for all it has
const LESSON := 1000
const TEACHERS := 2                     # places that teach a skill, where the world has them
const SKILLS_PER_CITY := 5.0
const HALF := "half"
const FAIR := 0.5                       # share of the bad blood of half people in a town that treats its own fairly
const DEARER := 0.005                   # prices rise by this for each point of standing below 0 ...
const CHEAPER := 0.002                  # ... and fall by this for each above
const PAYS_LESS := 0.004
const PAYS_MORE := 0.001
const CHEAPEST := 0.75
const PAYS_MOST := 1.25
const CLOSED := -50                    # at this standing and below nobody serves the party


## What one place offers.
class Town:
	var site: Records.Site
	var tier: int
	var inn := ""                       # its name; keeper and people follow
	var inn_keeper := ""
	var shops: Array[Shop] = []
	var temple := ""
	var priest := ""
	var masters: Array = []             # skills that are taught here
	var terms := {}                     # "inn", "temple", "school" -> [factor on prices, ...]

	## What there is, in order: "inn", the ids of the shops, "temple", "school".
	func services() -> Array:
		return ["inn"] + shops.map(func(s: Shop) -> String: return s.id) + (["temple"] if temple else []) + (["school"] if masters else [])

	func shop(id: String) -> Shop:
		for s in shops:
			if s.id == id:
				return s
		return null

	func name_of(service: String) -> String:
		match service:
			"inn": return inn
			"temple": return temple
			"school": return "the Masters of %s" % site.name
		return shop(service).name


var w: World
var alms_after := 0                     # from this minute on a temple helps a party that cannot pay
var reputation: Reputation = null       # what the deeds of the party add; without it only birth counts
var _towns := {}
var _masters := {}
var _saved := {}                        # shops of a saved journey that nobody has entered since


func _init(world: World) -> void:
	w = world


static func tier_of(site: Records.Site) -> int:
	return Rules.table("ranks").get(site.rank, 0) if site.stands() else NONE


## The half peoples who live in a place, the most numerous first.
static func halves_of(site: Records.Site) -> Array:
	var all := site.residents.keys().filter(func(r: String) -> bool: return Rules.table("people_of")[r] == HALF)
	return Records.ordered(all, func(r: String) -> Array: return [-site.residents[r], r])


## A place as it is on a day for a party; null where nobody serves.
func at(site: Records.Site, party: Party, minutes: int) -> Town:
	if site == null or tier_of(site) == NONE:
		return null
	var today := minutes / 1440 + 1
	if not _towns.has(site.id):
		_towns[site.id] = _found(site, today)
	var t: Town = _towns[site.id]
	var plain := factors(standing(site, party))
	for kind: String in ["inn", "temple", "school"]:
		t.terms[kind] = reputation.terms(site, kind) if reputation else plain
	for s in t.shops:
		s.open(today)
		s.terms = reputation.terms(site, s.kind, s) if reputation else plain if s.quarter == "" or people_of(site.race) == HALF else factors(clampf(born(HALF, party), -100, 100))
	var luck := Fortune.prices(party, site)
	if luck != 1.0:
		for kind: String in t.terms:
			t.terms[kind] = [t.terms[kind][0] * luck, t.terms[kind][1]]
		for s in t.shops:
			s.terms = [s.terms[0] * luck, s.terms[1]]
	return t


func _keeper(race: String, rng: PyRandom) -> String:
	return w.language(race).person(rng)[0] if race else ""


func _found(site: Records.Site, today: int) -> Town:
	var t := Town.new()
	t.site = site
	t.tier = tier_of(site)
	var seed_ := Lattice.mix([w.seed_value, "services", site.id])
	var built := {}
	for st: Layout.Structure in w.layout.of(site):
		if st.role and st.kind == Layout.BUILDING:
			built[st.role] = true
	var rng := Lattice.rng([seed_, "inn"])
	var word: String = rng.choice(Rules.table("inn_adjectives"))
	t.inn = "The %s %s" % [word, rng.choice(Rules.table("inn_nouns"))]
	t.inn_keeper = _keeper(site.race, rng)
	for kind: String in Rules.table("shops_by_tier")[str(t.tier)]:
		if built and not built.has("shop_" + kind):
			continue
		rng = Lattice.rng([seed_, kind])
		var keeper := _keeper(site.race, rng)
		var about := Rules.entry("shop_kinds", kind)
		_open(t, kind, kind, "%s's %s" % [keeper, about.sign] if keeper else "%s %s" % [site.name, about.name], t.tier, seed_, keeper, today)
	if built.has("shop_quarter"):                            # a market of their own, a poor one where the town looks down on them
		rng = Lattice.rng([seed_, "quarter"])
		var keeper := _keeper(site.race, rng)
		var s := _open(t, "quarter", "general", "%s's Corner" % keeper if keeper else "Corner Market", t.tier if site.quarter == "fair" else maxi(VILLAGE, t.tier - 1), seed_, keeper, today)
		s.quarter = site.quarter
	if t.tier >= TOWN:
		t.temple = "the Temple of %s" % site.name
		t.priest = _keeper(site.race, Lattice.rng([seed_, "temple"]))
	t.masters = masters().get(site.id, [])
	return t


func _open(t: Town, id: String, kind: String, called: String, tier: int, seed_: int, keeper: String, today: int) -> Shop:
	var s := Shop.new("%d:%s" % [t.site.id, id], kind, called, tier, seed_, today)
	s.keeper = keeper
	s.site = t.site.id
	if _saved.has(s.id):
		s.load_from(_saved[s.id])
		_saved.erase(s.id)
	t.shops.append(s)
	return s


## Which place teaches which skills. Cities teach; a world with too few of them asks its towns and then its villages.
func masters() -> Dictionary:
	if _masters:
		return _masters
	var homes := []
	for tier: int in [CITY, TOWN, VILLAGE]:
		if homes.size() < TEACHERS:
			homes += w.sites.filter(func(s: Records.Site) -> bool: return s.kind != "stronghold" and tier_of(s) == tier)
	if homes.is_empty():
		return {}
	var rng := Lattice.rng([Lattice.mix([w.seed_value, "trainers"])])
	var load_ := {}
	var keys: Array = Rules.table("skills").map(func(s: Dictionary) -> String: return s.key).filter(func(k: String) -> bool: return not (Ranks.on and (k == Knowing.SKILL or k in SkillList.WAITING)))
	rng.shuffle(keys)
	var copies := mini(homes.size(), maxi(TEACHERS, Rules.rounded(homes.size() * SKILLS_PER_CITY / keys.size())))
	for key: String in keys:
		var ranks := {}
		for s: Records.Site in homes:                       # a people that knows the craft is worth two lessons of extra work
			var fits: int = Rules.table("masters")[key].filter(func(x: String) -> bool: return x in Rules.table("spheres").get(s.race, [])).size()
			ranks[s.id] = load_.get(s.id, []).size() - 2 * fits + rng.random()
		for s: Records.Site in Records.ordered(homes, func(h: Records.Site) -> float: return ranks[h.id]).slice(0, copies):
			load_.get_or_add(s.id, []).append(key)
	for id: int in load_:
		_masters[id] = Records.ordered(load_[id], func(k: String) -> String: return Rules.entry("skills", k).name)
	return _masters


## The nearest place that teaches a skill, or null.
func teacher_of(skill: String, tile: Vector2i) -> Records.Site:
	var found := masters().keys().filter(func(id: int) -> bool: return skill in _masters[id]).map(func(id: int) -> Records.Site: return w.sites[id])
	return null if found.is_empty() else Records.smallest(found, func(s: Records.Site) -> int:
		var dx := absi(s.x - tile.x)
		dx = mini(dx, w.w - dx)
		return dx * dx + (s.y - tile.y) * (s.y - tile.y))


# ---------------------------------------------------------- standing ----
static func people_of(race: String) -> String:
	return Rules.table("people_of").get(race, race)


## What a people thinks of a party for its birth alone. ``fair``: in a town that treats half people better than most.
static func born(people: String, party: Party, fair: bool = false) -> float:
	var sum := 0.0
	var heroes := Party.handy(party.members)                # nobody minds a beast
	for m: Hero in heroes:
		var who := people_of(m.race)
		sum += Rules.table("regard").get("%s|%s" % [people, who], 10 if who == people else 0) * (FAIR if fair and who == HALF else 1.0)
	return sum / heroes.size()


## How a place looks at the party, from -100 to 100.
static func standing(site: Records.Site, party: Party) -> int:
	if site.race == "":
		return 0
	var people := people_of(site.race)
	return Rules.rounded(clampf(born(people, party, site.quarter == "fair" and people != HALF), -100, 100))


static func standing_word(s: int) -> String:
	for step: Array in [[-50, "turned away"], [-25, "disliked"], [-1, "distrusted"], [0, "neutral"], [24, "accepted"], [49, "trusted"], [79, "honoured"]]:
		if s <= step[0]:
			return step[1]
	return "revered"


## [factor on prices, factor on what shops pay] for a standing.
static func factors(s: float) -> Array:
	return [maxf(CHEAPEST, 1 - s * (DEARER if s < 0 else CHEAPER)), minf(PAYS_MOST, 1 + s * (PAYS_LESS if s < 0 else PAYS_MORE))]


# --------------------------------------------------------------- inn ----
func rooms(t: Town) -> Array:
	return Rules.table("rooms_by_tier")[str(t.tier)].map(func(k: String) -> Dictionary: return Rules.entry("rooms", k))


## Gold for the whole party for one night.
func room_price(t: Town, room: Dictionary, party: Party) -> int:
	if reputation and reputation.guards.keeps and reputation.guards.keeps.has(t.site) and reputation.guards.keeps.honoured(t.site):
		return 0                                            # those who have held its walls sleep for nothing
	return ceili(room.price * INN_MARKUP[t.tier] * t.terms.inn[0] - 1e-9) * party.members.size()


static func minutes_until(hour: int, minutes: int) -> int:
	return posmod(hour * 60 - minutes % 1440 - 1, 1440) + 1


## [hours by the fire, hours of sleep]. Who comes in the evening sleeps on until morning; ``until_morning``: who comes early sits by the fire first.
static func night(minutes: int, until_morning: bool = false) -> Array:
	var to_morning := ceili(minutes_until(MORNING, minutes) / 60.0)
	if until_morning:
		var sleep := mini(MOST_HOURS, maxi(to_morning, 1))
		return [to_morning - sleep, sleep]
	var hour := minutes / 60 % 24
	return [0, mini(MOST_HOURS, maxi(Camp.HOURS, to_morning) if hour >= 17 or hour < MORNING - 1 else Camp.HOURS)]


## Pays for a room, and the house healer of a good one sees to the guests. {"ok", "text", "cured": lines for the morning}.
func take_room(t: Town, room: Dictionary, party: Party) -> Dictionary:
	var cost := room_price(t, room, party)
	if cost > Purse.total(party):
		return {"ok": false, "text": "The %s costs %d gold; the party has %d." % [room.name, cost, Purse.total(party)]}
	Purse.pay(party, cost)
	var cured := []
	for m in party.members:
		for c: String in room.cures:
			if m.alive() and m.conditions.erase(c):
				cured.append("The house healer cures %s (%s)." % [m.name, c])
	return {"ok": true, "text": "The party takes the %s at %s%s." % [room.name, t.inn, " for %d gold" % cost if cost else ""], "cured": cured}


# ------------------------------------------------------------ temple ----
func raise_price(t: Town, h: Hero) -> int:
	var above := maxi(0, h.level - NOVICE)
	return ceili(((maxi(1, h.level) - above) * RAISE_NOVICE + above * RAISE) * t.terms.temple[0] - 1e-9)


## What raising a hero would cost now: {"price", "full", "affordable", "alms"}.
func raising(t: Town, h: Hero, party: Party, minutes: int) -> Dictionary:
	var full := raise_price(t, h)
	var have := Purse.total(party)
	var alms := full > have and minutes >= alms_after
	return {"price": have if alms else full, "full": full, "affordable": alms or full <= have, "alms": alms}


func raise_dead(t: Town, h: Hero, party: Party, minutes: int) -> Dictionary:
	var r := raising(t, h, party, minutes)
	if not r.affordable:
		var days := ceili((alms_after - minutes) / 1440.0)
		return {"ok": false, "text": "Raising %s costs %d gold; the party has %d. The priests will help for less again in %d day%s." % [
			h.name, r.full, Purse.total(party), days, "" if days == 1 else "s"]}
	if r.alms:
		alms_after = minutes + ALMS_DAYS * 1440
	var shares := Purse.pay(party, r.price)
	h.revive(maxi(1, int(h.max_hp * 0.5 + 0.5)))
	return {"ok": true, "text": "The priests of %s take pity and call %s back to life for %s." % [t.temple, h.name, "the last %d gold" % r.price if r.price else "nothing"] if r.alms else
		"The priests of %s call %s back to life for %d gold%s." % [t.temple, h.name, r.price, Purse.shares_text(shares)]}


# ----------------------------------------------------------- masters ----
func lesson_price(t: Town) -> int:
	return ceili(LESSON * t.terms.school[0] - 1e-9)


## What a hero still lacks for a lesson, "" when it can begin.
static func lesson_obstacle(h: Hero, key: String) -> String:
	if not h.may_learn(key):
		return "not for %s" % Rules.a(h.cls().name)
	var why := h.tier_obstacle(key, true)
	var next := h.next_tier(key)
	if why == "" and next and not next.trainer:
		return "beyond any trainer" if next.insight else "needs no trainer yet"
	return why


func teach(t: Town, h: Hero, key: String, party: Party, share: float = 1.0) -> Dictionary:
	var skill := Rules.entry("skills", key)
	var why := lesson_obstacle(h, key)
	if why:
		return {"ok": false, "text": "%s, %s: %s." % [h.name, skill.name, why]}
	var cost := ceili(lesson_price(t) * share)
	if cost > Purse.total(party):
		return {"ok": false, "text": "The lesson costs %d gold; the party has %d." % [cost, Purse.total(party)]}
	var shares := Purse.pay(party, cost, h)
	var tier := h.next_tier(key)
	h.open_tier(key, true)
	return {"ok": true, "text": "%s becomes %s of %s for %d gold%s." % [h.name, Rules.a(tier.name), skill.name, cost, Purse.shares_text(shares, h.name)]}


# ------------------------------------------------------------ saving ----
func to_dict() -> Dictionary:
	var out := _saved.duplicate()
	for t: Town in _towns.values():
		for s in t.shops:
			out[s.id] = s.to_dict()
	return {"alms_after": alms_after, "shops": out}


func load_from(d: Dictionary) -> void:
	alms_after = int(d.get("alms_after", 0))
	_saved = d.get("shops", {})
