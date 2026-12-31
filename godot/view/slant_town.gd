class_name SlantTown
extends RefCounted
## What people have built, as bodies seen from the south-east and from above: for the slanted view of the land, see ``LandView.slant``.
##
## One unit is one column. ``at(x, y, z)`` lays a point of a body onto the sheet; the origin is the north-west corner of the structure
## on the ground. A structure is made of pieces, each with a place in the order from back to front, so that the party can stand between them.

const PIECE := 3                        # columns of a wall that are drawn as one
const PLASTER := Color8(252, 251, 249)
const SHADE := Color8(226, 226, 234)    # plaster that looks east, away from the light


static func at(x: float, y: float, z: float = 0.0) -> Vector2:
	return LandView.lay(Vector2(x, y)) - Vector2(0, z * LandView.RISE)


## Whether a structure stands up and has to be put in order with the party; fields, ponds and pavement lie flat on the ground.
static func stands(st: Layout.Structure) -> bool:
	return st.kind in [Layout.BUILDING, Layout.WALL, Layout.ENTRANCE] and (st.level >= 0 or st.kind == Layout.BUILDING)      # below the mountains houses stand too


## A node for a structure. ``plants``: [species, column from the corner of the structure, column of the world] of what grows before it.
## Its meta "pieces" lists [node, box in columns from the corner, the screen it covers]; "hides" says whether the party vanishes behind it.
static func paint(st: Layout.Structure, brush: ShaderMaterial, plants: Array = []) -> Node2D:
	var node := Node2D.new()
	var size := Vector2(st.box.size)
	var pieces := []
	var front := size.x + size.y
	var boxes: Array[Rect2] = [Rect2(Vector2.ZERO, size)]
	if st.kind == Layout.WALL and st.label != "gate tower":
		boxes.clear()
		var along := 0 if size.x >= size.y else 1
		var k := 0.0
		while k < size[along]:
			var part := Rect2(Vector2.ZERO, size)
			part.position[along] = k
			part.size[along] = minf(PIECE, size[along] - k)
			boxes.append(part)
			k += PIECE
	var bodies: Array[PackedVector2Array] = []
	for i in range(boxes.size()):
		var box := boxes[i]
		var ink := InkMesh.new(st.box.position.x * 31 + st.box.position.y + i * 131)
		var pictures := InkMesh.new(st.box.position.x + st.box.position.y * 7)
		var brushes := Brushes.Slanted.new(ink, pictures)
		var mason := Masonry.new(brushes, hash(Vector3i(st.box.position.x, st.box.position.y, i)))
		match st.kind:
			Layout.BUILDING when st.ruined:
				_ruin(ink, pictures, size, st.box.position)
			Layout.BUILDING:
				mason.raise(st)
			Layout.WALL:
				mason.wall(box, size, st.ruined, st.label == "gate tower", st.site.race, _span(st))
			Layout.ENTRANCE when st.label == "mountain gate":
				var from := ink.points.size()
				var seen := pictures.points.size()
				TownView._gate(ink, pictures, size, not st.ruined)
				var by := at(size.x / 2, size.y) - Vector2(size.x / 2, size.y)
				for j in range(from, ink.points.size()):
					ink.points[j] += by
				for j in range(seen, pictures.points.size()):
					pictures.points[j] += by
			Layout.ENTRANCE:
				var c := at(size.x / 2, size.y / 2)
				pictures.picture("stair", Rect2(c - Vector2(1.0, 1.0), Vector2(2, 2)))
				if st.role:
					pictures.picture("sign/" + st.role, Rect2(c.x - 0.9, c.y - 2.6, 1.8, 1.8))
		if i == boxes.size() - 1:
			for p: Array in plants:
				LandView.plant_on(pictures, p[0], at(p[1].x + 0.5, p[1].y + 0.5) - Vector2(0, p[3] if p.size() > 3 else 0.0), p[2].x, p[2].y, 1.0)
		bodies.append_array(brushes.bodies)
		var piece := Node2D.new()
		piece.z_index = 2 * int(box.end.x + box.end.y - front)
		var covers := Rect2()
		for part: Array in [[ink, false], [pictures, true]]:
			if part[0].points.size():
				var mesh := MeshInstance2D.new()
				mesh.mesh = part[0].mesh()
				if part[1]:
					Sheet.hang(mesh)
				else:
					mesh.material = brush
				piece.add_child(mesh)
				if not part[1]:
					covers = _around(part[0].points)
		node.add_child(piece)
		pieces.append([piece, box, covers])
	node.set_meta("pieces", pieces)
	node.set_meta("bodies", bodies)
	node.set_meta("hides", st.kind == Layout.BUILDING and not st.ruined)
	return node


## The passage of a gate that this tower spans with a beam: the tower east or south of it does, since it is painted later than whoever walks through.
static func _span(st: Layout.Structure) -> Rect2:
	if st.ruined or (st.passage.end.x != st.box.position.x and st.passage.end.y != st.box.position.y) or not st.passage.has_area():
		return Rect2()
	var at := Vector2(st.passage.position - st.box.position)
	return Rect2(at + Vector2(0, 0.1), Vector2(2.0, 0.8)) if st.passage.size.x == 2 else Rect2(at + Vector2(0.1, 0), Vector2(0.8, 2.0))


static var _stones := {}


## An array stone, dark or shining; the origin is the middle of its column.
static func stone(awake: bool) -> ArrayMesh:
	if not _stones.has(awake):
		var ink := InkMesh.new(5)
		Masonry.new(Brushes.Slanted.new(ink, InkMesh.new()), 5).array_stone(awake)
		_stones[awake] = ink.mesh()
	return _stones[awake]


static func _around(points: PackedVector2Array) -> Rect2:
	var box := Rect2(points[0], Vector2.ZERO)
	for p in points:
		box = box.expand(p)
	return box


## What is left of a house: stumps of its walls around a floor full of stones.
static func _ruin(ink: InkMesh, pictures: InkMesh, size: Vector2, place: Vector2i) -> void:
	var w := size.x
	var d := size.y
	var colour := TownView._colour(Tables.of("houses").ruin)
	ink.spread([at(0, 0), at(w, 0), at(w, d), at(0, d)], colour, Rect2(TownView._place(place), size))
	var stump := func(a: Vector2, b: Vector2, tall: float, shade: Color) -> void:
		var line := [at(a.x, a.y, tall), at(lerpf(a.x, b.x, 0.4), lerpf(a.y, b.y, 0.4), tall * 0.7), at(lerpf(a.x, b.x, 0.7), lerpf(a.y, b.y, 0.7), tall * 0.9), at(b.x, b.y, tall * 0.35)]
		ink.patch([at(a.x, a.y), line[0], line[1], at(lerpf(a.x, b.x, 0.4), lerpf(a.y, b.y, 0.4))], shade)
		ink.patch([at(lerpf(a.x, b.x, 0.4), lerpf(a.y, b.y, 0.4)), line[1], line[2], at(lerpf(a.x, b.x, 0.7), lerpf(a.y, b.y, 0.7))], shade)
		ink.patch([at(lerpf(a.x, b.x, 0.7), lerpf(a.y, b.y, 0.7)), line[2], line[3], at(b.x, b.y)], shade)
		ink.stroke(line, 0.2, 0.1, 0.25)
		ink.stroke([at(a.x, a.y), line[0]], 0.14, 0.1, 0.2)
		ink.stroke([at(a.x, a.y), at(b.x, b.y)], 0.1, 0.07, 0.4)
	stump.call(Vector2(0, 0), Vector2(w * 0.7, 0), 1.0, PLASTER)
	stump.call(Vector2(0, 0), Vector2(0, d), 0.9, SHADE)
	for _k in range(int(w * d / 3)):
		var c := at(pictures.chance.randf() * w, pictures.chance.randf() * d)
		pictures.picture("mark/stone/%d" % (pictures.chance.randi() % 6), Rect2(c - Vector2(0.5, 0.5), Vector2.ONE))
	stump.call(Vector2(w, d), Vector2(w, d * 0.3), 0.6, SHADE)
	stump.call(Vector2(w, d), Vector2(w * 0.45, d), 0.5, PLASTER)


# ----------------------------------------------------------- bridges ----
const RAIL := 0.62                      # how high the rail of a bridge is, in columns


## How far up the sheet the deck of a bridge is at a distance from its first end.
static func deck(b: Bridges.Bridge, far: float) -> float:
	return (b.level + b.arch(far / b.box.size[b.along])) * LandView.STEP + 0.04


## A bridge from bank to bank: of stone on round arches at cities, of wood on posts elsewhere. The origin is its north-west corner at
## height 0 of the land. ``slant``: in the view of the land from the south-east, else straight from above.
static func bridge(b: Bridges.Bridge, brush: ShaderMaterial, slant: bool) -> Node2D:
	var ink := InkMesh.new(b.box.position.x * 17 + b.box.position.y)
	var long := float(b.box.size[b.along])
	var wide := float(b.box.size[1 - b.along])
	var stone := b.stone()
	var water := (b.level - 1) * LandView.STEP
	var on := func(u: float, v: float, up: float) -> Vector2:       # along it, across it, and a height on the sheet
		var p := Vector2(u, v) if b.along == 0 else Vector2(v, u)
		return LandView.lay(p) - Vector2(0, up) if slant else p
	var top := func(u: float, v: float, more: float = 0.0) -> Vector2: return on.call(u, v, deck(b, u) + more * LandView.RISE)
	var n := int(long) * 2
	var plank := Color8(226, 206, 180) if not stone else Color8(240, 238, 234)
	var side := Color8(196, 170, 142) if not stone else Color8(214, 213, 220)
	if slant:                                               # the side that looks at us, and its shadow on the water
		ink.patch([on.call(0.8, wide, water), on.call(long - 0.8, wide, water), on.call(long - 0.8, wide + 1.1, water), on.call(0.8, wide + 1.1, water)], Color8(60, 72, 104, 46))
		var holes := maxi(1, roundi((long - 2) / 5.0))
		var part := (long - 2) / holes
		for k in range(n):
			var u0 := long * k / n
			var u1 := long * (k + 1) / n
			var under := func(u: float) -> float:              # the lower edge of the side: round openings between piers, or a beam
				var over := deck(b, u)
				var base := water if u >= 1 and u <= long - 1 else minf(over, b.level * LandView.STEP)
				if not stone:
					return maxf(base, over - 0.32)
				var x := fmod(clampf(u - 1, 0, long - 2.001), part) / part * 2 - 1
				var room := over - 0.3 - water
				return base if absf(x) > 0.8 or u < 1 or u > long - 1 else maxf(base, water + room * sqrt(1 - (x / 0.8) ** 2))
			ink.patch([top.call(u0, wide), top.call(u1, wide), on.call(u1, wide, under.call(u1)), on.call(u0, wide, under.call(u0))], side)
			ink.stroke([on.call(u0, wide, under.call(u0)), on.call(u1, wide, under.call(u1))], 0.09, 0.08, 0.05, InkMesh.SUMI, 0.8)
		if not stone:                                       # posts in the water
			for k in range(1, holes + 1):
				var u := 1 + (long - 2) * k / (holes + 1)
				ink.stroke([top.call(u, wide), on.call(u, wide, water - 0.1)], 0.22, 0.2, 0.05, Color8(150, 122, 100), 1.0)
				ink.stroke([top.call(u + 0.1, wide), on.call(u + 0.1, wide, water - 0.1)], 0.07, 0.05)
	_rail(ink, top, long, 0.05, stone)                       # the rail behind
	for k in range(n):
		var u0 := long * k / n
		var u1 := long * (k + 1) / n
		ink.patch([top.call(u0, 0.0), top.call(u1, 0.0), top.call(u1, wide), top.call(u0, wide)], plank)
	for k in range(n + 1):                                   # planks or slabs
		var u := long * k / n
		if not stone or k % 2 == 0:
			ink.stroke([top.call(u, 0.06), top.call(u, wide - 0.06)], 0.06, 0.045, 0.2, InkMesh.SUMI, 0.42)
	for v: float in [0.0, wide]:
		var edge := range(n + 1).map(func(k: int) -> Vector2: return top.call(long * k / n, v))
		ink.stroke(edge, 0.12, 0.1, 0.05)
	_rail(ink, top, long, wide - 0.05, stone)
	var node := Node2D.new()
	var mesh := MeshInstance2D.new()
	mesh.mesh = ink.mesh()
	mesh.material = brush
	node.add_child(mesh)
	return node


## Posts and a rail along one side of a bridge. From above they all lie on its edge.
static func _rail(ink: InkMesh, top: Callable, long: float, v: float, stone: bool) -> void:
	var posts := maxi(2, roundi(long / 2))
	var colour := InkMesh.SUMI if stone else Color8(142, 62, 48)
	for k in range(posts + 1):
		var u := 0.1 + (long - 0.2) * k / posts
		ink.stroke([top.call(u, v, RAIL + (0.16 if k in [0, posts] else 0.05)), top.call(u, v)], 0.17, 0.14, 0.0, InkMesh.SUMI)
		if not stone:
			ink.stroke([top.call(u, v, RAIL + (0.12 if k in [0, posts] else 0.02)), top.call(u, v)], 0.09, 0.08, 0.0, colour, 1.0)
	for high: float in [RAIL, RAIL * 0.5]:
		var line := range(int(long) + 1).map(func(k: int) -> Vector2: return top.call(clampf(k, 0.1, long - 0.1), v, high))
		ink.stroke(line, 0.13 if high == RAIL else 0.08, 0.11 if high == RAIL else 0.06, 0.05, InkMesh.SUMI)
		if not stone and high == RAIL:
			ink.stroke(line, 0.07, 0.06, 0.0, colour, 1.0)
