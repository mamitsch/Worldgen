class_name Loot
extends RefCounted
## What the fallen leave behind: coins, things, trophies, hides and essence. See ``worldgen/rpg/loot.py``.

const MOST_ITEMS := 4                                       # a fight; a dragon's hoard comes on top
const JACKPOT := 0.05                                       # a find 3 to 6 levels above its place
const TROPHY_CHANCE := 80                                   # percent per fallen beast; else it is spoilt
const TOP_LEVEL := 50
const MADE_FROM := 21                                       # of this level and more some finds are made pieces
const GEAR := ["weapon", "armor", "shield", "accessory", "wand", "potion", "scroll"]


## One find suited to a level: [item, pieces]. ``kinds`` limits the choice, [] for all; ``cursed`` false leaves cursed things out.
static func random_item(level: int, rng: PyRandom, kinds: Array = [], cursed: bool = true) -> Array:
	level = maxi(1, level)
	var target: int = level + rng.choice([-3, -2, -1, -1, 0, 0, 0, 1, 1, 2])
	if rng.random() < JACKPOT:
		target = level + rng.randint(3, 6)
	target = clampi(target, 1, TOP_LEVEL)
	var weights := {}
	var all: Dictionary = Rules.table("kind_weights")
	for k: String in all:
		if kinds.is_empty() or k in kinds:
			weights[k] = all[k]
	var pool := []
	for _k in range(8):
		var kind: String = rng.weighted(weights.keys(), weights.values())
		if target >= MADE_FROM:
			if kind in ["weapon", "armor", "shield"] and rng.random() < 0.25:
				return [Forge.find_gear(target, rng, kind), 1]
			if kind == "accessory" and rng.random() < 0.5:
				return [Forge.find_jewel(target, rng), 1]
		# gear far below the level is junk nobody picks up; potions and ammunition stay welcome
		var floor_ := 1 if kind in ["potion", "ammo", "bomb", "scroll"] else maxi(1, mini(20, target) - 6)
		pool = Rules.items().filter(func(i: Dictionary) -> bool: return i.kind == kind and i.level >= floor_ and i.level <= target and (cursed or not i.cursed))
		if pool:
			break
	if pool.is_empty():
		pool = Rules.items().filter(func(i: Dictionary) -> bool: return weights.has(i.kind) and i.level <= maxi(target, 2) and not i.cursed)
	if pool.is_empty():
		pool = Rules.items().filter(func(i: Dictionary) -> bool: return weights.has(i.kind))
	var it: Dictionary = rng.weighted(pool, pool.map(func(i: Dictionary) -> float: return (0.4 if i.cursed else 1.0) / pow(1 + target - mini(i.level, target), 1.5)))
	if it.kind == "ammo":
		return [it, rng.randint(maxi(1, it.bundle / 2), it.bundle + it.bundle / 2)]
	return [it, rng.randint(1, it.bundle) if it.stackable else 1]


static func carries_purse(m: Monster) -> bool:
	return m.template.key in Rules.table("purses") or m.kinds.any(func(k: String) -> bool: return k in Rules.table("purse_kinds"))


## {gold, items: [[item, pieces], ...]} of defeated monsters.
## ``by``: who takes them apart; what they know of the creatures brings more.
static func of_fallen(fallen: Array, rng: PyRandom, by: Array = []) -> Dictionary:
	var gold := 0
	var carriers := []
	var trophies := []
	var trophy_of: Dictionary = Rules.table("trophies")
	for m: Monster in fallen:
		if trophy_of.has(m.template.key) and rng.randint(1, 100) <= minf(95, TROPHY_CHANCE * Knowing.to_harvest(by, m)):
			trophies.append([Rules.item(trophy_of[m.template.key]), 1])
		if carries_purse(m):
			gold += m.level * rng.randint(2, 12) * (10 if "dragon" in m.kinds else 1)
			carriers.append(m)
	var found := []
	var hoard := []
	for m: Monster in carriers:
		if "dragon" in m.kinds:
			for _k in range(3 + m.level / 5):
				hoard.append(random_item(m.level + 2, rng, GEAR))
		elif found.size() < MOST_ITEMS and rng.randint(1, 100) <= mini(50, 15 + 2 * m.level):
			found.append(random_item(m.level, rng))
	return {"gold": gold, "items": Unknown.veil_all(_merged(found + hoard + _materials(fallen, rng, by) + trophies))}


static func _merged(items: Array) -> Array:
	var out := {}
	for f: Array in items:
		if out.has(f[0].key):
			out[f[0].key][1] += f[1]
		else:
			out[f[0].key] = f
	return out.values()


## What a chest in a place of a level holds: coins and two to four things, one of them better than what the monsters around carry.
static func treasure_chest(level: int, rng: PyRandom, rich: float = 1.0) -> Dictionary:
	var gold := int(level * rng.randint(15, 40) * rich)
	var items := []
	for _k in range(rng.randint(1, 3)):
		items.append(random_item(level, rng))
	items.append(random_item(level + 2, rng, ["weapon", "armor", "shield", "accessory", "wand"], false))
	items.append(random_material(level, rng))
	return {"gold": gold, "items": Unknown.veil_all(_merged(items))}


## A few pieces of a material that a place of this level holds.
static func random_material(level: int, rng: PyRandom) -> Array:
	var family: String = rng.choice(["ore", "hide", "herb", "essence", "gem"])
	if family == "gem":
		var gem := "precious_gem" if level >= 20 and rng.random() < 0.5 else "gemstone"
		return [Rules.item(gem), rng.randint(1, 2)]
	var grade := pick_grade(level, rng)
	var grades: Array = Rules.table("grades")
	if family == "ore" and rng.random() < 0.35:                # what the better metals are worked with
		var top := maxi(4, grades[Gather._grade_at(level) - 1].level)
		var ore: String = rng.choice(["coal", "iron_ore", "silver_ore", "gold_ore", "brimstone", "saltpeter", "star_iron_ore", "adamantine_ore"].filter(func(k: String) -> bool: return Rules.item(k).level < top))
		return [Rules.item(ore), rng.randint(2, 5)]
	return [Rules.item(grades[grade - 1][family]), rng.randint(2, 4)]


static func describe(gold: int, items: Array) -> String:
	var parts := ["%d gold" % gold] if gold else []
	parts.append_array(items.map(func(t: Array) -> String: return Words.stack(t[0], t[1])))
	return ", ".join(parts) if parts else "nothing"


## The best grade, 1 to 6, that a monster of a level yields.
static func pick_grade(level: int, rng: PyRandom) -> int:
	var top := 1
	var grades: Array = Rules.table("grades")
	for i in range(1, grades.size()):
		if grades[i].level <= level + Rules.table("grade_reach"):
			top = i + 1
	return top if top == 1 or rng.random() < 0.7 else top - 1


## Hides of beasts and the essence of magic creatures, of the grade of their level. Bosses leave more.
static func _materials(fallen: Array, rng: PyRandom, by: Array = []) -> Array:
	var out := []
	var grades: Array = Rules.table("grades")
	for m: Monster in fallen:
		var key: String = Rules.table("trophies").get(m.template.key, "")
		var trade: String = Rules.item(key).trade if key else ""
		var great := 3 if m.deathless() else 1
		var skill := Knowing.to_harvest(by, m)
		var dragon := int("dragon" in m.kinds)
		if great > 1 and m.level >= 40 and rng.randint(1, 100) <= 5:
			out.append([Rules.item("heart_blood_" + rng.choice(Rules.table("bloodlines"))), 1])
		if (dragon or trade == "armor") and rng.randint(1, 100) <= 20 * great * skill:
			out.append([Rules.item(grades[pick_grade(m.level, rng) - 1].hide), great + 2 * dragon])
		if (great > 1 or trade == "magic" or m.kinds.any(func(k: String) -> bool: return k in Rules.table("essence_kinds"))) and rng.randint(1, 100) <= 25 * great * skill:
			out.append([Rules.item(grades[pick_grade(m.level, rng) - 1].essence), great + dragon])
	return out


## Gives found things to those who can best use and carry them: [hero, pieces] each. What nobody has room for comes last with null.
static func hand_out(members: Array, it: Dictionary, n: int) -> Array:
	var order := func(m: Hero) -> Array:
		var s := Bags.space(m)
		var own_bag: bool = s.special.any(func(b: Array) -> bool: return b[0] == it.sort and b[1] < b[2])
		return [-_wants(m, it), -int(own_bag), maxf((m.load_felt() + it.weight * n) / maxf(1.0, m.carrying_capacity()), s.used / float(s.slots))]
	var out := []
	for m: Hero in Records.ordered(members, order):
		var k := mini(n, Bags.room_for(m, it))
		if k > 0:
			m.give(it, k)
			out.append([m, k])
			n -= k
		if n == 0:
			return out
	return out + [[null, n]]


static func _wants(m: Hero, it: Dictionary) -> int:
	if it.kind == "ammo":
		if m.equipment.weapon and m.equipment.weapon.ammo == it.ammo:
			return 2
		return int(m.inventory.any(func(i: Dictionary) -> bool: return i.kind == "weapon" and i.ammo == it.ammo))
	if it.kind == "potion" and it.effect == "mana":
		return 2 if m.spells else 0
	if it.kind == "treasure":
		return int(m.race == "human" and m.blood == "")
	return int(m.can_use(it))


static func handed_text(it: Dictionary, who: Hero, n: int) -> String:
	return "%s picks up %s." % [who.name, Words.stack(it, n)] if who else "There is no room for %s." % Words.stack(it, n)
