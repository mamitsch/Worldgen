class_name CrawlView
extends Control
## The dungeon through the eyes of the party, with a plan of the floor in the corner. See ``gameui/crawl.py``.
##
## Keys: up and down walk, left and right turn, Q and the corners of the number pad step aside. By touch: the sides of the picture turn, its middle
## goes ahead and its lower edge back. A tap on the small plan opens the whole one, where a tap walks to a place.

signal walked(notes: Array)          # something was tried or happened: the notes of ``Delve``
signal asked(at: Vector2)            # a long touch or the right button

const FACES: Array[Vector2i] = [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]
const NAMES := ["north", "east", "south", "west"]
const EYE := 0.46                    # how far behind the middle of its tile the party's eyes are
const BACK := {"stair_up": 0.96, "stair_down": 1.2}      # ... on a stair it is about to take
const FAR := 8                       # tiles until everything is dark
const STEP := 0.24                   # seconds a step or a turn takes
const HALF := 32.0                   # degrees from the middle of the picture to its edge
const DUSK := Color8(46, 48, 64)
const THINGS := {"chest": 0.46, "fountain": 0.66, "portal": 0.92, "trap": 0.42, "node": 0.5}      # how tall
const STAIR := {"up": 7, "down": 5}
const DROP := 0.25
const SHAFT := 2.4
const SPAN := 11                     # tiles across the small plan

var delve: Delve = null
var facing := 0
var scroll: ScrollView
var night := false
var _place := Node3D.new()
var _camera := Camera3D.new()
var _mesh := MeshInstance3D.new()
var _materials := {}                 # theme and part -> material
var _parts := {}                     # part -> SurfaceTool, while the place is built
var _seen_at := []                   # [floor, tile] when the view was last brought up to date
var _moving: Tween = null
var _taps: Array = []                # [ahead, aside, turn]
var _held := {}
var _way: Array = []                 # steps to where the player tapped on the plan
var _pressed := false
var _plan := Control.new()           # the small one
var _whole := Control.new()          # the one that covers the screen


func _init() -> void:
	visible = false
	set_anchors_preset(Control.PRESET_FULL_RECT)
	theme = InkTheme.make()
	_place.visible = false
	_place.add_child(_camera)
	_place.add_child(_mesh)
	var air := Environment.new()
	air.background_mode = Environment.BG_COLOR
	air.background_color = DUSK
	_camera.environment = air
	_camera.near = 0.02
	_camera.far = 30
	_camera.rotation_order = EULER_ORDER_YXZ
	add_child(_place)
	_plan.draw.connect(func() -> void: _draw_plan(_plan, SPAN))
	_plan.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
			show_plan(true))
	_plan.clip_contents = true
	add_child(_plan)
	_whole.set_anchors_preset(Control.PRESET_FULL_RECT)
	_whole.visible = false
	_whole.draw.connect(func() -> void: _draw_plan(_whole, 0))
	_whole.gui_input.connect(_tapped_plan)


## The whole plan lies above the buttons, so somebody else has to put it there.
func whole_plan() -> Control:
	return _whole


# ------------------------------------------------------------ in and out ----
func begin(d: Delve, at_night: bool) -> void:
	delve = d
	night = at_night
	visible = true
	_place.visible = true
	get_viewport().disable_3d = false
	_seen_at = []
	facing = _outlook()
	still()
	refresh()


func close() -> void:
	delve = null
	visible = false
	_place.visible = false
	_whole.visible = false
	still()
	if is_inside_tree():
		get_viewport().disable_3d = true


func still() -> void:
	_taps.clear()
	_held.clear()
	_way.clear()
	_pressed = false


func fold(top: float) -> void:
	var small := Pages.slim or Pages.low
	var side := clampf(minf(size.x, size.y) * 0.27, 110, 190)
	_plan.size = Vector2.ONE * side
	_plan.position = Vector2(size.x - side - (8 if small else 22), top)
	_lens()
	_plan.queue_redraw()
	_whole.queue_redraw()


## On an upright screen the picture keeps its width.
func _lens() -> void:
	var wide := size.x >= size.y
	_camera.keep_aspect = Camera3D.KEEP_HEIGHT if wide else Camera3D.KEEP_WIDTH
	_camera.fov = HALF * 2


func show_plan(on: bool) -> void:
	still()
	_whole.visible = on
	_whole.queue_redraw()


# ------------------------------------------------------------- the party ----
func ahead(forward: int, right: int = 0) -> Vector2i:
	return FACES[facing] * forward + FACES[(facing + 1) % 4] * right


func _open(at: Vector2i) -> bool:
	return delve.shown(at) == Dungeon.FLOOR or at == delve.pos


func _stair_here() -> Dictionary:
	for f: Dictionary in delve.features():
		if f.has("way") and f.at == delve.pos:
			return f
	return {}


## Off a stair the party looks into the room; in a new place, towards the longest way.
func _outlook() -> int:
	var stair := _stair_here()
	if stair:
		return FACES.find(-stair.way)
	return Records.largest(range(4), func(i: int) -> int:
		var k := 1
		while k < 9 and _open(delve.pos + FACES[i] * k):
			k += 1
		return k)


## Is the party on a stair and looks along it? Then it stands back and sees the whole flight.
func _ready_for(stair: Dictionary) -> bool:
	return not stair.is_empty() and stair.way == FACES[facing] and _open(delve.pos - FACES[facing])


func _eyes() -> Vector3:
	var stair := _stair_here()
	var behind: float = BACK[stair.kind] if _ready_for(stair) else EYE
	var at := Vector2(delve.pos) + Vector2(0.5, 0.5) - Vector2(FACES[facing]) * behind
	return Vector3(at.x, 0.5, at.y)


## Shows the place as the party knows it now. ``turned``: by its own will, else it looks where it was going.
func refresh(turned: bool = false) -> void:
	if delve == null:
		return
	var now := [delve.depth, delve.pos]
	var jumped: bool = _seen_at.is_empty() or _seen_at[0] != now[0] or Vector2(_seen_at[1] - now[1]).length() > 1.5
	if jumped and not turned:
		facing = _outlook()
	_seen_at = now
	_build()
	_lens()
	var to := _eyes()
	var yaw := -facing * PI / 2
	if _moving:
		_moving.kill()
		_moving = null
	yaw = _camera.rotation.y + wrapf(yaw - _camera.rotation.y, -PI, PI)
	if jumped:
		_camera.position = to
		_camera.rotation.y = yaw
	elif not _camera.position.is_equal_approx(to) or not is_equal_approx(_camera.rotation.y, yaw):
		_moving = create_tween().set_parallel()
		_moving.tween_property(_camera, "position", to, STEP).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
		_moving.tween_property(_camera, "rotation:y", yaw, STEP).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_plan.queue_redraw()
	_whole.queue_redraw()


func turn(by: int) -> void:
	facing = posmod(facing + by, 4)
	refresh(true)


func step(forward: int, right: int = 0) -> void:
	_go(ahead(forward, right))


func _go(d: Vector2i) -> void:
	walked.emit(delve.move(d))


## Walks over the plan to a known place, and stops as soon as something happens.
func walk_to(at: Vector2i) -> void:
	still()
	_way = delve.path_to(at)


func key(code: int, echo: bool) -> bool:
	var does: Array = {KEY_UP: [1, 0, 0], KEY_W: [1, 0, 0], KEY_KP_8: [1, 0, 0], KEY_DOWN: [-1, 0, 0], KEY_S: [-1, 0, 0], KEY_KP_2: [-1, 0, 0], KEY_LEFT: [0, 0, -1], KEY_A: [0, 0, -1], KEY_KP_4: [0, 0, -1],
		KEY_RIGHT: [0, 0, 1], KEY_D: [0, 0, 1], KEY_KP_6: [0, 0, 1], KEY_KP_7: [0, -1, 0], KEY_KP_9: [0, 1, 0]}.get(code, [])
	if does.is_empty():
		return false
	if not echo:
		_way.clear()
		_held[code] = does
		if _taps.size() < 3:
			_taps.append(does)
	return true


func let_go(code: int) -> void:
	_held.erase(code)


## Called every frame while nothing lies over the dungeon.
func live() -> void:
	if delve == null or _moving and _moving.is_running():
		return
	var does: Array = _taps.pop_front() if _taps else _held.values()[-1] if _held else []
	if does:
		if does[2]:
			turn(does[2])
		else:
			step(does[0], does[1])
	elif _way:
		var d: Vector2i = _way.pop_front()
		var to := delve.pos + d
		if delve.here().known_traps.has(to) and not delve.here().spent_traps.has(to):
			_way.clear()
			walked.emit([Delve.note("nothing", "A known trap lies in the way. Clear it, or step on it yourself.")])
			return
		facing = FACES.find(d)
		var notes := delve.move(d)
		if notes or delve.pos != to:
			_way.clear()
		walked.emit(notes)


# ---------------------------------------------------------------- touch ----
## What a tap on the picture does.
func deed(at: Vector2) -> String:
	if at.x < size.x * 0.25 or at.x > size.x * 0.75:
		return "look"
	return "walk"


func _gui_input(event: InputEvent) -> void:
	if delve == null or not event is InputEventMouseButton:
		if event is InputEventMouseMotion and _pressed and scroll.moved(event.global_position):
			_pressed = false
		return
	if event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
		asked.emit(event.global_position)
	elif event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		_pressed = true
		_way.clear()
		scroll.hold(event.global_position, func(at: Vector2) -> void:
			if _pressed:
				_pressed = false
				asked.emit(at))
	elif event.button_index == MOUSE_BUTTON_LEFT:
		scroll.let_go()
		if _pressed and _taps.size() < 3:
			var at: Vector2 = event.position
			_taps.append([0, 0, -1] if at.x < size.x * 0.25 else [0, 0, 1] if at.x > size.x * 0.75 else [-1, 0, 0] if at.y > size.y * 0.86 else [1, 0, 0])
		_pressed = false


func _tapped_plan(event: InputEvent) -> void:
	if not event is InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT or event.pressed or delve == null:
		return
	var t := _scale(_whole, 0)
	var at := Vector2i(((event.position - t[0]) / t[1]).floor())
	var known := delve.here().seen.keys().filter(func(p: Vector2i) -> bool: return delve.passable(p) and (p - at).length_squared() <= 4)
	show_plan(false)
	if known:
		walk_to(Records.smallest(known, func(p: Vector2i) -> int: return (p - at).length_squared()))


# ---------------------------------------------------------- the plan ----
## [where the corner of the floor lies, points per tile]
func _scale(on: Control, span: int) -> Array:
	var n := delve.floor_().size
	var t := minf(on.size.x, on.size.y) / (span if span else n + 1)
	return [on.size / 2 - ((Vector2(delve.pos) + Vector2(0.5, 0.5)) if span else Vector2(n, n) / 2) * t, t]


func _draw_plan(on: Control, span: int) -> void:
	if delve == null:
		return
	var look: Dictionary = Dungeon.table().looks[delve.dungeon.theme]
	var wall := Color8(int(look.wall[0]), int(look.wall[1]), int(look.wall[2])).lerp(InkMesh.SUMI, 0.25)
	var ground := Color8(int(look.floor[0]), int(look.floor[1]), int(look.floor[2])).lerp(Color.WHITE, 0.62)
	on.draw_rect(Rect2(Vector2.ZERO, on.size), Color(0.99, 0.975, 0.94, 0.92 if span else 1.0))
	var s := _scale(on, span)
	var t: float = s[1]
	var inside := Rect2(Vector2.ZERO, on.size)
	for p: Vector2i in delve.here().seen:
		var r := Rect2(s[0] + Vector2(p) * t, Vector2.ONE * t).grow(0.3)
		if not inside.intersects(r):
			continue
		match delve.shown(p):
			Dungeon.WALL: on.draw_rect(r, wall)
			Dungeon.FLOOR: on.draw_rect(r, ground)
			var door:
				on.draw_rect(r, ground)
				on.draw_rect(r.grow(-t * 0.16), {Dungeon.DOOR: Color8(150, 96, 60), Dungeon.LOCKED: Color8(168, 32, 38)}.get(door, Color8(120, 92, 160)))
				on.draw_rect(r.grow(-t * 0.16), InkMesh.SUMI, false, maxf(1, t * 0.08))
	for b: Rect2i in delve.outlined():
		on.draw_rect(Rect2(s[0] + Vector2(b.position) * t, Vector2(b.size) * t), Color(InkMesh.SUMI, 0.45), false, maxf(1, t * 0.12))
	for at: Vector2i in delve.felt():
		on.draw_circle(s[0] + (Vector2(at) + Vector2(0.5, 0.5)) * t, t * 0.42, Color(InkTheme.RED, 0.75))
	for f: Dictionary in delve.charted():
		var r := Rect2(s[0] + Vector2(f.at) * t, Vector2.ONE * t)
		if f.has("way"):
			on.draw_rect(r, Color8(214, 158, 62) if f.kind == "stair_up" else Color8(92, 96, 124))
			for k in range(1, 4):
				var a := Vector2(f.way)
				var middle := r.get_center() + a * t * (k - 2) * 0.27
				on.draw_line(middle - a.orthogonal() * t * 0.4, middle + a.orthogonal() * t * 0.4, InkMesh.SUMI, maxf(1, t * 0.08))
		else:
			var part := Pictures.part(_picture(f))
			on.draw_texture_rect_region(Pictures.ATLAS, r.grow(t * 0.12), Rect2(part.position * Pictures.ATLAS.get_size(), part.size * Pictures.ATLAS.get_size()))
	var c: Vector2 = s[0] + (Vector2(delve.pos) + Vector2(0.5, 0.5)) * t
	var ahead_ := Vector2(FACES[facing])
	var side := ahead_.orthogonal()
	for k: Array in [[t * 0.72, InkMesh.SUMI], [t * 0.52, InkTheme.GOLD]]:
		on.draw_colored_polygon(PackedVector2Array([c + ahead_ * k[0], c - ahead_ * k[0] * 0.8 + side * k[0] * 0.8, c - ahead_ * k[0] * 0.35, c - ahead_ * k[0] * 0.8 - side * k[0] * 0.8]), k[1])
	if span:
		on.draw_rect(inside.grow(-1), InkMesh.SUMI, false, 2)
	else:
		var font := on.get_theme_default_font()
		var text := "Floor %d of %d, facing %s. Tap a place to walk there." % [delve.depth, delve.dungeon.depth(), NAMES[facing]]
		on.draw_multiline_string_outline(font, Vector2(12, 26), text, HORIZONTAL_ALIGNMENT_LEFT, on.size.x - 24, 16, -1, 8, Color.WHITE)
		on.draw_multiline_string(font, Vector2(12, 26), text, HORIZONTAL_ALIGNMENT_LEFT, on.size.x - 24, 16, -1, InkTheme.TEXT)


# ------------------------------------------------------------ the place ----
static func _picture(f: Dictionary) -> String:
	match f.kind:
		"node": return "thing/" + f.what
		"chest": return "thing/chest_open" if f.open else "thing/chest"
		"fountain": return "thing/fountain_dry" if f.dry else "thing/fountain"
	return "thing/" + f.kind


func _material(part: String) -> ShaderMaterial:
	var name_ := part if part in ["things", "sky"] else "%s_%s" % [delve.dungeon.theme, part]
	if not _materials.has(name_):
		var m := ShaderMaterial.new()
		m.shader = preload("res://view/crawl.gdshader") if part != "things" else _airy()
		m.set_shader_parameter("dusk", DUSK)
		m.set_shader_parameter("cloth", Pictures.ATLAS if part == "things" else load("res://art/dungeon/%s.jpg" % name_))
		m.set_shader_parameter("things", 1.0 if part == "things" else 0.0)
		_materials[name_] = m
	_materials[name_].set_shader_parameter("sight", minf(FAR, 1.5 + 1.7 * delve.reach()))
	return _materials[name_]


## The same for pictures one can see past.
static func _airy() -> Shader:
	var s := Shader.new()
	s.code = preload("res://view/crawl.gdshader").code.replace("render_mode unshaded,", "render_mode unshaded, depth_draw_never, blend_mix,").replace("//ALPHA", "ALPHA")
	return s


## A face from its lower left corner ``a``, along ``u`` and up ``v``. ``cloth``: where it lies on the texture.
func _face(part: String, a: Vector3, u: Vector3, v: Vector3, cloth: Rect2, lines: Array = [0, 0, 0], shade: float = 1.0, shade_top: float = -1.0) -> void:
	if not _parts.has(part):
		_parts[part] = SurfaceTool.new()
		_parts[part].begin(Mesh.PRIMITIVE_TRIANGLES)
	var st: SurfaceTool = _parts[part]
	for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
		st.set_color(Color(lines[0], lines[1], (lerpf(shade, shade_top, c.y) if shade_top >= 0 else shade) / 2, lines[2]))
		st.set_uv(cloth.position + Vector2(c.x, 1 - c.y) * cloth.size)
		st.set_uv2(c)
		st.add_vertex(a + u * c.x + v * c.y)


func _build() -> void:
	_parts = {}
	var here := delve.pos
	var stairs := {}
	for f: Dictionary in delve.features():
		if f.has("way"):
			stairs[f.at] = f
	for y in range(here.y - FAR - 1, here.y + FAR + 2):
		for x in range(here.x - FAR - 1, here.x + FAR + 2):
			var p := Vector2i(x, y)
			if not _open(p):
				continue
			var stair: Dictionary = stairs.get(p, {})
			var cloth := Rect2(posmod(x, 2) / 2.0, posmod(y, 2) / 2.0, 0.5, 0.5)
			if stair.get("kind", "") != "stair_down":
				_face("floor", Vector3(x, 0, y + 1), Vector3(1, 0, 0), Vector3(0, 0, -1), cloth)
			if stair.get("kind", "") != "stair_up":
				_face("ceiling", Vector3(x, 1, y + 1), Vector3(1, 0, 0), Vector3(0, 0, -1), cloth, [0, 0, 0], 0.84)
			for i in range(4):
				var d := FACES[i]
				var what := delve.shown(p + d)
				if what == 0 or _open(p + d):
					continue
				var right := FACES[(i + 1) % 4]                      # as one looks at the wall
				var a := Vector2(p) + Vector2(0.5, 0.5) + Vector2(d) * 0.5 - Vector2(right) * 0.5
				var door := what != Dungeon.WALL
				var part: String = {Dungeon.DOOR: "door", Dungeon.LOCKED: "locked", Dungeon.SECRET: "secret"}.get(what, "wall")
				var goes_on := func(side: Vector2i) -> bool: return _open(p + side) and delve.shown(p + side + d) == Dungeon.WALL
				var along := posmod(p.x if d.x == 0 else p.y, 2) / 2.0
				_face(part, Vector3(a.x, 0, a.y), Vector3(right.x, 0, right.y), Vector3(0, 1, 0), Rect2(0, 0, 1, 1) if door else Rect2(along, 0, 0.5, 0.5),
					[int(door or not goes_on.call(-right)), int(door or not goes_on.call(right)), 1], 1.0 if d.x == 0 else 0.9)
	for at: Vector2i in stairs:
		if absi(at.x - here.x) <= FAR and absi(at.y - here.y) <= FAR:
			_stair(stairs[at])
	_things()
	var mesh := ArrayMesh.new()
	for part: String in _parts:
		if part != "things":
			_parts[part].commit(mesh)
			mesh.surface_set_material(mesh.get_surface_count() - 1, _material(part))
	if _parts.has("things"):
		_parts.things.commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, _material("things"))
	_mesh.mesh = mesh
	_parts = {}


## A stair fills its tile. One that leads up rises into a shaft in the ceiling, one that leads down sinks into the floor and on under the wall.
func _stair(f: Dictionary) -> void:
	var up: bool = f.kind == "stair_up"
	var way := Vector3(f.way.x, 0, f.way.y)
	var side := Vector3(-f.way.y, 0, f.way.x)
	var from := Vector3(f.at.x + 0.5, 0, f.at.y + 0.5) - way * 0.5 - side * 0.5      # the near left corner of its tile
	var day := delve.depth == 1 and not night
	var low := 1.0 if up else -1.5
	var high := SHAFT if up else 0.0
	var cloth := Rect2(0, 0, 0.5, (high - low) / 2)
	var foot := (0.95 if day else 0.8) if up else 0.05
	var top := (2.0 if day else 0.06) if up else 0.85
	for w: Array in [[from, way], [from + side, way], [from, side], [from + way, side]]:
		if not up and w[0] == from + way:
			continue                                         # there it goes on into the dark
		_face("stair", w[0] + Vector3(0, low, 0), w[1], Vector3(0, high - low, 0), cloth, [1, 1, 0], foot, top)
	if up:
		_face("stair", from + Vector3(0, SHAFT, 0), way, side, Rect2(0, 0, 0.5, 0.5), [0, 0, 0], 2.0 if day else 0.0)
	elif not _open(f.at + f.way):                            # a low arch in the wall behind
		var back := from + way * 0.985
		_face("stair", back + side * 0.1, side * 0.8, Vector3(0, 0.5, 0), Rect2(0, 0, 0.4, 0.25), [1, 1, 1], 0.75)
		_face("stair", back + side * 0.17 - way * 0.004, side * 0.66, Vector3(0, 0.43, 0), Rect2(0, 0, 0.1, 0.1), [0, 0, 0], 0.0)
	if up and f.at == delve.pos and not _ready_for(f):
		return                                               # the party stands at the foot and looks away from the stair
	var n: int = STAIR.up if up else STAIR.down
	for k in range(n):
		var h := (k + 1) / float(n) if up else -DROP * (k + 1) / float(n)
		var rise := 1 / float(n) if up else DROP / float(n)
		var at := from + way * k / float(n)
		var dim := 1.0 if up else 1.0 - 0.68 * k / float(n)
		var strip := Rect2(0.5 * (k % 2), 0.06, 0.5, 0.12)
		_face("stair", at + Vector3(0, h, 0), side, way / float(n), strip, [0, 0, 1], 1.05 * dim)
		if up:
			_face("stair", at + Vector3(0, h - rise, 0), side, Vector3(0, rise, 0), Rect2(0.5 * (k % 2), 0.2, 0.5, 0.1), [0, 0, 1], 0.8)
			for s: Vector3 in [Vector3.ZERO, side]:
				_face("stair", at + s, way / float(n), Vector3(0, h, 0), Rect2(k / float(n) / 2, 0, 0.5 / n, h / 2), [0, 0, 1], 0.66)


## Pictures of what stands on the known tiles, the farthest first. What is on the party's own tile lies at its feet.
func _things() -> void:
	var row := []
	for f: Dictionary in delve.features():
		if not f.has("way") and maxi(absi(f.at.x - delve.pos.x), absi(f.at.y - delve.pos.y)) <= FAR:
			row.append(f)
	for f: Dictionary in Records.ordered(row, func(q: Dictionary) -> int: return -(q.at - delve.pos).length_squared()):
		var tall: float = THINGS[f.kind]
		var at := Vector3(f.at.x + 0.5, 0.02 if f.kind == "portal" else 0.03, f.at.y + 0.5)
		if f.at == delve.pos:
			tall *= 0.42 if f.kind != "portal" else 0.8
			at += Vector3(FACES[facing].x, 0, FACES[facing].y) * 0.36
			at.y = 0.05
		if f.kind not in ["portal", "trap"]:
			_sign("shadow", at - Vector3(0, tall * 0.42, 0), tall, 0.8)
		_sign(_picture(f), at, tall, 1.0)


func _sign(name_: String, at: Vector3, tall: float, thick: float) -> void:
	if not _parts.has("things"):
		_parts.things = SurfaceTool.new()
		_parts.things.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st: SurfaceTool = _parts.things
	var part := Pictures.part(name_)
	for c: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 0), Vector2(1, 1), Vector2(0, 1)]:
		st.set_color(Color(c.x, 0, 0, thick))
		st.set_uv(part.position + Vector2(c.x, 1 - c.y) * part.size)
		st.set_uv2(Vector2(tall, 0))
		st.add_vertex(at + Vector3(0, tall * c.y, 0))


# ------------------------------------------------------------ the fight ----
## A picture of what lies before the party, as the ground of a fight.
func backdrop() -> Texture2D:
	var room := SubViewport.new()
	room.size = Vector2i(1280, 720)
	room.world_3d = get_viewport().world_3d
	room.render_target_update_mode = SubViewport.UPDATE_ONCE
	var eye := Camera3D.new()
	eye.environment = _camera.environment
	eye.near = 0.02
	eye.fov = HALF * 2
	room.add_child(eye)
	add_child(room)
	eye.global_position = _eyes()
	eye.rotation.y = -facing * PI / 2
	eye.current = true
	await RenderingServer.frame_post_draw
	var image := room.get_texture().get_image()
	room.queue_free()
	return ImageTexture.create_from_image(image.get_region(Rect2i(0, 180, 1280, 500)))
