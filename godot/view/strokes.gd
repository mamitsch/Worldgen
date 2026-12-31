class_name Strokes
extends RefCounted
## What the brush does for a picture: recipes from ``data/strokes``, written by ``tools/build_strokes.py``, and the mesh and the table of
## numbers that ``strokes.gdshader`` paints them from. ``Studio`` does the painting.
##
## A picture is called BOOK/NAME. Its recipe has ``frame`` (scale and offset that bring it to a square of side 1), ``seed``, ``parts`` and the strokes
## ``under`` and ``over`` them. A part is one body: ``limbs`` [points, thicknesses] that flow into each other, washed in the colours ``back`` and
## ``belly``, with ``marks`` on it and a contour around it. Points are x, y, x, y ... A stroke is [points, wide, thin, r, g, b, alpha] and may name
## its brush after that, one of ``BRUSHES``, and how dry that is. Instead of a brush it may be a "dab", a drop of thinned colour, or a "mist" without
## a rim, both with how flat they are, or a "patch" with these corners. ``wash`` and ``rim`` of a part say how thick its wash and how strong its contour is.
##
## A new brush: add its name to BRUSHES and its case to ``covered`` in the shader, then name it in strokes of recipes.

enum {WASH, CONTOUR, STROKE, DROP, PATCH, MIST}
const BRUSHES := ["round", "dry"]
const ACROSS := 256                     # numbers in a row of the table

static var _books := {}                 # book -> {name: its recipe as text}

var mesh := ArrayMesh.new()
var table: ImageTexture

var _numbers := PackedFloat32Array()
var _points := PackedVector2Array()
var _starts := PackedVector2Array()
var _indices := PackedInt32Array()
var _chance := RandomNumberGenerator.new()
var _straight := false                  # its lines keep their corners
var _scale := 1.0
var _offset := Vector2.ZERO
var _paper := 256.0
var _least := 0.0                       # the thinnest line that still shows
var _seed := 0


static func _book(name: String) -> Dictionary:
	if not _books.has(name):
		var rows := {}
		var path := "res://data/strokes/%s.gz" % name
		if FileAccess.file_exists(path):
			for row in FileAccess.get_file_as_bytes(path).decompress_dynamic(-1, FileAccess.COMPRESSION_GZIP).get_string_from_utf8().split("\n"):
				var cut := row.find("\t")
				rows[row.left(cut)] = row.substr(cut + 1)
		_books[name] = rows
	return _books[name]


static func has(picture: String) -> bool:
	picture = picture.get_slice("#", 0)
	return _book(picture.get_slice("/", 0)).has(picture.substr(picture.find("/") + 1))


static func names(book: String) -> Array:
	return _book(book).keys()


## ``name#2`` is the third clump of ``name`` alone, see ``clumps``.
static func recipe(picture: String) -> Dictionary:
	var cut := picture.find("#")
	if cut >= 0:
		var whole := recipe(picture.left(cut))
		var of: Array = clumps(whole)[int(picture.substr(cut + 1))]
		whole.over = of[1].map(func(i: int) -> Array: return whole.over[i])
		return whole
	return JSON.parse_string(_book(picture.get_slice("/", 0))[picture.substr(picture.find("/") + 1)])


## Takes a plant apart into what can stand at different depths: [where its middle is from left to right, its strokes]. The first is the
## stem, with nothing in it for a plant without one. A clump begins with the broad dabs of its leaves and has all the brush lays on them
## before the next. A tree without such dabs is its trunk and what reaches left, up and right of it.
static func clumps(what: Dictionary) -> Array:
	var all := [[0.5, []]]
	var broad := false
	var middles := []
	for i in range(what.over.size()):
		var mark: Array = what.over[i]
		var line: PackedVector2Array = _points_of(mark[0])
		var middle := 0.0
		for p in line:
			middle += p.x / line.size()
		middles.append(middle)
		var is_broad: bool = mark.size() > 7 and mark[7] == "dab" and mark[1] >= 0.08
		if is_broad and not broad:
			all.append([0.0, []])
		broad = is_broad
		all[-1][1].append(i)
	if all.size() == 1 and what.over.size() > 3:            # no leaves in dabs: the first stroke is the trunk
		var rest: Array = all[0][1].slice(1)
		var least: float = rest.map(func(i: int) -> float: return middles[i]).min()
		var most: float = rest.map(func(i: int) -> float: return middles[i]).max()
		all = [[0.5, [0]], [0.0, []], [0.0, []], [0.0, []]]
		for i: int in rest:
			all[1 + clampi(int((middles[i] - least) / maxf(most - least, 1e-6) * 3), 0, 2)][1].append(i)
		all = all.filter(func(c: Array) -> bool: return c == all[0] or not c[1].is_empty())
	for c: Array in all.slice(1):
		var heavy := 0.0
		for i: int in c[1]:
			var weight: float = what.over[i][1]
			c[0] += middles[i] * weight
			heavy += weight
		c[0] /= maxf(heavy, 1e-6)
	return all


static func _points_of(line: Array) -> PackedVector2Array:
	var points := PackedVector2Array()
	for i in range(0, line.size(), 2):
		points.append(Vector2(line[i], line[i + 1]))
	return points


## Lays a recipe out to be shown ``size`` pixels wide and high and painted on a sheet of ``paper`` pixels.
func _init(what: Dictionary, size: int, paper: int) -> void:
	_scale = what.frame[0]
	_offset = Vector2(what.frame[1], what.frame[2])
	_seed = int(what.seed)
	_straight = what.has("straight")
	_paper = paper
	_chance.seed = _seed
	_least = maxf(1.4 / paper, 0.95 / size)
	for mark: Array in what.under:
		_stroke(mark)
	for part: Dictionary in what.parts:
		_part(part, maxf(0.90 / size, 0.0145))
	for mark: Array in what.over:
		_stroke(mark)
	var rows := ceili(_numbers.size() / 4.0 / ACROSS)
	_numbers.resize(rows * ACROSS * 4)
	table = ImageTexture.create_from_image(Image.create_from_data(ACROSS, rows, false, Image.FORMAT_RGBAF, _numbers.to_byte_array()))
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = _points
	parts[Mesh.ARRAY_TEX_UV] = _starts
	parts[Mesh.ARRAY_INDEX] = _indices
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)


func _part(part: Dictionary, rim: float) -> void:
	if part.limbs.is_empty():
		return
	var melt := maxf(1.0 / _paper, part.melt * _scale)
	var fur: float = part.fur * _scale
	var start := _numbers.size() / 4
	_head(WASH, 0, part.limbs.size(), -1, _colour(part.back, part.get("wash", 1.0)), _colour(part.belly, part.get("rim", 1.0)), melt, fur, rim)
	var whole := Rect2()
	for limb: Array in part.limbs:
		var line := _placed(limb[0])
		var thick := PackedFloat32Array()
		for i in range(line.size()):                         # the thicknesses are spread evenly over the points
			var share: float = 0.0 if line.size() == 1 else i / float(line.size() - 1) * (limb[1].size() - 1)
			var k := mini(int(share), limb[1].size() - 1)
			thick.append(lerpf(limb[1][k], limb[1][mini(k + 1, limb[1].size() - 1)], share - k) * _scale)
		var soft := _smooth(line, thick)
		var box := _box(soft[0], soft[1])
		whole = box if limb == part.limbs[0] else whole.merge(box)
		var reach := box.grow(melt * 3 + 6.0 / _paper)
		_numbers.append_array([reach.position.x, reach.position.y, reach.end.x, reach.end.y, maxi(1, soft[0].size() - 1), 0, 0, 0])
		_prints(soft[0], soft[1])
	whole = whole.grow(melt * 0.3 + fur * 0.4 + 0.008 + rim + 1.0 / _paper)
	_lay(start, whole)
	for mark: Array in part.marks:
		_stroke(mark, start, whole)
	if part.get("rim", 1.0) > 0:
		var edge := _numbers.size() / 4
		_head(CONTOUR, 0, 0, start, Color.BLACK, _colour(part.belly, part.get("rim", 1.0)), melt, fur, rim)
		_lay(edge, whole)


## One pull of the brush, or a drop where it has only one point. ``on``: where the part begins on whose body alone it shows.
func _stroke(mark: Array, on: int = -1, within: Rect2 = Rect2(0, 0, 1, 1)) -> void:
	var line := _placed(mark[0])
	var colour := Color8(int(mark[3]), int(mark[4]), int(mark[5]), mini(251, int(mark[6])))
	var start := _numbers.size() / 4
	var how: String = mark[7] if mark.size() > 7 else "round"
	var much: float = mark[8] if mark.size() > 8 else 1.0
	if how == "patch":
		_head(PATCH, 0, line.size(), on, colour)
		for i in range(line.size()):
			var next := line[(i + 1) % line.size()]
			_numbers.append_array([line[i].x, line[i].y, next.x, next.y, 0, 0, 0, 0])
		var none := PackedFloat32Array()
		none.resize(line.size())
		_lay(start, _box(line, none).grow(1.0 / _paper).intersection(within))
		return
	if how in ["dab", "mist"]:
		_drop(MIST if how == "mist" else DROP, line[0], mark[1] * _scale, much, on, colour, within)
		return
	var brush := maxi(0, BRUSHES.find(how))
	if line.size() == 1:
		var r := maxf(_least * 0.55, mark[1] * _scale)
		if r > 0.016 and mark[6] < 255:
			_drop(DROP, line[0], r, 1.0, on, colour, within)
		else:
			_head(STROKE, brush, 1, on, colour)
			_prints(line, PackedFloat32Array([r]))
			_lay(start, Rect2(line[0], Vector2.ZERO).grow(r + 1.0 / _paper).intersection(within))
		return
	var soft: PackedVector2Array = _smooth(line, PackedFloat32Array())[0]
	var from := maxf(_least, mark[1] * _scale)
	var to := maxf(_least * 0.7, mark[2] * _scale)
	var wave := _chance.randf() * 6
	var whole := 0.0
	for i in range(1, soft.size()):
		whole += soft[i].distance_to(soft[i - 1])
	var done := 0.0
	var thick := PackedFloat32Array()
	for i in range(soft.size()):
		if i:
			done += soft[i].distance_to(soft[i - 1])
		var share := done / maxf(whole, 1e-6)
		thick.append(lerpf(from, to, share) / 2 * (1 + 0.16 * sin(wave + share * 9)))
	_head(STROKE, brush, soft.size() - 1, on, colour, Color(0, 0, 0, much if brush else 0.0))
	_prints(soft, thick)
	_lay(start, _box(soft, thick).grow(1.0 / _paper).intersection(within))


func _drop(kind: int, at: Vector2, r: float, flat: float, on: int, colour: Color, within: Rect2) -> void:
	var start := _numbers.size() / 4
	_head(kind, 0, 1, on, colour)
	_numbers.append_array([at.x, at.y, r, _chance.randi() % 99, flat, 0, 0, 0])
	_lay(start, Rect2(at - Vector2(r, r * flat) * 1.4, Vector2(r, r * flat) * 2.8).intersection(within))


static func _colour(of: Array, much: float) -> Color:
	return Color(of[0] / 255.0, of[1] / 255.0, of[2] / 255.0, much)


func _placed(line: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in range(0, line.size(), 2):
		out.append(Vector2(line[i], line[i + 1]) * _scale + _offset)
	return out


## A soft curve through the points, and the thickness on its way: [points, thicknesses].
func _smooth(p: PackedVector2Array, r: PackedFloat32Array) -> Array:
	var last := p.size() - 1
	if last < 2 or _straight:
		return [p, r]
	var out := PackedVector2Array()
	var thick := PackedFloat32Array()
	for i in range(last):
		var before := p[i - 1] if i else 2 * p[0] - p[1]
		var after := p[i + 2] if i + 2 <= last else 2 * p[last] - p[last - 1]
		var steps := clampi(ceili(p[i].distance_to(p[i + 1]) * _paper / 14), 3, 12)
		for s in range(steps):
			var t := s / float(steps)
			out.append(p[i].cubic_interpolate(p[i + 1], before, after, t))
			if r:
				thick.append(lerpf(r[i], r[i + 1], t))
	out.append(p[last])
	if r:
		thick.append(r[last])
	return [out, thick]


static func _box(line: PackedVector2Array, thick: PackedFloat32Array) -> Rect2:
	var box := Rect2(line[0], Vector2.ZERO).grow(thick[0])
	for i in range(1, line.size()):
		box = box.merge(Rect2(line[i], Vector2.ZERO).grow(thick[i]))
	return box


func _head(kind: int, brush: int, many: int, on: int, colour: Color, second: Color = Color.BLACK, melt: float = 0, fur: float = 0, rim: float = 0) -> void:
	_numbers.append_array([kind, brush, many, on, colour.r, colour.g, colour.b, colour.a, second.r, second.g, second.b, second.a, melt, fur, rim, _seed])


func _prints(line: PackedVector2Array, thick: PackedFloat32Array) -> void:
	var done := 0.0
	for i in range(maxi(1, line.size() - 1)):
		var k := mini(i + 1, line.size() - 1)
		var far := done + line[i].distance_to(line[k])
		_numbers.append_array([line[i].x, line[i].y, line[k].x, line[k].y, thick[i], thick[k], done, far])
		done = far


## The box on the sheet in which the piece that begins at ``start`` is painted.
func _lay(start: int, box: Rect2) -> void:
	box = box.intersection(Rect2(0, 0, 1, 1))
	if not box.has_area():
		return
	var first := _points.size()
	_points.append_array([box.position, Vector2(box.end.x, box.position.y), box.end, Vector2(box.position.x, box.end.y)])
	for _k in range(4):
		_starts.append(Vector2(start, 0))
	_indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])
