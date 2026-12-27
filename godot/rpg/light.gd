class_name Light
extends RefCounted
## What the party sees by, and how long it lasts. See ``worldgen/play/light.py``.
##
## A torch burns down in an hour of walking. A glowstone never goes out, but is dim. A magic lantern shines furthest. Some deep
## floors smother magic light. Torches burn below the ground and in the wilds after dark, not in settlements and in camp.

const TORCH := "torch"
const GLOWSTONE := "glowstone"
const LANTERN := "magic_lantern"
const TORCH_MINUTES := 60
const WARN_AT := 5
const REACH := {TORCH: 4, GLOWSTONE: 3, LANTERN: 6}         # tiles seen along a passage
const GLIMMER := 2                                          # ... by magic light on a smothered floor
const BLIND := 1                                            # ... and without any
const START_TORCHES := 12


static func have(p: Party, key: String) -> int:
	var n := 0
	for m in p.members:
		n += m.count(key)
	return n


static func reach(p: Party, smothered: bool = false) -> int:
	if not p.lit:
		return BLIND
	var lamp := p.lamp if p.lamp else TORCH
	return GLIMMER if smothered and lamp != TORCH else REACH[lamp]


## Is the light on, but smothered?
static func faint(p: Party, smothered: bool) -> bool:
	return reach(p, smothered) == GLIMMER


## Lights something: ``key``, or the best the party has for this place. False, and dark, when there is nothing.
static func kindle(p: Party, key: String = "", smothered: bool = false) -> bool:
	if p.lamp == "":
		p.lit = true
		return true
	for lamp: String in [key] if key else [TORCH, LANTERN, GLOWSTONE] if smothered else [LANTERN, GLOWSTONE, TORCH]:
		if (p.fuel > 0 or _take_torch(p)) if lamp == TORCH else have(p, lamp) > 0:
			p.lit = true
			p.lamp = lamp
			return true
	if key == "":
		p.lit = false
	return false


static func _take_torch(p: Party) -> bool:
	for m in p.members:
		if m.count(TORCH):
			m.take(TORCH, 1)
			p.fuel = TORCH_MINUTES
			return true
	return false


## Time passes by this light. Returns what the player should hear.
static func burn(p: Party, minutes: int, smothered: bool = false) -> Array:
	if p.lamp == "" or not p.lit:
		return []
	if p.lamp != TORCH:                                     # sold or lost since
		return [] if have(p, p.lamp) or kindle(p, "", smothered) else ["The party has no light left."]
	var before := p.fuel
	p.fuel -= minutes
	while p.fuel <= 0:
		var rest := p.fuel
		if not _take_torch(p):
			p.fuel = 0
			if kindle(p, "", smothered):
				return ["The last torch burns out. The %s has to do." % Rules.item(p.lamp).name.to_lower()]
			return ["The last torch burns out. It is dark."]
		p.fuel += rest
		if p.fuel > 0:
			var n := have(p, TORCH)
			return ["A torch burns out, the next one is lit. %s left." % (_torches(n) if n else "None")]
	if before > WARN_AT and p.fuel <= WARN_AT and not have(p, TORCH) and not have(p, GLOWSTONE) and not have(p, LANTERN):
		return ["The last torch flickers."]
	return []


static func _torches(n: int) -> String:
	return "1 torch" if n == 1 else "%d torches" % n


static func text(p: Party) -> String:
	if p.lamp == "":
		return "lit" if p.lit else "out"
	var n := have(p, TORCH)
	if p.lit and p.lamp == TORCH:
		return "torch, %d min, %d more" % [p.fuel, n]
	return "%s, %s packed" % [Rules.item(p.lamp).name.to_lower() if p.lit else "out", _torches(n)]


## Gives a party that sets out its torches and lights the first one.
static func outfit(p: Party) -> void:
	Camp.stow(p, Rules.item(TORCH), START_TORCHES)
	p.lamp = TORCH
	p.fuel = 0
	kindle(p)


## Puts the light out, or kindles the best there is. ``dark``: how dark it is here.
static func toggle(p: Party, dark: int, smothered: bool = false) -> String:
	if p.lit:
		p.lit = false
		if p.sees_in(dark):
			return "The party puts out its light. Everybody sees well enough, and foes may be taken unawares."
		return "The party puts out its light. %s can hardly see." % Words.listing(p.members.filter(func(m: Hero) -> bool:
			return m.alive() and Encounter.BLINDNESS[m.sight()][dark] > 0).map(func(m: Hero) -> String: return m.name))
	return use(p, "", smothered)


## Lights a certain thing, or the best with "".
static func use(p: Party, key: String, smothered: bool = false) -> String:
	if not kindle(p, key, smothered):
		return "The party has nothing to light. General stores sell torches."
	if faint(p, smothered):
		return "The %s only glimmers here. A torch would burn." % Rules.item(p.lamp).name.to_lower()
	if p.lamp == TORCH:
		return "The party lights a torch. It has %d minutes left." % p.fuel
	return "The %s shines." % Rules.item(p.lamp).name.to_lower() if p.lamp else "The party lights its torches."
