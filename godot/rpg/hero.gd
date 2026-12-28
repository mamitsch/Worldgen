class_name Hero
extends Actor
## A hero: creation, attributes, skills, spells, gear, levels. See ``worldgen/rpg/character.py``.
##
##     var h := Hero.create("Vi", "yao:tiger", "samurai", {"seed": 7})
##     h.gain_xp(5000)                                      # levels up, opens skill tiers, learns spells
##
## Not carried over: heroes of the older peoples of saved Python games.

const CONDITION_REALM := {"poisoned": "air", "stoned": "earth", "paralyzed": "water", "blinded": "fire", "afraid": "mental", "insane": "mental", "asleep": "mental"}
const PRACTICE := {"weapon": 45, "shield": 35, "spell": 35, "oratory": 45, "other": 6}      # successes a level usually brings
const FAMILY_SHARE := [0.45, 0.2, 0.15, 0.1, 0.05]
const OF_THE_MIND := ["asleep", "afraid", "charmed", "insane"]
const OF_THE_BODY := ["paralyzed", "slowed"]
const STAGES := ["asleep", "awakened", "pure", "ancestral"]
const ANCESTRAL := 3
const ESSENCE_PIECES := 5
const ELEMENT_LEVEL := 4
const PATH_LEVEL := 8
const CHANGE_PRICE := 10
const PATH_DISCOUNT := 0.8
const PATH_PRACTICE := 1.5
const WEAK_ROOT_PRACTICE := 0.5
const PERSONAL_LEVEL := 8

var race: String                     # a people: human, dwarf, elf, yao, half_dwarf, half_elf, half_yao
var cls_key: String
var sex := "female"
var xp := 0
var blood := ""                      # ancestry or bloodline
var blood_stage := 0
var techniques := {}                 # body technique -> depth 1 to 3
var body_steps := 1
var body_hp := 0                     # the part of ``max_hp`` that a technique gave
var body_sp := {}
var attributes := {}
var skills := {}
var tiers := {}                      # tier opened per skill; missing: the first
var branches := {}                   # version chosen per skill
var roots: Array = [""]              # the strong element, "" for humans, and the weak ones
var element := ""                    # the Dao
var path := ""
var minor: Array = []                # [weapon skill or spell, widened] of a pure human, see ``Minor``
var second: Array = []               # [element, path] of its second Dao
var fed := {}                        # experience its treasures have taken in for their next shape, see ``Treasure``
var realm := 1                       # 1 to 7, see ``Realms``
var advised := 0                     # the realm a priest or a master has told the best medicine for
var companions: Array = []           # spirit beasts and familiars, see ``Companion`` and ``Bonds``
var settings := {}                   # stem of an independent treasure -> how it helps, see ``Treasure``
var boons := {}                      # "4" -> ["fire", 2]: what it took to enter a realm, and the grade
var before := {}                     # "4" -> what it was when it could first enter that realm, see ``Realms.fall``
var broken := 0                      # the realm it had before its foundation was broken, 0 when it is back there
var spent := {}                      # stem of a treasure -> energy it has lost by warding off blows, see ``Treasure.ward``
var warded := {}                     # stems of the treasures that have warded off a blow this round
var place := -1                      # 0 to 5 in the order of march, see ``Ranks``
var renown := {}                     # its deeds and memberships, see ``Renown``
var bounds := {}                     # the treasures its soul is bound to, without the shape: {"fate_sword_fire": 3}, the level of the bond
var news := []                       # lines for the log, not kept
var lore := {}                       # what it knows of creatures, see ``Knowing``
var insights := {}                   # trials passed, "legendary:sword"
var spells := {}
var sp := {}                         # realm -> [spell points, most]
var equipment := {}                  # slot -> item or null
var inventory: Array = []
var ammo := {}                       # stackables by key
var loaded := ""                     # the ammunition to shoot; "": whatever fits
var gold := 0
var skill_points := 0
var spell_picks := 0
var bonus_points := 0
var miss_chance := 100
var highest_level := 1
var past_classes: Array = []
var party_of := 6                    # members of the party: decides the slots of a pack


# ------------------------------------------------------------ creation ----
## A hero of level 1. ``race``: a people, for Yao and half-Yao with their blood, "yao:fox"; without one a fitting blood is drawn.
## ``with``: attributes (all eight, instead of bonus points), blood, seed or rng, sex, bonus (points), allocate ({"str": 3}), element (strong root of an ancestry), technique, kit (false: no gear).
## Returns null when the choices do not fit together.
static func create(name_: String, people: String, cls_: String, with: Dictionary = {}) -> Hero:
	var h := Hero.new()
	var sex_: String = with.get("sex", "female")
	var rng: PyRandom = with.rng if with.has("rng") else Lattice.rng(["character", name_, people, cls_, sex_, with.get("seed", 0)])
	h._begin(name_, people, cls_, sex_, with.get("element", ""), with.get("technique", ""), with.get("blood", ""))
	var c := h.cls()
	if c.sex and c.sex != sex_:
		return null
	var need := Rules.points_needed(h.race, cls_, h.blood)
	var bonus: int = with.get("bonus", -1)
	var fixed: Dictionary = with.get("attributes", {})
	if fixed:
		if c.requirements.keys().any(func(a: String) -> bool: return fixed[a] < c.requirements[a]):
			return null
		bonus = 0
		need = 0
	if bonus < 0:
		bonus = Rules.roll_bonus_points(rng)
		for _k in range(200):
			if bonus >= need:
				break
			bonus = Rules.roll_bonus_points(rng)
		bonus = maxi(bonus, need)
	elif bonus < need:
		return null
	h.bonus_points = bonus
	h.attributes.kar = rng.randint(3, 15)
	h.attributes.merge(fixed, true)
	if not h._spend(bonus, with.get("allocate", {})):
		return null
	for s: String in c.primary:
		if s not in Rules.ATTRIBUTES:
			h.skills[s] = 6 + rng.randint(1, 8)
	for f: String in h.families():
		h.skills[f] = maxi(h.skill(f), 8 + rng.randint(1, 8))
	if c.spellbooks and "oratory" in c.learns:
		h.skills.oratory = maxi(h.skill("oratory"), 5 + rng.randint(1, 6))
	for who: String in [h.race, cls_]:
		var known: Dictionary = Rules.table("talents").get(who, {})
		for s: String in known:
			h.skills[s] = h.skill(s) + known[s]
	h.max_hp = h._hp_gain(rng, true) + Rules.rule("starting_hp_bonus")
	h.hp = h.max_hp
	h._lower_miss_chance(rng)
	h._refresh()
	h.stamina = h.max_stamina
	if h.class_spell_level():
		var picks := []
		for book: String in c.spellbooks:
			picks += Rules.table("first_spells")[book].filter(func(k: String) -> bool: return k not in picks).slice(0, 2)
		h.spell_picks = picks.size()
		for k: String in picks:
			h.learn_spell(k)
	h._settle_body()
	if with.get("kit", true):
		h._outfit(rng)
	return h


func _begin(name_: String, people: String, cls_: String, sex_: String, element_: String, technique: String, told: String = "") -> void:
	name = name_
	cls_key = cls_
	sex = sex_
	race = people.get_slice(":", 0)
	var p := Rules.entry("peoples", race)
	if p.blood:
		told = people.get_slice(":", 1) if ":" in people else told
		blood = p.blood if p.blood != "any" else told if told else _fitting_blood(Lattice.rng(["blood", name, race, cls_, sex]))
		blood_stage = p.start
	attributes = Rules.starting_attributes(race, blood)
	attributes.kar = 10
	if blood:
		var b := Rules.entry("bloods", blood)
		roots = [element_ if element_ else Lattice.rng(["roots", name, race, cls_, sex]).choice(b.elements)] + b.opposed
	if blood == "" or p.half:
		techniques[technique if technique else Rules.table("default_technique").get(cls_, "jade_bones")] = 1
	for r: String in Rules.REALMS:
		sp[r] = [0, 0]
	for s: String in Rules.SLOTS:
		equipment[s] = null
	_refresh()


## A bloodline that suits the class.
func _fitting_blood(rng: PyRandom) -> String:
	var wants: Array = cls().primary.filter(func(a: String) -> bool: return a.length() == 3) + cls().requirements.keys()
	var lines: Array = Rules.table("bloods").filter(func(b: Dictionary) -> bool: return b.line)
	var weights := []
	for b: Dictionary in lines:
		var w := 4
		for a: String in wants:
			w += 3 * int(a in b.up) - 3 * int(a in b.down)
		weights.append(maxi(1, w) * maxi(1, w))
	return rng.weighted(lines, weights).key


## Puts the bonus points where they are wished, then where the class needs them, then on what it lives by.
func _spend(left: int, wished: Dictionary) -> bool:
	var cap: int = Rules.rule("attribute_cap")
	for a: String in wished:
		var v := mini(mini(wished[a], left), cap - attributes[a])
		attributes[a] += v
		left -= v
	var asks: Dictionary = cls().requirements
	for a: String in asks:
		var short := maxi(0, asks[a] - attributes[a])
		if short > left:
			return false
		attributes[a] += short
		left -= short
	var order: Array = cls().primary.filter(func(a: String) -> bool: return a in Rules.ATTRIBUTES) + ["vit", "spd", "dex", "str", "int", "pie", "per"]
	var i := 0
	while left > 0 and order.any(func(a: String) -> bool: return attributes[a] < cap):
		var a: String = order[i % order.size()]
		i += 1
		if attributes[a] < cap:
			attributes[a] += 1
			left -= 1
	return true


## What a new hero of the class carries.
func _outfit(rng: PyRandom) -> void:
	var unarmed: bool = "unarmed" in cls().abilities
	for key: String in Rules.table("kit")[cls_key]:
		var it := Rules.item(key)
		var main: Variant = equipment.weapon
		if it.stackable:
			give(it, Rules.table("stacks").get(key, it.bundle))
			if it.kind == "weapon" and can_use(it) and main == null and not unarmed:
				equip(it)
		elif not can_use(it) or (it.kind == "weapon" and unarmed):
			inventory.append(it)
		elif it.slot == "weapon" and main == null:
			equip(it)
		elif it.kind == "weapon" and it.hands == 1 and main and main.hands == 1 and equipment.offhand == null and it.reach == Rules.SHORT and not main.ammo:
			equip(it, "offhand")
		elif it.slot and it.kind != "weapon" and equipment[it.slot] == null and not (it.slot == "offhand" and main and main.hands == 2):
			equip(it)
		else:
			inventory.append(it)
	var s: String = equipment.weapon.skill if equipment.weapon else "hands_feet"
	if s in cls().learns:
		skills[s] = maxi(skill(s), 8 + rng.randint(1, 6))
	gold = 50 + rng.randint(0, 100)


# ------------------------------------------------------- blood and body ----
func cls() -> Dictionary:
	return Rules.entry("classes", cls_key)


func people() -> Dictionary:
	return Rules.entry("peoples", race)


## The people as one says it: "Fox Yao", "Half-Elf".
func people_name() -> String:
	var line: bool = blood and race != "human" and Rules.entry("bloods", blood).line
	return (Rules.entry("bloods", blood).name + " " if line else "") + titled(people().name)


## "Half-Elf" for "half-elf".
static func titled(word: String) -> String:
	return "-".join(Array(word.split("-")).map(func(w: String) -> String: return w.left(1).to_upper() + w.substr(1)))


## The name of its picture.
func look() -> String:
	return "%s/%s/%s" % ["%s:%s" % [race, blood] if people().blood == "any" else race, cls_key, sex]


func strong_root() -> String:
	return roots[0] if blood_stage else ""


## Elements a full dwarf, elf or Yao can never follow. The halves only learn slowly there.
func closed_elements() -> Array:
	return roots.slice(1) if people().blood and not people().half else []


func sight() -> String:
	return Rules.entry("bloods", blood).sight if blood and race != "human" else "day"


## Stage (1 to 3) of the gift of a blood, 0 without it.
func gift(key: String) -> int:
	return blood_stage if blood and Rules.entry("bloods", blood).gift == key else 0


func body_mod(key: String) -> int:
	var v := 0
	if blood:
		var b := Rules.entry("bloods", blood)
		v = (b.mods[blood_stage - 1] if blood_stage else b.asleep).get(key, 0)
	for t: String in techniques:
		v += Rules.entry("techniques", t).mods[techniques[t] - 1].get(key, 0)
	return mini(v + Realms.boon(self, key), 100)


## What the next step of the body can be: the blood, or for humans a technique to deepen or to begin. {key, name, text}
func body_options() -> Array:
	if body_steps >= Rules.table("steps").size():
		return []
	if blood and race != "human":
		var b := Rules.entry("bloods", blood)
		return [{"key": "blood", "name": "%s: %s" % [b.name, STAGES[blood_stage + 1]], "text": Rules.stage_words(b, blood_stage + 1)}]
	var out := []
	for t: Dictionary in Rules.table("techniques"):
		var d: int = techniques.get(t.key, 0)
		if d < t.mods.size():
			out.append({"key": t.key, "name": t.name + (", depth %d" % (d + 1) if d else ", new"), "text": t.texts[d]})
	return out


func body_price() -> int:
	return Rules.table("steps")[body_steps][1] if body_options() else 0


func _needs_rites() -> bool:
	return people().blood and not people().half and not insights.has("ancestors_mark")


## What keeps the next step of the body shut, "" when it can be taken. ``party``: whose packs hold the essence.
func body_obstacle(party: Array = [], trainer: bool = false) -> String:
	if not body_options():
		return "the body is fully trained"
	var step: Array = Rules.table("steps")[body_steps]
	if highest_level < step[0]:
		return "needs level %d" % step[0]
	if Ranks.on and realm < Realms.at(step[0]):
		return "needs the realm of " + Realms.called(Realms.at(step[0]))
	if skill_points < step[1]:
		return "needs %d points" % step[1]
	if _needs_rites() and not trainer:
		if blood_stage + 1 == ANCESTRAL:
			if not insights.has("ancestor"):
				return "needs the trial of the ancestor"
		elif _essence(party) == "":
			return "needs %d %s or better" % [ESSENCE_PIECES, Rules.item(_essences()[0]).name]
	return ""


## Essences that make a blood pure, the cheapest first.
static func _essences() -> Array:
	return Rules.table("essences")


func _essence(party: Array) -> String:
	for key: String in _essences():
		var n := 0
		for h: Hero in party if party else [self]:
			n += h.count(key)
		if n >= ESSENCE_PIECES:
			return key
	return ""


## Takes the next step of the body, if nothing keeps it shut.
func train_body(key: String = "blood", party: Array = [], trainer: bool = false) -> bool:
	if body_obstacle(party, trainer) or not body_options().any(func(o: Dictionary) -> bool: return o.key == key):
		return false
	if _needs_rites() and not trainer and blood_stage + 1 < ANCESTRAL:
		var essence := _essence(party)
		var left := ESSENCE_PIECES
		for h: Hero in [self] + party.filter(func(m: Hero) -> bool: return m != self):
			left -= h.take(essence, left) if left else 0
	skill_points -= body_price()
	body_steps += 1
	if key == "blood":
		blood_stage += 1
	else:
		techniques[key] = techniques.get(key, 0) + 1
	_refresh()
	_settle_body()
	return true


## A gift of fate: the blood of a half is awake from birth and stays a stage ahead.
func wake_blood() -> void:
	blood_stage = maxi(blood_stage, 1)
	_refresh()
	_settle_body()


const TREASURE_LEVEL := 40


## Why a human cannot take in the blood of a great beast, "" when it is possible.
func blood_obstacle() -> String:
	return "only humans can take in blood" if race != "human" else "carries a bloodline already" if blood else "sealed until level %d" % TREASURE_LEVEL if highest_level < TREASURE_LEVEL else ""


## The treasure of a human: the blood of a great beast. Every Dao stays open.
func take_in_blood(which: String) -> bool:
	if blood_obstacle():
		return false
	var b := Rules.entry("bloods", which)
	blood = which
	blood_stage = 1
	roots = [b.elements[0]]
	for a: String in b.up:
		attributes[a] = clampi(attributes[a] + 1, 1, maxi(attributes[a], Rules.rule("attribute_cap")))
	for a: String in b.down:
		attributes[a] = maxi(1, attributes[a] - 1)
	_refresh()
	return true


## Brings the shares of hit points and mana that a technique adds up to date.
func _settle_body() -> void:
	var want := (max_hp - body_hp) * body_mod("hp") / 100
	max_hp += want - body_hp
	if alive():
		hp = maxi(1, mini(max_hp, hp + want - body_hp))
	body_hp = want
	for r: String in sp:
		var had: int = body_sp.get(r, 0)
		var more: int = (sp[r][1] - had) * body_mod("mana") / 100
		sp[r][0] = maxi(0, mini(sp[r][1] + more - had, sp[r][0] + more - had))
		sp[r][1] += more - had
		body_sp[r] = more


func _refresh() -> void:
	kinds = ["humanoid", race]
	abilities = cls().abilities.duplicate()
	if gift("wings"):
		abilities.append("flying")
	max_stamina = 2 * attr("vit") + attr("str") + 3 * level
	stamina = mini(stamina, max_stamina)


func attr(key: String) -> int:
	var v: int = attributes[key] + worn_mod(key) + dao_mod(key)
	return v + 2 * strength("empowered") - 2 * strength("weakened") if key in ["str", "dex", "spd"] else v


func skill(key: String) -> int:
	return skills.get(key, 0)


## Hit points regained at the end of each round.
func regen() -> int:
	var sap := gift("sap")
	return worn_mod("regen") + dao_mod("regen") + (1 + level / [12, 7, 4][sap - 1] if sap else 0)


## Sum of a modifier over everything worn. Of the same rune only the strongest counts.
func worn_mod(key: String) -> int:
	var total := 0
	var runes := []
	var aside := 0                                          # of what hovers at its side only the strongest counts
	for slot: String in equipment:
		var it: Variant = equipment[slot]
		if it:
			var gives := 0
			for m: Array in it.mods:
				gives += m[1] if m[0] == key else 0
			if slot in Treasure.SIDES:
				aside = maxi(aside, gives)
			else:
				total += gives
			for m: Array in it.rune:
				if m[0] == key:
					runes.append(m[1])
	if runes.size() > 1:
		total += runes.max() - runes.reduce(func(a: int, b: int) -> int: return a + b)
	return total + aside


# -------------------------------------------------------------- weight ----
func worn_weight() -> float:
	var out := 0.0
	for it: Variant in equipment.values():
		if it and not it.stackable:
			out += it.weight
	return out


## Weight that is felt: what lies in a pouch does not count.
func load_felt() -> float:
	var out := worn_weight()
	for it: Dictionary in inventory:
		out += it.weight
	for k: String in ammo:
		out += Rules.item(k).weight * ammo[k]
	return out - (Bags.space(self).light if inventory.any(func(i: Dictionary) -> bool: return i.kind == "bag") else 0.0)


func carrying_capacity() -> float:
	return attributes.str * 9 + attributes.vit * 4.5


## Load in steps from 0, below half the capacity, to 4.
func encumbrance() -> int:
	var share := 100 * load_felt() / maxf(1.0, carrying_capacity())
	return int(share >= 50) + int(share >= 67) + int(share >= 76) + int(share >= 91)


func base_armor_class() -> int:
	var ac := 10
	var heavy := false
	for it: Variant in equipment.values():
		if it == null or it.kind == "weapon":
			continue
		ac -= it.ac + it.bonus
		if it.kind == "shield":
			ac -= skill("shield") / 34 + 2 * legend("shield")
		heavy = heavy or it.armor == "mail" or it.armor == "plate" or it.kind == "shield"
	ac -= Rules.stat_bonus(attr("dex")) + Rules.stat_bonus(attr("spd")) + skill("reflexion") / 20 + 2 * legend("reflexion")
	if "ninja_ac" in abilities and not heavy:
		ac -= level / 3 + skill("ninjutsu") / 20
	return ac + [0, 0, 1, 2, 4][encumbrance()] + worn_mod("ac") - dao_mod("ac") - body_mod("ac")


func base_resist(realm: String) -> int:
	var r := 2 * level + maxi(0, attr("kar") - 12)
	for k: String in ["resist_" + realm, "resist_all"]:
		r += worn_mod(k) + body_mod(k)
	r += dao_mod("resist_" + realm)
	return r + skill("mind_control") / 4 + 25 * int(legend("mind_control") > 0) if realm == "mental" else r


func add_condition(cond: String, turns: int, power: int = 1) -> bool:
	if (cond in OF_THE_MIND and legend("mind_control") > 1) or (cond in OF_THE_BODY and higher_dao() == "mountain"):
		return false
	if cond == "diseased" and body_mod("health"):
		return false
	var tough := body_mod("poison") if cond == "poisoned" else 0
	if tough >= 100:
		return false
	if tough and turns != Rules.PERMANENT:
		turns = maxi(1, int(Grid.rint(turns * (100 - tough) / 100.0)))
	return super(cond, turns, power)


# ------------------------------------------------------------- attacks ----
## Percent to hit before the weapon counts.
func to_hit_base() -> float:
	return (Rules.rule("base_to_hit") + Rules.rule("to_hit_per_miss_point") * (100 - miss_chance) + Rules.MODE_STEP * Rules.stat_bonus(attr("dex"))
		+ [0, -5, -10, -20, -30][encumbrance()])


func damage_bonus() -> int:
	var s := attr("str")
	return Rules.stat_bonus(s) if s >= 15 else -1 if s < 6 else 0


## [attacks, swings of each]
func _counts(with: String) -> Array:
	var attacks := 1 + int(level + 2 * Rules.stat_bonus(attr("spd")) > cls().attack_rate)
	var reach := attr("dex") + level / 2
	var swings := 1 + int(reach >= 18) + int(reach >= 26)
	return [mini(attacks, Rules.rule("max_attacks")), mini(swings, Rules.rule("max_swings")) + int(legend(with) > 0) + dao_mod("swings")]


## Percent chance that a hit kills outright, before the level of the target counts.
func killing_blow(is_helpless: bool = false, hidden: bool = false) -> int:
	var tier := skill_tier("kirijutsu")
	if "critical" not in abilities or not (is_helpless or tier >= Rules.MASTER or (hidden and tier >= Rules.EXPERT)):
		return 0
	return skill("kirijutsu") / 5 + 5 * int("ninja_crit" in abilities) + dao_mod("crit")


## How far the hero is on the ladder of the Shadow Arts: in darkness, before a fight, in it, hide and strike. -1 without it.
func stealth() -> int:
	if "hide" not in abilities:
		return -1
	var tier := skill_tier("ninjutsu")
	return mini(3, maxi(tier, mini(2, tier + Rules.table("stealth_start").get(cls_key, 0))))


## The ways to attack in a round, the weapon first: {name, dice, mode, skill, to_hit, reach, attacks, swings, crit, condition, chance, realm, stamina, offhand, uses}
func attack_profiles() -> Array:
	var w: Variant = equipment.weapon
	var off: Variant = equipment.offhand
	if w and w.ammo and ammo_for(w) == null:
		w = null                                            # nothing to shoot: fists and feet
	var out := [_weapon_profile(w, false) if w else _unarmed_profile()]
	if off and off.kind == "weapon":
		out.append(_weapon_profile(off, true))
	for p: Dictionary in out if minor else []:
		Minor.to_profile(self, p)
	return out


func _weapon_profile(w: Dictionary, offhand: bool) -> Dictionary:
	var s := skill(w.skill)
	var counts := _counts(w.skill)
	if offhand:                                             # a second weapon needs speed or experience, and skill
		counts = [mini(Rules.rule("max_secondary"), 1 + int(counts[0] > 1 and s >= 40)), 1]
	var hit: int = w.to_hit + 5 * w.bonus + s / 3 - 10 * int(offhand)
	if w.reach >= Rules.THROWN:
		hit += skill("eagle_eye") / 5 + dao_mod("ranged") + 10 * int(legend("eagle_eye") > 0)
	var d := Rules.dice(w.damage)
	d[2] += w.bonus + damage_bonus()
	var out := {"name": w.name, "mode": w.modes[0], "skill": w.skill, "reach": w.reach, "attacks": counts[0], "swings": counts[1], "crit": w.crit,
		"condition": w.condition, "chance": w.chance, "stamina": 1 + int(w.weight >= 8), "offhand": offhand, "uses": ""}
	if w.ammo:
		var shot: Dictionary = ammo_for(w)
		hit += shot.to_hit + 5 * shot.bonus
		d[2] += (Rules.dice(shot.damage)[2] if shot.damage else 0) + shot.bonus
		if shot.condition:
			out.condition = shot.condition
			out.chance = shot.chance
		out.uses = shot.key
	elif w.stackable:
		out.uses = w.key
	out.realm = CONDITION_REALM.get(out.condition)
	out.dice = d
	out.to_hit = hit
	return out


func _unarmed_profile() -> Dictionary:
	var counts := _counts("hands_feet")
	var d := [1, 3, damage_bonus()]
	if "unarmed" in abilities:
		d = [1 + level / 6, 4, 1 + level / 3 + damage_bonus()]
	if gift("claws"):
		d[2] += 2 + gift("claws") * level / 8
	return {"name": "Hands & Feet", "dice": d, "mode": "punch", "skill": "hands_feet", "to_hit": skill("hands_feet") / 3, "reach": Rules.SHORT,
		"attacks": counts[0], "swings": counts[1], "crit": 0, "condition": null, "chance": 0, "realm": null, "stamina": 1, "offhand": false, "uses": ""}


## The ammunition the next shot will use: the loaded kind while it lasts, else the first that fits; null when there is none.
func ammo_for(weapon: Dictionary) -> Variant:
	if loaded and ammo.get(loaded, 0) > 0 and Rules.item(loaded).ammo == weapon.ammo:
		return Rules.item(loaded)
	for k: String in ammo:
		var it := Rules.item(k)
		if ammo[k] > 0 and it.kind == "ammo" and it.ammo == weapon.ammo:
			return it
	return null


## Attacks the weapon in hand, or another one, can still make; -1 for those that need no ammunition.
func shots_left(weapon: Variant = equipment.weapon) -> int:
	if not weapon:
		return -1
	if weapon.ammo:
		var n := 0
		for k: String in ammo:
			var it := Rules.item(k)
			if it.kind == "ammo" and it.ammo == weapon.ammo:
				n += ammo[k]
		return n
	return ammo.get(weapon.key, 0) if weapon.stackable else -1


## Uses up one arrow, stone or thrown weapon. False when there was none left.
func spend_shot(key: String) -> bool:
	var n: int = ammo.get(key, 0)
	if n <= 0:
		return false
	if n > 1:
		ammo[key] = n - 1
		return true
	ammo.erase(key)
	for slot: String in ["weapon", "offhand"]:              # the last thrown weapon has left the hand
		if equipment[slot] and equipment[slot].key == key:
			equipment[slot] = null
	return true


func weapon_modes() -> Array:
	var w: Variant = equipment.weapon
	if w and w.ammo and ammo_for(w) == null:
		w = null
	return w.modes if w else ["punch", "kick"]


func initiative(rng: PyRandom) -> int:
	return super(rng) - 3 * encumbrance() + body_mod("initiative")


func branch(key: String) -> String:
	return branches.get(key, "")


func dao_strike() -> Array:
	var h := _higher()
	return h.strike if h and h.strike[0] and higher_dao() else [null, 0]


func wound() -> String:
	return Rules.entry("elements", element).wound if element else "weakened"


# --------------------------------------------------------------- magic ----
func mixes(spell: Dictionary) -> bool:
	return "alchemy" in spell.books and ([cls_key] + past_classes.map(func(c: Array) -> String: return c[0])).any(
		func(c: String) -> bool: return "alchemy" in Rules.entry("classes", c).spellbooks)


func max_power(spell: Dictionary) -> int:
	return mini(power_limit(spell), sp[spell.realm][0] / spell.cost)


func castable() -> Array:
	var known := spells.keys()
	known.sort()
	return known.map(func(k: String) -> Dictionary: return Rules.entry("spells", k)).filter(func(s: Dictionary) -> bool: return sp[s.realm][0] >= s.cost)


func spell_points(realm: String) -> int:
	return sp[realm][0]


func pay(spell: Dictionary, power: int) -> void:
	sp[spell.realm][0] = maxi(0, sp[spell.realm][0] - spell.cost * power)


## Gives back up to so many spell points in every realm. Returns the total.
func restore_spell_points(amount: int) -> int:
	var total := 0
	for r: String in sp:
		var n := mini(amount, sp[r][1] - sp[r][0])
		sp[r][0] += n
		total += n
	return total


## The spell families the class can learn, as skills.
func families() -> Array:
	return Rules.families().filter(func(f: String) -> bool: return f in cls().learns)


## Highest spell level the class may learn at this level, 0 for none.
func class_spell_level() -> int:
	var c := cls()
	if not c.spellbooks or level < c.spell_start:
		return 0
	return 7 if c.spell_start == 1 else mini(7, 1 + (level - c.spell_start) / 2)


## Highest power the hero may cast a known spell at.
func power_limit(spell: Dictionary) -> int:
	return clampi(level - spell.level + 1, 1, Rules.rule("max_power")) if spells.has(spell.key) else 0


## Highest spell level the skill in a family opens.
func family_level(family: String) -> int:
	return Rules.rule("spell_level_thresholds").filter(func(t: int) -> bool: return skill(family) >= t).size()


func _open_level(family: String) -> int:
	var best := 0
	for f: String in families():
		best = maxi(best, family_level(f))
	var entry := 8
	for b: String in cls().spellbooks:
		for s: Dictionary in Rules.spells_of(b):
			if s.family == family:
				entry = mini(entry, s.level)
	return maxi(maxi(family_level(family), best - Rules.rule("family_lag")), entry if entry < best else 0)


## Spells of the books of the class that skill and level allow and that are not known.
func learnable_spells() -> Array:
	var top := class_spell_level()
	var open := {}
	for f: String in families():
		open[f] = mini(top, _open_level(f))
	var out := {}
	for b: String in cls().spellbooks:
		for s: Dictionary in Rules.spells_of(b, top):
			if not spells.has(s.key) and s.level <= open[s.family]:
				out[s.key] = s
	return Records.ordered(out.values(), func(s: Dictionary) -> Array: return [s.level, s.name])


## Learns a spell the hero may pick now.
func learn_spell(key: String) -> bool:
	if spell_picks < 1 or not learnable_spells().any(func(s: Dictionary) -> bool: return s.key == key):
		return false
	spell_picks -= 1
	_take_in(key)
	return true


## The first spell of a realm brings spell points of that realm.
func _take_in(key: String) -> void:
	var s := Rules.entry("spells", key)
	var first := not spells.keys().any(func(k: String) -> bool: return Rules.entry("spells", k).realm == s.realm)
	spells[key] = true
	if first:
		var gain: int = s.cost + 2 + Rules.stat_bonus(attributes.pie)
		sp[s.realm][0] += gain
		sp[s.realm][1] += gain


func _known() -> Array:
	var keys := spells.keys()
	keys.sort()
	return keys.map(func(k: String) -> Dictionary: return Rules.entry("spells", k))


func _grow_spell_points(rng: PyRandom) -> void:
	var known := {}
	for s: Dictionary in _known():
		known[s.realm] = known.get(s.realm, 0) + 1
	for r: String in known:
		var gain: int = rng.randint(1, 3) + known[r] + Rules.stat_bonus(attributes.pie)
		sp[r][0] += gain
		sp[r][1] += gain


# -------------------------------------------------------------- skills ----
func may_learn(key: String) -> bool:
	return key in cls().learns and (Ranks.on or level >= PERSONAL_LEVEL or Rules.entry("skills", key).category != "personal")


## Study: spends skill points on a skill, up to the cap of its tier. Returns the points spent.
func train(key: String, points: int = 1) -> int:
	if not may_learn(key) or not Rules.entry("skills", key).by_study:
		return 0
	var each := per_point(key)
	var room := study_room(key)
	points = mini(mini(points, skill_points), (room + each - 1) / each)
	if points > 0:
		skills[key] = skill(key) + mini(room, points * each)
		skill_points -= points
	return maxi(0, points)


## How many points study can still bring: up to the tier, and for knowledge only as far as experience goes, see ``Learning``.
func study_room(key: String) -> int:
	return maxi(0, (Learning.by_books(self, key) if Ranks.on and key in Learning.SKILLS else skill_ceiling(key)) - skill(key))


## What a point of study brings: less where the profession is slow.
func per_point(key: String) -> int:
	if Ranks.on and key in Learning.SKILLS:
		return Learning.POINT
	var n: int = Rules.rule("study_per_point")
	return maxi(1, int(n * SkillList.pace(self, key))) if Ranks.on else n


func skill_tier(key: String) -> int:
	var needs := 0
	var all: Array = Rules.table("tiers")
	while needs < all.size() - 1 and skill(key) > all[needs].cap:
		needs += 1
	return maxi(tiers.get(key, 0), needs)


## How far the skill can grow before the next tier has to be opened.
func skill_ceiling(key: String) -> int:
	return mini(Rules.rule("skill_cap"), Rules.table("tiers")[skill_tier(key)].cap)


## The next tier, or an empty dictionary.
func next_tier(key: String) -> Dictionary:
	var i := skill_tier(key) + 1
	var all: Array = Rules.table("tiers")
	return all[i] if i < all.size() and (i <= Rules.GRANDMASTER or Rules.table("legends").has(key)) else {}


## What still keeps the next tier shut, "" when it can be opened now. ``trainer``: a master of the skill is at hand.
func tier_obstacle(key: String, trainer: bool = false) -> String:
	var t := next_tier(key)
	if not t:
		return "the highest tier is open"
	if not may_learn(key):
		return "%s cannot learn it" % Rules.a(cls().name)
	if t.insight and not on_path(key):
		return "not on this path"
	if skill(key) < skill_ceiling(key):
		return "needs skill %d" % skill_ceiling(key)
	if Ranks.on:
		var shut := Realms.shut(self, key, skill_tier(key) + 1)
		if shut:
			return shut
	elif highest_level < t.level:
		return "needs level %d" % t.level
	if skill_points < tier_price(key):
		return "needs %d points" % tier_price(key)
	if t.trainer and not trainer and not (Ranks.on and key == Knowing.SKILL):      # creatures are its only teachers
		return "needs a trainer"
	if t.insight and not insights.has("%s:%s" % [t.key, key]):
		return "needs a trial"
	return ""


## The tier above Grandmaster whose trial the hero is ready for (points can still be missing), or an empty dictionary.
func trial_open(key: String) -> Dictionary:
	var t := next_tier(key)
	if not t or not t.insight or not on_path(key) or insights.has("%s:%s" % [t.key, key]) or skill(key) < skill_ceiling(key) \
			or (Realms.shut(self, key, skill_tier(key) + 1) != "" if Ranks.on else highest_level < t.level):
		return {}
	return t


func legend(key: String) -> int:
	return maxi(0, tiers.get(key, 0) - Rules.GRANDMASTER)


func open_tier(key: String, trainer: bool = false) -> bool:
	if tier_obstacle(key, trainer):
		return false
	skill_points -= tier_price(key)
	tiers[key] = skill_tier(key) + 1
	return true


## Skill points for the next tier: spell families and crafts cost half, skills of the path a fifth less.
func tier_price(key: String) -> int:
	var t := next_tier(key)
	if not t:
		return 0
	var half: bool = Rules.is_family(key) or Rules.entry("skills", key).category == "craft"
	return ceili(t.price * (Rules.rule("family_price") if half else 1.0) * (PATH_DISCOUNT if on_path(key) else 1.0) - 1e-9)


# ----------------------------------------------------------------- dao ----
func on_path(key: String) -> bool:
	return (path != "" and key in Rules.entry("paths", path).skills) or (second.size() > 1 and key in Rules.entry("paths", second[1]).skills)


func dao_mod(key: String) -> int:
	if element == "":
		return 0
	var twice := int(element == strong_root()) + int(equipment.values().any(func(it: Variant) -> bool: return it != null and it.dao == element))
	var v: int = Rules.entry("elements", element).mods.get(key, 0) * (1 + twice)
	if second:
		v += Rules.entry("elements", second[0]).mods.get(key, 0)
	var h := _higher()
	return v + h.mods[key] if h and h.mods.has(key) and higher_dao() else v


func _higher() -> Dictionary:
	for h: Dictionary in Rules.table("higher"):
		if h.element == element and h.path == path:
			return h
	return {}


## Element and path become one with the first Legendary skill of the path, if the pair fits.
func higher_dao() -> String:
	var h := _higher()
	return h.key if h and Rules.entry("paths", path).skills.any(func(s: String) -> bool: return legend(s) > 0) else ""


## Elements open to the hero: at first all that the blood does not close, later all but the opposed one.
func element_options() -> Array:
	if highest_level < ELEMENT_LEVEL:
		return []
	var shut := closed_elements()
	if element:
		shut += [element, Rules.entry("elements", element).opposed]
	return Rules.table("elements").filter(func(e: Dictionary) -> bool: return e.key not in shut)


func choose_element(key: String) -> bool:
	if not _turn(key, element, element_options()):
		return false
	element = key
	_refresh()
	return true


func path_options() -> Array:
	if highest_level < PATH_LEVEL or element == "":
		return []
	return Rules.table("paths").filter(func(p: Dictionary) -> bool:
		return p.skills.any(func(s: String) -> bool: return s in cls().learns) and (path == "" or p.key in Rules.entry("paths", path).compatible))


func choose_path(key: String) -> bool:
	if not _turn(key, path, path_options()):
		return false
	path = key
	return true


## The first choice is free, a turn costs skill points.
func _turn(to: String, now: String, options: Array) -> bool:
	if not options.any(func(o: Dictionary) -> bool: return o.key == to) or (now and skill_points < CHANGE_PRICE):
		return false
	skill_points -= CHANGE_PRICE if now else 0
	return true


## The versions of a skill to choose from: two at Master, none before or after the choice.
func branch_options(key: String) -> Array:
	if branches.has(key) or skill_tier(key) < Rules.MASTER or not may_learn(key):
		return []
	return Rules.table("branches").filter(func(b: Dictionary) -> bool: return b.skill == key)


func choose_branch(key: String) -> bool:
	var b := Rules.entry("branches", key)
	if b not in branch_options(b.skill):
		return false
	branches[b.skill] = key
	return true


## How the versions, the higher Dao and the blood of the hero change a spell.
func spell_mods(spell: Dictionary) -> Dictionary:
	var mods: Dictionary = Rules.entry("branches", branches[spell.family]).mods if branches.has(spell.family) else {}
	var might := Realms.boon(self, "might")
	if might:
		mods = Rules.merged(mods, {"damage": 1 + might / 100.0, "heal": 1 + might / 100.0})
	var h := _higher()
	if h and spell.family in h.families and higher_dao():
		mods = Rules.merged(mods, h.spell_mods)
	if gift("grace"):
		mods = Rules.merged(mods, {"heal": [1.15, 1.25, 1.4][gift("grace") - 1]})
	if gift("breathing") and spell.kind in ["damage", "drain"]:
		mods = Rules.merged(mods, {"damage": [1.1, 1.2, 1.33][gift("breathing") - 1]})
	return mods


## Practice: skills that grow by use may improve by one per lesson. True if one did.
func use_skill(key: String, rng: PyRandom, lessons: int = 1) -> bool:
	var s := Rules.entry("skills", key)
	if not s.by_use or key not in cls().learns:
		return false
	var cap: int = Rules.rule("skill_cap")
	var pace := (PATH_PRACTICE if on_path(key) else 1.0) * (WEAK_ROOT_PRACTICE if element and element in roots.slice(1) else 1.0) * (SkillList.pace(self, key) * Treasure.pace(self, key) if Ranks.on else 1.0)
	var talent: int = maxi(attributes.int, attributes.pie) if Rules.is_family(key) else attributes[s.attribute]
	var improved := false
	for _k in range(lessons):
		var now := skill(key)
		var chance: float = ((cap - now) / float(Rules.rule("skill_gain_divisor")) + (talent - 10)) * pace
		if now < skill_ceiling(key) and rng.random() * 100 < chance:
			skills[key] = now + 1
			improved = true
	return improved


## An attempt at something hard; success teaches.
func skill_check(key: String, rng: PyRandom, difficulty: int = 50) -> bool:
	var chance := clampi(skill(key) + 3 * attr(Rules.entry("skills", key).attribute) + level - difficulty, 2, 98)
	if rng.randint(1, 100) > chance:
		return false
	use_skill(key, rng, Rules.rule("lessons_exploring"))
	return true


## Spends the points as a sensible player would: opens tiers first, saves for the next one, studies the rest.
func auto_train(rng: PyRandom, trainer: bool = false) -> void:
	var c := cls()
	var weapon: String = equipment.weapon.skill if equipment.weapon else "hands_feet"
	var full: bool = c.spell_start == 1
	var mine: Array = c.primary.filter(func(s: String) -> bool: return s not in Rules.ATTRIBUTES and may_learn(s))
	for s: String in [weapon] + best_families(3 if full else 2):
		if s not in mine and may_learn(s):
			mine.append(s)
	for s: String in (["oratory"] if full and c.spellbooks else []) + (["shield"] if skill("shield") >= Rules.table("tiers")[0].cap else []):
		if s not in mine and may_learn(s):
			mine.append(s)
	if element == "" and element_options():
		choose_element(roots[0] if roots[0] else Rules.roll_root(rng, attributes))
	if trainer and path == "" and path_options():
		var calling: String = c.primary.filter(func(s: String) -> bool: return s not in Rules.ATTRIBUTES)[0]
		choose_path(Records.largest(path_options(), func(p: Dictionary) -> Array:
			var practised := 0
			for s: String in p.skills:
				practised += skill(s)
			return [int(calling in p.skills), p.skills.filter(func(s: String) -> bool: return s in c.skills and Rules.is_family(s)).size(), practised]).key)
	if trainer and path:
		for t: Dictionary in Rules.table("tiers").slice(Rules.LEGENDARY):
			if highest_level >= t.level:
				for s: String in Rules.entry("paths", path).skills:
					insights["%s:%s" % [t.key, s]] = true
	var others := []
	for s: Dictionary in Rules.table("skills"):
		if s.by_study and may_learn(s.key) and s.key not in mine and s.category != "craft":      # crafts are for the player to choose
			others.append(s.key)
	while true:
		while body_obstacle([], trainer) == "":
			var options := body_options().map(func(o: Dictionary) -> String: return o.key)
			var own := techniques.keys().filter(func(t: String) -> bool: return t in options)
			options.sort()
			train_body("blood" if "blood" in options else own[0] if own else rng.choice(options), [], trainer)
		var soon := []                                      # the prices of the gates the hero will stand at soon
		for s: String in mine:
			while tier_obstacle(s, trainer) == "":
				open_tier(s, trainer)
			if branch_options(s):
				choose_branch(rng.choice(branch_options(s)).key)
		for s: String in mine:
			var t := next_tier(s)
			if t and (not t.insight or on_path(s)) and highest_level >= t.level - 1 and skill(s) >= skill_ceiling(s) - 6:
				soon.append(tier_price(s))
		if body_options() and highest_level >= Rules.table("steps")[body_steps][0] - 1 and (trainer or not _needs_rites() or not _seeks_ancestor()):
			soon.append(body_price())
		if skill_points <= (soon.min() if soon else 0):
			return
		var pools := [mine, others].map(func(p: Array) -> Array:
			return p.filter(func(s: String) -> bool: return Rules.entry("skills", s).by_study and study_room(s) > 0))
		var pool: Array = pools[0] if pools[0] and (rng.random() < 0.7 or not pools[1]) else pools[1]
		if not pool:
			return
		train(rng.choice(pool))


## Is the trial of the ancestor what is missing for the last step of the blood?
func _seeks_ancestor() -> bool:
	return _needs_rites() and blood_stage + 1 == ANCESTRAL and highest_level >= Rules.table("steps")[-1][0] and not insights.has("ancestor")


## The families the hero knows spells of, those of the calling first, then the most practised.
func best_families(n: int = 6) -> Array:
	var known := {}
	for s: Dictionary in _known():
		known[s.family] = true
	return Records.ordered(families().filter(func(f: String) -> bool: return known.has(f)), func(f: String) -> Array: return [int(f not in cls().primary), -skill(f)]).slice(0, n)


## The practice a level brings, for a hero whose fights nobody played.
func _seasoned(rng: PyRandom) -> void:
	use_skill(equipment.weapon.skill if equipment.weapon else "hands_feet", rng, PRACTICE.weapon)
	if equipment.offhand and equipment.offhand.kind == "shield":
		use_skill("shield", rng, PRACTICE.shield)
	var full: bool = cls().spell_start == 1
	var ranked := best_families()
	for i in range(ranked.size()):
		use_skill(ranked[i], rng, int(Grid.rint(PRACTICE.spell * FAMILY_SHARE[mini(i, 4)] * Rules.rule("lessons_spell") / (1.0 if full else 4.0))))
	if ranked:
		use_skill("oratory", rng, PRACTICE.oratory / (1 if full else 4))
	for s: String in cls().primary:
		if s not in Rules.ATTRIBUTES and Rules.entry("skills", s).category == "physical":
			use_skill(s, rng, PRACTICE.other)


## Raises the hero to a level with the practice and lessons that usually brings.
func rise_to(to: int, rng: PyRandom = null) -> void:
	if rng == null:
		rng = Lattice.rng(["rise", name, race, cls_key, to])
	while level < mini(to, Rules.rule("max_level")):
		_seasoned(rng)
		xp = maxi(xp, xp_for(level + 1))
		level_up(rng, true, true)


# -------------------------------------------------------------- levels ----
func _hp_gain(rng: PyRandom, first: bool = false) -> int:
	var vit: int = attributes.vit
	var bonus := Rules.stat_bonus(vit) if vit >= 15 else -1 if vit < 8 else 0
	return maxi(1, Rules.roll(cls().hp_start if first else cls().hp_level, rng) + bonus)


func _lower_miss_chance(rng: PyRandom) -> void:
	if level <= Rules.rule("to_hit_level_cap"):
		miss_chance -= mini(miss_chance, Rules.roll(cls().miss_die, rng))


## Experience needed in all to reach a level: it doubles up to level 11, then grows by a fixed step.
func xp_for(to: int) -> int:
	var k: int = Rules.rule("xp_double_until")
	if to <= 1:
		return 0
	return cls().xp_base * (1 << (mini(to, k) - 2)) + maxi(0, to - k) * cls().xp_step


func can_level_up() -> bool:
	return level < Rules.rule("max_level") and xp >= xp_for(level + 1)


## Adds experience. With ``auto`` the hero levels up at once. Returns what each level brought.
func gain_xp(amount: int, auto: bool = true, rng: PyRandom = null) -> Array:
	amount = maxi(0, amount)
	xp += Companion.feed(self, Treasure.feed(self, amount), amount) if Ranks.on else amount
	var ups := []
	while auto and alive() and can_level_up():
		ups.append(level_up(rng))
	return ups


## One level: {level, hp, attributes, points, spells}. Without ``auto`` the player spends ``skill_points`` and ``spell_picks``.
func level_up(rng: PyRandom, auto: bool = true, trainer: bool = false) -> Dictionary:
	if rng == null:
		rng = Lattice.rng(["levelup", name, race, cls_key, level, xp])
	level += 1
	var more := 1                                           # levels regained after a change of class bring one hit point each
	if level > highest_level:
		highest_level = level
		more = _hp_gain(rng)
		_lower_miss_chance(rng)
	if trainer:                                             # nobody played this life: it went well
		if Ranks.on and not self is Beast:
			Realms.climb(self)
	max_hp += more
	hp += more
	var gains := {}                                         # one attribute rises; a coin decides whether another one does too
	while true:
		var open := Rules.ATTRIBUTES.slice(0, -1).filter(func(a: String) -> bool: return attributes[a] < Rules.rule("attribute_cap") and not gains.has(a))
		if not open:
			break
		gains[rng.choice(open)] = 1
		if rng.random() < 0.5:
			break
	for a: String in gains:
		attributes[a] += 1
	var points: int = 4 + rng.randint(1, 6) + people().lesson
	skill_points += points
	if auto:
		auto_train(rng, trainer)
	var learned := []
	var options := learnable_spells()
	var n := 0
	if options:
		n = mini(options.size(), 1 + int(cls().spell_start == 1 and rng.random() < 0.35))
	spell_picks += n
	if auto and options:
		learned = _pick_spells(options, n, rng)
		for k: String in learned:
			learn_spell(k)
	_grow_spell_points(rng)
	_refresh()
	_settle_body()
	stamina = max_stamina
	if Ranks.on:
		Companion.keep_up(self)
		Realms.remember(self)
	return {"level": level, "hp": more, "attributes": gains, "points": points, "spells": learned, "grown": [] if Ranks.on else Fate.grow(self), "news": ""}


## What a level brought, for the log.
static func gains_text(up: Dictionary) -> String:
	var parts := ["level %d" % up.level, "+%d hit points" % up.hp]
	for k: String in up.attributes:
		parts.append("%s +%d" % [Rules.ATTRIBUTE_NAMES[k], up.attributes[k]])
	for k: String in up.spells:
		parts.append("learned %s" % Rules.entry("spells", k).name)
	for k: String in up.grown:
		parts.append("the %s grows" % k)
	if up.news:
		parts.append(up.news)
	return ", ".join(parts)


func _pick_spells(options: Array, n: int, rng: PyRandom) -> Array:
	var fighting := func(s: Dictionary) -> bool: return s.kind != "utility"
	var combat := options.filter(fighting)
	if not combat:
		combat = options.duplicate()
	var exploring: Array = Rules.table("exploring_spells")
	var helpful := options.filter(func(s: Dictionary) -> bool: return s.key in exploring)
	var known := _known()
	var fights := known.filter(fighting).size()
	var picks := []
	if helpful and fights > 3 * (known.size() - fights):
		picks.append(Records.smallest(helpful, func(s: Dictionary) -> Array: return [s.level, exploring.find(s.key)]).key)
	for _k in range(n - picks.size()):
		combat = combat.filter(func(s: Dictionary) -> bool: return s.key not in picks)
		if not combat:
			break
		var levels := combat.map(func(s: Dictionary) -> int: return s.level)
		var strong := rng.random() < 0.5                    # half of the time the best there is, otherwise what was left behind
		picks.append(rng.choice(combat.filter(func(s: Dictionary) -> bool: return s.level == levels.max() if strong else s.level <= levels.min() + 1)).key)
	return picks


# ---------------------------------------------------------------- gear ----
func can_use(it: Dictionary) -> bool:
	if it.classes != null and cls_key not in it.classes:
		return false
	match it.kind:
		"weapon":
			return it.skill in cls().learns and (not Ranks.on or Monk.holds(cls_key, it) or Treasure.is_bound(self, it))
		"shield":
			return cls_key in Rules.table("shield_users")
		"armor":
			return not ("flying" in abilities and it.armor in ["mail", "plate"]) and cls_key in Rules.table("armor_users")[it.armor if it.armor else "cloth"]
		"instrument":
			return "songs" in cls().abilities
		"ammo":
			return {"arrow": "bow", "bolt": "bow", "stone": "throwing" if Ranks.on else "sling", "shot": "firearms"}[it.ammo] in cls().learns and not (Ranks.on and it.ammo == "stone" and not SkillList.slings(self))
	return true


## Puts something on or takes it in hand. Returns why that is impossible, "" when it is done.
func equip(it: Dictionary, slot: String = "") -> String:
	if not it.slot:
		return "%s cannot be worn or wielded" % it.name
	if not can_use(it):
		return "%s cannot use %s" % [Rules.a(cls().name), it.name]
	if Unknown.hides(it):
		if Treasure.shape(Unknown.real(it)):
			return "nobody knows yet what it is, and it does not bind itself to a stranger"
		it = Unknown.reveal(self, it)                       # now it shows what it is
		if not can_use(it):
			return "it is %s, and %s cannot use it" % [it.name, Rules.a(cls().name)]
	if Ranks.on and Treasure.shape(it) and Treasure.unfit(self, it):
		return Treasure.unfit(self, it)
	if it.stackable and ammo.get(it.key, 0) <= 0:
		return "%s carries no %s" % [name, it.name]
	if slot == "":
		slot = "accessory2" if it.slot == "accessory" and equipment.accessory and not equipment.accessory2 else it.slot
	if slot == "offhand" and it.kind == "weapon" and it.hands != 1:
		return "only a one-handed weapon fits the off hand"
	if slot not in [it.slot, "offhand"] + (["accessory2"] if it.slot == "accessory" else []) or (slot == "offhand" and it.kind not in ["weapon", "shield"]):
		return "%s does not go there" % it.name
	for held: Variant in [equipment[slot]] + ([equipment.offhand] if slot == "weapon" and it.hands == 2 else []):
		if held and held.cursed:
			return "the %s is cursed and will not come off" % held.name
	if slot == "offhand" and equipment.weapon and equipment.weapon.hands == 2:
		return "%s needs both hands" % equipment.weapon.name
	_drop_one(it.key)
	unequip(slot)
	if slot == "weapon" and it.hands == 2:
		unequip("offhand")
	equipment[slot] = it
	if Ranks.on and Treasure.is_bound(self, it):
		Treasure.release(self)
	if Ranks.on and Treasure.shape(it):
		Treasure.bind(self, it)
	tally()
	return ""


func unequip(slot: String) -> String:
	var it: Variant = equipment[slot]
	if it:
		if it.cursed:
			return "the %s is cursed and will not come off" % it.name
		if not it.stackable:
			inventory.append(it)
		equipment[slot] = null
		tally()
	return ""


## Brings the most stamina up to date after strength or vitality have changed, by what is worn or by a return from death. The Python game
## notices only later, and the comparisons follow it.
func tally() -> void:
	if Ranks.on:
		_refresh()


func _drop_one(key: String) -> bool:
	for i in range(inventory.size()):
		if inventory[i].key == key:
			inventory.remove_at(i)
			return true
	return false


## Puts pieces into the pack. Whether they fit is for the caller to ask first, see ``Bags.room_for``.
func give(it: Dictionary, n: int = 1) -> void:
	if it.stackable:
		ammo[it.key] = ammo.get(it.key, 0) + n
		return
	for _k in range(n):
		inventory.append(it)


## Pieces carried and not worn; of stackables the whole stack, in hand or not.
func count(key: String) -> int:
	return ammo[key] if ammo.has(key) else inventory.filter(func(i: Dictionary) -> bool: return i.key == key).size()


## Takes up to ``n`` pieces out of the pack. Returns how many.
func take(key: String, n: int = 1) -> int:
	if ammo.has(key):
		n = mini(n, ammo[key])
		ammo[key] -= n
		if ammo[key] <= 0:
			ammo.erase(key)
			loaded = "" if loaded == key else loaded
			for slot: String in ["weapon", "offhand"]:
				if equipment[slot] and equipment[slot].key == key:
					equipment[slot] = null
		return n
	var out := 0
	while out < n and _drop_one(key):
		out += 1
	return out


## A night's sleep: stamina and spell points return, wounds partly close.
func rest() -> void:
	if not alive():
		return
	for c: String in conditions.keys():
		if c not in ["poisoned", "diseased", "paralyzed", "stoned", "insane"]:
			conditions.erase(c)
	stamina = max_stamina
	if not has("poisoned") and not has("diseased"):
		heal(maxi(1, max_hp / 4 + attributes.vit / 3))
	for r: String in sp:
		sp[r][0] = sp[r][1]


## Back from the dead. Each death costs vitality.
func revive(to: int = 1) -> void:
	conditions.erase("dead")
	hp = clampi(to, 1, max_hp)
	attributes.vit = maxi(1, attributes.vit - 1)
	tally()


## Every cursed thing the hero wears crumbles. Returns what is gone.
func remove_curse() -> Array:
	var gone := []
	for slot: String in equipment:
		if equipment[slot] and equipment[slot].cursed:
			gone.append(equipment[slot])
			equipment[slot] = null
	tally()
	return gone


# --------------------------------------------------------------- saving ----
const KEPT := ["name", "race", "cls_key", "sex", "level", "xp", "hp", "max_hp", "stamina", "conditions", "blood", "blood_stage", "techniques", "body_steps", "body_hp",
	"body_sp", "attributes", "skills", "tiers", "branches", "roots", "element", "path", "insights", "spells", "sp", "ammo", "loaded", "gold", "skill_points",
	"spell_picks", "bonus_points", "miss_chance", "highest_level", "past_classes"]


func _kept() -> Array:
	return KEPT


func to_dict() -> Dictionary:
	var out := {}
	for k: String in _kept():
		out[k] = get(k)
	if lore:
		out.lore = lore
	if fed:
		out.fed = fed
	if renown:
		out.renown = renown
	if bounds:
		out.bounds = bounds
	if settings:
		out.settings = settings
	if minor:
		out.minor = minor.duplicate(true)
	if second:
		out.second = second
	if place >= 0:
		out.place = place
	out.realm = realm
	if boons:
		out.boons = boons
	if advised:
		out.advised = advised
	if companions:
		out.companions = companions.map(func(c: Beast) -> Dictionary: return c.to_dict())
	if before:
		out.before = before
	if broken:
		out.broken = broken
		out.spent = spent
	out.equipment = {}
	for slot: String in equipment:
		if equipment[slot]:
			out.equipment[slot] = equipment[slot].key
	out.inventory = inventory.map(func(i: Dictionary) -> String: return i.key)
	return out


static func from_dict(d: Dictionary) -> Hero:
	var knows: Dictionary = d.get("lore", {})               # its numbers are no whole ones
	d = Rules.whole(d)
	var h: Hero = Familiar.new() if d.race == Familiar.FAMILIAR else Beast.new() if d.race == Beast.KIND else Hero.new()
	for k: String in h._kept():
		if d.has(k) or not h is Beast:
			h.set(k, d[k])
	h.lore = knows
	h.fed = d.get("fed", {})
	h.renown = d.get("renown", {})
	h.bounds = d.get("bounds", {})
	h.settings = d.get("settings", {})
	h.minor = d.get("minor", [])
	h.second = d.get("second", [])
	h.place = d.get("place", -1)
	h.realm = d.get("realm", Realms.at(h.highest_level))
	h.boons = d.get("boons", {})
	h.advised = d.get("advised", 0)
	h.before = d.get("before", {})
	h.broken = d.get("broken", 0)
	h.spent = d.get("spent", {})
	h.companions = d.get("companions", []).map(from_dict)
	for s: String in Rules.SLOTS:
		h.equipment[s] = Rules.item(d.equipment[s]) if d.equipment.has(s) else null
	for s: String in Treasure.SIDES:
		if d.equipment.has(s):
			h.equipment[s] = Rules.item(d.equipment[s])
	h.inventory = d.inventory.map(Rules.item)
	Monk.settle(h)
	h._refresh()
	return h
