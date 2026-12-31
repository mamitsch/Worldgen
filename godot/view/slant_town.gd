class_name SlantTown
extends RefCounted
## What people have built, as bodies seen from the south-east and from above: for the slanted view of the land, see ``LandView.slant``.
##
## One unit is one column. ``at(x, y, z)`` lays a point of a body onto the sheet; the origin is the north-west corner of the structure
## on the ground. A structure is made of pieces, each with a place in the order from back to front, so that the party can stand between them.

const STOREY := 1.6                    # how tall the walls of a house are, in columns
const EAVES := 0.4                      # how far a roof reaches over its walls
const WALL := 1.5
const TOWER := 2.5
const PIECE := 3                        # columns of a wall that are drawn as one
const PLASTER := Color8(252, 251, 249)
const SHADE := Color8(226, 226, 234)    # plaster that looks east, away from the light
const WOOD := Color8(206, 184, 160)
const PAPER := Color8(250, 238, 204)
const LINE := 0.11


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
	for i in range(boxes.size()):
		var box := boxes[i]
		var ink := InkMesh.new(st.box.position.x * 31 + st.box.position.y + i * 131)
		var pictures := InkMesh.new(st.box.position.x + st.box.position.y * 7)
		match st.kind:
			Layout.BUILDING when st.ruined:
				_ruin(ink, pictures, size, st.box.position)
			Layout.BUILDING:
				_house(ink, pictures, st)
			Layout.WALL:
				_wall(ink, box, size, st.ruined, st.label == "gate tower")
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
	var top := STOREY + 0.8
	node.set_meta("outline", PackedVector2Array([at(0, size.y), at(size.x, size.y), at(size.x, 0), at(size.x, 0, top), at(0, 0, top), at(0, size.y, top)]))
	node.set_meta("hides", st.kind == Layout.BUILDING and not st.ruined)
	return node


static func _around(points: PackedVector2Array) -> Rect2:
	var box := Rect2(points[0], Vector2.ZERO)
	for p in points:
		box = box.expand(p)
	return box


## A line along the edge of a roof, with ends that sweep up.
static func _swept(ink: InkMesh, a: Vector2, b: Vector2, wide: float, thin: float) -> void:
	var way := (b - a).normalized()
	ink.stroke([a - way * 0.16 - Vector2(0, 0.15), a + way * 0.5, b - way * 0.5, b + way * 0.16 - Vector2(0, 0.15)], wide, thin)


## Posts, a rail, paper windows behind a lattice and perhaps a door on one side of a house. ``on``: from a place along the wall and a height to the sheet.
static func _side(ink: InkMesh, on: Callable, wide: float, tall: float, colour: Color, door: bool) -> void:
	ink.patch([on.call(0.0, 0.0), on.call(wide, 0.0), on.call(wide, tall), on.call(0.0, tall)], colour)
	var gate := Rect2(floorf(wide / 2) + 0.5 - 0.42, 0, 0.84, 1.15)      # before the column of ``Layout.before``
	var x := 0.55
	while x < wide - 0.9:
		var pane := Rect2(x, 0.55, 0.7, 0.6)
		if not (door and pane.grow_individual(0.15, 1, 0.15, 1).intersects(gate)):
			ink.patch([on.call(pane.position.x, pane.position.y), on.call(pane.end.x, pane.position.y), on.call(pane.end.x, pane.end.y), on.call(pane.position.x, pane.end.y)], PAPER)
			for k in range(4):
				var px := pane.position.x + pane.size.x * k / 3
				ink.stroke([on.call(px, pane.position.y), on.call(px, pane.end.y)], 0.045, 0.045)
			for pz: float in [pane.position.y, pane.end.y]:
				ink.stroke([on.call(pane.position.x, pz), on.call(pane.end.x, pz)], 0.05, 0.05)
		x += 2
	var posts := maxi(1, roundi(wide / 2.5))
	for k in range(posts + 1):
		var px := 0.04 + (wide - 0.08) * k / posts
		ink.stroke([on.call(px, tall), on.call(px, 0.0)], LINE, LINE * 0.8)
	ink.stroke([on.call(0.0, 0.0), on.call(wide, 0.0)], LINE * 1.1, LINE * 0.8, 0.04)
	if door:
		ink.patch([on.call(gate.position.x, 0.0), on.call(gate.end.x, 0.0), on.call(gate.end.x, gate.end.y), on.call(gate.position.x, gate.end.y)], WOOD)
		for px: float in [gate.position.x, wide / 2, gate.end.x]:
			ink.stroke([on.call(px, gate.end.y), on.call(px, 0.0)], LINE * 0.8, LINE * 0.7)
		ink.stroke([on.call(gate.position.x - 0.08, gate.end.y), on.call(gate.end.x + 0.08, gate.end.y)], LINE, LINE)


## A house of plaster and posts under a tiled roof. The ridge runs along the longer side; the door is in the south.
static func _house(ink: InkMesh, pictures: InkMesh, st: Layout.Structure) -> void:
	var rnd := ink.chance
	var w := float(st.box.size.x)
	var d := float(st.box.size.y)
	var tall := STOREY + (0.35 if st.role.begins_with("temple") or st.role == "inn" else 0.0)
	var roof := TownView._roof(st)
	var dim := roof.darkened(0.12)
	var o := EAVES
	var long := w >= d                                     # the ridge runs from west to east
	var span := d if long else w
	var top := tall + clampf(span * 0.3, 0.8, 1.8)
	var low := tall - 0.16
	var place := Rect2(TownView._place(st.box.position), Vector2(w, d))
	var south := func(x: float, z: float) -> Vector2: return at(x, d, z)
	var east := func(y: float, z: float) -> Vector2: return at(w, y, z)
	ink.patch([at(-0.3, 0.2), at(w + 0.5, 0.2), at(w + 0.5, d + 0.5), at(-0.3, d + 0.5)], Color8(90, 92, 110, 26))       # its shadow on the ground
	# --- the slope that looks away, the walls, the gable ---
	var far := [at(-o, d / 2, top), at(w + o, d / 2, top), at(w + o, -o, low), at(-o, -o, low)] if long else [at(w / 2, -o, top), at(w / 2, d + o, top), at(-o, d + o, low), at(-o, -o, low)]
	ink.patch(far, dim)
	var step := Vector2(st.door - st.box.position)          # a slab of stone before the door, also where the door looks away from us
	ink.patch([at(step.x + 0.1, step.y + 0.1), at(step.x + 0.9, step.y + 0.1), at(step.x + 0.9, step.y + 0.9), at(step.x + 0.1, step.y + 0.9)], Color8(236, 232, 224))
	for k in range(4):
		var c := [Vector2(0.1, 0.1), Vector2(0.9, 0.1), Vector2(0.9, 0.9), Vector2(0.1, 0.9)]
		ink.stroke([at(step.x + c[k].x, step.y + c[k].y), at(step.x + c[(k + 1) % 4].x, step.y + c[(k + 1) % 4].y)], 0.07, 0.05, 0.2, InkMesh.SUMI, 0.6)
	_side(ink, south, w, tall, PLASTER, st.face == 0)
	_side(ink, east, d, tall, SHADE, st.face == 1)
	var gable := [east.call(0.0, tall), east.call(d, tall), east.call(d / 2, top)] if long else [south.call(0.0, tall), south.call(w, tall), south.call(w / 2, top)]
	ink.patch(gable, SHADE if long else PLASTER)
	ink.stroke([gable[2], (gable[0] + gable[1]) / 2], LINE, LINE * 0.8)
	ink.stroke([gable[0], gable[1]], LINE, LINE * 0.8)
	# --- the part of the far slope that reaches over the gable, then the slope that looks at us ---
	var near: Array
	var ridge: Array
	if long:
		ink.patch([at(w, d / 2, top), at(w + o, d / 2, top), at(w + o, -o, low), at(w, -o, low)], dim)
		near = [at(-o, d / 2, top), at(w + o, d / 2, top), at(w + o, d + o, low), at(-o, d + o, low)]
		ridge = [near[0], near[1]]
	else:
		ink.patch([at(w / 2, d, top), at(w / 2, d + o, top), at(-o, d + o, low), at(-o, d, low)], dim)
		near = [at(w / 2, -o, top), at(w / 2, d + o, top), at(w + o, d + o, low), at(w + o, -o, low)]
		ridge = [near[0], near[1]]
	var soft := Color(roof.lerp(Color8(120, 124, 150), 0.16), 1)
	ink.spread([near[0], near[1], near[2], near[3]], roof, place, [roof, roof, soft, soft])
	var rows := int((w if long else d) + 2 * o) * 2
	for k in range(1, rows):                                # rows of tiles run down the slope
		if rnd.randf() < 0.86:
			var share := float(k) / rows
			var a: Vector2 = near[0].lerp(near[1], share)
			var b: Vector2 = near[3].lerp(near[2], share)
			ink.stroke([a.lerp(b, 0.04), a.lerp(b, rnd.randf_range(0.7, 0.97))], 0.08, 0.055, 0.2, InkMesh.SUMI, 0.5)
	_swept(ink, near[3], near[2], LINE * 2.0, LINE * 1.5)   # the eaves
	_swept(ink, ridge[0], ridge[1], LINE * 1.8, LINE * 1.4)
	ink.stroke([near[1], near[2]], LINE * 1.2, LINE * 0.9, 0.04)
	ink.stroke([near[0], near[3]], LINE * 1.2, LINE * 0.9, 0.04)
	ink.stroke([far[1], far[2]] if long else [far[1], far[2]], LINE * 1.2, LINE * 0.9, 0.04)
	if st.role:                                             # the sign of the house on its roof
		var c: Vector2 = (near[0] + near[1] + near[2] + near[3]) / 4
		var right: Vector2 = (near[1] - near[0]).normalized() * 0.6
		var down: Vector2 = (near[3] - near[0]).normalized() * minf(0.6, near[0].distance_to(near[3]) * 0.42)
		if not long:
			right = -right
		pictures.hung("sign/" + st.role, [c - right - down, c + right - down, c + right + down, c - right + down] if long else [c - down - right, c - down + right, c + down + right, c + down - right])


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


## A piece of a wall of stone, or a tower at a gate. ``whole``: the size of the wall it belongs to.
static func _wall(ink: InkMesh, box: Rect2, whole: Vector2, ruined: bool, tower: bool) -> void:
	var rnd := ink.chance
	var tall := (TOWER if tower else WALL) * (0.55 if ruined else 1.0)
	var a := box.position
	var b := box.end
	var dry := 0.45 if ruined else 0.06
	ink.patch([at(a.x - 0.2, b.y), at(b.x + 0.3, b.y), at(b.x + 0.3, b.y + 0.35), at(a.x - 0.2, b.y + 0.35)], Color8(90, 92, 110, 30))
	ink.patch([at(a.x, b.y), at(b.x, b.y), at(b.x, b.y, tall), at(a.x, b.y, tall)], Color8(232, 230, 230))             # looks south
	ink.patch([at(b.x, a.y), at(b.x, b.y), at(b.x, b.y, tall), at(b.x, a.y, tall)], Color8(208, 207, 216))             # looks east
	ink.patch([at(a.x, a.y, tall), at(b.x, a.y, tall), at(b.x, b.y, tall), at(a.x, b.y, tall)], Color8(244, 242, 238))  # the walk on top
	for face in range(2):                                   # joints of the masonry, only some of them
		var wide := box.size.x if face == 0 else box.size.y
		var on := func(u: float, z: float) -> Vector2: return at(a.x + u, b.y, z) if face == 0 else at(b.x, a.y + u, z)
		for row in range(1, int(tall * 2)):
			var z := row / 2.0
			if rnd.randf() < 0.7:
				var from := rnd.randf_range(0, 0.3) * wide
				ink.stroke([on.call(from, z), on.call(minf(wide, from + rnd.randf_range(0.5, 1) * wide), z)], 0.07, 0.05, 0.25, InkMesh.SUMI, 0.36)
			var u := (row % 2) / 2.0 + 0.5
			while u < wide:
				if rnd.randf() < 0.5:
					ink.stroke([on.call(u, z), on.call(u, z - 0.5)], 0.07, 0.05, 0.15, InkMesh.SUMI, 0.36)
				u += 1
	var along_x := whole.x >= whole.y
	var first := a.x <= 0.01 if along_x else a.y <= 0.01
	var last := b.x >= whole.x - 0.01 if along_x else b.y >= whole.y - 0.01
	var lines := []
	if along_x or tower:
		lines += [[at(a.x, b.y, tall), at(b.x, b.y, tall)], [at(a.x, b.y), at(b.x, b.y)], [at(a.x, a.y, tall), at(b.x, a.y, tall)]]
	if not along_x or tower:
		lines += [[at(b.x, a.y, tall), at(b.x, b.y, tall)], [at(b.x, a.y), at(b.x, b.y)], [at(a.x, a.y, tall), at(a.x, b.y, tall)]]
	if first or tower:
		lines += [[at(a.x, b.y, tall), at(a.x, b.y)], [at(a.x, a.y, tall), at(a.x, b.y, tall)]] if along_x else [[at(b.x, a.y, tall), at(b.x, a.y)], [at(a.x, a.y, tall), at(b.x, a.y, tall)]]
	if last or tower:
		lines += [[at(b.x, b.y, tall), at(b.x, b.y)], [at(b.x, a.y, tall), at(b.x, b.y, tall)], [at(b.x, a.y, tall), at(b.x, a.y)], [at(b.x, a.y), at(b.x, b.y)], [at(a.x, b.y, tall), at(b.x, b.y, tall)], [at(a.x, b.y, tall), at(a.x, b.y)], [at(a.x, b.y), at(b.x, b.y)]]
	for line: Array in lines:
		ink.stroke(line, 0.125, 0.09, dry)
	if tower and not ruined:                                # battlements: a second, smaller walk on top
		var c := [at(a.x + 0.3, a.y + 0.3, tall + 0.3), at(b.x - 0.3, a.y + 0.3, tall + 0.3), at(b.x - 0.3, b.y - 0.3, tall + 0.3), at(a.x + 0.3, b.y - 0.3, tall + 0.3)]
		var foot := [at(a.x + 0.3, b.y - 0.3, tall), at(b.x - 0.3, b.y - 0.3, tall), at(b.x - 0.3, a.y + 0.3, tall)]
		ink.patch([foot[0], foot[1], c[2], c[3]], Color8(232, 230, 230))
		ink.patch([foot[1], foot[2], c[1], c[2]], Color8(208, 207, 216))
		ink.patch(c, Color8(248, 248, 248))
		for k in range(4):
			ink.stroke([c[k], c[(k + 1) % 4]], 0.1, 0.075, 0.05)
		ink.stroke([c[2], foot[1]], 0.1, 0.075, 0.05)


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
