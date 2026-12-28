class_name Fishing
extends RefCounted
## Fishing: rods, bait, what lives in which water, and the struggle with a fish on the hook. Only in the Godot game. How fish grow with the land is in ``FishGrowth``.
##
## A cast takes some time and a piece of bait. When a fish bites, a bar fills and empties again and again, and somewhere on it lies a range. Who pulls while
## the mark is in the range brings the fish nearer, and the range moves to another place; who pulls beside it, or waits too long, lets the line suffer, and the fish gains
## a pull.
##
## - How wide the range is: the skill, the bait and what the hero knows of this fish, against its level and agility.
## - How fast the bar fills: the agility of the hero (Dexterity and Speed) against that of the fish.
## - How many pulls it takes: the strength of the fish against that of the rod.
##
##     var f := Fishing.cast(hero, bait, Fishing.shoal(...), missed, rng, place)      # {}: nothing bites
##     var s := Fishing.Struggle.new(hero, f, rod, bait, rng)
##     s.pass_time(delta); s.pull()                                         # until s.over; then s.won
##     Fishing.land(hero, party, f, rng)                               # it is in the pack

const SKILL := "fishing"
const REACH := 2                        # columns from which a line is cast
const MINUTES := 20                     # for a cast
const ABOVE := 3                        # so much stronger than the land around it is what bites at most, see also ``FishGrowth.one_of``
const PATCH := 24                       # columns: here the fish grow wary of who takes many of them
const WARY := 4                         # each so many fish out of one patch halve the chance of a bite ...
const FORGET := 6 * 60                  # ... and after these minutes one of them is forgotten
const LIKED := 4.0                      # how much more often comes who likes the bait
const DISLIKED := 0.5                   # a fish that likes something else
const LOSES_LURE := 0.25                # chance that a fish that gets away takes the lure along
enum { LOST, CAUGHT }
const TEACHES := [[1.0, 0.25], [4.0, 1.6]]      # points for the fish, for the skill
const EASY := [12, 30]                  # points above what a fish takes: from there on it teaches the skill half, and a fifth

const WATERS := {"creek": "creek", "river": "river", "pond": "pond", "lake": "lake", "sea": "sea", "cave": "water below the ground"}
## key, name, level, gold, how strong it is, how often the line holds, what it is made of (craft: leatherworking), about
const RODS := [
	["rod_bamboo", "Bamboo Rod", 1, 15, 8, 3, "wood 2 fibre 1", "a cane, a line and a hook"],
	["rod_ash", "Ashwood Rod", 8, 140, 16, 3, "wood 3 hide 1 fibre 2", "springy wood that gives before it breaks"],
	["rod_horn", "Horn Rod", 16, 620, 28, 4, "wood 3 thick_hide 2 fibre 3", "wood and horn glued together like a bow"],
	["rod_silk", "Sky Silk Rod", 28, 2600, 48, 4, "wood 3 drake_hide 2 astral_essence 1", "its line is spun from Qi and silk"],
	["rod_dragon", "Dragon Sinew Rod", 40, 9500, 80, 5, "wood 3 titan_hide 2 eternal_essence 1", "it was made for what no net holds"]]
## key, name, level, gold, pieces in a bundle, quality 1 to 4, sort, stays on the hook, about
const BAITS := [
	["bait_dough", "Dough Balls", 1, 1, 6, 1, "dough", false, "flour and honey"],
	["bait_worm", "Earthworms", 1, 1, 6, 1, "worm", false, "dug up behind the stable"],
	["lure_feather", "Feather Fly", 3, 30, 1, 2, "insect", true, "a hook dressed as an insect"],
	["lure_spoon", "Brass Spoon", 7, 110, 1, 2, "meat", true, "it flutters like a hurt little fish"],
	["lure_moon", "Moonstone Lure", 17, 650, 1, 3, "glow", true, "a gem that shines in deep water"]]
const SORTS := {"dough": "dough", "worm": "worms", "insect": "insects", "meat": "meat", "glow": "what glows"}
## As they are where they are weakest: key, name, level, strength, agility, waters, warmth of the land, likes, portions of food, how often, only at night, picture, kilograms, what it gives beside food, about
const FISH := [
	["minnow", "Silver Minnow", 1, 2, 12, "creek river pond lake", [-20, 60], "insect dough", 1, 9, false, "brook_trout", 0.1, "", "Small and quick, and never alone"],
	["carp", "River Carp", 1, 5, 6, "river pond lake", [2, 60], "dough worm", 2, 10, false, "carp", 4, "", "It takes its time, and so must whoever wants it"],
	["loach", "Mud Loach", 1, 3, 9, "creek pond river", [-4, 60], "worm", 1, 7, false, "longnose_gar", 0.2, "", "It lies in the mud and feels thunder coming"],
	["mackerel", "Mackerel", 1, 4, 13, "sea", [-4, 60], "insect meat", 1, 10, false, "tuna", 0.6, "", "Comes in shoals along the coast"],
	["trout", "Brook Trout", 2, 5, 13, "creek river lake", [-10, 16], "insect", 2, 9, false, "brook_trout", 1.2, "", "Stands in cold, fast water"],
	["cod", "Cod", 3, 9, 7, "sea", [-10, 14], "worm meat", 3, 9, false, "cod", 6, "", "Feeds whole villages through the winter"],
	["cavefish", "Pale Cave Fish", 3, 4, 8, "cave", [-60, 60], "glow insect", 1, 10, false, "brook_trout|frost", 0.3, "", "It has no eyes, but it hears the hook fall"],
	["salmon", "Salmon", 4, 11, 14, "river sea", [-12, 14], "insect", 3, 7, false, "salmon", 7, "", "Swims up the rivers it was born in"],
	["catfish", "Whiskered Catfish", 5, 15, 6, "river pond lake", [6, 60], "meat worm", 4, 8, true, "sturgeon", 18, "", "Hunts at night by the feel of its whiskers"],
	["puffer", "Lantern Puffer", 6, 7, 8, "sea", [12, 60], "meat", 0, 5, false, "cod|venom", 0.8, "gland", "No food, but alchemists pay for its poison"],
	["pike", "Pike", 7, 17, 16, "river lake pond", [-8, 20], "meat", 3, 7, false, "pike", 8, "", "Waits among the reeds and strikes once"],
	["cave_eel", "Blind Eel", 8, 18, 13, "cave", [-60, 60], "meat worm", 3, 7, false, "longnose_gar|yin", 4, "", "As old as the pool it lives in"],
	["gar", "Long-nosed Gar", 9, 20, 13, "river lake", [14, 60], "meat", 3, 6, false, "longnose_gar", 12, "", "All teeth and armour"],
	["tuna", "Tuna", 10, 28, 18, "sea", [10, 60], "meat", 6, 7, false, "tuna", 90, "", "Never stops swimming, not even on the hook"],
	["moon_carp", "Moon Carp", 11, 16, 11, "pond lake river", [-4, 60], "glow", 2, 3, true, "carp|frost", 5, "essence", "Rises on clear nights to drink the light of the moon"],
	["sturgeon", "Sturgeon", 13, 32, 8, "river lake", [-6, 22], "worm meat", 7, 6, false, "sturgeon", 80, "", "Older than the bridge, and heavier than the angler"],
	["ember_carp", "Ember Carp", 16, 24, 14, "river lake pond", [12, 60], "insect dough", 2, 3, false, "carp|flame", 6, "essence", "Water steams where it has slept"],
	["thunder_gar", "Thunder Gar", 20, 38, 22, "river lake sea", [4, 60], "meat glow", 3, 3, false, "longnose_gar|thunder", 15, "essence", "Holding on to the line is half of the art"],
	["frost_cod", "Frost Cod", 22, 42, 9, "sea lake", [-60, 6], "worm glow", 5, 3, false, "cod|frost", 25, "essence", "Its flesh stays cold for a month"],
	["sword_tuna", "Flying Sword Tuna", 25, 52, 26, "sea", [8, 60], "meat", 6, 3, false, "tuna|iron", 110, "essence", "Leaves the water like a sword leaves its sheath"],
	["ghost_pike", "Ghost Pike", 27, 50, 20, "lake river cave", [-60, 60], "meat glow", 0, 3, true, "pike|yin", 9, "essence", "It died long ago and is still hungry"],
	["iron_sturgeon", "Iron Sturgeon", 31, 74, 10, "river lake", [-20, 40], "worm meat", 6, 3, false, "sturgeon|iron", 160, "essence", "Smiths ask for its scales"],
	["blood_salmon", "Blood Salmon", 35, 66, 24, "river sea", [-12, 30], "insect meat", 4, 2, false, "salmon|blood", 14, "essence", "Drawn to old battlefields upstream"],
	["elder_carp", "Dragon Gate Carp", 40, 92, 18, "river lake", [-10, 60], "dough insect glow", 3, 2, false, "carp|ancient", 40, "essence", "One leap from being a dragon, and it knows"],
	["kun_fry", "Fry of the Kun", 46, 120, 15, "sea", [-60, 60], "glow meat", 9, 1, false, "sea_monster", 400, "essence", "The child of a fish a thousand miles long"]]

static var _of := {}                    # key of the item -> what is known of the fish, only the kinds
static var _grown := {}                 # the same for those that ``FishGrowth`` made of them


# ------------------------------------------------------------- things ----
## Adds rods, bait and fish to the catalogue.
static func add_items(map: Dictionary) -> void:
	for r: Array in RODS:
		_add(map, map.torch, {"key": r[0], "name": r[1], "kind": "rod", "level": r[2], "value": r[3], "weight": 1.5, "strength": r[4], "holds": "", "line": r[5], "bundle": 1, "stack": 1, "stackable": false,
			"description": r[7], "about": "%s. For fishing: strength %d, the line holds %d times. Worth %d gold." % [Words.upper(r[7]), r[4], r[5], r[3]]})
	for b: Array in BAITS:
		_add(map, map.wood, {"key": b[0], "name": b[1], "level": b[2], "value": b[3], "weight": 0.05, "bundle": b[4], "stack": 20, "bait": b[5], "bait_sort": b[6], "lasts": b[7], "description": b[8],
			"about": "%s. %s of quality %d, for fish that like %s.%s" % [Words.upper(b[8]), "A lure" if b[7] else "Bait", b[5], SORTS[b[6]], " It is lost only when a fish tears it off." if b[7] else ""]})
	for f: Array in FISH:
		var fish := {"key": "fish_" + f[0], "name": f[1], "level": f[2], "strength": f[3], "agility": f[4], "waters": Array(f[5].split(" ")), "warmth": f[6], "likes": Array(f[7].split(" ")), "portions": f[8], "often": f[9],
			"night": f[10], "look": "creature:" + f[11], "kilos": float(f[12]), "gives": f[13], "about": f[14]}
		_of[fish.key] = fish
	FishGrowth.add_items(map)
	for key: String in _of:
		map[key] = map.wood.merged(_thing(_of[key], map), true)


## The fields of a fish as a thing in the pack.
static func _thing(f: Dictionary, map: Dictionary) -> Dictionary:
	var worth := Rules.rounded(4 + 2 * f.level + 0.12 * f.level * f.level)
	var use := ["%d portion%s of food" % [f.portions, "" if f.portions == 1 else "s"]] if f.portions else []
	var aspect := FishGrowth.aspect_of(f)
	if FishGrowth.ASPECTS.has(aspect):
		worth += FishGrowth.ASPECTS[aspect][2][2]
		use.append(map[FishGrowth.ASPECTS[aspect][2][0]].name)
	if f.gives == "essence":
		use.append("an essence")
	return {"key": f.key, "name": f.name, "kind": "trophy", "trade": "alchemist" if f.gives == "gland" else "general", "level": f.level, "value": worth, "weight": clampf(f.kilos, 0.2, 6.0), "stack": 5,
		"description": f.about, "about": "%s.%s Worth %d gold." % [f.about, " Cleaned it gives %s." % _list(use) if use else "", worth]}


static func _list(parts: Array) -> String:
	return " and ".join([", ".join(parts.slice(0, -1)), parts[-1]]) if parts.size() > 1 else parts[0]


## An older or steeped fish as a thing, for ``Rules.item``.
static func item(key: String) -> Dictionary:
	return Rules.item("wood").merged(_thing(fish(key), Rules._maps["items"]), true)


static func _add(map: Dictionary, like: Dictionary, changes: Dictionary) -> void:
	var it := like.duplicate(true)
	it.merge(changes, true)
	map[it.key] = it


## The fish an item is, or {}.
static func fish(key: String) -> Dictionary:
	if _of.is_empty():
		Rules.items()
	if not FishGrowth.is_grown(key):
		return _of.get(key, {})
	if not _grown.has(key):
		_grown[key] = FishGrowth.of_key(key, _of[kind(key)])
	return _grown[key]


## The kind that a fish is of, whatever its age: that is what heroes come to know.
static func kind(key: String) -> String:
	return key.get_slice("~", 0)


static func is_bait(it: Dictionary) -> bool:
	return it.get("bait", 0) > 0


static func is_rod(it: Dictionary) -> bool:
	return it.kind == "rod"


## Rods for ``Crafts``: [key, what they are made of].
static func recipes() -> Array:
	return RODS.map(func(r: Array) -> Array: return [r[0], r[6]])


## The strongest rod in the packs of the party, or {}.
static func rod(party: Party) -> Dictionary:
	var out := {}
	for h in party.members:
		for it: Dictionary in h.inventory if h.alive() else []:
			if is_rod(it) and (out.is_empty() or it.strength > out.strength):
				out = it
	return out


## The bait the party carries: [item, pieces], the best first.
static func baits(party: Party) -> Array:
	var sum := {}
	for h in party.members:
		for k: String in h.ammo if h.alive() else {}:
			if h.ammo[k] > 0 and is_bait(Rules.item(k)):
				sum[k] = sum.get(k, 0) + h.ammo[k]
	return Records.ordered(sum.keys().map(func(k: String) -> Array: return [Rules.item(k), sum[k]]), func(t: Array) -> Array: return [-t[0].bait, t[0].name])


static func use_up(party: Party, bait: Dictionary) -> void:
	for h in party.members:
		if h.alive() and h.ammo.get(bait.key, 0) > 0:
			h.take(bait.key)
			return


# ----------------------------------------------------------- the water ----
## What kind of water a column holds: a key of ``WATERS``, or "" for land and ice.
static func water(_world: World, g: Ground, i: int) -> String:
	if not g.wet[i]:
		return ""
	if g is Below:
		return "cave"
	return Ground.WATERS[g.water[i]]


static func patch(at: Vector2i, depth: int) -> String:
	return "%d %d %d" % [at.x / PATCH, at.y / PATCH, depth]


## How many fish of a patch are still missed there. ``row``: [how many, the minute the last was caught].
static func missed(row: Array, minutes: int) -> int:
	return maxi(0, row[0] - (minutes - row[1]) / FORGET) if row else 0


# ------------------------------------------------------------ who fishes ----
static func anglers(party: Party) -> Array:
	return party.members.filter(func(h: Hero) -> bool: return h.alive() and not h is Beast)


static func best(party: Party) -> Hero:
	var able := anglers(party)
	return Records.largest(able, func(h: Hero) -> int: return Gather.ability(h, SKILL)) if able else null


static func agility(h: Hero) -> float:
	return (h.attr("dex") + h.attr("spd")) / 2.0


static func of_fish(h: Hero, key: String) -> float:
	return h.lore.get("fish", {}).get(kind(key), 0.0)


## [how many, the heaviest in kilograms] of a kind that somebody has caught.
static func record(h: Hero, key: String) -> Array:
	return h.lore.get("catch", {}).get(kind(key), [0, 0.0])


## Does somebody know what is on the hook before it is out of the water? Who has caught one before, and who has the Spirit Sense for it.
static func senses(h: Hero, key: String) -> bool:
	return record(h, key)[0] > 0 or SkillList.step(h, "scouting") >= 2


# ---------------------------------------------------------------- casting ----
## The kinds that can bite: [fish, weight].
static func shoal(water_: String, level: float, warmth: float, night: bool, bait: Dictionary = {}) -> Array:
	Rules.items()
	var out := []
	for key: String in _of:
		var f: Dictionary = _of[key]
		if water_ not in f.waters or f.level > maxf(1, level) + ABOVE or warmth < f.warmth[0] or warmth > f.warmth[1] or (f.night and not night):
			continue
		var weight: float = f.often * maxf(0.4, 1.0 - maxf(0, level - f.level) / 40.0)      # where the land is dangerous, those that are at home there are met more often
		if bait:
			weight *= LIKED if bait.bait_sort in f.likes else DISLIKED
		out.append([f, weight])
	return out


static func bite_chance(h: Hero, bait: Dictionary, missed_: int) -> float:
	return clampf(0.55 + Gather.ability(h, SKILL) / 250.0 + 0.07 * (bait.bait - 1), 0.0, 0.95) * pow(0.5, missed_ / float(WARY))


## Throws the line out. Returns the fish that bites, or {}. ``place``: {"water", "level", "warmth", "night"}, to which it has grown.
static func cast(h: Hero, bait: Dictionary, among: Array, missed_: int, rng: PyRandom, place: Dictionary) -> Dictionary:
	if among.is_empty() or rng.random() >= bite_chance(h, bait, missed_):
		return {}
	var one: Dictionary = rng.weighted(among.map(func(r: Array) -> Dictionary: return r[0]), among.map(func(r: Array) -> float: return r[1]))
	return FishGrowth.one_of(one, place, _of.values(), rng)


# -------------------------------------------------------------- the struggle ----
const WIDE := 0.16                      # of the bar: the range for a hero whose ability is just what the fish takes, with plain bait
const PER_POINT := 0.004                # more or less for each point of ability above or below that
const PER_AGILITY := 0.005              # less for each point of agility of the fish above PLAIN
const PLAIN := 10
const PER_BAIT := 0.02
const FITS := 0.03                      # for bait the fish likes
const KNOWN := 0.05                     # for a fish somebody knows as well as anybody can
const NARROWEST := 0.05
const WIDEST := 0.36
const LEAST_TIME := 0.12                # seconds the mark stays in the range at least: nobody's finger is faster
const SWEEP := 1.25                     # seconds in which the bar fills when both are equally agile
const SWEEP_PER_POINT := 0.045
const PATIENCE := 4                     # times the bar may fill and empty again without a pull, then the line suffers


static func width(h: Hero, f: Dictionary, bait: Dictionary) -> float:
	var w: float = WIDE + PER_POINT * (Gather.ability(h, SKILL) - Gather.difficulty(f.level)) - PER_AGILITY * (f.agility - PLAIN) + PER_BAIT * (bait.bait - 1)
	w += (FITS if bait.bait_sort in f.likes else 0.0) + KNOWN * of_fish(h, f.key) / 100.0
	return clampf(maxf(w, LEAST_TIME / sweep(h, f)), NARROWEST, WIDEST)


## Seconds in which the bar fills once.
static func sweep(h: Hero, f: Dictionary) -> float:
	return SWEEP * clampf(1.0 + SWEEP_PER_POINT * (agility(h) - f.agility), 0.55, 1.6)


static func pulls(f: Dictionary, rod_: Dictionary) -> int:
	return clampi(1 + ceili(2.5 * f.strength / rod_.strength), 2, 9)


class Struggle:
	var mark := 0.0                     # how full the bar is, 0 to 1
	var from := 0.0                     # the range
	var wide := 0.0
	var need := 0                       # successful pulls it takes
	var done := 0
	var line := 0                       # how often the line still holds
	var over := false
	var won := false
	var seconds := 0.0                  # for the bar to fill once
	var _way := 1.0
	var _turns := 0
	var _rng: PyRandom

	func _init(h: Hero, f: Dictionary, rod_: Dictionary, bait: Dictionary, rng: PyRandom) -> void:
		_rng = rng
		wide = Fishing.width(h, f, bait)
		seconds = Fishing.sweep(h, f)
		need = Fishing.pulls(f, rod_)
		line = rod_.line
		_shift()

	## The range to another place, not where it was.
	func _shift() -> void:
		var old := from
		for _k in range(8):
			from = _rng.random() * (1.0 - wide)
			if absf(from - old) > 0.12:
				break
		_turns = 0

	func inside() -> bool:
		return mark >= from and mark <= from + wide

	## Time goes by. True when the line suffered because nobody pulled.
	func pass_time(delta: float) -> bool:
		if over:
			return false
		mark += _way * delta / seconds
		while mark > 1.0 or mark < 0.0:
			if mark > 1.0:
				mark = 2.0 - mark
				_way = -1.0
			else:
				mark = -mark
				_way = 1.0
				_turns += 1
		if _turns >= Fishing.PATIENCE:
			_suffer()
			return true
		return false

	## True if it was the right moment.
	func pull() -> bool:
		if over:
			return false
		if not inside():
			_suffer()
			return false
		done += 1
		if done >= need:
			over = true
			won = true
		else:
			_shift()
		return true

	func _suffer() -> void:
		line -= 1
		done = maxi(0, done - 1)
		if line <= 0:
			over = true
		else:
			_shift()


# ------------------------------------------------------------- the catch ----
## What a fish teaches. True when the skill rose.
static func teach(h: Hero, f: Dictionary, how: int) -> bool:
	if h is Beast or not h.alive() or not h.may_learn(SKILL):
		return false
	Learning.deepen(h.lore.get_or_add("fish", {}), kind(f.key), of_fish(h, f.key), TEACHES[how][0], float(h.skill_ceiling(SKILL)))
	var above := h.skill(SKILL) - Gather.difficulty(f.level)
	return Learning.grow(h, SKILL, TEACHES[how][1] * (1.0 if above <= EASY[0] else 0.5 if above <= EASY[1] else 0.2)) > 0


## The fish is out of the water: {text, items, kilos, best}, items as ``Gather`` has them.
static func land(h: Hero, party: Party, f: Dictionary, rng: PyRandom) -> Dictionary:
	var kilos: float = snappedf(f.kilos * (0.6 + 0.9 * rng.random() ** 2), 0.01 if f.kilos < 1 else 0.1)
	var old := record(h, f.key)
	h.lore.get_or_add("catch", {})[kind(f.key)] = [int(old[0]) + 1, maxf(old[1], kilos)]
	var learned := teach(h, f, CAUGHT)
	var items := Gather._share(party, [[f.key, 1]])
	var text := "%s lands %s of %s kg%s." % [h.name, Words.a(f.name), str(kilos), ", the heaviest so far" if old[0] and kilos > old[1] else ""]
	if items[0][2] == null:
		text += " No pack has room for it."
	return {"text": text + (" %s improves in Fishing." % h.name if learned else ""), "items": items, "kilos": kilos, "best": not old[0] or kilos > old[1]}


## It got away: what is said about it, and whether the lure went with it.
static func lose(h: Hero, party: Party, f: Dictionary, bait: Dictionary, rng: PyRandom) -> String:
	var learned := teach(h, f, LOST)
	var text := "The %s tears itself free." % f.name if senses(h, f.key) else "Whatever it was, it tears itself free."
	if bait.get("lasts", false) and rng.random() < LOSES_LURE:
		use_up(party, bait)
		text += " The %s is gone with it." % bait.name
	return text + (" %s improves in Fishing." % h.name if learned else "")


# ---------------------------------------------------------------- cleaning ----
## Every fish in the packs that is good for something but to be sold: [fish, pieces].
static func catch_of(party: Party) -> Array:
	var sum := {}
	for h in party.members:
		for key: String in h.ammo if h.alive() else {}:
			if h.ammo[key] > 0 and _of.has(kind(key)):
				sum[key] = sum.get(key, 0) + h.ammo[key]
	var rows := sum.keys().map(func(k: String) -> Array: return [fish(k), sum[k]]).filter(func(t: Array) -> bool: return t[0].portions or FishGrowth.inside(t[0]))
	return Records.ordered(rows, func(t: Array) -> Array: return [t[0].level, t[0].name])


## Turns one fish into food, a steeped one into a reagent and one with Qi into an essence as well. Returns what is said about it, or "" when no pack has room for it.
static func clean(party: Party, key: String) -> String:
	var f := fish(key)
	var who: Hero = null
	for h in party.members:
		if h.alive() and h.ammo.get(key, 0) > 0:
			who = h
	if who == null:
		return ""
	who.take(key)
	var parts := []
	var fitted := Camp.stow(party, Rules.item("supplies"), f.portions)
	if fitted:
		parts.append("%d portion%s of supplies" % [fitted, "" if fitted == 1 else "s"])
	for t: Array in FishGrowth.inside(f):
		var got := 0
		for r: Array in Loot.hand_out(anglers(party), t[0], t[1]):
			got += r[1] if r[0] != null else 0
		if got:
			parts.append(("%d " % got if got > 1 else "") + t[0].name)
	if parts.is_empty():
		who.give(Rules.item(key), 1)
		return ""
	return "The %s is cleaned: %s." % [f.name, _list(parts)]


# --------------------------------------------------------------- knowledge ----
## The fish somebody has caught or knows of: [fish, points, how many, heaviest], the best known first.
static func book(h: Hero) -> Array:
	Rules.items()
	var rows: Array = h.lore.get("fish", {}).keys().filter(func(k: String) -> bool: return _of.has(k) and record(h, k)[0] > 0).map(func(k: String) -> Array: return [_of[k], of_fish(h, k)] + record(h, k))
	return Records.ordered(rows, func(r: Array) -> Array: return [-r[1], r[0].name])
