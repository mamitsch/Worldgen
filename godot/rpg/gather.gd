class_name Gather
extends RefCounted
## Herbs, fibre, wood and food from the land. See ``worldgen/play/gather.py``; ore waits for the ground below.
##
##     var take := Gather.pick(party, plants, danger, world.seed_value, minutes)      # {text, minutes, items, used}
##
## The best gatherer of the party does the work. Skill reaches more plants, spoils fewer and is needed for the rarer herbs.

const RADIUS := 3                    # columns from which herbs are gathered without moving
const PICK_MINUTES := 5
const FELL_MINUTES := 30
const FORAGE_MINUTES := 30
const RARE_HERB := 25                # percent per herb picked in dangerous land to be one of a higher grade
const ATTEMPT_BELOW := 20            # a crafter can try what is at most this much too hard
const MASTERY := 4                   # nobody works on things more than this many levels above their own
const TEACHES_WITHIN := [12, 30]     # work this far below the skill teaches fully, or a little


# -------------------------------------------------- the rules of crafts ----
## Skill at which something of this level is done well.
static func difficulty(level: int) -> int:
	return Rules.rounded(4 + 1.6 * level)


static func ability(who: Hero, craft: String) -> int:
	return who.skill(craft) + 2 * Rules.stat_bonus(who.attr(Rules.entry("skills", craft).attribute))


static func chance_of(able: int, hard: int) -> int:
	return 0 if able < hard - ATTEMPT_BELOW else clampi(70 + 2 * (able - hard), 5, 100)


## Work teaches when it is not too easy, and more the higher its level. True when the skill rose.
static func practise(who: Hero, craft: String, level: int, rng: PyRandom) -> bool:
	var below := who.skill(craft) - difficulty(level)
	var lessons := 3 + level / 8 if below <= TEACHES_WITHIN[0] else 1 if below <= TEACHES_WITHIN[1] else 0
	return lessons > 0 and who.use_skill(craft, rng, lessons)


static func best(party: Party, craft: String) -> Hero:
	return Records.largest(party.members, func(m: Hero) -> int: return ability(m, craft))


static func too_hard(who: Hero, craft: String, level: int) -> bool:
	return level > who.level + MASTERY or not chance_of(ability(who, craft), difficulty(level))


# -------------------------------------------------------------- plants ----
## What a plant is good for: "herb", "wood", "food" or "".
static func use(plant: Dictionary) -> String:
	return ("wood" if plant.gives == "wood" else "herb") if plant.gives else "food" if plant.food else ""


static func _share(party: Party, found: Array) -> Array:
	var living := party.members.filter(func(m: Hero) -> bool: return m.alive())
	var out := []
	for f: Array in found:
		if f[1] > 0:
			for part: Array in Loot.hand_out(living, Rules.item(f[0]), f[1]):
				out.append([Rules.item(f[0]), part[1], part[0]])
	return out


static func _names(items: Array) -> String:
	return ", ".join(items.map(func(t: Array) -> String: return "%s (%s)" % ["%d x %s" % [t[1], t[0].name] if t[1] != 1 else t[0].name, t[2].name if t[2] else "left on the ground"]))


static func _nothing(text: String) -> Dictionary:
	return {"text": text, "minutes": 0, "items": [], "used": []}


static func _called(plant: Dictionary) -> String:
	return plant.key.replace("_", " ")


## Picks herbs. ``plants``: [place, species] around the party, the nearest first; the first says what is looked for.
static func pick(party: Party, plants: Array, danger: float, seed_: int, minutes: int) -> Dictionary:
	var want: String = plants[0][1].gives
	var who := best(party, "herbalism")
	var level: int = Rules.item(want).level
	if too_hard(who, "herbalism", level):
		return _nothing("%s grows here, but %s does not know how to gather it. It takes more Herbalism." % [Rules.item(want).name, who.name])
	var rng := Lattice.rng(["pick", seed_, plants[0][0].x, plants[0][0].y, minutes])
	var spots := plants.filter(func(p: Array) -> bool: return p[1].gives == want).slice(0, 1 + who.skill("herbalism") / 20)
	var chance := chance_of(ability(who, "herbalism"), difficulty(level))
	var found := {}
	for _s: Array in spots:
		var key := want
		if want != "fibre" and _grade_at(danger) > 1 and rng.randint(1, 100) <= RARE_HERB:
			var top := _grade_at(danger)
			var rare: String = Rules.table("grades")[(top if rng.random() < 0.7 else top - 1) - 1].herb
			key = want if too_hard(who, "herbalism", Rules.item(rare).level) else rare
		found[key] = found.get(key, 0) + int(rng.randint(1, 100) <= chance)
	var learned := practise(who, "herbalism", found.keys().map(func(k: String) -> int: return Rules.item(k).level).max(), rng)
	var items := _share(party, found.keys().map(func(k: String) -> Array: return [k, found[k]]))
	var text := "%s gathers %s%s" % [who.name, _called(plants[0][1]), ": %s." % _names(items) if items else ", but spoils it."]
	return {"text": text + (" %s improves in Herbalism." % who.name if learned else ""), "minutes": PICK_MINUTES * spots.size(), "items": items,
		"used": spots.map(func(p: Array) -> Vector2i: return p[0])}


static func _grade_at(level: float) -> int:
	return maxi(1, Rules.table("grades").filter(func(g: Dictionary) -> bool: return g.level <= level + Rules.table("grade_reach")).size())


## Cuts wood from a tree.
static func fell(party: Party, at: Vector2i, plant: Dictionary, seed_: int) -> Dictionary:
	var items := _share(party, [["wood", Lattice.rng(["fell", seed_, at.x, at.y]).randint(3, 6)]])
	return {"text": "The party fells the %s: %s." % [_called(plant), _names(items)], "minutes": FELL_MINUTES, "items": items, "used": [at]}


## Turns an edible plant into a portion of supplies.
static func forage(party: Party, at: Vector2i) -> Dictionary:
	if not Camp.stow(party, Rules.item("supplies"), 1):
		return _nothing("There is food here, but the packs are full.")
	return {"text": "The party gathers food: one more portion of supplies (%s)." % Camp.supplies_text(party), "minutes": FORAGE_MINUTES,
		"items": [[Rules.item("supplies"), 1, null]], "used": [at]}
