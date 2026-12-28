class_name Treasure
extends RefCounted
## The treasures of fate: weapons, Dao pearls and spatial rings that are fed and raised. Only in the Godot game; in the Python game they grow by
## themselves with the level of their bearer.
##
## A treasure is bound to one soul for good. The gifts of fate are bound from the beginning, found ones when a hero they suit puts them on and has a
## place for one more bond, see ``Bonds``. A bound treasure takes a share of the experience of its hero until it is sated. Then it can be raised to its next of seven
## shapes, once the hero has reached the level of that shape. That takes materials, a master of that rank, a craftsman of the place or a skilled
## hero, and days, during which the treasure stays in the workshop. The number of its shape is the level of the soul bond, and that is what
## players read.
##
## From bond 5 on, in the realm of Nascent Soul, a treasure is independent: it hovers at the side of its hero, in no slot and in no pack. A weapon strikes
## along once a round when its hero attacks or deflects a part of one blow, a pearl deflects. The player chooses, see ``Bonds``. It never takes a turn.

const ONLY_WORN := false                # true: a treasure in the pack takes nothing
const FOUND := 0.2                      # chance that a boss slain for the first time has one
const SHARE := 0.05                     # of the experience of its bearer, less when the soul carries more bonds
const SATED := 0.9                      # it is sated a little before its bearer reaches the level of the next shape
const DAYS := [0, 1, 1, 2, 3, 4, 5]     # that raising to the next shape takes, by the shape it has
const TOP := 7
const WARDS := 50                       # percent of a blow that a treasure too strong for its fallen hero takes, once a round
const ENERGY := 25                      # damage it can take in all, for each level of the bond
const SIDES := ["side", "side2", "side3"]       # the places of treasures that have become independent, among ``equipment``
const ALONG := [100, 50, 25]            # percent of its strength with which the first, second and third weapon strikes along
const TASKS := {"strike": "Strike along", "deflect": "Deflect", "back": "Stay back"}
const FREE := 5                         # the bond at which it does, and the realm it takes
const DEFLECTS := [0, 0, 0, 0, 0, 50, 75, 60]      # percent of a blow that an independent treasure takes, by its bond ...
const OFTEN := [1, 1, 1, 1, 1, 1, 1, 2]            # ... and how many times a round it does that
const BLOWS := [1, 1, 1, 1, 1, 2, 2, 3]            # and how many times one strikes along
const RECOVERS := 10                    # days until it has all its energy again

## The treasures of the crafts: craft -> [name, what it does]. Each helps the hero who works and is bound to it, more with every level of the bond.
const TOOLS := {"smithing": ["Hammer of a Thousand Blows", "knows where the metal is weak"], "leatherworking": ["Needle of the Heavenly Weaver", "finds its own way through any hide"],
	"brewing": ["Cloud and Vapour Cauldron", "keeps the fire steady by itself"], "enchanting": ["Lamp of the Unmoving Flame", "shows how qi flows in a thing"],
	"scribe": ["Brush of the River Ink", "never lets a stroke break"]}
const SURE := 5                         # percent more to succeed, for each level of the bond ...
const FINE := 3                         # ... and points towards better quality; never less material, and nothing that was out of reach before
const TOOL_FOUND := 0.25                # of the treasures that are found, when somebody in the party has such a craft
const LATE := [0, 0, 0, 0, 0, 5, 10, 14]  # damage a weapon gains by the bond: from bond 5 on it is like the best that smiths make, at last better
const TEACHES := 0.1                    # faster progress in the own Dao of a hero who fights with the weapon of that Dao, for each level of the bond


## Adds the tools to the table of treasures.
static func add_tools(tables: Dictionary) -> void:
	var like: Dictionary = tables.fated.filter(func(it: Dictionary) -> bool: return it.key == "fate_ring_1")[0]
	for of: String in TOOLS:
		for s in range(1, TOP + 1):
			var it := like.duplicate(true)
			var grows := "grows with its bearer, next at level %d" % tables.growth[s] if s < TOP else "fully grown"
			var text := "%s: %d %% more to succeed%s for whoever is bound to it and does the work; %s" % [TOOLS[of][1], SURE * s, ", and better quality," if of in ["smithing", "leatherworking"] else "", grows]
			it.merge({"key": "fate_tool_%s_%d" % [of, s], "name": TOOLS[of][0], "kind": "tool", "weight": 1.0, "level": tables.growth[s - 1], "slots": 0, "base": "", "description": text,
				"about": Words.upper(text) + "."}, true)
			tables.fated.append(it)


## The bond of a hero with the tool of a craft, 0 without.
static func helps(h: Hero, of: String) -> int:
	if not Ranks.on or h == null:
		return 0
	var it := held(h, "fate_tool_" + of)
	return shape(it) if it and is_bound(h, it) and not beyond(h, it) else 0


## How much faster a hero gets on with a weapon: only in the own Dao, by the path or by the minor Dao, and only with a treasure of that kind in hand or
## striking along. It gives no tier and no realm.
static func pace(h: Hero, skill: String) -> float:
	if not h.on_path(skill) and Minor.of(h, skill).is_empty():
		return 1.0
	var best := 0
	for slot: String in ["weapon", "offhand"] + SIDES:
		var it: Variant = h.equipment.get(slot)
		if it and it.kind == "weapon" and it.skill == skill and is_bound(h, it) and not beyond(h, it) and (slot not in SIDES or task(h, it) == Bonds.STRIKE):
			best = maxi(best, shape(it))
	return 1 + TEACHES * best


## "fate_sword_fire_3" -> 3; 0 for what is no treasure or has no shapes.
static func shape(it: Dictionary) -> int:
	var last: String = it.key.get_slice("_", it.key.count("_"))
	return int(last) if it.fated and last.is_valid_int() else 0


static func stem(it: Dictionary) -> String:
	return it.key.left(it.key.rfind("_"))


static func next(it: Dictionary) -> Dictionary:
	return Rules.item("%s_%d" % [stem(it), shape(it) + 1])


## The level its bearer must have for the next shape.
static func level(it: Dictionary) -> int:
	return Rules.table("growth")[shape(it)]


## Experience it takes in before it is sated.
static func need(h: Hero, it: Dictionary) -> int:
	return maxi(1, int(SHARE * SATED * (h.xp_for(level(it)) - h.xp_for(Rules.table("growth")[shape(it) - 1]))))


static func fed(h: Hero, it: Dictionary) -> int:
	return h.fed.get(it.key, 0)


static func sated(h: Hero, it: Dictionary) -> bool:
	return shape(it) < TOP and fed(h, it) >= need(h, it)


# --------------------------------------------------------------- bond ----
static func is_bound(h: Hero, it: Dictionary) -> bool:
	return shape(it) > 0 and h.bounds.has(stem(it))


## Too strong for a hero whose foundation was broken. It cannot be used until the hero is back in that realm, but hovers at its side and wards off blows.
static func beyond(h: Hero, it: Dictionary) -> bool:
	return h.broken > 0 and is_bound(h, it) and it.kind != "bag" and Realms.at(Rules.table("growth")[shape(it) - 1]) > h.realm


## The treasures that hover at the side of a fallen hero.
static func guardians(h: Hero) -> Array:
	return h.inventory.filter(func(it: Dictionary) -> bool: return beyond(h, it)) if h.broken else []


static func energy(h: Hero, it: Dictionary) -> int:
	return maxi(0, ENERGY * shape(it) - int(h.spent.get(stem(it), 0)))


## The treasure of this stem that a hero has at hand, or {}.
static func held(h: Hero, of: String) -> Dictionary:
	for it: Variant in h.equipment.values() + h.inventory:
		if it and shape(it) and stem(it) == of:
			return it
	return {}


## The independent treasures of a hero.
static func sides(h: Hero) -> Array:
	return SIDES.map(func(s: String) -> Variant: return h.equipment.get(s)).filter(func(it: Variant) -> bool: return it != null)


static func tasks(it: Dictionary) -> Array:
	return [Bonds.STRIKE, Bonds.DEFLECT, Bonds.BACK] if it.kind == "weapon" else [Bonds.DEFLECT, Bonds.BACK]


## How an independent treasure helps.
static func task(h: Hero, it: Dictionary) -> String:
	return h.settings.get(stem(it), tasks(it)[0])


## What it does for its hero with a setting. ``of``: its stem.
static func words(h: Hero, of: String, does: String) -> String:
	match does:
		Bonds.STRIKE:
			var there := sides(h).filter(func(it: Dictionary) -> bool: return stem(it) == of)
			return "Strikes along %s a round when %s attacks, for %s damage. The second and third weapon that do so strike with half and a quarter of their strength." % [often(BLOWS[shape(there[0])]), h.name, Rules.dice_text(_dice(there[0]))]
		Bonds.DEFLECT:
			var it := held(h, of)
			return "Takes %d %% of a blow at %s, %s a round." % [DEFLECTS[shape(it)], h.name, often(OFTEN[shape(it)])]
	return "Hovers behind %s and does nothing." % h.name


## Lets the treasures go that have become independent. True when one did.
static func release(h: Hero) -> bool:
	var any := false
	while _release(h):
		any = true
	return any


static func _release(h: Hero) -> bool:
	var free_ := SIDES.filter(func(s: String) -> bool: return h.equipment.get(s) == null)
	if h.realm < FREE or free_.is_empty():
		return false
	var place: String = free_[0]
	var may := func(it: Variant) -> bool: return it != null and shape(it) >= FREE and it.kind != "bag" and is_bound(h, it) and not beyond(h, it)
	for slot: String in Rules.SLOTS:
		if may.call(h.equipment[slot]):
			h.equipment[place] = h.equipment[slot]
			h.equipment[slot] = null
			break
	if h.equipment.get(place) == null:
		var at := h.inventory.find_custom(may)
		if at < 0:
			return false
		h.equipment[place] = h.inventory[at]
		h.inventory.remove_at(at)
	h.tally()
	h.news.append("The %s of %s is independent now. It hovers at the side of its hero and takes up neither a slot nor room in the pack." % [h.equipment[place].name, h.name])
	return true


static func often(n: int) -> String:
	return ["once", "twice", "three times"][n - 1]


static func _dice(it: Dictionary) -> Array:
	var d := Rules.dice(it.damage)
	d[2] += it.bonus
	return d


## The blows of the independent weapons that strike along, the strongest first. ``share``: percent of its strength.
static func blows(h: Hero) -> Array:
	var there := sides(h).filter(func(it: Dictionary) -> bool: return it.kind == "weapon" and task(h, it) == Bonds.STRIKE)
	there = Records.ordered(there, func(it: Dictionary) -> float: return -Rules.mean(_dice(it)))
	return range(there.size()).map(func(i: int) -> Dictionary: return _blow(h, there[i], ALONG[i]))


static func _blow(h: Hero, it: Dictionary, share: int) -> Dictionary:
	return {"name": it.name, "mode": it.modes[0], "skill": "", "reach": Rules.LONG, "attacks": BLOWS[shape(it)], "swings": 1, "crit": 0, "condition": null, "chance": 0, "stamina": 0,
		"offhand": false, "uses": "", "realm": null, "share": share, "dice": _dice(it), "to_hit": it.to_hit + 5 * it.bonus + h.level / 2}


## What is left of a blow for the hero.
static func ward(t: Actor, dmg: int, ev: Array) -> int:
	if not Ranks.on or not t is Hero or dmg < 2:
		return dmg
	for it: Dictionary in sides(t):
		var off: int = dmg * DEFLECTS[shape(it)] / 100
		if off and task(t, it) == Bonds.DEFLECT and t.warded.get(stem(it), 0) < OFTEN[shape(it)]:
			t.warded[stem(it)] = t.warded.get(stem(it), 0) + 1
			ev.append(FightEvent.new("companion", t, t, off, "The %s of %s deflects %d." % [it.name, t.name, off]))
			return dmg - off
	for it: Dictionary in guardians(t):
		var part := mini(dmg * WARDS / 100, energy(t, it))
		if part > 0 and not t.warded.has(stem(it)):
			t.warded[stem(it)] = 1
			t.spent[stem(it)] = t.spent.get(stem(it), 0) + part
			ev.append(FightEvent.new("companion", t, t, part, "The %s of %s wards off %d. %d of its energy left." % [it.name, t.name, part, energy(t, it)]))
			return dmg - part
	return dmg


static func recover(h: Hero, minutes: int) -> void:
	for it: Dictionary in guardians(h) if h.spent else []:
		h.spent[stem(it)] = maxf(0, h.spent.get(stem(it), 0) - minutes * ENERGY * shape(it) / (RECOVERS * 1440.0))


## A treasure this hero carries and is not bound to.
static func loose(h: Hero, it: Dictionary) -> bool:
	return shape(it) > 0 and not is_bound(h, it)


## Why a treasure does not bind itself to a hero now, or "".
static func unfit(h: Hero, it: Dictionary) -> String:
	if is_bound(h, it):
		return "too strong for the realm of %s" % Realms.called(h.realm) if beyond(h, it) else ""
	var never := unsuited(h, it)
	if never:
		return never
	if not Bonds.room(h):
		return "the soul of %s carries no more bonds now: %s" % [h.name, Bonds.words(h)]
	return Bonds.shut(h, shape(it))


## Why a treasure would never bind itself to a hero, or "".
static func unsuited(h: Hero, it: Dictionary) -> String:
	if h is Beast:
		return "it binds itself to people only"
	if it.slot and not h.can_use(it):
		return "%s cannot use it" % Rules.a(h.cls().name)
	if it.kind == "bag":
		return ""
	var of: String = it.key.get_slice("_", 2)
	if it.kind == "tool":
		return "" if h.skill(of) > 0 else "%s knows nothing of %s" % [h.name, Rules.entry("skills", of).name.to_lower()]
	var named: String = Rules.entry("elements", of).name
	if it.kind == "weapon":
		return "%s is the weak root of %s" % [named, h.name] if of in h.roots.slice(1) else ""
	var follows: String = h.element if h.element else h.roots[0]
	return "" if follows in ["", of] else "%s follows the Dao of %s, not of %s" % [h.name, Rules.entry("elements", follows).name, named]


static func bind(h: Hero, it: Dictionary) -> void:
	h.bounds[stem(it)] = shape(it)


## A treasure for a party to find, one that suits at least one of the living, even if nobody has a place for the bond yet; {} when there is none.
static func found(party: Party, rng: PyRandom) -> Dictionary:
	var up := Crafts.members(party)
	var held := {}
	for h: Hero in party.members:
		held.merge(h.bounds)
		for it: Dictionary in h.inventory:
			if shape(it):
				held[stem(it)] = true
	var fits: Array = Rules.table("fated").filter(func(it: Dictionary) -> bool: return shape(it) == 1 and not held.has(stem(it)) and up.any(func(h: Hero) -> bool: return unsuited(h, it) == ""))
	if fits.is_empty():
		return {}
	var tools := fits.filter(func(it: Dictionary) -> bool: return it.kind == "tool")
	if tools and (tools.size() == fits.size() or rng.random() < TOOL_FOUND):
		fits = tools
	else:
		fits = fits.filter(func(it: Dictionary) -> bool: return it.kind != "tool")
	var reached: int = Rules.table("growth").filter(func(need: int) -> bool: return party.level() >= need).size()
	return Rules.item("%s_%d" % [stem(rng.choice(fits)), maxi(1, reached - 1)])


## The treasures that take their share from this hero. A ring is in use wherever it is carried.
static func hungry(h: Hero) -> Array:
	var out := h.equipment.values().filter(func(i: Variant) -> bool: return i != null)
	out += Bags.worn(h) if ONLY_WORN else h.inventory
	return out.filter(func(i: Dictionary) -> bool: return is_bound(h, i) and shape(i) in range(1, TOP) and shape(i) < h.realm and not sated(h, i) and not beyond(h, i))


## Lets the treasures of a hero feed on experience. Returns what is left for the hero.
static func feed(h: Hero, xp: int) -> int:
	var left := xp
	for it: Dictionary in hungry(h):
		var part := mini(Rules.rounded(xp * Bonds.share(h, SHARE)), need(h, it) - fed(h, it))
		h.fed[it.key] = fed(h, it) + part
		left -= part
		if sated(h, it):
			h.news.append("The %s of %s is sated. From level %d of its bearer on a master can raise it." % [it.name, h.name, level(it)])
	return left


## " Fed 40 %." for a sheet, or "".
static func fed_text(h: Hero, it: Dictionary) -> String:
	if beyond(h, it):
		return " Too strong for %s since the foundation broke. It only wards off blows: %d of %d energy, all of it back after %d days." % [h.name, energy(h, it), ENERGY * shape(it), RECOVERS]
	if shape(it) not in range(1, TOP):
		return ""
	if loose(h, it):
		return " Bound to nobody yet."
	if shape(it) >= h.realm and not sated(h, it):
		return " Bound to %s, fed %d %%. It takes nothing more until %s is in the realm of %s." % [h.name, 100 * fed(h, it) / need(h, it), h.name, Realms.called(shape(it) + 1)]
	return " Bound to %s, sated: a master can raise it." % h.name if sated(h, it) else " Bound to %s, fed %d %%." % [h.name, 100 * fed(h, it) / need(h, it)]


# ------------------------------------------------------------ raising ----
## The craft it takes.
static func craft(it: Dictionary) -> String:
	return "enchanting" if it.kind != "weapon" else "smithing" if Forge.stuff_of(it) == "metal" else "leatherworking"


## [[material, pieces], ...] for the next shape.
static func needs(it: Dictionary) -> Array:
	var grade := 1
	for i in range(Rules.table("grades").size()):
		if Rules.table("grades")[i].level <= level(it):
			grade = i + 1
	var essence := Crafts.of_grade("essence", grade)
	if it.kind == "bag":
		return [[essence, 3], [Crafts.of_grade("hide", grade), 3]]
	if it.kind != "weapon":
		return [[essence, 4], ["precious_gem" if grade > 2 else "gemstone", 1]]
	if craft(it) == "smithing":
		return [[Crafts.of_grade("ore", grade) if grade > 1 else "iron_ore", 4], [essence, 2]]
	return [["wood", 3], [essence, 3]]


static func days(it: Dictionary) -> int:
	return DAYS[shape(it)]


## For the master alone. The ritual comes on top, whoever does the work, see ``Bonds.ritual``.
static func price(it: Dictionary) -> int:
	return Crafts.HIRE_PRICE * level(it) * level(it)


## What still keeps it from being raised, whoever does the work; "" when nothing does.
static func obstacle(party: Party, h: Hero, it: Dictionary) -> String:
	if shape(it) >= TOP:
		return "it is fully grown"
	if loose(h, it):
		return "it is bound to nobody yet"
	if beyond(h, it):
		return "it is too strong for %s now" % h.name
	if Bonds.shut(h, shape(it) + 1):
		return Bonds.shut(h, shape(it) + 1)
	if not sated(h, it):
		return "it is still hungry: %d of %d experience" % [fed(h, it), need(h, it)]
	if h.level < level(it):
		return "%s must be level %d" % [h.name, level(it)]
	var lacks := needs(it).filter(func(n: Array) -> bool: return Crafts.held(party, n[0]) < n[1])
	if lacks:
		return "lacks " + ", ".join(lacks.map(func(n: Array) -> String: return "%d %s" % [n[1] - Crafts.held(party, n[0]), Rules.item(n[0]).name]))
	if it.kind == "bag" and not Bags.can_spare(h, it):
		return "%s needs the ring for what is in it" % h.name
	return ""


## Why nobody of this settlement is master enough, or "".
static func no_master(it: Dictionary, tier: int, people: String = "") -> String:
	if tier < 1:
		return "masters live in settlements"
	var able := Crafts.mastery(craft(it), tier, people)
	return "" if able >= Gather.difficulty(level(it)) else "%s; the best are in the cities of the %s" % ["beyond the masters of this place" if able else "no master of this craft lives here", Crafts.known_for(craft(it))]


## Is this hero master enough to do it at the forge of a settlement, for nothing?
static func is_master(h: Hero, it: Dictionary) -> bool:
	return Gather.ability(h, craft(it)) >= Gather.difficulty(level(it))


## Leaves a treasure in the workshop of a place. ``by``: the hero who does the work, or null for a master who is paid. The caller has asked before.
static func leave(party: Party, t: Crafts.Target, site: int, where: String, now: int, by: Hero) -> String:
	var it := t.item
	for n: Array in needs(it):
		Crafts._spend(party, n[0], n[1])
	var note := ""
	Purse.pay(party, Bonds.ritual(t.owner, shape(it)) + (price(it) if by == null else 0), t.owner)
	if by and Gather.practise(by, craft(it), level(it), Lattice.rng(["raise", it.key, now, by.name])):
		note = " %s improves in %s." % [by.name, Rules.entry("skills", craft(it)).name]
	t.owner.fed.erase(it.key)
	if t.slot:
		t.owner.equipment[t.slot] = null
	else:
		t.owner.inventory.remove_at(t.owner.inventory.find_custom(func(i: Dictionary) -> bool: return i.key == it.key))
	t.owner.tally()
	party.raising.append({"key": next(it).key, "site": site, "where": where, "ready": now + days(it) * 24 * 60, "owner": t.owner.name})
	return "%s takes the %s into the fire. It can be fetched here in %s.%s" % [by.name if by else "The master", it.name, Words.count(days(it), "day"), note]


## A raised treasure comes back to its owner, or to whoever has room.
static func fetch(party: Party, row: Dictionary, now: int) -> Dictionary:
	var it := Rules.item(row.key)
	if now < row.ready:
		return {"ok": false, "text": "It is not done yet: %s." % wait_text(row, now)}
	var own := party.members.filter(func(h: Hero) -> bool: return h.name == row.owner)
	if own and not own[0].alive():
		return {"ok": false, "text": "It answers to nobody but %s." % row.owner}
	for h: Hero in own if own else Crafts.members(party):
		if Bags.room_for(h, it) > 0:
			h.give(it)
			party.raising.erase(row)
			if own:
				bind(h, it)
			if own and release(h):
				return {"ok": true, "text": "%s takes the %s. The soul bond is at level %d now, and it is independent: it hovers at the side of its hero and needs neither a slot nor room in the pack." % [h.name, it.name, shape(it)]}
			var worn := " and puts it on" if own and it.slot and h.equipment.get(it.slot) == null and h.equip(it) == "" else ""
			return {"ok": true, "text": "%s takes the %s%s. The soul bond is at level %d now: %s" % [h.name, it.name, worn, shape(it), it.about]}
	return {"ok": false, "text": "%s has no room for it." % (row.owner if own else "Nobody")}


static func wait_text(row: Dictionary, now: int) -> String:
	var left: int = row.ready - now
	return "ready" if left <= 0 else "ready in %s" % (Words.count(ceili(left / 1440.0), "day") if left > 1440 else Words.count(ceili(left / 60.0), "hour"))


## The words of a treasure in this game: it does not grow by itself.
static func reword(it: Dictionary) -> void:
	var s := shape(it)
	if s == 0:
		return
	var old := "grows with its bearer, next at level %d" % Rules.table("growth")[s] if s < TOP else "fully grown"
	var new := "soul bond %d of %d, can be raised at level %d" % [s, TOP, Rules.table("growth")[s]] if s < TOP else "fully grown"
	it.description = it.description.replace(old, new)
	it.about = it.about.replace(old, new)
	if it.kind == "weapon" and LATE[s]:
		var d := Rules.dice(it.damage)
		var now := Rules.dice_text([d[0], d[1], d[2] + LATE[s]])
		it.about = it.about.replace("Damage %s" % it.damage, "Damage %s" % now)
		it.damage = now
