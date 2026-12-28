class_name Monster
extends Actor
## Monsters as combatants. The numbers follow from level, size and kind. See ``worldgen/rpg/monsters.py``.
##
## A template is a dictionary: {key, name, level, kinds, size, hp, ac, speed, attacks, resist, spells, power, group, xp, immune, crit_immune, deathless,
## regeneration, actions, resolve, rally, aspect, nature}. An attack has the fields of ``Hero.attack_profiles`` and ``area`` for a breath.

const SIZES := ["tiny", "small", "medium", "large", "huge"]
const SIZE_MIGHT := [0.6, 0.8, 1.0, 1.25, 1.6]              # hit points and damage by size
const BREATH_FROM := 8                                      # level from which dragons, and loners of some aspects, breathe

var template: Dictionary
var mana := 0


static func template_of(species: Dictionary, at_level: int, aspect: String = "") -> Dictionary:
	var made := [species.kind]
	if species.medium == "air":
		made.append("flying")
	if species.medium == "water":
		made.append("aquatic")
	if species.element:
		made.append(species.element)
	var size: String = species.size if species.size else guess_size(species.key, made, at_level)
	var t := derive(species.key, species.title, at_level, made, size, Rules.whole(species.art.kin_group if species.has("art") else species.group), -1.0, species.nature)
	return varied(_dire(t, Rules.whole(species.art), species.sight) if species.has("art") else t, aspect)


## A dire animal is a challenge for a party of its level: a third more life, harder blows (``might``) that land more often, two turns a round, and each
## has an art of its own. The numbers are set by ``tests/dire_fights.gd``. ``cry``: an attack without a blow that reaches a whole row.
static func _dire(t: Dictionary, art: Dictionary, sight: String) -> Dictionary:
	t.hp = _times(t.hp, 1.33)                                # of the kin as it lives, also where the dire ones hunt in larger packs
	t.xp = Rules.rounded(t.xp * 2)
	t.actions = maxi(t.actions, art.get("actions", 1))
	t.sight = sight
	t.art = art.text
	for b: Dictionary in t.attacks:
		b.dice = _times(b.dice, art.might)
		b.crit += art.get("crit", 0)
		b.to_hit += 20
	t.resolve = maxi(t.resolve, 60)                          # it throws off sleep and fear
	t.resist.mental += 25
	var first: Dictionary = t.attacks[0]
	first.attacks += art.get("blows", 0)
	if art.has("cry"):
		t.attacks.append(_blow("cry", [0, 0, 0], {"reach": Rules.LONG, "area": true, "cry": art.cry, "condition": art.condition, "chance": art.chance, "realm": "mental"}))
	elif art.has("condition"):
		first.merge({"condition": art.condition, "chance": art.chance, "realm": "earth"}, true)
	return t


## Size by the name and kind of a creature, for species that state none.
static func guess_size(key: String, made: Array, at_level: int) -> String:
	for size: String in ["huge", "large", "tiny", "small"]:
		if Rules.table("size_words")[size].any(func(w: String) -> bool: return w in key):
			if size in ["tiny", "small"] and "giant" in key:
				return "medium" if size == "tiny" else "large"
			return size
	if "dragon" in made:
		return "huge" if at_level >= 14 else "large"
	if "giant" in made or ("demon" in made and at_level >= 12) or ("construct" in made and at_level >= 10):
		return "large"
	return "medium"


## Experience a class with base 1000 needs to go from a level to the next.
static func _xp_step(at_level: int) -> int:
	var k: int = Rules.rule("xp_double_until")
	return 1000 * (1 << (k - 2)) / 2 if at_level >= k else 1000 * (1 << (at_level - 2)) if at_level >= 2 else 1000


static func _blow(mode: String, d: Array, more: Dictionary = {}) -> Dictionary:
	return {"name": mode, "dice": d, "mode": mode, "skill": "", "to_hit": 0, "reach": Rules.SHORT, "attacks": 1, "swings": 1, "crit": 0, "condition": null, "chance": 0,
		"realm": null, "area": false, "stamina": 1, "offhand": false, "uses": ""}.merged(more, true)


static func _breath(per_round: float, realm: String) -> Dictionary:
	return _blow("breath", [maxi(1, Rules.rounded(per_round / 10)), 6, 0], {"reach": Rules.LONG, "realm": realm, "area": true})


## A full stat block. ``toughness`` below 0: by the size of the pack, for loners are tougher than pack animals of the same level.
static func derive(key: String, called: String, at_level: int, made: Array, size: String = "medium", group: Array = [1, 1], toughness: float = -1.0,
		nature: String = "normal") -> Dictionary:
	at_level = maxi(1, at_level)
	var si := SIZES.find(size)
	var k := {"resist": {}, "immune": []}
	var table: Dictionary = Rules.table("kinds")
	for kind: String in made:
		var row: Dictionary = table.get(kind, {})
		for f: String in row:
			if f == "resist":
				k.resist.merge(row.resist, true)
			elif f == "immune":
				k.immune.append_array(row.immune)
			elif not k.has(f):
				k[f] = row[f]
	var flying := int("flying" in made)
	var tough := clampf(2.5 / ((group[0] + mini(group[1], 6)) / 2.0), 0.7, 2.5) if toughness < 0 else toughness
	var might: float = SIZE_MIGHT[si]
	var mean_hp := maxf(2.0, (5.0 + 7.0 * (at_level - 1) * (1 + at_level / 80.0)) * might * tough)
	var n_dice := maxi(1, Rules.rounded(mean_hp / 5))
	var resists := {}
	for r: String in Rules.REALMS:
		resists[r] = mini(60, at_level * 2) + k.resist.get(r, 0)
	var n := clampi(1 + at_level / 6 + int(tough >= 1.8), 1, 4)
	var per_round := (1.2 + 1.9 * (at_level - 1)) * might * minf(tough, 1.6)
	var per_hit := maxf(1.2, per_round / n)
	var d_n := maxi(1, Rules.rounded(per_hit / 9))
	var d_sides := clampi(Rules.rounded(per_hit * 0.8 / d_n * 2 - 1), 2, 12)        # four fifths of a blow is rolled
	var damage := [d_n, d_sides, maxi(0, Rules.rounded(per_hit - d_n * (d_sides + 1) / 2.0))]
	var modes: Array = k.get("attacks", ["bite"])
	var venom: Variant = k.get("venom")
	var blows := []
	for i in range(mini(2, modes.size())):
		var mode: String = modes[i]
		var cond: Variant = venom if venom and at_level >= 3 and (i > 0 or modes.size() == 1 or mode == "sting") else null
		blows.append(_blow(mode, damage if i == 0 else [damage[0], maxi(2, damage[1] - 1), damage[2]], {"attacks": n if i == 0 else maxi(1, n - 1), "condition": cond,
			"chance": 20 + at_level if cond else 0, "realm": null if not cond else "air" if cond == "poisoned" else "earth"}))
	if k.get("breath") and at_level >= BREATH_FROM:
		blows.append(_breath(per_round, k.get("realm", k.breath)))
	var immune_to := {}
	for c: String in k.immune:
		immune_to[c] = true
	var made_ := {"key": key, "name": called, "level": at_level, "kinds": made, "size": size, "hp": [n_dice, 4, maxi(0, Rules.rounded(mean_hp - n_dice * 2.5))],
		"ac": Rules.rounded(10 - at_level * 0.55 - k.get("ac", 0) - flying - int(si == 0) + int(si == 4)),
		"speed": clampi(8 + at_level / 4 + k.get("speed", 0) + 3 * flying + (2 - si), 1, 20), "attacks": blows, "resist": resists,
		"spells": k.get("spells", []) if at_level >= 6 else [], "power": clampi(1 + at_level / 8, 1, 7), "group": group,
		"xp": maxi(5, int((0.18 if at_level <= 2 else 0.155) * _xp_step(at_level) * might * tough)), "immune": immune_to.keys(), "crit_immune": bool(k.get("nocrit", false)),
		"deathless": false, "regeneration": int("troll" in key), "actions": 1, "resolve": 0, "rally": [], "aspect": "", "nature": nature}
	return Dispel.give(made_) if Ranks.on else made_


static func _times(d: Array, f: float) -> Array:
	return [d[0], d[1], maxi(0, d[2] + Rules.rounded(Rules.mean(d) * (f - 1)))]


## The same monster with an aspect: "flame", "frost" ... An empty one changes nothing.
static func varied(t: Dictionary, aspect: String) -> Dictionary:
	if aspect == "":
		return t
	var a := Rules.entry("aspects", aspect)
	t = t.duplicate(true)
	for b: Dictionary in t.attacks:
		b.dice = _times(b.dice, a.damage)
	var first: Dictionary = t.attacks[0]
	if a.condition and not first.condition:
		first.merge({"condition": a.condition, "chance": a.chance, "realm": a.realm}, true)
	if a.breath and t.level >= BREATH_FROM and t.group[1] <= 2 and not t.attacks.any(func(b: Dictionary) -> bool: return b.area):
		t.attacks.append(_breath(Rules.mean(first.dice) * first.attacks, a.realm))
	for r: String in a.resist:
		t.resist[r] += a.resist[r]
	return t.merged({"name": "%s %s" % [Words.upper(aspect), t.name], "aspect": aspect, "hp": _times(t.hp, a.hp), "ac": t.ac - a.ac, "speed": clampi(t.speed + a.speed, 1, 20),
		"xp": Rules.rounded(t.xp * a.xp)}, true)


static func spawn(t: Dictionary, rng: PyRandom, called: String = "") -> Monster:
	var m := Monster.new()
	m.template = t
	m.name = called if called else t.name
	m.level = t.level
	m.max_hp = maxi(1, Rules.roll(t.hp, rng))
	m.hp = m.max_hp
	m.max_stamina = 20 + 4 * m.level
	m.stamina = m.max_stamina
	m.kinds = t.kinds
	m.immune = t.immune
	m.abilities = ["regeneration"] if t.regeneration else []
	m.mana = m.level * 3 if t.spells else 0
	return m


func attr(key: String) -> int:
	var v: int = template.speed if key == "spd" else mini(20, 8 + level / 2)
	return v + 2 * strength("empowered") - 2 * strength("weakened") if key in ["str", "dex", "spd"] else v


func base_armor_class() -> int:
	return template.ac


func base_resist(realm: String) -> int:
	return template.resist.get(realm, 0)


func to_hit_base() -> float:
	var cap: int = Rules.rule("to_hit_level_cap")
	return Rules.rule("base_to_hit") + Rules.rule("to_hit_per_level") * mini(level, cap) + maxi(0, level - cap)


func attack_profiles() -> Array:
	return template.attacks


func crit_immune() -> bool:
	return template.crit_immune


func deathless() -> bool:
	return template.deathless


func castable() -> Array:
	return template.spells.map(func(k: String) -> Dictionary: return Rules.entry("spells", k)).filter(func(s: Dictionary) -> bool: return mana >= s.cost)


func max_power(spell: Dictionary) -> int:
	return mini(template.power, mana / spell.cost)


func spell_points(_realm: String) -> int:
	return mana


func pay(spell: Dictionary, power: int) -> void:
	mana = maxi(0, mana - spell.cost * power)
