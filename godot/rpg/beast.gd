class_name Beast
extends Hero
## A spirit beast: a companion that takes the place of a hero, without hands, pack or purse. See ``worldgen/rpg/beasts.py``.
##
## It carries one of the twelve bloodlines and grows by itself. The player raises it in two ways: arts, a point at birth and one every
## fourth level, and essence of a higher grade that refines its core.
## Wild ones can be won over in a fight, see ``chance``.

const KIND := "spirit_beast"
const TAME_BELOW := 0.5              # share of its hit points down to which a beast must be worn
const KINDRED := 20                  # percent more for whoever carries the same blood
const DIRE := 20                     # percent less with dire animals

var arts := {}                       # art -> depth 1 to 3
var core := 0                        # grade of the essence it last fed on
var master := ""
const BOND := ["task", "soul", "rests", "healing", "taken"]
var task := ""                       # what it does for its hero, see ``Companion``, and all that follows
var soul := 1                        # level of the bond, 1 to 7
var rests := 0                       # minutes it still lies in the soul after a defeat
var healing := false                 # it needs medicine before it can return
var taken := 0                       # experience it has fed on since the last level of the bond
var mended := 0.0
var left := 0                        # how often it can still help this round


## ``owner``: the name of its master.
static func make(kind: String, owner: String, seed_: int, to: int = 1) -> Beast:
	var rng := Lattice.rng(["spirit beast", kind, owner, seed_])
	var b := Beast.new()
	b.name = Names.make(rng, 1, 2)
	b._be(kind, rng.choice(["female", "male"]))
	b.master = owner
	b.attributes.kar = rng.randint(3, 15)
	for i in range(8):
		var a: String = (["vit", "spd"] + b._line().up)[i % 4]
		b.attributes[a] = mini(Rules.rule("attribute_cap"), b.attributes[a] + 1)
	b.max_hp = b._hp_gain(rng, true) + Rules.rule("starting_hp_bonus")
	b.hp = b.max_hp
	b._lower_miss_chance(rng)
	b._wake_spells()
	b._refresh()
	b._settle_body()
	b.stamina = b.max_stamina
	b.rise_to(to, rng)
	return b


## What a wild creature becomes when it is tamed, an entry of the table of beasts; {} for all that never follow anyone.
static func tame_kind(foe: Actor) -> Dictionary:
	if not foe is Monster or foe.summoned or foe.deathless():
		return {}
	var key: String = foe.template.key
	if foe.template.has("art"):                             # a dire animal is of the blood of its kin
		key = Dungeon.species(key).looks
	for k: Dictionary in Rules.table("beasts"):
		if key in k.species:
			return k
	return {}


## Percent chance that a wild beast gives in to a hero; 0 while it is too strong or if it is no such beast. Wounds, experience and
## personality count, karma a little, what the hero knows of such creatures some, and kindred blood a lot. The great beasts and dire ones are shy.
static func chance(tamer: Hero, foe: Actor) -> int:
	if tamer is Beast or not foe.in_fight() or foe.hp > foe.max_hp * TAME_BELOW:
		return 0
	var kind := tame_kind(foe)
	if kind.is_empty():
		return 0
	var v: float = 20 + 50 * (1 - foe.hp / float(foe.max_hp)) + 4 * (tamer.level - foe.level) + 2 * (tamer.attr("per") - 10) + (tamer.attr("kar") - 10)
	return Rules.rounded(clampf(v + Knowing.to_tame(tamer, foe.template.key, foe.template.kinds) + (KINDRED if tamer.blood == kind.key else 0) - kind.shy - (DIRE if foe.template.has("art") else 0), 5, 90))


## "Bramble, a young Spirit Wolf of level 3".
func words() -> String:
	return "%s, %s of level %d" % [name, Words.a("%s %s" % [age(), nature().name]), level]


func _be(kind: String, sex_: String) -> void:
	race = KIND
	cls_key = KIND
	sex = sex_
	blood = kind
	blood_stage = 1
	attributes = Rules.starting_attributes("human")
	attributes.kar = 10
	for a: String in _line().up:
		attributes[a] += 3
	for a: String in _line().down:
		attributes[a] -= 3
	roots = [nature().element] + _line().opposed
	for r: String in Rules.REALMS:
		sp[r] = [0, 0]
	for s: String in Rules.SLOTS:
		equipment[s] = null
	_refresh()


func _line() -> Dictionary:
	return Rules.entry("bloods", blood)


## What kind of beast it is, an entry of the table of beasts.
func nature() -> Dictionary:
	return Rules.entry("beasts", blood)


func cls() -> Dictionary:
	return nature()["class"]


func people() -> Dictionary:
	return {"key": KIND, "name": nature().name, "blood": "", "half": false, "lesson": 0}


func age() -> String:
	return Rules.table("ages")[blood_stage - 1]


func people_name() -> String:
	return "%s %s" % [age().capitalize(), nature().name]


func look() -> String:
	return "beast:%s/%d/%s" % [blood, blood_stage - 1, sex]


func _refresh() -> void:
	super()
	kinds = ["animal"]
	if nature().flying:
		kinds.append("flying")
		if "flying" not in abilities:
			abilities.append("flying")


# ------------------------------------------------------- arts and core ----
func art_points() -> int:
	return maxi(0, 1 + highest_level / Rules.table("art_levels") - arts.values().reduce(func(a: int, b: int) -> int: return a + b, 0))


func art_choices() -> Array:
	return Rules.table("arts").filter(func(a: Dictionary) -> bool: return (nature().spells and not Ranks.on) or not a.casts)


## Why the next depth of an art cannot be learned now, "" when it can.
func art_obstacle(key: String) -> String:
	var deep: int = arts.get(key, 0)
	if not art_choices().any(func(a: Dictionary) -> bool: return a.key == key):
		return "only for beasts with spells"
	var ages: Array = Rules.table("ages")
	if deep >= ages.size():
		return "fully learned"
	if deep >= blood_stage:
		return "needs a beast that is %s, level %d" % [ages[deep], Rules.table("steps")[deep][0]]
	if not art_points():
		var every: int = Rules.table("art_levels")
		return "needs a point, the next comes at level %d" % ((highest_level / every + 1) * every)
	return ""


func open_arts() -> Array:
	return art_choices().filter(func(a: Dictionary) -> bool: return art_obstacle(a.key) == "")


func art_words(key: String, deep: int) -> String:
	var a := Rules.entry("arts", key)
	return a.text.replace("{}", a.words[deep - 1]).replace("{wound}", wound())


func learn_art(key: String) -> bool:
	if art_obstacle(key):
		return false
	arts[key] = arts.get(key, 0) + 1
	_refresh()
	_settle_body()
	return true


## Spends all points as suits its kind.
func follow_instinct() -> void:
	var order := ["fierce_blood", "deep_spring", "great_heart", "clear_mind", "iron_hide", "wind_step", "elemental_touch"] if nature().gentle else [
		"fierce_blood", "iron_hide", "great_heart", "elemental_touch", "wind_step", "clear_mind"]
	while open_arts():
		learn_art(Records.smallest(open_arts(), func(a: Dictionary) -> int: return order.find(a.key)).key)


## The highest grade of essence it can take in at its level.
func appetite() -> int:
	return Rules.table("grades").filter(func(g: Dictionary) -> bool: return g.level <= highest_level + Rules.table("grade_reach")).size()


## The best grade it could feed on now from the packs of the party, 0 for none.
func meal(pack: Array) -> int:
	for n in range(appetite(), core, -1):
		var have := 0
		for m: Hero in pack:
			have += m.count(Rules.table("grades")[n - 1].essence)
		if have >= Rules.table("core_pieces"):
			return n
	return 0


func core_words(grade: int) -> String:
	var c: Dictionary = Rules.table("core")
	return "strikes, spells and healing +%d %%, hit points +%d %%, armor class %d" % [c.might * grade, c.hp * grade, -c.ac * grade]


func hunger() -> String:
	var grades: Array = Rules.table("grades")
	if core >= grades.size():
		return "The core is perfect"
	if core >= appetite():
		return "Its core can take in more at level %d" % (grades[core].level - Rules.table("grade_reach"))
	return "Hungry for %d %s" % [Rules.table("core_pieces"), Rules.item(grades[appetite() - 1].essence).name]


func feed(pack: Array) -> bool:
	var grade := meal(pack)
	if not grade:
		return false
	var left: int = Rules.table("core_pieces")
	for m: Hero in pack:
		left -= m.take(Rules.table("grades")[grade - 1].essence, left) if left else 0
	core = grade
	_refresh()
	_settle_body()
	return true


func _art_mod(key: String) -> int:
	var v: int = Rules.table("core").get(key, 0) * core
	for a: String in arts:
		v += Rules.entry("arts", a).mods[arts[a] - 1].get(key, 0)
	return v


func body_mod(key: String) -> int:
	return mini(100, super(key) + _art_mod(key))


func wound() -> String:
	return Rules.entry("elements", nature().element).wound


func dao_strike() -> Array:
	var chance := _art_mod("touch")
	return [wound(), chance] if chance else [null, 0]


func spell_mods(spell: Dictionary) -> Dictionary:
	var more := 1 + _art_mod("might") / 100.0
	var mods := Rules.merged(super(spell), {"damage": more, "heal": more})
	return Rules.merged(mods, {"leaves": dao_strike()}) if dao_strike()[1] else mods


# ------------------------------------------------- no choices, no hands ----
func body_options() -> Array:
	return []


func element_options() -> Array:
	return []


func learnable_spells() -> Array:
	return []


func mixes(_spell: Dictionary) -> bool:
	return true                      # its spells are in its blood: they need no words and never fail


func auto_train(_rng: PyRandom, _trainer: bool = false) -> void:
	pass


func can_use(_it: Dictionary) -> bool:
	return false


func equip(_it: Dictionary, _slot: String = "") -> String:
	return "%s is a beast and cannot use that" % name


# --------------------------------------------------------------- fight ----
static func _at(curve: String, of_level: int) -> float:
	var c: Array = Rules.table("curves")[curve]
	for i in range(c.size() - 1):
		if of_level <= c[i + 1][0]:
			return c[i][1] + (c[i + 1][1] - c[i][1]) * (of_level - c[i][0]) / float(c[i + 1][0] - c[i][0])
	return c[-1][1]


func base_armor_class() -> int:
	return super() - Rules.rounded(_at("hide", level))


## Teeth and claws. A beast leaps, so it reaches the first two groups of foes from either row.
func attack_profiles() -> Array:
	var blows: int = Rules.table("blows").filter(func(lv: int) -> bool: return level >= lv).size()
	var each := _at("might", level) * (float(Rules.table("gentle")) if nature().gentle else 1.0) * (1 + _art_mod("might") / 100.0) / blows
	var rolled := maxi(1, Rules.rounded(each * 0.7 / 3.5))
	var more := damage_bonus() + gift("claws")
	var d := [rolled, 6, maxi(0, Rules.rounded(each - rolled * 3.5)) + more] if each >= 5 else [1, maxi(2, Rules.rounded(2 * each - 1)), more]
	var mode: String = nature().attacks[0]
	return [{"name": mode.capitalize(), "dice": d, "mode": mode, "skill": "", "to_hit": Rules.rounded(_at("aim", level)), "reach": Rules.EXTENDED, "attacks": 1, "swings": blows,
		"crit": 0, "condition": null, "chance": 0, "realm": null, "stamina": 1, "offhand": false, "uses": ""}]


func weapon_modes() -> Array:
	return nature().attacks


# -------------------------------------------------------------- levels ----
## A beast grows at once: there is nothing to ask the player.
func gain_xp(amount: int, _auto: bool = true, rng: PyRandom = null) -> Array:
	return super(amount, true, rng)


func level_up(rng: PyRandom, _auto: bool = true, _trainer: bool = false) -> Dictionary:
	var up := super(rng)
	skill_points = 0
	spell_picks = 0
	up.points = 0
	var stage: int = Rules.table("steps").filter(func(s: Array) -> bool: return level >= s[0]).size()
	if stage > blood_stage:
		blood_stage = stage
		up.news = "%s now: %s" % [age(), _line().texts[stage - 1]]
	up.spells = _wake_spells()
	_refresh()
	_settle_body()
	stamina = max_stamina
	return up


func _wake_spells() -> Array:
	var new: Array = nature().spells.filter(func(s: Array) -> bool: return s[1] <= level and not spells.has(s[0])).map(func(s: Array) -> String: return s[0])
	for s: String in new:
		_take_in(s)
	return new


func _kept() -> Array:
	return KEPT + ["arts", "core", "master"] + (BOND if Ranks.on else [])
