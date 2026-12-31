class_name Rules
extends RefCounted
## The tables of the heroes, see ``worldgen/rpg`` and ``tools/build_godot.py``, and the dice.
##
## An entry is a dictionary with the fields of the Python class. Whole numbers are ints here, not floats as JSON gives them.

const ATTRIBUTES := ["str", "int", "pie", "vit", "dex", "spd", "per", "kar"]
const ATTRIBUTE_NAMES := {"str": "Strength", "int": "Intelligence", "pie": "Piety", "vit": "Vitality", "dex": "Dexterity", "spd": "Speed",
	"per": "Personality", "kar": "Karma"}
const REALMS := ["fire", "water", "air", "earth", "mental", "divine"]
const SLOTS := ["weapon", "offhand", "head", "torso", "legs", "hands", "feet", "cloak", "accessory", "accessory2"]
enum { SHORT, EXTENDED, THROWN, LONG }                      # how far a weapon reaches
enum { BASIC, EXPERT, MASTER, GRANDMASTER, LEGENDARY, DIVINE }
const PERMANENT := -1                                       # a condition that needs a cure
const HELPLESS := ["asleep", "paralyzed", "stoned"]
const AILMENTS := ["asleep", "paralyzed", "poisoned", "stoned", "insane", "blinded", "nauseated", "irritated", "afraid", "diseased", "silenced", "slowed",
	"weakened", "charmed"]
const MODE_STEP := 5
const SIGHT := {"day": "by daylight", "night": "by moonlight too", "dark": "in total darkness too"}

static var _maps := {}
static var _made := {}


static func whole(v: Variant) -> Variant:
	if v is float:
		return int(v) if v == floorf(v) else v
	if v is Array:
		return v.map(whole)
	if v is Dictionary:
		var out := {}
		for k: Variant in v:
			out[k] = whole(v[k])
		return out
	return v


static func table(name: String) -> Variant:
	if not _maps.has("="):
		_maps["="] = whole(Tables.of("rpg"))
		_maps["="].merge(whole(Tables.of("fight")))
		_maps["="].merge(whole(Tables.of("fate")))
		_maps["="].merge(whole(Tables.of("town")))
		for s: Dictionary in _maps["="].skills if Ranks.on else []:
			if s.key == Knowing.SKILL:
				Knowing.rewrite(s)
		if Ranks.on:
			SkillList.rewrite(_maps["="])
			Treasure.add_tools(_maps["="])
	return _maps["="][name]


## An entry of a table by its key, such as ``entry("classes", "mage")``.
static func entry(name: String, key: String) -> Dictionary:
	if not _maps.has(name):
		var map := {}
		for row: Dictionary in whole(Tables.of("items")) if name == "items" else table(name):
			map[row.key] = row
		_maps[name] = map
		for row: Dictionary in map.values() if name == "fated" and Ranks.on else []:
			Treasure.reword(row)
		if Ranks.on and name in ["items", "fated"]:
			if name == "items":
				Talismans.add_items(map)
				Fishing.add_items(map)
				SmallGame.add_items(map)
				Climb.add_items(map)
			SkillList.rewrite_items(map)
	return _maps[name][key]


## An item of the catalogue, or a made piece, whose key says how it was made, see ``Forge``.
static func item(key: String) -> Dictionary:
	if key.begins_with(Unknown.VEIL):                       # found, and nobody knows yet what it is
		return Unknown.build(key)
	if key.begins_with("fate_"):                            # a gift of fate, see ``Fate``
		return entry("fated", key)
	if key.begins_with(Realms.PILL):                        # a pill for a breakthrough
		return Realms.pill(key)
	if Herbs.is_simple(key):                                 # crushed from plants, no shop has it
		return Herbs.simple(key)
	if "~" not in key:
		return entry("items", key)
	if FishGrowth.is_grown(key):
		if not _made.has(key):
			_made[key] = Fishing.item(key)
		return _made[key]
	if not _made.has(key):
		_made[key] = Forge.build(key)
	return _made[key]


static func has_item(key: String) -> bool:
	items()
	key = key.trim_prefix(Unknown.VEIL)
	return key.begins_with("fate_") or key.begins_with(Realms.PILL) or Herbs.is_simple(key) or _maps["items"].has(key.get_slice("~", 0))


## The whole catalogue, in its order.
static func items() -> Array:
	entry("items", "torch")
	return _maps["items"].values().filter(func(it: Dictionary) -> bool: return not SkillList.gone(it)) if Ranks.on else _maps["items"].values()


static func rule(name: String) -> Variant:
	return table("rules")[name]


static func families() -> Array:
	return REALMS.map(func(r: String) -> String: return r + "_magic")


static func is_family(skill: String) -> bool:
	return skill.ends_with("_magic")


static func stat_bonus(value: int) -> int:
	return maxi(0, (value - 13) / 2)


## [number of dice, sides, bonus] of a text such as "2d6+1".
static func dice(text: Variant) -> Array:
	var plus := 0
	var core := str(text).replace(" ", "")
	var at := maxi(core.rfind("+"), core.rfind("-"))
	if at >= 0:
		plus = int(core.substr(at))
		core = core.left(at)
	if "d" in core:
		return [int(core.get_slice("d", 0)), int(core.get_slice("d", 1)), plus]
	return [0, 0, plus + int(core)]


static func roll(text: Variant, rng: PyRandom, times: int = 1) -> int:
	var d: Array = text if text is Array else dice(text)
	var sum: int = d[2] * times
	for _k in range(d[0] * times):
		sum += rng.randint(1, d[1])
	return sum


static func dice_text(d: Array) -> String:
	var core := "%dd%d" % [d[0], d[1]] if d[0] else ""
	if d[2] or core == "":
		core += "%+d" % d[2] if core else str(d[2])
	return core


## The mean of a roll.
static func mean(d: Array) -> float:
	return d[0] * (d[1] + 1) / 2.0 + d[2]


static func rounded(v: float) -> int:
	return int(Grid.rint(v))


## What part of a monster's experience a hero of a level gets: danger pays, bullying does not.
## ``members``: of the party; the fewer they are, the longer a hero learns from what is weaker.
static func xp_share(level: int, foe: int, members: int = Party.SIZE) -> float:
	var k: int = rule("xp_double_until")
	if Ranks.on and foe > level:
		return _worth(maxi(2, mini(foe, k - 1)) - maxi(2, mini(level, k - 1)), foe - level, Realms.at(foe) - Realms.at(level))
	var gap := level - foe
	if gap > 0:
		var built_in := maxi(0, mini(level, k - 1) - mini(foe, k - 1))
		var free: int = rule("xp_gap_free") + (Party.SIZE - members if Ranks.on else 0)
		return pow(0.5, maxf(0.0, (gap - free) / float(rule("xp_gap_halves")) - built_in)) if gap > free else 1.0
	return 1.0 + rule("xp_daring") * mini(rule("xp_daring_max"), maxi(0, foe - maxi(level, k)))


## Who fights beside few others has to do more, and learns more by it, beside having to share with fewer. So a small party is soon stronger than the land
## around it, and that is how it beats a dungeon made for six. By the number of heroes in the party, also the dead; measured by ``tests/career.gd``.
static var FEW := [1.0, 6.0, 4.0, 3.0, 2.0, 1.4, 1.0]


static func few(members: int) -> float:
	return FEW[clampi(members, 1, Party.SIZE)] if Ranks.on else 1.0


const DARES := 1.3                      # what each level counts by which a foe stands above the party, where its own experience no longer doubles
const DARES_MAX := 5
const DOUBLES_MAX := 3                  # what stands higher is worth no more: nobody should live by tricks against what it cannot fight
const TIER := 0.2                       # more for each realm by which it stands higher


## What the stronger foe is worth, beside its own experience, which has ``doubled`` so many times on the way from the party's level to its own.
static func _worth(doubled: int, above: int, realms: int) -> float:
	var more := mini(maxi(0, above - doubled), DARES_MAX - mini(doubled, DOUBLES_MAX))
	return pow(0.5, maxi(0, doubled - DOUBLES_MAX)) * pow(DARES, more) * (1 + TIER * mini(2, realms))


static func a(word: String) -> String:
	return ("an " if word.left(1).to_lower() in ["a", "e", "i", "o", "u"] else "a ") + word


## What a blood gives at a stage, the gift first. Stage 0: what a half has while it sleeps.
static func stage_words(blood: Dictionary, stage: int) -> String:
	var out := []
	if stage:
		out.append(blood.texts[stage - 1])
	var mods: Dictionary = blood.mods[stage - 1] if stage else blood.asleep
	for k: String in mods:
		var v: int = mods[k]
		if k == "poison" and v == 100:
			out.append("immune to poison")
		elif k != "ac" and not (stage and k == "physical" and blood.gift == "shell"):
			match k:
				"health": out.append("no disease")
				"physical": out.append("blows %d %% weaker" % v)
				"poison": out.append("poison %d %% shorter" % v)
				"resist_all": out.append("resistance to all magic %+d %%" % v)
				_: out.append("%s resistance %+d %%" % [k.substr(7), v])
	return "; ".join(out)


## A bloodline changes the attributes of a new hero; an ancestry does not, it is in the people already.
static func blood_attributes(race: String, blood: String) -> Dictionary:
	var out := {}
	var weight: int = entry("peoples", race).weight
	if blood and weight:
		var b := entry("bloods", blood)
		for a_: String in b.up:
			out[a_] = weight
		for a_: String in b.down:
			out[a_] = -weight
	return out


## What a new hero of a people and blood starts with, before any bonus point.
static func starting_attributes(race: String, blood: String = "") -> Dictionary:
	var out: Dictionary = table("human").duplicate()
	for more: Dictionary in [entry("peoples", race).attributes, blood_attributes(race, blood)]:
		for k: String in more:
			out[k] += more[k]
	return out


static func points_needed(race: String, cls: String, blood: String = "") -> int:
	var base := starting_attributes(race, blood)
	var sum := 0
	var asks: Dictionary = entry("classes", cls).requirements
	for k: String in asks:
		sum += maxi(0, asks[k] - base[k])
	return sum


static func roll_bonus_points(rng: PyRandom) -> int:
	var points := 5 + rng.randint(1, 6)
	while rng.random() < 0.12 and points < 30:
		points += 5
	return points


## Spells of a book in the order of the table, up to a level.
static func spells_of(book: String, top: int = 7) -> Array:
	return table("spells").filter(func(s: Dictionary) -> bool: return book in s.books and s.level <= top)


## Two sets of spell modifiers together: strengths multiply, the better spread and pierce count, the rest adds up.
static func merged(a_: Dictionary, b: Dictionary) -> Dictionary:
	var out := a_.duplicate()
	for k: String in b:
		if not out.has(k):
			out[k] = b[k]
		elif k in ["damage", "heal", "single"]:
			out[k] *= b[k]
		elif k == "splash":
			out[k] = maxf(out[k], b[k])
		elif k == "pierce":
			out[k] = minf(out[k], b[k])
		elif k == "leaves":
			out[k] = b[k] if b[k][1] > out[k][1] else out[k]
		else:
			out[k] += b[k]
	return out


## (strong, weak) element, weighted by the attributes each one favours.
static func roll_root(rng: PyRandom, attributes: Dictionary) -> String:
	var elements: Array = table("elements")
	var weights := []
	for e: Dictionary in elements:
		var top := 0
		for k: String in e.mods:
			if k in ATTRIBUTES:
				top = maxi(top, attributes[k])
		weights.append(1 + maxi(0, top - 9))
	var strong: Dictionary = rng.weighted(elements, weights)
	rng.random()                                            # the weak one, which humans do not have
	return strong.key
