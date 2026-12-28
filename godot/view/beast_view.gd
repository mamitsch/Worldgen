class_name BeastView
extends Node2D
## The creatures in ink. Those that may attack stand in a ring with the colour of their level. What is steeped in an element
## is washed with its colour and bears its signs, see ``Signs``.

const DIRE := Color8(176, 170, 178)     # they are darker than their kin
const QUIET := Color8(222, 204, 134)
const RINGS := [[4, Color8(222, 204, 134)], [8, Color8(214, 158, 104)], [99, Color8(118, 74, 112)]]      # up to this level

var life: Life
var slant := false                   # see ``LandView.slant``
var rank := func(_col: Vector2) -> int: return 0      # slanted: the depth at which somebody on a column stands among the houses
var cover := func(_pen: CanvasItem, _col: Vector2, _origin: Vector2) -> void: pass      # paints the plants before a column once more
var rise := func(_col: Vector2) -> float: return 0.0   # slanted: how far up the sheet the land of a column lies
var hills := func(_col: Vector2i) -> Array: return []  # slanted: [mesh, material, where] of the higher ground before a column, which covers who stands there
var sight := INF                     # columns from the party beyond which nobody is seen
var _rows := {}                      # row of chunks -> the node that draws who stands there
var _seen := {}                      # being -> [where it is drawn, whether it looks to the right]
var _places := {}
var _tints := {}
var _loop := PackedVector2Array()
static var _atlas: Texture2D
static var _strokes := {}


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for key: String in Tables.of("creatures").places:
		_places[key] = place(key)
	for a: Dictionary in Tables.of("fauna").aspects:
		_tints[a.key] = tint(a.key)
	for k in range(20):
		var a := -1.9 + 5.9 * k / 19
		_loop.append(Vector2(cos(a) * 0.84, sin(a) * 0.30))


## Where the picture of a species lies in the atlas.
static func place(key: String) -> Rect2:
	var t: Dictionary = Tables.of("creatures")
	var cell := Vector2.ONE * float(t.cell)
	var i := int(t.places[key if t.places.has(key) else Dungeon.species(key).looks])      # a dire animal looks like its kin, only larger
	return Rect2(Vector2(i % int(t.columns), i / int(t.columns)) * cell + Vector2(1, 1), cell - Vector2(2, 2))


## Where the strokes of a species are.
static func strokes(key: String) -> String:
	if not _strokes.has(key):
		_strokes[key] = "creature/" + (key if Tables.of("creatures").places.has(key) else str(Dungeon.species(key).looks))
	return _strokes[key]


static func tint(aspect: String) -> Color:
	for a: Dictionary in Tables.of("fauna").aspects:
		if a.key == aspect:
			return Color8(int(a.tint[0]), int(a.tint[1]), int(a.tint[2]))
	return Color.WHITE


func clear() -> void:
	life = null
	_seen.clear()
	for row: Node2D in _rows.values():
		row.queue_free()
	_rows.clear()


## Shows everybody between two columns, which count on from ``shown``, the middle of the screen, over the edge of the map.
func show_near(shown: Vector2, half: Vector2, delta: float) -> void:
	if life == null:
		return
	var around := life.w.voxels()
	var there := {}
	var now := {}
	for b in life.beings:
		var at := Vector2(b.x, b.y)
		if absf(at.y - shown.y) > half.y:
			continue
		at.x += roundf((shown.x - at.x) / around) * around
		if absf(at.x - shown.x) > half.x or at.distance_squared_to(shown) > sight * sight:
			continue
		var old: Array = _seen.get(b, [at, bool(b.x & 1)])
		var from: Vector2 = old[0]
		var gap := at - from
		if gap.length() > 4:
			from = at
		elif absf(gap.x) > 0.3:
			old[1] = gap.x > 0
		now[b] = [LandView.glide(from, at, delta), old[1]]
		there.get_or_add(mini(rank.call(now[b][0]), 3950) if slant else floori(at.y / World.CHUNK), []).append(b)
	_seen = now
	for row: int in _rows.keys():
		if not there.has(row):
			_rows[row].queue_free()
			_rows.erase(row)
	for row: int in there:
		if not _rows.has(row):
			var node := Node2D.new()
			node.z_index = row if slant else 10 + row        # before the plants of its row, behind those further south; slanted: among the houses
			node.draw.connect(_draw_row.bind(node))
			add_child(node)
			_rows[row] = node
		there[row].sort_custom(func(a: Life.Being, b: Life.Being) -> bool: return now[a][0].y + (now[a][0].x if slant else 0.0) < now[b][0].y + (now[b][0].x if slant else 0.0))
		_rows[row].set_meta("who", there[row])
		var before := []
		if slant:
			for b: Life.Being in there[row]:
				if b.domain != Life.AIR:
					before.append_array(hills.call(Vector2i(now[b][0].round())))
		var node: Node2D = _rows[row]
		while node.get_child_count() < before.size():
			node.add_child(MeshInstance2D.new())
		for i in range(node.get_child_count()):
			var hill: MeshInstance2D = node.get_child(i)
			hill.visible = i < before.size()
			if hill.visible:
				hill.mesh = before[i][0]
				hill.material = before[i][1]
				hill.transform = before[i][2]
		_rows[row].set_meta("middle", shown)
		_rows[row].queue_redraw()


## The fixed pictures, read when they are first needed, or null where the game comes without them.
static func atlas() -> Texture2D:
	if _atlas == null and Studio.fixed():
		_atlas = load("res://art/creatures.png")
	return _atlas


static func size_of(species: Dictionary) -> float:
	return {"medium": 1.15, "large": 1.4, "huge": 1.7}[species.size] if species.has("dire") else 1.0


## Where the eyes of those shine who see in the dark: [place from the middle, how large it is].
func eyes(shown: Vector2) -> Array:
	return _seen.keys().filter(func(b: Life.Being) -> bool: return b.species.has("sight")).map(func(b: Life.Being) -> Array:
		return [(LandView.lay(_seen[b][0] - shown) - Vector2(0, rise.call(_seen[b][0])) if slant else _seen[b][0] - shown) + Vector2(0.42 if _seen[b][1] else -0.42, -0.22) * size_of(b.species), size_of(b.species) * 0.75])


static func ring_of(level: int) -> Color:
	for r: Array in RINGS:
		if level <= r[0]:
			return r[1]
	return QUIET


func _draw_row(node: Node2D) -> void:
	var middle: Vector2 = node.get_meta("middle")
	var dots := Studio.pixels(node, 2)
	for b: Life.Being in node.get_meta("who"):
		if not _seen.has(b):
			continue
		var at: Vector2 = _seen[b][0] - middle
		var foot := LandView.lay(at) - Vector2(0, rise.call(_seen[b][0])) if slant else at
		if slant:
			at = foot + Vector2(0, -0.2)
		var up := 0.0
		if b.domain == Life.AIR:                             # it hovers over its shadow
			up = 0.7
			node.draw_set_transform(at + Vector2(0, 0.36), 0, Vector2(1, 0.4))
			node.draw_circle(Vector2.ZERO, 0.5, Color(InkMesh.SUMI, 0.22), true, -1, true)
		elif b.species.kind != "animal" or b.species.has("dire"):
			node.draw_set_transform(at + Vector2(0, 0.36))
			node.draw_polyline(_loop, Color(InkMesh.SUMI, 0.6), 0.17, true)
			node.draw_polyline(_loop, ring_of(b.level), 0.09, true)
		node.draw_set_transform(at + Vector2(0, -0.45 - up - (size_of(b.species) - 1) * 0.6), 0, Vector2(-1 if _seen[b][1] else 1, 1) * size_of(b.species))      # the pictures look to the left
		Signs.draw(node, b.species.key, b.aspect, Rect2(-1, -1, 2, 2), DIRE if b.species.has("dire") else _tints.get(b.aspect, Color.WHITE), _places.get_or_add(b.species.key, place(b.species.key)), dots * size_of(b.species))
		if b.domain != Life.AIR:                             # what flies is over the trees
			node.draw_set_transform(Vector2.ZERO)
			cover.call(node, _seen[b][0], foot)
	node.draw_set_transform(Vector2.ZERO)
