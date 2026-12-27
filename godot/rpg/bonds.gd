class_name Bonds
extends RefCounted
## What a soul can carry. Only in the Godot game.
##
## Treasures, spirit beasts and familiars are all bound to the soul, in any mix. A hero begins with room for one bond; a second and a third come with
## the realms in ``OPENS``. No bond grows deeper than the realm its hero has reached. Everything that can act beside its hero has
## a setting that says how it helps. It is changed freely outside a fight. In a fight a hero spends its turn on commanding one of them.
##
## Many bonds do not simply add up: one blow or spell is answered by one helper only, of several independent weapons the second and third strike with
## less force, and of equal bonuses of independent treasures only the strongest counts.

const OPENS := [1, 4, 7]                # the realms with which the first, second and third place for a bond come
const BACK := "back"
const STRIKE := "strike"
const DEFLECT := "deflect"


## Something bound that acts beside its hero: a beast, a familiar or an independent treasure.
class Helper:
	var of: Variant                     # a Beast, or the stem of a treasure
	var name: String
	var task: String
	var tasks: Array                    # that it could have
	var shut := ""                      # why nobody can tell it anything now


## How many bonds the soul of a hero carries.
static func places(h: Hero) -> int:
	return OPENS.filter(func(realm: int) -> bool: return h.realm >= realm).size()


static func taken(h: Hero) -> int:
	return h.bounds.size() + h.companions.size()


static func room(h: Hero) -> bool:
	return taken(h) < places(h)


## Why a beast cannot be bound to a hero, or "". ``instead``: the one that would make room for it.
static func against(h: Hero, b: Beast, instead: Beast = null) -> String:
	if b.soul > h.realm:
		return "a bond of level %d needs the realm of %s" % [b.soul, Realms.called(b.soul)]
	return "" if instead or room(h) else "%s has no place for one more bond" % h.name


## "1 of 1 place taken, a second comes with the realm of Golden Core"
static func words(h: Hero) -> String:
	var n := places(h)
	return "%d of %s taken%s" % [taken(h), Words.count(n, "place"), "" if n == OPENS.size() else ", a %s comes with the realm of %s" % [["second", "third"][n - 1], Realms.called(OPENS[n])]]


## The realm that a bond needs to grow to this level, "" when the hero has reached it.
static func shut(h: Hero, level: int) -> String:
	return "" if h.realm >= level else "%s must reach the realm of %s" % [h.name, Realms.called(level)]


# ------------------------------------------------------------- settings ----
static func helpers(h: Hero) -> Array:
	var out := []
	for c: Beast in h.companions:
		var one := Helper.new()
		one.of = c
		one.name = c.name
		one.task = c.task
		one.tasks = Companion.tasks(c) + [BACK]
		one.shut = "rests in the soul" if c.rests else "only stands in the way until the foundation is whole again" if Companion.beyond(c, h) else ""
		out.append(one)
	for it: Dictionary in Treasure.sides(h):
		var one := Helper.new()
		one.of = Treasure.stem(it)
		one.name = it.name
		one.task = Treasure.task(h, it)
		one.tasks = Treasure.tasks(it)
		out.append(one)
	return out


## What a hero could command now: [helper, task, what it would do].
static func commands(h: Hero) -> Array:
	var out := []
	for one: Helper in helpers(h):
		for t: String in one.tasks if one.shut == "" else []:
			if t != one.task:
				out.append([one, t, does(h, one, t)])
	return out


static func does(h: Hero, one: Helper, task: String) -> String:
	return Companion.words(one.of, h, task) if one.of is Beast else Treasure.words(h, one.of, task)


static func called(task: String) -> String:
	return Treasure.TASKS[task] if Treasure.TASKS.has(task) else Companion.TASKS[task][0]


## False when it cannot be told so, or is gone by now.
static func settle(h: Hero, of: Variant, task: String) -> bool:
	for one: Helper in helpers(h):
		if is_same(one.of, of) or (of is String and one.of is String and one.of == of):
			if one.shut or task not in one.tasks:
				return false
			if of is String:
				h.settings[of] = task
			else:
				of.task = task
			return true
	return false
