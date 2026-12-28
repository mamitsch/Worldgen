class_name Unknown
extends RefCounted
## Found magic things that nobody has identified yet. Only in the Godot game.
##
## Such a thing shows its kind and its plain values, and that something is hidden in it. What it is can be learnt from a hero with the skill Artifacts,
## in a shop that deals in such things, in a temple, by the spell Identify, or by putting it on, with the risk of a curse. Things from a shop, rewards
## and whatever the party made are always known. The key is "veiled_" and the key of the real thing.

const VEIL := "veiled_"
const SHOP := 15                        # gold for each level of the thing
const TEMPLE := 25                      # they know everything, and it costs more
const LESSON := 3.0                     # points of Artifacts for looking at something new

static var _made := {}


static func hides(it: Dictionary) -> bool:
	return it.key.begins_with(VEIL)


static func real(it: Dictionary) -> Dictionary:
	return Rules.item(it.key.trim_prefix(VEIL))


## Does a find of this kind keep its secret?
static func secret(it: Dictionary) -> bool:
	return not it.stackable and not hides(it) and (Treasure.shape(it) > 0 or (it.get("magical", false) and it.kind in ["weapon", "armor", "shield", "accessory"]))


static func veil(it: Dictionary) -> Dictionary:
	return Rules.item(VEIL + it.key) if Ranks.on and secret(it) else it


## [item, pieces] of a find, veiled where that is due.
static func veil_all(rows: Array) -> Array:
	return rows.map(func(r: Array) -> Array: return [veil(r[0])] + r.slice(1))


static func build(key: String) -> Dictionary:
	if not _made.has(key):
		var it := Rules.item(key.trim_prefix(VEIL))
		var plain: Dictionary = Rules.item(it.base) if it.base else {}
		var out := it.duplicate(true)
		out.merge({"key": key, "bonus": 0, "mods": [], "rune": [], "cursed": false, "crit": 0, "to_hit": 0, "condition": null, "chance": 0, "spell": null,
			"effect": null, "fated": false, "dao": "", "magical": false, "base": "", "description": "unknown", "classes": it.classes}, true)
		out.name = "Unknown " + (plain.name if plain and it.kind != "accessory" else _kind(it))
		out.value = plain.value if plain else {"accessory": 30, "treasure": 50, "bag": 50}.get(it.kind, 40)
		if plain:
			out.damage = plain.damage
			out.ac = plain.ac
		out.about = {"weapon": "Damage %s. " % out.damage, "armor": "Armour class %d better. " % out.ac, "shield": "Armour class %d better. " % out.ac}.get(it.kind, "") + "Something is hidden in it."
		_made[key] = out
	return _made[key]


static func _kind(it: Dictionary) -> String:
	if it.kind == "weapon":
		return {"sword": "Sword", "wand_dagger": "Dagger", "pole_staff": "Staff" if "staff" in it.key else "Spear", "bow": "Bow", "hands_feet": "Glove", "throwing": "Sling" if it.ammo else "Dart"}.get(it.skill, "Axe" if "axe" in it.key else "Hammer")
	if it.kind == "accessory":
		return "Ring" if "ring" in it.key.split("_") else "Amulet" if "amulet" in it.key else "Trinket"
	if it.kind == "armor":
		return {"head": "Helmet", "torso": "Armour", "legs": "Leggings", "hands": "Gloves", "feet": "Boots", "cloak": "Cloak"}[it.slot]
	return {"shield": "Shield", "treasure": "Pearl", "bag": "Ring", "tool": "Tool"}[it.kind]


# ---------------------------------------------------------- knowledge ----
## How far a hero is with the skill Artifacts, see ``SkillList.step``: 1 tells how strong the magic is and warns of a curse, 2 knows all but treasures of
## fate, 3 knows them too and whom they suit, 4 what they can grow into.
static func expert(party: Party) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.alive() and not h is Beast)
	return Records.largest(able, func(h: Hero) -> int: return h.skill("artifacts") + 100 * SkillList.step(h, "artifacts")) if able else null


## The one who knows most looks at a thing and learns from it. Returns [what is said about it, whether it is known now].
static func study(party: Party, it: Dictionary) -> Array:
	var h := expert(party)
	if h == null:
		return ["Nobody can look at it now.", false]
	var of := real(it)
	var seen: Dictionary = h.lore.get_or_add("things", {})
	var text := ""
	if not seen.has(of.key):
		seen[of.key] = 1
		var up := mini(h.skill_ceiling("artifacts") - h.skill("artifacts"), ceili(LESSON * SkillList.pace(h, "artifacts")))
		if up > 0:
			h.skills.artifacts = h.skill("artifacts") + up
			text = " %s learns from it." % h.name
	var step := SkillList.step(h, "artifacts")
	if step >= (3 if Treasure.shape(of) else 2):
		return ["%s knows what it is." % h.name + text, true]
	if step == 0:
		return ["%s only feels that there is magic in it." % h.name + text, false]
	if Treasure.shape(of):
		return ["%s feels a soul of its own in it. It is a treasure of fate, but what kind is beyond %s." % [h.name, h.name] + text, false]
	return ["%s feels %s magic%s." % [h.name, strength(of), ", and something evil: it is cursed" if of.cursed else " and nothing evil"] + text, false]


static func strength(it: Dictionary) -> String:
	var most := absi(it.bonus)
	for m: Array in it.mods:
		most = maxi(most, 1 + absi(int(m[1])) / 6)
	return "faint" if most < 2 else "strong" if most < 4 else "mighty"


## The things nobody knows in the packs of the party: [hero, item].
static func carried(party: Party) -> Array:
	var out := []
	for h: Hero in party.members:
		for it: Dictionary in h.inventory:
			if hides(it):
				out.append([h, it])
	return out


## From now on it is known. Returns the real thing.
static func reveal(h: Hero, it: Dictionary) -> Dictionary:
	var at := h.inventory.find_custom(func(i: Dictionary) -> bool: return i.key == it.key)
	if at < 0:
		return it
	h.inventory[at] = real(it)
	return h.inventory[at]


static func price(it: Dictionary, temple: bool) -> int:
	return (TEMPLE if temple else SHOP) * maxi(1, real(it).level)


## Does this shop know such things? A smith knows weapons and armour, but no rings.
static func trade(shop: String, it: Dictionary) -> bool:
	return shop == "magic" or (shop in ["weapons", "fletcher"] and it.kind == "weapon") or (shop == "armor" and it.kind in ["armor", "shield"])


static func pay(party: Party, h: Hero, it: Dictionary, temple: bool) -> Dictionary:
	var cost := price(it, temple)
	if cost > Purse.total(party):
		return {"ok": false, "text": "That costs %d gold." % cost}
	Purse.pay(party, cost, h)
	var now := reveal(h, it)
	return {"ok": true, "text": "It is %s. %s" % [Rules.a(now.name) if not Treasure.shape(now) else "the " + now.name, now.about]}


## Somebody who can cast the spell now, or null.
static func caster(party: Party) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.can_act() and h.spells.has("identify") and h.max_power(Rules.entry("spells", "identify")) > 0)
	return able[0] if able else null
