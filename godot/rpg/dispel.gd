class_name Dispel
extends RefCounted
## Lasting magic of the foes, and how a hero takes it apart. Only in the Godot game.
##
## From the middle realms on some foes raise a barrier, with a talisman at once or with a formation that closes when the round is over, and some fill
## the air with a cloud that stays. A hero who knows talismans and formations, or that kind of magic, or who has power over the undead, can spend its
## turn to dispel one of these. A formation that is dispelled while it is still being laid never closes.

const FROM := 12                        # Golden Core: below it nobody commands such magic
const WARDS := {"lesser_devil": "talisman", "fallen_knight": "talisman", "vampire_lord": "talisman", "outlaw_marshal": "talisman", "bandit_lord": "talisman",
	"crypt_wraith": "formation", "death_lord": "formation", "greater_demon": "formation", "draconian_overlord": "formation", "goblin_warlord": "formation",
	"ancient_lich": "formation", "demon_prince": "formation"}
const CLOUDS := {"gas_dragon": "poison_gas", "dragon_zombie": "poison_gas", "poison_giant": "toxic_vapors", "lava_lord": "firestorm", "pit_fiend": "firestorm",
	"demon_prince": "firestorm", "frost_wraith": "draining_cloud", "maelific": "draining_cloud", "ancient_lich": "draining_cloud"}
const HOLDS := {"talisman": 0.8, "formation": 1.2}
const WARD := 0.5                       # chance in each turn that a foe who can raise a barrier does it, once in a fight
const CLOUD := 0.35
const PRIEST := "divine_magic"


## A creature learns what its kind can do.
static func give(t: Dictionary) -> Dictionary:
	if t.level >= FROM:
		if WARDS.has(t.key):
			t.ward = WARDS[t.key]
		if CLOUDS.has(t.key):
			t.cloud = CLOUDS[t.key]
			t.spells = t.spells + [t.cloud]
	return t


static func strength(level: int, how: String) -> int:
	return Rules.rounded((8 + 3 * level) * HOLDS[how])


## What of the foes' lasting magic is there: {kind, name, level, family, of}.
static func effects(e: Encounter) -> Array:
	var out := []
	if e.shield:
		out.append({"kind": "barrier", "name": "the barrier around the foes", "level": e.shield.level, "family": Talismans.FAMILY_OF_BARRIER, "of": e.shield})
	if e.weaving:
		out.append({"kind": "formation", "name": "the formation of %s" % e.weaving.by.name, "level": e.weaving.by.level, "family": Talismans.FAMILY_OF_BARRIER, "of": e.weaving})
	for c: Dictionary in e.heroes.clouds:
		if c.caster is Monster:
			var over := e.heroes.groups.find_custom(func(g: Array) -> bool: return is_same(g, c.group))
			out.append({"kind": "cloud", "name": "the %s%s" % [c.spell.name, " over the %s" % Ranks.NAMES[over] if over >= 0 else ""], "level": c.caster.level + c.power, "family": c.spell.family, "of": c})
	return out


static func able(h: Hero, effect: Dictionary) -> bool:
	return "dispel" in h.abilities or h.skill(Talismans.SKILL) >= Talismans.BARRIER_SKILL or Talismans.at_home(h, effect.family)


## Percent: the hero's skill and level against whoever made it.
static func chance(h: Hero, effect: Dictionary) -> int:
	var skill := maxi(h.skill(Talismans.SKILL), h.skill(effect.family))
	if "dispel" in h.abilities:
		skill = maxi(skill, h.skill(PRIEST))
	return clampi(40 + skill / 2 + 4 * (h.level - int(effect.level)), 5, 95)


## [effect, percent] of all that a hero could dispel now.
static func open(e: Encounter, h: Hero) -> Array:
	return effects(e).filter(func(x: Dictionary) -> bool: return able(h, x)).map(func(x: Dictionary) -> Array: return [x, chance(h, x)]) if e.ranks and h is Hero else []


static func undo(e: Encounter, effect: Dictionary) -> void:
	match effect.kind:
		"barrier": e.shield = {}
		"formation": e.weaving = {}
		"cloud":
			for k in range(e.heroes.clouds.size() - 1, -1, -1):
				if is_same(e.heroes.clouds[k], effect.of):
					e.heroes.clouds.remove_at(k)
