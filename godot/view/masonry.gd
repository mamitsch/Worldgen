class_name Masonry
extends RefCounted
## How each people builds: halls of plaster and red timber under curved roofs of tile, tree houses, houses of rectangular blocks, mounds of earth,
## palisades. Everything is said in space and painted by one of ``Brushes``, so a house looks the same on the land, behind a fight and
## through the eyes of the party. What stands behind has to be painted first; a tower is painted from its foot to its top.
##
## A look is a dictionary: ``plaster``, ``timber``, ``roof``, ``plinth`` are colours, ``tiles`` what the roof is made of (tile, thatch, leaf, hide, shake),
## ``lift`` how far its corners sweep up and ``trim`` the colour of the beam below it.

const TIMBER := Color8(184, 104, 84)     # red lacquer that has seen some summers; true red is kept for fights
const DARK := Color8(118, 92, 78)
const PLASTER := Color8(252, 250, 246)
const BRICK := Color8(204, 206, 210)
const STONE := Color8(232, 229, 224)
const PAPER := Color8(252, 236, 190)
const TEAL := Color8(134, 172, 164)
const GOLD := Color8(232, 196, 116)
const LANTERN := Color8(222, 112, 82)
const INSIDE := Color8(112, 88, 78)
const THATCH := Color8(226, 204, 152)
const GREY := Color8(190, 200, 212)
const LEAVES := Color8(176, 204, 160)
const LINE := 0.09

## What the peoples have in common with the human towns and where they part from it. ``way``: who builds, see ``raise``.
const PEOPLES := {
	"dwarf": {"way": "blocks"}, "half_dwarf": {"way": "blocks"}, "gnome": {"way": "blocks", "stone": Color8(226, 222, 206)},
	"elf": {"way": "trees"}, "half_elf": {"way": "trees"}, "trynnie": {"way": "trees", "leaves": Color8(204, 208, 150)},
	"faerie": {"way": "trees", "leaves": Color8(240, 196, 204)},
	"kobold": {"way": "mound"}, "hobbit": {"way": "mound", "grass": Color8(198, 214, 158)}, "rattkin": {"way": "mound", "grass": Color8(214, 206, 170)},
	"goblin": {"way": "hides"}, "rapax": {"way": "hides", "roof": Color8(196, 150, 140)}, "gorn": {"way": "hides", "roof": Color8(184, 178, 186)},
	"dane": {"roof": Color8(232, 178, 156), "timber": Color8(164, 92, 82), "lift": 0.75},                                 # foxes: bold eaves
	"rawulf": {"roof": Color8(178, 162, 148), "timber": Color8(126, 98, 82), "plaster": Color8(226, 206, 182), "tiles": "shake", "lift": 0.2, "logs": true},      # wolves: logs
	"felpurr": {"roof": Color8(232, 200, 132), "timber": Color8(104, 84, 80), "trim": Color8(214, 150, 92)},               # tigers: ochre and black
	"dracon": {"roof": Color8(148, 194, 176), "timber": Color8(176, 112, 88), "trim": GOLD, "lift": 0.65, "base": 0.45},    # dragons: jade on terraces
	"helazoid": {"roof": Color8(158, 184, 208), "timber": Color8(132, 112, 112), "lift": 0.85, "tall": true},              # the Peng: high and slender
}

var b: Brushes.Slanted
var rnd := RandomNumberGenerator.new()
var size := Vector2.ZERO
var gate := Vector2.ZERO                # the middle of the door, on the rim of the ground plan
var face := 0
var joined := 0                         # sides at which a neighbour's house begins, see ``Layout.Structure.joined``
var look := {}


## One wall of a box: a place along it, a height and how far before it give a point.
class Flank:
	var a: Vector3
	var along: Vector3
	var n: Vector3
	var wide: float
	var id: int                           # as ``Layout.SIDES``

	func _init(id_: int, box: Rect2) -> void:
		id = id_
		n = Vector3(Layout.SIDES[id].x, Layout.SIDES[id].y, 0)
		along = Vector3(1, 0, 0) if id in [0, 3] else Vector3(0, 1, 0)
		wide = box.size.x if id in [0, 3] else box.size.y
		a = Vector3(box.end.x if id == 1 else box.position.x, box.end.y if id == 0 else box.position.y, 0)

	func p(u: float, z: float, out: float = 0.0) -> Vector3:
		return Vector3(a.x + along.x * u + n.x * out, a.y + along.y * u + n.y * out, z)

	func quad(u0: float, u1: float, z0: float, z1: float, out: float = 0.0) -> Array:
		return [p(u0, z0, out), p(u1, z0, out), p(u1, z1, out), p(u0, z1, out)]


func _init(brush: Brushes.Slanted, seed_: int) -> void:
	b = brush
	rnd.seed = seed_


## Paints a house that stands. Returns nothing; ``b.high`` is how high it is.
func raise(st: Layout.Structure) -> void:
	size = Vector2(st.box.size)
	gate = Vector2(st.door - st.box.position) + Vector2(0.5, 0.5) - Vector2(Layout.SIDES[st.face]) * 0.5
	face = st.face
	joined = st.joined
	var own: Dictionary = PEOPLES.get(st.site.race, {})
	look = {"plaster": PLASTER, "timber": TIMBER, "roof": GREY, "plinth": BRICK, "tiles": "tile", "lift": 0.42, "trim": TEAL}
	look.merge(own, true)
	if st.quarter:                                           # the quarter of the half peoples: poorer, or simply apart
		look = {"plaster": Color8(238, 232, 222), "timber": DARK, "roof": TownView._roof(st), "plinth": BRICK, "tiles": "tile", "lift": 0.25, "trim": Color8(190, 184, 176)}
	var way: String = look.get("way", "")
	if st.label == "burrow" and way == "":
		way = "mound"
	if way not in ["trees", "mound"] and not (way == "" and st.label in ["well", "granary", "shrine"] and st.role == ""):      # these lay one of their own
		_ground(Rect2(Vector2.ZERO, size))
	match way:
		"blocks": _blocks(st)
		"trees": _tree(st)
		"mound": _mound(st)
		"hides": _hides(st)
		_: _town(st)


# ------------------------------------------------------------ parts ----
static func _box(x: float, y: float, w: float, d: float) -> Rect2:
	return Rect2(x, y, w, d)


## The colour of a face by where it looks: the light comes from the south-west.
static func lit(c: Color, n: Vector3) -> Color:
	var d := 0.0
	if n.x > 0.5:
		d = 0.13
	elif n.y < -0.5:
		d = 0.16
	elif n.x < -0.5:
		d = 0.04
	return c.lerp(Color8(96, 98, 128), d)


## The sides of a box, those first that others may cover.
func _sides(box: Rect2) -> Array:
	return [3, 2, 0, 1].map(func(id: int) -> Flank: return Flank.new(id, box)).filter(func(s: Flank) -> bool: return b.sees(s.n))


## The shadow of a box on the ground.
func _ground(box: Rect2) -> void:
	var a := box.position
	var e := box.end
	b.patch([Vector3(a.x - 0.2, a.y + 0.2, 0), Vector3(e.x + 0.4, a.y + 0.2, 0), Vector3(e.x + 0.65, e.y + 0.45, 0), Vector3(a.x - 0.1, e.y + 0.5, 0)], Color8(84, 88, 112, 34))


func _round_ground(c: Vector2, r: float) -> void:
	b.patch(range(16).map(func(k: int) -> Vector3: return Vector3(c.x + 0.2 + cos(TAU * k / 16) * r, c.y + 0.2 + sin(TAU * k / 16) * r, 0)), Color8(84, 88, 112, 38))


func _frame(points: Array, n: Vector3, wide: float = LINE, dry: float = 0.05, alpha: float = 0.9) -> void:
	for k in range(points.size()):
		b.line([points[k], points[(k + 1) % points.size()]], n, wide, wide * 0.8, dry, InkMesh.SUMI, alpha)


## Joints of a wall of stone: rows ``tall`` high, blocks ``long`` wide. ``full``: how many of the joints are drawn.
func _joints(s: Flank, u0: float, u1: float, z0: float, z1: float, tall: float, long: float, full: float, colour: Color, out: float = 0.0, alpha: float = 0.42) -> void:
	var rows := maxi(1, roundi((z1 - z0) / tall))
	var step := (z1 - z0) / rows
	for r in range(rows):
		var low := z0 + r * step
		if r:
			b.line([s.p(u0, low, out + 0.01), s.p(u1, low, out + 0.01)], s.n, 0.05, 0.04, 0.2, InkMesh.SUMI, alpha)
		var u := u0 + long * (0.5 if r % 2 else 1.0)
		while u < u1 - 0.12:
			if rnd.randf() < full:
				b.line([s.p(u, low, out + 0.01), s.p(u, low + step, out + 0.01)], s.n, 0.05, 0.04, 0.1, InkMesh.SUMI, alpha)
			if rnd.randf() < 0.22:                           # a stone of another shade
				b.patch(s.quad(u + 0.03, minf(u1, u + long - 0.03), low + 0.03, low + step - 0.03, out + 0.006), lit(colour, s.n).darkened(rnd.randf_range(0.02, 0.09)))
			u += long


## A block of stone or a terrace of slabs from one height to another.
func _slab(box: Rect2, low: float, top: float, colour: Color, joints: bool = true) -> void:
	for s: Flank in _sides(box):
		b.patch(s.quad(0, s.wide, low, top), lit(colour, s.n))
		if joints and top - low > 0.2:
			_joints(s, 0, s.wide, low, top, 0.3, 0.7, 0.8, colour)
		_frame(s.quad(0, s.wide, low, top, 0.005), s.n, LINE * 0.8)
	var c := [Vector3(box.position.x, box.position.y, top), Vector3(box.end.x, box.position.y, top), Vector3(box.end.x, box.end.y, top), Vector3(box.position.x, box.end.y, top)]
	b.patch(c, colour.lightened(0.4))
	_frame(c, Vector3(0, 0, 1), LINE * 0.8)


## Steps up to a terrace at the side of the door.
func _steps(box: Rect2, top: float, wide: float = 1.2) -> void:
	var s := Flank.new(face, box)
	if not b.sees(s.n):
		return
	var u := _at_gate(s)
	var n := maxi(2, ceili(top / 0.16))
	var deep := minf(0.24, 0.9 / n)
	for k in range(n):                                       # the highest first; each lower one stands before it
		var z := top * (n - k - 0.5) / n
		var out := (k + 1) * deep
		var c := [s.p(u - wide / 2, z, out - deep), s.p(u + wide / 2, z, out - deep), s.p(u + wide / 2, z, out), s.p(u - wide / 2, z, out)]
		for e: float in [-1.0, 1.0]:
			var end := s.along * e
			if b.sees(end):
				b.patch([s.p(u + e * wide / 2, 0, out - deep), s.p(u + e * wide / 2, 0, out), s.p(u + e * wide / 2, z, out), s.p(u + e * wide / 2, z, out - deep)], lit(STONE, end))
		b.patch([s.p(u - wide / 2, 0, out), s.p(u + wide / 2, 0, out), c[2], c[3]], lit(STONE, s.n).darkened(0.05))
		b.patch(c, STONE.lightened(0.3))
		b.line([c[3], c[2]], Vector3(0, 0, 1), 0.06, 0.05, 0.05)


func _at_gate(s: Flank) -> float:
	var g := Vector3(gate.x, gate.y, 0) - s.a
	return clampf(g.dot(s.along), 0.62, maxf(0.62, s.wide - 0.62))


## A window of paper behind a lattice.
func _window(s: Flank, u: float, z: float, wide: float, tall: float, kind: int) -> void:
	var o := 0.02
	if kind == 2:                                            # round as the moon
		var c := s.p(u + wide / 2, z + tall / 2, o)
		var r := minf(wide, tall) / 2 * 1.12
		var rim := range(12).map(func(k: int) -> Vector3: return c + s.along * cos(TAU * k / 12) * r + Vector3(0, 0, sin(TAU * k / 12) * r))
		b.patch(rim, lit(PAPER, s.n))
		b.line(rim + [rim[0]], s.n, 0.075, 0.075)
		for x: float in [-0.4, 0.0, 0.4]:
			var h := sqrt(1 - x * x) * r
			b.line([c + s.along * x * r + Vector3(0, 0, h), c + s.along * x * r - Vector3(0, 0, h)], s.n, 0.035, 0.035, 0.0, look.timber.darkened(0.45))
			b.line([c + s.along * h + Vector3(0, 0, x * r), c - s.along * h + Vector3(0, 0, x * r)], s.n, 0.035, 0.035, 0.0, look.timber.darkened(0.45))
		return
	b.patch(s.quad(u, u + wide, z, z + tall, o), lit(PAPER, s.n))
	var wood: Color = look.timber.darkened(0.45)
	if kind == 1:                                            # lozenges
		for k in range(1, 4):
			var x := wide * k / 4
			b.line([s.p(u + x, z, o + 0.01), s.p(u, z + tall * k / 4, o + 0.01)], s.n, 0.035, 0.03, 0.0, wood)
			b.line([s.p(u + wide - x, z, o + 0.01), s.p(u + wide, z + tall * k / 4, o + 0.01)], s.n, 0.035, 0.03, 0.0, wood)
			b.line([s.p(u + x, z + tall, o + 0.01), s.p(u + wide, z + tall * k / 4, o + 0.01)], s.n, 0.035, 0.03, 0.0, wood)
			b.line([s.p(u + wide - x, z + tall, o + 0.01), s.p(u, z + tall * k / 4, o + 0.01)], s.n, 0.035, 0.03, 0.0, wood)
	else:
		var n := maxi(2, roundi(wide / 0.17))
		for k in range(1, n):
			b.line([s.p(u + wide * k / n, z, o + 0.01), s.p(u + wide * k / n, z + tall, o + 0.01)], s.n, 0.035, 0.035, 0.0, wood)
		for share: float in [0.3, 0.72]:
			b.line([s.p(u, z + tall * share, o + 0.01), s.p(u + wide, z + tall * share, o + 0.01)], s.n, 0.035, 0.035, 0.0, wood)
	_frame(s.quad(u, u + wide, z, z + tall, o + 0.01), s.n, 0.065)
	b.line([s.p(u - 0.06, z - 0.03, o + 0.02), s.p(u + wide + 0.06, z - 0.03, o + 0.02)], s.n, 0.08, 0.07)


## A door of two wings in a red frame, with a strip of good wishes on each side.
func _door(s: Flank, u: float, z: float, tall: float, wishes: bool) -> void:
	var h := 0.44
	b.patch(s.quad(u - h, u + h, z, z + tall, 0.02), lit(look.timber.lerp(DARK, 0.4), s.n))
	for k: float in [-1.0, 1.0]:                             # panels, a lattice in the upper half
		b.patch(s.quad(u + k * 0.24 - 0.14, u + k * 0.24 + 0.14, z + tall * 0.5, z + tall * 0.9, 0.03), lit(PAPER, s.n))
		b.line([s.p(u + k * 0.24, z + tall * 0.5, 0.04), s.p(u + k * 0.24, z + tall * 0.9, 0.04)], s.n, 0.03, 0.03)
		b.line([s.p(u + k * 0.24 - 0.14, z + tall * 0.7, 0.04), s.p(u + k * 0.24 + 0.14, z + tall * 0.7, 0.04)], s.n, 0.03, 0.03)
		_frame(s.quad(u + k * 0.24 - 0.14, u + k * 0.24 + 0.14, z + tall * 0.1, z + tall * 0.4, 0.03), s.n, 0.035, 0.1, 0.7)
		if wishes:
			b.patch(s.quad(u + k * 0.62 - 0.09, u + k * 0.62 + 0.09, z + tall * 0.15, z + tall * 0.9, 0.025), lit(LANTERN, s.n))
			for j in range(4):
				b.line([s.p(u + k * 0.62 - 0.04, z + tall * (0.27 + 0.17 * j), 0.035), s.p(u + k * 0.62 + 0.05, z + tall * (0.29 + 0.17 * j), 0.035)], s.n, 0.05, 0.03)
	b.line([s.p(u, z, 0.04), s.p(u, z + tall, 0.04)], s.n, 0.05, 0.05)
	for k: float in [-1.0, 1.0]:
		b.line([s.p(u + k * h, z, 0.04), s.p(u + k * h, z + tall, 0.04)], s.n, LINE, LINE * 0.9)
	b.line([s.p(u - h - 0.1, z + tall, 0.05), s.p(u + h + 0.1, z + tall, 0.05)], s.n, LINE * 1.3, LINE * 1.2)


## A shop that is open to the street: a dark room, goods on a counter and an awning over it.
func _open_front(s: Flank, u: float, z: float, tall: float, cloth: Color) -> void:
	var from := 0.3
	var to := s.wide - 0.3
	b.patch(s.quad(from, to, z, z + tall, 0.02), lit(INSIDE, s.n))
	var k := from + 0.25
	while k < to - 0.3:                                      # shelves with jars and bales
		b.patch(s.quad(k, k + 0.28, z + tall * 0.62, z + tall * (0.76 + 0.06 * (rnd.randi() % 3)), 0.03), [PAPER, TEAL, LANTERN, GOLD, STONE][rnd.randi() % 5])
		k += rnd.randf_range(0.36, 0.5)
	b.line([s.p(from, z + tall * 0.6, 0.03), s.p(to, z + tall * 0.6, 0.03)], s.n, 0.05, 0.05)
	for part: Array in [[from + 0.1, u - 0.5], [u + 0.5, to - 0.1]]:
		if part[1] - part[0] > 0.4:
			b.patch(s.quad(part[0], part[1], z, z + 0.48, 0.04), lit(look.timber.lerp(DARK, 0.3), s.n))
			_frame(s.quad(part[0], part[1], z, z + 0.48, 0.05), s.n, 0.06)
			var g: float = part[0] + 0.16
			while g < part[1] - 0.05:
				b.dot(s.p(g, z + 0.55, 0.06), s.n, 0.1, [GOLD, LANTERN, Color8(176, 196, 140), Color8(206, 176, 150)][rnd.randi() % 4])
				g += 0.2
	for e: float in [from, to]:
		b.line([s.p(e, z, 0.05), s.p(e, z + tall, 0.05)], s.n, LINE * 1.2, LINE)
	_awning(s, from - 0.05, to + 0.05, z + tall + 0.02, 0.6, 0.32, cloth)


## Striped cloth that slopes away from a wall.
func _awning(s: Flank, from: float, to: float, z: float, out: float, drop: float, cloth: Color) -> void:
	var n := maxi(2, roundi((to - from) / 0.42))
	for k in range(n):
		var u0 := from + (to - from) * k / n
		var u1 := from + (to - from) * (k + 1) / n
		var c := cloth if k % 2 == 0 else Color8(250, 246, 236)
		b.patch([s.p(u0, z, 0.03), s.p(u1, z, 0.03), s.p(u1, z - drop, out), s.p(u0, z - drop, out)], lit(c, s.n))
		b.patch([s.p(u0, z - drop, out), s.p(u1, z - drop, out), s.p((u0 + u1) / 2, z - drop - 0.17, out)], lit(c, s.n).darkened(0.06))
		b.line([s.p(u0, z - drop, out + 0.01), s.p((u0 + u1) / 2, z - drop - 0.17, out + 0.01), s.p(u1, z - drop, out + 0.01)], s.n, 0.045, 0.04)
	b.line([s.p(from, z, 0.04), s.p(from, z - drop, out)], s.n, 0.055, 0.05)
	b.line([s.p(to, z, 0.04), s.p(to, z - drop, out)], s.n, 0.055, 0.05)
	b.line([s.p(from, z - drop, out), s.p(to, z - drop, out)], Vector3(0, 0, 1), 0.05, 0.05)


func _lantern(p: Vector3, r: float = 0.17) -> void:
	b.line([p + Vector3(0, 0, r * 2.1), p], Vector3(1, 1, 0), 0.035, 0.03)
	b.dot(p, Vector3(1, 1, 0), r * 1.24, InkMesh.SUMI)
	b.dot(p, Vector3(1, 1, 0), r, LANTERN)
	b.dot(p + Vector3(-0.03, 0.03, r * 0.2), Vector3(1, 1, 0), r * 0.5, Color8(250, 206, 130))
	b.line([p - Vector3(0, 0, r), p - Vector3(0, 0, r * 2)], Vector3(1, 1, 0), 0.05, 0.02, 0.0, GOLD.darkened(0.2))


## The walls of a storey: a plinth of brick, plaster between timbers, windows, a door, and the painted beam under the roof.
## ``more``: door ("wings", "open" or ""), windows (0 none, 1 some, 2 many), cloth.
func _storey(box: Rect2, low: float, top: float, more: Dictionary = {}) -> void:
	b.body(box, low, top)
	var tall := top - low
	var plinth: float = more.get("plinth", 0.3 if low < 1 else 0.0)
	for s: Flank in _sides(box):
		var plaster: Color = more.get("plaster", look.plaster)
		var flat: bool = (s.id == 2 and joined & 1) or (s.id == 1 and joined & 2) or (s.id == 3 and joined & 4) or (s.id == 0 and joined & 8)
		b.patch(s.quad(0, s.wide, low, top), lit(plaster, s.n))
		if flat and not b.whole:                             # a neighbour covers most of it
			_frame(s.quad(0, s.wide, low, top), s.n)
			continue
		if look.has("logs"):
			for k in range(1, int(tall / 0.2)):
				b.line([s.p(0, low + k * 0.2, 0.01), s.p(s.wide, low + k * 0.2, 0.01)], s.n, 0.06, 0.045, 0.15, look.timber.darkened(0.3), 0.75)
		if plinth > 0:
			b.patch(s.quad(0, s.wide, low, low + plinth, 0.01), lit(look.plinth, s.n))
			_joints(s, 0, s.wide, low, low + plinth, 0.15, 0.34, 0.75, look.plinth, 0.01)
			b.line([s.p(0, low + plinth, 0.02), s.p(s.wide, low + plinth, 0.02)], s.n, 0.05, 0.045)
		var beam := top - 0.2
		b.patch(s.quad(0, s.wide, beam, top, 0.015), lit(look.trim, s.n))
		var here: bool = s.id == face and more.get("door", "") != ""
		var u := _at_gate(s)
		var bays := maxi(1, roundi(s.wide / 1.25))
		if here and more.door == "open":
			_open_front(s, u, low, tall - 0.42, more.get("cloth", TEAL))
		else:
			if here:
				_door(s, u, low, minf(1.12, tall - 0.3), more.get("wishes", true))
			var kind: int = more.get("panes", 0)
			for k in range(bays):
				var wide := s.wide / bays
				var mid := (k + 0.5) * wide
				if (here and absf(mid - u) < 0.75 + wide * 0.3) or more.get("windows", 1) == 0 or (more.get("windows", 1) == 1 and bays > 2 and s.id in [1, 2] and k % 2 == 0):
					continue
				var pane := minf(0.78, wide - 0.36)
				var from := low + maxf(plinth + 0.12, tall * 0.34)
				if pane > 0.2 and beam - 0.12 - from > 0.2:
					_window(s, mid - pane / 2, from, pane, minf(0.66, beam - 0.12 - from), kind)
		for k in range(bays + 1):                            # timbers
			var x := clampf(s.wide * k / bays, 0.05, s.wide - 0.05)
			if here and absf(x - u) < 0.42:
				continue
			b.line([s.p(x, top, 0.03), s.p(x, low, 0.03)], s.n, 0.15, 0.14)
			b.line([s.p(x, top, 0.04), s.p(x, low, 0.04)], s.n, 0.085, 0.08, 0.0, lit(look.timber, s.n), 1.0)
		b.line([s.p(0, beam, 0.03), s.p(s.wide, beam, 0.03)], s.n, 0.055, 0.05)
		var x := 0.25
		while x < s.wide:                                    # brackets carry the eaves
			b.line([s.p(x, beam + 0.03, 0.04), s.p(x, top, 0.04)], s.n, 0.05, 0.11, 0.0, lit(GOLD, s.n).darkened(0.12), 1.0)
			x += 0.42
		b.line([s.p(0, low, 0.02), s.p(s.wide, low, 0.02)], s.n, LINE, LINE * 0.8, 0.04)


## Columns around a terrace or along one side, with a rail between them. ``rail``: how high it is.
func _colonnade(box: Rect2, low: float, top: float, sides: Array, rail: float = 0.0) -> void:
	for s: Flank in _sides(box):
		if s.id not in sides:
			continue
		var n := maxi(1, roundi(s.wide / 1.4))
		var u := _at_gate(s) if s.id == face else -9.0
		b.patch(s.quad(0, s.wide, top - 0.18, top), lit(look.trim, s.n))
		b.line([s.p(0, top - 0.18), s.p(s.wide, top - 0.18)], s.n, 0.055, 0.05)
		if rail > 0:
			for z: float in [low + rail, low + rail * 0.45]:
				var gap := 0.55 if low < 1 else 0.0
				for part: Array in ([[0.0, u - gap], [u + gap, s.wide]] if u > 0 and gap > 0 else [[0.0, s.wide]]):
					if part[1] - part[0] > 0.1:
						b.line([s.p(part[0], z, 0.02), s.p(part[1], z, 0.02)], s.n, 0.1, 0.09)
						b.line([s.p(part[0], z, 0.03), s.p(part[1], z, 0.03)], s.n, 0.05, 0.045, 0.0, look.timber, 1.0)
			var x := 0.2
			while x < s.wide:
				if absf(x - u) > 0.55 or low >= 1:
					b.line([s.p(x, low + rail, 0.02), s.p(x, low, 0.02)], s.n, 0.045, 0.04)
				x += 0.28
		for k in range(n + 1):
			var x := clampf(s.wide * k / n, 0.08, s.wide - 0.08)
			if u > 0 and low < 1 and absf(x - u) < 0.3:
				x = u - 0.62
			b.post([s.p(x, top - 0.02, -0.06), s.p(x, low, -0.06)], 0.075, 0.085, lit(look.timber, s.n))
			b.patch(s.quad(x - 0.13, x + 0.13, low, low + 0.09, 0.03), lit(STONE, s.n))


# ------------------------------------------------------------- roofs ----
## A roof over a box whose walls end at ``z``. ``how``: over (eaves), rise (of the ridge), hip (0: gables from the eaves up, 1: four slopes, between
## them gables over a hip), cut (up to which share it goes; the rest is a storey that stands on it), sag (1 straight), colour, tiles, lift, turn (0, 1: the
## ridge runs from west to east, or from north to south), wings (how far it reaches over its gables on both ends), ridge.
func _roof(box: Rect2, z: float, how: Dictionary) -> void:
	var east: bool = (box.size.x >= box.size.y) if not how.has("turn") else how.turn == 0
	var l := Vector3(1, 0, 0) if east else Vector3(0, 1, 0)
	var d := Vector3(0, 1, 0) if east else Vector3(1, 0, 0)
	var hl := (box.size.x if east else box.size.y) / 2
	var hd := (box.size.y if east else box.size.x) / 2
	var c := Vector3(box.get_center().x, box.get_center().y, 0)
	var over: float = how.get("over", 0.5)
	var rise: float = how.get("rise", hd * 0.8)
	var hip: float = how.get("hip", 0.0)
	var cut: float = how.get("cut", 1.0)
	var sag: float = how.get("sag", 0.55)
	var tiles: String = how.get("tiles", look.tiles)
	var colour: Color = how.get("colour", look.roof)
	var lift: float = how.get("lift", look.lift) * (1.0 if hip > 0 else 0.5)
	var wings: Array = how.get("wings", [over * 0.8, over * 0.8])
	var deep := hd + over
	if tiles == "thatch":
		sag = 1.15
		lift = 0.0
	b.body(box.grow(over * 0.3), z - 0.3, z + rise * minf(cut, 0.75))
	var ends := func(t: float) -> float: return (hl + over - minf(t, hip) * deep) if hip > 0 else hl
	var high := func(t: float) -> float: return z - 0.16 + rise * (sag * t + (1 - sag) * t * t)
	# a point on the slope at one side: how far along it, and how far up
	var on := func(side: float, x: float, t: float) -> Vector3:
		var e := absf(x) / maxf(0.01, hl + (over if hip > 0 else maxf(wings[0], wings[1])))
		var up := lift * pow(minf(1.0, e), 5) * (1 - t) * (1 - t) * (0.2 if side < 0 and x < 0 and not b.whole else 1.0)      # behind the ridge a corner would look like a horn
		return c + l * (x + signf(x) * up * 0.35) + d * side * (deep * (1 - t) + up * 0.35) + Vector3(0, 0, high.call(t) + up)
	var short := func(side: float, y: float, t: float) -> Vector3:      # on the hip at an end
		var e := absf(y) / deep
		var up := lift * pow(minf(1.0, e), 5) * (1 - t) * (1 - t) * (0.2 if side < 0 and y < 0 and not b.whole else 1.0)
		return c + l * side * (ends.call(t) + up * 0.35) + d * (y + signf(y) * up * 0.35) + Vector3(0, 0, high.call(t) + up)
	var slope := Vector3(0, 0, deep).normalized()
	for side: float in [-1.0, 1.0]:
		var n := (d * side * rise + Vector3(0, 0, deep)).normalized()
		if side > 0:                                         # between the slopes: the ends
			for e: float in [-1.0, 1.0]:
				if hip > 0:
					_slope(func(v: float, t: float) -> Vector3: return short.call(e, v * deep * (1 - t), t), (l * e * rise + Vector3(0, 0, deep)).normalized(), minf(hip, cut), deep * 2, colour, tiles, true)
				if hip < 1 and cut >= 1:
					_gable(on, ends, high, e, hip, hl, hd, deep, l, d, c, z, wings[0 if e < 0 else 1], colour, how.get("face", look.plaster))
		var from: float = -wings[0] if hip <= 0 else 0.0
		var to: float = wings[1] if hip <= 0 else 0.0
		_slope(func(v: float, t: float) -> Vector3: return on.call(side, lerpf(-ends.call(t) + from, ends.call(t) + to, (v + 1) / 2), t), n, cut, hl * 2 + (over * 2 if hip > 0 else wings[0] + wings[1]), colour, tiles, true)
	if cut < 1:
		return
	var a: float = ends.call(1.0)
	var r0: Vector3 = c - l * (a + (wings[0] if hip <= 0 else 0.0)) + Vector3(0, 0, high.call(1.0))
	var r1: Vector3 = c + l * (a + (wings[1] if hip <= 0 else 0.0)) + Vector3(0, 0, high.call(1.0))
	if how.get("ridge", true) and tiles in ["tile", "shake"]:
		_ridge(r0, r1, d, colour)


## One slope as a net of washes with its rows of tiles. ``on``: from -1 to 1 along it and 0 to 1 up it.
func _slope(on: Callable, n: Vector3, cut: float, wide: float, colour: Color, tiles: String, eaves: bool) -> void:
	var shade := lit(colour, Vector3(n.x, n.y, 0).normalized() if absf(n.z) < 0.98 else n)
	var seen := b.sees(n)
	var across := [-1.0, -0.86, -0.6, 0.0, 0.6, 0.86, 1.0]
	var up := [0.0, 0.3, 0.6, 1.0].map(func(t: float) -> float: return t * cut)
	var grid := up.map(func(t: float) -> Array: return across.map(func(v: float) -> Vector3: return on.call(v, t)))
	if b.whole and eaves:                                    # from below one sees its boards
		for k in range(across.size() - 1):
			b.patch([grid[0][k] - Vector3(0, 0, 0.05), grid[0][k + 1] - Vector3(0, 0, 0.05), grid[1][k + 1] - Vector3(0, 0, 0.05), grid[1][k] - Vector3(0, 0, 0.05)], look.timber.lerp(DARK, 0.6))
	var patchy := rnd.randf() * 6
	for j in range(up.size() - 1):
		for k in range(across.size() - 1):
			var tone := func(jj: int, kk: int) -> Color:      # darker to the ridge, light where the wash has run
				return shade.darkened(0.10 * jj / 3.0).lightened(0.22 * maxf(0, sin(patchy + kk * 1.9 + jj * 2.3)))
			b.patch([grid[j][k], grid[j][k + 1], grid[j + 1][k + 1], grid[j + 1][k]], [tone.call(j, k), tone.call(j, k + 1), tone.call(j + 1, k + 1), tone.call(j + 1, k)])
	if not seen and not b.whole:
		b.line(grid.map(func(row: Array) -> Vector3: return row[0]), n, LINE, LINE * 0.8)
		b.line(grid.map(func(row: Array) -> Vector3: return row[-1]), n, LINE, LINE * 0.8)
		return
	var ink := InkMesh.SUMI
	match tiles:
		"thatch", "leaf", "hide":
			var many := int(wide * (7 if tiles != "hide" else 2))
			for _k in range(many):
				var v := rnd.randf_range(-0.97, 0.97)
				var t := rnd.randf_range(0.12, 1.0) * cut
				var low := maxf(0.0, t - rnd.randf_range(0.12, 0.3) * cut)
				b.line([on.call(v, t), on.call(v + rnd.randf_range(-0.02, 0.02), low)], n, 0.06, 0.03, 0.1, shade.darkened(0.42), 0.65)
			if tiles == "thatch":
				for t: float in [0.33 * cut, 0.68 * cut]:       # held down by poles
					b.line([-1.0, -0.5, 0.0, 0.5, 1.0].map(func(v: float) -> Vector3: return on.call(v, t)), n, 0.06, 0.05, 0.25, DARK, 0.7)
		"shake":
			for r in range(1, 5):
				b.line([-1.0, -0.5, 0.0, 0.5, 1.0].map(func(v: float) -> Vector3: return on.call(v, cut * r / 5)), n, 0.05, 0.045, 0.25, ink, 0.55)
				var v := -1.0 + rnd.randf() * 0.3 / wide
				while v < 1:
					b.line([on.call(v, cut * r / 5), on.call(v, cut * (r - 0.9) / 5)], n, 0.05, 0.035, 0.1, ink, 0.5)
					v += rnd.randf_range(0.5, 0.9) / wide * 2
		_:
			var rows := maxi(4, roundi(wide / 0.3))
			for k in range(1, rows):
				var v := -1 + 2.0 * k / rows
				b.line([on.call(v, 0.0), on.call(v, 0.35 * cut), on.call(v, 0.7 * cut), on.call(v, 0.98 * cut)], n, 0.075, 0.05, 0.1, shade.darkened(0.5), 0.55)
				b.dot(on.call(v, 0.0) - Vector3(0, 0, 0.05), n, 0.075, shade.darkened(0.3))      # the round end of each row
	var rim := across.map(func(v: float) -> Vector3: return on.call(v, 0.0))
	var below := rim.duplicate()
	below.reverse()
	var thick := 0.2 if tiles == "thatch" else 0.1
	for k in range(across.size() - 1):                       # the edge of the eaves
		b.patch([rim[k], rim[k + 1], rim[k + 1] - Vector3(0, 0, thick), rim[k] - Vector3(0, 0, thick)], shade.darkened(0.3))
	b.line(rim, n, LINE * 0.9, LINE * 0.8)
	b.line(rim.map(func(p: Vector3) -> Vector3: return p - Vector3(0, 0, thick)), n, LINE * 0.9, LINE * 0.8)
	for k: int in [0, -1]:                                   # the ridges that run down to the corners
		var hipline := grid.map(func(row: Array) -> Vector3: return row[k] + Vector3(0, 0, 0.03))
		hipline.reverse()
		b.line(hipline, n, LINE * 1.5, LINE * 1.4)
		b.line(hipline, n, LINE * 0.75, LINE * 0.7, 0.0, shade.darkened(0.22), 1.0)


## The wall below the end of a roof, its boards and the edge of the slope that reaches over it.
func _gable(on: Callable, ends: Callable, high: Callable, e: float, hip: float, hl: float, hd: float, deep: float, l: Vector3, d: Vector3, c: Vector3, z: float, wing: float, colour: Color, plaster: Color) -> void:
	var n := l * e
	var x: float = (ends.call(1.0) - 0.03) if hip > 0 else hl
	var first := maxf(hip, 1 - hd / deep)
	var steps := [first, lerpf(first, 1, 0.35), lerpf(first, 1, 0.7), 1.0]
	if b.sees(n):
		var foot := c + l * e * x + Vector3(0, 0, high.call(hip) if hip > 0 else z)
		var left := steps.map(func(t: float) -> Vector3: return c + l * e * x - d * deep * (1 - t) + Vector3(0, 0, high.call(t) - 0.03))
		var right := steps.map(func(t: float) -> Vector3: return c + l * e * x + d * deep * (1 - t) + Vector3(0, 0, high.call(t) - 0.03))
		var tone := lit(plaster if hip <= 0 else look.timber.lightened(0.25), n)
		if hip <= 0:
			b.patch([foot - d * hd, foot + d * hd, right[0], left[0]], tone)
		for k in range(3):
			b.patch([left[k], right[k], right[k + 1], left[k + 1]], tone)
		if hip > 0:                                          # boards
			for k in range(-2, 3):
				var y := k * deep * (1 - first) / 3.0
				b.line([foot + d * y + n * 0.01, Vector3(foot.x, foot.y, lerpf(foot.z, high.call(1.0), 1 - absf(k) / 3.0) - 0.1) + d * y + n * 0.01], n, 0.05, 0.04)
		else:
			b.line([foot - d * hd + n * 0.01, foot + d * hd + n * 0.01], n, 0.07, 0.06)
			b.line([foot + n * 0.01, right[3] + n * 0.01], n, 0.12, 0.1)
			b.line([foot + n * 0.02, right[3] + n * 0.02], n, 0.065, 0.055, 0.0, lit(look.timber, n), 1.0)
		var tip: Vector3 = right[3]                          # an ornament hangs from the ridge
		b.patch([tip + n * 0.03, tip + d * 0.13 - Vector3(0, 0, 0.2) + n * 0.03, tip - Vector3(0, 0, 0.42) + n * 0.03, tip - d * 0.13 - Vector3(0, 0, 0.2) + n * 0.03], GOLD)
	if not b.sees(n) and not b.whole:
		return
	if hip <= 0 and wing > 0.05:                              # the far slope reaches over the gable; so do the boards along its edge
		var ts := [0.0, 0.33, 0.66, 1.0]
		for k in range(3):
			b.patch([on.call(-1.0, e * hl, ts[k]), on.call(-1.0, e * (hl + wing), ts[k]), on.call(-1.0, e * (hl + wing), ts[k + 1]), on.call(-1.0, e * hl, ts[k + 1])], lit(colour, -d))
	for side: float in [-1.0, 1.0]:
		var ts := [maxf(hip, 0.0), lerpf(hip, 1, 0.33), lerpf(hip, 1, 0.66), 1.0]
		var edge := ts.map(func(t: float) -> Vector3: return on.call(side, e * (ends.call(1.0) if hip > 0 else hl + wing), t) + n * 0.02)
		for k in range(3):
			b.patch([edge[k], edge[k + 1], edge[k + 1] - Vector3(0, 0, 0.17), edge[k] - Vector3(0, 0, 0.17)], lit(look.timber, n))
		b.line(edge, n, LINE * 1.4, LINE * 1.2)
		b.line(edge.map(func(p: Vector3) -> Vector3: return p - Vector3(0, 0, 0.17)), n, 0.06, 0.05)


## The crest of a roof: a low wall of tiles whose ends curl up.
func _ridge(a: Vector3, to: Vector3, across: Vector3, colour: Color) -> void:
	var dark := colour.darkened(0.26)
	var way := (to - a).normalized() if a.distance_to(to) > 0.05 else Vector3.ZERO
	var tall := 0.2
	if way == Vector3.ZERO:                                  # all slopes meet in a point: a knob
		b.post([a, a + Vector3(0, 0, 0.3)], 0.12, 0.07, dark)
		b.dot(a + Vector3(0, 0, 0.4), across, 0.19, InkMesh.SUMI)
		b.dot(a + Vector3(0, 0, 0.4), across, 0.14, GOLD)
		return
	var low := [a - Vector3(0, 0, 0.04), a.lerp(to, 0.2) - Vector3(0, 0, 0.05), a.lerp(to, 0.8) - Vector3(0, 0, 0.05), to - Vector3(0, 0, 0.04)]
	var crest := [a - way * 0.06 + Vector3(0, 0, tall + 0.12), a.lerp(to, 0.2) + Vector3(0, 0, tall - 0.03), a.lerp(to, 0.8) + Vector3(0, 0, tall - 0.03), to + way * 0.06 + Vector3(0, 0, tall + 0.12)]
	for side: float in ([-1.0, 1.0] if b.whole else [1.0]):
		for k in range(3):
			b.patch([low[k] + across * side * 0.06, low[k + 1] + across * side * 0.06, crest[k + 1] + across * side * 0.06, crest[k] + across * side * 0.06], dark)
		b.line(crest.map(func(p: Vector3) -> Vector3: return p + across * side * 0.065), across * side, LINE * 1.2, LINE * 1.1)
		b.line(low.map(func(p: Vector3) -> Vector3: return p + across * side * 0.065), across * side, LINE * 0.8, LINE * 0.7)
	for e: Array in [[a, -way], [to, way]]:                  # dragon tails
		var p: Vector3 = e[0]
		var w: Vector3 = e[1]
		b.post([p + Vector3(0, 0, 0.02), p + w * 0.1 + Vector3(0, 0, 0.26), p - w * 0.02 + Vector3(0, 0, 0.46), p - w * 0.15 + Vector3(0, 0, 0.42)], 0.07, 0.025, dark)


# ------------------------------------------------ towns of plaster and tile ----
func _joined_wings(east: bool, over: float) -> Array:
	return [0.0 if joined & (1 if east else 4) else over, 0.0 if joined & (2 if east else 8) else over]


## How the ridge has to run so that houses of a row share it.
func _turn(box: Rect2) -> int:
	return 0 if joined & 3 else 1 if joined & 12 else 0 if box.size.x >= box.size.y else 1


func _town(st: Layout.Structure) -> void:
	var all := Rect2(Vector2.ZERO, size)
	var rich: bool = st.site.rank in ["city", "town"] or st.site.kind == "stronghold"
	var role := st.role.get_slice("_", 0)
	if minf(size.x, size.y) >= 10:
		if st.label == "market":
			return _market()
		if st.label == "meeting hall":
			return _court(st)
		return _palace(st)
	if role == "temple":
		return _temple()
	if role == "inn":
		return _inn()
	if role == "shop":
		return _shop(st, rich)
	match st.label:
		"well":
			return _well()
		"shrine", "reliquary":
			return _shrine()
		"temple", "cloister", "sanctum":
			return _temple()
		"crypt", "royal tomb":
			return _tomb()
		"library", "archive", "meeting hall", "refectory", "treasury":
			return _study()
		"barn", "storehouse", "granary", "ore store", "press house":
			return _store(st, rich)
		"workshop", "forge", "smelter", "shaft head", "gallery":
			return _works(st)
	_home(all, st, rich)


## A home. Its kind follows from the place it stands at.
func _home(all: Rect2, st: Layout.Structure, rich: bool) -> void:
	var turn := _turn(all)
	var east := turn == 0
	var kind := rnd.randi() % 6
	var panes := rnd.randi() % 3
	if look.get("tall", false) and kind < 3:
		kind = 3
	var plain: bool = look.tiles == "tile"
	if not rich and plain and rnd.randf() < 0.6:              # in the country most roofs are of straw
		_storey(all.grow(-0.12) if not joined else all, 0.0, 1.45, {"door": "wings", "panes": panes, "plaster": Color8(244, 230, 206), "wishes": rnd.randf() < 0.5})
		_roof(all, 1.5, {"over": 0.42, "rise": minf(size.x if not east else size.y, 5.0) * 0.36, "tiles": "thatch", "colour": THATCH.lerp(Color8(206, 190, 160), rnd.randf() * 0.6), "turn": turn, "wings": _joined_wings(east, 0.35)})
		return
	var tone: Color = look.roof.lerp([Color8(172, 186, 206), Color8(204, 202, 198), Color8(182, 204, 202), Color8(216, 196, 188)][rnd.randi() % 4], 0.5 if plain else 0.15)
	var base: float = look.get("base", 0.0)
	if base > 0:
		_slab(all, 0, base, STONE)
	var deep := size.y if east else size.x
	if kind == 3 and (rich or look.get("tall", false)) and not joined:
		# two storeys: the upper one stands back behind its own eaves
		var tall: float = base + (1.75 if look.get("tall", false) else 1.5)
		_storey(all.grow(-0.15), base, tall, {"door": "wings", "panes": panes})
		var up := all.grow(-0.75)
		_roof(all.grow(-0.15), tall, {"over": 0.5, "rise": _rise_for(all.grow(-0.15), 0.5, 0.6, 0.4), "cut": _cut_for(all.grow(-0.15), 0.5, 0.6), "hip": 1.0, "colour": tone})
		_storey(up, tall + 0.24, tall + 1.35, {"panes": 1, "windows": 2, "plinth": 0.0})
		_roof(up, tall + 1.35, {"over": 0.55, "rise": minf(up.size.x, up.size.y) * 0.56, "hip": 0.5, "colour": tone})
	elif kind == 3 and rich:                                  # in a row it keeps to the wall of its neighbour
		_storey(all, base, base + 1.5, {"door": "wings", "panes": panes})
		_storey(all, base + 1.5, base + 2.55, {"panes": 1, "windows": 2, "plinth": 0.0})
		_roof(all, base + 2.55, {"over": 0.42, "rise": deep * 0.36, "colour": tone, "turn": turn, "wings": _joined_wings(east, 0.38)})
	elif kind in [1, 4] and plain:
		# white walls with stepped heads between which the roof lies
		_storey(all, base, base + 1.6, {"door": "wings", "panes": panes, "windows": 1})
		_roof(all, base + 1.6, {"over": 0.34, "rise": deep * 0.36, "colour": tone, "turn": turn, "wings": [0.0, 0.0], "lift": 0.0})
		for e in range(2):
			if not joined & ([1, 2] if east else [4, 8])[e]:
				_stepped_gable(all, east, e == 1, base + 1.6, deep, tone)
	elif kind == 2 and not joined and face in [0, 1]:
		# a porch before the door
		var back := all
		back.size[1 - face] -= 0.95
		_slab(all, 0, base + 0.16, STONE, false)
		_storey(back, base + 0.16, base + 1.72, {"door": "wings", "panes": panes, "windows": 2})
		_colonnade(all.grow(-0.06), base + 0.16, base + 1.72, [face], 0.42)
		_roof(all, base + 1.72, {"over": 0.42, "rise": deep * 0.42, "hip": 0.45, "colour": tone, "turn": turn})
	else:
		var hip: float = 0.0 if joined or kind % 2 == 0 else 0.5
		_storey(all.grow(-0.1) if not joined else all, base, base + 1.6, {"door": "wings", "panes": panes})
		_roof(all, base + 1.6, {"over": 0.42, "rise": deep * 0.42, "hip": hip, "colour": tone, "turn": turn, "wings": _joined_wings(east, 0.38)})
	if rnd.randf() < 0.4 and face in [0, 1] and kind != 2:
		_lantern(Flank.new(face, all).p(_at_gate(Flank.new(face, all)) + 0.72, base + 1.2, 0.35), 0.14)


## For the roof below an upper storey that stands ``back`` from its walls: the share of the whole roof that shows, and how high the ridge would be
## for this part to rise by ``by``.
static func _cut_for(box: Rect2, over: float, back: float) -> float:
	return (over + back) / (minf(box.size.x, box.size.y) / 2 + over)


static func _rise_for(box: Rect2, over: float, back: float, by: float) -> float:
	var t := _cut_for(box, over, back)
	return by / (0.55 * t + 0.45 * t * t)


## A wall that rises in steps above the end of a roof, white with a cap of dark tiles.
func _stepped_gable(all: Rect2, east: bool, far: bool, z: float, deep: float, tone: Color) -> void:
	var s := Flank.new((1 if far else 2) if east else (0 if far else 3), all)
	var top := z + deep * 0.36
	var parts := [[0.0, 0.24, z + 0.32], [0.24, 0.76, top + 0.22], [0.76, 1.0, z + 0.32]] if deep < 5.5 else [[0.0, 0.17, z + 0.25], [0.17, 0.36, z + deep * 0.17 + 0.24], [0.36, 0.64, top + 0.3], [0.64, 0.83, z + deep * 0.17 + 0.24], [0.83, 1.0, z + 0.25]]
	for p: Array in parts:
		var u0: float = p[0] * s.wide
		var u1: float = p[1] * s.wide
		var high: float = p[2]
		var thick := -0.24
		var white := lit(look.plaster, s.n)
		for back: float in ([thick, 0.0] if b.whole or not b.sees(s.n) else [0.0]):
			b.patch(s.quad(u0, u1, z - 0.25, high, back), white if b.sees(s.n) else look.plaster)
			b.line([s.p(u0, high, back), s.p(u0, z - 0.05, back)], s.n, 0.05, 0.045)
			b.line([s.p(u1, high, back), s.p(u1, z - 0.05, back)], s.n, 0.05, 0.045)
		var end := s.along
		if b.sees(end):
			b.patch([s.p(u1, z, thick), s.p(u1, z, 0), s.p(u1, high, 0), s.p(u1, high, thick)], lit(look.plaster, end))
		# the cap: a little roof of its own
		var o := 0.1
		var ridge := [s.p(u0 - o, high + 0.2, thick / 2), s.p(u1 + o, high + 0.2, thick / 2)]
		for side: float in ([thick - o, o] if s.id in [0, 1] else [o, thick - o]):
			var rim := [s.p(u0 - o, high, side), s.p(u1 + o, high, side)]
			b.patch([rim[0], rim[1], ridge[1], ridge[0]], tone.darkened(0.2 if side > 0 else 0.3))
			b.line([rim[0] - Vector3(0, 0, 0.02), rim[1] - Vector3(0, 0, 0.02)], s.n, 0.075, 0.065)
			var x := u0
			while x < u1:
				b.line([s.p(x, high + 0.18, thick / 2 + signf(side) * 0.03), s.p(x, high, side)], Vector3(0, 0, 1), 0.04, 0.04, 0.0, InkMesh.SUMI, 0.5)
				x += 0.22
		b.line([ridge[0] + Vector3(0, 0, 0.08) - s.along * 0.06, ridge[0].lerp(ridge[1], 0.25), ridge[0].lerp(ridge[1], 0.75), ridge[1] + Vector3(0, 0, 0.08) + s.along * 0.06], Vector3(0, 0, 1), LINE * 1.2, LINE * 1.2)


const CLOTHS := {"general": Color8(150, 184, 204), "weapons": Color8(186, 160, 150), "armor": Color8(172, 176, 194), "alchemist": Color8(168, 200, 152),
	"fletcher": Color8(214, 190, 140), "magic": Color8(192, 170, 208), "quarter": Color8(190, 184, 176)}


func _shop(st: Layout.Structure, rich: bool) -> void:
	var all := Rect2(Vector2.ZERO, size)
	var turn := _turn(all)
	var cloth: Color = CLOTHS.get(st.role.get_slice("_", 1), TEAL)
	var tone: Color = look.roof.lerp(cloth, 0.45)
	var deep := size.y if turn == 0 else size.x
	var low := all.grow(-0.12) if not joined else all
	var top := 1.65
	_storey(low, 0, top, {"door": "open", "windows": 1, "cloth": cloth})
	if rich and not joined:
		_roof(low, top, {"over": 0.45, "rise": _rise_for(low, 0.45, 0.55, 0.36), "cut": _cut_for(low, 0.45, 0.55), "hip": 1.0, "colour": tone})
		var up := low.grow(-0.55)
		_storey(up, top + 0.22, top + 1.25, {"panes": 1, "windows": 2, "plinth": 0.0})
		_roof(up, top + 1.25, {"over": 0.5, "rise": minf(up.size.x, up.size.y) * 0.56, "hip": 0.5, "colour": tone})
	else:
		_roof(all, top, {"over": 0.42, "rise": deep * 0.42, "colour": tone, "turn": turn, "wings": _joined_wings(turn == 0, 0.38)})
	_banner(st.role, cloth)


## The sign of a house on a flag that hangs from a pole beside its door, high enough to be seen over the roofs before it.
func _banner(role: String, cloth: Color) -> void:
	var shown: int = face if face in [0, 1] else 0             # a door that looks away still shows its flag
	var s := Flank.new(shown, Rect2(Vector2.ZERO, size))
	var u := clampf(_at_gate(s) + 1.7, 0.3, s.wide - 0.15) if shown == face else 0.4
	if u - _at_gate(s) < 1.0 and shown == face:
		u = maxf(0.15, _at_gate(s) - 1.7)
	var foot := s.p(u, 0, 0.42)
	var top := 3.3
	b.post([foot + Vector3(0, 0, top + 0.25), foot], 0.05, 0.06, DARK)
	b.dot(foot + Vector3(0, 0, top + 0.32), s.n, 0.11, GOLD)
	var way := Vector3(0.7, -0.7, 0) if not b.whole else s.along      # it turns so that one can read it
	if b is Brushes.Facing:
		way = Vector3(1, 0, 0)
	var arm := foot + Vector3(0, 0, top)
	b.line([arm - way * 0.08, arm + way * 1.12], s.n, 0.09, 0.07)
	var c := [arm + way * 0.05, arm + way * 1.05, arm + way * 1.05 - Vector3(0, 0, 1.5), arm + way * 0.55 - Vector3(0, 0, 1.32), arm + way * 0.05 - Vector3(0, 0, 1.5)]
	b.patch([c[0], c[1], c[2], c[3]], cloth.lightened(0.35))
	b.patch([c[0], c[3], c[4]], cloth.lightened(0.35))
	for k in range(5):
		b.line([c[k], c[(k + 1) % 5]], way.cross(Vector3(0, 0, 1)), 0.06, 0.05)
	b.line([c[0] - Vector3(0, 0, 0.09), c[1] - Vector3(0, 0, 0.09)], way.cross(Vector3(0, 0, 1)), 0.1, 0.1, 0.0, cloth.darkened(0.25), 1.0)
	b.icon("sign/" + role, arm + way * 0.55 - Vector3(0, 0, 0.72) - way.cross(Vector3(0, 0, 1)) * 0.02, 0.98)


## An inn: a hall with a gallery around its upper floor and many lanterns.
func _inn() -> void:
	var all := Rect2(Vector2.ZERO, size)
	var tone: Color = look.roof.lerp(Color8(232, 172, 144), 0.7)
	var turn := _turn(all)
	if joined:
		_storey(all, 0, 1.6, {"door": "wings", "windows": 2})
		_storey(all, 1.6, 2.75, {"windows": 2, "panes": 1, "plinth": 0.0})
		_roof(all, 2.75, {"over": 0.45, "rise": (size.y if turn == 0 else size.x) * 0.4, "colour": tone, "turn": turn, "wings": _joined_wings(turn == 0, 0.4)})
	else:
		_slab(all, 0, 0.14, STONE, false)
		var low := all.grow(-0.2)
		_storey(low, 0.14, 1.7, {"door": "wings", "windows": 2})
		_roof(low, 1.7, {"over": 0.5, "rise": _rise_for(low, 0.5, 0.35, 0.3), "cut": _cut_for(low, 0.5, 0.35), "hip": 1.0, "colour": tone})
		var up := low.grow(-0.75)
		_storey(up, 1.92, 3.0, {"windows": 2, "panes": 1, "plinth": 0.0})
		_colonnade(low.grow(-0.35), 1.94, 3.0, [0, 1, 2, 3], 0.36)
		_roof(low.grow(-0.35), 3.0, {"over": 0.5, "rise": minf(size.x, size.y) * 0.46, "hip": 0.5, "colour": tone})
	for s: Flank in _sides(all):
		if s.id in [0, 1, 2]:
			var n := maxi(2, roundi(s.wide / 1.4))
			for k in range(n):
				if s.id != face or absf((k + 0.5) * s.wide / n - _at_gate(s)) > 0.4:
					_lantern(s.p((k + 0.5) * s.wide / n, 1.24, 0.24), 0.15)
	_banner("inn", Color8(236, 170, 130))


func _pagoda(c: Vector2, wide: float, tiers: int, colour: Color) -> void:
	var z := 0.35
	_slab(_box(c.x - wide / 2 - 0.2, c.y - wide / 2 - 0.2, wide + 0.4, wide + 0.4), 0, z, STONE)
	var w := wide
	for k in range(tiers):
		var tall := 1.15 if k == 0 else 0.86
		var box := _box(c.x - w / 2, c.y - w / 2, w, w)
		_storey(box, z, z + tall, {"windows": 2, "panes": 2 if k % 2 == 0 else 1, "plinth": 0.0, "door": "wings" if k == 0 and w > 1.6 else "", "wishes": false})
		var next := w * 0.84
		if k == tiers - 1:
			_roof(box, z + tall, {"over": 0.36, "rise": w * 0.72, "hip": 1.0, "colour": colour, "lift": 0.36, "sag": 0.35})
			z += tall + w * 0.72 - 0.16
		else:
			_roof(box, z + tall, {"over": 0.36, "rise": _rise_for(box, 0.36, (w - next) / 2, 0.32), "cut": _cut_for(box, 0.36, (w - next) / 2), "hip": 1.0, "colour": colour, "lift": 0.4})
			z += tall + 0.12
		w = next
	var tip := Vector3(c.x, c.y, z)
	b.post([tip, tip + Vector3(0, 0, 1.0)], 0.06, 0.02, GOLD)
	for k in range(4):
		b.dot(tip + Vector3(0, 0, 0.35 + 0.16 * k), Vector3(1, 1, 0), 0.15 - 0.025 * k, InkMesh.SUMI)
		b.dot(tip + Vector3(0, 0, 0.35 + 0.16 * k), Vector3(1, 1, 0), 0.115 - 0.025 * k, GOLD)


## A temple: a hall with golden tiles, and a pagoda at its side.
func _temple() -> void:
	var gold := Color8(244, 218, 154)
	var all := Rect2(Vector2.ZERO, size)
	var wide := 2.0
	var hall := _box(wide + 0.45, 0.1, size.x - wide - 0.55, size.y - 0.2)
	var aside := Vector2(wide / 2 + 0.15, size.y * 0.42)
	if size.y > size.x or size.x < 5:                        # beside it there is no room: behind it
		hall = _box(0.1, wide + 0.3, size.x - 0.2, size.y - wide - 0.4)
		aside = Vector2(size.x * 0.42, wide / 2 + 0.1)
	if hall.size.x < 2.2 or hall.size.y < 2.2:
		hall = all.grow(-0.2)
		aside = Vector2.ZERO
	if aside:
		_pagoda(aside, wide * 0.82, 4, gold)
	_slab(hall, 0, 0.32, STONE)
	_steps(hall, 0.32)
	var in_ := hall.grow(-0.55)
	_storey(in_, 0.32, 1.85, {"door": "wings", "windows": 2, "panes": 1, "wishes": false})
	_colonnade(hall.grow(-0.12), 0.32, 1.85, [0, 1, 2, 3])
	_roof(hall.grow(-0.12), 1.85, {"over": 0.45, "rise": _rise_for(hall.grow(-0.12), 0.45, 0.5, 0.36), "cut": _cut_for(hall.grow(-0.12), 0.45, 0.5), "hip": 1.0, "colour": gold, "lift": 0.6})
	var up := hall.grow(-0.62)
	_storey(up, 2.05, 2.65, {"windows": 0, "plinth": 0.0, "plaster": look.timber.lightened(0.2)})
	_roof(up, 2.65, {"over": 0.6, "rise": minf(up.size.x, up.size.y) * 0.5, "hip": 0.55, "colour": gold, "lift": 0.65})
	_banner("temple", GOLD)


func _shrine() -> void:
	_ground(_box(0.2, 0.2, size.x - 0.4, size.y - 0.4))
	_slab(_box(0.2, 0.2, size.x - 0.4, size.y - 0.4), 0, 0.25, STONE)
	_steps(_box(0.2, 0.2, size.x - 0.4, size.y - 0.4), 0.25)
	_pagoda(size / 2, minf(size.x, size.y) * 0.52, 3, Color8(170, 196, 186))


## A well under a roof on four columns.
func _well() -> void:
	var w := minf(size.x, size.y) * 0.8
	var box := Rect2(size / 2 - Vector2(w, w) / 2, Vector2(w, w))
	_ground(box)
	_slab(box, 0, 0.3, STONE)
	_steps(box, 0.3)
	var c := Vector3(size.x / 2, size.y / 2, 0)
	var inner := box.grow(-0.35)
	var back := [2, 3]
	_posts(inner, 0.3, 2.1, back)
	var ring := func(r: float, z: float) -> Array: return range(12).map(func(k: int) -> Vector3: return c + Vector3(cos(TAU * k / 12) * r, sin(TAU * k / 12) * r, z))
	var foot: Array = ring.call(0.6, 0.3)
	var rim: Array = ring.call(0.6, 0.82)
	for k in range(12):
		var n := Vector3(cos(TAU * (k + 0.5) / 12), sin(TAU * (k + 0.5) / 12), 0)
		if b.sees(n):
			b.patch([foot[k], foot[(k + 1) % 12], rim[(k + 1) % 12], rim[k]], lit(BRICK, n).darkened(0.05 * (k % 2)))
			b.line([rim[k], foot[k]], n, 0.05, 0.045, 0.1, InkMesh.SUMI, 0.6)
	b.patch(rim, STONE.lightened(0.3))
	b.patch(ring.call(0.43, 0.83), Color8(96, 116, 140))
	b.line(rim + [rim[0]], Vector3(0, 0, 1), LINE, LINE)
	b.line(ring.call(0.43, 0.84) + [ring.call(0.43, 0.84)[0]], Vector3(0, 0, 1), 0.06, 0.06)
	b.line([c + Vector3(0, 0, 2.2), c + Vector3(0, 0, 1.0)], Vector3(1, 1, 0), 0.04, 0.04)
	b.post([c + Vector3(0, 0, 1.25), c + Vector3(0, 0, 0.98)], 0.14, 0.11, DARK.lightened(0.3))
	_posts(inner, 0.3, 2.1, [0, 1])
	_roof(inner, 2.1, {"over": 0.6, "rise": w * 0.42, "hip": 1.0, "colour": look.roof.lerp(TEAL, 0.5), "lift": 0.7, "sag": 0.4})


## Four columns with a beam between them: those at the back before what stands under the roof, those before it afterwards.
func _posts(box: Rect2, low: float, top: float, sides: Array) -> void:
	var c := {2: [box.position], 3: [Vector2(box.end.x, box.position.y)], 0: [Vector2(box.position.x, box.end.y)], 1: [box.end]}
	for s: int in sides:
		for p: Vector2 in c[s]:
			b.post([Vector3(p.x, p.y, top), Vector3(p.x, p.y, low)], 0.09, 0.1, look.timber)
		var side := Flank.new(s, box)
		b.patch(side.quad(0, side.wide, top - 0.22, top), lit(look.trim, side.n))
		b.line([side.p(0, top - 0.22), side.p(side.wide, top - 0.22)], side.n, 0.06, 0.05)
		b.line([side.p(0.1, top - 0.24), side.p(0.5, top - 0.36), side.p(side.wide - 0.5, top - 0.36), side.p(side.wide - 0.1, top - 0.24)], side.n, 0.045, 0.045)


## A hall for books and councils: columns before it and a green roof over two eaves.
func _study() -> void:
	var all := Rect2(Vector2.ZERO, size)
	var tone: Color = look.roof.lerp(Color8(156, 188, 164), 0.7)
	_slab(all, 0, 0.3, STONE)
	_steps(all, 0.3)
	_storey(all.grow(-0.7), 0.3, 1.8, {"door": "wings", "windows": 2, "panes": 1})
	_colonnade(all.grow(-0.15), 0.3, 1.8, [0, 1, 2, 3], 0.36)
	_roof(all.grow(-0.15), 1.8, {"over": 0.42, "rise": _rise_for(all.grow(-0.15), 0.42, 0.65, 0.42), "cut": _cut_for(all.grow(-0.15), 0.42, 0.65), "hip": 1.0, "colour": tone, "lift": 0.55})
	var up := all.grow(-0.8)
	_storey(up, 2.06, 2.95, {"windows": 2, "panes": 2, "plinth": 0.0})
	_roof(up, 2.95, {"over": 0.52, "rise": minf(up.size.x, up.size.y) * 0.58, "hip": 0.55, "colour": tone, "lift": 0.55})


func _store(st: Layout.Structure, rich: bool) -> void:
	var all := Rect2(Vector2.ZERO, size)
	var turn := _turn(all)
	var deep := size.y if turn == 0 else size.x
	if st.label == "granary" and not joined:                  # round bins on stones, under hats of straw
		var n := 2 if maxf(size.x, size.y) > 4 else 1
		for k in range(n):
			var c := Vector2(size.x * (k + 0.5) / n, size.y / 2) if size.x >= size.y else Vector2(size.x / 2, size.y * (k + 0.5) / n)
			_bin(c, minf(minf(size.x, size.y), maxf(size.x, size.y) / n) * 0.42)
		return
	var plank := Color8(222, 198, 166)
	var tall := 1.75
	_storey(all.grow(-0.12) if not joined else all, 0, tall, {"door": "wings", "windows": 0, "wishes": false, "plaster": look.plaster if rich else plank})
	if not rich:
		for s: Flank in _sides(all.grow(-0.12)):
			var u := 0.3
			while u < s.wide:
				if s.id != face or absf(u - _at_gate(s)) > 0.5:
					b.line([s.p(u, tall - 0.22, 0.02), s.p(u, 0.32, 0.02)], s.n, 0.045, 0.04, 0.2, InkMesh.SUMI, 0.5)
				u += 0.3
	var straw: bool = not rich and look.tiles == "tile"
	_roof(all, tall, {"over": 0.42, "rise": deep * 0.43, "colour": THATCH if straw else look.roof.lerp(Color8(176, 170, 166), 0.6), "tiles": "thatch" if straw else look.tiles, "turn": turn, "wings": _joined_wings(turn == 0, 0.38)})
	if face in [0, 1]:                                       # sacks and barrels by the door
		var s := Flank.new(face, all)
		for k in range(3):
			var u := _at_gate(s) - 0.85 - 0.36 * k
			if u > 0.2:
				b.post([s.p(u, 0.42 - 0.08 * (k % 2), 0.2), s.p(u, 0, 0.2)], 0.15, 0.17, [Color8(214, 192, 156), DARK.lightened(0.35), Color8(226, 212, 184)][k])


func _bin(c: Vector2, r: float) -> void:
	var ring := func(rr: float, z: float) -> Array: return range(14).map(func(k: int) -> Vector3: return Vector3(c.x + cos(TAU * k / 14) * rr, c.y + sin(TAU * k / 14) * rr, z))
	var levels := [[r * 0.94, 0.2], [r, 1.0], [r * 0.97, 1.7]]
	_round_ground(c, r * 1.25)
	_slab(_box(c.x - r * 0.8, c.y - r * 0.8, r * 1.6, r * 1.6), 0, 0.2, STONE, false)
	for j in range(2):
		var low: Array = ring.call(levels[j][0], levels[j][1])
		var top: Array = ring.call(levels[j + 1][0], levels[j + 1][1])
		for k in range(14):
			var n := Vector3(cos(TAU * (k + 0.5) / 14), sin(TAU * (k + 0.5) / 14), 0)
			if b.sees(n):
				b.patch([low[k], low[(k + 1) % 14], top[(k + 1) % 14], top[k]], Color8(238, 218, 178).lerp(Color8(140, 128, 140), 0.24 * maxf(0, n.x)))
				b.line([low[k], low[(k + 1) % 14]], n, 0.07, 0.07, 0.1, DARK)
				b.line([top[k].lerp(low[k], 0.5), top[(k + 1) % 14].lerp(low[(k + 1) % 14], 0.5)], n, 0.05, 0.05, 0.2, DARK, 0.7)
	_cone(c, r * 1.32, 1.6, r * 1.15, THATCH)


## A round hat of straw or leaves.
func _cone(c: Vector2, r: float, z: float, tall: float, colour: Color) -> void:
	var tip := Vector3(c.x, c.y, z + tall)
	var n := 16
	var order := range(n)
	order.sort_custom(func(i: int, j: int) -> bool: return cos(TAU * (i + 0.5) / n) + sin(TAU * (i + 0.5) / n) < cos(TAU * (j + 0.5) / n) + sin(TAU * (j + 0.5) / n))
	for k: int in order:
		var a0 := TAU * k / n
		var a1 := TAU * (k + 1) / n
		var e0 := Vector3(c.x + cos(a0) * r, c.y + sin(a0) * r, z)
		var e1 := Vector3(c.x + cos(a1) * r, c.y + sin(a1) * r, z)
		var m0 := e0.lerp(tip, 0.5) - Vector3(0, 0, tall * 0.06)
		var m1 := e1.lerp(tip, 0.5) - Vector3(0, 0, tall * 0.06)
		var out := Vector3(cos((a0 + a1) / 2), sin((a0 + a1) / 2), 0)
		var tone := lit(colour, Vector3(roundf(out.x * 0.8), roundf(out.y * 0.8), 0)).lightened(0.1 * (k % 2))
		b.patch([e0, e1, m1, m0], tone)
		b.patch([m0, m1, tip], tone.darkened(0.06))
		var up := (out * tall + Vector3(0, 0, r)).normalized()
		if b.sees(up):
			for _j in range(3):
				var v := rnd.randf()
				var t := rnd.randf_range(0.2, 0.9)
				b.line([e0.lerp(e1, v).lerp(tip, t), e0.lerp(e1, v).lerp(tip, maxf(0, t - 0.25))], up, 0.055, 0.03, 0.1, colour.darkened(0.42), 0.65)
		if b.sees(out) or b.sees(up):
			b.patch([e0, e1, e1 - Vector3(0, 0, 0.12), e0 - Vector3(0, 0, 0.12)], colour.darkened(0.28))
			b.line([e0, e1], out, LINE, LINE)
			b.line([e0 - Vector3(0, 0, 0.12), e1 - Vector3(0, 0, 0.12)], out, LINE * 0.8, LINE * 0.8)
	for a: float in [-PI / 4, PI * 3 / 4]:                    # its outline
		b.line([Vector3(c.x + cos(a) * r, c.y + sin(a) * r, z), tip], Vector3(cos(a), sin(a), 1), LINE, LINE * 0.8)
	b.post([tip + Vector3(0, 0, 0.18), tip - Vector3(0, 0, 0.1)], 0.04, 0.1, colour.darkened(0.3))


## A workshop: open at the front, with a chimney that smokes.
func _works(st: Layout.Structure) -> void:
	var all := Rect2(Vector2.ZERO, size)
	var turn := _turn(all)
	var deep := size.y if turn == 0 else size.x
	var hot: bool = st.label in ["forge", "smelter"]
	var tone: Color = look.roof.lerp(Color8(160, 156, 160), 0.6)
	_storey(all.grow(-0.12) if not joined else all, 0, 1.65, {"door": "open", "windows": 1, "cloth": Color8(206, 190, 168), "plaster": BRICK.lightened(0.35) if hot else look.plaster})
	_roof(all, 1.65, {"over": 0.42, "rise": deep * 0.42, "colour": tone, "turn": turn, "wings": _joined_wings(turn == 0, 0.38)})
	_chimney(Vector2(size.x * 0.28, size.y * 0.3), 1.7 + deep * 0.05, 2.1 + deep * 0.34, 0.3 if hot else 0.22, BRICK, true)


func _chimney(c: Vector2, low: float, top: float, r: float, colour: Color, smokes: bool) -> void:
	_slab(_box(c.x - r, c.y - r, r * 2, r * 2), low, top, colour)
	_slab(_box(c.x - r - 0.06, c.y - r - 0.06, r * 2 + 0.12, r * 2 + 0.12), top, top + 0.12, colour.darkened(0.15), false)
	if smokes and not b.whole:
		for k in range(6):
			b.puff_light(Vector3(c.x + 0.09 * k * k * 0.4 + 0.05 * sin(k * 2.0), c.y, top + 0.3 + 0.3 * k), 0.2 + 0.07 * k, Color8(148, 148, 164, 150 - 20 * k))


func _tomb() -> void:
	var c := size / 2
	_slab(_box(0.2, 0.2, size.x - 0.4, size.y - 0.4), 0, 0.2, STONE)
	_dome(Vector2(c.x, c.y - 0.3), minf(size.x, size.y) * 0.34, 1.1, Color8(202, 214, 172))
	var s := Flank.new(face if face in [0, 1] else 0, _box(0.2, 0.2, size.x - 0.4, size.y - 0.4))
	var u := s.wide / 2
	b.patch(s.quad(u - 0.34, u + 0.34, 0.2, 1.35, -0.35), lit(STONE, s.n))
	_frame(s.quad(u - 0.34, u + 0.34, 0.2, 1.35, -0.34), s.n)
	b.patch(s.quad(u - 0.46, u + 0.46, 1.35, 1.52, -0.33), BRICK.darkened(0.2))
	_frame(s.quad(u - 0.46, u + 0.46, 1.35, 1.52, -0.32), s.n)
	for k in range(4):
		b.line([s.p(u - 0.08, 1.15 - 0.22 * k, -0.33), s.p(u + 0.1, 1.12 - 0.22 * k, -0.33)], s.n, 0.06, 0.04)


# --------------------------------------------------------- large grounds ----
## Paints parts that stand on one ground from back to front: [box, how to paint it].
func _ordered(parts: Array) -> void:
	while parts:
		var next := parts.size() - 1
		for i in range(parts.size() - 1):
			var one: Rect2 = parts[i][0]
			if not parts.any(func(o: Array) -> bool: return _behind(o[0], one) and not _behind(one, o[0])):
				next = i
				break
		parts[next][1].call()
		parts.remove_at(next)


static func _behind(a: Rect2, c: Rect2) -> bool:
	return a.end.x <= c.position.x + 0.01 or a.end.y <= c.position.y + 0.01


## A low wall around a court with a cap of tiles. ``sides``: which of its sides.
func _enclose(all: Rect2, tall: float, sides: Array) -> void:
	for id: int in sides:
		var s := Flank.new(id, all)
		var u := _at_gate(s) if id == face else -9.0
		for part: Array in ([[0.0, u - 1.1], [u + 1.1, s.wide]] if u > 0 else [[0.0, s.wide]]):
			if part[1] - part[0] < 0.2:
				continue
			for back: float in ([0.0, -0.25] if b.whole else [0.0] if b.sees(s.n) else [-0.25]):
				var n := s.n if back == 0.0 else -s.n
				b.patch(s.quad(part[0], part[1], 0, tall, back), lit(look.plaster, n))
				b.patch(s.quad(part[0], part[1], 0, 0.3, back + (0.01 if back == 0.0 else -0.01)), lit(BRICK, n))
				b.line([s.p(part[0], 0, back), s.p(part[1], 0, back)], n, LINE, LINE * 0.8)
				b.line([s.p(part[0], 0.3, back), s.p(part[1], 0.3, back)], n, 0.05, 0.045)
				var x: float = part[0] + 1.0
				while x < part[1] - 0.6:                    # openings in the shape of fans and coins
					_window(s, x, 0.55, 0.42, 0.42, 2)
					x += 2.2
			var o := 0.16
			var ridge := [s.p(part[0], tall + 0.24, -0.125), s.p(part[1], tall + 0.24, -0.125)]
			for side: float in ([-0.25 - o, o] if id in [0, 1] else [-0.25 - o, o] if b.whole else [o, -0.25 - o]):
				b.patch([s.p(part[0], tall, side), s.p(part[1], tall, side), ridge[1], ridge[0]], look.roof.darkened(0.08 if side > 0 else 0.0))
				b.line([s.p(part[0], tall, side), s.p(part[1], tall, side)], s.n, 0.075, 0.07)
				var x: float = part[0] + 0.15
				while x < part[1]:
					b.line([s.p(x, tall + 0.22, -0.125 + signf(side) * 0.03), s.p(x, tall, side)], Vector3(0, 0, 1), 0.05, 0.05, 0.0, InkMesh.SUMI, 0.45)
					x += 0.28
			b.line(ridge, Vector3(0, 0, 1), LINE * 1.3, LINE * 1.3)


## The gatehouse of a court.
func _gatehouse(all: Rect2) -> void:
	var s := Flank.new(face, all)
	var u := _at_gate(s)
	var deep := 1.3
	var a := s.p(u - 1.15, 0, 0.1)
	var c := s.p(u + 1.15, 0, 0.1 - deep)
	var box := Rect2(Vector2(minf(a.x, c.x), minf(a.y, c.y)), Vector2(absf(a.x - c.x), absf(a.y - c.y)))
	_storey(box, 0, 1.85, {"door": "wings", "windows": 0, "plaster": look.timber.lightened(0.35)})
	_roof(box, 1.85, {"over": 0.42, "rise": 0.95, "hip": 0.5, "lift": 0.6, "turn": 0 if face in [0, 3] else 1})
	for k: float in [-0.85, 0.85]:
		_lantern(s.p(u + k, 1.25, 0.3), 0.17)


func _court_floor(all: Rect2) -> void:
	var c := [Vector3(all.position.x, all.position.y, 0.01), Vector3(all.end.x, all.position.y, 0.01), Vector3(all.end.x, all.end.y, 0.01), Vector3(all.position.x, all.end.y, 0.01)]
	b.patch(c, Color8(240, 236, 228))
	for k in range(1, int(all.size.x)):                      # slabs
		b.line([Vector3(all.position.x + k, all.position.y, 0.02), Vector3(all.position.x + k, all.end.y, 0.02)], Vector3(0, 0, 1), 0.05, 0.04, 0.45, InkMesh.SUMI, 0.3)
	for k in range(1, int(all.size.y)):
		b.line([Vector3(all.position.x, all.position.y + k, 0.02), Vector3(all.end.x, all.position.y + k, 0.02)], Vector3(0, 0, 1), 0.05, 0.04, 0.45, InkMesh.SUMI, 0.3)


## A small tree that somebody has cared for.
func _garden_tree(c: Vector2, colour: Color, tall: float = 2.0) -> void:
	var foot := Vector3(c.x, c.y, 0)
	b.post([foot + Vector3(0.15, -0.05, tall * 0.75), foot + Vector3(-0.12, 0.05, tall * 0.42), foot], 0.05, 0.12, DARK)
	for p: Array in [[-0.45, 0.1, 0.72, 0.5], [0.5, -0.15, 0.82, 0.5], [0.05, 0.0, 1.05, 0.62]]:
		b.puff(foot + Vector3(p[0], p[1], tall * p[2]), p[3] * tall * 0.42, colour)


## The hall of a clan or a council: a court with a wall around it, a great hall at its back, wings, a gatehouse.
func _court(st: Layout.Structure) -> void:
	var all := Rect2(Vector2.ZERO, size)
	_court_floor(all)
	var north := face != 3                                    # the hall stands at the north, or in the west of a court that is entered from there
	_enclose(all, 1.15, [3, 2])
	var parts := []
	var tone: Color = look.roof.lerp(Color8(150, 170, 184), 0.4)
	if face == 3 or face == 2:
		parts.append([_box(0, 0, 1, 1), _gatehouse.bind(all)])
	var hall := _box(2.6, 0.9, size.x - 5.2, 4.0) if north else _box(0.9, 2.6, 4.0, size.y - 5.2)
	parts.append([hall, _great_hall.bind(hall, tone)])
	var wing := _box(0.6, 6.0, 2.6, size.y - 8.2) if north and face != 2 else Rect2()
	if wing.has_area():
		parts.append([wing, _wing.bind(wing, tone)])
	var other := _box(size.x - 3.2, 6.0, 2.6, size.y - 8.2) if north and face != 1 else _box(6.0, size.y - 3.4, size.x - 8.2, 2.6)
	parts.append([other, _wing.bind(other, tone)])
	var t := size / 2 + Vector2(1.2, 0.6)
	parts.append([Rect2(t, Vector2(0.4, 0.4)), _garden_tree.bind(t, [Color8(242, 200, 206), Color8(180, 206, 164), Color8(232, 196, 140)][rnd.randi() % 3], 2.3)])
	var p := size / 2 + Vector2(-1.4, 1.4)
	parts.append([Rect2(p, Vector2(0.4, 0.4)), _censer.bind(p)])
	_ordered(parts)
	_enclose(all, 1.15, [1, 0])
	if face in [0, 1]:
		_gatehouse(all)


func _great_hall(box: Rect2, tone: Color) -> void:
	var kept := [gate, face]
	face = 0 if box.size.x > box.size.y else 1
	gate = Vector2(box.get_center().x, box.end.y) if face == 0 else Vector2(box.end.x, box.get_center().y)
	_slab(box, 0, 0.42, STONE)
	_steps(box, 0.42, 2.0)
	_storey(box.grow(-0.75), 0.42, 2.1, {"door": "wings", "windows": 2, "panes": 1})
	_colonnade(box.grow(-0.15), 0.42, 2.1, [0, 1, 2, 3])
	_roof(box.grow(-0.15), 2.1, {"over": 0.55, "rise": minf(box.size.x, box.size.y) * 0.54, "hip": 0.5, "colour": tone, "lift": 0.75})
	gate = kept[0]
	face = kept[1]


func _wing(box: Rect2, tone: Color) -> void:
	var kept := [gate, face]
	face = 1 if box.size.y > box.size.x and box.position.x < size.x / 2 else 0 if box.position.y < size.y / 2 and box.size.x > box.size.y else 9
	gate = Vector2(box.end.x, box.get_center().y) if face == 1 else Vector2(box.get_center().x, box.end.y)
	_storey(box, 0, 1.5, {"door": "wings", "windows": 2})
	_roof(box, 1.5, {"over": 0.4, "rise": minf(box.size.x, box.size.y) * 0.4, "colour": tone, "turn": 0 if box.size.x > box.size.y else 1})
	gate = kept[0]
	face = kept[1]


## A bronze bowl for incense.
func _censer(c: Vector2) -> void:
	var p := Vector3(c.x, c.y, 0)
	for k: float in [-0.2, 0.2]:
		b.post([p + Vector3(k, -k, 0.35), p + Vector3(k * 1.2, -k * 1.2, 0)], 0.04, 0.03, DARK)
	b.post([p + Vector3(0, 0, 0.75), p + Vector3(0, 0, 0.32)], 0.34, 0.26, Color8(168, 176, 150))
	b.line([p + Vector3(-0.27, 0.27, 0.78), p + Vector3(0.27, -0.27, 0.78)], Vector3(0, 0, 1), 0.1, 0.1)
	if not b.whole:
		b.line([p + Vector3(0, 0, 0.9), p + Vector3(0.14, 0, 1.25), p + Vector3(-0.05, 0, 1.6), p + Vector3(0.12, 0, 2.0)], Vector3(1, 1, 0), 0.05, 0.16, 0.3, Color8(150, 150, 164), 0.4)


## A market: rows of stalls under bright cloth around a drum tower.
func _market() -> void:
	var all := Rect2(Vector2.ZERO, size)
	_court_floor(all)
	_enclose(all, 0.95, [3, 2])
	var parts := []
	if face in [2, 3]:
		parts.append([_box(0, 0, 1, 1), _gatehouse.bind(all)])
	var tower := Vector2(size.x / 2, size.y / 2 - 0.3)
	parts.append([_box(tower.x - 1.6, tower.y - 1.6, 3.2, 3.2), _drum_tower.bind(tower)])
	var lanes := [1.0, size.y / 2 - 1.1, size.y - 3.3]
	for j in range(3):
		var x := 0.9
		while x < size.x - 2.6:
			var box := _box(x, lanes[j], 2.0, 1.5)
			var way := face in [0, 3] and absf(x + 1.0 - gate.x) < 1.8 and j == (2 if face == 0 else 0)
			if not box.grow(0.4).intersects(_box(tower.x - 1.6, tower.y - 1.6, 3.2, 3.2)) and not way:
				parts.append([box, _stall.bind(box, [Color8(226, 150, 120), Color8(150, 184, 204), Color8(232, 200, 130), Color8(168, 200, 152), Color8(204, 176, 206)][rnd.randi() % 5])])
			x += 2.75
	_ordered(parts)
	_enclose(all, 0.95, [1, 0])
	if face in [0, 1]:
		_gatehouse(all)


func _stall(box: Rect2, cloth: Color) -> void:
	var a := box.position
	var e := box.end
	for p: Vector2 in [a, Vector2(e.x, a.y)]:
		b.post([Vector3(p.x, p.y, 1.55), Vector3(p.x, p.y, 0)], 0.045, 0.05, DARK)
	_slab(_box(a.x + 0.1, a.y + 0.55, box.size.x - 0.2, 0.75), 0, 0.55, Color8(214, 184, 150), false)
	for k in range(int(box.size.x / 0.3)):
		for row in range(2):
			b.dot(Vector3(a.x + 0.28 + 0.28 * k, a.y + 0.78 + 0.26 * row, 0.62), Vector3(0, 0, 1), 0.13, [GOLD, LANTERN, Color8(176, 196, 140), Color8(196, 170, 200), Color8(240, 230, 210)][rnd.randi() % 5])
	for p: Vector2 in [Vector2(a.x, e.y), e]:
		b.post([Vector3(p.x, p.y, 1.3), Vector3(p.x, p.y, 0)], 0.045, 0.05, DARK)
	var s := Flank.new(0, Rect2(a, Vector2(box.size.x, 0.1)))
	_awning(s, -0.12, box.size.x + 0.12, 1.78, box.size.y + 0.1, 0.5, cloth)


func _drum_tower(c: Vector2) -> void:
	var kept := [gate, face]
	face = 0
	var w := 2.7
	gate = Vector2(c.x, c.y + w / 2)
	var foot := _box(c.x - w / 2, c.y - w / 2, w, w)
	_slab(foot, 0, 1.5, BRICK)
	for s: Flank in _sides(foot):                             # an arch through its foot
		var m := s.wide / 2
		var arch := [s.p(m + 0.45, 0, 0.02), s.p(m + 0.45, 0.7, 0.02), s.p(m + 0.3, 0.98, 0.02), s.p(m, 1.1, 0.02), s.p(m - 0.3, 0.98, 0.02), s.p(m - 0.45, 0.7, 0.02), s.p(m - 0.45, 0, 0.02)]
		b.patch(arch, lit(INSIDE, s.n))
		b.line(arch, s.n, LINE, LINE)
	_storey(foot.grow(-0.6), 1.5, 2.8, {"windows": 2, "panes": 2, "plinth": 0.0})
	_colonnade(foot.grow(-0.15), 1.5, 2.8, [0, 1, 2, 3], 0.36)
	_roof(foot.grow(-0.15), 2.8, {"over": 0.5, "rise": _rise_for(foot.grow(-0.15), 0.5, 0.5, 0.34), "cut": _cut_for(foot.grow(-0.15), 0.5, 0.5), "hip": 1.0, "colour": Color8(150, 188, 176), "lift": 0.6})
	_storey(foot.grow(-0.65), 3.0, 3.6, {"windows": 0, "plinth": 0.0, "plaster": look.timber.lightened(0.25)})
	_roof(foot.grow(-0.65), 3.6, {"over": 0.6, "rise": 1.25, "hip": 0.6, "colour": Color8(150, 188, 176), "lift": 0.65})
	gate = kept[0]
	face = kept[1]


## A palace or a keep: a hall with two roofs on terraces of white stone.
func _palace(st: Layout.Structure) -> void:
	var all := Rect2(Vector2.ZERO, size)
	var war: bool = st.label in ["keep", "command post"]
	var tone: Color = Color8(238, 204, 128) if not war else look.roof.darkened(0.12)
	_slab(all, 0, 0.5, STONE)
	_balustrade(all.grow(-0.08), 0.5, [3, 2])
	var mid := all.grow(-1.5)
	_slab(mid, 0.5, 1.0, STONE)
	_balustrade(mid.grow(-0.08), 1.0, [3, 2])
	var hall := all.grow(-2.5)
	if hall.size.x >= 7:
		hall = hall.grow_individual(0.4, 0.5, 0.4, -0.7)
	var kept := gate
	_storey(hall.grow(-0.9), 1.0, 3.0, {"door": "wings", "windows": 2, "panes": 1, "wishes": false})
	_colonnade(hall, 1.0, 3.0, [0, 1, 2, 3])
	_roof(hall, 3.0, {"over": 0.75, "rise": _rise_for(hall, 0.75, 1.2, 0.8), "cut": _cut_for(hall, 0.75, 1.2), "hip": 1.0, "colour": tone, "lift": 0.8})
	var up := hall.grow(-1.2)
	_storey(up, 3.5, 4.4, {"windows": 2, "panes": 1, "plinth": 0.0, "plaster": look.timber.lightened(0.25)})
	_roof(up, 4.4, {"over": 0.9, "rise": minf(up.size.x, up.size.y) * 0.56, "hip": 0.5, "colour": tone, "lift": 0.9})
	_balustrade(mid.grow(-0.08), 1.0, [1, 0])
	_steps_at(mid, 0.5, 1.0, 2.4)
	_balustrade(all.grow(-0.08), 0.5, [1, 0])
	_steps(all, 0.5, 2.4)
	gate = kept
	if face in [0, 1]:                                       # two lamps of stone, or flags of war
		var s := Flank.new(face, all)
		for k: float in [-1.9, 1.9]:
			var p := s.p(clampf(_at_gate(s) + k, 0.4, s.wide - 0.4), 0.5, -0.4)
			if war:
				b.post([p + Vector3(0, 0, 3.0), p], 0.04, 0.06, DARK)
				b.patch([p + Vector3(0, 0, 2.95), p + s.along * 0.75 + Vector3(0, 0, 2.7), p + Vector3(0, 0, 2.1)], Color8(222, 130, 104))
				b.line([p + Vector3(0, 0, 2.95), p + s.along * 0.75 + Vector3(0, 0, 2.7), p + Vector3(0, 0, 2.1)], s.n, 0.06, 0.05)
			else:
				b.post([p + Vector3(0, 0, 0.6), p], 0.1, 0.13, STONE)
				b.post([p + Vector3(0, 0, 0.95), p + Vector3(0, 0, 0.6)], 0.2, 0.2, PAPER)
				b.post([p + Vector3(0, 0, 1.12), p + Vector3(0, 0, 0.95)], 0.08, 0.3, BRICK.darkened(0.1))


## Steps between two terraces.
func _steps_at(box: Rect2, low: float, top: float, wide: float) -> void:
	var s := Flank.new(face, box)
	if not b.sees(s.n):
		return
	var u := _at_gate(s)
	var n := 3
	for k in range(n):
		var z := low + (top - low) * (n - k - 0.5) / n
		var out := (k + 1) * 0.24
		var c := [s.p(u - wide / 2, z, out - 0.24), s.p(u + wide / 2, z, out - 0.24), s.p(u + wide / 2, z, out), s.p(u - wide / 2, z, out)]
		b.patch([s.p(u - wide / 2, low, out), s.p(u + wide / 2, low, out), c[2], c[3]], lit(STONE, s.n).darkened(0.05))
		if b.sees(s.along):
			b.patch([s.p(u + wide / 2, low, out - 0.24), s.p(u + wide / 2, low, out), s.p(u + wide / 2, z, out), s.p(u + wide / 2, z, out - 0.24)], lit(STONE, s.along))
		b.patch(c, STONE.lightened(0.3))
		b.line([c[3], c[2]], Vector3(0, 0, 1), 0.06, 0.05, 0.05)


func _balustrade(box: Rect2, low: float, sides: Array) -> void:
	for id: int in sides:
		var s := Flank.new(id, box)
		var u := _at_gate(s) if id == face else -99.0
		var n := maxi(2, roundi(s.wide / 0.9))
		for k in range(n):
			var x0 := s.wide * k / n
			var x1 := s.wide * (k + 1) / n
			if x1 > u - 1.25 and x0 < u + 1.25:
				continue
			b.patch(s.quad(x0, x1, low + 0.06, low + 0.36), lit(STONE, s.n).lightened(0.25))
			b.line([s.p(x0, low + 0.36), s.p(x1, low + 0.36)], s.n, 0.07, 0.06)
			b.line([s.p(x0, low + 0.2), s.p(x1, low + 0.2)], s.n, 0.035, 0.035, 0.1, InkMesh.SUMI, 0.5)
			for x: float in [x0, x1]:
				b.post([s.p(x, low + 0.5), s.p(x, low)], 0.05, 0.055, STONE)


# ------------------------------------------------------- walls of towns ----
## A piece of the wall of a town, or a tower at its gate. ``whole``: the size of the wall it belongs to. ``span``: from the tower on, the box over the
## passage of the gate, whose beam and roof it carries.
func wall(box: Rect2, whole: Vector2, ruined: bool, tower: bool, people: String, span: Rect2 = Rect2()) -> void:
	look = {"plaster": PLASTER, "timber": TIMBER, "roof": GREY, "plinth": BRICK, "tiles": "tile", "lift": 0.5, "trim": TEAL}
	look.merge(PEOPLES.get(people, {}), true)
	if look.roof == GREY and look.get("way", "") == "hides":
		look.roof = Color8(212, 172, 140)
	var along_x := whole.x >= whole.y
	if look.get("way", "") == "hides":
		return _stakes(box, ruined, tower)
	var tall := (2.35 if tower else 1.75) * (0.5 if ruined else 1.0)
	b.patch([Vector3(box.position.x, box.end.y, 0), Vector3(box.end.x + 0.3, box.end.y, 0), Vector3(box.end.x + 0.6, box.end.y + 0.5, 0), Vector3(box.position.x + 0.1, box.end.y + 0.5, 0)], Color8(84, 88, 112, 34))
	var brick := Color8(216, 215, 216)
	for s: Flank in _sides(box):
		var long: bool = (s.id in [0, 3]) == along_x or tower
		var end: bool = tower or (s.id == 1 and box.end.x >= whole.x - 0.01) or (s.id == 0 and box.end.y >= whole.y - 0.01) or (s.id == 2 and box.position.x < 0.01) or (s.id == 3 and box.position.y < 0.01)
		if not long and not end:
			continue
		var top := tall
		if ruined:
			top -= rnd.randf() * 0.4
		b.patch(s.quad(0, s.wide, 0, top), lit(brick, s.n))
		b.patch(s.quad(0, s.wide, 0, 0.4, 0.01), lit(BRICK.darkened(0.08), s.n))
		_joints(s, 0, s.wide, 0.4, top, 0.26, 0.6, 0.45, brick)
		b.line([s.p(0, 0.4, 0.02), s.p(s.wide, 0.4, 0.02)], s.n, 0.06, 0.055)
		b.line([s.p(0, 0, 0.02), s.p(s.wide, 0, 0.02)], s.n, LINE * 1.1, LINE)
		if tower or end and not long:
			b.line([s.p(0, 0), s.p(0, top)], s.n, LINE, LINE)
			b.line([s.p(s.wide, 0), s.p(s.wide, top)], s.n, LINE, LINE)
	var a := box.position
	var e := box.end
	b.patch([Vector3(a.x, a.y, tall), Vector3(e.x, a.y, tall), Vector3(e.x, e.y, tall), Vector3(a.x, e.y, tall)], Color8(242, 239, 233))
	if ruined:
		_frame([Vector3(a.x, a.y, tall), Vector3(e.x, a.y, tall), Vector3(e.x, e.y, tall), Vector3(a.x, e.y, tall)], Vector3(0, 0, 1), LINE, 0.5)
		return
	var rims := ([3, 2, 1, 0] if tower else [3, 0] if along_x else [2, 1])
	var front := []
	for id: int in rims:                                     # merlons along both edges of the walk
		if tower and id in [0, 1]:
			front.append(id)
			continue
		_merlons(Flank.new(id, box), tall, brick)
	if tower:                                                # a watch house on it
		var up := box.grow(-0.32)
		_storey(up, tall, tall + 0.95, {"windows": 2, "panes": 1, "plinth": 0.0, "plaster": look.timber.lightened(0.3)})
		for id: int in front:
			_merlons(Flank.new(id, box), tall, brick)
		_roof(up, tall + 1.0, {"over": 0.5, "rise": _rise_for(up, 0.5, 0.25, 0.26), "cut": _cut_for(up, 0.5, 0.25), "hip": 1.0, "lift": 0.45})
		_storey(up.grow(-0.27), tall + 1.15, tall + 1.6, {"windows": 0, "plinth": 0.0, "plaster": look.timber.lightened(0.2)})
		_roof(up.grow(-0.27), tall + 1.6, {"over": 0.5, "rise": 0.8, "hip": 0.6, "lift": 0.5})
	if span.has_area():
		_lintel(span, 1.95)


func _merlons(s: Flank, tall: float, brick: Color) -> void:
	var n := maxi(1, roundi(s.wide / 0.75))
	for back: float in ([0.0, -0.16] if b.whole else [0.0]):
		b.patch(s.quad(0, s.wide, tall, tall + 0.14, back), lit(brick, s.n).lightened(0.1))
		for k in range(n):
			var u := (k + 0.2) * s.wide / n
			var v := (k + 0.8) * s.wide / n
			b.patch(s.quad(u, v, tall + 0.14, tall + 0.4, back), lit(brick, s.n).lightened(0.1))
			b.line([s.p(u, tall + 0.14, back), s.p(u, tall + 0.4, back), s.p(v, tall + 0.4, back), s.p(v, tall + 0.14, back)], s.n, 0.065, 0.06)
			b.line([s.p(v, tall + 0.14, back), s.p((k + 1.2) * s.wide / n if k < n - 1 else s.wide, tall + 0.14, back)], s.n, 0.065, 0.06)
	b.line([s.p(0, tall), s.p(s.wide, tall)], s.n, 0.055, 0.05, 0.1, InkMesh.SUMI, 0.7)


## The beam over the passage of a gate, with a board for the name of the town and a roof of its own.
func _lintel(span: Rect2, z: float) -> void:
	face = 9
	_storey(span, z, z + 0.75, {"windows": 0, "plinth": 0.0, "plaster": look.timber.lightened(0.15)})
	var s := Flank.new(0 if span.size.x >= span.size.y else 1, span)
	var m := s.wide / 2
	b.patch(s.quad(m - 0.6, m + 0.6, z + 0.1, z + 0.52, 0.06), Color8(74, 82, 106))
	_frame(s.quad(m - 0.6, m + 0.6, z + 0.1, z + 0.52, 0.07), s.n, 0.07)
	for k: float in [-0.3, 0.05, 0.36]:
		b.line([s.p(m + k - 0.09, z + 0.4, 0.08), s.p(m + k + 0.1, z + 0.38, 0.08)], s.n, 0.05, 0.04, 0.0, GOLD)
		b.line([s.p(m + k, z + 0.45, 0.08), s.p(m + k - 0.02, z + 0.18, 0.08)], s.n, 0.05, 0.03, 0.0, GOLD)
	_roof(span, z + 0.75, {"over": 0.35, "rise": 0.6, "hip": 0.0, "wings": [0.1, 0.1], "lift": 0.0, "turn": 0 if span.size.x >= span.size.y else 1})
	for k: float in [-0.55, 0.55]:
		_lantern(s.p(m + k, z - 0.34, 0.1), 0.16)


## Sharpened stakes instead of a wall.
func _stakes(box: Rect2, ruined: bool, tower: bool) -> void:
	var step := 0.34
	var tall := (3.0 if tower else 1.9) * (0.5 if ruined else 1.0)
	var along_x := box.size.x >= box.size.y
	var rows := []
	if tower:
		var s := box.grow(-0.15)
		for k in range(6):
			for j in range(6):
				if k in [0, 5] or j in [0, 5]:
					rows.append(s.position + Vector2(k, j) * s.size / 5)
	else:
		var long := box.size.x if along_x else box.size.y
		var n := int(long / step)
		for k in range(n):
			rows.append(box.position + (Vector2((k + 0.5) * long / n, 0.5) if along_x else Vector2(0.5, (k + 0.5) * long / n)))
	rows.sort_custom(func(p: Vector2, q: Vector2) -> bool: return p.x + p.y < q.x + q.y)
	for p: Vector2 in rows:
		var h := tall + rnd.randf_range(-0.2, 0.2)
		var lean := rnd.randf_range(-0.06, 0.06)
		b.post([Vector3(p.x + lean, p.y - lean, h), Vector3(p.x, p.y, 0)], 0.13, 0.15, Color8(190, 164, 138).darkened(rnd.randf() * 0.12))
		b.patch([Vector3(p.x + lean - 0.09, p.y - lean + 0.09, h), Vector3(p.x + lean, p.y - lean, h + 0.36), Vector3(p.x + lean + 0.09, p.y - lean - 0.09, h)], Color8(236, 214, 184))
		b.line([Vector3(p.x + lean - 0.09, p.y - lean + 0.09, h), Vector3(p.x + lean, p.y - lean, h + 0.36), Vector3(p.x + lean + 0.09, p.y - lean - 0.09, h)], Vector3(1, 1, 0), 0.1, 0.1)
	if not ruined:
		var s := Flank.new(0 if along_x else 1, box.grow(-0.3) if not tower else box)
		b.line([s.p(0, tall * 0.62, 0.05), s.p(s.wide, tall * 0.62, 0.05)], s.n, 0.14, 0.13, 0.2, DARK)
		if tower:
			_roof(box.grow(0.05), tall + 0.35, {"over": 0.3, "rise": 1.4, "hip": 1.0, "tiles": "hide", "lift": 0.2, "sag": 0.5, "colour": look.get("roof", Color8(206, 168, 138))})


# ---------------------------------------------------- blocks of stone ----
## A mass of large, squared stones with a slab on it.
func _mass(box: Rect2, low: float, top: float, stone: Color, slab: bool = true) -> void:
	b.body(box, low, top)
	for s: Flank in _sides(box):
		b.patch(s.quad(0, s.wide, low, top), lit(stone, s.n))
		_joints(s, 0, s.wide, low, top, 0.44, 0.95, 1.0, stone, 0.0, 0.62)
		_frame(s.quad(0, s.wide, low, top, 0.012), s.n, LINE * 1.2)
	_slab(box.grow(0.16) if slab else box, top, top + (0.24 if slab else 0.01), stone.lightened(0.12), false)
	var z := top + (0.245 if slab else 0.015)
	for k in range(1, int(box.size.x)):                      # joints between its plates
		var from := box.position.y + (0.0 if k % 2 else box.size.y * 0.5)
		b.line([Vector3(box.position.x + k, from, z), Vector3(box.position.x + k, from + box.size.y * 0.5, z)], Vector3(0, 0, 1), 0.05, 0.04, 0.2, InkMesh.SUMI, 0.32)
	b.line([Vector3(box.position.x, box.get_center().y, z), Vector3(box.end.x, box.get_center().y, z)], Vector3(0, 0, 1), 0.05, 0.04, 0.2, InkMesh.SUMI, 0.32)


## A square opening in a frame of four stones, warm light behind it.
func _hole(s: Flank, u: float, z: float, wide: float, tall: float, colour: Color, stone: Color) -> void:
	var t := 0.16
	b.patch(s.quad(u - wide / 2 - t, u + wide / 2 + t, z - (0.0 if z < 0.6 else t), z + tall + t * 1.4, 0.03), lit(stone.lightened(0.3), s.n))
	_frame(s.quad(u - wide / 2 - t, u + wide / 2 + t, z - (0.0 if z < 0.6 else t), z + tall + t * 1.4, 0.035), s.n, 0.075)
	b.patch(s.quad(u - wide / 2, u + wide / 2, z, z + tall, 0.045), colour)
	_frame(s.quad(u - wide / 2, u + wide / 2, z, z + tall, 0.05), s.n, 0.07)


## A band of angular signs cut into the stone.
func _runes(s: Flank, z: float, colour: Color) -> void:
	b.patch(s.quad(0.08, s.wide - 0.08, z, z + 0.26, 0.02), lit(colour, s.n))
	b.line([s.p(0.08, z, 0.03), s.p(s.wide - 0.08, z, 0.03)], s.n, 0.05, 0.05)
	b.line([s.p(0.08, z + 0.26, 0.03), s.p(s.wide - 0.08, z + 0.26, 0.03)], s.n, 0.05, 0.05)
	var u := 0.25
	while u < s.wide - 0.35:
		var c := [s.p(u, z + 0.05, 0.03), s.p(u, z + 0.2, 0.03), s.p(u + 0.2, z + 0.2, 0.03), s.p(u + 0.2, z + 0.1, 0.03), s.p(u + 0.1, z + 0.1, 0.03)]
		b.line(c, s.n, 0.045, 0.04)
		u += 0.36


const BRONZE := Color8(206, 172, 122)


func _blocks(st: Layout.Structure) -> void:
	var stone: Color = look.get("stone", Color8(214, 212, 216)).lerp([Color8(222, 212, 200), Color8(204, 208, 216), Color8(214, 208, 212)][rnd.randi() % 3], 0.7)
	var role := st.role.get_slice("_", 0)
	var glow := Color8(248, 206, 122)
	var tall := 1.75
	if st.label == "well" and role == "":
		_slab(_box(0.4, 0.4, size.x - 0.8, size.y - 0.8), 0, 0.3, stone)
		_mass(_box(size.x / 2 - 1.0, size.y / 2 - 1.0, 2.0, 2.0), 0.3, 0.95, stone, false)
		var w := _box(size.x / 2 - 0.65, size.y / 2 - 0.65, 1.3, 1.3)
		b.patch([Vector3(w.position.x, w.position.y, 0.98), Vector3(w.end.x, w.position.y, 0.98), Vector3(w.end.x, w.end.y, 0.98), Vector3(w.position.x, w.end.y, 0.98)], Color8(110, 134, 158))
		_frame([Vector3(w.position.x, w.position.y, 0.98), Vector3(w.end.x, w.position.y, 0.98), Vector3(w.end.x, w.end.y, 0.98), Vector3(w.position.x, w.end.y, 0.98)], Vector3(0, 0, 1))
		return
	# a broad mass and one or two smaller ones set on it, like cut ore
	var foot := Rect2(Vector2.ZERO, size).grow(-0.18)
	_slab(foot.grow(0.14), 0, 0.2, stone.darkened(0.06), false)
	_mass(foot, 0.2, tall, stone)
	for s: Flank in _sides(foot):
		_runes(s, tall - 0.4, BRONZE if role != "temple" else GOLD)
		for x: float in [0.17, s.wide - 0.17]:                 # square buttresses
			b.patch(s.quad(x - 0.17, x + 0.17, 0.2, tall - 0.42, 0.06), lit(stone.lightened(0.2), s.n))
			_frame(s.quad(x - 0.17, x + 0.17, 0.2, tall - 0.42, 0.065), s.n, 0.07)
		var u := _at_gate(s)
		if s.id == face:
			if role == "shop" or st.label in ["workshop", "forge", "smelter"]:
				_hole(s, u, 0.2, 1.7 if s.wide > 3.4 else 1.0, 0.95, INSIDE, stone)
				b.patch(s.quad(u + 0.3, u + 0.8, 0.2, 0.62, 0.06), BRONZE)
				_frame(s.quad(u + 0.3, u + 0.8, 0.2, 0.62, 0.065), s.n, 0.06)
			else:
				_hole(s, u, 0.2, 0.78, 0.98, DARK.lightened(0.15), stone)
				b.line([s.p(u, 0.2, 0.06), s.p(u, 1.18, 0.06)], s.n, 0.05, 0.05)
				for z: float in [0.45, 0.9]:
					b.line([s.p(u - 0.36, z, 0.06), s.p(u + 0.36, z, 0.06)], s.n, 0.06, 0.06, 0.0, BRONZE)
		var n := maxi(1, int(s.wide / 1.5))
		for k in range(n):
			var x := (k + 0.5) * s.wide / n
			if s.id != face or absf(x - u) > (1.35 if role == "shop" else 0.95):
				_hole(s, x, 0.72, 0.34, 0.34, glow, stone)
	var top := tall + 0.24
	var wide := maxf(size.x * 0.52, 2.2)
	var deep := maxf(size.y * 0.52, 2.0)
	var at: Vector2 = [Vector2(0.45, 0.4), Vector2(size.x - wide - 0.45, 0.4), Vector2((size.x - wide) / 2, (size.y - deep) / 2)][rnd.randi() % 3]
	if role == "temple" or st.label in ["throne hall", "great hall"]:      # a stair of terraces up to a fire
		var step := foot.grow(-0.55)
		var z := top
		while minf(step.size.x, step.size.y) > 1.1:
			_mass(step, z, z + 0.5, stone, false)
			z += 0.5
			step = step.grow(-0.5)
		_flame(Vector3(size.x / 2, size.y / 2, z), 0.4)
	else:
		var up := Rect2(at, Vector2(wide, deep))
		var h := top + (1.25 if role == "inn" or rnd.randf() < 0.35 else 0.85)
		_mass(up, top, h, stone)
		for s: Flank in _sides(up):
			for k in range(maxi(1, int(s.wide / 1.2))):
				_hole(s, (k + 0.5) * s.wide / maxi(1, int(s.wide / 1.2)), top + 0.26, 0.28, 0.3, glow, stone)
		if rnd.randf() < 0.6 or st.label in ["forge", "smelter"]:
			var c := Vector2(size.x - 0.95, 0.9) if at.x < 1 else Vector2(0.95, 0.9)
			_chimney(c, top, top + 1.5, 0.3, stone.darkened(0.05), true)
	if face in [0, 1] and role in ["inn", "temple"]:            # bowls of fire beside the door
		var s := Flank.new(face, foot)
		for k: float in [-0.95, 0.95]:
			var p := s.p(_at_gate(s) + k, 0, 0.3)
			_slab(_box(p.x - 0.14, p.y - 0.14, 0.28, 0.28), 0, 0.6, stone, false)
			_flame(p + Vector3(0, 0, 0.62), 0.2)
	if st.role:
		_banner(st.role, CLOTHS.get(st.role.get_slice("_", 1), BRONZE) if role == "shop" else BRONZE)


func _flame(p: Vector3, r: float) -> void:
	b.post([p + Vector3(0, 0, r * 0.4), p], r * 1.05, r * 0.7, DARK)
	b.dot(p + Vector3(0, 0, r * 1.1), Vector3(1, 1, 0), r * 1.35, Color8(250, 206, 120, 120))
	b.dot(p + Vector3(0, 0, r * 0.9), Vector3(1, 1, 0), r * 0.9, Color8(240, 160, 84))
	b.dot(p + Vector3(0, 0, r * 1.5), Vector3(1, 1, 0), r * 0.55, Color8(250, 206, 110))
	b.dot(p + Vector3(0, 0, r * 2.1), Vector3(1, 1, 0), r * 0.3, Color8(250, 224, 150))


# --------------------------------------------------------- tree houses ----
## A house of the elves: a tree older than the town carries a round room under its boughs; a stair winds up from the door.
func _tree(st: Layout.Structure) -> void:
	var leaves: Color = look.get("leaves", LEAVES).lerp([Color8(158, 190, 150), Color8(196, 210, 152), Color8(176, 204, 178)][rnd.randi() % 3] if not look.has("leaves") else look.leaves.lightened(0.2), rnd.randf_range(0.2, 0.7))
	var bark := Color8(196, 176, 160)
	var role := st.role.get_slice("_", 0)
	var c := Vector3(size.x / 2, size.y / 2, 0)
	var small := minf(size.x, size.y)
	var great := small >= 10
	var r := small * (0.37 if not great else 0.32)
	var floor_ := 2.3 if not great else 3.2
	if st.label == "well" and role == "":                     # a spring among roots
		_round_ground(Vector2(c.x, c.y), small * 0.5)
		_pool(c, small * 0.36)
		_garden_tree(Vector2(size.x * 0.24, size.y * 0.26), leaves, 2.8)
		return
	_round_ground(Vector2(c.x, c.y), r * 1.3)
	# --- the crown behind the room ---
	var crown := floor_ + r * 0.75
	for p: Array in [[-0.75, -0.75, 0.55, 0.8], [0.35, -1.0, 0.35, 0.66], [-1.0, 0.35, 0.3, 0.66], [0.85, -0.95, -0.05, 0.5], [-0.95, 0.85, -0.1, 0.5]]:
		b.puff(c + Vector3(p[0] * r, p[1] * r, crown + p[2] * r), p[3] * r * 1.25, leaves.darkened(0.1))
	# --- roots and trunk ---
	var thick := r * 0.34
	for k in range(7):
		var a := TAU * k / 7 + 0.3
		var way := Vector3(cos(a), sin(a), 0)
		b.post([c + way * thick * 0.4 + Vector3(0, 0, 0.75), c + way * thick * 1.25 + Vector3(0, 0, 0.22), c + way * (thick * 2.1 + rnd.randf() * 0.3)], thick * 0.34, 0.05, bark)
	b.post([c + Vector3(0, 0, floor_), c + Vector3(0.05, -0.05, floor_ * 0.5), c + Vector3(0, 0, 0.02)], thick * 0.95, thick * 1.3, bark)
	for k in range(6):                                       # furrows of the bark
		var a := PI / 4 + (k - 2.5) * 0.42
		var way := Vector3(cos(a), sin(a), 0)
		b.line([c + way * thick * 0.95 + Vector3(0, 0, floor_ - 0.15), c + way * thick * 1.02 + Vector3(0, 0, floor_ * 0.5), c + way * thick * 1.25 + Vector3(0, 0, 0.12)], way, 0.05, 0.07, 0.35, bark.darkened(0.55), 0.7)
	for k in range(4):                                       # boughs that carry the floor
		var a := TAU * k / 4 + PI / 4 + 0.5
		var way := Vector3(cos(a), sin(a), 0)
		b.post([c + way * r * 0.88 + Vector3(0, 0, floor_ - 0.02), c + way * r * 0.5 + Vector3(0, 0, floor_ - 0.4), c + way * thick * 0.7 + Vector3(0, 0, floor_ - 0.75)], 0.07, 0.13, bark)
	# --- floor, room and roof ---
	var n := 12
	var ring := func(rr: float, z: float) -> Array: return range(n).map(func(k: int) -> Vector3: return c + Vector3(cos(TAU * (k + 0.5) / n) * rr, sin(TAU * (k + 0.5) / n) * rr, z))
	var wood := Color8(232, 210, 178)
	var rim: Array = ring.call(r, floor_)
	var under: Array = ring.call(r, floor_ - 0.14)
	b.patch(rim, wood)
	for k in range(n):
		var way := Vector3(cos(TAU * (k + 1) / n), sin(TAU * (k + 1) / n), 0)
		if b.sees(way):
			b.patch([under[k], under[(k + 1) % n], rim[(k + 1) % n], rim[k]], lit(wood, way).darkened(0.16))
			b.line([under[k], under[(k + 1) % n]], way, 0.08, 0.08)
	b.line(rim + [rim[0]], Vector3(0, 0, 1), 0.07, 0.07)
	var room := r * 0.7
	var high := floor_ + (1.25 if not great else 1.9)
	var low: Array = ring.call(room, floor_)
	var top: Array = ring.call(room * 0.96, high)
	var door_way := Vector3(Layout.SIDES[face].x, Layout.SIDES[face].y, 0)
	if not b.whole and face not in [0, 1]:
		door_way = Vector3(0, 1, 0)
	for k in range(n):
		var way := Vector3(cos(TAU * (k + 1) / n), sin(TAU * (k + 1) / n), 0)
		if not b.sees(way):
			continue
		var tone := lit(Color8(244, 232, 210), Vector3(roundf(way.x * 0.75), roundf(way.y * 0.75), 0))
		b.patch([low[k], low[(k + 1) % n], top[(k + 1) % n], top[k]], tone)
		b.line([top[k], low[k]], way, 0.08, 0.08, 0.05, bark.darkened(0.5))
		var m: Vector3 = (low[k] + low[(k + 1) % n]) / 2 + way * 0.02
		var side := Vector3(-way.y, way.x, 0)
		var here := way.dot(door_way) > 0.93
		if here or k % 2 == 0:                               # a door or a window with a pointed arch
			var h := (high - floor_) * (0.8 if here else 0.42)
			var foot := Vector3(0, 0, 0.0 if here else (high - floor_) * 0.36)
			var w := room * (0.2 if here else 0.14)
			var arch := [m + foot - side * w, m + foot + side * w, m + foot + side * w + Vector3(0, 0, h * 0.6), m + foot + Vector3(0, 0, h), m + foot - side * w + Vector3(0, 0, h * 0.6)]
			b.patch(arch, bark.darkened(0.25) if here else Color8(252, 232, 170))
			b.line(arch + [arch[0]], way, 0.06, 0.06)
	b.line(low + [low[0]], Vector3(0, 0, 1), 0.06, 0.06, 0.1)
	for k in range(n):                                       # a rail
		var way := Vector3(cos(TAU * (k + 1) / n), sin(TAU * (k + 1) / n), 0)
		if b.sees(way) and way.dot(door_way) < 0.93:
			var up := Vector3(0, 0, 0.36)
			b.line([rim[k], rim[k] + up], way, 0.07, 0.06)
			b.line([rim[k] + up, rim[(k + 1) % n] + up * 1.0], way, 0.07, 0.07, 0.0, bark.darkened(0.45))
			b.line([rim[k], rim[(k + 1) % n] + up], way, 0.035, 0.035)
	b.body(Rect2(Vector2(c.x - room, c.y - room), Vector2(room, room) * 2), floor_ - 0.2, high + r * 1.3)
	_cone(Vector2(c.x, c.y), room * 1.42, high - 0.08, room * 0.95, leaves.lerp(Color8(150, 176, 158), 0.45))
	# --- the stair, from the door on the ground up to the rail ---
	_winding(c, r, floor_, door_way, bark)
	# --- boughs and leaves over and beside the roof ---
	var tip := high + room * 0.62
	b.post([c + Vector3(-0.1, 0.05, tip + r * 0.5), c + Vector3(0, 0, high + room * 0.45)], thick * 0.5, thick * 0.62, bark)      # the trunk goes on through the roof
	for way: Vector2 in [Vector2(-0.7, 0.55), Vector2(0.7, -0.6), Vector2(0.4, 0.3)]:
		b.post([c + Vector3(way.x * r, way.y * r, tip + r * 0.42), c + Vector3(way.x * r * 0.4, way.y * r * 0.4, tip + r * 0.22), c + Vector3(0, 0, tip + r * 0.02)], 0.06, thick * 0.3, bark)
	for p: Array in [[-1.0, 0.45, 0.3, 0.6], [0.6, -0.9, 0.36, 0.62], [-0.3, -0.3, 1.0, 0.85], [0.5, 0.15, 0.72, 0.56], [-0.35, 0.6, 0.62, 0.52], [1.05, -0.4, 0.1, 0.4], [-0.72, 0.98, 0.06, 0.4]]:
		var spot := c + Vector3(p[0] * r, p[1] * r, tip + p[2] * r * 0.8)
		b.puff(spot, p[3] * r * 1.1, leaves)
	var s := Flank.new(face if face in [0, 1] else 0, Rect2(Vector2.ZERO, size))
	for k: float in ([-0.9, 0.0, 0.9] if role == "inn" else [-0.8]):      # lights hang from the floor
		var a := atan2(door_way.y, door_way.x) + k
		_glow(c + Vector3(cos(a) * r * 0.94, sin(a) * r * 0.94, floor_ - 0.5))
	if st.role:
		_banner(st.role, CLOTHS.get(st.role.get_slice("_", 1), leaves) if role == "shop" else leaves if role == "inn" else GOLD)


func _glow(p: Vector3) -> void:
	b.line([p + Vector3(0, 0, 0.4), p], Vector3(1, 1, 0), 0.03, 0.03)
	b.dot(p, Vector3(1, 1, 0), 0.24, Color8(250, 226, 140, 120))
	b.dot(p, Vector3(1, 1, 0), 0.13, Color8(214, 176, 90))
	b.dot(p, Vector3(1, 1, 0), 0.09, Color8(254, 240, 180))


## Steps around the trunk that end at the rail before the door.
func _winding(c: Vector3, r: float, top: float, way: Vector3, bark: Color) -> void:
	var turn := atan2(way.y, way.x)
	var n := maxi(8, roundi(top / 0.2))
	var from := -1.25                                        # how far around it starts
	var steps := []
	for k in range(n):
		var share := (k + 0.5) / n
		var a := turn + from * (1 - share)
		steps.append([Vector3(cos(a), sin(a), 0), share * (top - 0.05), r * lerpf(1.12, 1.1, share)])
	for k in range(n - 1):
		var o: Vector3 = steps[k][0]
		var q: Vector3 = steps[k + 1][0]
		var z: float = steps[k][1]
		var c0: Vector3 = c + o * steps[k][2] * 0.8 + Vector3(0, 0, z)
		var c1: Vector3 = c + o * steps[k][2] * 1.08 + Vector3(0, 0, z)
		var c2: Vector3 = c + q * steps[k][2] * 1.08 + Vector3(0, 0, z)
		var c3: Vector3 = c + q * steps[k][2] * 0.8 + Vector3(0, 0, z)
		b.patch([c1, c2, c2 - Vector3(0, 0, 0.14), c1 - Vector3(0, 0, 0.14)], bark.darkened(0.12))
		b.patch([c0, c1, c2, c3], Color8(240, 220, 190))
		_frame([c0, c1, c2, c3], Vector3(0, 0, 1), 0.05)
		if k % 2 == 0:
			b.line([c1 + Vector3(0, 0, 0.42), c1], o, 0.045, 0.045)
	b.line(steps.map(func(s: Array) -> Vector3: return c + s[0] * s[2] * 1.08 + Vector3(0, 0, s[1] + 0.42)), Vector3(way.x, way.y, 1), 0.07, 0.06, 0.0, bark.darkened(0.45))


func _pool(c: Vector3, r: float) -> void:
	var rim := range(14).map(func(k: int) -> Vector3: return c + Vector3(cos(TAU * k / 14) * r * (1 + 0.1 * sin(k * 2.3)), sin(TAU * k / 14) * r * (1 + 0.1 * cos(k * 1.7)), 0.03))
	b.patch(rim, Color8(190, 214, 228))
	b.line(rim + [rim[0]], Vector3(0, 0, 1), LINE, LINE)
	for k in range(14):
		b.post([rim[k] + Vector3(0, 0, 0.16), rim[k]], 0.15 + 0.06 * (k % 3), 0.18, STONE.darkened(0.04 * (k % 3)))


# -------------------------------------------------- mounds, hides ----
## Half a ball of earth with grass on it.
func _dome(c: Vector2, r: float, tall: float, colour: Color, stretch: float = 1.0) -> void:
	b.body(Rect2(c - Vector2(r, r) * 0.7, Vector2(r, r) * 1.4), 0, tall * 0.7)
	var n := 16
	var rows := 5
	var spot := func(k: int, j: int) -> Vector3:
		var a := TAU * k / n
		var up := PI / 2 * j / rows
		return Vector3(c.x + cos(a) * cos(up) * r * stretch, c.y + sin(a) * cos(up) * r, sin(up) * tall)
	for j in range(rows):
		for k in range(n):
			var a := TAU * (k + 0.5) / n
			var way := Vector3(cos(a), sin(a), 0.4 + 0.5 * j)
			if b.sees(way) or j > 2:
				var shade := colour.lerp(Color8(110, 122, 120), 0.2 * maxf(0, cos(a)) * (1 - j / 5.0) + 0.1 * (1 - j / 5.0)).lightened(0.05 * ((k + j) % 2))
				b.patch([spot.call(k, j), spot.call(k + 1, j), spot.call(k + 1, j + 1), spot.call(k, j + 1)], shade)
	b.line(range(-2, 7).map(func(k: int) -> Vector3: return spot.call(k, 0)), Vector3(1, 1, 0), LINE, LINE, 0.15)
	for a: float in [-PI / 4]:                                # its outline against the sky: the half circle that looks aside
		var line_ := []
		for k in range(-8, 9):
			var up := PI / 2 * (1 - absf(k) / 8.0)
			var s := signf(k) if k else 1.0
			line_.append(Vector3(c.x + cos(a) * cos(up) * r * stretch * s, c.y + sin(a) * cos(up) * r * s, sin(up) * tall))
		b.line(line_, Vector3(1, 1, 0.5), LINE, LINE, 0.1)
	for _k in range(int(r * 14)):
		var a := rnd.randf_range(-PI / 4, PI * 3 / 4)
		var up := rnd.randf_range(0.15, 1.35)
		var p := Vector3(c.x + cos(a) * cos(up) * r * stretch, c.y + sin(a) * cos(up) * r, sin(up) * tall)
		b.line([p, p + Vector3(rnd.randf_range(-0.06, 0.06), 0, rnd.randf_range(0.12, 0.24))], Vector3(1, 1, 0), 0.06, 0.02, 0.0, colour.darkened(0.45), 0.7)


func _mound(st: Layout.Structure) -> void:
	var grass: Color = look.get("grass", Color8(196, 206, 164)).lightened(rnd.randf() * 0.12)
	var role := st.role.get_slice("_", 0)
	var small := minf(size.x, size.y)
	var c := Vector2(size.x / 2, size.y / 2)
	var tall := small * (0.46 if small < 8 else 0.34)
	var stretch := clampf(size.x / size.y, 0.8, 1.3)
	_round_ground(c, small * 0.52)
	_dome(c, small * 0.5 / maxf(1, stretch * 0.9), tall, grass, stretch)
	_chimney(Vector2(c.x - small * 0.14, c.y - small * 0.12), tall * 0.8, tall + 0.6, 0.17, BRICK, role != "temple")
	# the front: a round door in a wall of field stones, with a little roof
	var shown := face if b.whole or face in [0, 1] else 0
	var s := Flank.new(shown, Rect2(Vector2.ZERO, size).grow(-0.12))
	var u := _at_gate(s) if shown == face else s.wide / 2
	b.patch([s.p(u - 1.15, 0), s.p(u + 1.15, 0), s.p(u + 0.95, 1.2), s.p(u + 0.5, 1.6), s.p(u - 0.5, 1.6), s.p(u - 0.95, 1.2)], lit(Color8(226, 214, 196), s.n))
	for _k in range(16):
		var x := rnd.randf_range(-0.98, 0.98)
		var z := rnd.randf_range(0.1, 1.3)
		if Vector2(x, z - 0.55).length() > 0.62 and absf(x) + maxf(0, z - 1.0) < 1.05:
			b.line([s.p(u + x - 0.11, z, 0.01), s.p(u + x, z + 0.08, 0.01), s.p(u + x + 0.11, z, 0.01)], s.n, 0.05, 0.05, 0.0, InkMesh.SUMI, 0.55)
	b.line([s.p(u - 1.15, 0), s.p(u - 0.95, 1.2), s.p(u - 0.5, 1.6), s.p(u + 0.5, 1.6), s.p(u + 0.95, 1.2), s.p(u + 1.15, 0)], s.n, 0.14, 0.13)
	var disc := func(r: float, out: float) -> Array: return range(14).map(func(k: int) -> Vector3: return s.p(u + cos(TAU * k / 14) * r, maxf(0.0, 0.52 + sin(TAU * k / 14) * r), out))
	b.patch(disc.call(0.58, 0.02), DARK.lightened(0.25))
	var tone: Color = CLOTHS.get(st.role.get_slice("_", 1), Color8(150, 178, 146)) if role == "shop" else [Color8(150, 178, 146), Color8(212, 160, 120), Color8(156, 178, 196)][rnd.randi() % 3]
	b.patch(disc.call(0.48, 0.03), lit(tone, s.n))
	b.line(disc.call(0.58, 0.03) + [disc.call(0.58, 0.03)[0]], s.n, 0.07, 0.07)
	b.line(disc.call(0.48, 0.04) + [disc.call(0.48, 0.04)[0]], s.n, 0.05, 0.05)
	b.line([s.p(u, 0.06, 0.04), s.p(u, 0.99, 0.04)], s.n, 0.045, 0.045)
	b.dot(s.p(u + 0.14, 0.52, 0.05), s.n, 0.07, GOLD)
	for k: float in [-0.82, 0.82]:                           # round windows
		if small > 4.5 or k < 0:
			_window(s, u + k * 1.0 - 0.17, 0.55, 0.32, 0.32, 2)
	if role in ["inn", "temple"]:
		_lantern(s.p(u + 0.78, 1.15, 0.12), 0.15)
	if st.role:
		_banner(st.role, tone)


## Houses of those who live by raids: walls of stakes, a crooked roof of hides, horns over the door.
func _hides(st: Layout.Structure) -> void:
	var hide: Color = look.roof if look.roof != GREY else Color8(212, 172, 140)
	hide = hide.lerp([Color8(196, 180, 160), Color8(206, 156, 130), Color8(178, 168, 160)][rnd.randi() % 3], 0.5)
	var role := st.role.get_slice("_", 0)
	var all := Rect2(Vector2.ZERO, size).grow(-0.2)
	var small := minf(size.x, size.y)
	var great := small >= 10
	var tall := 1.5 if not great else 2.3
	look = look.duplicate()
	look.timber = Color8(126, 104, 92)
	look.trim = Color8(170, 140, 116)
	for s: Flank in _sides(all):
		b.patch(s.quad(0, s.wide, 0, tall), lit(Color8(206, 182, 156), s.n))
		var u := 0.0
		while u < s.wide:                                    # rough boards of different heights
			b.line([s.p(u, tall + rnd.randf_range(-0.05, 0.1), 0.01), s.p(u + rnd.randf_range(-0.05, 0.05), 0, 0.01)], s.n, 0.075, 0.06, 0.15, InkMesh.SUMI, 0.75)
			u += rnd.randf_range(0.24, 0.4)
		for z: float in [0.45, tall - 0.3]:
			b.line([s.p(0, z, 0.03), s.p(s.wide, z + rnd.randf_range(-0.08, 0.08), 0.03)], s.n, 0.13, 0.12, 0.1, look.timber)
		if s.id == face:                                     # a flap of hide for a door, and horns above it
			var g := _at_gate(s)
			b.patch([s.p(g - 0.45, 0, 0.04), s.p(g + 0.45, 0, 0.04), s.p(g + 0.36, 1.12, 0.04), s.p(g - 0.36, 1.12, 0.04)], INSIDE.darkened(0.2))
			b.patch([s.p(g - 0.36, 1.12, 0.05), s.p(g + 0.36, 1.12, 0.05), s.p(g + 0.1, 0.3, 0.12), s.p(g - 0.44, 0.02, 0.06)], lit(hide.lightened(0.2), s.n))
			b.line([s.p(g + 0.36, 1.12, 0.06), s.p(g + 0.1, 0.3, 0.13), s.p(g - 0.44, 0.02, 0.07)], s.n, 0.06, 0.05)
			for k: float in [-1.0, 1.0]:
				b.post([s.p(g + k * 0.08, 1.24, 0.14), s.p(g + k * 0.36, 1.3, 0.16), s.p(g + k * 0.5, 1.62, 0.16)], 0.09, 0.02, Color8(244, 236, 214))
				b.post([s.p(g + k * 0.5, 1.25, 0.05), s.p(g + k * 0.47, 0, 0.05)], 0.07, 0.09, look.timber)
		else:
			_hole(s, s.wide / 2, 0.62, 0.5, 0.34, Color8(244, 196, 120), Color8(190, 160, 134))
		b.line([s.p(0, 0), s.p(s.wide, 0)], s.n, LINE, LINE)
	_roof(all, tall + 0.08, {"over": 0.5, "rise": small * 0.55, "hip": 0.8 if not joined else 0.0, "tiles": "hide", "colour": hide, "sag": 0.3, "lift": 0.5, "ridge": false, "turn": _turn(all), "wings": _joined_wings(_turn(all) == 0, 0.35), "face": Color8(206, 182, 156)})
	var top := b.high
	for k: float in [-1.0, 1.0]:                             # poles cross at the top
		b.post([Vector3(size.x / 2 + k * 0.45, size.y / 2 - k * 0.1, top + 0.65), Vector3(size.x / 2 - k * 0.2, size.y / 2 + k * 0.05, top - 0.25)], 0.045, 0.06, look.timber)
	for s: Flank in _sides(all):                              # patches sewn onto the hides
		if s.id in [0, 1] and rnd.randf() < 0.8:
			var p := s.p(s.wide * rnd.randf_range(0.3, 0.7), tall + small * 0.11, -small * 0.13)
			b.patch([p - s.along * 0.26, p + s.along * 0.24, p + s.along * 0.2 - s.n * 0.14 + Vector3(0, 0, 0.36), p - s.along * 0.2 - s.n * 0.14 + Vector3(0, 0, 0.32)], hide.darkened(0.14))
			b.line([p - s.along * 0.26, p + s.along * 0.24, p + s.along * 0.2 - s.n * 0.14 + Vector3(0, 0, 0.36), p - s.along * 0.2 - s.n * 0.14 + Vector3(0, 0, 0.32)], s.n, 0.05, 0.05, 0.3)
	if st.role:
		_banner(st.role, CLOTHS.get(st.role.get_slice("_", 1), Color8(214, 140, 110)) if role == "shop" else Color8(214, 160, 120))


# --------------------------------------------------------- array stones ----
## An array stone: a stele with a crown of clouds on a stepped octagon, eight signs around it. ``awake``: the party has touched it, and it shines.
## The origin is the middle of the column it stands on; the stele stands a little behind it, so that one can step up to it.
func array_stone(awake: bool) -> void:
	var blue := Color8(72, 142, 204) if awake else Color8(146, 150, 164)
	var pale := Color8(172, 214, 244) if awake else Color8(206, 208, 216)
	var ring := func(r: float, z: float, turn: float = PI / 8, n: int = 8) -> Array:
		return range(n).map(func(k: int) -> Vector3: return Vector3(cos(TAU * k / n + turn) * r, sin(TAU * k / n + turn) * r, z))
	b.patch(ring.call(2.25, 0.0).map(func(p: Vector3) -> Vector3: return p + Vector3(0.18, 0.18, 0)), Color8(84, 88, 112, 40))
	for tier: Array in [[2.1, 0.0, 0.16], [1.6, 0.16, 0.34]]:
		var low: Array = ring.call(tier[0], tier[1])
		var top: Array = ring.call(tier[0], tier[2])
		for k in range(8):
			var a := TAU * (k + 0.5) / 8 + PI / 8
			var way := Vector3(cos(a), sin(a), 0)
			if b.sees(way):
				b.patch([low[k], low[(k + 1) % 8], top[(k + 1) % 8], top[k]], STONE.lerp(Color8(120, 122, 146), 0.12 + 0.12 * maxf(0, way.x)))
				b.line([low[k], low[(k + 1) % 8]], way, 0.08, 0.07)
				b.line([top[k], low[k]], way, 0.06, 0.06)
		b.patch(top, STONE.lightened(0.45))
		b.line(top + [top[0]], Vector3(0, 0, 1), 0.075, 0.07)
	if awake:                                                # light lies on the steps
		b.patch(ring.call(1.5, 0.345, 0, 16), Color8(170, 212, 242, 130))
	for r: float in [1.5, 0.98]:
		var line_: Array = ring.call(r, 0.35, 0, 24)
		b.line(line_ + [line_[0]], Vector3(0, 0, 1), 0.06 if awake else 0.045, 0.06 if awake else 0.045, 0.0 if awake else 0.25, blue)
	for k in range(8):                                       # the eight trigrams
		var a := TAU * k / 8
		var out := Vector3(cos(a), sin(a), 0)
		var side := Vector3(-out.y, out.x, 0)
		for j in range(3):
			var m := out * (1.12 + 0.125 * j) + Vector3(0, 0, 0.355)
			if (k >> j) & 1:
				b.line([m - side * 0.17, m + side * 0.17], Vector3(0, 0, 1), 0.075, 0.075, 0.0, blue)
			else:
				b.line([m - side * 0.17, m - side * 0.04], Vector3(0, 0, 1), 0.075, 0.075, 0.0, blue)
				b.line([m + side * 0.04, m + side * 0.17], Vector3(0, 0, 1), 0.075, 0.075, 0.0, blue)
	var lamp := func(p: Vector2) -> void:                     # four small stones hold the array
		var foot := Vector3(p.x, p.y, 0.16)
		b.post([foot + Vector3(0, 0, 0.62), foot], 0.1, 0.13, STONE)
		b.dot(foot + Vector3(0, 0, 0.78), Vector3(1, 1, 0), 0.19, InkMesh.SUMI)
		b.dot(foot + Vector3(0, 0, 0.78), Vector3(1, 1, 0), 0.145, pale)
		if awake:
			b.dot(foot + Vector3(0, 0, 0.78), Vector3(1, 1, 0), 0.34, Color8(150, 204, 246, 90))
	for p: Vector2 in [Vector2(-1.82, 0), Vector2(0, -1.82)]:
		lamp.call(p)
	# --- the stele, on the back of a tortoise ---
	var c := Vector3(-0.42, -0.42, 0.34)
	var shell := Color8(206, 210, 204)
	for p: Vector2 in [Vector2(0.62, -0.42), Vector2(-0.2, 0.62), Vector2(0.45, 0.6)]:
		b.post([c + Vector3(p.x * 0.8, p.y * 0.8, 0.2), c + Vector3(p.x, p.y, 0)], 0.13, 0.12, shell)
	var rim := range(14).map(func(k: int) -> Vector3: return c + Vector3(cos(TAU * k / 14) * 0.78, sin(TAU * k / 14) * 0.7, 0.16))
	var back := range(14).map(func(k: int) -> Vector3: return c + Vector3(cos(TAU * k / 14) * 0.5, sin(TAU * k / 14) * 0.44, 0.52))
	for k in range(14):
		var a := TAU * (k + 0.5) / 14
		if b.sees(Vector3(cos(a), sin(a), 0.5)):
			b.patch([rim[k], rim[(k + 1) % 14], back[(k + 1) % 14], back[k]], shell.darkened(0.1 * maxf(0, cos(a)) + 0.04 * (k % 2)))
			if k % 2 == 0:
				b.line([back[k], rim[k]], Vector3(cos(a), sin(a), 0.5), 0.05, 0.05, 0.1, InkMesh.SUMI, 0.6)
	b.patch(back, shell.lightened(0.2))
	b.line(rim + [rim[0]], Vector3(0, 0, 1), 0.08, 0.08)
	b.line(back + [back[0]], Vector3(0, 0, 1), 0.05, 0.05)
	b.post([c + Vector3(0.42, 0.42, 0.3), c + Vector3(0.68, 0.68, 0.36), c + Vector3(0.88, 0.88, 0.42)], 0.15, 0.17, shell)      # its head looks at whoever comes
	for k: float in [-1.0, 1.0]:
		b.dot(c + Vector3(0.88 + 0.1 * k, 0.88 - 0.1 * k, 0.5), Vector3(1, 1, 0), 0.045, InkMesh.SUMI)
	# it is turned a quarter so that its broad side looks at whoever sees it from the south-east
	var along := Vector3(0.7071, -0.7071, 0)
	var n := Vector3(0.7071, 0.7071, 0)
	if b is Brushes.Facing:
		along = Vector3(1, 0, 0)
		n = Vector3(0, 1, 0)
	var on := func(u: float, z: float, out: float = 0.0) -> Vector3: return c + along * u + n * (0.13 + out) + Vector3(0, 0, z)
	var stone := Color8(240, 240, 244)
	if awake:
		b.puff_light(c + Vector3(0, 0, 1.9), 1.25, Color8(150, 204, 246, 70))
	for far: float in ([-0.26, 0.0] if b.whole else [0.0]):
		b.patch([on.call(-0.46, 0.5, far), on.call(0.46, 0.5, far), on.call(0.43, 2.3, far), on.call(-0.43, 2.3, far)], stone)
	b.patch([on.call(0.46, 0.5), on.call(0.46, 0.5, -0.26), on.call(0.43, 2.3, -0.26), on.call(0.43, 2.3)], Color8(196, 198, 212))
	if b.whole:
		b.patch([on.call(-0.46, 0.5), on.call(-0.46, 0.5, -0.26), on.call(-0.43, 2.3, -0.26), on.call(-0.43, 2.3)], Color8(210, 212, 222))
	b.patch([on.call(-0.31, 0.72, 0.01), on.call(0.31, 0.72, 0.01), on.call(0.3, 2.14, 0.01), on.call(-0.3, 2.14, 0.01)], pale.lightened(0.35))
	_frame([on.call(-0.31, 0.72, 0.015), on.call(0.31, 0.72, 0.015), on.call(0.3, 2.14, 0.015), on.call(-0.3, 2.14, 0.015)], n, 0.045, 0.1, 0.7)
	# the crown: clouds in which two dragons meet over a pearl
	for far: float in ([-0.28, 0.05] if b.whole else [0.05]):
		var crown := [on.call(-0.56, 2.3, far), on.call(0.56, 2.3, far), on.call(0.62, 2.55, far), on.call(0.42, 2.86, far), on.call(0.0, 3.02, far), on.call(-0.42, 2.86, far), on.call(-0.62, 2.55, far)]
		b.patch(crown, stone.darkened(0.04))
		b.line(crown + [crown[0]], n, LINE, LINE)
	for k: float in [-1.0, 1.0]:
		var curl := range(9).map(func(j: int) -> Vector3: return on.call(k * (0.31 + cos(j * 0.72) * (0.22 - 0.02 * j)), 2.58 + sin(j * 0.72) * (0.2 - 0.018 * j), 0.06))
		b.line(curl, n, 0.065, 0.03)
	b.dot(on.call(0.0, 2.66, 0.07), n, 0.14, InkMesh.SUMI)
	b.dot(on.call(0.0, 2.66, 0.08), n, 0.1, blue.lightened(0.2))
	for u: float in [-0.46, 0.46]:
		b.line([on.call(u * 0.95, 2.3), on.call(u, 0.5)], n, LINE, LINE)
	b.line([on.call(0.43, 2.3, -0.26), on.call(0.46, 0.5, -0.26)], along, 0.07, 0.07)
	# three signs, one below the other: the gate of the mountain of heaven
	for sign: Array in [[1.9, [[-0.13, 0.13, 0.13, 0.14], [-0.18, 0.02, 0.18, 0.03], [0, 0.13, -0.02, 0.0], [-0.02, 0.0, -0.17, -0.16], [0.01, 0.0, 0.17, -0.16]]],
			[1.44, [[0, 0.16, 0, -0.12], [-0.16, 0.05, -0.16, -0.13], [0.16, 0.05, 0.16, -0.14], [-0.17, -0.13, 0.17, -0.12]]],
			[0.98, [[-0.12, 0.18, -0.07, 0.1], [-0.16, 0.08, -0.15, -0.16], [-0.04, 0.12, 0.16, 0.12], [0.16, 0.12, 0.15, -0.16], [0.15, -0.16, 0.08, -0.11]]]]:
		for m: Array in sign[1]:
			b.line([on.call(m[0], sign[0] + m[1], 0.03), on.call(m[2], sign[0] + m[3], 0.03)], n, 0.075, 0.05, 0.0, blue.darkened(0.12))
	for p: Vector2 in [Vector2(0, 1.82), Vector2(1.82, 0)]:
		lamp.call(p)
	if awake:                                                # motes rise from it
		for k in range(7):
			var a := TAU * k / 7
			b.dot(Vector3(cos(a) * 1.05, sin(a) * 1.05, 0.7 + (k * 0.37 - floorf(k * 0.37)) * 2.2), Vector3(1, 1, 0), 0.07 + 0.03 * (k % 2), Color8(124, 190, 240, 220))
