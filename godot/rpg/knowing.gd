class_name Knowing
extends RefCounted
## What each hero has learnt about creatures. New in the Godot game.
##
## Two things grow, both by inspecting creatures and by defeating them: how well a hero knows a family, such as wolves and dogs, and how well it knows
## the very kind, such as the ice wolf. The skill Mythology grows along with them. The tier of the skill is the ceiling of both: when a hero has learnt all
## it can at its tier, the same creatures teach nothing more until the next tier is opened. Everybody can learn it, but most classes are slow. A bloodline
## Each hero knows only what it has learnt itself: who inspects sees by its own knowledge and is the only one to learn, a victory teaches all. A bloodline
## or a Dao that is related to a family makes for a head start and for quick learning. ``Lore`` tells what the knowledge reveals.

const SKILL := "mythology"                                  # to inspect is what one does, Mythology what one learns by it
const QUICK := ["ranger", "alchemist", "bard", "bishop"]
const SLOW := ["fighter", "valkyrie", "lord", "samurai"]
const PACES := [1.0, 0.6, 0.35]                             # the quick, the others, the slow
const BLOOD_START := 15.0                                   # points of a family the blood knows from birth ...
const DAO_START := 10.0
const BLOOD_PACE := 2.0                                     # ... and how much faster it learns
const DAO_PACE := 1.5
enum { SEEN, STUDIED, BEATEN }
const TEACHES := [[2.0, 1.0, 0.1], [6.0, 2.5, 0.4], [1.5, 0.75, 0.12]]     # points for the kind, for the family, for the skill
const HARDER := 50.0                                        # so many points of skill make the next ones take twice as long
const LESSONS := 3                                          # so often one creature can teach something, each time half as much; again only if it shows more
const FOES := 4                                             # so many beaten ones of a kind count in one fight

static var _family_of := {}


## Mythology grows by meeting creatures here, not by study as in the Python game.
static func rewrite(skill: Dictionary) -> void:
	skill.merge({"use": "knowing creatures; grows by inspecting and defeating them", "by_use": true, "by_study": false}, true)


static func families() -> Array:
	return Tables.of("families").families


## The family of a kind of creature.
static func family_of(key: String, kinds: Array = []) -> Dictionary:
	if _family_of.is_empty():
		var by_key := {}
		for f: Dictionary in families():
			by_key[f.key] = f
			for k: String in f.members:
				_family_of[k] = f
		var fauna: Dictionary = Tables.of("fauna")
		for s: Dictionary in fauna.species + fauna.deep:
			if not _family_of.has(s.key):
				_family_of[s.key] = by_key[Tables.of("families").kinds[s.kind]]
		for k: String in Tables.of("families").kinds:
			_family_of["=" + k] = by_key[Tables.of("families").kinds[k]]
	if _family_of.has(key):
		return _family_of[key]
	return _family_of.get("=" + str(kinds[0]) if kinds else "", _family_of["=monster"])


## Can this one learn it? Spirit beasts go by their nose.
static func learns(h: Hero) -> bool:
	return not h is Beast and h.may_learn(SKILL)


## How far familiarity can grow at the tier of the hero.
static func ceiling(h: Hero) -> int:
	return h.skill_ceiling(SKILL)


static func related(h: Hero, f: Dictionary) -> String:
	return "blood" if h.blood in f.bloods else "dao" if h.element in f.elements else ""


static func pace(h: Hero, f: Dictionary) -> float:
	var p: float = PACES[0 if h.cls_key in QUICK else 2 if h.cls_key in SLOW else 1]
	return p * {"blood": BLOOD_PACE, "dao": DAO_PACE}.get(related(h, f), 1.0)


static func of_family(h: Hero, f: Dictionary) -> float:
	if not learns(h):
		return 0.0
	return maxf(h.lore.get("families", {}).get(f.key, 0.0), {"blood": BLOOD_START, "dao": DAO_START}.get(related(h, f), 0.0))


static func of_kind(h: Hero, key: String) -> float:
	return h.lore.get("kinds", {}).get(key, 0.0) if learns(h) else 0.0


# --------------------------------------------- what the knowledge is good for ----
## Percent on top of the chance to tame such a creature.
static func to_tame(h: Hero, key: String, kinds: Array) -> float:
	return (of_kind(h, key) / 5 + of_family(h, family_of(key, kinds)) / 10) if Ranks.on else 0.0


## Percent chance that a blow which hits finds a weak spot and does double damage. Knowledge never makes a hit itself more likely.
static func to_crit(a: Actor, m: Actor) -> int:
	if not Ranks.on or not a is Hero or not m is Monster or m.crit_immune():
		return 0
	return Rules.rounded(of_kind(a, m.template.key) / 10 + of_family(a, family_of(m.template.key, m.template.kinds)) / 25)


## Factor on the chance to get hides, trophies and essence out of a creature: 1 to 2, by the one who knows it best.
static func to_harvest(who: Array, m: Monster) -> float:
	var best := 0.0
	for h: Variant in who if Ranks.on else []:
		if h is Hero and h.alive():
			best = maxf(best, of_kind(h, m.template.key) + of_family(h, family_of(m.template.key, m.template.kinds)) / 2)
	return 1 + minf(1.0, best / 150)


## A lesson. ``how``: SEEN on the land, STUDIED in a fight, BEATEN. ``share``: how much of a full lesson. Returns lines for the log.
static func teach(h: Hero, key: String, kinds: Array, how: int, share: float = 1.0) -> Array:
	if not learns(h) or not h.alive() or share <= 0:
		return []
	var f := family_of(key, kinds)
	var top := float(ceiling(h))
	var known: Dictionary = h.lore.get_or_add("kinds", {})
	var kin: Dictionary = h.lore.get_or_add("families", {})
	var was := [of_kind(h, key), of_family(h, f)]
	var fast := pace(h, f) * share
	known[key] = maxf(was[0], minf(top, was[0] + TEACHES[how][0] * fast))
	kin[f.key] = maxf(was[1], minf(top, was[1] + TEACHES[how][1] * fast))
	if known[key] == was[0] and kin[f.key] == was[1]:
		return []                                           # nothing left to learn from it at this tier
	h.lore.part = h.lore.get("part", 0.0) + TEACHES[how][2] * pace(h, f) * minf(1, share) / (1 + h.skill(SKILL) / HARDER)      # a pack teaches no more than one
	var up := mini(int(h.lore.part), h.skill_ceiling(SKILL) - h.skill(SKILL))
	h.lore.part -= int(h.lore.part)
	if up <= 0:
		return []
	h.skills[SKILL] = h.skill(SKILL) + up
	return ["%s improves in Mythology." % h.name] if h.skill(SKILL) < h.skill_ceiling(SKILL) else ["%s knows all that Mythology can teach at this tier. The next one can be opened on the page Growth." % h.name]


## A look at a creature this hero has already looked at ``times`` times, in this fight or on this meeting. The first teaches; another one only if the hero
## then sees more in it than before. Returns lines for the log, or null when there was nothing new.
static func look(h: Hero, key: String, kinds: Array, how: int, times: int) -> Variant:
	if times == 0:
		return teach(h, key, kinds, how)
	var had := h.lore.duplicate(true)
	var skill := h.skill(SKILL)
	var saw := Lore.facts(h, key, kinds).size()
	var out := teach(h, key, kinds, how, share(times))
	if Lore.facts(h, key, kinds).size() > saw:
		return out
	h.lore = had
	if h.skill(SKILL) != skill:
		h.skills[SKILL] = skill
	return null


## Heroes of a journey saved before there was this skill have seen something of the world.
static func catch_up(h: Hero) -> void:
	if not learns(h) or h.lore or h.level < 2:
		return
	var p: float = (h.level - 1) * PACES[0 if h.cls_key in QUICK else 2 if h.cls_key in SLOW else 1]
	h.skills[SKILL] = mini(ceiling(h), roundi(p * 3))
	h.lore = {"families": {}, "kinds": {}, "part": 0.0}
	for f: Dictionary in families():
		h.lore.families[f.key] = minf(ceiling(h), p * 2)


## Everybody who fought learns from the fallen. ``fallen``: templates of monsters.
static func beaten(party: Party, fallen: Array) -> Array:
	var heads := {}
	var kinds := {}
	for t: Dictionary in fallen:
		heads[t.key] = heads.get(t.key, 0) + 1
		kinds[t.key] = t.kinds
	var out := []
	for key: String in heads:
		for h: Hero in party.members:
			for line: String in teach(h, key, kinds[key], BEATEN, mini(FOES, heads[key])):
				if line not in out:
					out.append(line)
	return out


## The lesson a creature still gives after so many.
static func share(times: int) -> float:
	return pow(0.5, times) if times < LESSONS else 0.0


## What a hero has learnt: [name of the family, points, "blood" or "dao" or "", [[name of a kind, points], ...]], the best known first.
static func book(h: Hero) -> Array:
	var names := {}
	var fauna: Dictionary = Tables.of("fauna")
	for s: Dictionary in fauna.species + fauna.deep:
		names[s.key] = s.name
	var out := []
	for f: Dictionary in families():
		var row := [f.name, of_family(h, f), related(h, f), []]
		for key: String in h.lore.get("kinds", {}):
			if family_of(key).key == f.key and h.lore.kinds[key] >= 1:
				row[3].append([names.get(key, key.replace("_", " ")), h.lore.kinds[key]])
		if row[1] >= 1 or row[3]:
			row[3] = Records.ordered(row[3], func(k: Array) -> Array: return [-k[1], k[0]])
			out.append(row)
	return Records.ordered(out, func(r: Array) -> Array: return [-r[1], r[0]])
