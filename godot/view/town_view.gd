class_name TownView
extends RefCounted
## Paints what people have built, see ``house``, ``wall``, ``field`` ... in ``gameui/ink.py``. One unit is one column.

const FRONT := Color8(252, 251, 249)
const PEBBLES := 0.15                   # share of paved columns that show a flagstone


## A node for a structure, with its north-west corner in the origin. ``brush``: the material of the strokes.
## ``town``: for the ground of a place, all that stands on it: it is paved around the houses and between the gates.
static func paint(st: Layout.Structure, brush: ShaderMaterial, town: Array = []) -> Node2D:
	var node := Node2D.new()
	var ink := InkMesh.new(st.box.position.x * 31 + st.box.position.y)
	var pictures := InkMesh.new(st.box.position.x + st.box.position.y * 7)
	var size := Vector2(st.box.size)
	if st.level < 0 and st.kind == Layout.YARD:              # the ground below shows its halls itself
		return node
	match st.kind:
		Layout.BUILDING:
			if st.ruined:
				_ruin(ink, pictures, size, st.box.position)
			else:
				_house(ink, size, _roof(st), st.box.position)
				if st.role:
					pictures.picture("sign/" + st.role, Rect2(size.x / 2 - 0.9, size.y / 3 - 0.9, 1.8, 1.8))
		Layout.ENTRANCE when st.label == "mountain gate":
			_gate(ink, pictures, size, not st.ruined)
		Layout.ENTRANCE:
			pictures.picture("stair", Rect2(Vector2.ONE * 0.25, size - Vector2.ONE * 0.5))
			if st.role:
				pictures.picture("sign/" + st.role, Rect2(size.x / 2 - 0.9, -1.55, 1.8, 1.8))
		Layout.WALL:
			_wall(ink, size, st.ruined, st.label == "gate tower")
		Layout.POND:
			_pond(ink, pictures, size)
		Layout.FIELD:
			_field(node, ink, pictures, st)
		_:
			ink.wash(Rect2(Vector2.ZERO, size), Color8(246, 240, 230), _place(st.box.position))
			var paved := _streets(st, town)
			_pave(ink, paved, st.box.size, st.box.position)
			for y in range(st.box.size.y):
				for x in range(st.box.size.x):
					var v := LandView.steady(st.box.position.x + x, st.box.position.y + y)
					if v < PEBBLES * 10000 and (paved.is_empty() or not paved[y * st.box.size.x + x]):
						if town and v % 5 < 3:                  # grass comes up where nobody walks
							pictures.picture("mark/tuft/%d" % (v % 6), Rect2(x - 0.2, y - 0.2, 1.3, 1.3))
						elif not town or v % 5 == 3:
							pictures.picture("mark/paving/%d" % (v % 6), Rect2(x - 0.35, y - 0.35, 1.7, 1.7))
	for part: Array in [[ink, false], [pictures, true]]:
		if part[0].points.size():
			var mesh := MeshInstance2D.new()
			mesh.mesh = part[0].mesh()
			if part[1]:
				Sheet.hang(mesh)
			else:
				mesh.material = brush
			node.add_child(mesh)
	return node


## Which columns of the ground of a place are paved: two around every house, and the ways between the gates. Farms stay earth.
static func _streets(st: Layout.Structure, town: Array) -> PackedByteArray:
	var out := PackedByteArray()
	if town.is_empty() or st.label != "streets":
		return out
	var wide := st.box.size.x
	out.resize(wide * st.box.size.y)
	var fill := func(box: Rect2i, value: int) -> void:
		var part := Rect2i(box.position - st.box.position, box.size).intersection(Rect2i(Vector2i.ZERO, st.box.size))
		for y in range(part.position.y, part.end.y):
			for x in range(part.position.x, part.end.x):
				out[y * wide + x] = value
	var houses := town.filter(func(o: Layout.Structure) -> bool: return o.kind == Layout.BUILDING and o.level == 0)
	for o: Layout.Structure in houses:
		fill.call(o.box.grow(2), 1)
	for o: Layout.Structure in town:
		if o.kind == Layout.GATE:                            # from the gate to the other side
			if o.box.size.x == 2:
				fill.call(Rect2i(o.box.position.x - 1, st.box.position.y, 4, st.box.size.y), 1)
			else:
				fill.call(Rect2i(st.box.position.x, o.box.position.y - 1, st.box.size.x, 4), 1)
	for o: Layout.Structure in houses:                       # what lies below a house nobody sees
		fill.call(o.box, 2)
	return out


## Slabs of stone in rows, some of them worn or gone at the rim.
static func _pave(ink: InkMesh, paved: PackedByteArray, size: Vector2i, at: Vector2i) -> void:
	if paved.is_empty():
		return
	var lies := func(x: int, y: int) -> bool: return x >= 0 and y >= 0 and x < size.x and y < size.y and paved[y * size.x + x] == 1
	for y in range(size.y):
		var x := 0
		while x < size.x:
			if paved[y * size.x + x] != 1:
				x += 1
				continue
			var from := x
			while x < size.x and paved[y * size.x + x] == 1:
				x += 1
			ink.wash(Rect2(from, y, x - from, 1), Color8(232, 229, 224), _place(at) + Vector2(from, y))
			ink.stroke([Vector2(from, y), Vector2(x, y)], 0.055, 0.045, 0.35, InkMesh.SUMI, 0.34)
			if not lies.call(from, y + 1) and y + 1 < size.y and paved[(y + 1) * size.x + from] == 0:
				ink.stroke([Vector2(from, y + 1), Vector2(x, y + 1)], 0.07, 0.06, 0.2, InkMesh.SUMI, 0.5)
			for k in range(from, x + 1):                      # joints, every second row set off by half a slab
				var v := LandView.steady(at.x + k, at.y + y)
				var u := k + (0.5 if y % 2 else 0.0)
				if k == from:
					ink.stroke([Vector2(k, y), Vector2(k, y + 1)], 0.06, 0.05, 0.2, InkMesh.SUMI, 0.45)
				elif u < x and v % 10 < 8:
					ink.stroke([Vector2(u, y), Vector2(u, y + 1)], 0.05, 0.045, 0.2, InkMesh.SUMI, 0.34)
				if u + 1 < x and v % 13 == 0:                # a slab of another shade
					ink.patch([Vector2(u + 0.04, y + 0.04), Vector2(u + 0.96, y + 0.04), Vector2(u + 0.96, y + 0.96), Vector2(u + 0.04, y + 0.96)], Color8(206, 202, 200, 150))


static func _place(at: Vector2i) -> Vector2:
	return Vector2(at.x % 64, at.y % 64)


static func _colour(c: Array) -> Color:
	return Color8(int(c[0]), int(c[1]), int(c[2]))


## The colour of a roof: that of the service in the house, else that of the people who built the place.
static func _roof(st: Layout.Structure) -> Color:
	var t: Dictionary = Tables.of("houses")
	if st.quarter:
		return _colour(t.quarters[st.site.quarter])
	var role := st.role.get_slice("_", 0)
	return _colour(t.roles[role] if t.roles.has(role) else t.roofs[st.site.race])


static func _ruin(ink: InkMesh, pictures: InkMesh, size: Vector2, at: Vector2i) -> void:
	ink.wash(Rect2(Vector2.ZERO, size), _colour(Tables.of("houses").ruin), _place(at))
	for line: Array in [[Vector2(0, size.y - 0.1), Vector2.ZERO], [Vector2.ZERO, Vector2(size.x * 0.7, 0)], [Vector2(size.x, size.y * 0.3), Vector2(size.x, size.y - 0.1)],
			[Vector2(size.x, size.y - 0.1), Vector2(size.x * 0.45, size.y - 0.1)]]:
		ink.stroke(line, 0.25, 0.11, 0.25)
	for _k in range(int(size.x * size.y / 3)):
		var c := Vector2(pictures.chance.randf() * maxf(0, size.x - 1), pictures.chance.randf() * maxf(0, size.y - 1))
		pictures.picture("mark/stone/%d" % (pictures.chance.randi() % 6), Rect2(c, Vector2.ONE))


## A tiled roof with eaves that sweep up, and below it the front of white plaster between dark posts.
static func _house(ink: InkMesh, size: Vector2, roof: Color, at: Vector2i) -> void:
	var rnd := ink.chance
	const WIDE := 0.11
	var front := minf(1.25, size.y / 2)
	var eaves := size.y - front
	var wide := size.x
	ink.patch([Vector2(0.04, eaves), Vector2(wide - 0.04, eaves), Vector2(wide - 0.04, size.y), Vector2(0.04, size.y)], FRONT)
	ink.patch([Vector2(0.04, eaves), Vector2(wide - 0.04, eaves), Vector2(wide - 0.04, eaves + front / 4), Vector2(0.04, eaves + front / 4)], Color8(226, 226, 232))
	var posts := maxi(2, roundi(wide / 2))
	for k in range(posts + 1):
		var x := 0.08 + (wide - 0.16) * k / posts
		ink.stroke([Vector2(x, eaves), Vector2(x, size.y)], WIDE, WIDE * 0.8)
	ink.stroke([Vector2(0.04, size.y - 0.04), Vector2(wide - 0.04, size.y - 0.04)], WIDE * 1.1, WIDE * 0.8, 0.04)
	var door := Rect2(wide / 2 - 0.31, size.y - front + 0.17, 0.62, front - 0.17)
	var x := 0.6
	while x < wide - 0.55:                                  # a lattice before paper windows
		var pane := Rect2(x, eaves + front / 3, 0.7, 0.5)
		if not pane.grow_individual(0.1, 0, 0.1, 0).intersects(door):
			ink.patch([pane.position, Vector2(pane.end.x, pane.position.y), pane.end, Vector2(pane.position.x, pane.end.y)], Color8(250, 238, 204))
			for k in range(4):
				var px := pane.position.x + pane.size.x * k / 3
				ink.stroke([Vector2(px, pane.position.y), Vector2(px, pane.end.y)], 0.045, 0.045)
			for py: float in [pane.position.y, pane.end.y]:
				ink.stroke([Vector2(pane.position.x, py), Vector2(pane.end.x, py)], 0.05, 0.05)
		x += 2
	ink.patch([door.position, Vector2(door.end.x, door.position.y), door.end, Vector2(door.position.x, door.end.y)], Color8(206, 184, 160))
	for px: float in [door.position.x, wide / 2, door.end.x]:
		ink.stroke([Vector2(px, door.position.y), Vector2(px, size.y)], WIDE * 0.8, WIDE * 0.7)
	ink.stroke([door.position - Vector2(0.06, 0), Vector2(door.end.x + 0.06, door.position.y)], WIDE, WIDE)
	var ridge := eaves * 0.4
	ink.wash(Rect2(0, 0, wide, eaves), roof, _place(at))
	ink.patch([Vector2.ZERO, Vector2(wide, 0), Vector2(wide, ridge), Vector2(0, ridge)], Color8(60, 66, 100, 36))       # the far side turns away from the viewer
	x = 0.5
	while x < wide - 0.1:                                   # rows of tiles run down the slope
		for part: Array in [[0.05, ridge], [ridge, eaves - 0.1]]:
			if rnd.randf() < 0.86:
				ink.stroke([Vector2(x, part[0]), Vector2(x + rnd.randf_range(-0.05, 0.05), lerpf(part[0], part[1], rnd.randf_range(0.7, 1)))], 0.08, 0.055, 0.2, InkMesh.SUMI, 0.5)
		x += 0.5
	for line: Array in [[ridge, 1.7, 1.4], [0.05, 1.0, 0.9], [eaves, 2.1, 1.6]]:
		var y: float = line[0]
		ink.stroke([Vector2(-0.14, y - 0.14), Vector2(0.7, y), Vector2(wide - 0.7, y), Vector2(wide + 0.14, y - 0.14)], WIDE * line[1], WIDE * line[2])
	for px: float in [0.0, wide]:
		ink.stroke([Vector2(px, 0), Vector2(px, eaves - 0.1)], WIDE * 1.1, WIDE * 0.9, 0.04)


## A gate in a face of rock: a dark opening between carved pillars, wide enough for wagons.
static func _gate(ink: InkMesh, pictures: InkMesh, size: Vector2, lit: bool) -> void:
	var rnd := ink.chance
	var c := size.x / 2
	var face := [Vector2(-1.2, size.y), Vector2(-0.8, size.y * 0.45), Vector2(size.x * 0.12, -0.3), Vector2(size.x * 0.34, -1.1), Vector2(c, -1.7), Vector2(size.x * 0.68, -1.0),
		Vector2(size.x * 0.9, -0.2), Vector2(size.x + 0.8, size.y * 0.5), Vector2(size.x + 1.2, size.y)]
	ink.patch(face, Color8(188, 188, 200))
	ink.stroke(face, 0.24, 0.12, 0.15)
	for _k in range(16):                                    # clefts in the rock
		var at := Vector2(rnd.randf_range(-0.5, size.x + 0.3), rnd.randf_range(0.6, size.y - 0.8))
		ink.stroke([at, at + Vector2(rnd.randf_range(-0.4, 0.4), rnd.randf_range(0.5, 1.1))], 0.1, 0.03, 0.3, InkMesh.SUMI, 0.5)
	var stone := Color8(222, 218, 214)                       # a portal of squared blocks, one frame within the other
	for k in range(3):
		var wide := 2.75 - 0.45 * k
		var top := -0.75 + 0.5 * k
		ink.patch([Vector2(c - wide, top), Vector2(c + wide, top), Vector2(c + wide, size.y), Vector2(c - wide, size.y)], stone.darkened(0.07 * k))
		_frame(ink, Rect2(c - wide, top, wide * 2, size.y - top), 0.13, 0.1, 0.05)
		if k == 0:
			for row in range(int((size.y - top) / 0.55)):    # joints of the outer pillars
				for x: float in [c - wide, c + wide - 0.45]:
					ink.stroke([Vector2(x, size.y - row * 0.55), Vector2(x + 0.45, size.y - row * 0.55)], 0.06, 0.05, 0.1, InkMesh.SUMI, 0.6)
			ink.patch([Vector2(c - wide, top), Vector2(c + wide, top), Vector2(c + wide, top + 0.42), Vector2(c - wide, top + 0.42)], Masonry.BRONZE)
			_frame(ink, Rect2(c - wide, top, wide * 2, 0.42), 0.09, 0.08, 0.05)
			var u := c - wide + 0.2
			while u < c + wide - 0.4:                        # signs cut into the beam
				ink.stroke([Vector2(u, top + 0.33), Vector2(u, top + 0.1), Vector2(u + 0.28, top + 0.1), Vector2(u + 0.28, top + 0.25), Vector2(u + 0.13, top + 0.25)], 0.055, 0.05)
				u += 0.46
	ink.patch([Vector2(c - 1.4, 0.75), Vector2(c + 1.4, 0.75), Vector2(c + 1.4, size.y), Vector2(c - 1.4, size.y)], Color8(52, 54, 70))
	_frame(ink, Rect2(c - 1.4, 0.75, 2.8, size.y - 0.75), 0.16, 0.13, 0.05)
	if lit:
		for x: float in [c - 2.1, c + 2.1]:                  # a bowl of fire on each side
			ink.dot(Vector2(x, 1.45), 0.42, Color8(250, 206, 120, 110))
			ink.dot(Vector2(x, 1.5), 0.24, Color8(240, 168, 84))
			ink.dot(Vector2(x, 1.38), 0.13, Color8(252, 222, 140))
			ink.patch([Vector2(x - 0.28, 1.62), Vector2(x + 0.28, 1.62), Vector2(x + 0.14, 1.9), Vector2(x - 0.14, 1.9)], Masonry.DARK)
	pictures.picture("stair", Rect2(c - 0.9, size.y - 1.9, 1.8, 1.8))


static func _frame(ink: InkMesh, box: Rect2, wide: float, thin: float, dry: float) -> void:
	var c := [box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y), box.position]
	for k in range(4):
		ink.stroke([c[k], c[k + 1]], wide, thin, dry)


static func _wall(ink: InkMesh, size: Vector2, ruined: bool, tower: bool) -> void:
	var rnd := ink.chance
	ink.patch([Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, size.y)], Color8(232, 228, 222) if ruined else Color8(226, 224, 226))
	if size.x > 1 or size.y > 1:                            # joints of the masonry, only some of them
		for row in range(int(size.y * 2)):
			var y := row / 2.0
			if row and rnd.randf() < 0.75:
				var a := rnd.randf_range(0, 0.3) * size.x
				ink.stroke([Vector2(a, y), Vector2(minf(size.x, a + rnd.randf_range(0.5, 1) * size.x), y)], 0.07, 0.05, 0.25, InkMesh.SUMI, 0.36)
			var x := (row % 2) / 2.0
			while x < size.x:
				if rnd.randf() < 0.5:
					ink.stroke([Vector2(x, y), Vector2(x, y + 0.5)], 0.07, 0.05, 0.15, InkMesh.SUMI, 0.36)
				x += 1
	_frame(ink, Rect2(Vector2.ZERO, size), 0.125, 0.09, 0.45 if ruined else 0.06)
	if tower and not ruined:
		var top := Rect2(Vector2.ONE * 0.25, size - Vector2.ONE * 0.5)
		ink.patch([top.position, Vector2(top.end.x, top.position.y), top.end, Vector2(top.position.x, top.end.y)], Color8(248, 248, 248))
		_frame(ink, top, 0.1, 0.075, 0.05)


static func _pond(ink: InkMesh, pictures: InkMesh, size: Vector2) -> void:
	var c := size / 2
	var shore := []
	for k in range(14):
		var a := TAU * k / 14
		shore.append(c + Vector2(cos(a) * c.x * ink.chance.randf_range(0.9, 1), sin(a) * c.y * ink.chance.randf_range(0.9, 1)))
	ink.patch(shore, Color8(214, 228, 240))
	ink.stroke(shore + [shore[0]], 0.14, 0.09, 0.05)
	for _k in range(maxi(1, int(size.x * size.y / 8))):
		var at := c + Vector2(pictures.chance.randf_range(-0.6, 0.6) * c.x, pictures.chance.randf_range(-0.7, 0.6) * c.y)
		pictures.picture("mark/wave/%d" % (pictures.chance.randi() % 6), Rect2(at, Vector2.ONE * 1.4))


## Furrows with crops, or a meadow.
static func _field(node: Node2D, ink: InkMesh, pictures: InkMesh, st: Layout.Structure) -> void:
	var fields: Dictionary = Tables.of("houses").fields
	var look: Dictionary = fields.get(st.label, fields[""])
	var size := Vector2(st.box.size)
	if not look.grows:
		ink.wash(Rect2(Vector2.ZERO, size), _colour(look.tint), _place(st.box.position))
		for _k in range(int(size.x * size.y / 9)):
			var at := Vector2(pictures.chance.randf() * (size.x - 1.4), pictures.chance.randf() * (size.y - 1.4))
			pictures.picture("mark/tuft/%d" % (pictures.chance.randi() % 6), Rect2(at, Vector2.ONE * 1.4))
		return
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://view/field.gdshader")
	for row: Array in [["grain", Pictures.GRAIN], ["tint", _colour(look.tint)], ["crop", _colour(look.crop)], ["ink", InkMesh.SUMI], ["size", size], ["origin", _place(st.box.position)]]:
		paint.set_shader_parameter(row[0], row[1])
	var sheet := MeshInstance2D.new()
	var quad := QuadMesh.new()
	quad.size = size
	sheet.mesh = quad
	sheet.position = size / 2
	sheet.scale = Vector2(1, -1)
	sheet.material = paint
	node.add_child(sheet)
