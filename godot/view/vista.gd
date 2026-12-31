class_name Vista
extends SubViewport
## Paints a ``Scenery`` in ink, once for a fight and again when the size of the screen changes; until then it is a picture like any other and costs
## nothing. All of it is brush strokes, washes and the plants of ``Sheet``, so it is sharp at every size.

const HORIZON := 1 - Scenery.LAND
const UNIT := 20.0                      # the strokes are laid out in units of which the picture is this many high
const SKY := 1.16                       # it reaches a little below the horizon, where the ground begins as mist
const HIGH := 68.0                      # degrees above the horizon at the upper edge
const FAINT := [0.34, 0.5, 0.62]        # how strong the ridges are
const LARGE := 0.13                     # what is wider than this share of the height gets a picture of its own size
const RIDGE := Color8(64, 72, 98)
const SUN := 0.078                      # radius as a share of the height
const MOON := 0.074
const SEAL := Color8(168, 32, 38)

var scenery: Scenery = null
var took := 0.0                         # milliseconds to lay it out

var _sky := ColorRect.new()
var _hills := Node2D.new()
var _land := Node2D.new()
var _seal := Node2D.new()
var _brush := Pictures.brush()
var _laid := Vector2.ZERO
var _awaits := {}                       # pictures of single trees that are still to be painted


func _init() -> void:
	disable_3d = true
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	_sky.material = ShaderMaterial.new()
	_sky.material.shader = preload("res://view/sky.gdshader")
	_sky.material.set_shader_parameter("grain", Pictures.GRAIN)
	add_child(_sky)
	add_child(_hills)
	add_child(_land)
	add_child(_seal)
	var ink := InkMesh.new(5)
	ink.patch([Vector2.ZERO, Vector2(1, 0.03), Vector2(0.98, 1), Vector2(0.02, 0.98)], SEAL)
	ink.stroke([Vector2(0.18, 0.40), Vector2(0.82, 0.38)], 0.10, 0.08, 0, Color.WHITE, 1)
	ink.stroke([Vector2(0.50, 0.16), Vector2(0.50, 0.80)], 0.11, 0.09, 0, Color.WHITE, 1)
	ink.stroke([Vector2(0.28, 0.80), Vector2(0.72, 0.79)], 0.10, 0.09, 0, Color.WHITE, 1)
	_seal.add_child(_strokes(ink))
	Studio.me().painted.connect(func(what: String) -> void:
		if scenery and (what == "ink" or _awaits.has(what)):
			_awaits.erase(what)
			_laid = Vector2.ZERO)


## Shows something else, from the next ``fit`` on; null lets it go.
func show_scenery(what: Scenery) -> void:
	scenery = what
	_laid = Vector2.ZERO
	if what == null:
		_clear()


## The picture for a stage of this size, ``dots`` pixels of the screen to one of its own.
func fit(stage: Vector2, dots: float) -> Texture2D:
	var pixels := (stage * dots).ceil().max(Vector2(16, 16)).min(Vector2(4096, 4096))
	if pixels != _laid:
		_laid = pixels
		size = Vector2i(pixels)
		var began := Time.get_ticks_usec()
		_lay(pixels, dots)
		took = (Time.get_ticks_usec() - began) / 1000.0
		render_target_update_mode = SubViewport.UPDATE_ONCE
	return get_texture()


func _clear() -> void:
	for n in _hills.get_children() + _land.get_children():
		n.free()


func _strokes(ink: InkMesh) -> MeshInstance2D:
	var node := MeshInstance2D.new()
	node.mesh = ink.mesh()
	node.material = _brush
	return node


func _lay(pixels: Vector2, dots: float) -> void:
	_clear()
	var s := scenery
	var h := pixels.y
	var degree := maxf(h / 35.0, pixels.x / (2 * Scenery.HALF))      # pixels
	var horizon := h * HORIZON
	var middle := pixels.x / 2
	var dark := clampf((1 - s.light) / 0.85, 0, 1)
	_seal.scale = Vector2.ONE * 28 * dots
	_seal.position = Vector2.ONE * 15 * dots

	# --- the sky ---
	var air := s.world.heavens
	var place := func(l: Heavens.Orb) -> Vector2: return Vector2(middle + s.side_of(l.towards) * degree, horizon * (1 - l.height / HIGH))
	var sky: ShaderMaterial = _sky.material
	_sky.size = Vector2(pixels.x, horizon * SKY)
	var hour := s.minutes % 1440 / 60.0
	var low := maxf(exp(-((hour - 5.9) / 0.95) ** 2), exp(-((hour - 20.1) / 0.95) ** 2))
	var suns: Vector2 = place.call(s.sun)
	for row: Array in [["size", Vector2(pixels.x, horizon * SKY)], ["rim_at", horizon], ["turn", s.heading * degree / horizon - middle / horizon], ["drift", s.minutes * 0.004], ["day", air.day], ["dusk", air.dusk], ["night", air.night],
			["dark", dark], ["glow", low], ["ember", suns.x], ["sun", Vector4(suns.x, suns.y, h * SUN, float(s.sun.height > -6 and absf(s.side_of(s.sun.towards)) < 90 and dark < 0.99))]]:
		sky.set_shader_parameter(row[0], row[1])
	var spots := PackedVector4Array()
	var colours := PackedVector3Array()
	var lit := PackedVector2Array()
	var shine := Color(0, 0, 0)
	for m in s.moons:
		if m.height < -6 or m.lit() < 0.015:
			continue
		var c := m.moon.colour
		if m.height > 0:                                     # its light lies on the land, wherever one looks
			shine += c.lerp(Color.WHITE, 0.45) * m.lit() * m.size * m.size * 0.24 * smoothstep(0, 20, m.height)
		if absf(s.side_of(m.towards)) > 100:
			continue
		var at: Vector2 = place.call(m)
		spots.append(Vector4(at.x, at.y, h * MOON * m.size, m.age))
		colours.append(Vector3(c.r, c.g, c.b))
		lit.append(m.sunward)
	sky.set_shader_parameter("moons", spots.size())
	spots.resize(3)
	colours.resize(3)
	lit.resize(3)
	sky.set_shader_parameter("moon", spots)
	sky.set_shader_parameter("colour", colours)
	sky.set_shader_parameter("sunward", lit)
	var gloom := air.night.lerp(Color.WHITE, 0.36) + shine
	_land.modulate = Color.WHITE.lerp(air.dusk.lerp(Color.WHITE, 0.55), low * 0.6).lerp(Color(minf(1, gloom.r), minf(1, gloom.g), minf(1, gloom.b)), dark)

	# --- the ridges ---
	var unit := h / UNIT
	for band in range(s.ridges.size()):
		var ink := InkMesh.new(band + 3)
		var misty := func(x: float) -> Color:                # the sky at the foot of the hills, see ``sky.gdshader``
			return Color.WHITE.lerp(air.night, dark * 0.62).lerp(air.dusk, low * (0.27 + 0.8 * exp(-((x * unit + middle - suns.x) / (horizon * 3.6)) ** 2)))
		_ridge(ink, s.ridges[band], s.snowy[band], degree / unit, FAINT[band], dark, RIDGE.lerp(air.night.darkened(0.45), dark * 0.8), misty)
		if band == 0:
			for f: Array in s.smoke:
				_smoke(ink, Vector2(f[0] * degree / unit, -f[1] * UNIT))
		var node := _strokes(ink)
		node.position = Vector2(middle, horizon)
		node.scale = Vector2.ONE * unit
		_hills.add_child(node)

	# --- the ground ---
	var lea := ColorRect.new()
	lea.position = Vector2(0, horizon)
	lea.size = Vector2(pixels.x, h - horizon)
	lea.material = ShaderMaterial.new()
	lea.material.shader = preload("res://view/lea.gdshader")
	var span := pixels.x / degree
	for row: Array in [["grain", Pictures.GRAIN], ["tints", ImageTexture.create_from_image(s.ground)], ["share", Vector2(0.5 - span / Scenery.HALF / 4, span / Scenery.HALF / 2)],
			["place", Vector2(s.at.x % 64, s.at.y % 64)], ["heading", deg_to_rad(s.heading - span / 2 - 90)], ["span", deg_to_rad(span)], ["eye", Scenery.depth_of(Scenery.LAND)]]:
		lea.material.set_shader_parameter(row[0], row[1])
	_land.add_child(lea)

	# --- what stands on it ---
	var stand := InkMesh.new()
	for t: Array in s.walls:
		_wall(t[0], t[1], Vector2(middle, horizon), h, degree)
	var thinned := 0
	for t in s.things:
		var column := Scenery.FOCUS * h / t.gap              # pixels
		var foot := Vector2(middle + t.side * degree, horizon + Scenery.EYE * column)
		if t.house:
			stand = _hang(stand)
			_house(t, foot, Scenery.FOCUS * h / (t.gap + 14))
			continue
		var n := t.size * column
		var off := absf(foot.x - middle) / h
		if foot.x < -n or foot.x > pixels.x + n:
			continue
		var tree := t.size > 3
		var alpha := clampf(1.25 - t.gap / 75.0, 0.35, 1.0)
		if tree and t.gap < 16:                              # the middle is for the fighters
			if off < 0.62 + 0.25 * n / h:
				continue
			n = minf(n, h * 0.62)
		elif tree and off < 0.7:
			thinned += 1
			if t.gap < 34 and thinned % 3:
				continue
			alpha *= 0.8
		elif not tree and t.picture.begins_with("plant"):
			if off < 0.35 and t.gap < 8:
				continue
			n = minf(n, h * 0.2)
		else:
			n = minf(n, h * 0.10)
		var box := Rect2(foot - Vector2(n / 2, n * 0.9), Vector2(n, n))
		if n > h * LARGE and Studio.paints():
			var own := Studio.picture("ink/" + t.picture, n)
			if own == null or own.get_width() < Studio.size_for(n):
				_awaits["ink/" + t.picture] = true
			if own:
				stand = _hang(stand)
				var one := Sprite2D.new()
				one.texture = own
				one.centered = false
				one.position = box.position
				one.scale = box.size / own.get_size()
				one.modulate.a = alpha
				_land.add_child(one)
				continue
		stand.picture(t.picture, box, Color(1, 1, 1, alpha))
	_hang(stand)


## Hangs up the plants collected so far, for what is nearer to come before them.
func _hang(stand: InkMesh) -> InkMesh:
	if stand.points.is_empty():
		return stand
	var node := MeshInstance2D.new()
	node.mesh = stand.mesh()
	Sheet.hang(node)
	_land.add_child(node)
	return InkMesh.new()


## One line of mountains: a wash that is thick below the crest and thins out into mist, and the crest drawn with a dry brush.
func _ridge(ink: InkMesh, crest: PackedFloat32Array, snow: PackedFloat32Array, degree: float, much: float, dark: float, tone: Color, misty: Callable) -> void:
	var line := []
	for k in range(crest.size()):
		var x := (-Scenery.HALF + 2 * Scenery.HALF * k / (crest.size() - 1)) * degree
		line.append(Vector2(x, -crest[k] * UNIT))
	for k in range(line.size() - 1):
		var a: Vector2 = line[k]
		var b: Vector2 = line[k + 1]
		if a.y > -0.06 and b.y > -0.06:
			continue
		var veil: Color = misty.call((a.x + b.x) / 2)
		ink.patch([a, b, Vector2(b.x, 0.3), Vector2(a.x, 0.3)], veil)      # neither sun nor moon shines through a mountain
		for step: Array in [[0.0, 0.4], [0.4, 1.0]]:
			var corners := [Vector2(a.x, a.y * (1 - step[0])), Vector2(b.x, b.y * (1 - step[0])), Vector2(b.x, b.y * (1 - step[1])), Vector2(a.x, a.y * (1 - step[1]))]
			var shades := []
			for c: Array in [[snow[k], step[0]], [snow[k + 1], step[0]], [snow[k + 1], step[1]], [snow[k], step[1]]]:
				var bare: float = much * [1.0, 0.0][int(c[1] == 1.0)] * (0.55 if c[1] == 0.4 else 1.0)
				var white: float = much * (0.05 if c[1] == 0.0 else 0.62 if c[1] == 0.4 else 0.0)
				shades.append(Color(tone, minf(1, lerpf(bare, white, c[0]) * (1 + 0.45 * dark))))
			ink.shaded(corners, shades)
	var part := []
	for k in range(line.size()):                             # the brush is lifted where the land is flat, and now and then
		if line[k].y < -0.12 and not (k % 17 == 0 and ink.chance.randf() < 0.6):
			part.append(line[k])
			if k < line.size() - 1:
				continue
		if part.size() > 2:
			ink.stroke(part, 0.10 + 0.05 * much, 0.05, 0.1, tone.lerp(InkMesh.SUMI, much), minf(1, much * 1.35))
		part = []


func _smoke(ink: InkMesh, at: Vector2) -> void:
	for k in range(4):
		var line := [at]
		var lean := ink.chance.randf_range(0.5, 1.1)
		for j in range(1, 7):
			line.append(at + Vector2(j * j * 0.045 * lean + sin(j * 1.7 + k) * 0.12, -j * 0.32))
		ink.stroke(line, 0.14, 0.8 - 0.1 * k, 0.0, RIDGE, 0.13)


func _house(t: Scenery.Thing, foot: Vector2, column: float) -> void:
	var st := t.house
	var ink := InkMesh.new(st.box.position.x * 31 + st.box.position.y)
	var pictures := InkMesh.new(st.box.position.x)
	var wide := t.size / 1.35
	if not st.ruined:                                        # its front, whatever side of it is before us
		var front := st.turned(clampi(roundi(wide), 4, 14))
		Masonry.new(Brushes.Facing.new(ink, pictures), hash(Vector3i(st.box.position.x, st.box.position.y, 0))).raise(front)
		wide = front.box.size.x
	else:
		TownView._ruin(ink, pictures, Vector2(wide, 1.5), st.box.position)
	var tall := 1.5 if st.ruined else 0.0
	for part: InkMesh in [ink, pictures]:
		if part.points.is_empty():
			continue
		var node := _strokes(part)
		if part == pictures:
			node.material = null
			Sheet.hang(node)
		node.scale = Vector2.ONE * column
		node.position = foot - Vector2(wide / 2, tall) * column
		_land.add_child(node)


## The sides of a piece of wall that look this way, in perspective.
func _wall(st: Layout.Structure, from: Vector2, centre: Vector2, h: float, degree: float) -> void:
	var b := Rect2(from, st.box.size)
	if b.has_point(Vector2.ZERO):
		return
	var tall := 3.6 if st.label == "gate tower" else 2.4
	if st.ruined:
		tall *= 0.55
	var sides := []
	if b.position.y > 0:
		sides.append([b.position, Vector2(b.end.x, b.position.y)])
	if b.end.y < 0:
		sides.append([Vector2(b.position.x, b.end.y), b.end])
	if b.position.x > 0:
		sides.append([b.position, Vector2(b.position.x, b.end.y)])
	if b.end.x < 0:
		sides.append([Vector2(b.end.x, b.position.y), b.end])
	var ink := InkMesh.new(st.box.position.x + st.box.position.y * 3)
	for side: Array in sides:
		var steps := maxi(1, ceili(side[0].distance_to(side[1]) / 3))
		for k in range(steps):
			var ends := [side[0].lerp(side[1], k / float(steps)), side[0].lerp(side[1], (k + 1) / float(steps))]
			var top := []
			var low := []
			for p: Vector2 in ends:
				var gap := maxf(p.length(), 4.0)
				var x := scenery.side_of(rad_to_deg(p.angle()) + 90) * degree
				if gap > 85 or absf(x) > Scenery.HALF * degree:
					break
				var column := Scenery.FOCUS * h / gap
				top.append(Vector2(x, (Scenery.EYE - tall) * column) * UNIT / h)
				low.append(Vector2(x, Scenery.EYE * column) * UNIT / h)
			if top.size() < 2 or absf(top[0].x - top[1].x) > UNIT:
				continue
			ink.patch([top[0], top[1], low[1], low[0]], Color8(226, 224, 226) if not st.ruined else Color8(232, 228, 222))
			if not st.ruined:                               # merlons
				var tooth: float = (low[0].y - top[0].y) / tall * 0.32
				for m in range(4):
					var a: Vector2 = top[0].lerp(top[1], (m + 0.2) / 4)
					var c: Vector2 = top[0].lerp(top[1], (m + 0.8) / 4)
					var up := Vector2(0, tooth)
					ink.patch([a - up, c - up, c, a], Color8(234, 232, 233))
					ink.stroke([a, a - up, c - up, c], 0.06, 0.05)
			ink.stroke(top, 0.10, 0.08, 0.05)
			ink.stroke(low, 0.07, 0.05, 0.2)
			for row in range(1, 4):
				if ink.chance.randf() < 0.7:
					ink.stroke([top[0].lerp(low[0], row / 4.0), top[1].lerp(low[1], row / 4.0)], 0.04, 0.03, 0.3, InkMesh.SUMI, 0.35)
	if ink.points.size():
		var node := _strokes(ink)
		node.position = centre
		node.scale = Vector2.ONE * h / UNIT
		_land.add_child(node)
