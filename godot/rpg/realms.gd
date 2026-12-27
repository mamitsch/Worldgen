class_name Realms
extends RefCounted
## The seven realms a cultivator climbs through. Only in the Godot game.
##
## A hero steps up when its level is high enough, by a ritual in a temple or in the hall of a sect, and with a medicine. Levels alone open nothing. A
## realm opens the next tier of every skill.
##
## A medicine strengthens the body, a root or a bloodline, and for good. One for the body suits everybody, the others only who has that root or blood.
## Its grade decides how much. The temple has the simplest one, so nobody is ever held up: with a poor medicine a hero only misses the best effect.
## A ritual cannot be repeated. Who wants a better medicine has to have the foundation broken, falls back to the level at which that realm began and
## climbs again, see ``fall``.
##
## What a medicine at hand will do is always told. Which one would be best is knowledge that has to be gathered: by the skill of cultivation, or by
## asking those who hold the ritual.
##
## What belongs to a hero may be one realm ahead: the one skill its profession is known for, and with pure blood the magic of its element.

const TABLE := [
	["Body Tempering", 1, 0, 0], ["Qi Gathering", 3, 50, 1], ["Foundation", 6, 150, 1], ["Golden Core", 12, 600, 2], ["Nascent Soul", 20, 2500, 3],
	["Soul Formation", 30, 8000, 4], ["Dao Union", 40, 25000, 6]]      # name, level, gold for the ritual, best grade a hero can take in
const TOP := 7
const MEMBER := 0.5                     # of the price, in the hall of a sect the party belongs to
const BREAK := 3                        # times the price of a ritual, to have the foundation of that realm broken
const STAYS := ["name", "race", "sex", "hp", "stamina", "conditions", "ammo", "loaded", "gold"]      # what a broken foundation does not touch
const GRADES := ["Lesser", "Greater", "Superior", "Supreme", "Heavenly", "Immortal"]
const PRICES := [40, 800, 4000, 15000, 50000, 150000]      # of a medicine for a root or a blood; one for the body costs half
const SOLD := {1: 1, 2: 2, 3: 4}        # the highest grade in a village, a town, a city; the last two are never sold
const PILL := "rise_"
const BODY := "body"
const MAGIC := {"fire": "fire_magic", "water": "water_magic", "wind": "air_magic", "lightning": "air_magic", "earth": "earth_magic", "metal": "earth_magic",
	"shadow": "mental_magic", "light": "divine_magic"}
const SKILL := "cultivation"
const SEES := [5.0, 2.0]                 # what a breakthrough teaches of it: whoever breaks through, and everybody present
const KNOWS := [0, 10, 15, 25, 40, 55, 75]      # of it to know the best medicine for a realm
const BOSS_PILL := 0.35                 # chance that a boss slain for the first time leaves a medicine for somebody

static var _pills := {}


static func called(realm: int) -> String:
	return TABLE[realm - 1][0]


static func level(realm: int) -> int:
	return TABLE[realm - 1][1]


static func top_grade(realm: int) -> int:
	return TABLE[realm - 1][3]


## The realm somebody of this level could be in.
static func at(level_: int) -> int:
	return TABLE.filter(func(r: Array) -> bool: return level_ >= r[1]).size()


# ---------------------------------------------------------- medicines ----
## "rise_body_1", "rise_fire_3" for a root, "rise_dragon_3" for a blood
static func key(of: String, grade: int) -> String:
	return "%s%s_%d" % [PILL, of, grade]


static func grade_of(it: Dictionary) -> int:
	return int(it.key.get_slice("_", 2)) if is_pill(it) else 0


static func of(it: Dictionary) -> String:
	return it.key.get_slice("_", 1)


static func is_pill(it: Dictionary) -> bool:
	return it.key.begins_with(PILL)


static func is_root(what: String) -> bool:
	return MAGIC.has(what)


static func pill(key_: String) -> Dictionary:
	if not _pills.has(key_):
		var what := key_.get_slice("_", 1)
		var grade := int(key_.get_slice("_", 2))
		var it: Dictionary = Rules.entry("items", "heal_potion").duplicate(true)
		it.key = key_
		it.name = GRADES[grade - 1] + (" Marrow Pill" if what == BODY else " %s Root Pill" % Rules.entry("elements", what).name if is_root(what) else " %s Blood Pill" % Rules.entry("bloods", what).name)
		it.level = maxi(1, int(Rules.table("grades")[grade - 1].level))
		it.value = PRICES[grade - 1] / (2 if what == BODY else 1)
		it.spell = null
		it.power = 0
		it.effect = "realm"
		it.weight = 0.1
		it.description = "for a breakthrough: %s, for good" % effect_text(what, grade)
		it.about = "%s%s, worth %d gold." % [it.description.left(1).to_upper(), it.description.substr(1), it.value]
		_pills[key_] = it
	return _pills[key_]


static func pills() -> Array:
	var out := []
	for grade in range(1, GRADES.size() + 1):
		for what: String in [BODY] + MAGIC.keys() + Rules.table("bloods").map(func(b: Dictionary) -> String: return b.key):
			out.append(pill(key(what, grade)))
	return out


## What a medicine does, by its grade.
static func effect_text(what: String, grade: int) -> String:
	if what == BODY:
		return "life +%d %%, blows at the hero %s %% weaker" % [2 * grade, String.num(grade / 2.0, 1)]
	if is_root(what):
		return "blows and spells +%d %%, resistance to %s magic +%d %%" % [grade, MAGIC[what].trim_suffix("_magic"), 2 * grade]
	return "life +%d %%, resistance to all magic +%d %%, blows and spells +%s %%" % [grade, grade, String.num(grade / 2.0, 1)]


## "the body", "the root of Fire", "the blood of the Dragon"
static func named(what: String) -> String:
	return "the body" if what == BODY else "the root of " + Rules.entry("elements", what).name if is_root(what) else "the blood of the " + Rules.entry("bloods", what).name


# ------------------------------------------------------------ effects ----
## Grades a hero has taken in, by what they strengthen.
static func taken(h: Hero) -> Dictionary:
	var out := {}
	for realm: String in h.boons:
		out[h.boons[realm][0]] = out.get(h.boons[realm][0], 0) + int(h.boons[realm][1])
	return out


## In percent: "hp", "physical", "resist_all", "resist_fire", "might".
static func boon(h: Hero, what: String) -> int:
	if h.boons.is_empty() or not Ranks.on:
		return 0
	var v := 0.0
	var all := taken(h)
	for k: String in all:
		var n: int = all[k]
		if k == BODY:
			v += {"hp": 2.0, "physical": 0.5}.get(what, 0.0) * n
		elif is_root(k):
			v += {"might": 1.0, "resist_" + MAGIC[k].trim_suffix("_magic"): 2.0}.get(what, 0.0) * n
		else:
			v += {"hp": 1.0, "resist_all": 1.0, "might": 0.5}.get(what, 0.0) * n
	return int(v)


## "Body 3, Fire root 4" for a page
static func taken_text(h: Hero) -> String:
	var all := taken(h)
	return ", ".join(all.keys().map(func(k: String) -> String: return effect_text(k, all[k])))


# ------------------------------------------------------------- ritual ----
## What a medicine may strengthen in a hero: its body, its strong root or Dao, and its blood once it is awake.
static func nature(h: Hero) -> Array:
	var out := [BODY]
	for e: String in [h.element, h.roots[0]]:
		if e and e not in out:
			out.append(e)
	if h.blood and h.blood_stage:
		out.append(h.blood)
	return out


## What a medicine will do for this hero in the end: [what it strengthens, grade]. One made for somebody else does as much as the simplest one, and of
## one that is too strong a part is lost.
static func effect(h: Hero, realm: int, it: Dictionary) -> Array:
	return [of(it), mini(grade_of(it), top_grade(realm))] if it and of(it) in nature(h) else [BODY, 1]


## Does the party know the best medicine for a hero and a realm?
static func knows(h: Hero, realm: int, party: Party) -> bool:
	if h.advised >= realm:
		return true
	var most: int = party.members.filter(func(m: Hero) -> bool: return m.alive()).map(func(m: Hero) -> int: return m.skill(SKILL)).max()
	return most >= KNOWS[realm - 1]


static func advice_price(realm: int) -> int:
	return maxi(20, TABLE[realm - 1][2] / 2)


static func advise(h: Hero, realm: int, party: Party) -> String:
	if Purse.total(party) < advice_price(realm):
		return ""
	Purse.pay(party, advice_price(realm), h)
	h.advised = maxi(h.advised, realm)
	return "%s now knows which medicine is best for %s." % [h.name, called(realm)]


## What keeps a hero from the next realm; "" when the ritual can be held.
static func obstacle(h: Hero) -> String:
	if h is Beast or h.realm >= TOP:
		return "there is no realm above"
	return "needs level %d" % level(h.realm + 1) if h.highest_level < level(h.realm + 1) else ""


## The medicines in the packs of the party, whomever they suit. The temple has the simplest one itself.
static func at_hand(party: Party) -> Array:
	var seen := {}
	for m: Hero in party.members:
		for it: Dictionary in m.inventory:
			if is_pill(it):
				seen[it.key] = it
	return Records.ordered(seen.values(), func(it: Dictionary) -> Array: return [-grade_of(it), it.name])


static func price(realm: int, member: bool = false) -> int:
	return ceili(TABLE[realm - 1][2] * (MEMBER if member else 1.0))


## The lowest realm the hero entered with less than the best grade, 0 if there is none.
static func missed(h: Hero) -> int:
	for realm in range(2, h.realm + 1):
		if h.boons.get(str(realm), ["", 0])[1] < top_grade(realm):
			return realm
	return 0


## Holds the ritual. ``it``: {} for the simple medicine of the house. Returns the line for the log, "" if it cannot be.
static func ritual(h: Hero, realm: int, it: Dictionary, party: Party, member: bool = false) -> String:
	var cost := price(realm, member)
	if Purse.total(party) < cost or realm != h.realm + 1 or obstacle(h):
		return ""
	if it:
		if not ([h] + party.members).any(func(m: Hero) -> bool: return m.take(it.key) > 0):
			return ""
	Purse.pay(party, cost, h)
	var does := effect(h, realm, it)
	enter(h, realm, does[0], does[1])
	for m: Hero in party.members:
		if m.alive() and m.may_learn(SKILL):
			m.skills[SKILL] = mini(m.skill_ceiling(SKILL), m.skill(SKILL) + int(SEES[int(m != h)] * SkillList.pace(m, SKILL)))
	return "%s breaks through to %s: %s." % [h.name, called(realm), effect_text(does[0], does[1])]


static func enter(h: Hero, realm: int, what: String, grade: int) -> void:
	h.realm = maxi(h.realm, realm)
	h.boons[str(realm)] = [what, grade]
	Treasure.release(h)
	if h.realm >= h.broken:
		h.broken = 0
		h.spent = 0
	h._settle_body()


# -------------------------------------------------- breaking the foundation ----
## Keeps what a hero is at the level at which a realm begins, in case it has to start again from there.
static func remember(h: Hero) -> void:
	for realm in range(2, TOP + 1):
		if h.level == level(realm) and h.highest_level == h.level and not h.before.has(str(realm)) and not h is Beast:
			var was := {}
			for k: String in h._kept():
				if k not in STAYS:
					was[k] = h.get(k).duplicate(true) if h.get(k) is Dictionary or h.get(k) is Array else h.get(k)
			was.minor = h.minor.duplicate(true)
			was.second = h.second.duplicate()
			was.xp = h.xp_for(h.level)                       # nothing beyond the level is left
			h.before[str(realm)] = was


## The realms whose foundation can be broken.
static func breakable(h: Hero) -> Array:
	return range(2, h.realm + 1).filter(func(r: int) -> bool: return h.before.has(str(r)))


static func break_price(realm: int, member: bool = false) -> int:
	return BREAK * price(realm, member)


## What a hero would lose and keep: rows for a scroll.
static func losses(h: Hero, realm: int) -> Array:
	var was: Dictionary = h.before[str(realm)]
	var out := [["Level", "%d falls to %d, in the realm of %s" % [h.level, was.level, called(realm - 1)]], ["Experience", "%d of %d are lost" % [h.xp - was.xp, h.xp]]]
	if was.cls_key != h.cls_key:
		out.append(["Profession", "%s again" % Rules.entry("classes", was.cls_key).name])
	out.append(["Life", "%d falls to about %d" % [h.max_hp, was.max_hp]])
	var skills := h.skills.keys().filter(func(k: String) -> bool: return h.skill(k) > was.skills.get(k, 0) or h.skill_tier(k) > was.tiers.get(k, 0))
	if skills:
		out.append(["Skills", "%s, back to what they were" % Words.count(skills.size(), "skill")])
	var spells: int = h.spells.size() - was.spells.size()
	if spells > 0:
		out.append(["Spells", "%s forgotten" % Words.count(spells, "spell")])
	for r in range(realm, h.realm + 1):
		if h.boons.has(str(r)):
			out.append([called(r), "its medicine is lost: %s" % effect_text(h.boons[str(r)][0], h.boons[str(r)][1])])
	return out


## Breaks the foundation of a realm: the hero falls to the level at which that realm began. Things, gold, a treasure, a companion and what is known of
## creatures stay. Returns the line for the log, "" if it cannot be.
static func fall(h: Hero, realm: int, party: Party, member: bool = false) -> String:
	var cost := break_price(realm, member)
	if realm not in breakable(h) or Purse.total(party) < cost:
		return ""
	Purse.pay(party, cost, h)
	var was: Dictionary = h.before[str(realm)]
	h.broken = maxi(h.broken, h.realm)
	h.realm = realm - 1
	for k: String in was:
		h.set(k, was[k].duplicate(true) if was[k] is Dictionary or was[k] is Array else was[k])
	for r in range(realm, TOP + 1):
		h.boons.erase(str(r))
		if r > realm:
			h.before.erase(str(r))
	h.hp = mini(h.hp, h.max_hp)
	h._refresh()
	for slot: String in h.equipment:
		var it: Variant = h.equipment[slot]
		if it and (not h.can_use(it) or Treasure.beyond(h, it)):
			h.unequip(slot)
	h._settle_body()
	h.tally()
	if h.companion and Companion.beyond(h.companion, h):
		h.companion.task = Companion.tasks(h.companion)[0]
	return "The foundation of %s breaks. %s is of level %d again, in the realm of %s." % [h.name, h.name, h.level, called(h.realm)]


## For heroes whose life nobody played: they took what one can buy on the way.
static func climb(h: Hero) -> void:
	while h.realm < at(h.highest_level):
		var to := h.realm + 1
		var could := nature(h)
		enter(h, to, could[to % could.size()], maxi(1, mini(4, top_grade(to)) - int(to > 4)))


# ------------------------------------------------------------- skills ----
## How many realms ahead a hero may be in a skill: 1 in what belongs to it.
static func ahead(h: Hero, skill: String) -> int:
	return int(SkillList.ahead(h) == skill or (h.blood != "" and h.blood_stage >= 2 and Rules.entry("bloods", h.blood).elements.any(func(e: String) -> bool: return MAGIC[e] == skill)))


## Why a tier (0 for the first) of a skill is shut by the realm, or "".
static func shut(h: Hero, skill: String, tier: int) -> String:
	var needs := tier + 1 - ahead(h, skill)
	return "needs the realm of %s" % called(needs) if h.realm < needs else ""


## A medicine for a party to find: the best one for the next realm of somebody; {} when nobody is near one.
static func found(party: Party, level_: int, rng: PyRandom) -> Dictionary:
	var wants := party.members.filter(func(h: Hero) -> bool: return h.alive() and h.realm < TOP and level(h.realm + 1) <= maxi(level_, h.level) + 3)
	if wants.is_empty():
		return {}
	var h: Hero = rng.choice(wants)
	var could := nature(h)
	return pill(key(rng.choice(could.slice(1) if could.size() > 1 else could), top_grade(h.realm + 1)))


## The table for a scroll.
static func words() -> Array:
	var tiers: Array = Rules.table("tiers")
	var more := ["", "", "", "", ", the second step of blood and body", "", "the last step of blood and body"]
	var out := ["A realm needs a level and then a ritual, in a temple or in the hall of a sect. The ritual takes a medicine that strengthens your body, your root or your blood for good."]
	for k in range(TOP):
		out.append([TABLE[k][0], "level %d. Opens %s%s." % [TABLE[k][1], "skills up to " + tiers[k].name if k < tiers.size() else "", more[k]]])
	out.append("The temple has the simplest medicine itself, so nobody is held up. A better one has to be bought, brewed or found.")
	out.append("Which medicine is best for whom has to be learnt. Priests and the masters of sects tell it for gold.")
	out.append("A ritual cannot be repeated. For a better medicine the foundation has to be broken: the hero falls back to the level at which that realm began, loses all experience beyond it and climbs again. A treasure or a companion that is too strong by then still wards off blows, but recovers very slowly.")
	out.append("What belongs to you may be one realm ahead: the one skill your profession is known for, a weapon of their choice for warriors, and with pure blood the magic of its element.")
	return out
