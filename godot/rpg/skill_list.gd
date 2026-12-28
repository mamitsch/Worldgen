class_name SkillList
extends RefCounted
## The skills of the Godot game: 39, every one of them with a use. The Python game has 42; its tables are rewritten here when they are read.
##
## The keys of the old skills stay, only names and texts change, so all of this is easy to turn back. Axes and maces have become one skill, slings
## and thrown weapons another. Guns are out of the game for now: with GUNS = true they return with their skill.

const GUNS := false
const MERGED := {"axe": "mace_flail", "sling": "throwing"}
const CUT := ["swimming", "climbing"]
const NEW := {                          # key: [name, use]
	"mace_flail": ["Heavy Weapons", "axes, maces, hammers and flails"], "wand_dagger": ["Daggers", "daggers and other short blades"],
	"pole_staff": ["Spear & Staff", "staves, spears and halberds, which reach from the middle row"], "hands_feet": ["Fist & Palm", "unarmed fighting"],
	"bow": ["Archery", "bows and crossbows"], "throwing": ["Hidden Weapons", "thrown blades, darts, slings and flasks"],
	"reflexion": ["Evasion", "harder to hit"], "mind_control": ["Steady Heart", "resists what goes for the mind"],
	"scouting": ["Spirit Sense", "feels traps and secret doors, and guards the camp"],
	"legerdemain": ["Legerdemain", "opens chests and locks, and disarms the traps on chests"], "skulduggery": ["Skulduggery", "clears the traps in the floor of a dungeon"],
	"mapping": ["Mapping", "the map of a dungeon notes what was found"], "artifacts": ["Artifacts", "tells what found magic things are"],
	"diplomacy": ["Diplomacy", "for whoever speaks: better prices, good deeds count more and bad ones less"],
	"scribe": ["Talismans & Formations", "handles talismans of higher ranks, draws them and lays formations"], "herbalism": ["Herbalism", "finds plants that hide, gathers them and makes simple remedies"], "mining": ["Mining", "tells ores apart, and digs ore, gems and crystals"], "oratory": ["Incantation", "spells fail less often"],
	"mental_magic": ["Soul Magic", "soul spells: sleep, charm, blessing and knowledge"], "divine_magic": ["Heavenly Magic", "holy spells: healing, banishing, death and resurrection"]}
## What the higher tiers of the knowing skills bring, to be read on the page of skills.
const HIGHER := [
	["Mapping", "The map notes chests, wells, traps and ore. From Master on it outlines the next rooms, from Grandmaster on it shows the stairs."],
	["Spirit Sense", "Feels traps and secret doors, and keeps the camp out of sight. From Master on it feels creatures behind walls, from Grandmaster on nobody is taken asleep."],
	["Artifacts", "Tells how strong a found magic thing is and whether it is cursed. From Master on it tells what the thing is, from Grandmaster on it knows treasures of fate."],
	["Talismans & Formations", "The first rank of talismans works for everybody, higher ones from 15, 40 and 65 on, or for who knows that kind of magic. From 15 on a formation raises a barrier in a fight; from 40 on one guards the camp."],
	["Cultivation Knowledge", "Tells which medicine is best for a breakthrough. Without it the effect of the medicine at hand is still shown."],
	["Herbalism", "Notices more plants, from farther away. From %d on it makes simple remedies from them, on the page of the pack: a healing paste, a tonic against poison and one that gives back spell points." % LEAST],
	["Mining", "Tells what lies in the ground, digs deeper and brings up more. What nobody in the party knows is only reddish earth or dark rock: it can be dug up, but half is lost."],
	["Fishing", "Makes the range wider in which a pull at the line succeeds, and lets fish bite more often. Fish somebody has caught before are easier to land."],
	["Mythology", "Tells more about a creature, and so do hides, trophies and critical hits. See Creatures above."]]
const WAITING := []          # nobody spends points on these by itself
const FIGHTERS_ONLY := ["power_strike", "eagle_eye"]
const MAGES := ["mage", "priest", "alchemist", "psionic", "bishop"]
const AHEAD := {"valkyrie": "pole_staff", "lord": "shield", "ranger": "bow", "samurai": "sword", "monk": "hands_feet", "ninja": "ninjutsu", "thief": "legerdemain",
	"bard": "music", "mage": "scribe", "alchemist": "brewing", "psionic": "mental_magic", "priest": "divine_magic", "bishop": "oratory"}      # warriors: their best weapon
const QUICK := {"artifacts": ["mage", "alchemist", "thief"], "cultivation": ["alchemist", "priest", "bishop", "psionic"]}      # who learns these at full speed
const SLOW := 0.5
const LEAST := 5                        # of a skill, to have any use of it
const GROWS := ["mapping", "scribe", "diplomacy"]              # by use, other than in the Python game
const CHESTS := ["inspect chest", "disarm chest", "pick lock", "pick door"]

static var _held := {}                  # old skill -> the classes that may hold its weapons


static func _cut(key: String) -> bool:
	return key in CUT or MERGED.has(key) or (key == "firearms" and not GUNS)


static func _mapped(keys: Array) -> Array:
	var out := []
	for k: String in keys:
		var to: String = MERGED.get(k, k)
		if not _cut(to) and to not in out:
			out.append(to)
	return out


static func rewrite(t: Dictionary) -> void:
	for c: Dictionary in t.classes:
		for k: String in c.learns:
			_held.get_or_add(k, []).append(c.key)
	t.skills = t.skills.filter(func(s: Dictionary) -> bool: return not _cut(s.key))
	for s: Dictionary in t.skills:
		if NEW.has(s.key):
			s.name = NEW[s.key][0]
			s.use = NEW[s.key][1]
		if s.key in GROWS:
			s.by_use = true
		if s.key in WAITING:
			s.by_study = false
	var at: int = t.skills.find_custom(func(s: Dictionary) -> bool: return s.key == "artifacts")
	t.skills.insert(at + 1, {"key": Realms.SKILL, "name": "Cultivation Knowledge", "category": "academic", "attribute": "int", "by_use": true, "by_study": true,
		"use": "tells which medicine is best for a breakthrough"})
	at = t.skills.find_custom(func(s: Dictionary) -> bool: return s.key == "herbalism")
	t.skills.insert(at + 1, {"key": Fishing.SKILL, "name": "Fishing", "category": "craft", "attribute": "dex", "by_use": true, "by_study": true, "use": "catches fish with rod and bait, for food, for sale and for their Qi"})
	for c: Dictionary in t.classes:
		for part: String in ["skills", "primary", "learns"]:
			c[part] = _mapped(c[part])
		c.learns.insert(c.learns.find("herbalism") + 1, Fishing.SKILL)
		c.learns.insert(c.learns.find("artifacts") + 1, Realms.SKILL)
		if c.key in MAGES:
			c.learns = c.learns.filter(func(k: String) -> bool: return k not in FIGHTERS_ONLY)
		if c.key == "thief":
			c.primary.append("legerdemain")                  # chests and locks are its own
		if c.key == Monk.KEY:
			for part: String in ["skills", "learns"]:
				c[part].erase(Monk.DROPPED)
		if c.key == "ninja":                                 # they carry no shields
			c.skills.erase("shield")
			c.learns.erase("shield")
	for h: Dictionary in t.higher:
		if h.key == "living_metal" and not GUNS:
			h.text = "wands never crumble"
	for p: Dictionary in t.paths:
		p.skills = _mapped(p.skills)
		if p.key == "wind":
			p.skills.erase("throwing")
		elif p.key == "blade" and "mace_flail" not in p.skills:
			p.skills.append("mace_flail")
		elif p.key == "heaven":
			p.skills.append(Realms.SKILL)
	for k: String in MERGED.keys() + CUT + ["firearms"]:
		if _cut(k):
			t.legends.erase(k)
			t.masters.erase(k)
	t.legends.legerdemain = t.legends.skulduggery
	t.legends.scribe = ["barriers hold half as much again", "talismans work two power levels higher"]
	t.masters[Realms.SKILL] = ["knowledge", "healing"]
	t.masters[Fishing.SKILL] = ["sea", "harvest"]


## May this class hold the weapon? Not every weapon of a skill is for everybody who trains it.
static func rewrite_items(items: Dictionary) -> void:
	Rules.table("skills")                                   # reads who holds what
	for it: Dictionary in items.values():
		if it.skill and MERGED.has(it.skill) or it.skill in MERGED.values():
			var may: Array = _held[it.skill]
			it.classes = may if it.classes == null else it.classes.filter(func(c: String) -> bool: return c in may)
			it.skill = MERGED.get(it.skill, it.skill)


static func gone(it: Dictionary) -> bool:
	return not GUNS and (it.skill == "firearms" or it.ammo == "shot")


static func slings(h: Hero) -> bool:
	Rules.table("skills")
	return h.cls_key in _held.sling and h.cls_key != Monk.KEY


## The one skill in which a hero may be a realm ahead by profession.
static func ahead(h: Hero) -> String:
	if h.cls_key != "fighter":
		return AHEAD[h.cls_key]
	var mine: Array = h.cls().learns.filter(func(k: String) -> bool: return Rules.entry("skills", k).category == "weaponry" and k != "shield")
	return Records.largest(mine, func(k: String) -> int: return h.skill(k))


## What a skill can do beyond its number, by its tier: 0 without it, 1 at Body Tempering, 2 at Foundation, 3 at Golden Core, 4 at Nascent Soul.
static func step(h: Hero, key: String) -> int:
	return 0 if h.skill(key) < LEAST else [1, 1, 2, 3, 4, 4][h.skill_tier(key)]


static func best(party: Party, key: String) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.alive() and not h is Beast)
	return Records.largest(able, func(h: Hero) -> int: return h.skill(key) + 100 * step(h, key)) if able else null


static func party_step(party: Party, key: String) -> int:
	var h := best(party, key)
	return step(h, key) if h else 0


static func pace(h: Hero, key: String) -> float:
	return SLOW if QUICK.has(key) and h.cls_key not in QUICK[key] else 1.0


## Skills for a task in a dungeon.
static func task(name: String, of: Array) -> Array:
	return (["legerdemain", "scouting"] if name == "inspect chest" else ["legerdemain"]) if name in CHESTS else of
