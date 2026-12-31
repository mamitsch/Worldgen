class_name InkMesh
extends RefCounted
## Collects strokes, patches and dots and makes one mesh of them for ``ink.gdshader``.

const SUMI := Color8(34, 32, 40)
const PATCH := 20.5
const DOT := 21
const WASH := 23                      # and more: the place in the grain of the paper is added to it

var points := PackedVector2Array()
var uvs := PackedVector2Array()
var colours := PackedColorArray()
var indices := PackedInt32Array()
var chance := RandomNumberGenerator.new()


func _init(seed_value: int = 0) -> void:
	chance.seed = seed_value


## One pull of the brush: it starts ``wide``, ends ``thin`` and skips where it runs ``dry`` (0 to 0.9).
func stroke(line: Array, wide: float, thin: float, dry: float = 0.0, colour: Color = SUMI, alpha: float = 0.9) -> void:
	var length := 0.0
	for i in range(line.size() - 1):
		length += line[i].distance_to(line[i + 1])
	if length <= 0:
		return
	var first := points.size()
	var start := chance.randf() * 50.0
	var wave := chance.randf() * 6.0
	var done := 0.0
	var kind := clampf(roundf(dry * 10), 0, 9) + 0.5
	for i in range(line.size()):
		if i:
			done += line[i].distance_to(line[i - 1])
		var way: Vector2 = (line[mini(i + 1, line.size() - 1)] - line[maxi(i - 1, 0)]).normalized()
		var share := done / length
		var side := way.orthogonal() * lerpf(wide, thin, share) / 2 * (1 + 0.16 * sin(wave + share * 9))
		var at: Vector2 = line[i]
		if i == 0:
			at -= way * wide * 0.3
		elif i == line.size() - 1:
			at += way * thin * 0.3
		points.append_array([at - side, at + side])
		uvs.append_array([Vector2(start + done, kind - 0.45), Vector2(start + done, kind + 0.45)])
		colours.append_array([Color(colour, alpha), Color(colour, alpha)])
		if i:
			var k := first + i * 2
			indices.append_array([k - 2, k - 1, k, k - 1, k + 1, k])


func patch(corners: Array, colour: Color) -> void:
	shaded(corners, corners.map(func(_c: Vector2) -> Color: return colour))


## A convex patch with a colour for each corner. ``grained``: uneven like a wash.
func shaded(corners: Array, shades: Array, grained: bool = false) -> void:
	var first := points.size()
	for i in range(corners.size()):
		points.append(corners[i])
		uvs.append(corners[i] * 1.6 + Vector2(64 + posmod(chance.seed, 64), 704 + WASH) if grained else Vector2(0, PATCH))
		colours.append(shades[i])
		if i > 1:
			indices.append_array([first, first + i - 1, first + i])


## A box in one colour, a little uneven like a wash. ``place``: where it lies in the world, for the grain.
func wash(box: Rect2, colour: Color, place: Vector2 = Vector2.ZERO) -> void:
	var first := points.size()
	for c: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.DOWN]:
		points.append(box.position + c * box.size)
		uvs.append(place + c * box.size + Vector2(0, WASH))
		colours.append(colour)
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


## A wash over any four corners, given as those of ``box`` would be: north-west, north-east, south-east, south-west.
func spread(corners: Array, colour: Color, box: Rect2, shades: Array = []) -> void:
	var first := points.size()
	var k := 0
	for c: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.DOWN]:
		points.append(corners[k])
		uvs.append(box.position + c * box.size + Vector2(0, WASH))
		colours.append(shades[k] if shades else colour)
		k += 1
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


func dot(at: Vector2, r: float, colour: Color) -> void:
	var first := points.size()
	for c: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
		points.append(at + c * r)
		uvs.append(Vector2(c.x, DOT + 0.5 + 0.45 * c.y))
		colours.append(colour)
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


## A picture of the atlas; for meshes that are drawn with the atlas and not with the brush.
func picture(name: String, box: Rect2, colour: Color = Color.WHITE, keep: float = 1.0) -> void:
	var part := Pictures.part(name)
	if keep < 1.0:                                          # only the upper part of it: something stands before its foot
		box.size.y *= keep
		part.size.y *= keep
	var first := points.size()
	points.append_array([box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y)])
	uvs.append_array([part.position, Vector2(part.end.x, part.position.y), part.end, Vector2(part.position.x, part.end.y)])
	colours.append_array([colour, colour, colour, colour])
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


## A picture of the atlas on any four corners: top left, top right, bottom right, bottom left.
func hung(name: String, corners: Array, colour: Color = Color.WHITE) -> void:
	var part := Pictures.part(name)
	var first := points.size()
	points.append_array(corners)
	uvs.append_array([part.position, Vector2(part.end.x, part.position.y), part.end, Vector2(part.position.x, part.end.y)])
	colours.append_array([colour, colour, colour, colour])
	indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])


func mesh() -> ArrayMesh:
	var out := ArrayMesh.new()
	if points.is_empty():
		return out
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_TEX_UV] = uvs
	parts[Mesh.ARRAY_COLOR] = colours
	parts[Mesh.ARRAY_INDEX] = indices
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	return out
