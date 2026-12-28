class_name Gather
extends RefCounted
## Herbs, fibre, wood and food from the land, and ore from below. See ``worldgen/play/gather.py``.
##
##     var take := Gather.pick(party, plants, danger, world.seed_value, minutes)      # {text, minutes, items, used}
##
## The best gatherer of the party does the work. Skill reaches more plants, spoils fewer and is needed for the rarer herbs.

const RADIUS := 3                    # columns from which herbs are gathered without moving
const PICK_MINUTES := 5
const FELL_MINUTES := 30
const SHALLOW := 8                   # heights below the ground that anybody can dig; half a height more per point of Mining
const DIG_MINUTES := 20
const MINUTES_PER_LEVEL := 3
const FORAGE_MINUTES := 30
const RARE_HERB := 25                # percent per herb picked in dangerous land to be one of a higher grade
const ATTEMPT_BELOW := 20            # a crafter can try what is at most this much too hard
const NODE_MINUTES := 20
const NODE_DAYS := 7                 # after which a vein or a growth in a dungeon has grown again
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
	var chance := chance_of(ability(who, "herbalism"), difficulty(level)) + Herbs.to_pick(who, plants[0][1])
	var found := {}
	for _s: Array in spots:
		var key := want
		if want != "fibre" and _grade_at(danger) > 1 and rng.randint(1, 100) <= RARE_HERB:
			var top := _grade_at(danger)
			var rare: String = Rules.table("grades")[(top if rng.random() < 0.7 else top - 1) - 1].herb
			key = want if too_hard(who, "herbalism", Rules.item(rare).level) else rare
		found[key] = found.get(key, 0) + int(rng.randint(1, 100) <= chance)
	var top_level: int = found.keys().map(func(k: String) -> int: return Rules.item(k).level).max()
	var learned := false
	if Ranks.on:
		var kinds := {}
		for p: Array in spots:
			kinds[p[1].key] = true
		for k: String in kinds:
			learned = Herbs.teach(who, k, want, top_level, Herbs.GATHERED) or learned
	else:
		learned = practise(who, "herbalism", top_level, rng)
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


# ----------------------------------------------------------------- ore ----
## How deep the best miner of the party can dig.
static func reach(party: Party) -> int:
	return SHALLOW + best(party, "mining").skill("mining") / 2


static func ores_of(mineral: String) -> Array:
	return Tables.of("veins").ore_of[mineral]


## "hematite (Iron Ore)": a mineral with the name of what it gives, where the two differ.
static func signs_of(mineral: String) -> String:
	var called := mineral.replace("_", " ")
	var ore: String = Rules.item(ores_of(mineral)[0]).name
	return called if ore.to_lower() == called else "%s (%s)" % [called, ore]


## Takes a column of rock away below the ground, and the ore that is in it.
static func dig_wall(party: Party, mineral: String, at: Vector2i, seed_: int, minutes: int, wanted: Array = []) -> Dictionary:
	var who := best(party, "mining")
	if not Tables.of("veins").ore_of.has(mineral):
		return {"text": "%s cuts away the %s." % [who.name, Ores.called(party, mineral, wanted)], "minutes": DIG_MINUTES, "items": [], "used": [at]}
	var ores := ores_of(mineral)
	var level: int = Rules.item(ores[0]).level
	var known := Ores.known(party, mineral, wanted)
	if too_hard(who, "mining", level):
		return _nothing("The %s is beyond the skill of %s." % [signs_of(mineral) if known else Ores.look(mineral), who.name])
	var rng := Lattice.rng(["wall", seed_, at.x, at.y, minutes])
	var n := 1 + int(rng.randint(1, 100) <= who.skill("mining"))
	n = n if known else (n + 1) / 2
	var found := [[ores[0], n]]
	if ores.size() > 1 and rng.randint(1, 3) == 1 and not too_hard(who, "mining", Rules.item(ores[1]).level):
		found.append([ores[1], 1])
	var name_ := mineral.replace("_", " ") if known else _proves(mineral)
	var learned := _miner_learns(who, mineral, level, rng)
	var items := _share(party, found)
	var text := "%s digs out %s: %s." % [who.name, name_, _names(items)] if items else "%s digs out %s, but no pack has room for it." % [who.name, mineral.replace("_", " ")]
	return {"text": text + (" %s improves in Mining." % who.name if learned else ""), "minutes": DIG_MINUTES, "items": items, "used": [at]}


static func _miner_learns(who: Hero, mineral: String, level: int, rng: PyRandom) -> bool:
	return Ores.teach(who, mineral, Ores.DUG) if Ranks.on else practise(who, "mining", level, rng)


static func _proves(mineral: String) -> String:
	return "%s that proves to be %s, though half of it is lost" % [Ores.look(mineral), mineral.replace("_", " ")]


static func depth_words(depth: int) -> String:
	return "at the surface" if depth == 0 else "%d level%s down" % [depth, "s" if depth > 1 else ""]


## Digs for the first of the seams under the party that the miner is up to. ``used``: the id of the seam that is gone then.
static func mine(party: Party, here: Array, seed_: int, minutes: int, wanted: Array = []) -> Dictionary:
	var who := best(party, "mining")
	if here.is_empty():
		return _nothing("There is no ore within reach under this ground. A search tells where to dig.")
	var fits := here.filter(func(s: Veins.Seam) -> bool: return not too_hard(who, "mining", Rules.item(ores_of(s.mineral)[0]).level))
	if fits.is_empty():
		return _nothing("There is %s below, but it is beyond the skill of %s." % [signs_of(here[0].mineral) if Ores.known(party, here[0].mineral, wanted) else Ores.look(here[0].mineral), who.name])
	var s: Veins.Seam = fits[0]
	var rng := Lattice.rng(["mine", seed_, s.patch.x, s.patch.y, s.mineral, minutes])
	var ores := ores_of(s.mineral)
	var level: int = Rules.item(ores[0]).level
	var n := 1 + mini(5, s.volume / 8) + rng.randint(0, 1 + who.skill("mining") / 25)
	if rng.randint(1, 100) > chance_of(ability(who, "mining"), difficulty(level)):
		n /= 2
	var known := Ores.known(party, s.mineral, wanted)
	n = n if known else (n + 1) / 2
	var found := [[ores[0], n]]
	for k: String in ores.slice(1):
		if not too_hard(who, "mining", Rules.item(k).level):
			found.append([k, n / 3])
	var learned := _miner_learns(who, s.mineral, level, rng)
	var items := _share(party, found)
	var what := "%s %s" % [s.mineral.replace("_", " ") if known else Ores.look(s.mineral), depth_words(s.depth)]
	if items and not known:
		what += ". It proves to be %s, though half of it is lost" % s.mineral.replace("_", " ")
	var text := "%s digs out %s: %s." % [who.name, what, _names(items)] if items else "%s digs for %s, but the seam crumbles to dust." % [who.name, what]
	return {"text": text + (" %s improves in Mining." % who.name if learned else ""), "minutes": DIG_MINUTES + MINUTES_PER_LEVEL * s.depth, "items": items, "used": [s.id()]}


# ------------------------------------------------------------ dungeons ----
## What can be gathered on a floor of a dungeon: place -> {id, kind, material, count, skill, name}.
static func nodes(seed_: int, floor_: Dungeon.Floor) -> Dictionary:
	var rng := Lattice.rng(["nodes", seed_, floor_.depth])
	var solid := {floor_.up: true}
	for at: Variant in [floor_.down, floor_.gate]:
		if at != null:
			solid[at] = true
	for things: Dictionary in [floor_.traps, floor_.chests, floor_.fountains]:
		solid.merge(things)
	var out := {}
	var places := {}
	for r in floor_.rooms:
		places[r.id] = floor_.places(r, solid, false)
	var grades: Array = Rules.table("grades")
	for i in range(rng.randint(1, 3)):
		var free := []
		for spots: Array in places.values():
			free.append_array(spots)
		if free.is_empty():
			break
		var at: Vector2i = rng.choice(free)
		solid[at] = true
		var room := floor_.room_at(at)
		places[room.id] = floor_.places(room, solid, false)
		var kind: String = rng.weighted(["ore", "fungus", "crystal"], [4, 3, 3])
		var grade: Dictionary = grades[Loot.pick_grade(floor_.tier, rng) - 1]
		var key: String = grade.ore if kind == "ore" else grade.herb
		if kind == "crystal":
			key = grade.essence if rng.random() < 0.6 else "precious_gem" if floor_.tier >= 20 else "gemstone"
		var about: Array = Tables.of("dungeon").nodes[kind]
		out[at] = {"id": i, "kind": kind, "material": key, "count": rng.randint(1, 2) if "gem" in key else rng.randint(2, 4), "skill": about[0], "name": about[1]}
	return out


## Gathers from such a place. Beyond the skill of the gatherer it stays: then ``used`` is empty.
static func work_node(party: Party, node: Dictionary, rng: PyRandom) -> Dictionary:
	var living := Party.new()
	living.members.assign(party.members.filter(func(m: Hero) -> bool: return m.alive()))
	var who := best(living, node.skill)
	var it := Rules.item(node.material)
	var craft: String = Rules.entry("skills", node.skill).name
	var mineral := Ores.mineral_of(it.key) if Ranks.on and node.skill == Ores.SKILL else ""
	var known := mineral == "" or Ores.known(living, mineral)
	if too_hard(who, node.skill, it.level):
		return _nothing("%s. It is beyond the skill of %s: it takes %s %d and level %d." % [it.name if known else Words.upper(Ores.look(mineral)), who.name, craft, maxi(0, difficulty(it.level) - ATTEMPT_BELOW), it.level - MASTERY])
	var well := rng.randint(1, 100) <= chance_of(ability(who, node.skill), difficulty(it.level))
	var n: int = node.count + who.skill(node.skill) / 50 if well else maxi(1, node.count / 2)
	n = n if known else (n + 1) / 2
	var learned := Ores.teach(who, mineral, Ores.DUG) if mineral else Herbs.teach(who, it.key, it.key, it.level, Herbs.GATHERED) if Ranks.on and node.skill == Herbs.SKILL else practise(who, node.skill, it.level, rng)
	var items := _share(living, [[it.key, n]])
	return {"text": "%s gathers %s.%s%s" % [who.name, _names(items), ("" if well else " Much of it is spoiled.") + ("" if known else " Nobody knew it, and half of it is lost."), " %s improves in %s." % [who.name, craft] if learned else ""],
		"minutes": NODE_MINUTES, "items": items, "used": [node.id]}
