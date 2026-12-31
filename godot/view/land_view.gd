class_name LandView
extends Node2D
## The land around the party in ink: washes for the ground, strokes along shores and steps, plants, and the party.
##
## All meshes are measured in columns and scaled by ``zoom``. Chunks are worked out a few rows per frame, so that walking
## never stalls, also where there are no threads (the web version).

const S := World.CHUNK
const ZOOMS: Array[int] = [10, 14, 20, 28, 40, 56]
const BUDGET := 7000                 # microseconds per frame for new land

var world: World
var party := Vector2i.ZERO           # x may leave the map to the east or west; the planet is round
var shown := Vector2.ZERO            # where the party is drawn, on its way to ``party``
const TREE := 2.5                       # columns the picture of a tree is wide, the largest of all
var zoom := 28
var facing := 1
static var step_time := 0.2          # seconds the party takes for a step
var hurry := false                   # nothing is shown yet, so that frames may take longer

var ahead: Array[Vector2i] = []      # chunks somebody will need soon; worked out when nothing else is to be done

var _grounds := {}                   # Vector2i -> Ground, ready ones
var depth := 0                       # 1 below the ground
var gone := [{}, {}]                 # by depth: chunk of the map -> places in it whose plant is gone
var found := [{}, {}]                # by depth: chunk of the map -> {place: true} of hidden plants the party has noticed
var gathered: Dictionary:
	get: return gone[depth]
var dug := {}                        # chunk of the map -> {place: true} where rock was taken away below
var piles: Array = []                # Vector3i of what lies on the ground
var stairs: Array = []:              # Vector3i of the ways down into dungeons
	set(v):
		stairs = v
		_clear_around()
var mouths: Array = []               # Vector2i of the mouths of natural caves
var dens: Array = []                 # Vector2i of the monsters and lost animals the party looks for
var signs: Array = []                # Vector2i of places where ore is known to lie
var doubts: Array = []               # ... and where something lies that nobody in the party can tell
var _making := {}                    # ... those in work
var _chunks := {}                    # Vector2i -> [ground node, plant node]
var _built := {}                     # structure -> its node, for all that touch a painted chunk
var _to_build: Array[Layout.Structure] = []
var _spans := {}                     # bridge -> its node, for all near the painted chunks
const LAY := Vector2(0.72, 0.36)      # the slanted view: what a step east is on the sheet; a step south goes as far to the left
const RISE := 0.88                    # ... and a column of height
const AHEAD: Array[Vector2i] = [Vector2i(1, 1), Vector2i(2, 1), Vector2i(1, 2), Vector2i(2, 2), Vector2i(3, 2), Vector2i(2, 3), Vector2i(3, 3), Vector2i(4, 3), Vector2i(3, 4), Vector2i(4, 4)]      # the columns before one, on the sheet
const TALL := 11                      # levels of the highest cliff that is reckoned with, see ``Cliffs``
static var _far_ahead: Array[Vector2i] = _columns_ahead()      # AHEAD, and those whose cliff may still reach so high
const STEP := 0.7                     # ... and a level of the land, which lies in terraces
const SINK := STEP / (2 * 0.36)       # the same on the slanted ground: so far a column moves to the north-west for each level
var _tops := {}                       # chunk -> the level of every column as it is shown: water, and one level under all a place has built
var _lie: Relief = null               # the lie of the land, for the levels of places
var _feet := {}                       # structure -> the level it stands on
var _hills := {}                      # column -> [count, [[mesh, material, chunk]] of the higher ground before it]
var _washes := {}                     # chunk -> the material that washes its ground
var _base := 0.0                      # how high the middle of the screen lies
var slant := false:                   # the land seen from the south-east and above, with houses as bodies; a trial, see ``SlantTown``
	set(v):
		if v == slant:
			return
		slant = v
		_beasts.slant = v
		var flat := Transform2D(Vector2(LAY.x, LAY.y), Vector2(-LAY.x, LAY.y), Vector2.ZERO) if v else Transform2D.IDENTITY
		_low.transform = flat
		_flat.transform = flat
		_fog.transform = flat
		_stand += 1
		_walker.visible = v
		if world:
			for key: Vector2i in _chunks.keys():
				_drop(key)
			for st: Layout.Structure in _built:
				_built[st].queue_free()
			_built.clear()
			for b: Bridges.Bridge in _spans:
				_spans[b].queue_free()
			_spans.clear()
			_survey()
var _low := Node2D.new()
var _flat := Node2D.new()             # what lies on the ground of a town, in the slanted view
var _walker := Node2D.new()           # the party, where it has to stand behind houses
var _town := Node2D.new()
var _high := Node2D.new()
var _beasts := BeastView.new()
var small := SmallView.new()
var figure := "":                     # who leads the party, see ``Hero.look``
	set(v):
		figure = v
		_figure.queue_redraw()
var _figure := Node2D.new()
var _dark := Node2D.new()             # over the caves, where no light falls
var _eyes := Node2D.new()             # of those who see in the dark
var sight := 0.0                      # columns the party sees in the caves; 0: everything is lit
var _lit_to := 40.0
var night := 0.0                      # how thick the darkness lies on the open land
var glow := 9.0                       # columns the party sees there
var atlas: Atlas = null               # what was ever in sight; without it all of the land shows
var clear := 15.0                     # columns the party sees on the open land right now
var _fog := Node2D.new()              # over what is not, or not any more, in sight
var _fogged := []                     # what its picture was made of
var stones: Array = []:              # [Vector2i, whether the party has touched it] of the array stones near by
	set(v):
		stones = v
		_clear_around()
const FREE := Rect2i(-2, -2, 7, 7)   # columns around an array stone or a stair on which nothing grows: around it, and before it in both views
var slowest := 0.0                     # milliseconds the largest building took to paint
var _marks := Node2D.new()           # stairs, stones, flags and bundles: each stands among the plants and houses, see ``_mark``
var _pen: Node2D = null              # on what the pictures of those are drawn right now
var _cleared := {}                   # what was cleared already: column -> true
var _stand := 0                      # counts on when houses or plants on the screen change
var _behinds := {}                   # column -> [count, [node of a house, depth of its piece] before it, whether a house hides it wholly]
var _fronts := {}                    # column -> [count, [plant, column] before it]
var _thin := {}                      # nodes of the houses that hide a stair or a stone
var _brush := Pictures.brush()
var _drifts: Image = preload("res://art/drifts.png").get_image()


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for part: Node2D in [_low, _flat, _town, _high, _marks, _beasts, small, _figure, _walker, _fog, _dark, _eyes]:
		add_child(part)
	_figure.draw.connect(_draw_figure)
	_beasts.rank = func(col: Vector2) -> int: return _behind(col)[0]
	_beasts.cover = _cover
	_beasts.hills = func(col: Vector2i) -> Array:
		return hills_before(col).map(func(h: Array) -> Array: return [h[0], h[1], Transform2D(Vector2(LAY.x, LAY.y), Vector2(-LAY.x, LAY.y), lay(Vector2(h[2] * S) - shown - Vector2(0.5, 0.5)))])
	_beasts.rise = func(col: Vector2) -> float: return rise(Vector2i(col.round()))
	_walker.draw.connect(func() -> void: _draw_party(_walker))
	_walker.visible = false
	_fog.z_index = 4000                                      # as the party, which stands in the clear; the night lies over both
	_fog.material = ShaderMaterial.new()
	_fog.material.shader = preload("res://view/fog.gdshader")
	_fog.material.set_shader_parameter("grain", Pictures.GRAIN)
	_fog.draw.connect(func() -> void:
		var half := _middle() / zoom + Vector2(1, 1)
		if slant:                                            # it lies on the ground
			half = Vector2.ONE * (half.x / LAY.x + half.y / LAY.y) / 2
		_fog.draw_rect(Rect2(-half, half * 2), Color.WHITE))
	_dark.z_index = 4001
	_dark.material = ShaderMaterial.new()
	_dark.material.shader = preload("res://view/dark.gdshader")
	_dark.draw.connect(func() -> void:
		var half := _middle() / zoom + Vector2(1, 1)
		_dark.draw_rect(Rect2(-half, half * 2), Color.WHITE))
	_eyes.z_index = 4002
	_eyes.draw.connect(_draw_eyes)


func enter(new_world: World, at: Vector2i, new_depth: int = 0) -> void:
	world = new_world
	depth = new_depth
	party = at
	shown = at
	_grounds.clear()
	_making.clear()
	_cleared.clear()
	_tops.clear()
	_feet.clear()
	_lie = null
	_base = INF
	_stand += 1
	ahead.clear()
	_beasts.clear()
	small.clear()
	for key: Vector2i in _chunks.keys():
		_drop(key)
	_survey()


static func chunk_of(at: Vector2i) -> Vector2i:
	return Vector2i(floori(float(at.x) / S), floori(float(at.y) / S))


## The ground of a chunk, worked out at once if need be; null beyond the poles.
func ground(c: Vector2i) -> Ground:
	if _grounds.has(c):
		return _grounds[c]
	if c.y < 0 or c.y >= world.h * 16:
		return null
	var g := _begin(c)
	g.work()
	_finished(c)
	return g


## Works on the ground of a chunk for some microseconds; whether it is there.
func prepare(c: Vector2i, budget: int) -> bool:
	if _grounds.has(c) or c.y < 0 or c.y >= world.h * 16:
		return true
	if not _begin(c).work(budget):
		return false
	_finished(c)
	return true


## A worked out ground, without the plants that somebody has gathered.
func _finished(c: Vector2i) -> void:
	var g: Ground = _making[c]
	_making.erase(c)
	_grounds[c] = g
	var corner := Vector2i(posmod(c.x, world.w * 16), c.y) * S
	for spot: Vector2i in gathered.get(corner / S, []):
		g.plants.erase(spot)
	for at: Vector2i in _free_spots():
		_clear(c, g, at)
	_stand += 1


## The columns that have to stand free: array stones and stairs on the ground.
func _free_spots() -> Array:
	if depth:
		return []
	var out := stones.map(func(s: Array) -> Vector2i: return s[0])
	for at: Vector3i in stairs:
		if at.z == 0:
			out.append(Vector2i(at.x, at.y))
	return out


## Takes the plants of a ground away that stand around or before a column. Whether there were any.
func _clear(c: Vector2i, g: Ground, at: Vector2i) -> bool:
	var from := Vector2i(posmod(at.x - c.x * S + world.voxels() / 2, world.voxels()) - world.voxels() / 2, at.y - c.y * S) + FREE.position
	var any := false
	for y in range(maxi(from.y, 0), mini(from.y + FREE.size.y, S)):
		for x in range(maxi(from.x, 0), mini(from.x + FREE.size.x, S)):
			any = g.plants.erase(Vector2i(x, y)) or any
	return any


## Nothing grows around an array stone or a stair, so that neither a tree nor a bush hides it: clears the grounds that are worked out.
func _clear_around() -> void:
	if world == null:
		return
	for at: Vector2i in _free_spots():
		if _cleared.has(at):
			continue
		_cleared[at] = true
		for key: Vector2i in _grounds:
			if _clear(key, _grounds[key], at) and _chunks.has(key):
				_chunks[key][1].queue_free()
				_chunks[key][1] = _standing(key)
				_stand += 1
	if _cleared.size() > 400:
		_cleared.clear()


## [x, y] of every column whose plant is gone, to be saved.
func gathered_places() -> Array:
	var out := []
	for d in range(2):
		for c: Vector2i in gone[d]:
			for spot: Vector2i in gone[d][c]:
				out.append([c.x * S + spot.x, c.y * S + spot.y, d] if d else [c.x * S + spot.x, c.y * S + spot.y])
	return out


func dug_places() -> Array:
	var out := []
	for c: Vector2i in dug:
		for spot: Vector2i in dug[c]:
			out.append([c.x * S + spot.x, c.y * S + spot.y])
	return out


## Takes the rock from a column below the ground.
func dig(at: Vector2i) -> void:
	var c := chunk_of(Vector2i(posmod(at.x, world.voxels()), at.y))
	var spot := Vector2i(posmod(at.x, S), posmod(at.y, S))
	dug.get_or_add(c, {})[spot] = true
	var key := chunk_of(at)
	if depth and _grounds.has(key):
		_grounds[key].dig(spot)
		for k: Vector2i in [key, key + Vector2i.RIGHT, key + Vector2i.DOWN]:       # their edges show the step to this column
			if _chunks.has(k) and (k == key or spot.x == S - 1 or spot.y == S - 1):
				_drop(k)
				_paint(k, true)


## Whether rock or a wall of rock bars a column.
func is_solid(at: Vector2i) -> bool:
	var col := column(at)
	return depth > 0 and (col.is_empty() or col[0].solid[col[1]] == 1)


## Takes plants from the land for good. ``places``: columns, on any lap around the planet.
func gather(places: Array) -> void:
	for at: Vector2i in places:
		var c := chunk_of(Vector2i(posmod(at.x, world.voxels()), at.y))
		var spot := Vector2i(posmod(at.x, S), posmod(at.y, S))
		if not gathered.has(c):
			gathered[c] = []
		gathered[c].append(spot)
		for key: Vector2i in _grounds:
			if key.y == c.y and posmod(key.x - c.x, world.w * 16) == 0:
				_grounds[key].plants.erase(spot)
				if _chunks.has(key):
					_chunks[key][1].queue_free()
					_chunks[key][1] = _standing(key)
	_stand += 1


## The plant on a column as far as the party knows, or null.
func plant_at(at: Vector2i) -> Variant:
	var col := column(at)
	if col.is_empty():
		return null
	var spot := Vector2i(posmod(at.x, S), posmod(at.y, S))
	var p: Variant = col[0].plants.get(spot)
	return p if p == null or not Herbs.hides(p) or found[depth].get(chunk_of(Vector2i(posmod(at.x, world.voxels()), at.y)), {}).has(spot) else null


## [place, plant] of what hides within some columns of the party and has not been noticed.
func hidden_near(r: int) -> Array:
	var out := []
	var from := chunk_of(party - Vector2i(r, r))
	var to := chunk_of(party + Vector2i(r, r))
	for cy in range(from.y, to.y + 1):
		for cx in range(from.x, to.x + 1):
			var g: Ground = _grounds.get(Vector2i(cx, cy))
			if g == null:
				continue
			var known: Dictionary = found[depth].get(Vector2i(posmod(cx, world.w * 16), cy), {})
			for spot: Vector2i in g.plants:
				var at := Vector2i(cx, cy) * S + spot
				if maxi(absi(at.x - party.x), absi(at.y - party.y)) <= r and Herbs.hides(g.plants[spot]) and not known.has(spot):
					out.append([at, g.plants[spot]])
	return out


## The party has noticed plants: from now on they show.
func reveal(places: Array) -> void:
	var redraw := {}
	for at: Vector2i in places:
		var key := chunk_of(at)
		found[depth].get_or_add(Vector2i(posmod(key.x, world.w * 16), key.y), {})[Vector2i(posmod(at.x, S), posmod(at.y, S))] = true
		redraw[key] = true
	for key: Vector2i in redraw:
		if _chunks.has(key):
			_chunks[key][1].queue_free()
			_chunks[key][1] = _standing(key)
	_stand += 1


## [x, y] or [x, y, 1] of every noticed plant that still stands, to be saved.
func found_places() -> Array:
	var out := []
	for d in range(2):
		for c: Vector2i in found[d]:
			for spot: Vector2i in found[d][c]:
				if spot not in gone[d].get(c, []):
					out.append([c.x * S + spot.x, c.y * S + spot.y] + ([d] if d else []))
	return out


## The ground of a chunk of the map, on whatever lap around the planet the party is.
func ground_of(c: Vector2i) -> Ground:
	return ground(nearest(c))


func nearest(c: Vector2i) -> Vector2i:
	var around := world.w * 16
	return Vector2i(c.x + roundi((shown.x / S - c.x) / around) * around, c.y)


func has_ground(c: Vector2i) -> bool:
	return _grounds.has(c)


func show_life(life: Life) -> void:
	_beasts.life = life


func _begin(c: Vector2i) -> Ground:
	if not _making.has(c):
		var on_map := Vector2i(posmod(c.x, world.w * 16), c.y)
		_making[c] = Below.new(world, on_map.x, on_map.y) if depth else Ground.new(world, on_map.x, on_map.y)
		if depth:
			_making[c].dug = dug.get(on_map, {}).duplicate()
	return _making[c]


## [ground, index] of a column, or an empty list outside the world.
func column(at: Vector2i) -> Array:
	var g := ground(chunk_of(at))
	return [] if g == null else [g, posmod(at.y, S) * S + posmod(at.x, S)]


func change_zoom(step: int) -> void:
	zoom = ZOOMS[clampi(ZOOMS.find(zoom) + step, 0, ZOOMS.size() - 1)]


## A place in columns, counted from the middle of the view, on the sheet.
static func lay(v: Vector2) -> Vector2:
	return Vector2((v.x - v.y) * LAY.x, (v.x + v.y) * LAY.y)


static func unlay(v: Vector2) -> Vector2:
	return Vector2(v.x / LAY.x + v.y / LAY.y, v.y / LAY.y - v.x / LAY.x) / 2


func _put(v: Vector2) -> Vector2:
	return lay(v) if slant else v


## The level a structure stands on: the highest ground under its place, so that a town lies on one terrace and no hill rises among
## or right before its houses; fields, ponds and what stands alone have their own. From the lie of the land, without working out any ground.
func _foot(st: Layout.Structure) -> int:
	if not _feet.has(st):
		var on := st.box
		if st.kind not in [Layout.FIELD, Layout.POND]:
			for o: Layout.Structure in world.layout.of(st.site):
				if o.kind == Layout.YARD and o.level == 0:
					on = o.box
					break
		if not _feet.has(on):
			if _lie == null:
				_lie = Relief.new(world)
			var top := 0
			var n := 1 if st.kind in [Layout.FIELD, Layout.POND] else 5
			for j in range(n):
				for i in range(n):
					var at := on.get_center() if n == 1 else on.position + Vector2i((on.size.x - 1) * i / (n - 1), (on.size.y - 1) * j / (n - 1))
					top = maxi(top, _lie.height(at.x, at.y, _lie.corners(at.x, at.y)))
			_feet[on] = top
		_feet[st] = _feet[on]
	return _feet[st]


## The levels of a chunk as they are shown, or nothing while its ground is not worked out.
func _tops_of(key: Vector2i) -> PackedInt32Array:
	if _tops.has(key):
		return _tops[key]
	if not _grounds.has(key):
		return PackedInt32Array()
	var out: PackedInt32Array = _grounds[key].level.duplicate()
	var origin := Vector2i(posmod(key.x, world.w * 16), key.y) * S
	var built: Array = world.layout.in_chunk(key, 0)
	for turn: Array in [[Layout.FIELD, Layout.POND], [Layout.YARD], [Layout.BUILDING, Layout.WALL, Layout.GATE, Layout.ENTRANCE]]:
		for st: Layout.Structure in built:
			if st.kind not in turn or st.level != 0:
				continue
			var from := Vector2i(posmod(st.box.position.x - origin.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2, st.box.position.y - origin.y)
			var foot := _foot(st)
			for y in range(maxi(from.y, 0), mini(from.y + st.box.size.y, S)):
				for x in range(maxi(from.x, 0), mini(from.x + st.box.size.x, S)):
					out[y * S + x] = foot
	_tops[key] = out
	return out


## How far up the sheet a column of the land is drawn, in the slanted view: the land lies in terraces.
func rise(at: Vector2i) -> float:
	if not slant or depth > 0:
		return 0.0
	var key := chunk_of(at)
	var tops := _tops_of(key)
	var i := posmod(at.y, S) * S + posmod(at.x, S)
	if tops.is_empty():
		return _base if is_finite(_base) else 0.0
	return _deck(at) if _grounds.has(key) and _grounds[key].over[i] else tops[i] * STEP


## How far up the sheet the deck of the bridge on a column is drawn.
func _deck(at: Vector2i) -> float:
	var b := world.bridges.at(at.x, at.y)
	var x := posmod(at.x, world.voxels())
	return SlantTown.deck(b, (x if b.along == 0 else at.y) - b.box.position[b.along] + 0.5)


## Where a column is on the screen, in pixels from its middle.
func on_screen(column: Vector2) -> Vector2:
	return (_put(column - shown) - Vector2(0, rise(Vector2i(column.round())) - _level())) * zoom


func _level() -> float:
	return _base if is_finite(_base) else 0.0


## The step on the ground that goes the way of an arrow key or a finger on the screen.
func way_of(d: Vector2) -> Vector2i:
	if d == Vector2.ZERO:
		return Vector2i.ZERO
	var a := roundi((unlay(d) if slant else d).angle() / (PI / 4))
	return Vector2i(roundi(cos(a * PI / 4)), roundi(sin(a * PI / 4)))


func column_at(screen: Vector2) -> Vector2i:
	if slant:
		var on := (screen - position) / zoom
		var best: Layout.Structure = null                    # a tap on a house means the house, not the ground behind it
		for st: Layout.Structure in _built:
			if st.kind == Layout.BUILDING and Layout.solid(st) and SlantTown.stands(st) and (best == null or _built[st].z_index > _built[best].z_index):
				var bodies: Array[PackedVector2Array] = _built[st].get_meta("bodies")
				if bodies.any(func(b: PackedVector2Array) -> bool: return Geometry2D.is_point_in_polygon(on - _built[st].position, b)):
					best = st
		if best:
			var c := Vector2i(best.box.get_center())
			return Vector2i(c.x + roundi((shown.x - c.x) / world.voxels()) * world.voxels(), c.y)
		for k in range(16, -17, -1):                         # the nearest ground whose terrace lies under the finger
			var up := _level() + k * STEP * 0.5
			var c := Vector2i((unlay(on + Vector2(0, up)) + shown + Vector2(0.5, 0.5)).floor())
			if rise(c) >= up - 0.01:
				return c
		return Vector2i((unlay(on + Vector2(0, _level())) + shown + Vector2(0.5, 0.5)).floor())
	return Vector2i(((screen - _middle()) / zoom + shown + Vector2(0.5, 0.5)).floor())


func _middle() -> Vector2:
	return get_viewport_rect().size / 2


## Whether the land around the party is painted.
func ready_here() -> bool:
	return _chunks.has(chunk_of(party)) and _to_build.is_empty()


## On the way from one column to the next: even, and there just before the next step.
static func glide(from: Vector2, to: Vector2, delta: float) -> Vector2:
	var gap := (to - from).abs()
	var by := delta / step_time * 1.1 * maxf(1.0, maxf(gap.x, gap.y))
	return Vector2(move_toward(from.x, to.x, by), move_toward(from.y, to.y, by))


func _process(delta: float) -> void:
	if world == null or not is_visible_in_tree():
		return
	var gap := Vector2(party) - shown
	shown = Vector2(party) if gap.length() > 3 else glide(shown, party, delta)
	var lies := rise(Vector2i(shown.round()))
	_base = lies if not is_finite(_base) or absf(lies - _base) > 4 else move_toward(_base, lies, delta * maxf(1.5, absf(lies - _base) * 6))
	position = _middle() + Vector2(0, _base * zoom)       # the party stays in the middle, on whatever level it stands
	scale = Vector2(zoom, zoom)
	for part: Node2D in [_walker, _figure, _fog, _dark]:
		part.position = Vector2(0, -_base)
	Sheet.need(Studio.pixels(self, TREE))
	var half := _middle() / zoom + Vector2(3, 3)
	var sheet := half
	if slant:                                                # the screen is a diamond on the ground
		half = Vector2.ONE * (half.x / LAY.x + (half.y + 2) / LAY.y) / 2
	var from := chunk_of(Vector2i((shown - half).floor()))
	var to := chunk_of(Vector2i((shown + half).ceil()))
	var wanted: Array[Vector2i] = []
	for y in range(maxi(from.y, 0), mini(to.y, world.h * 16 - 1) + 1):
		for x in range(from.x, to.x + 1):
			var off := lay(Vector2(x + 0.5, y + 0.5) * S - shown).abs() if slant else Vector2.ZERO
			if off.x < sheet.x + S * LAY.x and off.y < sheet.y + 3 + S * LAY.y:
				wanted.append(Vector2i(x, y))
	_work(wanted)
	var dropped := false
	for key: Vector2i in _chunks.keys():
		if key.x < from.x - 1 or key.x > to.x + 1 or key.y < from.y - 1 or key.y > to.y + 1:
			_drop(key)
			dropped = true
			continue
		var at := Vector2(key * S) - shown - Vector2(0.5, 0.5)
		_chunks[key][0].position = at
		_chunks[key][1].position = _put(at)
		if slant:
			_chunks[key][1].z_index = 400 + clampi(key.x + key.y - from.x - from.y, -300, 300)
			_chunks[key][0].z_index = -3000 + clampi(key.x + key.y - from.x - from.y, -300, 300)      # a hill in front covers the land behind it
	if dropped:
		_survey()
	for st: Layout.Structure in _built:                      # the copy of it that is nearest on the round planet
		var at := Vector2(st.box.position)
		at.x += roundf((shown.x - at.x) / world.voxels()) * world.voxels()
		_built[st].position = at - shown - Vector2(0.5, 0.5)
		var foot := _foot(st) * STEP if slant and depth == 0 else 0.0
		if slant and SlantTown.stands(st):
			_built[st].position = lay(_built[st].position) - Vector2(0, foot)
			_built[st].z_index = 2000 + 2 * clampi(roundi(at.x + at.y + st.box.size.x + st.box.size.y - shown.x - shown.y), -400, 400)
		else:
			_built[st].position -= Vector2.ONE * foot / (2 * LAY.y)
	for b: Bridges.Bridge in _spans:
		var at := Vector2(b.box.position)
		at.x += roundf((shown.x - at.x) / world.voxels()) * world.voxels()
		_spans[b].position = _put(at - shown - Vector2(0.5, 0.5))
	_show_marks()
	if slant:
		_stand_between(delta)
		_walker.queue_redraw()
	_figure.queue_redraw()
	_beasts.sight = clear if atlas and depth == 0 else INF
	_beasts.show_near(shown, half, delta)
	small.show_near(self, _beasts.sight, delta)
	_lay_fog(from, to)
	var outside := depth == 0 and night > 0.01
	_dark.visible = (sight > 0 and depth > 0) or outside
	_eyes.visible = _dark.visible
	_lit_to = lerpf(_lit_to, glow if outside else sight, minf(1, delta * 4)) if _dark.visible else 40.0
	if _dark.visible:
		_dark.material.set_shader_parameter("reach", _lit_to)
		_dark.material.set_shader_parameter("night", Vector4(0.05, 0.06, 0.15, night) if outside else Vector4(0.075, 0.075, 0.105, 0.96))
		_dark.queue_redraw()
		_eyes.queue_redraw()


func _work(wanted: Array[Vector2i]) -> void:
	var until := Time.get_ticks_usec() + (BUDGET * 12 if hurry else BUDGET)
	if _to_build:
		while _to_build and Time.get_ticks_usec() < until:
			var from := Time.get_ticks_usec()
			_build(_to_build.pop_front())
			slowest = maxf(slowest, (Time.get_ticks_usec() - from) / 1000.0)
		return
	var centre := shown / S - Vector2(0.5, 0.5)
	wanted.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return centre.distance_squared_to(a) < centre.distance_squared_to(b))
	for key in wanted:
		if _chunks.has(key):
			continue
		for c: Vector2i in [key, key + Vector2i.UP, key + Vector2i.LEFT]:          # steps to the north and west need their neighbours
			if _grounds.has(c) or c.y < 0:
				continue
			var rest := until - Time.get_ticks_usec()
			if rest <= 0:
				return
			if _begin(c).work(rest):
				_finished(c)
			else:
				return
		_paint(key)
		_survey()
		return                                              # one a frame
	for c in ahead:
		if not _grounds.has(c):
			if _begin(c).work(maxi(500, until - Time.get_ticks_usec())):
				_finished(c)
			return
	if _grounds.size() > 160:
		for c: Vector2i in _grounds.keys():
			if centre.distance_to(c) > 9:
				_grounds.erase(c)
				_tops.erase(c)


func _drop(key: Vector2i) -> void:
	_washes.erase(key)
	for part: Node2D in _chunks[key]:
		part.queue_free()
	_chunks.erase(key)


## Finds out what stands on the painted chunks: what is new gets into the queue, what is far away goes.
func _survey() -> void:
	var near := {}
	for key: Vector2i in _chunks:
		for st: Layout.Structure in world.layout.in_chunk(key, depth):
			near[st] = true
	for st: Layout.Structure in _built.keys():
		if not near.has(st):
			_built[st].queue_free()
			_built.erase(st)
	var spans := {}
	if world.bridges and depth == 0:
		for key: Vector2i in _chunks:
			var on_map := Vector2i(posmod(key.x, world.w * 16), key.y)
			var b := world.bridges.near_chunk(on_map)
			if b and b.box.grow(2).intersects(Rect2i(on_map * S, Vector2i(S, S))):
				spans[b] = true
	for b: Bridges.Bridge in _spans.keys():
		if not spans.has(b):
			_spans[b].queue_free()
			_spans.erase(b)
	for b: Bridges.Bridge in spans:
		if not _spans.has(b):
			_spans[b] = SlantTown.bridge(b, _brush, slant)
			_spans[b].z_index = 8                                # over streets and fields, below all that stands
			_town.add_child(_spans[b])
	_to_build.assign(near.keys().filter(func(st: Layout.Structure) -> bool: return not _built.has(st)))
	_stand += 1


## In the slanted view: the houses and walls that stand before a column and cover what stands there, as
## [depth just behind the first of them or that of the open land, [[node, depth of its piece]], whether a house hides the column wholly].
## ``large``: what stands there is as large as an array stone, not a creature.
func _behind(col: Vector2, large: bool = false) -> Array:
	if not slant:
		return [0, [], false]
	var key := Vector3i(roundi(col.x * 2), roundi(col.y * 2), int(large))
	var known: Array = _behinds.get(key, [])
	if known.is_empty() or known[0] != _stand:
		if _behinds.size() > 600:
			_behinds.clear()
		var body := Rect2(-0.6, -1.5, 1.2, 1.7) if not large else Rect2(-1.6, -3.2, 3.2, 4.2)
		var spots := [Vector2(0, -0.1), Vector2(0, -0.8), Vector2(0, -1.4)]
		if large:
			spots += [Vector2(-1.2, 0.1), Vector2(1.2, 0.1), Vector2(0, 0.8), Vector2(0, -2.6)]
		var hits := []
		var whole := false
		for st: Layout.Structure in _built:
			if not SlantTown.stands(st):
				continue
			var node: Node2D = _built[st]
			var corner := Vector2(st.box.position)
			corner.x += roundf((col.x - corner.x) / world.voxels()) * world.voxels()
			var here := col - corner + Vector2(0.5, 0.5)     # in columns from the corner of the structure
			var off := lay(-here) - Vector2(0, (_foot(st) * STEP if depth == 0 else 0.0) - rise(Vector2i(col.round())))      # the corner seen from the column
			var hit := false
			for piece: Array in node.get_meta("pieces"):
				var box: Rect2 = piece[1]
				var covers: Rect2 = piece[2]
				covers.position += off
				if here.x < box.end.x and here.y < box.end.y and covers.intersects(body):
					hits.append([node, piece[0].z_index - 1])
					hit = true
			if hit and node.get_meta("hides"):               # only a house whose body is before it, not one it stands beside
				var bodies: Array[PackedVector2Array] = node.get_meta("bodies")
				if spots.any(func(p: Vector2) -> bool: return bodies.any(func(o: PackedVector2Array) -> bool: return Geometry2D.is_point_in_polygon(p - off, o))):
					hits[-1].append(true)
					whole = true
		known = [_stand, hits, whole]
		_behinds[key] = known
	var z := 3990
	for h: Array in known[1]:
		z = mini(z, h[0].z_index + h[1])
	return [z, known[1], known[2]]


## In the slanted view: puts the party behind the houses and walls that stand before it, and lets a house that hides it,
## a stair or an array stone grow thin.
func _stand_between(delta: float) -> void:
	var found := _behind(shown)
	var hiding := _thin.duplicate()
	for h: Array in found[1]:
		if h.size() > 2:
			hiding[h[0]] = true
	for st: Layout.Structure in _built:
		if SlantTown.stands(st):
			var node: Node2D = _built[st]
			node.modulate.a = move_toward(node.modulate.a, 0.3 if hiding.has(node) else 1.0, delta * 3.5)
	_walker.z_index = found[0]


## The plants that stand before a column near enough to cover what stands on it, those furthest away first: [plant, column].
func _front(col: Vector2) -> Array:
	var key := Vector2i((col * 2).round())
	var known: Array = _fronts.get(key, [])
	if known.is_empty() or known[0] != _stand:
		if _fronts.size() > 600:
			_fronts.clear()
		var out := []
		var from := Vector2i(col.round())
		for step in range(49 if slant else 15):
			var d := Vector2i(step / 7 - 2, step % 7 - 2) if slant else Vector2i(step % 5 - 2, step / 5)
			var at := from + d
			if (at.x + at.y <= col.x + col.y) if slant else (at.y + 0.5 <= col.y):
				continue
			var foot := lay(Vector2(at) - col) - Vector2(0, rise(at) - rise(from)) if slant else Vector2(at) - col + Vector2(0, 0.5)
			var species: Variant = plant_at(at)
			if species == null:
				continue
			var size: float = TREE if species.tree else species.get("size", 1.5)
			if absf(foot.x) < size * 0.3 + 0.5 and foot.y - size * 0.8 < 0.2:
				out.append([species, at])
		out.sort_custom(func(a: Array, b: Array) -> bool: return a[1].y + (a[1].x if slant else 0) < b[1].y + (b[1].x if slant else 0))
		known = [_stand, out]
		_fronts[key] = known
	return known[1]


## Paints the plants once more that stand before a column, over what was drawn there. ``origin``: where the column is on ``pen``.
func _cover(pen: CanvasItem, col: Vector2, origin: Vector2) -> void:
	for f: Array in _front(col):
		var at: Vector2i = f[1]
		var size: float = TREE if f[0].tree else f[0].get("size", 1.5)
		var foot := origin + (lay(Vector2(at) - col) - Vector2(0, rise(at) - rise(Vector2i(col.round()))) if slant else Vector2(at) - col + Vector2(0, 0.5))
		Sheet.draw(pen, "plant/%s/%d" % [f[0].picture, (posmod(at.x, world.voxels()) * 7 + at.y * 13) % 4], Rect2(foot.x - size / 2, foot.y - size * 0.9, size, size))


## The plants that stand before a house or wall, near enough to reach over it: they are painted with it once more, on top.
func _before(st: Layout.Structure) -> Array:
	var out := []
	var reach := Rect2i(st.box.position - Vector2i.ONE, st.box.size + Vector2i(5, 5))
	for cy in range(floori(float(reach.position.y) / S), floori(float(reach.end.y - 1) / S) + 1):
		for cx in range(floori(float(reach.position.x) / S), floori(float(reach.end.x - 1) / S) + 1):
			var g: Ground = _grounds.get(nearest(Vector2i(posmod(cx, world.w * 16), cy)))
			if g == null:
				continue
			for spot: Vector2i in g.plants:
				var at := Vector2i(cx, cy) * S + spot
				if reach.has_point(at) and (at.x >= st.box.end.x or at.y >= st.box.end.y) and plant_at(at) != null:
					out.append([g.plants[spot], Vector2(at - st.box.position), at, rise(at) - _foot(st) * STEP if depth == 0 else 0.0])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[2].x + a[2].y < b[2].x + b[2].y or (a[2].x + a[2].y == b[2].x + b[2].y and a[2].x < b[2].x))
	return out


func _build(st: Layout.Structure) -> void:
	if slant and SlantTown.stands(st):
		var body := SlantTown.paint(st, _brush, _before(st))
		_town.add_child(body)
		_built[st] = body
		return
	var node := TownView.paint(st, _brush, world.layout.of(st.site) if st.kind == Layout.YARD and st.level == 0 else [])
	node.z_index = st.kind
	(_flat if slant else _town).add_child(node)
	_built[st] = node
	if slant and depth == 0:
		for key: Vector2i in _chunks:
			_hills_before(st, key)
	node.modulate.a = 0.0
	create_tween().tween_property(node, "modulate:a", 1.0, 0.35)


# --------------------------------------------------------- painting ----
static func steady(x: int, y: int) -> int:
	var v := (x * 73856093 ^ y * 19349663) & 0xFFFFFFFF
	v = ((v ^ v >> 13) * 1274126177) & 0xFFFFFFFF
	return (v ^ v >> 16) % 10000


## What lies on the ground of a chunk in patches: pairs of a cover and its share, the largest first.
func _laid(key: Vector2i) -> Array:
	if depth:
		return []
	var tile := (key.y / 16) * world.w + posmod(key.x, world.w * 16) / 16
	var biome: int = world.f.biome[tile]
	var cold: float = world.f.temperature[tile]
	if biome == Biomes.GLACIER:
		return [["snow", 0.96]]
	if cold < 0 and biome not in [Biomes.LAKE, Biomes.OCEAN_ARCTIC, Biomes.OCEAN_TEMPERATE]:
		return [["snow", Grid.dec(minf(0.85, 0.15 - cold * 0.05), 1)]]
	if biome in [Biomes.MARSH, Biomes.SWAMP, Biomes.MANGROVE]:
		return [["mire", 1.0], ["pool", 0.15]]
	return [["stones", 0.4]] if biome == Biomes.DESERT_ROCK else []


func _paint(key: Vector2i, at_once: bool = false) -> void:
	var g: Ground = _grounds[key]
	var north: Ground = _grounds.get(key + Vector2i.UP)
	var west: Ground = _grounds.get(key + Vector2i.LEFT)
	var t: Dictionary = Tables.of("materials")
	var laid := _laid(key)
	var wx := posmod(key.x, world.w * 16) * S
	var wy := key.y * S
	var tints := Image.create(S, S, false, Image.FORMAT_RGB8)
	var ink := InkMesh.new(key.x * 7919 + key.y)
	var marks := InkMesh.new()
	var looks := {}
	var looks_of_rock := func(rock_: String) -> Color:
		if not looks.has(rock_ + "#"):
			looks[rock_ + "#"] = _rock_look(rock_ + "#")
		return looks[rock_ + "#"][0]
	var corner := func(x: int, y: int) -> Vector2:                   # lines that meet in a corner are moved the same way
		return Vector2(x + (steady(wx + x, wy + y) / 10000.0 - 0.5) * 0.6, y + (steady(wx + x + 977, wy + y) / 10000.0 - 0.5) * 0.6)
	var faces := EyeView.Parts.new()                         # of the rock below the ground, where it stands behind the party
	var rims := InkMesh.new(key.x * 7919 + key.y + 5)
	var stepped := slant and depth == 0                      # the land lies in terraces: every level is drawn a little further up the sheet
	var tops := _tops_of(key) if stepped else PackedInt32Array()
	var tops_north := _tops_of(key + Vector2i.UP) if stepped else PackedInt32Array()
	var tops_west := _tops_of(key + Vector2i.LEFT) if stepped else PackedInt32Array()
	for y in range(S):
		for x in range(S):
			var i := y * S + x
			var drift := _drifts.get_pixel(x, y).r
			var name := g.top[i]
			var solid := depth > 0 and g.solid[i] == 1
			if g.ice[i]:
				name = "ice"
			elif g.wet[i]:
				var deep := g.level[i] - g.surface[i] + (2.4 if g.level[i] == World.Z_SEA else 0.8) * (drift - 0.5)
				name = ("ford" if g.water[i] == Ground.RIVER else "shoal") if g.shallow[i] else "deep" if deep > 5.5 else "mid" if deep > 3 else "water"
			else:
				for l: Array in laid:
					if drift < l[1]:
						name = l[0]
			if g.trail[i] and not g.wet[i] and not g.ice[i]:
				name = "path"
			if solid:
				name += "#"
			if not looks.has(name) and name == "path":
				looks[name] = [Color8(224, 204, 172), ["stone", 9]]      # trodden earth
			elif not looks.has(name) and (solid or name == "paved"):
				looks[name] = _rock_look(name)
			elif not looks.has(name):
				var d: Dictionary = t.covers[name] if t.covers.has(name) else t.grounds[name]
				looks[name] = [Color8(int(d.tint[0]), int(d.tint[1]), int(d.tint[2])), ["mire", 9] if name == "mire" else ["stone", 45] if name == "ford" else t.marks.get(d.style, ["", 0])]
			tints.set_pixel(x, y, looks[name][0])
			var mark: Array = looks[name][1]
			var v := steady(wx + x, wy + y)
			var up := Vector2.ONE * tops[i] * SINK if stepped else Vector2.ZERO
			if v / 100 < mark[1] and not (stepped and _hidden(tops, Vector2(x + 0.5, y + 0.5), tops[i])):
				marks.picture("mark/%s/%d" % [mark[0], v % 6], Rect2(x - 0.25 - up.x, y - 0.25 - up.y, 1.5, 1.5))
			# --- lines towards the column to the north and to the west ---
			for way in range(2):
				var other := g
				var j := i - S if way == 0 else i - 1
				if way == 0 and y == 0:
					other = north
					j = i + S * (S - 1)
				elif way == 1 and x == 0:
					other = west
					j = i + S - 1
				if other == null:
					continue
				var a: Vector2 = corner.call(x, y)
				var b: Vector2 = corner.call(x + 1, y) if way == 0 else corner.call(x, y + 1)
				var water: bool = g.wet[i] or other.wet[j]
				var fall := g.surface[i] - other.surface[j]
				if stepped:
					var beyond := tops_north if other == north else tops_west if other == west else tops
					if beyond.is_empty():
						continue
					fall = tops[i] - beyond[j]
					if fall == 0 and not water:
						continue
					var middle := Vector2(x + 0.5, y) if way == 0 else Vector2(x, y + 0.5)
					if fall < 0 and not water and not _hidden(tops, middle + Vector2(0.01, 0.01), tops[i]):                  # the foot of the face that looks at us
						ink.stroke([a - up, b - up], 0.09, 0.07, 0.3, InkMesh.SUMI, 0.5)
					if _hidden(tops, middle + Vector2(0.01, 0.01), maxi(tops[i], beyond[j])):
						continue
					var edge := Vector2.ONE * maxi(tops[i], beyond[j]) * SINK
					a -= edge
					b -= edge
				if water:
					if g.wet[i] != other.wet[j]:
						ink.stroke([a, b], 0.20, 0.17, 0.1, InkMesh.SUMI, 0.88)
					continue
				if fall == 0 or g.ice[i]:
					continue
				if slant and depth > 0 and other.solid[j] == 1 and g.solid[i] == 0:
					_stand_rock(faces, rims, key * S + Vector2i(x, y), Vector2(x, y), way, a, b, corner, looks_of_rock.call(other.top[j]))
					continue
				if stepped and fall < 0:
					a += Vector2.ONE * -fall * SINK              # its shadow falls on the lower ground
					b += Vector2.ONE * -fall * SINK
					var dark := Color8(90, 92, 110, 33)
					var gone := Color(dark, 0)
					var down := Vector2(0, 0.8) if way == 0 else Vector2(0.8, 0)
					ink.shaded([a, b, b + down, a + down], [dark, dark, gone, gone])
					a -= Vector2.ONE * -fall * SINK
					b -= Vector2.ONE * -fall * SINK
					var steep_ := mini(3, absi(fall))
					var wide_ := 0.11 * (0.8 + 0.5 * steep_)
					ink.stroke([a, b], wide_, wide_ * 0.75, 0.1 if steep_ > 1 else 0.3, InkMesh.SUMI, 0.84 if steep_ > 1 else 0.6)
					continue
				if fall < 0:                                    # a wash in the shadow of the step
					var down := Vector2(0, 0.8) if way == 0 else Vector2(0.8, 0)
					var dark := Color8(90, 92, 110, 33)
					var gone := Color(dark, 0)
					ink.shaded([a, b, b + down, a + down], [dark, dark, gone, gone])
				var steep := mini(3, absi(fall))
				var wide := 0.11 * (0.8 + 0.5 * steep)
				ink.stroke([a, b], wide, wide * 0.75, 0.1 if steep > 1 else 0.3, InkMesh.SUMI, 0.84 if steep > 1 else 0.6)

	var low := Node2D.new()
	var wash := MeshInstance2D.new()
	if stepped:
		wash.mesh = _terraces(tops, tops_north, tops_west)
	else:
		var quad := QuadMesh.new()
		quad.size = Vector2(S, S)
		wash.mesh = quad
		wash.position = Vector2(S, S) / 2
		wash.scale = Vector2(1, -1)                          # a quad has its first row at the bottom
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://view/ground.gdshader")
	paint.set_shader_parameter("tints", ImageTexture.create_from_image(tints))
	paint.set_shader_parameter("grain", Pictures.GRAIN)
	paint.set_shader_parameter("origin", Vector2(wx % 64, wy % 64))
	wash.material = paint
	_washes[key] = paint
	low.add_child(wash)
	low.add_child(_drawn(ink, false))
	low.add_child(_drawn(marks, true))
	if faces.points:
		var rock := MeshInstance2D.new()
		rock.mesh = faces.mesh()
		rock.texture = preload("res://art/rock/rock.jpg")
		rock.texture_repeat = CanvasItem.TEXTURE_REPEAT_ENABLED
		rock.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		low.add_child(rock)
		low.add_child(_drawn(rims, false))
	_low.add_child(low)

	var high := _standing(key)
	_chunks[key] = [low, high]
	if stepped:
		for st: Layout.Structure in _built:
			if not SlantTown.stands(st):
				_hills_before(st, key)
	if at_once:
		return
	low.modulate.a = 0.0
	high.modulate.a = 0.0
	var tween := create_tween().set_parallel()
	tween.tween_property(low, "modulate:a", 1.0, 0.35)
	tween.tween_property(high, "modulate:a", 1.0, 0.5)


## The face of rock that looks at us from behind an open column: ``way`` 0 to its north, 1 to its west, from ``a`` to ``b``. It stands up over the
## rock behind it, so it never hides a place where somebody can be; where the rock is thin, it is low.
func _stand_rock(faces: EyeView.Parts, rims: InkMesh, at: Vector2i, here: Vector2, way: int, a: Vector2, b: Vector2, corner: Callable, stone: Color) -> void:
	var back := Vector2i.UP if way == 0 else Vector2i.LEFT
	var on := Vector2i.RIGHT if way == 0 else Vector2i.DOWN
	var post := not EyeView.FACES.any(func(d: Vector2i) -> bool: return is_solid(at + back + d))      # a pillar left standing in a hall
	var high := func(c: Vector2i) -> float:                  # over a corner of the columns: as high as the rock behind it allows
		if post:
			return 1.5
		var deep := 0
		while deep < 3 and is_solid(c - Vector2i.ONE * (deep + 1)) and (deep == 0 or is_solid(c - Vector2i.ONE * deep + Vector2i.UP) or is_solid(c - Vector2i.ONE * deep + Vector2i.LEFT)):
			deep += 1
		var stairs := 0.0                                    # where a wall runs in steps, its rim runs smoother than its foot
		if deep > 1:
			stairs = 0.2 - 0.2 * int(is_solid(c + Vector2i.UP)) - 0.2 * int(is_solid(c + Vector2i.LEFT))
		return (maxf(deep * 0.72, 0.30) + stairs) * (0.90 + 0.20 * steady(posmod(c.x, world.w * 16 * S) + 31, c.y) / 10000.0)
	var up_a: Vector2 = Vector2.ONE * high.call(at)
	var up_b: Vector2 = Vector2.ONE * high.call(at + on)
	if not post and not is_solid(at + back + on):            # the rock ends here: its edge leans back
		up_b *= 0.8
	var pale: Color = stone.lerp(Color.WHITE, 0.42)
	var foot := (pale * 0.62) if way == 0 else (pale * 0.50)
	var top := (pale * 1.18) if way == 0 else (pale * 0.98)
	foot.a = 1
	top.a = 1
	var u := (at.x if way == 0 else -at.y) / 4.0
	var v := 1.0 if way == 0 else -1.0
	var n := faces.points.size()
	for p: Array in [[a, foot, Vector2(u, 0)], [b, foot, Vector2(u + v / 4.0, 0)], [b - up_b, top, Vector2(u + v / 4.0, -up_b.x / 4.0)], [a - up_a, top, Vector2(u, -up_a.x / 4.0)]]:
		faces.points.append(Vector3(p[0].x, p[0].y, 0))
		faces.colours.append(p[1])
		faces.uvs.append(p[2])
		faces.places.append(Vector2.ZERO)
	faces.indices.append_array(PackedInt32Array([n, n + 1, n + 2, n, n + 2, n + 3]))
	if post and way == 0:                                    # one sees the top of it
		var far_a: Vector2 = corner.call(int(here.x), int(here.y) - 1) - up_a
		var far_b: Vector2 = corner.call(int(here.x) + 1, int(here.y) - 1) - up_b
		var lid := faces.points.size()
		for p: Array in [[a - up_a, Vector2(u, 0)], [b - up_b, Vector2(u + 0.25, 0)], [far_b, Vector2(u + 0.25, 0.25)], [far_a, Vector2(u, 0.25)]]:
			faces.points.append(Vector3(p[0].x, p[0].y, 0))
			faces.colours.append(Color(pale * 1.5, 1.0))
			faces.uvs.append(p[1])
			faces.places.append(Vector2.ZERO)
		faces.indices.append_array(PackedInt32Array([lid, lid + 1, lid + 2, lid, lid + 2, lid + 3]))
		rims.stroke([a - up_a, far_a, far_b, b - up_b], 0.13, 0.10, 0.1, InkMesh.SUMI, 0.8)
	rims.stroke([a - up_a, b - up_b], 0.17, 0.12, 0.1, InkMesh.SUMI, 0.86)
	rims.stroke([a, b], 0.13, 0.08, 0.3, InkMesh.SUMI, 0.62)
	var side := at + (Vector2i.LEFT if way == 0 else Vector2i.UP)
	if not is_solid(side + back):
		rims.stroke([a, a - up_a], 0.13, 0.09, 0.1, InkMesh.SUMI, 0.8)
	if not is_solid(at + on + back):
		rims.stroke([b, b - up_b], 0.13, 0.09, 0.1, InkMesh.SUMI, 0.8)
	var dark := Color8(60, 60, 80, 70)                       # and its shadow lies before it
	var gone := Color(dark, 0)
	var down := Vector2(0, 0.7) if way == 0 else Vector2(0.7, 0)
	rims.shaded([a, b, b + down, a + down], [dark, dark, gone, gone])


## The ground of a chunk as terraces: a square for every column, moved up the sheet by its level, and before it the faces of higher
## ground in the north and west, which look at us. From the far corner to the near one, so that a hill covers what lies behind it.
func _terraces(tops: PackedInt32Array, north: PackedInt32Array, west: PackedInt32Array, wanted: Callable = Callable()) -> ArrayMesh:
	var points := PackedVector2Array()
	var uvs := PackedVector2Array()
	var shades := PackedColorArray()
	var indices := PackedInt32Array()
	var quad := func(corners: Array, uv: Array, shade: Color) -> void:
		var first := points.size()
		points.append_array(corners)
		uvs.append_array(uv)
		shades.append_array([shade, shade, shade, shade])
		indices.append_array([first, first + 1, first + 2, first, first + 2, first + 3])
	for d in range(2 * S - 1):
		for x in range(maxi(0, d - S + 1), mini(S - 1, d) + 1):
			var y := d - x
			var h := tops[y * S + x]
			if wanted.is_valid() and not wanted.call(x, y, h):
				continue
			var up := Vector2.ONE * h * SINK
			var mid := Vector2(x + 0.5, y + 0.5) / S
			var behind := tops[(y - 1) * S + x] if y > 0 else north[(S - 1) * S + x] if not north.is_empty() else h
			if behind > h:                                    # the south face of the column in the north
				var top := Vector2.ONE * behind * SINK
				var uv := Vector2(mid.x, maxf(mid.y - 1.0 / S, 0.5 / S))
				quad.call([Vector2(x, y) - top, Vector2(x + 1, y) - top, Vector2(x + 1, y) - up, Vector2(x, y) - up], [uv, uv, uv, uv], Color(0.74, 0.73, 0.76) if behind - h <= Cliffs.WALK else Color(0.80, 0.4, 0.80))      # little green: rock, see ``ground.gdshader``
			behind = tops[y * S + x - 1] if x > 0 else west[y * S + S - 1] if not west.is_empty() else h
			if behind > h:                                    # the east face of the column in the west
				var top := Vector2.ONE * behind * SINK
				var uv := Vector2(maxf(mid.x - 1.0 / S, 0.5 / S), mid.y)
				quad.call([Vector2(x, y) - top, Vector2(x, y + 1) - top, Vector2(x, y + 1) - up, Vector2(x, y) - up], [uv, uv, uv, uv], Color(0.6, 0.59, 0.64) if behind - h <= Cliffs.WALK else Color(0.68, 0.34, 0.68))
			quad.call([Vector2(x, y) - up, Vector2(x + 1, y) - up, Vector2(x + 1, y + 1) - up, Vector2(x, y + 1) - up],
				[Vector2(x, y) / S, Vector2(x + 1, y) / S, Vector2(x + 1, y + 1) / S, Vector2(x, y + 1) / S], Color.WHITE)
	if points.is_empty():
		return null
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_TEX_UV] = uvs
	parts[Mesh.ARRAY_COLOR] = shades
	parts[Mesh.ARRAY_INDEX] = indices
	var out := ArrayMesh.new()
	out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	return out


static func _columns_ahead() -> Array[Vector2i]:
	var out := AHEAD.duplicate()
	for k in range(5, TALL):
		out.append_array([Vector2i(k, k - 1), Vector2i(k - 1, k), Vector2i(k, k)])
	return out


## Whether higher ground of the same chunk lies before a place on a level: lines there would show through the hill.
static func _hidden(tops: PackedInt32Array, at: Vector2, level: int) -> bool:
	for up in range(1, TALL + 1):
		var c := Vector2i(at + Vector2.ONE * up * SINK)
		if c.x >= S or c.y >= S:
			return false
		if tops[c.y * S + c.x] - level >= up:
			return true
	return false


## The higher ground that lies before a column and covers what stands there: [[mesh, the wash of its chunk, the chunk]]. Mostly nothing;
## the meshes are made once for a column.
func hills_before(col: Vector2i) -> Array:
	if not slant or depth > 0:
		return []
	var known: Array = _hills.get(col, [])
	if not known.is_empty() and known[0] == _stand:
		return known[1]
	var own := _tops_of(chunk_of(col))
	if own.is_empty():
		return []
	var level := own[posmod(col.y, S) * S + posmod(col.x, S)]
	if _grounds[chunk_of(col)].over[posmod(col.y, S) * S + posmod(col.x, S)]:
		level = maxi(level, ceili(_deck(col) / STEP))         # on a bridge one stands above the banks
	var higher := false
	var keys := {}
	for step: Vector2i in _far_ahead + ([Vector2i(1, 0), Vector2i(0, 1)] as Array[Vector2i]):
		var tops := _tops_of(chunk_of(col + step))
		if not tops.is_empty() and tops[posmod(col.y + step.y, S) * S + posmod(col.x + step.x, S)] > level + maxi(0, mini(step.x, step.y) - 4):
			higher = true
			keys[chunk_of(col + step)] = true
	var out := []
	if higher:
		for key: Vector2i in keys:
			if not _washes.has(key):
				continue
			var from := col - key * S
			var mesh := _terraces(_tops_of(key), _tops_of(key + Vector2i.UP), _tops_of(key + Vector2i.LEFT), func(x: int, y: int, h: int) -> bool:
				var d := Vector2i(x, y) - from
				return h > level and d.x >= 0 and d.y >= 0 and d.x + d.y >= 1 and d.x <= TALL and d.y <= TALL and absi(d.x - d.y) <= 2 and h - level > mini(d.x, d.y) - 3)
			if mesh:
				out.append([mesh, _washes[key], key])
	if _hills.size() > 500:
		_hills.clear()
	_hills[col] = [_stand, out]
	return out


## Streets, fields and ponds lie on the ground of their level, and higher ground before them covers them: the columns of a chunk that
## rise before such a structure are painted once more, over it.
func _hills_before(st: Layout.Structure, key: Vector2i) -> void:
	var node: Node2D = _built[st]
	var name := "hills %d %d" % [key.x, key.y]
	if node.has_node(name):
		node.get_node(name).free()
	var tops := _tops_of(key)
	if tops.is_empty() or not _washes.has(key):
		return
	var foot := _foot(st)
	var corner := st.box.position
	corner.x += roundi((shown.x - corner.x) / world.voxels()) * world.voxels()      # the copy of it that is nearest
	var from := corner - key * S                              # of the structure, in columns of the chunk
	var to := from + st.box.size
	if from.x >= S or from.y >= S or to.x + 12 < 0 or to.y + 12 < 0:
		return
	var mesh := _terraces(tops, _tops_of(key + Vector2i.UP), _tops_of(key + Vector2i.LEFT), func(x: int, y: int, h: int) -> bool:
		var far := (h - foot) * SINK
		return h > foot and x >= from.x - 1 and y >= from.y - 1 and x - far < to.x and y - far < to.y)
	if mesh == null:
		return
	var hills := MeshInstance2D.new()
	hills.name = name
	hills.mesh = mesh
	hills.material = _washes[key]
	hills.position = Vector2(key * S - corner) + Vector2.ONE * foot * SINK
	node.add_child(hills)


## [colour, marks] of rock that bars the way, and of paved halls. Ore glows a little in the dark stone.
static func _rock_look(name: String) -> Array:
	if name == "paved":
		return [Color8(238, 231, 218), ["paving", 26]]
	var d: Dictionary = Tables.of("materials").grounds[name.trim_suffix("#")]
	var stone := Color8(96, 100, 120).lerp(Color8(int(d.tint[0]), int(d.tint[1]), int(d.tint[2])), 0.22)
	if d.rock or d.soil:
		return [stone, ["crack", 9]]
	return [{"ore": Color8(206, 138, 74), "gem": Color8(74, 176, 184), "arcane": Color8(172, 104, 206)}.get(d.style, Color8(156, 142, 98)), ["stone", 60]]


## The plants of a chunk.
func _standing(key: Vector2i) -> Node2D:
	var g: Ground = _grounds[key]
	var wx := posmod(key.x, world.w * 16) * S
	var wy := key.y * S
	var stand := InkMesh.new()
	var roofs := world.layout.in_chunk(key, depth).filter(func(st: Layout.Structure) -> bool: return st.kind in [Layout.BUILDING, Layout.WALL]).map(
		func(st: Layout.Structure) -> Rect2i: return st.box)
	var spots := g.plants.keys()
	var highest := -INF                                      # of the chunk and a little around it: lower plants may stand behind a hill
	if slant and depth == 0:
		for c: Vector2i in [key, key + Vector2i.RIGHT, key + Vector2i.DOWN, key + Vector2i.ONE]:
			for level: int in _tops_of(c):
				highest = maxf(highest, level * STEP)
	if slant:
		spots.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return a.x + a.y < b.x + b.y or (a.x + a.y == b.x + b.y and a.x < b.x))
	else:
		spots.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return a.y < b.y or (a.y == b.y and a.x < b.x))
	for spot: Vector2i in spots:
		if roofs.any(func(b: Rect2i) -> bool: return b.has_point(Vector2i(wx, wy) + spot)):
			continue                                        # none grows through the roof of a ruin
		if Herbs.hides(g.plants[spot]) and not found[depth].get(Vector2i(wx, wy) / S, {}).has(spot):
			continue                                        # nobody has noticed it yet
		if slant:
			var here := key * S + spot
			var lies := rise(here)
			var cut := 0.0                                  # how much of its foot the ground before it hides
			if lies < highest - STEP * 1.5:
				for step: Vector2i in _far_ahead if lies < highest - STEP * 4 else AHEAD:
					var there := _tops_of(chunk_of(here + step))
					if not there.is_empty():
						cut = maxf(cut, there[posmod(here.y + step.y, S) * S + posmod(here.x + step.x, S)] * STEP - lies - (step.x + step.y) * LAY.y)
			plant_on(stand, g.plants[spot], lay(Vector2(spot) + Vector2(0.5, 0.5)) - Vector2(0, lies), wx + spot.x, wy + spot.y, 1.0, cut)
		else:
			_plant(stand, g.plants[spot], spot, wx + spot.x, wy + spot.y, 1.0)
	var high := _drawn(stand, true)
	high.z_index = 10 + key.y                                # those in the south stand before those in the north
	_high.add_child(high)
	return high


func _drawn(ink: InkMesh, pictures: bool) -> MeshInstance2D:
	var node := MeshInstance2D.new()
	node.mesh = ink.mesh()
	if pictures:
		Sheet.hang(node)
	else:
		node.material = _brush
	return node


static func _plant(into: InkMesh, species: Dictionary, at: Vector2, gx: int, gy: int, alpha: float) -> void:
	plant_on(into, species, at + Vector2(0.5, 1), gx, gy, alpha)


## A plant with its foot at a place of the sheet.
static func plant_on(into: InkMesh, species: Dictionary, foot: Vector2, gx: int, gy: int, alpha: float, cut: float = 0.0) -> void:
	var size: float = TREE if species.tree else species.get("size", 1.5)
	if cut >= size * 0.9:
		return                                              # all of it stands behind higher ground
	if species.tree and alpha == 1.0 and cut <= 0.0:
		into.picture("shadow", Rect2(foot.x - 0.7, foot.y - 0.12 - 0.3, 1.4, 0.6))
	into.picture("plant/%s/%d" % [species.picture, (gx * 7 + gy * 13) % 4], Rect2(foot.x - size / 2, foot.y - size * 0.9, size, size), Color(1, 1, 1, alpha),
		1.0 if cut <= 0.0 else (size * 0.9 - cut) / size)


func _disc(at: Vector2, r: float, colour: Color) -> void:
	var rim := PackedVector2Array()
	for k in range(20):
		rim.append(at + Vector2.from_angle(TAU * k / 20) * r)
	_pen.draw_colored_polygon(rim, colour)


## Blank paper over the land that was never in sight. ``from``, ``to``: the chunks on the screen.
func _lay_fog(from: Vector2i, to: Vector2i) -> void:
	_fog.visible = atlas != null and depth == 0
	if not _fog.visible:
		return
	var chunks := Rect2i(from - Vector2i.ONE, to - from + Vector2i.ONE * 3)
	var paint: ShaderMaterial = _fog.material
	if _fogged != [atlas, atlas.version, chunks]:
		_fogged = [atlas, atlas.version, chunks]
		paint.set_shader_parameter("known", ImageTexture.create_from_image(atlas.picture(chunks)))
	var corner := Vector2(chunks.position * S) - shown - Vector2(0.5, 0.5)
	paint.set_shader_parameter("window", Vector4(corner.x, corner.y, chunks.size.x * S, chunks.size.y * S))
	paint.set_shader_parameter("place", Vector2(fposmod(shown.x, 32), fposmod(shown.y, 32)))
	paint.set_shader_parameter("sight", clear)
	_fog.queue_redraw()


## Has the party ever seen this column?
func knows(at: Vector2i) -> bool:
	return atlas == null or depth > 0 or atlas.knows(at)


## The party in its golden ring. Trees in front of it are drawn once more, thinly where they would hide it.
## The mouth of a cave: a hole between boulders; from below the light that falls through it.
func _draw_mouth(p: Vector2) -> void:
	if depth:
		for r: float in [1.9, 1.5, 1.1]:
			_pen.draw_circle(p, r, Color(1.0, 0.97, 0.82, 0.3), true, -1, true)
		return
	_disc(p + Vector2(0, 0.2), 1.9, Color(InkMesh.SUMI, 0.2))
	var rim := PackedVector2Array()
	for k in range(25):
		var a := TAU * k / 24
		rim.append(p + Vector2(cos(a) * 1.35, sin(a) * 0.95) * (1 + 0.08 * sin(a * 3 + p.x) + 0.06 * sin(a * 7)))
	_pen.draw_colored_polygon(rim.slice(0, 24), Color8(38, 36, 44))
	_pen.draw_polyline(rim, InkMesh.SUMI, 0.13, true)
	for k in range(9):                                       # boulders behind it and at its sides
		var a := PI * (0.94 + 1.12 * k / 8)
		var size := 0.34 + 0.2 * absf(sin(k * 2.4))
		var stone := PackedVector2Array()
		for j in range(9):
			var b := TAU * j / 8
			stone.append(p + Vector2(cos(a) * 1.5, sin(a) * 1.08) + Vector2(cos(b), sin(b) * 0.8) * size * (1 + 0.14 * sin(b * 3 + k)))
		_pen.draw_colored_polygon(stone.slice(0, 8), Color8(176, 172, 170).lerp(Color8(132, 130, 136), (k % 3) / 2.0))
		_pen.draw_polyline(stone, InkMesh.SUMI, 0.08, true)


func _draw_eyes() -> void:
	for e: Array in _beasts.eyes(shown):
		var far: float = e[0].length()
		far = (e[0] + Vector2(0, _base)).length()
		if far > _lit_to * 0.75 and far < 17:
			for side: float in [-0.16, 0.16]:
				_eyes.draw_circle(e[0] + Vector2(side * e[1], 0), 0.15 * e[1], Color(1.0, 0.72, 0.25, 0.35))
				_eyes.draw_circle(e[0] + Vector2(side * e[1], 0), 0.08 * e[1], Color(1.0, 0.86, 0.45))


## What stands or lies on the land beside plants and houses, as [kind, column, more]: each gets a node of its own in ``_marks``, which
## stands behind the houses before it and has the plants before it painted over it. Nothing of this is drawn on top of everything.
func _show_marks() -> void:
	var all := []
	if ready_here():
		for at: Vector2i in mouths:
			all.append(["mouth", Vector2(at), false])
		if depth == 0:
			for at: Vector2i in signs:
				all.append(["sign", Vector2(at), false])
			for at: Vector2i in doubts:
				all.append(["doubt", Vector2(at), false])
			for s: Array in stones:
				all.append(["stone", Vector2(s[0]), s[1]])
			for at: Vector2i in dens:
				all.append(["den", Vector2(at), false])
		for at: Vector3i in stairs:
			if at.z == depth:
				all.append(["stair", Vector2(at.x, at.y), false])
		for at: Vector3i in piles:
			if at.z == depth:
				all.append(["pile", Vector2(at.x, at.y), false])
	while _marks.get_child_count() < all.size():
		var node := Node2D.new()
		node.draw.connect(_draw_mark.bind(node))
		var front := Node2D.new()                            # the plants before it, over the ground before it
		front.name = "front"
		front.draw.connect(func() -> void:
			var m: Array = node.get_meta("what", [])
			if not m.is_empty():
				_cover(front, m[1], Vector2.ZERO))
		node.add_child(front)
		_marks.add_child(node)
	_thin.clear()
	for i in range(_marks.get_child_count()):
		var node: Node2D = _marks.get_child(i)
		node.visible = i < all.size()
		if not node.visible:
			continue
		var m: Array = all[i]
		var col: Vector2 = m[1]
		col.x += roundf((shown.x - col.x) / world.voxels()) * world.voxels()
		node.visible = absf(col.x - shown.x) < 80 and absf(col.y - shown.y) < 80
		node.position = _put(col - shown) - Vector2(0, rise(Vector2i(col.round())))
		var found := _behind(col, m[0] == "stone")
		node.z_index = (found[0] if found[0] < 3990 else 3900) if slant else 10 + floori(col.y / S)      # as the creatures: before the plants of its row of chunks
		if node.visible and m[0] in ["stone", "stair"]:
			for h: Array in found[1]:
				if h.size() > 2:
					_thin[h[0]] = true                       # no house hides a stair or an array stone
		var what := [m[0], col, m[2], _stand, Sheet.cell]
		if node.get_meta("what", []) != what:
			node.set_meta("what", what)
			node.material = _brush if m[0] == "stone" else null
			node.queue_redraw()
			node.get_node("front").queue_redraw()
			for old: Node in node.get_children():
				if old.name != "front":
					old.free()
			if m[0] != "mouth":                              # a hole in the ground is wide and lies flat
				var cell := Vector2i(col.round())
				for h: Array in hills_before(cell):
					var hill := MeshInstance2D.new()
					hill.mesh = h[0]
					hill.material = h[1]
					hill.transform = Transform2D(Vector2(LAY.x, LAY.y), Vector2(-LAY.x, LAY.y), lay(Vector2(h[2] * S - cell) - Vector2(0.5, 0.5)) + Vector2(0, rise(cell)))
					node.add_child(hill)
					node.move_child(hill, 0)


func _draw_mark(node: Node2D) -> void:
	var m: Array = node.get_meta("what", [])
	if m.is_empty():
		return
	_pen = node
	var p := Vector2.ZERO
	match m[0]:
		"sign":                                              # a little pick where ore is known to lie
			_disc(p, 0.5, Color8(252, 249, 240, 220))
			node.draw_circle(p, 0.5, Color8(150, 96, 60), false, 0.08, true)
			node.draw_line(p + Vector2(-0.22, 0.3), p + Vector2(0.14, -0.14), Color8(112, 74, 52), 0.12, true)
			node.draw_polyline(PackedVector2Array([p + Vector2(-0.2, -0.24), p + Vector2(0.14, -0.2), p + Vector2(0.27, 0.16)]), InkMesh.SUMI, 0.11, true)
		"doubt":                                             # a dark stone: ore the party cannot tell
			_disc(p, 0.5, Color8(252, 249, 240, 220))
			node.draw_circle(p, 0.5, Color8(120, 118, 128), false, 0.08, true)
			var stone := PackedVector2Array([p + Vector2(-0.3, 0.2), p + Vector2(-0.2, -0.12), p + Vector2(0.04, -0.26), p + Vector2(0.27, -0.06), p + Vector2(0.3, 0.2)])
			node.draw_colored_polygon(stone, Color8(142, 128, 126))
			node.draw_polyline(stone + PackedVector2Array([stone[0]]), InkMesh.SUMI, 0.08, true)
		"stone":
			node.draw_mesh(SlantTown.stone(m[2]), null)
		"stair":                                             # a stair into a dungeon
			_disc(p + Vector2(0, 0.2), 0.85, Color(InkMesh.SUMI, 0.25))
			Sheet.draw(node, "stair", Rect2(p.x - 0.75, p.y - 0.75, 1.5, 1.5))
		"mouth":
			_draw_mouth(p)
		"den":                                               # a red flag
			_disc(p + Vector2(0, 0.4), 0.7, Color(InkMesh.SUMI, 0.4))
			var cloth := PackedVector2Array([p + Vector2(0, -1.7), p + Vector2(1.1, -1.3), p + Vector2(0, -0.85)])
			node.draw_line(p + Vector2(0, 0.4), p + Vector2(0, -1.75), InkMesh.SUMI, 0.16, true)
			node.draw_colored_polygon(cloth, Color8(168, 32, 38))
			node.draw_polyline(cloth, InkMesh.SUMI, 0.07, true)
		"pile":                                              # a bundle on the ground
			_disc(p + Vector2(0, 0.12), 0.46, Color8(204, 164, 108))
			node.draw_circle(p + Vector2(0, 0.12), 0.46, InkMesh.SUMI, false, 0.09, true)
			node.draw_line(p + Vector2(-0.18, -0.32), p + Vector2(0.18, -0.32), Color8(168, 32, 38), 0.15, true)
			node.draw_line(p + Vector2(-0.14, -0.34), p + Vector2(-0.28, -0.6), InkMesh.SUMI, 0.07, true)
			node.draw_line(p + Vector2(0.14, -0.34), p + Vector2(0.28, -0.6), InkMesh.SUMI, 0.07, true)


func _draw_figure() -> void:
	if figure == "" or not ready_here():
		return
	_figure.z_index = 4000 if not slant else 0
	_pen = _figure
	var loop := PackedVector2Array()
	for k in range(26):
		var a := -1.9 + 5.9 * k / 25
		loop.append(Vector2(cos(a) * 0.84, 0.36 + sin(a) * 0.32))
	if not slant:
		_figure.draw_polyline(loop, Color(InkMesh.SUMI, 0.66), 0.2, true)
		_figure.draw_polyline(loop, Color8(228, 184, 96), 0.11, true)
	if not slant:
		_draw_party(_figure)


func _draw_party(_figure: Node2D) -> void:
	if figure == "" or not ready_here():
		return
	if slant:
		var ring := PackedVector2Array()
		for k in range(26):
			var a := -1.9 + 5.9 * k / 25
			ring.append(Vector2(cos(a) * 0.84, 0.36 + sin(a) * 0.32))
		_figure.draw_polyline(ring, Color(InkMesh.SUMI, 0.66), 0.2, true)
		_figure.draw_polyline(ring, Color8(228, 184, 96), 0.11, true)
	var bob := -absf(sin((shown.x + shown.y) * PI)) * 0.10
	_figure.draw_set_transform(Vector2.ZERO, 0, Vector2(facing, 1))
	var painted := Studio.picture(Pictures.strokes(figure), Studio.pixels(_figure, 2.1))
	if painted == null:
		painted = Pictures.hero(figure)
	if painted:
		_figure.draw_texture_rect(painted, Rect2(-1.05, -1.55 + bob, 2.1, 2.1), false)
	else:
		Signs.blot(_figure, Rect2(-1.05, -1.55 + bob, 2.1, 2.1))
	_figure.draw_set_transform(Vector2.ZERO)
	for step in range(49 if slant else 15):
		var dx := step / 7 - 2 if slant else step % 5 - 2
		var dy := step % 7 - 2 if slant else step / 5 + 1
		if true:
			if slant and dx + dy < 1:
				continue
			var at := party + Vector2i(dx, dy)
			var g: Ground = _grounds.get(chunk_of(at))
			if g == null:
				continue
			var species: Variant = g.plants.get(Vector2i(posmod(at.x, S), posmod(at.y, S)))
			if species == null or not species.tree:
				continue
			var foot := Vector2(at) - shown
			var thin := absi(dx) <= 1 and dy <= 2
			if slant:
				foot = lay(foot) - Vector2(0, 0.5 + rise(at) - _level())
				if absf(foot.x) > 2.0:
					continue
				thin = absf(foot.x) < 1.2 and foot.y < 2.2
			Sheet.draw(_figure, "plant/%s/%d" % [species.picture, (posmod(at.x, world.voxels()) * 7 + at.y * 13) % 4], Rect2(foot.x - 1.25, foot.y + 0.5 - 2.25, 2.5, 2.5),
				Color(1, 1, 1, 0.35 if thin else 1.0))
