class_name Realms
extends RefCounted
## The seven realms a cultivator climbs through. Only in the Godot game.
##
## A hero steps up when its level is high enough AND it takes a pill or rests in a temple: levels alone open nothing. A realm opens the next tier of
## every skill. From the fourth on the way in matters: only a pill of the hero's own nature (its Dao, its root or its blood) keeps the foundation
## sound. Any other pill, or a temple, works too, but leaves a flaw: what is the hero's very own grows no further then, that is the skills of its
## path and of its element, its blood and body, and its treasure. A flaw can be mended, at a price that hurts.
##
## What belongs to a hero may be one realm ahead: the first skill of its profession, and with pure blood the magic of its element.

const TABLE := [
	["Body Tempering", 1, 0], ["Qi Gathering", 3, 50], ["Foundation", 6, 250], ["Golden Core", 12, 1000], ["Nascent Soul", 20, 4000],
	["Soul Formation", 30, 15000], ["Dao Union", 40, 50000]]      # name, level, gold for a plain pill or a night in a temple
const TOP := 7
const NATURE := 4                       # from this realm on the pill has to be of the hero's nature
const OWN_PRICE := {4: 2000, 5: 10000, 6: 40000, 7: 150000}
const NOT_SOLD := 7                     # the pills of nature of this realm are in no shop
const SOLD := {1: 6, 2: 12, 3: 30}      # the highest level of the pills in a village, a town, a city
const MEND := 10                        # times the price of the right pill
const PILL := "rise_"
const MAGIC := {"fire": "fire_magic", "water": "water_magic", "wind": "air_magic", "lightning": "air_magic", "earth": "earth_magic", "metal": "earth_magic",
	"shadow": "mental_magic", "light": "divine_magic"}
const BOSS_PILL := 0.35                 # chance that a boss slain for the first time leaves a pill somebody needs next

static var _pills := {}


static func called(realm: int) -> String:
	return TABLE[realm - 1][0]


static func level(realm: int) -> int:
	return TABLE[realm - 1][1]


## The realm somebody of this level could be in.
static func at(level_: int) -> int:
	return TABLE.filter(func(r: Array) -> bool: return level_ >= r[1]).size()


# -------------------------------------------------------------- pills ----
## "rise_4_fire", or "rise_4" for the plain one.
static func key(realm: int, element: String = "") -> String:
	return PILL + str(realm) + ("_" + element if element else "")


static func pill(key_: String) -> Dictionary:
	if not _pills.has(key_):
		var realm := int(key_.get_slice("_", 1))
		var of := key_.get_slice("_", 2) if key_.count("_") > 1 else ""
		var it: Dictionary = Rules.entry("items", "heal_potion").duplicate(true)
		it.key = key_
		it.name = "%s Pill%s" % [called(realm), " of " + Rules.entry("elements", of).name if of else ""]
		it.level = level(realm)
		it.value = OWN_PRICE[realm] if of else TABLE[realm - 1][2]
		it.spell = null
		it.power = 0
		it.effect = "realm:%d" % realm
		it.dao = ""
		it.weight = 0.1
		it.description = "opens the realm of %s from level %d on%s" % [called(realm), level(realm), "" if realm < NATURE else ", without a flaw for whoever has %s as Dao, root or blood" % Rules.entry("elements", of).name if of else ", but leaves a flaw: it is of nobody's nature"]
		it.about = "%s%s, worth %d gold." % [it.description.left(1).to_upper(), it.description.substr(1), it.value]
		_pills[key_] = it
	return _pills[key_]


static func realm_of(it: Dictionary) -> int:
	return int(it.effect.get_slice(":", 1)) if it.effect and it.effect.begins_with("realm:") else 0


## Every pill there is, for shops and recipes.
static func pills() -> Array:
	var out := []
	for realm in range(2, TOP + 1):
		out.append(pill(key(realm)))
		if realm >= NATURE:
			for e: Dictionary in Rules.table("elements"):
				out.append(pill(key(realm, e.key)))
	return out


# ----------------------------------------------------------- stepping ----
## The elements of a hero: its Dao, its strong root and those of its blood.
static func nature(h: Hero) -> Array:
	var out := []
	for e: String in [h.element, h.roots[0]] + (Rules.entry("bloods", h.blood).elements if h.blood else []):
		if e and e not in out:
			out.append(e)
	return out


## Does this pill, or {} for a night in a temple, open the realm without a flaw?
static func suits(h: Hero, realm: int, it: Dictionary = {}) -> bool:
	return realm < NATURE or (it and it.key.count("_") > 1 and it.key.get_slice("_", 2) in nature(h))


## What keeps a hero from the next realm, whatever it takes; "" when it can step up.
static func obstacle(h: Hero) -> String:
	if h is Beast or h.realm >= TOP:
		return "there is no realm above"
	return "needs level %d" % level(h.realm + 1) if h.highest_level < level(h.realm + 1) else ""


## The pills in the packs of the party that open the next realm for a hero, those of its nature first.
static func at_hand(h: Hero, party: Party) -> Array:
	var seen := {}
	for m: Hero in party.members:
		for it: Dictionary in m.inventory:
			if realm_of(it) == h.realm + 1:
				seen[it.key] = it
	return Records.ordered(seen.values(), func(it: Dictionary) -> Array: return [int(not suits(h, h.realm + 1, it)), it.value])


static func step(h: Hero, it: Dictionary = {}) -> String:
	h.realm += 1
	if not suits(h, h.realm, it):
		h.flaws.append(h.realm)
		return "%s breaks through to %s, but the foundation has a flaw." % [h.name, called(h.realm)]
	return "%s breaks through to %s. The foundation is sound." % [h.name, called(h.realm)]


static func take(h: Hero, it: Dictionary, party: Party) -> String:
	for m: Hero in [h] + party.members.filter(func(o: Hero) -> bool: return o != h):
		if m.take(it.key):
			return step(h, it)
	return ""


# -------------------------------------------------------------- flaws ----
## The lowest realm with a flaw, 0 when all is sound.
static func flaw(h: Hero) -> int:
	return h.flaws.min() if h.flaws else 0


static func mend_price(realm: int) -> int:
	return OWN_PRICE[realm] * MEND


## The pill of a hero's nature that is needed to mend a flaw; {} when nobody has one.
static func mending(h: Hero, party: Party) -> Dictionary:
	for m: Hero in party.members:
		for it: Dictionary in m.inventory:
			if realm_of(it) == flaw(h) and suits(h, flaw(h), it):
				return it
	return {}


static func mend(h: Hero, party: Party) -> String:
	var it := mending(h, party)
	var realm := flaw(h)
	if it.is_empty() or Purse.total(party) < mend_price(realm):
		return ""
	Purse.pay(party, mend_price(realm), h)
	for m: Hero in party.members:
		if m.take(it.key):
			break
	h.flaws.erase(realm)
	return "The flaw of %s in %s is mended." % [h.name, called(realm)]


# ------------------------------------------------------------- skills ----
## How many realms ahead a hero may be in a skill: 1 in what belongs to it.
static func ahead(h: Hero, skill: String) -> int:
	var mine: Array = h.cls().primary.filter(func(s: String) -> bool: return s not in Rules.ATTRIBUTES)
	return int(mine[0] == skill or (h.blood != "" and h.blood_stage >= 2 and Rules.entry("bloods", h.blood).elements.any(func(e: String) -> bool: return MAGIC[e] == skill)))


## Is it one of those that a flaw stops?
static func own(h: Hero, skill: String) -> bool:
	return h.on_path(skill) or nature(h).any(func(e: String) -> bool: return MAGIC[e] == skill)


## Why a tier (0 for the first) of a skill is shut by the realm, or "".
static func shut(h: Hero, skill: String, tier: int) -> String:
	var needs := tier + 1 - ahead(h, skill)
	if h.realm < needs:
		return "needs the realm of %s" % called(needs)
	if flaw(h) and tier + 1 >= flaw(h) and own(h, skill):
		return "stopped by the flaw in %s" % called(flaw(h))
	return ""


## A pill for a party to find: one that somebody needs for the next realm or soon will; {} when there is none.
static func found(party: Party, level_: int, rng: PyRandom) -> Dictionary:
	var wants := party.members.filter(func(h: Hero) -> bool: return h.alive() and h.realm < TOP and level(h.realm + 1) <= maxi(level_, h.level) + 3)
	if wants.is_empty():
		return {}
	var h: Hero = rng.choice(wants)
	var of := nature(h)
	return pill(key(h.realm + 1, rng.choice(of) if of and h.realm + 1 >= NATURE else ""))


## The table for a scroll.
static func words() -> Array:
	var tiers: Array = Rules.table("tiers")
	var opens := ["", "", "", "", "blood and body: the second step", "", "blood and body: the last step"]
	var out := ["A realm needs a level, and then a pill or a night in a temple. From %s on only a pill of your own nature, your Dao, root or blood, keeps the foundation sound." % called(NATURE)]
	for k in range(TOP):
		var parts := []
		if k < tiers.size():
			parts.append("skills up to " + tiers[k].name)
		if opens[k]:
			parts.append(opens[k])
		out.append([TABLE[k][0], "level %d. Opens %s." % [TABLE[k][1], ", ".join(parts)]])
	out.append("With a flaw the skills of your path and element, your blood and body and your treasure grow no further from that realm on. A temple mends it for ten times the price of the right pill, and the pill.")
	out.append("What belongs to you may be one realm ahead: the first skill of your profession, and with pure blood the magic of its element.")
	return out
