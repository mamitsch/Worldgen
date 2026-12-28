class_name Crafts
extends RefCounted
## The crafts: what can be made from what, how hard it is, and doing it. See ``worldgen/rpg/crafts.py``.
##
## Mining and herbalism bring materials in, see ``Gather``; smithing, leatherworking, brewing and enchanting use them up. The materials of
## the whole party lie on the table together. The chance to succeed grows with the skill above the difficulty of a recipe, and so does the
## quality of gear. A failure costs half of the materials, never the piece that was to be enchanted. Easy work teaches nothing.

const ALL := ["smithing", "leatherworking", "brewing", "enchanting", "scribe"]
const QUALITY_AT := [10, 25, 40]        # points above the difficulty, luck included, for fine, superior and masterwork
const QUALITY_LUCK := 20
const LOST := 0.5                       # share of the materials a failure costs
const TRANSMUTE := 6                    # pieces of one grade for one of the next
const HIRED_SKILL := {1: 20, 2: 50, 3: 85}      # of the craftsmen of a village, a town, a city
const HIRED_FROM := {"smithing": 1, "leatherworking": 1, "brewing": 2, "enchanting": 3, "scribe": 2}
## Only in the Godot game: every people has crafts of its own, found in all its settlements. In the others it knows less. Humans know a bit of everything, and draw talismans.
const CRAFTS_OF := {"dwarf": ["smithing"], "elf": ["brewing", "enchanting"], "yao": ["leatherworking"], "human": ["scribe"]}
const OWN_SKILL := {1: 40, 2: 70, 3: 100}
const FOREIGN_SKILL := {1: 20, 2: 50, 3: 75}
const HUMAN_SKILL := {1: 30, 2: 60, 3: 75}
const HIRE_PRICE := 5                   # gold times the square of the level; double for an enchantment
const GROUPS := {"gland": "any gland or venom"}      # ingredients that several things can serve as
const BREWS := {                        # what: ingredients
	"heal_potion": "healing_herb 2", "moderate_heal_potion": "healing_herb 4", "heavy_heal_potion": "healing_herb 6 mana_root 1",
	"superior_heal_potion": "healing_herb 4 ghost_orchid 2", "supreme_heal_potion": "healing_herb 4 ember_moss 3",
	"balm_of_the_company": "healing_herb 6 sun_moss 4", "elixir_of_life": "sun_moss 2 blood_thorn 3",
	"mana_potion": "mana_root 2", "greater_mana_potion": "mana_root 5", "magic_nectar": "mana_root 6 ghost_orchid 3",
	"elixir_of_mana": "mana_root 8 sun_moss 4", "stamina_potion": "healing_herb 1", "cure_poison_potion": "healing_herb 1 gland 1",
	"cure_lesser_potion": "healing_herb 2", "cure_paralysis_potion": "healing_herb 2 gland 1",
	"cure_disease_potion": "healing_herb 3 gland 2", "cure_stone_potion": "healing_herb 3 gemstone 1",
	"sane_mind_potion": "healing_herb 2 mana_root 1", "haste_potion": "mana_root 1 gland 2",
	"resurrection_powder": "healing_herb 5 ghost_orchid 3 gemstone 1", "draught_of_giants": "mana_root 2 gland 3",
	"ironskin_draught": "ghost_orchid 2 iron_ore 4", "draught_of_heroes": "ember_moss 3 mana_root 3",
	"fire_bomb": "brimstone 1 saltpeter 1", "stink_bomb": "brimstone 1 gland 1", "acid_bomb": "brimstone 1 gland 2",
	"ice_bomb": "saltpeter 2 mana_root 1", "sneeze_powder": "gland 1", "holy_water": "healing_herb 1 silver_ore 1",
	"dragonfire_bomb": "brimstone 3 saltpeter 3 ember_moss 1", "stormglass": "saltpeter 4 sun_moss 1 gemstone 1",
	"star_bomb": "star_iron_ore 1 aether_bloom 1", "powder_shot": "lead_ore 1 saltpeter 1 coal 1",
	"thunder_shot": "lead_ore 1 saltpeter 2 brimstone 1"}
const SMALL_WARES := {                  # ammunition, thrown weapons and settings: [craft, ingredients]
	"arrow": ["leatherworking", "wood 1"], "barbed_arrow": ["leatherworking", "wood 1 iron_ore 1"],
	"poison_arrow": ["leatherworking", "wood 1 gland 1"], "peacemaker": ["leatherworking", "wood 1 silver_ore 1"],
	"mystic_arrow": ["leatherworking", "wood 1 bright_dust 1"], "quarrel": ["smithing", "wood 1 copper_ore 1"],
	"hunter_quarrel": ["smithing", "wood 1 iron_ore 1"], "lightning_bolt": ["smithing", "iron_ore 1 arcane_dust 2"],
	"barbed_stone": ["smithing", "lead_ore 1"], "throwing_knife": ["smithing", "iron_ore 1"],
	"shuriken": ["smithing", "iron_ore 1 tin_ore 1"], "javelin": ["smithing", "wood 1 iron_ore 1"],
	"silver_ring": ["smithing", "silver_ore 2 white_ore 1"], "gold_amulet": ["smithing", "gold_ore 3 gemstone 1"]}
const PLUS_COST := {1: [1, 2, ""], 2: [1, 5, ""], 3: [2, 4, "gemstone"], 4: [4, 4, "precious_gem"], 5: [5, 5, "precious_gem"]}      # grade, essence, gem
const RUNE_GRADE := [0, 1, 3, 5]

static var _recipes := {}
static var _sorted := {}                # [craft, grade] -> recipes, easiest first
static var _glands := []


class Recipe:
	var key: String                     # "smithing:long_sword:3", "enchanting:rune:might:2"
	var craft: String                   # skill
	var name: String
	var level: int
	var needs: Array                    # [[material key or group, pieces], ...]
	var minutes: int
	var makes := ""                     # item key; empty: it changes a piece the party has
	var count := 1
	var grade := 1
	var gear := false
	var change := []                    # of an enchantment: ["plus", 2] or ["rune", "might", 2]

	func _init(key_: String, name_: String, level_: int, needs_: Array, minutes_: int, makes_: String = "", count_: int = 1, grade_: int = 1) -> void:
		key = key_
		craft = key_.get_slice(":", 0)
		name = name_
		level = level_
		needs = needs_
		minutes = minutes_
		makes = makes_
		count = count_
		grade = grade_
		if makes:
			var it := Rules.item(makes)
			gear = it.kind in ["weapon", "armor", "shield"] and not it.stackable

	func difficulty() -> int:
		return Gather.difficulty(level)


## A piece the party has: in the pack of ``owner``, or worn in ``slot``.
class Target:
	var owner: Hero
	var item: Dictionary
	var slot := ""

	func _init(owner_: Hero, item_: Dictionary, slot_: String = "") -> void:
		owner = owner_
		item = item_
		slot = slot_


## What came of an attempt. ``ok`` false with no minutes: it could not even be begun.
class Work:
	var ok := false
	var text := ""
	var minutes := 0
	var item := {}
	var count := 0
	var owner: Hero = null
	var improved := false               # the crafter learned something
	var over := []                      # [item key, pieces] nobody had room for

	func _init(ok_: bool, text_: String, minutes_: int = 0) -> void:
		ok = ok_
		text = text_
		minutes = minutes_


# ------------------------------------------------------------ recipes ----
static func _needs(text: String) -> Array:
	var words := text.split(" ")
	var out := []
	for i in range(0, words.size(), 2):
		out.append([words[i], int(words[i + 1])])
	return out


static func of_grade(family: String, grade: int) -> String:
	return Rules.table("grades")[grade - 1][family]


## Materials of a weapon, a piece of armour or a shield: heavier pieces take more.
static func _gear_needs(it: Dictionary, grade: int) -> Array:
	var stuff := Forge.stuff_of(it)
	var g: Dictionary = Rules.table("grades")[grade - 1]
	match stuff:
		"leather":
			return [[g.hide, clampi(Rules.rounded(it.weight / 1.5), 1, 5)]]
		"cloth":
			var n := clampi(Rules.rounded(it.weight), 1, 3)
			return [["fibre", 2 * n]] + ([[g.essence, n]] if grade > 1 else [])
		"wood":
			if it.key == "sling":
				return [[g.hide, 1]]
			var staff: bool = it.skill == "pole_staff"
			return [["wood", 3]] + ([[g.essence if staff else g.hide, 2]] if grade > 1 or not staff else [])
	var bars := clampi(Rules.rounded(it.weight / 2.5), 1, 12)
	var k := clampi(Rules.rounded(bars * 0.7), 1, 7)
	if grade == 1:
		return [["iron_ore", bars], ["coal", ceili(bars / 2.0)]]
	if grade == 2:
		return [["iron_ore", bars], ["coal", ceili(bars / 2.0)], [g.ore, k]]
	if grade in [4, 6]:                                      # an alloy: the metal of the grade before, and what makes it sing
		return [[of_grade("ore", grade - 1), k], [g.ore, ceili(k / 2.0)]]
	return [[g.ore, k], ["coal", k]]


static func _add(r: Recipe) -> Recipe:
	_recipes[r.key] = r
	return r


static func all() -> Dictionary:
	if _recipes:
		return _recipes
	var grades: Array = Rules.table("grades")
	for it: Dictionary in Rules.items():
		if not Forge.forgeable(it):
			continue
		var who := "smithing" if Forge.stuff_of(it) == "metal" else "leatherworking"
		for grade in range(1, grades.size() + 1):
			var made := Rules.item(Forge.key_of(it, grade, 0, it.bonus))
			var takes: int = 30 + mini(450, it.value / 3) / (1 if who == "smithing" else 2) + 30 * (grade - 1)
			_add(Recipe.new("%s:%s:%d" % [who, it.key, grade], made.name, maxi(it.level, grades[grade - 1].level), _gear_needs(it, grade), takes, made.key, 1, grade))
	for key: String in BREWS:
		var it := Rules.item(key)
		if Ranks.on and SkillList.gone(it):
			continue
		_add(Recipe.new("brewing:" + key, it.name, it.level, _needs(BREWS[key]), 20 + 2 * int(it.level), key, 2 * it.bundle if it.kind == "ammo" else 1))
	for it: Dictionary in Realms.pills() if Ranks.on else []:       # for breakthroughs
		var grade := Realms.grade_of(it)
		var body := Realms.of(it) == Realms.BODY
		_add(Recipe.new("brewing:" + it.key, it.name, it.level, [[of_grade("herb", grade), 3 if body else 4]] + ([] if body and grade == 1 else [[of_grade("essence", grade), 2 if body else 3]]) + ([] if body else [["precious_gem" if grade > 3 else "gemstone", 1]]), 60 * grade, it.key))
	for r: Array in Talismans.recipes() if Ranks.on else []:
		var it := Rules.item(r[0])
		_add(Recipe.new("scribe:" + it.key, it.name, it.level, r[1], r[2], it.key, r[3]))
	for r: Array in Fishing.recipes() if Ranks.on else []:
		var it := Rules.item(r[0])
		_add(Recipe.new("leatherworking:" + it.key, it.name, it.level, _needs(r[1]), 40 + 4 * int(it.level), it.key))
	for r: Array in SmallGame.recipes() if Ranks.on else []:
		if not SkillList.gone(r[1]):
			_add(Recipe.new(r[0], "%s, another way" % r[1].name, r[1].level, r[2], 20 + 2 * int(r[1].level), r[1].key))
	for r: Array in FishGrowth.recipes() if Ranks.on else []:
		if not SkillList.gone(r[1]):
			_add(Recipe.new(r[0], r[2], r[1].level, r[3], 20 + 2 * int(r[1].level), r[1].key))
	for key: String in SMALL_WARES:
		var it := Rules.item(key)
		_add(Recipe.new("%s:%s" % [SMALL_WARES[key][0], key], it.name, it.level, _needs(SMALL_WARES[key][1]), 30, key, it.bundle))
	for grade in range(2, grades.size() + 1):
		for family: String in ["ore", "hide", "herb", "essence"]:
			var it := Rules.item(of_grade(family, grade))
			_add(Recipe.new("brewing:transmute:" + it.key, "Transmute " + it.name, grades[grade - 1].level, [[of_grade(family, grade - 1), TRANSMUTE]], 60, it.key, 1, grade))
	for plus: int in PLUS_COST:
		var c: Array = PLUS_COST[plus]
		_add(Recipe.new("enchanting:plus:%d" % plus, "Enchant to +%d" % plus, Forge.PLUS_LEVEL[plus], [[of_grade("essence", c[0]), c[1]]] + ([[c[2], 1]] if c[2] else []), 60 + 30 * plus)).change = ["plus", plus]
	for rune: Dictionary in Rules.table("runes"):
		for rank in [1, 2, 3]:
			_add(Recipe.new("enchanting:rune:%s:%d" % [rune.key, rank], "Rune %s%s" % [rune.name, Forge.RANKS[rank]], Forge.RUNE_LEVEL[rank],
				[[of_grade("essence", RUNE_GRADE[rank]), 4], [rune.gem, 1 + int(rank == 3)]], 60 + 60 * rank)).change = ["rune", rune.key, rank]
	return _recipes


static func recipe(key: String) -> Recipe:
	return all()[key]


## The recipes of a craft, easiest first. ``grade`` picks the gear of one grade; 0 what is no gear, -1 everything.
static func recipes(craft: String, grade: int = -1) -> Array:
	var which := "%s %d" % [craft, grade]
	if not _sorted.has(which):
		_sorted[which] = Records.ordered(all().values().filter(func(r: Recipe) -> bool:
			return r.craft == craft and (grade < 0 or (r.gear and r.grade == grade if grade else not r.gear))), func(r: Recipe) -> Array: return [r.level, r.name])
	return _sorted[which]


# ---------------------------------------------------------- materials ----
static func members(party: Party) -> Array:
	return Party.handy(party.members.filter(func(m: Hero) -> bool: return m.alive()))


## Item keys that can serve as an ingredient, the cheapest first.
static func serves(key: String) -> Array:
	if not GROUPS.has(key):
		return [key]
	if _glands.is_empty():
		_glands = Records.ordered(Rules.items().filter(func(it: Dictionary) -> bool: return it.kind == "trophy" and it.trade == "alchemist"), func(it: Dictionary) -> int: return it.value).map(func(it: Dictionary) -> String: return it.key)
	return _glands


## Pieces of an ingredient in the packs of the party.
static func held(party: Party, key: String) -> int:
	var sum := 0
	for m: Hero in members(party):
		for k: String in serves(key):
			sum += m.ammo.get(k, 0)
	return sum


## Every material the party carries: [item, pieces].
static func materials(party: Party) -> Array:
	var sum := {}
	for m: Hero in members(party):
		for k: String in m.ammo:
			if m.ammo[k] > 0 and Rules.item(k).kind == "material":
				sum[k] = sum.get(k, 0) + m.ammo[k]
	return Records.ordered(sum.keys().map(func(k: String) -> Array: return [Rules.item(k), sum[k]]), func(t: Array) -> Array: return [t[0].trade, t[0].level, t[0].name])


static func _spend(party: Party, key: String, n: int) -> void:
	for k: String in serves(key):
		for m: Hero in members(party):
			if n > 0 and m.ammo.get(k, 0) > 0:
				n -= m.take(k, n)


static func ingredient(key: String) -> String:
	return GROUPS.get(key, "") if GROUPS.has(key) else Rules.item(key).name


## What the ingredients are worth. A shop pays for self-made goods by this, so crafting for sale earns nothing.
static func material_value(r: Recipe) -> float:
	var sum := 0.0
	for n: Array in r.needs:
		sum += n[1] * Rules.item(serves(n[0])[0]).value
	return sum


# ------------------------------------------------------------ targets ----
## Every single piece the party wears or carries.
static func targets(party: Party) -> Array:
	var out := []
	for m: Hero in members(party):
		for slot: String in m.equipment:
			if m.equipment[slot] != null and not m.equipment[slot].stackable:
				out.append(Target.new(m, m.equipment[slot], slot))
		var seen := {}
		for it: Dictionary in m.inventory:
			if not seen.has(it.key):
				seen[it.key] = true
				out.append(Target.new(m, it))
	return out


## How a piece was made: base, grade, quality, plus, rune and rank.
static func parts(it: Dictionary) -> Dictionary:
	var words: PackedStringArray = it.key.split("~")
	var known := Rules.item(words[0])
	var p := {"base": known.base if known.base else words[0], "grade": 1, "quality": 0, "plus": known.bonus, "rune": "", "rank": 0}
	for word in words.slice(1):
		if word.begins_with("r"):
			p.rune = word.substr(1).left(-1)
			p.rank = int(word.right(1))
		else:
			p[{"g": "grade", "q": "quality", "e": "plus"}[word.left(1)]] = int(word.substr(1))
	return p


static func remake(it: Dictionary, changes: Dictionary) -> Dictionary:
	var p := parts(it)
	p.merge(changes, true)
	return Rules.item(Forge.key_of(Rules.item(p.base), p.grade, p.quality, p.plus, p.rune, p.rank))


## What an enchantment makes of a piece; empty when it does not take it, or has as much already.
static func changed(r: Recipe, it: Dictionary) -> Dictionary:
	if r.change.is_empty() or it.stackable or it.cursed or it.fated or Unknown.hides(it):
		return {}
	var now := parts(it)
	var base := Rules.item(now.base)
	if base.cursed or (it.kind not in ["weapon", "armor", "shield", "accessory"]):
		return {}
	if r.change[0] == "plus":
		return remake(it, {"plus": r.change[1]}) if it.kind != "accessory" and now.plus < r.change[1] else {}
	if it.kind not in Rules.entry("runes", r.change[1]).on or (now.rune == r.change[1] and now.rank >= r.change[2]):
		return {}
	return remake(it, {"rune": r.change[1], "rank": r.change[2]})


## Name of the rune that an enchantment would wipe off a piece, because it carries only one; "" if none is lost.
static func rune_lost(r: Recipe, it: Dictionary) -> String:
	if r.change.is_empty() or r.change[0] != "rune":
		return ""
	var old: String = parts(it).rune
	return Rules.entry("runes", old).name if old and old != r.change[1] else ""


## The enchantments a piece takes: the next plus, and of every rune the next rank.
static func changes(it: Dictionary) -> Array:
	var out := []
	var seen := {}
	for r: Recipe in recipes("enchanting"):
		var what: String = r.key.get_slice(":", 2) if r.change[0] == "rune" else "plus"
		if not seen.has(what) and changed(r, it):
			seen[what] = true
			out.append(r)
	return out


# --------------------------------------------------------------- work ----
static func best(party: Party, craft: String) -> Hero:
	return Records.largest(members(party), func(m: Hero) -> int: return Gather.ability(m, craft))


## Whether the work can be done and how it will go: ``obstacle`` "" means it can.
static func outlook(party: Party, who: Hero, r: Recipe, forge: bool = true) -> Dictionary:
	var able := Gather.ability(who, r.craft)
	var hard := r.difficulty()
	var chance := Gather.chance_of(able, hard)
	var bond := Treasure.helps(who, r.craft)
	if chance:                                              # a treasure makes the work surer, not possible
		chance = mini(100, chance + Treasure.SURE * bond)
	var needs := r.needs.map(func(n: Array) -> Dictionary: return {"key": n[0], "name": ingredient(n[0]), "need": n[1], "have": held(party, n[0])})
	var lacks := needs.filter(func(n: Dictionary) -> bool: return n.have < n.need)
	var why := ""
	if r.craft == "smithing" and not forge:
		why = "needs the forge of a settlement"
	elif r.level > who.level + Gather.MASTERY:
		why = "%s must be level %d" % [who.name, r.level - Gather.MASTERY]
	elif r.craft == "scribe" and not Talismans.handles(who, Rules.item(r.makes)):
		why = "beyond %s: rank %d%s" % [who.name, Talismans.rank(Rules.item(r.makes)), Talismans.needs_text(Rules.item(r.makes))]
	elif not chance:
		why = "needs %s %d" % [Rules.entry("skills", r.craft).name, hard - Gather.ATTEMPT_BELOW - (able - who.skill(r.craft))]
	elif lacks:
		why = "lacks " + ", ".join(lacks.map(func(n: Dictionary) -> String: return "%d %s" % [n.need - n.have, n.name]))
	return {"chance": chance, "needs": needs, "lacks": lacks, "obstacle": why, "minutes": r.minutes, "difficulty": hard, "skill": who.skill(r.craft), "bond": bond}


static func _learned(who: Hero, craft: String) -> String:
	return " %s improves in %s." % [who.name, Rules.entry("skills", craft).name]


## Does the work. ``hired``: a craftsman of the place does it, who neither fails nor learns. ``to``: who gets the new piece; null: whoever
## can use it and has the most room.
static func craft(party: Party, who: Hero, r: Recipe, rng: PyRandom, target: Target = null, forge: bool = true, hired: bool = false, to: Hero = null) -> Work:
	var look := outlook(party, who, r, forge)
	if look.lacks or (look.obstacle and not hired):
		return Work.new(false, "%s: %s." % [r.name, look.obstacle if look.obstacle else "materials are missing"])
	var result := Rules.item(r.makes) if r.makes else {}
	if r.change:
		result = changed(r, target.item) if target else {}
		if result.is_empty():
			return Work.new(false, "%s: %s does not take it." % [r.name, target.item.name] if target else "%s: on which piece?" % r.name)
	var name := "The craftsman" if hired else who.name
	var ok: bool = hired or rng.randint(1, 100) <= look.chance
	for n: Array in r.needs:
		_spend(party, n[0], n[1] if ok else ceili(n[1] * LOST))
	var learned := not hired and Gather.practise(who, r.craft, r.level, rng)
	var note := _learned(who, r.craft) if learned else ""
	var out := Work.new(ok, "", r.minutes)
	out.improved = learned
	if not ok:
		out.text = "%s fails: %s. Half of the materials are lost.%s%s" % [name, r.name, " The %s is unharmed." % target.item.name if r.change else "", note]
		return out
	out.count = r.count
	if r.change:
		var worth := material_value(r) + _part_with(party, target.item)
		if target.slot:
			target.owner.equipment[target.slot] = result
		else:
			target.owner.inventory[_place(target)] = result
		party.note_made(result.key, worth)
		out.owner = target.owner
		out.item = result
		out.text = "%s turns the %s into: %s.%s" % [name, target.item.name, result.name, note]
		return out
	if r.gear and not hired:
		var luck := Gather.ability(who, r.craft) - r.difficulty() + rng.randint(-QUALITY_LUCK, QUALITY_LUCK) + Treasure.FINE * Treasure.helps(who, r.craft)
		result = remake(result, {"quality": QUALITY_AT.filter(func(q: int) -> bool: return luck >= q).size()})
	var shares := Loot.hand_out(members(party) if to == null else [to], result, r.count)
	if result.kind != "material":
		party.note_made(result.key, material_value(r) / r.count, r.count)
	out.item = result
	out.owner = shares[0][0]
	out.over = _over(result, shares)
	out.text = "%s makes %s. %s%s" % [name, Words.stack(result, r.count), "%s takes it." % out.owner.name if out.owner and shares.size() == 1 else _handed(result, shares), note]
	return out


static func _over(it: Dictionary, shares: Array) -> Array:
	return [it.key, shares[-1][1]] if shares[-1][0] == null else []


static func _handed(it: Dictionary, shares: Array) -> String:
	return " ".join(shares.map(func(s: Array) -> String: return "%s takes %s." % [s[0].name, Words.stack(it, s[1])] if s[0] else "There is no room for %s." % Words.stack(it, s[1])))


static func _place(t: Target) -> int:
	return t.owner.inventory.find_custom(func(i: Dictionary) -> bool: return i.key == t.item.key)


## A piece stops being what it was. What it was worth: its price if found or bought, its materials if self-made.
static func _part_with(party: Party, it: Dictionary) -> float:
	var own := party.made_worth(it.key)
	if own.is_empty():
		return it.value
	party.forget_made(it.key)
	return minf(own[0], it.value)


# ------------------------------------------------------- hired hands ----
## Skill of the best craftsman of a settlement (tier 1 village, 2 town, 3 city) of a people; 0 when there is none.
static func mastery(craft_: String, tier: int, people: String = "") -> int:
	if not Ranks.on or not CRAFTS_OF.has(people):
		return HIRED_SKILL[tier] if tier >= HIRED_FROM[craft_] else 0
	if craft_ in CRAFTS_OF[people]:
		return OWN_SKILL.get(tier, 0)
	var human := people == "human"
	return (HUMAN_SKILL if human else FOREIGN_SKILL).get(tier, 0) if tier >= HIRED_FROM[craft_] - int(human) else 0


## Who is known for a craft: "Dwarves".
static func known_for(craft_: String) -> String:
	for p: String in CRAFTS_OF:
		if craft_ in CRAFTS_OF[p]:
			return Rules.table("people_names")[p]
	return ""


## A craftsman of a settlement (tier 1 village, 2 town, 3 city) works the materials of the party for gold: sure work, but never better than plain.
static func hire(r: Recipe, tier: int, people: String = "") -> Dictionary:
	var why := ""
	var able := mastery(r.craft, tier, people)
	if not able:
		why = "no such craftsman here; %s has one" % ["any village", "a town", "a city"][HIRED_FROM[r.craft] - 1]
	elif r.difficulty() > able:
		why = "beyond the craftsmen of this place"
	return {"price": maxi(10, HIRE_PRICE * r.level * r.level * (2 if r.change else 1)), "obstacle": why}


# ----------------------------------------------------------- salvage ----
## [craft, material, pieces] that a piece breaks down into; empty when nothing is to be had of it. Magic turns to essence, never more than
## an enchanter would have put in; plain gear gives back a part of its stuff.
static func salvage_of(it: Dictionary) -> Array:
	if it.fated or Unknown.hides(it):
		return []
	var grade := 1
	for i in range(Rules.table("grades").size()):
		if Rules.table("grades")[i].level <= maxi(1, it.level):
			grade = i + 1
	if it.kind in ["scroll", "wand"] or (it.magical and it.kind in ["weapon", "armor", "shield", "accessory"]):
		if it.stackable:
			return []
		return ["enchanting", of_grade("essence", grade), 1 if it.kind == "scroll" else 2 if it.kind == "wand" else maxi(1, (absi(it.bonus) + 2 * it.mods.size() + 1) / 2)]
	if not (Forge.forgeable(it) or (it.base and not it.magical)):
		return []
	var own: int = parts(it).grade
	var main: Array = _gear_needs(Rules.item(it.base if it.base else it.key), own)[-1 if own == 2 else 0]
	return ["smithing" if Forge.stuff_of(it) == "metal" else "leatherworking", main[0], maxi(1, main[1] / 2)]


## Takes a carried piece apart. It is gone afterwards; a skilled hand saves more of it.
static func salvage(party: Party, who: Hero, t: Target, rng: PyRandom) -> Work:
	var what := salvage_of(t.item)
	if what.is_empty():
		return Work.new(false, "Nothing useful can be made of the %s." % t.item.name)
	if t.slot:
		return Work.new(false, "%s is wearing the %s." % [t.owner.name, t.item.name])
	var n: int = what[2] + int(rng.randint(1, 100) <= Gather.ability(who, what[0]))
	_part_with(party, t.item)
	t.owner.inventory.remove_at(_place(t))
	var it := Rules.item(what[1])
	var shares := Loot.hand_out(members(party), it, n)
	var out := Work.new(true, "", 20)
	out.improved = Gather.practise(who, what[0], mini(t.item.level, it.level + 6), rng)
	out.item = it
	out.count = n
	out.owner = shares[0][0]
	out.over = _over(it, shares)
	out.text = "%s takes the %s apart: %s.%s%s" % [who.name, t.item.name, Words.stack(it, n), " " + _handed(it, shares) if out.over else "", _learned(who, what[0]) if out.improved else ""]
	return out
