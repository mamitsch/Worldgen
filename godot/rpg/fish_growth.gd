class_name FishGrowth
extends RefCounted
## Fish grow with the land they live in, see ``Fishing``: older, larger and stronger where the land is dangerous, and now and then steeped in an element.
##
## ``Fishing.FISH`` says what a kind is like where it is weakest. One that bites has a level near that of the land, and all else follows from it. In the pack
## it is of an age (``AGES``), so that a few catches lie together: ``fish_carp~24~flame`` is a Hundred-Year Flame Carp. ``Rules.item`` builds it from that key.
## Steeped fish have meat like all others, and in it a reagent for alchemy (``ASPECTS``); the old ones among them have Qi enough for an essence.

const AGES := {8: "Large", 16: "Old", 24: "Hundred-Year", 32: "Five-Hundred-Year", 40: "Thousand-Year", 48: "Ten-Thousand-Year"}      # from which level; these are the grades of materials
const TOP := 50
const YOUNG := 0.75                     # of the level of the land: the youngest that bite
const ESSENCE_FROM := 24                # level of the steeped ones that have one
const AGILE := 0.2                      # agility for each level above the weakest of the kind
const HEAVY := 12.0                     # so many levels add the weight of one more fish
const STEEPED_FROM := 4                 # level of the first steeped ones
const STEEPED := [0.08, 0.005, 0.30]    # chance there, more for each level, and at most
const ABOVE := 2                        # levels a steeped one is stronger than its kin
const COLD := 6.0                       # degrees: below that frost is more frequent, above ``HOT`` flame and venom
const HOT := 16.0
const OFTEN := 4.0                      # how much more, where an element is at home
## aspect of creatures -> strength, agility, [key, name, gold, weight, about] of its reagent
const ASPECTS := {
	"flame": [1.0, 1, ["fish_ember_roe", "Ember Roe", 16, 0.1, "eggs that glow like coals, and are as hot"]],
	"frost": [1.0, 0, ["fish_frost_scale", "Frost Scale", 16, 0.05, "it never melts, and water freezes around it"]],
	"thunder": [1.0, 4, ["fish_thunder_bladder", "Thunder Bladder", 20, 0.1, "lightning is caught in it, handle it with dry hands"]],
	"venom": [1.0, 0, ["fish_venom_sac", "Venom Sac", 14, 0.1, "serves as any gland or venom does"]],
	"iron": [1.35, -1, ["fish_iron_scale", "Iron Scale", 18, 0.2, "it rings when it falls"]],
	"yin": [1.0, 1, ["fish_yin_pearl", "Yin Pearl", 24, 0.05, "a cold light from where no light is"]],
	"blood": [1.2, 2, ["fish_blood_roe", "Blood Roe", 20, 0.1, "it beats like a small heart"]]}
## Other ways to things that alchemists know: what is made, ingredients. A venom sac is a gland and needs none.
const BREWS := [
	["fire_bomb", "fish_ember_roe 2"], ["dragonfire_bomb", "fish_ember_roe 5 saltpeter 2"],
	["ice_bomb", "fish_frost_scale 2 saltpeter 1"], ["magic_nectar", "fish_frost_scale 3 mana_root 3"],
	["haste_potion", "fish_thunder_bladder 1 mana_root 1"], ["stormglass", "fish_thunder_bladder 6 gemstone 1"],
	["ironskin_draught", "fish_iron_scale 4 healing_herb 2"], ["draught_of_giants", "fish_iron_scale 2 fish_blood_roe 2"],
	["greater_mana_potion", "fish_yin_pearl 2 mana_root 2"], ["elixir_of_mana", "fish_yin_pearl 6 mana_root 4"],
	["superior_heal_potion", "fish_blood_roe 2 healing_herb 4"], ["supreme_heal_potion", "fish_blood_roe 5 healing_herb 5"], ["draught_of_heroes", "fish_blood_roe 4 fish_ember_roe 3"]]


# ------------------------------------------------------------- things ----
static func add_items(map: Dictionary) -> void:
	for aspect: String in ASPECTS:
		var r: Array = ASPECTS[aspect][2]
		var it: Dictionary = map.healing_herb.duplicate(true)
		it.merge({"key": r[0], "name": r[1], "value": r[2], "weight": r[3], "level": 1, "trade": "alchemist", "family": "", "stack": 20, "description": r[4],
			"about": "A reagent for alchemy, out of a fish: %s. 20 to a slot, worth %d gold." % [r[4], r[2]]}, true)
		if aspect == "venom":
			it.kind = "trophy"                                   # as all that ``Crafts`` takes for a gland
		map[it.key] = it


## Whether shops may have it: such reagents have to be fished for.
static func sold(key: String) -> bool:
	return not ASPECTS.values().any(func(a: Array) -> bool: return a[2][0] == key)


## [key, item, name, needs] of recipes that take the reagents.
static func recipes() -> Array:
	return BREWS.map(func(b: Array) -> Array:
		var needs := Crafts._needs(b[1])
		return ["brewing:fish:" + b[0], Rules.item(b[0]), "%s, with %s" % [Rules.item(b[0]).name, Rules.item(needs[0][0]).name], needs])


## Is it the key of a fish that is older or other than the weakest of its kind?
static func is_grown(key: String) -> bool:
	return key.begins_with("fish_") and "~" in key


# ------------------------------------------------------------- growth ----
static func age_of(level: float) -> int:
	return AGES.keys().filter(func(a: int) -> bool: return a <= level).reduce(func(a: int, b: int) -> int: return maxi(a, b), 0)


## The aspect a fish has, by its kind or for itself, or "".
static func aspect_of(f: Dictionary) -> String:
	return f.look.get_slice("|", 1) if "|" in f.look else ""


## A fish of a kind, as it is at a level.
static func grow(kind: Dictionary, level: int, aspect: String = "") -> Dictionary:
	level = maxi(kind.level, level)
	var age := age_of(level)
	var older := level - int(kind.level)
	var name_: String = kind.name
	var a: Array = ASPECTS.get(aspect, [1.0, 0])
	if aspect:
		name_ = "%s %s" % [Words.upper(aspect), name_]
	var key: String = kind.key
	if age > kind.level:
		name_ = "%s %s" % [AGES[age], name_]
	if age > kind.level or aspect:
		key += "~%d" % (age if age > kind.level else 0) + ("~" + aspect if aspect else "")
	return kind.merged({"key": key, "name": name_, "level": level, "strength": Rules.rounded(kind.strength * (3.0 + 2 * level) / (3 + 2 * kind.level) * a[0]), "agility": Rules.rounded(kind.agility + AGILE * older) + a[1],
		"kilos": kind.kilos * (1 + older / HEAVY), "portions": kind.portions + (AGES.keys().find(age) + 2) / 2 if kind.portions and age > kind.level else kind.portions,
		"look": kind.look + ("|" + aspect if aspect else ""), "gives": "essence" if aspect and level >= ESSENCE_FROM else kind.gives}, true)


## The fish that a key names, at the least level of its age.
static func of_key(key: String, kind: Dictionary) -> Dictionary:
	var words := key.split("~")
	return grow(kind, int(words[1]), words[2] if words.size() > 2 else "")


## Which elements a kind can be steeped in: none if it has one by birth, and none that would make it another kind.
static func open_to(kind: Dictionary, kinds: Array) -> Array:
	if "|" in kind.look:
		return []
	return ASPECTS.keys().filter(func(a: String) -> bool: return not kinds.any(func(k: Dictionary) -> bool: return k.look == kind.look + "|" + a))


## How often an element is found in such a place. ``place``: see ``Fishing.cast``.
static func share(aspect: String, place: Dictionary) -> float:
	var home := false
	match aspect:
		"flame", "venom": home = place.warmth > HOT and place.water != "cave"
		"frost": home = place.warmth < COLD
		"thunder": home = place.water in ["sea", "lake"]
		"iron": home = place.water in ["cave", "creek"]
		"yin": home = place.water == "cave" or place.night
		"blood": home = place.level >= 20
	return OFTEN if home else 1.0


static func steeped_chance(level: float) -> float:
	return 0.0 if level < STEEPED_FROM else minf(STEEPED[2], STEEPED[0] + STEEPED[1] * (level - STEEPED_FROM))


## One of a kind as it lives in a place.
static func one_of(kind: Dictionary, place: Dictionary, kinds: Array, rng: PyRandom) -> Dictionary:
	var land := maxf(1, place.level)
	var top := land + Fishing.ABOVE * minf(1, land / 10)          # where the land is peaceful no fish is much stronger
	var level := Rules.rounded(YOUNG * land + (top - YOUNG * land) * rng.random())
	var open := open_to(kind, kinds)
	var aspect := ""
	if open and rng.random() < steeped_chance(land):
		aspect = rng.weighted(open, open.map(func(a: String) -> float: return share(a, place)))
		level = maxi(level, kind.level) + ABOVE
	return grow(kind, mini(TOP, level), aspect)


# ------------------------------------------------------------- inside ----
## What is in a fish beside its meat: [item, pieces], the older the more.
static func inside(f: Dictionary) -> Array:
	var out := []
	var a := aspect_of(f)
	if ASPECTS.has(a):
		out.append([Rules.item(ASPECTS[a][2][0]), 1 + (AGES.keys().find(age_of(f.level)) + 1) / 2])
	if f.gives == "essence":
		out.append([Rules.item(Crafts.of_grade("essence", Gather._grade_at(f.level))), 1])
	return out
