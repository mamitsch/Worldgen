class_name Rumour
extends RefCounted
## What people tell about the surroundings of a place in which a journey may begin. It hints at what is really there: the fiercest land nearby and who
## lives in it, or the nearest ruin. Only in the Godot game.
##
## Nothing is given in return for a hard beginning: what is stronger teaches more, see ``Rules.xp_share``.

const NEAR := 5                         # tiles: what people talk about
const AROUND := 2                       # tiles in which a new party moves in its first days
const FIERCE := 3                       # danger that makes people talk
const GRIM := 5
const SAID := [["{who} come closer every night from the {where}", "herds go missing in the {where}, and that it was {who}", "hunters in the {where} have found the tracks of {who}"],
	["nobody who went to the {where} has come back, and that {who} were heard there at night", "whoever goes to the {where} meets {who} sooner than people",
	"the guards bar the gate to the {where} at dusk, because of the {who}", "those who beat {who} in the {where} come home as heroes, and that few come home"]]


## Mean level of the creatures around a place.
static func strength(w: World, site: Records.Site) -> float:
	var sum := 0.0
	var n := 0
	for t: Vector2i in _land(w, site, AROUND):
		sum += w.f.wild_level[t.y * w.w + t.x]
		n += 1
	return sum / maxi(1, n)


static func _land(w: World, site: Records.Site, reach: int) -> Array:
	var out := []
	for y in range(maxi(0, site.y - reach), mini(w.h, site.y + reach + 1)):
		for x in range(site.x - reach, site.x + reach + 1):
			var t := Vector2i(posmod(x, w.w), y)
			if not w.f.ocean[t.y * w.w + t.x]:
				out.append(t)
	return out


static func _way(w: World, site: Records.Site, to: Vector2i) -> String:
	return QuestBook.COMPASS[posmod(roundi(atan2(to.y - site.y, Grid.wrap_delta(to.x - site.x, w.w, w.wrap)) / (PI / 4)), 8)]


static func _far(w: World, site: Records.Site, to: Vector2i) -> float:
	return Vector2(Grid.wrap_delta(to.x - site.x, w.w, w.wrap), to.y - site.y).length()


static func of(w: World, fauna: Fauna, site: Records.Site) -> String:
	var land := _land(w, site, NEAR).filter(func(t: Vector2i) -> bool: return w.f.danger[t.y * w.w + t.x] >= FIERCE)
	if land:
		# the fiercest that is not far: a level counts as much as a tile
		var t: Vector2i = Records.largest(land, func(o: Vector2i) -> float: return w.f.wild_level[o.y * w.w + o.x] - _far(w, site, o))
		var i := t.y * w.w + t.x
		var fierce := fauna.shares(i, w.f.wild_level[i], "land").filter(func(r: Array) -> bool: return not r[0].benign)
		if fierce:
			var said: Array = SAID[int(w.f.danger[i] >= GRIM)]
			return "They say that %s." % said[site.id % said.size()].format({"who": Words.plural(fierce[0][0].title.to_lower()), "where": _way(w, site, t)})
	var deep := w.sites.filter(func(s: Records.Site) -> bool: return s != site and Dungeons.has(s) and not s.stands() and _far(w, site, Vector2i(s.x, s.y)) <= NEAR)
	if deep:
		var s: Records.Site = Records.smallest(deep, func(o: Records.Site) -> float: return _far(w, site, Vector2i(o.x, o.y)))
		return "They say that a light burns at night in %s, where nobody lives any more." % s.name
	return "They say that nothing has happened there for years."
