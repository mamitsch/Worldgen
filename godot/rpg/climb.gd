class_name Climb
extends RefCounted
## Up and down the cliffs of ``Cliffs``: who gets there safely, and what a fall costs. Only in the Godot game.
##
## A cliff is climbed in stretches of ``STRETCH`` levels, and every hero has to hold on in each. Strong arms and quick feet help, so do
## levels and Snake Speed; a heavy load hinders. With a rope the first one up secures the others. Who slips falls as far as they had come, once at
## most: then the others pull them up. Whoever jumps down falls all the way, but lands better with quick feet.
## Those with wings cannot fall, and the spell Cloud Step carries the whole party. Later ways to fly only have to be added to ``carries``.

const METRES := 2                       # a level is so high for those who climb it
const STRETCH := 3
const MINUTES := 2                      # for a level
const SAFE := 2                         # levels anybody can fall without harm, see ``Cliffs.WALK``
const HURT := 0.055                     # of the hit points for each level beyond that, give or take a half
const MOST := 0.75                      # ... of all hit points in one fall
const ROPE := "climbing_rope"
const ROPE_HELPS := 18
const DOWN_HELPS := 5
const SPELL := "levitate"
const WORDS := [[95, "safe"], [80, "good"], [60, "fair"], [35, "poor"], [0, "bad"]]


static func add_items(map: Dictionary) -> void:
	var it: Dictionary = map.torch.duplicate(true)
	it.merge({"key": ROPE, "name": "Climbing Rope", "kind": "tool", "weight": 3, "value": 20, "bundle": 1, "stack": 1, "stackable": false, "description": "silk and hemp, with an iron hook",
		"about": "Silk and hemp, with an iron hook. One in the party makes climbing cliffs much safer for everybody. Worth 20 gold."}, true)
	map[ROPE] = it


static func rope(party: Party) -> bool:
	return party.members.any(func(h: Hero) -> bool: return h.count(ROPE) > 0)


## Whether somebody needs no hold at all.
static func carries(h: Hero) -> bool:
	return "flying" in h.abilities


## Percent for a hero to hold on over one stretch.
static func hold(h: Hero, down: bool, roped: bool) -> int:
	if carries(h):
		return 100
	return clampi(28 + 2 * h.attr("str") + 2 * h.attr("spd") + h.level + h.skill("snake_speed") / 4 - 7 * h.encumbrance() + ROPE_HELPS * int(roped) + DOWN_HELPS * int(down), 20, 99)


static func stretches(levels: int) -> int:
	return ceili(absi(levels) / float(STRETCH))


## Percent for a hero to get up or down without a fall. ``levels``: below 0 down.
static func chance(h: Hero, levels: int, roped: bool) -> int:
	return roundi(100 * (hold(h, levels < 0, roped) / 100.0) ** stretches(levels))


static func word(percent: int) -> String:
	for w: Array in WORDS:
		if percent >= w[0]:
			return w[1]
	return WORDS[-1][1]


## The hit points a fall over some levels costs a hero, [least, most], before quick feet halve it.
static func harm(h: Hero, levels: int) -> Array[int]:
	var share := HURT * maxi(0, levels - SAFE)
	var most := maxi(1, int(h.max_hp * MOST))
	var out: Array[int] = [0, 0]
	if share > 0:
		out = [clampi(roundi(h.max_hp * share * 0.5), 1, most), clampi(roundi(h.max_hp * share * 1.5) + 1, 1, most)]
	return out


## Percent for a hero to land well after a jump.
static func lands(h: Hero) -> int:
	return clampi(20 + 3 * h.attr("spd") + h.level - 7 * h.encumbrance(), 5, 90)


static func _drop(h: Hero, levels: int, well: bool, rng: PyRandom) -> Dictionary:
	var range_ := harm(h, levels)
	var dmg := rng.randint(range_[0], range_[1])
	dmg = h.take_damage(maxi(1, dmg / 2) if well and dmg else dmg)
	return {"who": h, "levels": levels, "hurt": dmg, "dead": not h.alive()}


## The party climbs. {falls: [{who, levels, hurt, dead}], minutes}
static func climb(party: Party, levels: int, rng: PyRandom) -> Dictionary:
	var falls := []
	var high := absi(levels)
	var roped := rope(party)
	for h in party.members:
		if not h.alive():
			continue
		for k in range(stretches(levels)):
			if rng.randint(1, 100) > hold(h, levels < 0, roped):
				var done := mini(high, k * STRETCH + rng.randint(1, STRETCH))      # levels behind them when they slip
				var fell := _drop(h, done if levels > 0 else high - done + 1, false, rng)
				if fell.levels > SAFE:
					falls.append(fell)
				break
	return {"falls": falls, "minutes": MINUTES * high + 5 * falls.size()}


## The party jumps down.
static func jump(party: Party, levels: int, rng: PyRandom) -> Dictionary:
	var falls := []
	for h in party.members:
		if h.alive() and not carries(h):
			falls.append(_drop(h, absi(levels), rng.randint(1, 100) <= lands(h), rng))
	return {"falls": falls, "minutes": 1}


## Who can carry the party over a cliff by a spell: [hero, spell] or [].
static func cloud(party: Party) -> Array:
	for h in party.members:
		if h.alive() and h.can_act():
			for s: Dictionary in h.castable():
				if s.key == SPELL and h.max_power(s) > 0:
					return [h, s]
	return []


## What happened, for the log.
static func tell(done: Dictionary, levels: int, jumped: bool) -> Array[String]:
	var out: Array[String] = []
	var way := "down" if levels < 0 else "up"
	if jumped:
		out.append("The party jumps %d metres down." % (absi(levels) * METRES))
	elif done.falls.is_empty():
		out.append("The party climbs %s the cliff, and nobody slips." % way)
	else:
		out.append("The party climbs %s the cliff." % way)
	for f: Dictionary in done.falls:
		out.append("%s %s %d damage%s" % [f.who.name, "takes" if jumped else "slips, falls %d metres and takes" % (f.levels * METRES), f.hurt, " and dies." if f.dead else "."])
	return out
