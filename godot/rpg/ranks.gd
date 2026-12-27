class_name Ranks
extends RefCounted
## The six places of the party: three ranks of two, as in Wizardry. Only in the Godot game; the Python game has two rows of three.
##
## From the front, places 1 and 2, everything reaches. From the middle, 3 and 4, long weapons such as spears and spells of medium range still do. From the
## back, 5 and 6, only what is thrown or shot, and spells of long range. Foes on foot reach the front only; what flies and what is huge reaches the middle.
## Places may stay empty, and nobody moves by itself: one hero is enough to hold a rank. When nobody stands in front any more, the foes come to the
## next rank that is held; its weapons reach no further for that.
##
## The range of a spell follows from what it is: a palm has to be laid on the foe, powder, silk, flasks and seals fly as far as an arm throws them, sparks,
## arrows, storms and thoughts go anywhere. And some things need room: a bow is hard to draw with a foe at arm's length, and what bursts singes whoever
## stands right before it.

const WIDE := 2
const NAMES := ["front", "middle", "back"]
const CLOSE_SHOT := 20                  # points off the chance to hit with a bow, a sling or a gun at arm's length
const BACKLASH := 4                     # one part in so many of a burst comes back at whoever casts it at arm's length
const PALM := 1.5                       # what a palm does more than it would from afar, for the risk
const AIMED := ["one", "group", "groupN", "cloud"]

## Spell -> why it does not go anywhere. Hostile spells that are not named here are of long range.
const TOUCH := {"chilling_touch": "the palm has to be laid on the foe", "lifesteal": "the caster drinks from the wound itself"}
const MEDIUM := {"poison": "a powder, blown from the hand", "acid_splash": "a splash from an open flask", "itching_skin": "a powder, strewn over the foes",
	"web": "silk that is cast like a net", "stink_bomb": "a flask, thrown by hand", "fire_bomb": "a flask, thrown by hand", "acid_bomb": "a flask, thrown by hand",
	"shrill_sound": "a cry that fades with every step", "blinding_flash": "a flash that has to be right before their eyes", "charm": "the foe has to see the caster's eyes",
	"make_wounds": "a word that has to be heard", "deadly_poison": "a needle, flicked from the fingers", "hold_monsters": "a paper seal, thrown by hand",
	"anti_magic": "a paper seal, thrown by hand", "zap_undead": "a paper seal, thrown by hand", "armormelt": "a liquid, sprayed over the foes"}
## Spells that burst or spread, so that they need room.
const BURSTS := ["fireball", "fire_bomb", "firestorm", "nuclear_blast", "iceball", "lightning", "whirlwind", "stink_bomb", "acid_bomb", "poison_gas", "toxic_vapors", "noxious_fumes", "death_cloud", "deadly_air"]

static var on := true                   # false for comparisons with the Python game


## How far a spell goes, on the scale of the weapons.
static func reach(s: Dictionary) -> int:
	return Rules.SHORT if TOUCH.has(s.key) else Rules.EXTENDED if MEDIUM.has(s.key) else Rules.LONG


## "Medium range, from places 1 to 4: a flask, thrown by hand." or "" for spells that are not aimed at foes.
static func about(s: Dictionary) -> String:
	if not on or not Magic.hostile(s):
		return ""
	var out := "Long range, from any place"
	if TOUCH.has(s.key):
		out = "Touch, from places 1 and 2: " + TOUCH[s.key]
	elif MEDIUM.has(s.key):
		out = "Medium range, from places 1 to 4: " + MEDIUM[s.key]
	return out + (". It bursts: singes the caster at arm's length" if s.key in BURSTS else "")


static func word(s: Dictionary) -> String:
	return "touch" if TOUCH.has(s.key) else "medium" if MEDIUM.has(s.key) else "long"


## The rank of a place, counted from 0.
static func of(place: int) -> int:
	return mini(place / WIDE, NAMES.size() - 1)


## The rank somebody fights best from, by weapon and trade.
static func best(h: Hero) -> int:
	if h is Beast:
		return 1
	var w: Variant = h.equipment.weapon
	if w == null:
		return 0 if "unarmed" in h.abilities or h.cls().fighting >= 0.65 else 2
	return 0 if w.reach == Rules.SHORT else 1 if w.reach == Rules.EXTENDED else 2


## A good order: short weapons in front, the toughest first, then long ones, then those who shoot, and behind them those who only cast from afar.
## The front is always held; in a small party other places stay empty.
static func arrange(party: Party) -> void:
	var sorted_ := Records.ordered(party.members, func(h: Hero) -> Array:
		var near: int = h.spells.keys().filter(func(k: String) -> bool: return TOUCH.has(k) or MEDIUM.has(k)).size()
		return [best(h), -mini(near, 1) if best(h) == 2 else 0, -h.max_hp])
	party.members.assign(sorted_)
	var left := sorted_.size()
	var at := 0
	for h: Hero in sorted_:
		var wish := best(h) * WIDE if at else 0
		if h.spells.keys().any(func(k: String) -> bool: return MEDIUM.has(k)):
			wish = mini(wish, WIDE)                          # flasks and seals do not fly from the back
		at = clampi(maxi(at, wish), at, Party.SIZE - left)   # room for all who follow
		h.place = at
		at += 1
		left -= 1
