class_name Sects
extends RefCounted
## Where the sects of a world have their homes, which places they own, and what they teach their members. Only in the Godot game.
##
## All of it follows from the world, so nothing is saved: a home is a settlement of the people of the sect in land that suits it, and the nearest places
## of that people belong to it. Some sects take beginners and receive everybody, others take nobody below a level and shut their home to strangers.

const NATURE := {"golden_bell": ["hills", "grassland"], "cloud_sword": ["mountain", "hills"], "iron_bone": ["mountain", "hills"], "nine_herbs": ["forest", "wetland"],
	"moon_mirror": ["forest", "tundra"], "nine_tails": ["forest", "grassland"], "thousand_beasts": ["grassland", "forest", "tundra"], "yellow_springs": ["wetland", "desert", "hills"]}
const TEACHES := {"golden_bell": ["hands_feet", "pole_staff", "shield", "divine_magic"], "cloud_sword": ["sword", "snake_speed", "reflexion", "air_magic"],
	"iron_bone": ["mace_flail", "power_strike", "smithing", "earth_magic"], "nine_herbs": ["herbalism", "brewing", "cultivation", "water_magic"],
	"moon_mirror": ["mental_magic", "mind_control", "scribe", "wand_dagger"], "nine_tails": ["diplomacy", "oratory", "legerdemain", "fire_magic"],
	"thousand_beasts": ["bow", "scouting", "eagle_eye", "leatherworking"], "yellow_springs": ["ninjutsu", "kirijutsu", "throwing", "enchanting"]}
const TAKES := {"cloud_sword": 8, "moon_mirror": 6, "yellow_springs": 5, "iron_bone": 4, "star_forge": 4, "jade_scale": 5, "black_feather": 5}      # level to join; the others take beginners
const SECLUDED := ["cloud_sword", "moon_mirror", "yellow_springs"]      # their homes are shut to all but members and their guests
const GUESTS := 2                       # rank from which a member may bring guests
const PLACES := [2, 6]                  # that a sect owns beside its home, at least and at most ...
const OF := 7                           # ... one for so many of its people
const REACH := 12.0                     # tiles
const APART := 5.0                      # tiles between two homes, if possible
const PRACTICE := 3                     # points of skill, once a week
const PRACTICE_PRICE := 8               # gold for each level
const LESSON := 0.5                     # of the price of a lesson elsewhere
const TRIALS := {"legendary": [3, 2000], "divine": [4, 6000]}      # rank and gold for a trial in the home of the sect

var w: World
var homes := {}                         # sect -> site
var folk := {}                          # sect -> the people it lives among: its own, or in a world without them those who like it best
var owners := {}                        # id of a site -> sect, homes included


func _init(world: World) -> void:
	w = world
	var places := w.sites.filter(func(s: Records.Site) -> bool: return s.kind not in ["stronghold", "capital"] and Towns.tier_of(s) > 0)
	var sects := Reputation.all_factions().filter(func(f: Dictionary) -> bool: return f.kind == "sect")
	for f: Dictionary in sects:
		folk[f.key] = _among(f.people, places.filter(func(s: Records.Site) -> bool: return not owners.has(s.id)))
		var free := places.filter(func(s: Records.Site) -> bool: return (not owners.has(s.id) and lives_in(folk[f.key], s)
			and not (f.key in SECLUDED and Vector2i(s.x, s.y) in w.starts)))
		if free:
			var home: Records.Site = Records.largest(free, func(s: Records.Site) -> Array: return [_fits(f.key, s), -s.id])
			homes[f.key] = home
			owners[home.id] = f.key
	var left := {}
	for f: Dictionary in sects:
		if homes.has(f.key):
			left[f.key] = clampi(places.filter(func(s: Records.Site) -> bool: return lives_in(folk[f.key], s)).size() / OF, PLACES[0], PLACES[1])
	while left:                                             # in turns, each the nearest that is still free
		for key: String in left.keys():
			var near := places.filter(func(s: Records.Site) -> bool: return not owners.has(s.id) and lives_in(folk[key], s) and _apart(s, homes[key]) <= REACH)
			if near.is_empty() or left[key] == 0:
				left.erase(key)
				continue
			owners[Records.smallest(near, func(s: Records.Site) -> Array: return [_apart(s, homes[key]), s.id]).id] = key
			left[key] -= 1


func _among(people: String, places: Array) -> String:
	var there := {}
	for s: Records.Site in places:
		there[Towns.people_of(s.race)] = there.get(Towns.people_of(s.race), 0) + 1
	if there.is_empty() or places.any(func(s: Records.Site) -> bool: return lives_in(people, s)):
		return people
	return Records.largest(there.keys(), func(p: String) -> Array: return [Rules.table("regard").get("%s|%s" % [p, people], 0), there[p], p])


static func lives_in(people: String, s: Records.Site) -> bool:
	return Towns.people_of(s.race) == people or (people == Reputation.HALF and not Towns.halves_of(s).is_empty())


func _apart(a: Records.Site, b: Records.Site) -> float:
	return Vector2(Grid.wrap_delta(a.x - b.x, w.w, w.wrap), a.y - b.y).length()


func _fits(key: String, s: Records.Site) -> float:
	var at: int = NATURE[key].find(Biomes.CATEGORY[w.f.biome[s.y * w.w + s.x]])
	var out := 4.0 - at if at >= 0 else 0.0
	out += [0, 0.5, 1.5, 1.0][Towns.tier_of(s)] + (0.5 if Towns.people_of(s.race) == folk[key] else 0.0)
	for other: Records.Site in homes.values():
		out -= 2.0 * maxf(0.0, 1 - _apart(s, other) / APART)
	return out + w.rng(["sect-home", key, s.id]).random() * 0.5


## The sect that owns a place, or "".
func owner(site: Records.Site) -> String:
	return owners.get(site.id, "") if site else ""


## The sect whose home this is, or "".
func home_of(site: Records.Site) -> String:
	var key := owner(site)
	return key if key and homes[key] == site else ""


func territory(key: String) -> Array:
	return owners.keys().filter(func(id: int) -> bool: return owners[id] == key and w.sites[id] != homes[key]).map(func(id: int) -> Records.Site: return w.sites[id])


# ------------------------------------------------------------ teaching ----
static func practice_price(h: Hero) -> int:
	return PRACTICE_PRICE * h.level


## Why a member cannot practise this now, or "".
static func practice_obstacle(h: Hero, skill: String, week: int) -> String:
	if not h.may_learn(skill):
		return "not for %s" % Rules.a(h.cls().name)
	if int(h.renown.get("practised", -1)) == week:
		return "again next week"
	return "needs the next tier" if h.skill(skill) >= h.skill_ceiling(skill) else ""


static func practise(h: Hero, skill: String, week: int, party: Party) -> Dictionary:
	if practice_obstacle(h, skill, week) or practice_price(h) > Purse.total(party):
		return {"ok": false, "text": "Not now."}
	Purse.pay(party, practice_price(h), h)
	var before := h.skill(skill)
	h.skills[skill] = mini(h.skill_ceiling(skill), before + PRACTICE)
	h.renown.practised = week
	return {"ok": true, "text": "%s practises %s with the disciples: %d, now %d." % [h.name, Rules.entry("skills", skill).name, before, h.skill(skill)]}


static func trial(h: Hero, skill: String, tier: Dictionary, party: Party) -> Dictionary:
	var cost: int = TRIALS[tier.key][1]
	if h.trial_open(skill) != tier or cost > Purse.total(party):
		return {"ok": false, "text": "Not now."}
	Purse.pay(party, cost, h)
	h.insights["%s:%s" % [tier.key, skill]] = true
	return {"ok": true, "text": "%s passes the trial of the elders. The %s tier of %s can be opened now." % [h.name, tier.name.to_lower(), Rules.entry("skills", skill).name]}
