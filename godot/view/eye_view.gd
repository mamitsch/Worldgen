class_name EyeView
extends Control
## The land, its towns and the caves through the eyes of the party, as the old dungeon crawlers showed their worlds: a trial beside the
## slanted view of ``LandView``, which goes on below it and still works out the ground, the creatures and what the party knows.
##
## One unit is one column. A column of the world has its middle at (x, height, y), and the ground is a net between those middles, so
## the terraces of the slanted view become slopes. Below the ground the floor is level and the rock stands as blocks.
## Keys: up and down walk, left and right turn, the corners of the number pad step aside. By touch: a herb, an ore sign, a
## pile, a creature, a door or rock in a cave is touched where it shows, and the party goes there and does what is done there; a touch
## on the ground walks there. The sides of the picture turn, the sky goes ahead and the lower edge back.

signal asked(at: Vector2)            # a long touch or the right button
signal tapped(column: Vector2i)      # a touch on a plant, a thing, a creature or the ground: what is done there is not for this view to know

const S := World.CHUNK
const FACES: Array[Vector2i] = [Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)]
const NAMES := ["N", "E", "S", "W"]
const EYE := 1.05                    # columns above the ground
const FAR := 46.0                    # columns at which the land is lost in the mist
const HALF := 31.0                   # degrees from the middle of the picture to its upper edge
const TURN := 0.2                    # seconds a quarter turn takes
const LARGER := 1.6                  # plants are this much larger than on the sheet of the land: one stands before them
const BUSHES := 22.0                 # columns up to which bushes and grass are shown
const FOOT := 0.1                     # share of a picture that lies below the ground it stands on
const BACK := 0.4                     # how far behind the middle of its column the eyes of the party are
const NEAR := 14                      # this near, a tree stands as its trunk and its clumps of leaves, each at its own depth
const NEAR_BUSH := 7
static var LEAF := 128 if OS.has_feature("web") else 256      # pixels a side of a clump: a browser has less room
const LEAVES := 128                   # clumps there is room for
const SOON := 5                       # over so many columns a tree that comes near opens up into its clumps
const DEEP := 0.15                    # how far before or behind its trunk a clump stands, of the width of the picture
const TUFTS := 9                     # ... and the marks on the ground that stand up
const STOREY := 2.3
const WALL := 2.4
const TOWER := 3.6
const VAULT := 5.0                   # how high the caves are
const PAPER := Color(0.965, 0.955, 0.93)
const DUSK := Color8(46, 48, 64)
const GLOOM := Color(0.05, 0.06, 0.15)
const PLASTER := Color8(252, 251, 249)
const SHADE := Color8(222, 222, 232)
const WOOD := Color8(176, 150, 124)
const STONE := Color8(232, 230, 230)
const UPRIGHT := ["tuft", "stone", "snow"]      # marks that look right standing up
const BUDGET := 5000                 # microseconds a frame for new land


## What a mesh is made of, while it is built.
class Parts:
	var points := PackedVector3Array()
	var colours := PackedColorArray()
	var uvs := PackedVector2Array()
	var places := PackedVector2Array()
	var indices := PackedInt32Array()

	## Four corners in a row around the face. ``size``: for its lines, see ``eye.gdshader``.
	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, colour: Color, size: Vector2) -> void:
		var n := points.size()
		points.append_array(PackedVector3Array([a, b, c, d]))
		colours.append_array(PackedColorArray([colour, colour, colour, colour]))
		uvs.append_array(PackedVector2Array([size, size, size, size]))
		places.append_array(PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, size.y)]))
		indices.append_array(PackedInt32Array([n, n + 1, n + 2, n, n + 2, n + 3]))

	## A face from a corner along ``u`` and ``v``, with lines along its edges or without.
	func face(a: Vector3, u: Vector3, v: Vector3, colour: Color, lines: bool = true) -> void:
		quad(a, a + u, a + u + v, a + v, colour, Vector2(u.length(), v.length()) if lines else Vector2(-1, 0))

	func mesh() -> ArrayMesh:
		if points.is_empty():
			return null
		var parts := []
		parts.resize(Mesh.ARRAY_MAX)
		parts[Mesh.ARRAY_VERTEX] = points
		parts[Mesh.ARRAY_COLOR] = colours
		parts[Mesh.ARRAY_TEX_UV] = uvs
		parts[Mesh.ARRAY_TEX_UV2] = places
		parts[Mesh.ARRAY_INDEX] = indices
		var out := ArrayMesh.new()
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
		return out


var land: LandView
var scroll: ScrollView
var on := false                      # the player wants this view; whoever owns it decides when it shows
var facing := 2
var took := 0.0                      # milliseconds the last piece of land took

var _room := SubViewport.new()
var _screen := TextureRect.new()
var _rose := Control.new()           # the compass
var _camera := Camera3D.new()
var _air := Environment.new()
var _ground := Node3D.new()
var clumped := 0                     # plants that do, as they stand now
var deep := true                     # whether plants nearby stand in clumps
var _leaves: Texture2DArray
var _clumps := {}                    # picture -> [its first place among the leaves, [middle of each clump], how many are painted]
var _taken := 0
var _crowded := false                # there was no room for the clumps of a plant
var _cleared := Vector2i.ZERO        # where room was made the last time
var _painted := 0                    # clumps that have been painted since the pictures were stood up
var _things := MeshInstance3D.new()  # every picture that stands in the land, the farthest first
var _marks := MeshInstance3D.new()   # array stones, the mouths of caves, flags and bundles
var _beasts := Node3D.new()
var _paint := ShaderMaterial.new()
var _pictures := ShaderMaterial.new()
var _chunks := {}                    # chunk -> [node, what it was made of, signs on its houses]
var _seen := {}                      # being -> [its sprite, where it is shown]
var _world: World = null
var _depth := -1
var _looks := {}                     # name of a ground -> [colour, mark]
var _parts := {}                     # name of a picture -> where it lies on the sheet
var _shown := []                     # what the pictures were made of
var _yaw := 0.0
var _turning: Tween = null
var _high := NAN                     # how high the eyes are
var _taps: Array = []                # [ahead, aside, turn]
var _held := {}
var _own := Vector2i.ZERO            # the step the player asked for last
var _pressed := false
var useful := Callable()             # main says whether a touch on a column does more than walk there
var _spots: Array = []               # what stands in the land and can be touched: [column, foot, how wide, how high], the farthest first
var _top := 0.0


func _init() -> void:
	visible = false
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_room.own_world_3d = true
	_room.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_room.msaa_3d = Viewport.MSAA_4X
	add_child(_room)
	_screen.set_anchors_preset(Control.PRESET_FULL_RECT)
	_screen.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_screen.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_screen.stretch_mode = TextureRect.STRETCH_SCALE
	_screen.texture = _room.get_texture()
	add_child(_screen)
	_rose.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rose.draw.connect(_draw_rose)
	add_child(_rose)
	_air.background_mode = Environment.BG_COLOR
	_air.background_color = PAPER
	_camera.environment = _air
	_camera.near = 0.05
	_camera.far = 140
	_camera.fov = HALF * 2
	_room.add_child(_camera)
	_room.add_child(_ground)
	_room.add_child(_marks)
	_room.add_child(_things)
	_room.add_child(_beasts)
	_paint.shader = preload("res://view/eye.gdshader")
	_pictures.shader = preload("res://view/eye_things.gdshader")
	Sheet.hang(_pictures)
	_marks.material_override = _paint
	_things.material_override = _pictures


func fold(top: float) -> void:
	_top = top
	_rose.position = Vector2(size.x / 2 - 60, top)
	_rose.size = Vector2(120, 34)
	_rose.queue_redraw()


func still() -> void:
	_taps.clear()
	_held.clear()
	_pressed = false


# ------------------------------------------------------------- the party ----
func ahead(forward: int = 1, right: int = 0) -> Vector2i:
	return FACES[facing] * forward + FACES[(facing + 1) % 4] * right


## Turns to where something is, or where the party was going.
func look(way: Vector2i) -> void:
	if way == Vector2i.ZERO:
		return
	var to := FACES.find(Vector2i(signi(way.x), 0) if absi(way.x) > absi(way.y) else Vector2i(0, signi(way.y)))
	if to != facing:
		turn(posmod(to - facing + 1, 4) - 1)


func turn(by: int) -> void:
	facing = posmod(facing + by, 4)
	var to := -facing * PI / 2
	to = _yaw + wrapf(to - _yaw, -PI, PI)
	if _turning:
		_turning.kill()
	_turning = create_tween()
	_turning.tween_property(self, "_yaw", to, TURN * maxf(1.0, absf(to - _yaw) / (PI / 2))).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_rose.queue_redraw()


func key(code: int, echo: bool) -> bool:
	var does: Array = {KEY_UP: [1, 0, 0], KEY_W: [1, 0, 0], KEY_KP_8: [1, 0, 0], KEY_DOWN: [-1, 0, 0], KEY_S: [-1, 0, 0], KEY_KP_2: [-1, 0, 0], KEY_LEFT: [0, 0, -1], KEY_A: [0, 0, -1], KEY_KP_4: [0, 0, -1],
		KEY_RIGHT: [0, 0, 1], KEY_D: [0, 0, 1], KEY_KP_6: [0, 0, 1], KEY_KP_7: [0, -1, 0], KEY_KP_9: [0, 1, 0], KEY_KP_1: [0, -1, 0], KEY_KP_3: [0, 1, 0]}.get(code, [])
	if does.is_empty():
		return false
	if not echo:
		_held[code] = does
		if _taps.size() < 3:
			_taps.append(does)
	return true


func let_go(code: int) -> void:
	_held.erase(code)


## The step the player wants now, as the land counts; a turn is done at once and is no step.
func way() -> Vector2i:
	if _turning and _turning.is_running():
		return Vector2i.ZERO
	var does: Array = _taps.pop_front() if _taps else _held.values()[-1] if _held else []
	if does.is_empty():
		return Vector2i.ZERO
	if does[2]:
		turn(does[2])
		return Vector2i.ZERO
	_own = ahead(does[0], does[1])
	return _own


## The party took a step. Where it looks now: as before if the player asked for the step, else where it is going.
func settle(step: Vector2i) -> Vector2i:
	if step != _own and Vector2(FACES[facing]).dot(Vector2(step)) <= 0:
		look(step)
	_own = Vector2i.ZERO
	return FACES[facing]


## The column a touch means: the one before the party, or its own at the lower edge.
func column_at(at: Vector2) -> Vector2i:
	if at.y > size.y * 0.86:
		return land.party
	var hit: Array = pick(at)
	return hit[0] if hit else land.party + FACES[facing]


## What a touch at ``at`` meets: [its column, whether something stands there], or nothing in the sky. Plants, things and creatures are
## met where their pictures are, the nearest first, and a little beyond for a finger; the ground and the rock where the eye meets them.
func pick(at: Vector2) -> Array:
	var dots := Vector2(_room.size) / size
	var all := _spots.duplicate()
	for row: Array in _seen.values():
		var p: Vector3 = row[0].position
		all.append([Vector2i(roundi(p.x), roundi(p.z)), Vector3(p.x, height(Vector2(p.x, p.z)), p.z), 1.1, 1.7])
	var eye := _camera.global_position
	var best: Array = []
	var nearest := INF
	var plain: Array = []                                    # the nearest that is only in the way, like a tree before a herb
	var plain_far := INF
	for spot: Array in all:
		var foot: Vector3 = spot[1]
		var far := eye.distance_to(foot)
		if far >= nearest or far > FAR or _camera.is_position_behind(foot):
			continue
		var low := _camera.unproject_position(foot) / dots
		var high := _camera.unproject_position(foot + Vector3(0, spot[3], 0)) / dots
		var half := maxf(absf(low.y - high.y) / spot[3] * spot[2] / 2, 26.0)
		if absf(at.x - low.x) <= half and at.y <= low.y + 14 and at.y >= minf(high.y, low.y - 40):
			if useful.is_valid() and not useful.call(spot[0]):
				if far < plain_far:
					plain = [spot[0], true]
					plain_far = far
			else:
				best = [spot[0], true]
				nearest = far
	if best.is_empty():
		best = plain
		nearest = plain_far
	var from := _camera.project_ray_origin(at * dots)
	var along := _camera.project_ray_normal(at * dots)
	var t := 0.4
	while t < minf(nearest, FAR):
		var p := from + along * t
		var c := Vector2i(roundi(p.x), roundi(p.z))
		if land.depth > 0 and p.y < VAULT and land.is_solid(c):
			return [c, true]
		if p.y <= height(Vector2(p.x, p.z)):
			return [c, false]
		t += 0.15 + t * 0.02
	return best


func _gui_input(event: InputEvent) -> void:
	if not event is InputEventMouseButton:
		if event is InputEventMouseMotion and _pressed and scroll.moved(event.global_position):
			_pressed = false
		return
	if event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
		asked.emit(event.global_position)
	elif event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
		_pressed = true
		scroll.hold(event.global_position, func(at: Vector2) -> void:
			if _pressed:
				_pressed = false
				asked.emit(at))
	elif event.button_index == MOUSE_BUTTON_LEFT:
		scroll.let_go()
		if _pressed and _taps.size() < 3:
			var at: Vector2 = event.position
			var hit: Array = [] if at.y > size.y * 0.86 else pick(at)
			if hit and useful.is_valid() and useful.call(hit[0]):      # something to gather, take, dig, enter or fight, wherever it shows
				tapped.emit(hit[0])
			elif at.x < size.x * 0.2 or at.x > size.x * 0.8:
				_taps.append([0, 0, -1 if at.x < size.x * 0.5 else 1])
			elif at.y > size.y * 0.86:
				_taps.append([-1, 0, 0])
			elif hit and hit[0] != land.party + FACES[facing]:       # a place to walk to
				tapped.emit(hit[0])
			else:
				_taps.append([1, 0, 0])
		_pressed = false


func _draw_rose() -> void:
	var font := get_theme_default_font()
	var c := Vector2(_rose.size.x / 2, 22)
	for k in range(-1, 2):
		var name: String = NAMES[posmod(facing + k, 4)]
		var at := c + Vector2(k * 40 - 6, 0)
		_rose.draw_string_outline(font, at, name, HORIZONTAL_ALIGNMENT_LEFT, -1, 20 if k == 0 else 14, 8, Color.WHITE)
		_rose.draw_string(font, at, name, HORIZONTAL_ALIGNMENT_LEFT, -1, 20 if k == 0 else 14, InkTheme.RED if k == 0 else Color(InkTheme.TEXT, 0.6))


# -------------------------------------------------------------- each frame ----
func _process(delta: float) -> void:
	var shows := visible and land != null and land.world != null
	_room.render_target_update_mode = SubViewport.UPDATE_ALWAYS if shows else SubViewport.UPDATE_DISABLED
	if not shows:
		return
	var dots := get_viewport().get_final_transform().get_scale().y
	var want := Vector2i((size * dots).ceil().max(Vector2(16, 16)))
	if _room.size != want:
		_room.size = want
	_camera.keep_aspect = Camera3D.KEEP_HEIGHT if size.x >= size.y else Camera3D.KEEP_WIDTH
	if land.world != _world or land.depth != _depth:
		_forget()
	Sheet.need(Sheet.CELLS[-1])                             # here one stands before the plants
	_light()
	_tend()
	var made := [land.party, land._stand, Sheet.cell, land.stairs.size(), land.stones, land.mouths.size(), land.dens.size(), land.piles.size(), land.signs.size(), land.doubts.size(), _chunks.size(), _painted, deep]
	if made != _shown:
		_shown = made
		_stand_up()
	_live(delta)
	var at := land.shown
	var lies := height(at) + EYE
	_high = lies if is_nan(_high) or absf(lies - _high) > 6 else lerpf(_high, lies, minf(1.0, delta * 9))
	_camera.position = Vector3(at.x + sin(_yaw) * BACK, _high, at.y + cos(_yaw) * BACK)
	_camera.rotation = Vector3(0, _yaw, 0)


func _forget() -> void:
	_world = land.world
	_depth = land.depth
	for row: Array in _chunks.values():
		row[0].queue_free()
	_chunks.clear()
	for row: Array in _seen.values():
		row[0].queue_free()
	_seen.clear()
	_looks.clear()
	_clumps.clear()
	_taken = 0
	_crowded = false
	_shown = []
	_high = NAN
	_yaw = -facing * PI / 2


## The mist of the day, the night with the light of the party, or the dark of the caves.
func _light() -> void:
	var below := land.depth > 0
	var mist := DUSK if below else PAPER
	var far := (land.sight + 1.5 if land.sight > 0 else 40.0) if below else FAR
	var night := 0.0 if below else minf(1.0, land.night * 1.2)
	for m: ShaderMaterial in [_paint, _pictures]:
		m.set_shader_parameter("mist", Vector3(mist.r, mist.g, mist.b))
		m.set_shader_parameter("far", far)
		m.set_shader_parameter("gloom", Vector3(GLOOM.r, GLOOM.g, GLOOM.b))
		m.set_shader_parameter("night", night)
		m.set_shader_parameter("glow", land.glow)
	_air.background_color = mist.lerp(GLOOM, night)


## How high the ground lies at a place between the middles of columns.
func height(at: Vector2) -> float:
	if land.depth > 0:
		return 0.0
	var x := floori(at.x)
	var y := floori(at.y)
	var fx := at.x - x
	var fy := at.y - y
	return lerpf(lerpf(_level(x, y), _level(x + 1, y), fx), lerpf(_level(x, y + 1), _level(x + 1, y + 1), fx), fy)


func _level(x: int, y: int) -> float:
	var key := LandView.chunk_of(Vector2i(x, y))
	var tops := land._tops_of(key)
	var i := posmod(y, S) * S + posmod(x, S)
	var g: Ground = land._grounds.get(key)
	if g and g.over.size() > i and g.over[i]:                # the deck of a bridge
		return land._deck(Vector2i(x, y))
	return 0.0 if tops.is_empty() else tops[i] * LandView.STEP


# ---------------------------------------------------------------- the land ----
## Makes the land around the party, a chunk a frame, and lets go of what is far away.
func _tend() -> void:
	var from := LandView.chunk_of(land.party - Vector2i.ONE * int(FAR))
	var to := LandView.chunk_of(land.party + Vector2i.ONE * int(FAR))
	for key: Vector2i in _chunks.keys():
		if key.x < from.x or key.x > to.x or key.y < from.y or key.y > to.y:
			_chunks[key][0].queue_free()
			_chunks.erase(key)
	var middle := Vector2(land.party) / S - Vector2(0.5, 0.5)
	var wanted := []
	for y in range(from.y, to.y + 1):
		for x in range(from.x, to.x + 1):
			wanted.append(Vector2i(x, y))
	wanted.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return middle.distance_squared_to(a) < middle.distance_squared_to(b))
	var until := Time.get_ticks_usec() + BUDGET
	for key: Vector2i in wanted:
		if not land.has_ground(key):
			continue
		var of := _made_of(key)
		if _chunks.has(key) and _chunks[key][1] == of:
			continue
		var began := Time.get_ticks_usec()
		if _chunks.has(key):
			_chunks[key][0].queue_free()
		var node := Node3D.new()
		node.position = Vector3(key.x * S, 0, key.y * S)
		var signs := []
		for mesh: ArrayMesh in [_caves(key) if land.depth else _lie(key), _built(key, signs)]:
			if mesh:
				var part := MeshInstance3D.new()
				part.mesh = mesh
				part.material_override = _paint
				node.add_child(part)
		_ground.add_child(node)
		_chunks[key] = [node, of, signs]
		took = (Time.get_ticks_usec() - began) / 1000.0
		if Time.get_ticks_usec() > until:
			return


## What the mesh of a chunk depends on: its ground and the grounds around it that it touches.
func _made_of(key: Vector2i) -> Array:
	var g: Ground = land._grounds[key]
	if land.depth:
		return [g, g.dug.size(), land.has_ground(key + Vector2i.UP), land.has_ground(key + Vector2i.RIGHT), land.has_ground(key + Vector2i.DOWN), land.has_ground(key + Vector2i.LEFT)]
	return [g, land._grounds.get(key + Vector2i.RIGHT), land._grounds.get(key + Vector2i.DOWN), land._grounds.get(key + Vector2i.ONE)]


## [colour, mark] of a column, as ``LandView._paint`` has them.
func _look(g: Ground, laid: Array, x: int, y: int) -> Array:
	var i := y * S + x
	var name := g.top[i]
	var solid := land.depth > 0 and g.solid[i] == 1
	if g.ice[i]:
		name = "ice"
	elif g.wet[i]:
		var deep := g.level[i] - g.surface[i] + (2.4 if g.level[i] == World.Z_SEA else 0.8) * (land._drifts.get_pixel(x, y).r - 0.5)
		name = ("ford" if g.water[i] == Ground.RIVER else "shoal") if g.shallow[i] else "deep" if deep > 5.5 else "mid" if deep > 3 else "water"
	elif laid:
		var drift := land._drifts.get_pixel(x, y).r
		for l: Array in laid:
			if drift < l[1]:
				name = l[0]
	if solid:
		name += "#"
	if not _looks.has(name):
		if solid or name == "paved":
			_looks[name] = LandView._rock_look(name)
		else:
			var t: Dictionary = Tables.of("materials")
			var d: Dictionary = t.covers[name] if t.covers.has(name) else t.grounds[name]
			_looks[name] = [Color8(int(d.tint[0]), int(d.tint[1]), int(d.tint[2])), ["mire", 9] if name == "mire" else ["stone", 45] if name == "ford" else t.marks.get(d.style, ["", 0])]
	return _looks[name]


## The nearest copy of a structure on the round planet, as columns from the corner of a chunk.
func _corner(st: Layout.Structure, key: Vector2i) -> Vector2i:
	var around := land.world.voxels()
	return Vector2i(posmod(st.box.position.x - key.x * S + around / 2, around) - around / 2, st.box.position.y - key.y * S)


## The open land of a chunk: a net between the middles of its columns and those of the next chunks.
func _lie(key: Vector2i) -> ArrayMesh:
	var keys := [key, key + Vector2i.RIGHT, key + Vector2i.DOWN, key + Vector2i.ONE]
	var tops := keys.map(func(k: Vector2i) -> PackedInt32Array: return land._tops_of(k))
	var grounds := keys.map(func(k: Vector2i) -> Ground: return land._grounds.get(k))
	var laid := keys.map(func(k: Vector2i) -> Array: return land._laid(k))
	var paved := PackedColorArray()                          # what people laid on the ground
	paved.resize(S * S)
	paved.fill(Color(0, 0, 0, 0))
	var houses: Dictionary = Tables.of("houses")
	for st: Layout.Structure in land.world.layout.in_chunk(key, 0):
		if st.level != 0 or st.kind not in [Layout.YARD, Layout.FIELD, Layout.POND]:
			continue
		var colour := Color8(246, 240, 230) if st.kind == Layout.YARD else Color8(214, 228, 240) if st.kind == Layout.POND else TownView._colour(houses.fields.get(st.label, houses.fields[""]).tint)
		var from := _corner(st, key)
		for y in range(maxi(from.y, 0), mini(from.y + st.box.size.y, S)):
			for x in range(maxi(from.x, 0), mini(from.x + st.box.size.x, S)):
				paved[y * S + x] = colour
	var n := S + 1
	var points := PackedVector3Array()
	var colours := PackedColorArray()
	var indices := PackedInt32Array()
	points.resize(n * n)
	colours.resize(n * n)
	for y in range(n):
		for x in range(n):
			var which := int(x == S) + 2 * int(y == S)
			var sx := x % S
			var sy := y % S
			if tops[which].is_empty():                       # that chunk is not worked out yet: this one comes again when it is
				which = 0
				sx = mini(x, S - 1)
				sy = mini(y, S - 1)
			points[y * n + x] = Vector3(x, tops[which][sy * S + sx] * LandView.STEP, y)
			var own: Color = paved[sy * S + sx] if which == 0 else Color(0, 0, 0, 0)
			colours[y * n + x] = own if own.a > 0 else _look(grounds[which], laid[which], sx, sy)[0]
	indices.resize(S * S * 6)
	var k := 0
	for y in range(S):
		for x in range(S):
			var a := y * n + x
			for i: int in [a, a + 1, a + n + 1, a, a + n + 1, a + n]:
				indices[k] = i
				k += 1
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_COLOR] = colours
	parts[Mesh.ARRAY_INDEX] = indices
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	return out


## Whether rock stands on a column below the ground; so does what is not worked out.
func _rock(at: Vector2i) -> bool:
	var g: Ground = land._grounds.get(LandView.chunk_of(at))
	return g == null or g.solid[posmod(at.y, S) * S + posmod(at.x, S)] == 1


## The caves and halls of a chunk: a level floor, the rock as blocks around it, and a vault of stone.
func _caves(key: Vector2i) -> ArrayMesh:
	var g: Ground = land._grounds[key]
	var parts := Parts.new()
	var roof := Color8(58, 60, 76)
	for y in range(S):
		for x in range(S):
			if g.solid[y * S + x] == 1:
				continue
			var at := key * S + Vector2i(x, y)
			var floor_: Color = _look(g, [], x, y)[0]
			parts.quad(Vector3(x - 0.5, 0, y - 0.5), Vector3(x + 0.5, 0, y - 0.5), Vector3(x + 0.5, 0, y + 0.5), Vector3(x - 0.5, 0, y + 0.5), floor_, Vector2.ZERO)
			parts.quad(Vector3(x - 0.5, VAULT, y - 0.5), Vector3(x + 0.5, VAULT, y - 0.5), Vector3(x + 0.5, VAULT, y + 0.5), Vector3(x - 0.5, VAULT, y + 0.5), roof, Vector2(-1, 0))
			for i in range(4):
				var d := FACES[i]
				if not _rock(at + d):
					continue
				var o: Ground = land._grounds.get(LandView.chunk_of(at + d))
				var stone: Color = LandView._rock_look(o.top[posmod(at.y + d.y, S) * S + posmod(at.x + d.x, S)].trim_suffix("#") + "#")[0] if o else Color8(96, 100, 120)
				var shade := (1.0 if d.x == 0 else 0.86) * (0.92 + 0.16 * LandView.steady(at.x + d.x, at.y + d.y) / 10000.0)
				var right := FACES[(i + 1) % 4]
				var a := Vector2(x, y) + Vector2(d) * 0.5 - Vector2(right) * 0.5
				parts.face(Vector3(a.x, 0, a.y), Vector3(right.x, 0, right.y), Vector3(0, VAULT, 0), Color(stone.r * shade, stone.g * shade, stone.b * shade), false)
	return parts.mesh()


## The houses and walls whose corner lies in a chunk. ``signs``: gets [picture, where, how large] of what hangs on them.
func _built(key: Vector2i, signs: Array) -> ArrayMesh:
	var parts := Parts.new()
	var g: Ground = land._grounds.get(key)
	if g and land.depth == 0 and g.over.size() == S * S:     # the planks of a bridge, a column each
		for i in range(S * S):
			if g.over[i]:
				var c := Vector3(i % S, land._deck(key * S + Vector2i(i % S, i / S)), i / S)
				parts.quad(c + Vector3(-0.5, 0, -0.5), c + Vector3(0.5, 0, -0.5), c + Vector3(0.5, 0, 0.5), c + Vector3(-0.5, 0, 0.5), Color8(168, 128, 84), Vector2(1, 1))
	for st: Layout.Structure in land.world.layout.in_chunk(key, land.depth):
		var from := _corner(st, key)
		if from.x < 0 or from.y < 0 or from.x >= S or from.y >= S or st.kind not in [Layout.BUILDING, Layout.WALL, Layout.ENTRANCE]:
			continue
		var foot := land._foot(st) * LandView.STEP if land.depth == 0 else 0.0
		var a := Vector3(from.x - 0.5, foot, from.y - 0.5)
		var w := float(st.box.size.x)
		var d := float(st.box.size.y)
		var east := Vector3(w, 0, 0)
		var south := Vector3(0, 0, d)
		var here := Vector3(key.x * S, 0, key.y * S)
		if st.kind == Layout.ENTRANCE:
			var c := here + a + (east + south) / 2
			if st.label != "mountain gate":
				signs.append(["stair", c, 2.0])
			if st.role and Tables.of("ink").places.has("sign/" + st.role):
				signs.append(["sign/" + st.role, c + Vector3(0, 2.0, 0), 1.4])
			continue
		if st.kind == Layout.WALL:
			var tall := (TOWER if st.label == "gate tower" else WALL) * (0.55 if st.ruined else 1.0)
			var up := Vector3(0, tall, 0)
			parts.face(a + south, east, up, STONE)
			parts.face(a, east, up, STONE.darkened(0.08))
			parts.face(a + east, south, up, SHADE)
			parts.face(a, south, up, SHADE)
			parts.face(a + up, east, south, Color8(244, 242, 238))
			continue
		if st.ruined:
			var ruin := TownView._colour(Tables.of("houses").ruin)
			for side: Array in [[a, east, 1.0], [a, south, 0.8], [a + south, east * 0.45, 0.5], [a + east + south * 0.3, south * 0.7, 0.6]]:
				parts.face(side[0], side[1], Vector3(0, side[2], 0), ruin)
			continue
		var tall := STOREY + (0.5 if st.role.begins_with("temple") or st.role == "inn" else 0.0)
		var up := Vector3(0, tall, 0)
		parts.face(a + south, east, up, PLASTER)
		parts.face(a, east, up, SHADE)
		parts.face(a + east, south, up, SHADE)
		parts.face(a, south, up, PLASTER)
		var roof := TownView._roof(st)
		var o := 0.45
		var long := w >= d
		var top := tall + clampf((d if long else w) * 0.3, 0.9, 2.0)
		var low := tall - 0.18
		if long:
			var ridge := [a + Vector3(-o, top, d / 2), a + Vector3(w + o, top, d / 2)]
			parts.quad(a + Vector3(-o, low, d + o), a + Vector3(w + o, low, d + o), ridge[1], ridge[0], roof, Vector2(w + 2 * o, d / 2 + o))
			parts.quad(a + Vector3(-o, low, -o), a + Vector3(w + o, low, -o), ridge[1], ridge[0], roof.darkened(0.1), Vector2(w + 2 * o, d / 2 + o))
			for x: float in [0.0, w]:
				parts.quad(a + Vector3(x, tall, 0), a + Vector3(x, tall, d), a + Vector3(x, top, d / 2), a + Vector3(x, top, d / 2), SHADE, Vector2(-1, 0))
		else:
			var ridge := [a + Vector3(w / 2, top, -o), a + Vector3(w / 2, top, d + o)]
			parts.quad(a + Vector3(w + o, low, -o), a + Vector3(w + o, low, d + o), ridge[1], ridge[0], roof, Vector2(d + 2 * o, w / 2 + o))
			parts.quad(a + Vector3(-o, low, -o), a + Vector3(-o, low, d + o), ridge[1], ridge[0], roof.darkened(0.1), Vector2(d + 2 * o, w / 2 + o))
			for y: float in [0.0, d]:
				parts.quad(a + Vector3(0, tall, y), a + Vector3(w, tall, y), a + Vector3(w / 2, top, y), a + Vector3(w / 2, top, y), PLASTER, Vector2(-1, 0))
		var out := Vector3(Layout.SIDES[st.face].x, 0, Layout.SIDES[st.face].y)
		var along := Vector3(absf(out.z), 0, absf(out.x))
		var door := Vector3(st.door.x - st.box.position.x + from.x, foot, st.door.y - st.box.position.y + from.y) - out * 0.48
		parts.face(door - along * 0.45, along * 0.9, Vector3(0, 1.6, 0), WOOD)
		if st.role and Tables.of("ink").places.has("sign/" + st.role):
			signs.append(["sign/" + st.role, here + door + out * 0.1 + Vector3(0, 1.75, 0), 1.3])
	return parts.mesh()


# ---------------------------------------------------- what stands in the land ----
func _part(name: String) -> Rect2:
	if not _parts.has(name):
		_parts[name] = Pictures.part(name)
	return _parts[name]


## Every picture around the party in one mesh, the farthest first, and the things that have a body of their own.
func _stand_up() -> void:
	var here := land.party
	var world := land.world
	var around := world.voxels()
	var rows := []                                           # [how far, picture, foot, how large, how strong], and for a clump its place and how far aside
	_spots.clear()
	if _crowded and (here - _cleared).length_squared() > NEAR * NEAR:      # the plants of the land the party has left make way
		_crowded = false
		_cleared = here
		_clumps.clear()
		_taken = 0
	var reach := int(FAR) if land.depth == 0 else 24
	var from := LandView.chunk_of(here - Vector2i.ONE * reach)
	var to := LandView.chunk_of(here + Vector2i.ONE * reach)
	for cy in range(from.y, to.y + 1):
		for cx in range(from.x, to.x + 1):
			var key := Vector2i(cx, cy)
			var g: Ground = land._grounds.get(key)
			if g == null:
				continue
			var known: Dictionary = land.found[land.depth].get(Vector2i(posmod(cx, world.w * 16), cy), {})
			for spot: Vector2i in g.plants:
				var at := key * S + spot
				var gap := (at - here).length_squared()
				var p: Dictionary = g.plants[spot]
				if gap > (reach * reach if p.tree else BUSHES * BUSHES) or gap < 0.5 or (Herbs.hides(p) and not known.has(spot)):
					continue
				var size: float = (LandView.TREE if p.tree else p.get("size", 1.5)) * LARGER
				var picture := "plant/%s/%d" % [p.picture, (posmod(at.x, around) * 7 + at.y * 13) % 4]
				var foot := Vector3(at.x, height(Vector2(at)), at.y)
				_spots.append([at, foot, size * (0.3 if p.tree else 0.6), size * (0.55 if p.tree else 0.7)])
				var clumps: Array = _clumps_of(picture) if deep and gap <= (NEAR * NEAR if p.tree else NEAR_BUSH * NEAR_BUSH) else []
				if clumps.is_empty():
					rows.append([gap, picture, foot, size, 1.0])
					continue
				var turn_ := LandView.steady(posmod(at.x, around), at.y) % 628 / 100.0
				var open := clampf(((NEAR if p.tree else NEAR_BUSH) - sqrt(gap)) / SOON, 0.0, 1.0)      # at the rim it still looks like its one picture
				for i in range(clumps[1].size()):
					if clumps[1][i] < 0:                          # nothing in it
						continue
					var aside: float = (clumps[1][i] - 0.5) * size if i else 0.0
					var out := Vector3(aside, 0, sin(turn_ + i * 2.4) * DEEP * size if i else 0.0) * open
					rows.append([(Vector2(foot.x + out.x, foot.z + out.z) - Vector2(here)).length_squared(), picture, foot + out, size, 1.0, clumps[0] + i + 1, -aside * open])
			if _chunks.has(key):
				for s: Array in _chunks[key][2]:
					rows.append([Vector2(s[1].x - here.x, s[1].z - here.y).length_squared() - 1.0, s[0], s[1], s[2], 1.0])
	if land.depth == 0:
		for y in range(-TUFTS, TUFTS + 1):
			for x in range(-TUFTS, TUFTS + 1):
				var at := here + Vector2i(x, y)
				var v := LandView.steady(posmod(at.x, around), at.y)
				var g: Ground = land._grounds.get(LandView.chunk_of(at))
				if g == null or x * x + y * y > TUFTS * TUFTS or x * x + y * y < 2:
					continue
				var mark: Array = _look(g, land._laid(LandView.chunk_of(at)), posmod(at.x, S), posmod(at.y, S))[1]
				if v / 100 < mark[1] and mark[0] in UPRIGHT:
					rows.append([float(x * x + y * y), "mark/%s/%d" % [mark[0], v % 6], Vector3(at.x, height(Vector2(at)), at.y), 1.1, 0.9])
	var parts := Parts.new()
	var near := func(at: Vector2i) -> Vector2i: return Vector2i(at.x + roundi(float(here.x - at.x) / around) * around, at.y)
	for at: Vector3i in land.stairs:
		if at.z == land.depth:
			var p: Vector2i = near.call(Vector2i(at.x, at.y))
			rows.append([float((p - here).length_squared()), "stair", Vector3(p.x, height(Vector2(p)), p.y), 2.0, 1.0])
			_spots.append([p, Vector3(p.x, height(Vector2(p)), p.y), 1.6, 1.6])
	if land.depth == 0:
		for at: Vector2i in land.signs + land.doubts:
			var p: Vector2i = near.call(at)
			rows.append([float((p - here).length_squared()), "thing/ore", Vector3(p.x, height(Vector2(p)), p.y), 0.9, 1.0])
			_spots.append([p, Vector3(p.x, height(Vector2(p)), p.y), 0.9, 0.9])
		for s: Array in land.stones:                         # an array stone: white, and blue once the party has touched it
			var p: Vector2i = near.call(s[0])
			if p == here:                                    # the party stands at it, and would stand in it
				continue
			var c := Vector3(p.x, height(Vector2(p)), p.y)
			var stone := Color8(190, 214, 240) if s[1] else Color8(238, 238, 243)
			_spots.append([p, c, 0.8, 2.0])
			for i in range(4):
				var out := Vector3(FACES[i].x, 0, FACES[i].y)
				var side := Vector3(FACES[(i + 1) % 4].x, 0, FACES[(i + 1) % 4].y)
				parts.face(c + out * 0.3 - side * 0.3, side * 0.6, Vector3(0, 2.0, 0), stone if i % 2 == 0 else stone.darkened(0.12))
			parts.quad(c + Vector3(-0.3, 2.0, -0.3), c + Vector3(0.3, 2.0, -0.3), c + Vector3(0.3, 2.0, 0.3), c + Vector3(-0.3, 2.0, 0.3), stone, Vector2(-1, 0))
			for i in range(4):                                # its rope of straw
				var out := Vector3(FACES[i].x, 0, FACES[i].y) * 0.32
				var side := Vector3(FACES[(i + 1) % 4].x, 0, FACES[(i + 1) % 4].y) * 0.32
				parts.face(c + out - side + Vector3(0, 1.1, 0), side * 2, Vector3(0, 0.14, 0), Color8(182, 142, 84), false)
		for at: Vector2i in land.dens:                       # a red flag
			var p: Vector2i = near.call(at)
			var c := Vector3(p.x, height(Vector2(p)), p.y)
			for turn_: Vector3 in [Vector3(1, 0, 0), Vector3(0, 0, 1)]:
				parts.face(c - turn_ * 0.04, turn_ * 0.08, Vector3(0, 2.6, 0), InkMesh.SUMI, false)
				parts.quad(c + Vector3(0, 2.6, 0), c + Vector3(0, 1.8, 0), c + turn_ * 1.1 + Vector3(0, 2.2, 0), c + turn_ * 1.1 + Vector3(0, 2.2, 0), Color8(168, 32, 38), Vector2(-1, 0))
	for at: Vector2i in land.mouths:                         # the mouth of a cave: a dark hole between boulders, or the light that falls in
		var p: Vector2i = near.call(at)
		var c := Vector3(p.x, height(Vector2(p)) + 0.04, p.y)
		_spots.append([p, c, 2.6, 1.0])
		parts.quad(c + Vector3(-1.3, 0, -1.0), c + Vector3(1.3, 0, -1.0), c + Vector3(1.3, 0, 1.0), c + Vector3(-1.3, 0, 1.0), Color(1.0, 0.97, 0.82) if land.depth else Color8(38, 36, 44), Vector2(-1, 0))
		for k in range(7):
			var a := TAU * k / 7 + 0.4
			rows.append([float((p - here).length_squared()) + 2.0 * sin(a), "mark/stone/%d" % (k % 6), c + Vector3(cos(a) * 1.5, 0, sin(a) * 1.2), 0.8, 1.0])
	for at: Vector3i in land.piles:
		if at.z == land.depth:
			var p: Vector2i = near.call(Vector2i(at.x, at.y))
			rows.append([float((p - here).length_squared()), "thing/chest", Vector3(p.x, height(Vector2(p)), p.y), 0.8, 1.0])
			_spots.append([p, Vector3(p.x, height(Vector2(p)), p.y), 0.8, 0.8])
	_marks.mesh = parts.mesh()
	rows.sort_custom(func(a: Array, b: Array) -> bool: return a[0] > b[0])
	var n := rows.size()
	clumped = rows.filter(func(r: Array) -> bool: return r.size() > 5 and r[2].x == floorf(r[2].x) and r[2].z == floorf(r[2].z)).size()
	var points := PackedVector3Array()
	var colours := PackedColorArray()
	var uvs := PackedVector2Array()
	var widths := PackedVector2Array()
	var indices := PackedInt32Array()
	points.resize(n * 4)
	colours.resize(n * 4)
	uvs.resize(n * 4)
	widths.resize(n * 4)
	indices.resize(n * 6)
	var places := PackedFloat32Array()
	places.resize(n * 8)
	for i in range(n):
		var row: Array = rows[i]
		var clump: int = row[5] if row.size() > 5 else 0
		var part := _part(row[1]) if clump == 0 else Rect2(0, 0, 1, 1)
		for k in range(4):
			places[(i * 4 + k) * 2] = clump
			places[(i * 4 + k) * 2 + 1] = row[6] if clump else 0.0
		var size: float = row[3]
		var foot: Vector3 = row[2] - Vector3(0, size * FOOT, 0)
		for k in range(4):
			var cx := float(k == 1 or k == 2)
			var cy := float(k >= 2)
			points[i * 4 + k] = foot + Vector3(0, size * cy, 0)
			colours[i * 4 + k] = Color(cx, cy, float(row[1].begins_with("plant/")), row[4])
			uvs[i * 4 + k] = part.position + Vector2(cx, 1 - cy) * part.size
			widths[i * 4 + k] = Vector2(size, 0)
		for k in range(6):
			indices[i * 6 + k] = i * 4 + [0, 1, 2, 0, 2, 3][k]
	if n == 0:
		_things.mesh = null
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colours
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = widths
	arrays[Mesh.ARRAY_INDEX] = indices
	arrays[Mesh.ARRAY_CUSTOM0] = places
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_CUSTOM_RG_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
	mesh.custom_aabb = AABB(Vector3(here.x - 80, -200, here.y - 80), Vector3(160, 600, 160))      # the pictures are as wide as they are only in the shader
	_things.mesh = mesh


## The clumps of a plant, once all of them are painted: [the first place among the leaves, the middle of each]. Empty until then, and
## for a plant that is all one.
func _clumps_of(picture: String) -> Array:
	if not _clumps.has(picture):
		var all: Array = Strokes.clumps(Strokes.recipe("ink/" + picture)) if Studio.paints() and Strokes.has("ink/" + picture) else []
		var full := all.filter(func(c: Array) -> bool: return not c[1].is_empty())
		if full.size() < 2:
			_clumps[picture] = [-1, [], 0, 0]
			return []
		if _taken + all.size() > LEAVES:                    # no room, until the party has gone on a while
			_crowded = true
			return []
		if _leaves == null:
			var blank := Image.create_empty(LEAF, LEAF, true, Image.FORMAT_RGBA8)
			var sheets: Array[Image] = []
			for i in range(LEAVES):
				sheets.append(blank)
			_leaves = Texture2DArray.new()
			_leaves.create_from_images(sheets)
			_pictures.set_shader_parameter("leaves", _leaves)
		_clumps[picture] = [_taken, all.map(func(c: Array) -> float: return -1.0 if c[1].is_empty() else c[0]), 0, full.size()]
		for i in range(all.size()):
			if not all[i][1].is_empty():
				Studio.me().order("ink/%s#%d" % [picture, i], LEAF, _hang_clump.bind(picture, _taken + i))
		_taken += all.size()
	var known: Array = _clumps[picture]
	return known if known[0] >= 0 and known[2] == known[3] else []


func _hang_clump(image: Image, picture: String, place: int) -> void:
	if not _clumps.has(picture) or _leaves == null:
		return
	image.convert(Image.FORMAT_RGBA8)
	image.generate_mipmaps()
	_leaves.update_layer(image, place)
	_clumps[picture][2] += 1
	if _clumps[picture][2] == _clumps[picture][3]:
		_painted += 1


# ------------------------------------------------------------ the creatures ----
## Everybody the party sees stands in the land as a picture that faces it.
func _live(delta: float) -> void:
	var life: Life = land._beasts.life
	var now := {}
	var around := land.world.voxels()
	var sight: float = minf(land._beasts.sight, FAR * 0.9)
	if land.depth > 0 and land.sight > 0:
		sight = land.sight + 1.0
	var dim := 1.0 - 0.6 * (0.0 if land.depth else minf(1.0, land.night * 1.2))
	if life:
		for b in life.beings:
			var at := Vector2(b.x, b.y)
			at.x += roundf((land.shown.x - at.x) / around) * around
			var gap := at.distance_to(land.shown)
			if gap > sight or b.dead:
				continue
			var row: Array = _seen.get(b, [])
			if row.is_empty():
				var sprite := Sprite3D.new()
				sprite.billboard = BaseMaterial3D.BILLBOARD_FIXED_Y
				sprite.shaded = false
				sprite.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
				sprite.render_priority = 1
				sprite.flip_h = true                         # the pictures look to the left
				_beasts.add_child(sprite)
				row = [sprite, at]
			elif at.distance_to(row[1]) > 4:
				row[1] = at
			else:
				row[1] = LandView.glide(row[1], at, delta)
			var sprite: Sprite3D = row[0]
			var tall := 1.7 * BeastView.size_of(b.species)
			if sprite.texture == null or sprite.get_meta("fine", 0) < 256:
				var painted := Studio.picture(BeastView.strokes(b.species.key), 256)
				if painted:
					sprite.texture = painted
					sprite.set_meta("fine", painted.get_width())
				elif sprite.texture == null and not Studio.paints() and Studio.fixed():
					var fixed := AtlasTexture.new()
					fixed.atlas = BeastView.atlas()
					fixed.region = BeastView.place(b.species.key)
					sprite.texture = fixed
					sprite.set_meta("fine", 1 << 20)
				if sprite.texture:
					sprite.pixel_size = tall / sprite.texture.get_width()
			var tint: Color = BeastView.DIRE if b.species.has("dire") else BeastView.tint(b.aspect) if b.aspect else Color.WHITE
			sprite.modulate = Color(tint.r * dim, tint.g * dim, tint.b * dim, clampf((sight - gap) / 4.0, 0.0, 1.0))
			sprite.position = Vector3(row[1].x, height(row[1]) + tall * 0.4 + (1.3 if b.domain == Life.AIR else 0.0), row[1].y)
			now[b] = row
	for b: Life.Being in _seen:
		if not now.has(b):
			_seen[b][0].queue_free()
	_seen = now
