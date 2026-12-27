class_name Minor
extends RefCounted
## The minor Dao of pure humans. Only in the Godot game.
##
## Where other peoples have a blood, a pure human has a narrow way of its own from the first day: one kind of weapon, or one spell. At Foundation and at
## Nascent Soul it can be widened, or a second one begun. A widened weapon counts as a tier higher for its qi, a widened spell carries its whole family.
## At Nascent Soul a pure human can also begin a second Dao, of another element and path. Nobody else can. It gives what an element and a path give,
## but only the first one ever becomes a higher Dao.

const STEPS := [1, 3, 5]                # realms at which there is something to choose
const SECOND := 5                       # the realm for a second Dao
const HIT := 10
const POWER := 1                        # levels of power a spell gets for nothing


static func pure(h: Hero) -> bool:
	return Ranks.on and not h is Beast and h.race == "human" and h.blood == ""


static func of(h: Hero, what: String) -> Array:
	for m: Array in h.minor:
		if m[0] == what:
			return m
	return []


static func wide(h: Hero, skill: String) -> bool:
	return of(h, skill) != [] and of(h, skill)[1]


static func left(h: Hero) -> int:
	var spent := 0
	for m: Array in h.minor:
		spent += 1 + int(m[1])
	return STEPS.filter(func(r: int) -> bool: return h.realm >= r).size() - spent if pure(h) else 0


## What can be chosen: {key, name, text}. A key is a weapon skill or a spell.
static func options(h: Hero) -> Array:
	if left(h) < 1:
		return []
	var out := []
	for m: Array in h.minor:
		if not m[1]:
			out.append({"key": m[0], "name": "Widen: " + named(m[0]), "text": text(h, m[0], true)})
	for s: Dictionary in Rules.table("skills"):
		if s.category == "weaponry" and s.key != "shield" and h.may_learn(s.key) and not of(h, s.key):
			out.append({"key": s.key, "name": s.name, "text": text(h, s.key, false)})
	for k: String in h.spells:
		if not of(h, k) and Rules.entry("spells", k).kind != "utility":
			out.append({"key": k, "name": named(k), "text": text(h, k, false)})
	return out


static func is_weapon(what: String) -> bool:
	return Rules.table("skills").any(func(s: Dictionary) -> bool: return s.key == what)


static func named(what: String) -> String:
	return Rules.entry("skills" if is_weapon(what) else "spells", what).name


static func text(h: Hero, what: String, wide_: bool) -> String:
	if is_weapon(what):
		return "hits %d %% more often, %d more damage%s" % [HIT * (1 + int(wide_)), force(h, wide_), ", and its qi counts as a tier higher" if wide_ else ""]
	return "every spell of %s works a level of power higher for nothing" % Rules.entry("skills", Rules.entry("spells", what).family).name if wide_ else "works a level of power higher for nothing"


static func force(h: Hero, wide_: bool) -> int:
	return (1 + h.level / 8) * (1 + int(wide_))


static func choose(h: Hero, what: String) -> bool:
	if not options(h).any(func(o: Dictionary) -> bool: return o.key == what):
		return false
	if of(h, what):
		of(h, what)[1] = true
	else:
		h.minor.append([what, false])
	return true


## As an experienced player would: what the hero fights with, then deeper.
static func decide(h: Hero) -> void:
	while left(h) > 0:
		var all := options(h).map(func(o: Dictionary) -> String: return o.key)
		if all.is_empty():
			return
		var own := h.minor.filter(func(m: Array) -> bool: return not m[1])
		var weapon: String = h.equipment.weapon.skill if h.equipment.weapon else "hands_feet"
		var harm := h.spells.keys().filter(func(k: String) -> bool: return k in all and Magic.hostile(Rules.entry("spells", k)) and Rules.entry("spells", k).kind == "damage")
		var wish: String = own[0][0] if own else harm[0] if harm and h.cls().fighting < 0.65 else weapon
		choose(h, wish if wish in all else all[0])


static func to_profile(h: Hero, prof: Dictionary) -> void:
	var m := of(h, Qi.skill(prof)) if h.minor else []
	if m:
		prof.to_hit += HIT * (1 + int(m[1]))
		prof.dice[2] += force(h, m[1])


## Levels of power a spell gets on top.
static func power(a: Actor, s: Dictionary) -> int:
	if not a is Hero or a.minor.is_empty():
		return 0
	for m: Array in a.minor:
		if m[0] == s.key or (m[1] and not is_weapon(m[0]) and Rules.entry("spells", m[0]).family == s.family):
			return POWER
	return 0


# ------------------------------------------------------ the second Dao ----
static func second_elements(h: Hero) -> Array:
	if not pure(h) or h.realm < SECOND or h.path == "" or h.second:
		return []
	return Rules.table("elements").filter(func(e: Dictionary) -> bool: return e.key not in [h.element, Rules.entry("elements", h.element).opposed])


static func second_paths(h: Hero) -> Array:
	if h.second.size() != 1 or not pure(h):
		return []
	return Rules.table("paths").filter(func(p: Dictionary) -> bool: return p.key != h.path and p.skills.any(func(s: String) -> bool: return s in h.cls().learns))


static func words(h: Hero) -> String:
	if h.minor.is_empty():
		return "To be chosen."
	return "; ".join(h.minor.map(func(m: Array) -> String: return "%s%s: %s" % [named(m[0]), ", widened" if m[1] else "", text(h, m[0], m[1])])) + "."
