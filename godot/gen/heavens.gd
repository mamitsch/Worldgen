class_name Heavens
extends RefCounted
## The sky of a world: one to three moons on orbits of their own, and the tint of its air. Only the seed decides, so a world of any age has them,
## and nothing else in it changes.
##
## Every world has the silver moon. It goes round in a month, is the nearest and appears the largest. Others are slower and farther out, on orbits
## that never meet. The sun and all moons stand where hour, day and latitude put them. The day is that of the game: the sun rises at 6 in the east
## and sets at 20 in the west, all year round. Angles are in degrees, directions run from the north by the east.

const DAY := 1440.0                                          # minutes
const MONTH := 28.0                                          # days from full to full: one week for each quarter
const CYCLES := [[MONTH, MONTH], [36.0, 50.0], [60.0, 84.0]] # ... of the moons from the inside out: from four weeks to three months
const BENT := 0.06                                           # at most: how far an orbit is from a circle. The gaps in CYCLES keep them apart
const NEW := 15.0                                            # the day the silver moon is new for the first time, as the rules of the night have it
const RISE := 6.0
const SET := 20.0
const COUNTS := [0.3, 0.75]                                  # below the first number of the dice: one moon, below the second: two
const SILVER := Color8(232, 234, 240)
const OTHERS := [["Poison Moon", Color8(142, 190, 104)], ["Blood Moon", Color8(186, 52, 54)], ["Gold Moon", Color8(226, 178, 86)], ["Frost Moon", Color8(126, 178, 218)],
	["Spirit Moon", Color8(168, 128, 206)], ["Ember Moon", Color8(222, 128, 78)], ["Ash Moon", Color8(128, 126, 138)]]
# the air: its name, and its colour by day, at dawn and dusk, and at night
const AIRS := [["azure", Color8(186, 210, 236), Color8(240, 184, 160), Color8(48, 54, 92)], ["celadon", Color8(190, 220, 208), Color8(236, 190, 150), Color8(40, 64, 74)],
	["rose", Color8(238, 206, 212), Color8(232, 156, 150), Color8(74, 50, 80)], ["amber", Color8(242, 226, 184), Color8(232, 160, 104), Color8(66, 58, 62)],
	["lilac", Color8(214, 202, 236), Color8(226, 160, 182), Color8(60, 46, 94)], ["jade", Color8(206, 226, 184), Color8(228, 194, 126), Color8(42, 66, 60)],
	["pearl", Color8(212, 216, 224), Color8(220, 184, 184), Color8(54, 58, 72)], ["turquoise", Color8(176, 220, 226), Color8(242, 194, 168), Color8(32, 62, 88)]]
const POINTS := ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]


class Moon:
	var name: String
	var colour: Color
	var size: float                     # how large it appears at its mean distance; the silver moon is 1
	var cycle: float                    # days from full to full
	var far: float                      # its mean distance; that of the silver moon is 1
	var bent: float                     # how far its orbit is from a circle
	var near_at: float                  # day on which it is nearest
	var new_at: float                   # day on which it is new
	var tilt: float                     # degrees it climbs north and south of the way of the sun
	var node: float                     # day on which it crosses that


## A light in the sky at some moment.
class Orb:
	var moon: Moon = null               # null: the sun
	var towards: float                  # direction
	var height: float                   # above the horizon
	var size := 1.0
	var age := 0.5                      # 0 new, 0.25 waxing half, 0.5 full, 0.75 waning half
	var far := 0.0
	var sunward := Vector2.RIGHT        # where its lit side points, to the right and down as one looks at it

	## How much of it is lit.
	func lit() -> float:
		return (1 - cos(age * TAU)) / 2


var moons: Array[Moon] = []             # the nearest first
var air: String
var day: Color
var dusk: Color
var night: Color


func _init(seed_value: int) -> void:
	var rng := Lattice.rng([seed_value, "heavens"])
	var dice := rng.random()
	var many := 1 if dice < COUNTS[0] else 2 if dice < COUNTS[1] else 3
	var kinds := range(OTHERS.size())
	for k in range(many):
		var m := Moon.new()
		m.name = "Silver Moon"
		m.colour = SILVER
		m.size = 1.0
		if k:
			var kind: Array = OTHERS[kinds.pop_at(int(rng.random() * kinds.size()))]
			m.name = kind[0]
			m.colour = kind[1]
			m.size = lerpf(0.55, 0.85, rng.random())
		m.cycle = lerpf(CYCLES[k][0], CYCLES[k][1], rng.random())
		m.far = pow(m.cycle / MONTH, 2.0 / 3.0)
		m.bent = BENT * rng.random()
		m.near_at = m.cycle * rng.random()
		m.new_at = m.cycle * rng.random() if k else NEW
		m.tilt = lerpf(3.0, 14.0, rng.random())
		m.node = m.cycle * rng.random()
		moons.append(m)
	var row: Array = AIRS[int(rng.random() * AIRS.size())]
	var shift := (rng.random() - 0.5) * 0.04
	air = row[0]
	var turned := func(c: Color) -> Color: return Color.from_hsv(fposmod(c.h + shift, 1.0), c.s, c.v)
	day = turned.call(row[1])
	dusk = turned.call(row[2])
	night = turned.call(row[3])


## The latitude of a row of the map, see ``Climate.run``.
static func latitude(row: float, rows: int) -> float:
	return 75.0 - 150.0 * row / (rows - 1)


## How far the sky has turned since noon, as an angle. Day and night are not equally long, so it turns faster at night.
static func turned(minutes: float) -> float:
	var t := fposmod(minutes / 60.0 - RISE, 24.0)
	var long := SET - RISE
	return -90 + 180 * t / long if t < long else 90 + 180 * (t - long) / (24 - long)


## [direction, height] of what stands ``north`` degrees north of the equator of the sky, ``turn`` past its highest place.
static func _stands(turn: float, north: float, lat: float) -> Array:
	var h := deg_to_rad(turn)
	var d := deg_to_rad(north)
	var p := deg_to_rad(lat)
	return [fposmod(rad_to_deg(atan2(-cos(d) * sin(h), sin(d) * cos(p) - cos(d) * cos(h) * sin(p))), 360.0), rad_to_deg(asin(clampf(sin(p) * sin(d) + cos(p) * cos(d) * cos(h), -1, 1)))]


func sun(minutes: float, lat: float) -> Orb:
	var l := Orb.new()
	var at := _stands(turned(minutes), 0, lat)
	l.towards = at[0]
	l.height = at[1]
	return l


func moon(m: Moon, minutes: float, lat: float) -> Orb:
	var l := Orb.new()
	var days := minutes / DAY
	var mean := TAU * (days - m.near_at) / m.cycle
	var ahead := 2 * m.bent * sin(mean)                      # it runs faster where it is near
	l.moon = m
	l.age = fposmod((days - m.new_at) / m.cycle + ahead / TAU, 1.0)
	l.far = m.far * (1 - m.bent ** 2) / (1 + m.bent * cos(mean + ahead))
	l.size = m.size * m.far / l.far
	var at := _stands(turned(minutes) - 360 * l.age, m.tilt * sin(TAU * (days - m.node) / m.cycle), lat)
	l.towards = at[0]
	l.height = at[1]
	var s := sun(minutes, lat)
	var here := _way(l.towards, l.height)
	var gap := _way(s.towards, s.height)
	gap -= here * gap.dot(here)
	var a := deg_to_rad(l.towards)
	var right := Vector3(cos(a), -sin(a), 0)
	var side := Vector2(gap.dot(right), -gap.dot(right.cross(here)))
	l.sunward = side.normalized() if side.length() > 0.001 else Vector2.RIGHT
	return l


## All moons, the farthest first, as they have to be painted.
func lights(minutes: float, lat: float) -> Array[Orb]:
	var out: Array[Orb] = []
	for m in moons:
		out.push_front(moon(m, minutes, lat))
	return out


## East, north and up.
static func _way(towards: float, height: float) -> Vector3:
	var a := deg_to_rad(towards)
	var h := deg_to_rad(height)
	return Vector3(cos(h) * sin(a), cos(h) * cos(a), sin(h))


static func phase(age: float) -> String:
	return ["new", "a waxing crescent", "half and waxing", "nearly full", "full", "past full", "half and waning", "a waning crescent"][roundi(age * 8) % 8]


## What there is to say about the moons that are up.
func words(minutes: float, lat: float) -> String:
	var out := []
	for l in lights(minutes, lat):
		if l.height > 0 and l.lit() > 0.03:
			out.push_front("the %s stands in the %s, %s" % [l.moon.name, POINTS[roundi(l.towards / 45) % 8], phase(l.age)])
	return Words.upper("; ".join(out)) + "." if out else "No moon is up."


## What a world is told apart by, for whoever chooses one.
func about() -> String:
	var others := moons.slice(1).map(func(m: Moon) -> String: return "the %s (%d days)" % [m.name, roundi(m.cycle)])
	return "The sky is %s. The Silver Moon goes round in %d days%s." % [air, roundi(MONTH), ", " + " and ".join(others) + (" more slowly" if others else "") if others else ""]
