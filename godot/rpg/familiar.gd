class_name Familiar
extends Beast
## A being from another plane that a mage has called and bound. Only in the Godot game, see ``Companion``.
##
## It is no creature of this world: it has no blood, no arts and no teeth. Each kind comes from the plane of one spell family, and its bond can only
## be raised by a mage who is good enough in that family.

const FAMILIAR := "familiar"
const KINDS := {
	"salamander": ["Salamander", "the Plane of Fire", "fire_magic", "a lizard of living flame that feeds on anger", "fire"],
	"undine": ["Undine", "the Plane of Water", "water_magic", "a small figure of clear water, cool and patient", "water"],
	"sylph": ["Sylph", "the Plane of Air", "air_magic", "hardly more than a breeze with a face, and it never stops talking", "wind"],
	"earth_sprite": ["Earth Sprite", "the Plane of Earth", "earth_magic", "a pebble with eyes, older than the mountains", "earth"],
	"dream_cat": ["Dream Cat", "the Plane of Dreams", "mental_magic", "a cat that is only there when nobody looks straight at it", "shadow"],
	"star_spark": ["Star Spark", "the Celestial Plane", "divine_magic", "a spark of heaven that hums when it is content", "light"]}
const SKILL := [15, 20, 30, 45, 60, 80, 95]      # in its family, to call it and for each further level of the bond
const PRICE := 5                        # pieces of essence of the first grade to call one


static func summon(kind: String, mage: Hero, seed_: int) -> Familiar:
	var rng := Lattice.rng(["familiar", kind, mage.name, seed_])
	var f := Familiar.new()
	f.name = Names.make(rng, 1, 2)
	f.race = FAMILIAR
	f.cls_key = FAMILIAR
	f.sex = "female"
	f.blood = kind
	f.attributes = Rules.starting_attributes("human")
	for r: String in Rules.REALMS:
		f.sp[r] = [0, 0]
	for s: String in Rules.SLOTS:
		f.equipment[s] = null
	f._grow()
	f.hp = f.max_hp
	return f


## The kinds this mage could call now: [kind, "" or what is missing].
static func callable(h: Hero) -> Array:
	var out := []
	for k: String in KINDS:
		var of: String = KINDS[k][2]
		if h.may_learn(of):
			out.append([k, "" if h.skill(of) >= SKILL[0] else "needs %s %d" % [Rules.entry("skills", of).name, SKILL[0]]])
	return out


## Familiars come to those who live by magic, not to fighters who know a spell or two.
static func is_mage(h: Hero) -> bool:
	return not h is Beast and h.cls().spell_start == 1 and not h.cls().spellbooks.is_empty()


func family() -> String:
	return KINDS[blood][2]


func nature() -> Dictionary:
	return {"name": KINDS[blood][0], "text": KINDS[blood][3] + ", from " + KINDS[blood][1], "element": KINDS[blood][4], "spells": [], "flying": false, "gentle": true, "attacks": []}


func words() -> String:
	return "%s, %s from %s" % [name, Words.a(KINDS[blood][0]), KINDS[blood][1]]


func people_name() -> String:
	return KINDS[blood][0]


func look() -> String:
	return "familiar:" + blood


func body_mod(key: String) -> int:
	return 5 * soul if key == "resist_all" else 0


func _grow() -> void:
	var was := max_hp
	max_hp = 8 + 5 * level + 4 * (soul - 1) * (2 + level / 8)
	hp = clampi(hp + max_hp - was, 1, max_hp)


func rise_to(to: int, _rng: PyRandom = null) -> void:
	level = maxi(level, to)
	highest_level = level
	_grow()


func _refresh() -> void:
	pass


func _settle_body() -> void:
	_grow()


func art_choices() -> Array:
	return []
