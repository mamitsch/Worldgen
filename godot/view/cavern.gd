class_name Cavern
extends RefCounted
## The body of the caves for ``EyeView``, a chunk at a time: rock that swells and leans over the party, a roof that rises and falls, loose
## stones along the walls and what hangs above. Beside paved ground, in the cities under the mountains, the stone is dressed.
## It only shows what is there: where one can go is as before, column by column.

const S := World.CHUNK
const LOW := 3.0                     # columns: the roof of a natural cave, at its lowest away from the walls
const HALL := 8.0                    # ... and of a city
const ACROSS := 4                    # squares over a face of a column
const UP := 11
const FACES: Array[Vector2i] = [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]
const VEINS := {"ore": 1, "gem": 2, "arcane": 3}
static var _wall: ArrayMesh
static var _lump: ArrayMesh

var view: EyeView
var key: Vector2i
var g: Ground
var _halls: Array[Rect2i] = []        # of the cities around, from the corner of the chunk
var _roofs := {}                     # corner -> how high the roof is
var _around: int


## Hangs the rock of a chunk on ``node``.
static func put(eye: EyeView, at: Vector2i, node: Node3D, paint: ShaderMaterial) -> void:
	var c := Cavern.new()
	c.view = eye
	c.key = at
	c.g = eye.land._grounds[at]
	c._around = eye.land.world.voxels()
	for h: Halls in eye.land.world.layout.halls_near(Vector2i(posmod(at.x, eye.land.world.w * 16), at.y)):
		c._halls.append(Rect2i(Vector2i(posmod(h.corner.x - at.x * S + c._around / 2, c._around) - c._around / 2, h.corner.y - at.y * S), Vector2i(h.side, h.side)))
	c._make(node, paint)
	node.set_meta("roofs", c._roofs)


static func paint_of() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://view/eye_rock.gdshader")
	for part: String in ["rock", "ground", "hewn", "paving"]:
		m.set_shader_parameter(part, load("res://art/rock/%s.jpg" % part))
	return m


func _open(at: Vector2i) -> bool:
	return not view._rock(key * S + at)


func _paved(at: Vector2i) -> bool:
	var c := key * S + at
	var o: Ground = view.land._grounds.get(LandView.chunk_of(c))
	return o != null and o.top[posmod(c.y, S) * S + posmod(c.x, S)] == "paved"


## A steady number from 0 to 1 for a column.
func _chance(at: Vector2i, k: int) -> float:
	return LandView.steady(posmod(key.x * S + at.x, _around) * 3 + k * 101, key.y * S + at.y + k * 37) / 10000.0


## The height of the roof over the corner in the north-west of a column.
func _roof(at: Vector2i) -> float:
	if _roofs.has(at):
		return _roofs[at]
	var w := Vector2(posmod(key.x * S + at.x, _around), key.y * S + at.y)
	var h := LOW + 0.75 + 0.55 * sin(w.x * 0.31 + sin(w.y * 0.23) * 1.6) + 0.45 * sin(w.y * 0.37 + sin(w.x * 0.19) * 1.9) + 0.5 * (_chance(at, 1) - 0.5)
	for d: Vector2i in [Vector2i.ZERO, Vector2i.LEFT, Vector2i.UP, -Vector2i.ONE]:
		if not _open(at + d):
			h -= 0.55
			break
	h = maxf(h, LOW - 0.4)
	for box in _halls:
		var out := Vector2(maxi(maxi(box.position.x - at.x, at.x - box.end.x), 0), maxi(maxi(box.position.y - at.y, at.y - box.end.y), 0)).length()
		h = maxf(h, lerpf(HALL, h, smoothstep(0.0, 7.0, out)))
	_roofs[at] = h
	return h


## The colour of the stone around an open column: that of the rock there, a little cooler.
func _stone(at: Vector2i) -> Color:
	var c := key * S + at
	var o: Ground = view.land._grounds.get(LandView.chunk_of(c))
	var d: Dictionary = Tables.of("materials").grounds.get(o.top[posmod(c.y, S) * S + posmod(c.x, S)] if o else "", {})
	if d.is_empty() or not (d.rock or d.soil):
		return Color8(204, 199, 196)
	var tint := Color8(int(d.tint[0]), int(d.tint[1]), int(d.tint[2]))
	var grey := Color.from_hsv(tint.h, minf(1.0, tint.s * 2.2), tint.v)      # these tints are washes for paper; rock has more of its colour
	return grey.lerp(Color8(150, 150, 164), 0.30)


func _make(node: Node3D, paint: ShaderMaterial) -> void:
	var flat := EyeView.Parts.new()
	var walls := []                                          # [where, facing, stone, custom]
	var lumps := []                                          # [where, how large, turn, stone, hangs]
	var mouths := {}
	if g is Below:
		for m: Vector2i in g._mouths:
			mouths[Vector2i(posmod(m.x - key.x * S + _around / 2, _around) - _around / 2, m.y - key.y * S)] = true
	for y in range(-1, S + 1):
		for x in range(-1, S + 1):
			var at := Vector2i(x, y)
			var inside := x >= 0 and y >= 0 and x < S and y < S
			if not _open(at):
				if not inside:
					continue
				var beside := false                          # the ground goes on a little under the rock, and so does the roof
				for d: Vector2i in [Vector2i.UP, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT, Vector2i.ONE, -Vector2i.ONE, Vector2i(1, -1), Vector2i(-1, 1)]:
					if _open(at + d):
						_flats(flat, at, Color8(196, 188, 178), 0)
						beside = true
						break
				continue
			if not inside:
				continue
			var paved := g.top[y * S + x] == "paved"
			var tint: Color = view._look(g, [], x, y)[0]
			_flats(flat, at, tint, 1 if paved else 0, g.wet[y * S + x] == 1)
			var walled := false
			for i in range(4):
				if not _open(at + FACES[i]):
					walled = true
					_face(walls, lumps, at, i, paved)
			_loose(lumps, at, walled, paved)
			if mouths.has(at):                               # boulders around the way up
				for k in range(7):
					var a := TAU * k / 7 + 0.4
					var size := 0.28 + 0.22 * _chance(at, k)
					lumps.append([Vector3(x + cos(a) * 1.6, -0.02, y + sin(a) * 1.35), Vector3(size * 1.3, size, size), a * 2, _stone(at), false])
	_hang(node, paint, flat.mesh())
	_hang(node, paint, _many(walls.size(), _grid(), func(m: MultiMesh, k: int) -> void:
		var w: Array = walls[k]
		m.set_instance_transform(k, Transform3D(Basis(Vector3.UP, -w[1] * PI / 2), w[0]))
		m.set_instance_color(k, w[2])
		m.set_instance_custom_data(k, w[3])))
	_hang(node, paint, _many(lumps.size(), lump(), func(m: MultiMesh, k: int) -> void:
		var l: Array = lumps[k]
		m.set_instance_transform(k, Transform3D(Basis(Vector3.RIGHT, PI if l[4] else 0.0) * Basis(Vector3.UP, l[2]) * Basis.from_scale(l[1]), l[0]))
		m.set_instance_color(k, l[3])))


func _hang(node: Node3D, paint: ShaderMaterial, what: Resource) -> void:
	if what == null:
		return
	var on: GeometryInstance3D
	if what is MultiMesh:
		on = MultiMeshInstance3D.new()
		on.multimesh = what
		on.custom_aabb = AABB(Vector3(-2, -1, -2), Vector3(S + 4, HALL + 3, S + 4))
	else:
		on = MeshInstance3D.new()
		on.mesh = what
	on.material_override = paint
	node.add_child(on)


static func _many(count: int, of: Mesh, set_: Callable) -> MultiMesh:
	if count == 0:
		return null
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_colors = true
	m.use_custom_data = true
	m.mesh = of
	m.instance_count = count
	for k in range(count):
		set_.call(m, k)
	return m


## The ground of a column and the roof over it.
func _flats(parts: EyeView.Parts, at: Vector2i, tint: Color, kind: int, wet: bool = false) -> void:
	var a := Vector3(at.x - 0.5, 0, at.y - 0.5)
	parts.quad(a, a + Vector3(1, 0, 0), a + Vector3(1, 0, 1), a + Vector3(0, 0, 1), tint, Vector2(5 if wet else kind, 0))
	var stone := _stone(at) if _open(at) else Color8(170, 166, 170)
	parts.quad(a + Vector3(0, _roof(at), 0), a + Vector3(1, _roof(at + Vector2i.RIGHT), 0), a + Vector3(1, _roof(at + Vector2i.ONE), 1), a + Vector3(0, _roof(at + Vector2i.DOWN), 1), stone, Vector2(2, 0))


## What the end of a face meets: see ``rock.gdshaderinc``.
func _end(at: Vector2i, d: Vector2i, side: Vector2i, paved: bool) -> int:
	var beside := _open(at + side)
	var turns := 1 if not beside else -1 if _open(at + side + d) else 0
	return turns + (3 if paved or _paved(at + side) or _paved(at + side + d) else 0)


func _face(walls: Array, lumps: Array, at: Vector2i, i: int, paved: bool) -> void:
	var d := FACES[i]
	var right := FACES[(i + 1) % 4]
	var c := key * S + at + d
	var o: Ground = view.land._grounds.get(LandView.chunk_of(c))
	var vein := 0
	if o:
		var stuff: Dictionary = Tables.of("materials").grounds[o.top[posmod(c.y, S) * S + posmod(c.x, S)].trim_suffix("#")]
		if not (stuff.rock or stuff.soil):
			vein = VEINS.get(stuff.style, 4)
	var stone := _stone(at)
	stone = stone.darkened(0.0 if d.x == 0 else 0.10)
	walls.append([Vector3(at.x + d.x * 0.5, 0, at.y + d.y * 0.5), i, stone, Color(_end(at, d, -right, paved), _end(at, d, right, paved), vein, 1 if paved else 0)])
	if paved:
		return
	for k in range(3):                                       # stones at its foot
		var u := _chance(at, 5 + i * 3 + k)
		if u < 0.55:
			var size := 0.07 + 0.20 * pow(u / 0.55, 3.0)
			var aside := (_chance(at, 31 + i * 3 + k) - 0.5) * 0.9
			lumps.append([Vector3(at.x + d.x * (0.42 - size * 0.4) + right.x * aside, -0.02, at.y + d.y * (0.42 - size * 0.4) + right.y * aside), Vector3(size * 1.3, size, size), u * 40, stone, false])


## What grows down from the roof, and up from the ground beside a wall.
func _loose(lumps: Array, at: Vector2i, walled: bool, paved: bool) -> void:
	if paved or _halls.any(func(b: Rect2i) -> bool: return b.has_point(at)):
		return
	var u := _chance(at, 2)
	if u < 0.22:
		for k in range(1 + int(u * 14) % 3):
			var v := _chance(at, 60 + k)
			var long := 0.25 + 1.0 * v * v
			var here := Vector2(at) + Vector2(_chance(at, 70 + k), _chance(at, 80 + k)) - Vector2(0.5, 0.5)
			var roof := minf(minf(_roof(at), _roof(at + Vector2i.RIGHT)), minf(_roof(at + Vector2i.DOWN), _roof(at + Vector2i.ONE)))
			lumps.append([Vector3(here.x, roof + 0.35, here.y), Vector3(0.18 + long * 0.22, (long + 0.35) * 1.35, 0.18 + long * 0.22), v * 9, _stone(at), true])
	if walled and u > 0.80:                                  # only in a corner, where nobody walks
		for i in range(4):
			if not _open(at + FACES[i]) and not _open(at + FACES[(i + 1) % 4]):
				var place := Vector2(at) + Vector2(FACES[i] + FACES[(i + 1) % 4]) * 0.33
				var tall := 0.5 + 0.8 * _chance(at, 90)
				lumps.append([Vector3(place.x, -0.04, place.y), Vector3(0.34, tall * 1.35, 0.34), u * 20, _stone(at), false])


## A face of a column from the ground into the roof, looking along z, in squares.
static func _grid() -> ArrayMesh:
	if _wall == null:
		var parts := EyeView.Parts.new()
		var n := ACROSS + 1
		for y in range(UP + 1):
			var h := (y / float(UP)) ** 1.35 * (HALL + 0.8)      # finer near the eyes
			for x in range(n):
				parts.points.append(Vector3(x / float(ACROSS) - 0.5, h, 0))
				parts.colours.append(Color.WHITE)
				parts.uvs.append(Vector2(3, x / float(ACROSS)))
				parts.places.append(Vector2.ZERO)
		for y in range(UP):
			for x in range(ACROSS):
				var a := y * n + x
				parts.indices.append_array(PackedInt32Array([a, a + n + 1, a + 1, a, a + n, a + n + 1]))
		_wall = parts.mesh()
	return _wall


## A stone with a few flat sides, about one unit across; upside down and drawn out it hangs from a roof.
static func lump() -> ArrayMesh:
	if _lump:
		return _lump
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	st.set_smooth_group(-1)
	st.set_uv(Vector2(4, 0))
	st.set_color(Color.WHITE)
	var rings := []
	for row: Array in [[-0.05, 0.50], [0.22, 0.47], [0.52, 0.31]]:
		var ring := []
		for k in range(7):
			var a := TAU * (k + 0.5 * (rings.size() % 2)) / 7
			var r: float = row[1] * (0.86 + 0.28 * absf(sin(k * 2.7 + rings.size() * 1.9)))
			ring.append(Vector3(cos(a) * r, row[0], sin(a) * r))
		rings.append(ring)
	for i in range(2):
		for k in range(7):
			var a: Vector3 = rings[i][k]
			var b: Vector3 = rings[i][(k + 1) % 7]
			var c: Vector3 = rings[i + 1][k]
			var d: Vector3 = rings[i + 1][(k + 1) % 7]
			for v: Vector3 in ([a, c, b, b, c, d] if i == 0 else [a, d, b, a, c, d]):
				st.add_vertex(v)
	for k in range(7):
		for v: Vector3 in [rings[2][k], Vector3(0.06, 0.74, -0.04), rings[2][(k + 1) % 7]]:
			st.add_vertex(v)
	st.generate_normals()
	_lump = st.commit()
	return _lump
