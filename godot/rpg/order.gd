class_name Order
extends RefCounted
## What somebody does in a round. ``target``: an actor, the number of an enemy group (0 is the nearest), or null.

enum { ATTACK, CAST, USE, EQUIP, DEFEND, HIDE, BREATHE, DISPEL, RALLY, FLEE, INSPECT, SWAP, TAME, STEP, LAY, COMMAND, UNDO }

var kind := DEFEND
var target: Variant = null
var mode := ""                       # of an attack: one of the modes of the weapon
var berserk := false
var spell := {}
var power := 1
var item := {}
var slot := ""
var command := ""


static func of(kind_: int, at: Variant = null) -> Order:
	var o := Order.new()
	o.kind = kind_
	o.target = at
	return o


static func cast(what: Dictionary, with: int = 1, at: Variant = null) -> Order:
	var o := of(CAST, at)
	o.spell = what
	o.power = with
	return o


static func use(what: Dictionary, on: Variant = null) -> Order:
	var o := of(USE, on)
	o.item = what
	return o


static func equip(what: Dictionary) -> Order:
	var o := of(EQUIP)
	o.item = what
	return o
