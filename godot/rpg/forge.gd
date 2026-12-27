class_name Forge
extends RefCounted
## Gear that is made: a piece of the catalogue in a better stuff, of better work, enchanted and with a rune. See ``worldgen/rpg/forge.py``.
##
## The key says how it was made, ``long_sword~g3~q2~e4~rmight2`` is a Superior Star Iron Long Sword +4 of Might II, and ``Rules.item`` builds it from that.

const QUALITIES := ["", "Fine", "Superior", "Masterwork"]
const PLUS_LEVEL := [0, 5, 12, 20, 32, 44]                  # item level of an enchantment, by plus
const RUNE_LEVEL := [0, 10, 26, 42]                         # and of a rune, by rank
const RANKS := ["", "", " II", " III"]


## What a piece is made of: metal, leather, cloth or wood.
static func stuff_of(it: Dictionary) -> String:
	if it.kind == "armor" and it.armor in ["leather", "cloth"]:
		return it.armor
	return "wood" if (it.base if it.base else it.key).get_slice("_plus", 0) in Rules.table("wooden") else "metal"


## Whether a plain piece can be made of better stuff: weapons, armour and shields without magic.
static func forgeable(it: Dictionary) -> bool:
	return it.kind in ["weapon", "armor", "shield"] and not it.stackable and not it.bonus and not it.mods and not it.cursed and not it.base


static func key_of(base: Dictionary, grade: int, quality: int, plus: int, rune: String = "", rank: int = 0) -> String:
	if grade == 1 and quality == 0 and rune == "":
		if plus == base.bonus:
			return base.key
		if Rules.has_item("%s_plus%d" % [base.key, plus]):
			return "%s_plus%d" % [base.key, plus]
	return (base.key + ("~g%d" % grade if grade > 1 else "") + ("~q%d" % quality if quality else "") + ("~e%d" % plus if plus != base.bonus else "")
		+ ("~r%s%d" % [rune, rank] if rune else ""))


## The item a composed key stands for.
static func build(key: String) -> Dictionary:
	var words := key.split("~")
	var it := Rules.item(words[0])
	var p := {"g": 1, "q": 0, "e": it.bonus}
	var rune := {}
	var rank := 0
	for word in words.slice(1):
		if word.begins_with("r"):
			rune = Rules.entry("runes", word.substr(1).left(-1))
			rank = int(word.right(1))
		else:
			p[word.left(1)] = int(word.substr(1))
	var up: int = p.g - 1
	var grade: Dictionary = Rules.table("grades")[up]
	var out := it.duplicate(true)
	out.merge({"key": key, "base": words[0], "bonus": p.e, "weight": snappedf(it.weight * (1 - 0.1 * p.q), 0.1)}, true)
	if it.kind == "weapon":
		var d := Rules.dice(it.damage)
		d[2] += Rules.rounded(up * (1.2 + 0.2 * Rules.mean(d))) + p.q
		out.damage = Rules.dice_text(d)
		out.to_hit += 2 * up + 2 * p.q
	elif it.kind in ["armor", "shield"]:
		var body := int(it.slot == "torso")
		out.ac += (up if body else p.g / 2) + (p.q + body) / 2
	for m: Array in rune.mods[rank - 1] if rune else []:
		if m[0] == "crit":
			out.crit += m[1]
		else:
			out.mods.append(m)
			out.rune.append(m)
	var levels := [it.level, grade.level if up else 1, PLUS_LEVEL[p.e] if p.e > it.bonus else 1, RUNE_LEVEL[rank]]
	out.level = mini(50, levels.max() + 2 * p.q)
	out.magical = bool(out.bonus or out.mods or out.cursed)
	out.value = _value(it, p, rank)
	out.name = _name(it, p) + (" %s%s" % [rune.name, RANKS[rank]] if rune else "")
	out.about = _about(out)
	return out


## Gold for a made piece: the base in better stuff, then the enchantments on top.
static func _value(it: Dictionary, p: Dictionary, rank: int) -> int:
	var v: float = it.value * (1 + 0.25 * p.q)
	if p.g > 1:
		v += ((0.5 + 0.5 * it.hands if it.kind == "weapon" else 1.6 if it.slot == "torso" else 0.8) * 5 * pow(Rules.table("grades")[p.g - 1].level, 1.8)
			* (1 + 0.25 * p.q))
	if p.e > it.bonus:
		v = v * (1 + 0.3 * p.e) + 150 * pow(p.e, 2.3)
	return ceili(v + (300 * pow(rank, 2.2) if rank else 0.0))


static func _name(it: Dictionary, p: Dictionary) -> String:
	var name: String = it.name
	if p.g > 1:
		var stuff := stuff_of(it)
		name = "%s %s" % [Rules.table("grades")[p.g - 1][stuff], name.trim_prefix({"leather": "Leather ", "cloth": "Cloth ", "metal": "Steel "}.get(stuff, "-"))]
	if p.q:
		name = "%s %s" % [QUALITIES[p.q], name]
	return name + (" +%d" % p.e if p.e and p.e != it.bonus else "")


## As ``describe_item`` in ``gameui/party.py`` words it.
static func _about(it: Dictionary) -> String:
	var parts := []
	if it.damage:
		parts.append("damage %s%s" % [it.damage, ", 2-handed" if it.hands == 2 else ""])
	if it.to_hit:
		parts.append("%+d%% to hit" % it.to_hit)
	if it.ac:
		parts.append("armor class %+d" % -it.ac)
	if it.bonus:
		parts.append("enchanted %+d" % it.bonus)
	if it.ammo:
		parts.append("shoots %ss" % it.ammo)
	for m: Array in it.mods:
		parts.append("%s %+d while worn" % [Rules.table("mod_names").get(m[0], m[0].replace("_", " ")), m[1]])
	if it.each > 1:
		parts.append("takes %d slots" % it.each)
	parts.append("worth %d gold" % it.value)
	return Words.upper(", ".join(parts).to_lower()) + "."


# -------------------------------------------------------------- finds ----
## A made piece as it turns up in hoards above what the catalogue holds. What a crafter makes is better.
static func find_gear(level: int, rng: PyRandom, kind: String) -> Dictionary:
	var grade := 1
	var grades: Array = Rules.table("grades")
	for i in range(grades.size()):
		if grades[i].level <= maxi(1, level):
			grade = i + 1
	var base: Dictionary = rng.choice(Rules.items().filter(func(i: Dictionary) -> bool: return i.kind == kind and forgeable(i) and i.level >= (4 if kind == "weapon" else 2)))
	var best := PLUS_LEVEL.filter(func(l: int) -> bool: return l <= level).size() - 1
	var plus := maxi(0, best - rng.choice([1, 1, 2, 2, 3]))
	var quality: int = rng.choice([0, 0, 0, 0, 1, 1, 2])
	var ranks := RUNE_LEVEL.filter(func(l: int) -> bool: return l and l <= level - 4).size()
	if ranks and rng.random() < 0.25:
		var rune: Dictionary = rng.choice(Rules.table("runes").filter(func(r: Dictionary) -> bool: return kind in r.on))
		return Rules.item(key_of(base, grade, quality, plus, rune.key, maxi(1, ranks - rng.randint(0, 1))))
	return Rules.item(key_of(base, grade, quality, plus))


## A ring or an amulet with a rune.
static func find_jewel(level: int, rng: PyRandom) -> Dictionary:
	var rank := RUNE_LEVEL.filter(func(l: int) -> bool: return l and l <= level).size()
	var rune: Dictionary = rng.choice(Rules.table("runes").filter(func(r: Dictionary) -> bool: return "accessory" in r.on))
	var base := Rules.item(rng.choice(["silver_ring", "gold_amulet"]))
	return Rules.item(key_of(base, 1, 0, base.bonus, rune.key, rank))
