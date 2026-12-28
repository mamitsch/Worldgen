class_name Signs
extends RefCounted
## Creatures with their element. The signs here are those on the fixed pictures, of a creature that is steeped in it: flames along its back, ice, lightning, dripping poison, plates of iron, ghost fire,
## blood, or an old sun behind it and moss on its back. They lie on the plain picture, along the edge of the creature, see ``data/edges.json``.
## See ``_signs`` in ``gameui/yaoguai.py``.

const K := 0.92                         # the creature fills this much of its picture
const RIM := 0.011                      # of ink around a sign

static var _made := {}                  # species|aspect -> [mesh behind the creature, mesh on it]
static var _soft: ImageTexture          # a disc; a stroke takes its middle, from rim to rim

var points := PackedVector2Array()
var uvs := PackedVector2Array()
var colours := PackedColorArray()
var indices := PackedInt32Array()


## Draws a species, behind it the layer of its element, which is the same for all. ``box``: where the whole picture lies, ``dots``: how many
## pixels of the screen that is wide. Where the device does not paint, the fixed picture with its signs is there, and as long as there is neither, a blot of ink.
static func draw(on: CanvasItem, species: String, aspect: String, box: Rect2, tint: Color, part: Rect2, dots: float) -> void:
	var painted := Studio.picture(BeastView.strokes(species), dots)
	if painted:
		var layer := Studio.picture("element/" + aspect, dots) if aspect else null
		if layer:
			on.draw_texture_rect(layer, box, false, Color(1, 1, 1, tint.a))
		on.draw_texture_rect(painted, box, false, tint)
		return
	if Studio.paints() or not Studio.fixed():
		blot(on, box, tint.a)
		return
	var signs := of(species, aspect)
	var at := Transform2D(0, box.size, 0, box.position)
	var veil := Color(1, 1, 1, tint.a)
	if signs and signs[0]:
		on.draw_mesh(signs[0], _soft, at, veil)
	on.draw_texture_rect_region(BeastView.atlas(), box, part, tint)
	if signs and signs[1]:
		on.draw_mesh(signs[1], _soft, at, veil)


static func blot(on: CanvasItem, box: Rect2, much: float = 1.0) -> void:
	on.draw_texture_rect(soft(), Rect2(box.position + box.size * Vector2(0.22, 0.35), box.size * Vector2(0.56, 0.5)), false, Color(InkMesh.SUMI, 0.3 * much))


## Both meshes in a square of side 1, or nothing for a plain creature.
static func of(species: String, aspect: String) -> Array:
	if aspect == "":
		return []
	var key := species + "|" + aspect
	if not _made.has(key):
		var edge: Array = Tables.of("edges").get(species, [])
		_made[key] = _paint(edge, aspect) if edge else []
	return _made[key]


static func _paint(edge: Array, aspect: String) -> Array:
	soft()
	var behind := Signs.new()
	var on := Signs.new()
	match aspect:
		"flame":
			for p in _along(edge, 6):
				on._flame(p + Vector2(0, 0.02 * K), 0.075 * K)
			for p: Vector2 in [Vector2(0.10, 0.90), Vector2(0.92, 0.88)]:
				on._flame(p, 0.07 * K)
		"frost":
			var i := 0
			for p in _along(edge, 8):
				on._inlay([p + Vector2(0, 0.03 * K), p + Vector2(0.015 * K * (i % 3 - 1), -(0.07 + 0.035 * (i % 2)) * K)], 0.045 * K, 0.002, Color8(232, 243, 250))
				i += 1
			for p: Vector2 in [Vector2(0.08, 0.22), Vector2(0.90, 0.16), Vector2(0.93, 0.62), Vector2(0.07, 0.66)]:
				for a: float in [0.0, 1.05, 2.1]:
					on.stroke([p - Vector2.from_angle(a) * 0.032 * K, p + Vector2.from_angle(a) * 0.032 * K], 0.012 * K, 0.012 * K, Color8(128, 160, 190))
		"thunder":
			for p: Vector2 in [Vector2(0.14, 0.08), Vector2(0.90, 0.12), Vector2(0.95, 0.56), Vector2(0.10, 0.54)]:
				var s := 0.17 * K
				on._inlay([p, p + Vector2(-0.35, 0.5) * s, p + Vector2(0.15, 0.45) * s, p + Vector2(-0.25, 1) * s], 0.020, 0.005, Color8(222, 184, 84))
			for p in _along(edge, 5):
				on.stroke([p + Vector2(-0.02, 0.05) * K, p + Vector2(0.015, 0.07) * K, p + Vector2(-0.01, 0.10) * K, p + Vector2(0.02, 0.13) * K], 0.018 * K, 0.008 * K, Color8(250, 226, 130))
		"venom":
			for p in _along(edge, 5, true).slice(1):
				on.stroke([p + Vector2(0, -0.03 * K), p + Vector2(0, 0.045 * K)], 0.012 * K, 0.030 * K, Color8(120, 150, 78))
			for c: Array in [[Vector2(0.10, 0.30), 0.040], [Vector2(0.92, 0.26), 0.046], [Vector2(0.90, 0.72), 0.036]]:
				on.stroke(_curl(c[0], c[1] * K), 0.014 * K, 0.007 * K, Color8(122, 150, 84))
			for p in _along(edge, 6):
				on.dot(p + Vector2(0, 0.055 * K), 0.012 * K, Color8(106, 134, 70))
		"iron":
			for p in _along(edge, 7):
				on._inlay([p + Vector2(0, 0.02 * K), p + Vector2(0, -0.05 * K)], 0.032 * K, 0.002, Color8(120, 126, 140))
				on.dot(p + Vector2(0, 0.075 * K), 0.016 * K, InkMesh.SUMI)
				on.dot(p + Vector2(0, 0.075 * K), 0.010 * K, Color8(226, 230, 236))
			for p in _along(edge, 3):
				on.stroke([p + Vector2(-0.03, 0.05) * K, p + Vector2(0.03, 0.045) * K], 0.014 * K, 0.006 * K, Color8(246, 248, 250))
		"yin":
			for p: Vector2 in [Vector2(0.10, 0.34), Vector2(0.90, 0.22), Vector2(0.93, 0.76)]:
				for w: Array in [[0.066, InkMesh.SUMI], [0.048, Color8(164, 206, 204)]]:
					on.stroke([p, p + Vector2(0.012, -0.045) * K, p + Vector2(0, -0.09) * K], w[0] * K, 0.003, w[1])
			var i := 0
			for p: Vector2 in [Vector2(0.14, 0.88), Vector2(0.80, 0.92), Vector2(0.93, 0.50), Vector2(0.12, 0.62)]:
				behind.stroke(_curl(p, 0.055 * K, 1 if i % 2 else -1, i), 0.012, 0.006, Color8(120, 128, 146, 210))
				i += 1
		"blood":
			var i := 0
			for p in _along(edge, 7):
				on.stroke([p + Vector2(0, 0.02 * K), p + Vector2(0.004, 0.09 + 0.05 * (i % 3)) * K], 0.028 * K, 0.012 * K, Color8(150, 60, 60))
				i += 1
			for p in _along(edge, 4, true).slice(1):
				on.dot(p + Vector2(0, 0.012 * K), 0.012 * K, Color8(150, 60, 60))
		"ancient":
			var back := _along(edge, 9)
			var top := 1.0
			for p in back:
				top = minf(top, p.y)
			var sun := Vector2(0.5, maxf(0.40, top + 0.12 * K))
			behind.stroke(range(30).map(func(k: int) -> Vector2: return sun + Vector2.from_angle(lerpf(0.3, 6.4, k / 29.0)) * 0.36 * K), 0.026 * K, 0.012 * K, Color8(206, 172, 106))
			var i := 0
			for p in back:
				on.stroke([p + Vector2(-0.02, 0.012) * K, p + Vector2(0.02, 0.014) * K], 0.034 * K, 0.026 * K, Color8(128, 150, 92))
				on.stroke([p + Vector2(0, 0.02 * K), p + Vector2(0.004, 0.06 + 0.03 * (i % 2)) * K], 0.014 * K, 0.003, Color8(128, 150, 92))
				i += 1
	return [behind.mesh(), on.mesh()]


static func soft() -> ImageTexture:
	if _soft == null:
		var disc := Image.create(64, 64, false, Image.FORMAT_RGBA8)
		for y in range(64):
			for x in range(64):
				disc.set_pixel(x, y, Color(1, 1, 1, smoothstep(1.0, 0.8, Vector2(x - 31.5, y - 31.5).length() / 31.5)))
		disc.generate_mipmaps()
		_soft = ImageTexture.create_from_image(disc)
	return _soft


## Points along the back of a creature, or along its belly, evenly spread from its head to its tail.
static func _along(edge: Array, count: int, low: bool = false) -> Array[Vector2]:
	var line: Array = edge[3 if low else 2]
	var out: Array[Vector2] = []
	for k in range(count):
		var share := (k + 1) / float(count + 1)
		out.append(Vector2(lerpf(edge[0], edge[1], share), line[roundi(share * (line.size() - 1))]))
	return out


static func _curl(at: Vector2, r: float, turn: float = 1.0, start: float = 0.0) -> Array:
	return range(13).map(func(k: int) -> Vector2:
		var a := 7.0 * k / 12
		return at + Vector2.from_angle(start + turn * a) * r * (1 - a / 9))


## A tongue of fire: one outline around three tips, pale at the heart.
func _flame(p: Vector2, s: float) -> void:
	var tips := [[-0.42, 0.95, 0.50], [0.42, 1.05, 0.50], [0.0, 1.65, 0.66]].map(func(t: Array) -> Array:
		return [[p + Vector2(t[0] * 0.5, 0) * s, p + Vector2(t[0] * 1.2, -t[1] * 0.55) * s, p + Vector2(t[0] * 0.8 + 0.10, -t[1]) * s], t[2] * s])
	for t: Array in tips:
		stroke(t[0], t[1] + RIM * 1.3, RIM * 0.8, InkMesh.SUMI)
	for t: Array in tips:
		stroke(t[0], t[1], 0.002, Color8(232, 128, 70))
	stroke([p + Vector2(0, 0.004), p + Vector2(0.02, -0.55) * s], 0.34 * s, 0.002, Color8(252, 232, 184))


## A stroke of colour with ink around it.
func _inlay(line: Array, wide: float, thin: float, colour: Color) -> void:
	stroke(line, wide + RIM, thin + RIM * 0.9, InkMesh.SUMI)
	stroke(line, wide, thin, colour)


func stroke(line: Array, wide: float, thin: float, colour: Color) -> void:
	var first := points.size()
	for i in range(line.size()):
		var way: Vector2 = (line[mini(i + 1, line.size() - 1)] - line[maxi(i - 1, 0)]).normalized()
		var side := way.orthogonal() * lerpf(wide, thin, i / float(line.size() - 1)) / 2
		points.append_array([line[i] - side, line[i] + side])
		uvs.append_array([Vector2(0.5, 0), Vector2(0.5, 1)])
		colours.append_array([colour, colour])
		if i:
			var k := first + i * 2
			indices.append_array([k - 2, k - 1, k, k - 1, k + 1, k])
	dot(line[0], wide / 2, colour)                          # the brush is round
	dot(line[-1], thin / 2, colour)


func dot(at: Vector2, r: float, colour: Color) -> void:
	var first := points.size()
	for c: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.DOWN]:
		points.append(at + (c * 2 - Vector2.ONE) * r)
		uvs.append(c)
		colours.append(colour)
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


func mesh() -> ArrayMesh:
	if points.is_empty():
		return null
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_TEX_UV] = uvs
	parts[Mesh.ARRAY_COLOR] = colours
	parts[Mesh.ARRAY_INDEX] = indices
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	return out
