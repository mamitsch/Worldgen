class_name WorldView
extends Control
## The whole planet as an ink painting, see ``gameui/ink.world_scroll``. Drag it, zoom it, and tap a place to read its name.

signal picked(tile: Vector2i)

const WASH := {Biomes.GLACIER: [206, 220, 236, 0.55], Biomes.TUNDRA: [206, 212, 206, 0.6], Biomes.MOUNTAIN: [190, 188, 196, 0.55], Biomes.DESERT_SAND: [238, 220, 172, 0.85],
	Biomes.DESERT_ROCK: [230, 204, 170, 0.85], Biomes.BADLANDS: [226, 186, 164, 0.85], Biomes.GRASSLAND: [206, 220, 170, 0.8], Biomes.SAVANNA: [226, 218, 160, 0.85],
	Biomes.SHRUBLAND: [208, 212, 168, 0.8], Biomes.HILLS: [198, 212, 176, 0.8], Biomes.MARSH: [182, 208, 200, 0.85], Biomes.SWAMP: [166, 190, 178, 0.9],
	Biomes.MANGROVE: [168, 200, 184, 0.9], Biomes.FOREST_CONIFER: [160, 188, 172, 0.9], Biomes.FOREST_BROADLEAF: [174, 204, 160, 0.9], Biomes.TAIGA: [180, 200, 194, 0.85],
	Biomes.JUNGLE: [154, 196, 158, 0.95]}
const TIERS := [[190, 212, 176], [216, 222, 170], [240, 224, 162], [242, 202, 148], [230, 176, 144], [216, 158, 168], [184, 138, 174], [142, 118, 164], [92, 86, 118]]
const FEW := Vector2(9, 6)            # tiles around the party that the map shows at least
const SIGNS := {"capital": 11.0, "city": 9.5, "town": 8.0, "village": 7.0, "": 6.0}      # half the size of a sign on the screen at most, by the size of the place
const SMALL := ["farm", "mine", "lair"]
const TAP := 16.0                    # a finger that comes so close to a sign means it ...
const EXACT := 40.0                  # ... unless the tiles are so large that it can hit each of them
const ROAD := Color8(150, 112, 84)
const SEA := Color8(74, 122, 178)
const CREEKS := 0.35                    # runoff from which a creek is on the map, see ``Brooks``
const NOTED := [Color8(126, 74, 52), Color8(58, 112, 70), Color8(92, 92, 116), InkMesh.SUMI]      # creatures, plants, ore, places

var world: World
var party := Vector2.ZERO            # in tiles
var cursor := Vector2i(-1, -1)
var sects: Sects = null              # whose land is drawn, and only that of ...
var sect := ""                       # ... this one, if any
var danger := false                  # the land in the colours of its danger, and the hearts of its zones
var marks: Array = []                # [tile, whether only the reward is left] of the quests of the party
var stones: Array = []               # tiles of the array stones the party has touched
var route: Array = []                # tiles of the way it would take, or takes
var choosing := false                # stars mark the places where a journey may begin
var atlas: Atlas = null              # what is on the map of the party; without it everything
var rings: Array = []                # [middle, rim, words] in tiles: roughly where a quest leads
var ways: Array = []                 # tiles of the ways somebody has drawn for a quest
var _centre := Vector2.ZERO
var _closer := 1.0
var _wash := ShaderMaterial.new()
var _strokes: ArrayMesh
var _sites: Array                    # the largest last
var _sheet := Control.new()
var _ink := Node2D.new()
var _signs := Node2D.new()
var _fog := Control.new()
var _veil := ShaderMaterial.new()
var _full: Array[Rect2] = []         # where words stand on the map
var _fogged: Variant = null          # the tiles its picture was made of
var _dragged := 0.0


func _init() -> void:
	clip_contents = true
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_wash.shader = preload("res://view/world.gdshader")
	_wash.set_shader_parameter("grain", Pictures.GRAIN)
	_sheet.material = _wash
	_ink.material = Pictures.brush()
	_veil.shader = preload("res://view/world_fog.gdshader")
	_veil.set_shader_parameter("grain", Pictures.GRAIN)
	_fog.material = _veil
	_fog.mouse_filter = MOUSE_FILTER_IGNORE
	_fog.draw.connect(func() -> void: _fog.draw_rect(Rect2(Vector2.ZERO, _fog.size), Color.WHITE))
	for part: CanvasItem in [_sheet, _ink, _fog, _signs]:
		add_child(part)
	_sheet.mouse_filter = MOUSE_FILTER_IGNORE
	_sheet.draw.connect(func() -> void: _sheet.draw_rect(Rect2(Vector2.ZERO, _sheet.size), Color.WHITE))
	_ink.draw.connect(_draw_ink)
	_signs.draw.connect(_draw_signs)
	Studio.me().painted.connect(func(what: String) -> void:
		if what == "ink":
			_signs.queue_redraw())


func show_world(new_world: World) -> void:
	world = new_world
	cursor = Vector2i(-1, -1)
	_closer = 1.0
	danger = false
	sects = null
	var lands := Image.create(world.w, world.h, false, Image.FORMAT_R8)
	for i in range(world.w * world.h):
		lands.set_pixel(i % world.w, i / world.w, Color(float(_dry(i)), 0, 0))
	_colour()
	_wash.set_shader_parameter("lands", ImageTexture.create_from_image(lands))
	_wash.set_shader_parameter("tiles", Vector2(world.w, world.h))
	_strokes = _paint()
	_sites = Records.ordered(world.sites, func(s: Records.Site) -> float: return {"city": 1.0, "town": 0.8, "village": 0.6, "hamlet": 0.4}.get(s.rank, 0.7))
	refresh()


## The washes of the land: its growth, or how dangerous it is.
func _colour() -> void:
	var washes := Image.create(world.w, world.h, false, Image.FORMAT_RGBA8)
	for i in range(world.w * world.h):
		var c: Array = WASH.get(world.f.biome[i], [240, 240, 240, 0.0])
		if danger and _dry(i) and _known(i % world.w, i / world.w) >= Atlas.CHART:
			c = TIERS[world.f.danger[i] - 1] + [0.95]
		washes.set_pixel(i % world.w, i / world.w, Color(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0, c[3]))
	_wash.set_shader_parameter("washes", ImageTexture.create_from_image(washes))


func show_danger(on: bool) -> void:
	danger = on
	_colour()
	refresh()


## Moves the view and the cursor to a tile.
func point_at(tile: Vector2i) -> void:
	cursor = tile
	_centre = Vector2(tile) + Vector2(0.5, 0.5)
	refresh()


func _dry(i: int) -> bool:
	return not world.f.ocean[i] and world.f.biome[i] != Biomes.LAKE


func look_at_party(at: Vector2) -> void:
	party = at
	_centre = at
	refresh()


## Comes as close as shows all that is on the map of the party around it.
func fit() -> void:
	if atlas == null or size.x < 2:
		return
	var far := FEW
	for i in range(atlas.tiles.size()):
		if atlas.tiles[i]:
			far.x = maxf(far.x, absf(i % world.w + 0.5 - party.x) + 2)
			far.y = maxf(far.y, absf(i / world.w + 0.5 - party.y) + 2)
	_closer = clampf(minf(size.x / far.x, size.y / far.y) / 2 / minf(size.x / world.w, size.y / world.h), 1.0, 12.0)
	refresh()


## Screen pixels per tile.
func _scale() -> float:
	return minf(size.x / world.w, size.y / world.h) * _closer


func change_zoom(step: int) -> void:
	_closer = clampf(_closer * (1.5 if step > 0 else 1 / 1.5), 1.0, 12.0)
	refresh()


func pan(by: Vector2) -> void:
	_centre = _held() + by / _scale()
	refresh()


## The middle of the picture, moved as far as needed to leave no empty margin.
func _held() -> Vector2:
	var half := size / 2 / _scale()
	return Vector2(clampf(_centre.x, half.x, world.w - half.x) if half.x * 2 < world.w else world.w / 2.0,
		clampf(_centre.y, half.y, world.h - half.y) if half.y * 2 < world.h else world.h / 2.0)


func refresh() -> void:
	if world == null or size.x < 2:
		return
	var s := _scale()
	var corner := size / 2 - _held() * s
	_sheet.position = corner
	_sheet.size = Vector2(world.w, world.h) * s
	_fog.position = corner - Vector2(s, s)
	_fog.size = _sheet.size + Vector2(s, s) * 2
	_lay_fog()
	_ink.position = corner
	_ink.scale = Vector2(s, s)
	_ink.modulate.a = lerpf(1.0, 0.5, smoothstep(16, 60, s))      # from close by the strokes are broad, and would drown the signs
	_signs.position = corner
	for part: CanvasItem in [_sheet, _ink, _fog, _signs]:
		part.queue_redraw()


func _lay_fog() -> void:
	_fog.visible = atlas != null
	if atlas == null or _fogged == atlas.tiles:
		return
	_fogged = atlas.tiles.duplicate()
	var known := Image.create(world.w, world.h, false, Image.FORMAT_R8)
	for i in range(world.w * world.h):
		known.set_pixel(i % world.w, i / world.w, Color(atlas.tiles[i] / 3.0, 0, 0))
	_veil.set_shader_parameter("known", ImageTexture.create_from_image(known))
	_veil.set_shader_parameter("tiles", Vector2(world.w, world.h))


## How well a tile is known, see ``Atlas``.
func _known(x: int, y: int) -> int:
	return Atlas.SEEN if atlas == null else atlas.level(Vector2i(x, y))


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED:
		refresh()


func _draw_ink() -> void:
	if _strokes and _strokes.get_surface_count():
		_ink.draw_mesh(_strokes, null)


func _draw_signs() -> void:
	if world == null:
		return
	var s := _scale()
	var font := get_theme_default_font()
	var names := []
	for site: Records.Site in _sites:
		if atlas and not atlas.shows(site):
			continue
		if not _has_sign(site, s):
			continue
		var small := site.kind in SMALL
		var at := (world.trial.spot(site) if world.trial else Vector2(site.x + 0.5, site.y + 0.5)) * s
		var r := clampf(s * (0.09 if world.trial and world.trial.crowds(site) else 0.4), 3.0, SIGNS["" if small else "capital" if site.kind == "capital" else site.rank if SIGNS.has(site.rank) else "village"])
		_signs.draw_circle(at, r * 1.25, Color(1, 1, 1, 0.55))      # apart from the strokes of the land
		Sheet.draw(_signs, "site/" + _mark(site), Rect2(at - Vector2(r, r), Vector2(r, r) * 2))
		if site.stands() and (s > 110 or (s > 45 and not small and site.rank != "hamlet") or (s > 20 and site.rank == "city") or (s > 12 and site.kind == "capital")):
			names.append([at, r, site.name])
	if atlas and not choosing and s >= 14:
		for n: Array in atlas.notes:
			if n[1] > 0:
				_ring(n[0] * s, n[1] * s, NOTED[n[3]], 0.05)
	if world.bridges and s >= 12:                           # where the land is charted
		for tile: int in world.segments:
			var b := world.bridges.in_tile(tile) if _known(tile % world.w, tile / world.w) >= Atlas.CHART else null
			if b:
				_bridge(b, tile, s)
	names.reverse()
	_full.clear()
	if not choosing:
		_full.append(Rect2(party * s - Vector2(8, 8), Vector2(16, 16)))
	for n: Array in names:                                  # above all the signs, and the largest place has the first choice
		var r: float = n[1]
		_write(font, n[2], 15, InkMesh.SUMI, n[0], [Vector2(r + 3, 5), Vector2(r + 3, 21), Vector2(r + 3, -11), Vector2(-INF, 5), Vector2(NAN, r + 14), Vector2(NAN, -r - 4)])
	for v in world.volcanoes:
		if not world.f.ocean[v.y * world.w + v.x] and _known(v.x, v.y) > Atlas.BLANK:
			var at := Vector2(v.x + 0.5, v.y + 0.5) * s
			var r := clampf(s * 0.25, 3, 5)
			_signs.draw_colored_polygon([at + Vector2(-r, r * 0.8), at + Vector2(0, -r), at + Vector2(r, r * 0.8)], Color8(150, 88, 40))
			if _closer > 1.4:
				_write(font, v.name, 15, Color8(98, 95, 102), at, [Vector2(9, 5), Vector2(NAN, 20), Vector2(NAN, -9)])
	if danger:
		_draw_hearts(s, font)
	if sects and not choosing:
		_draw_lands(s, font)
	for t: Vector2i in stones if not choosing else []:
		var at := (Vector2(t) + Vector2(0.78, 0.25)) * s
		var r := clampf(s * 0.16, 3, 5.5)
		_signs.draw_colored_polygon([at + Vector2(-r * 0.6, r), at + Vector2(-r * 0.4, -r), at + Vector2(r * 0.4, -r), at + Vector2(r * 0.6, r)], Color8(72, 138, 196))
		_signs.draw_polyline([at + Vector2(-r * 0.6, r), at + Vector2(-r * 0.4, -r), at + Vector2(r * 0.4, -r), at + Vector2(r * 0.6, r), at + Vector2(-r * 0.6, r)], InkMesh.SUMI, 1.5, true)
	if atlas and not choosing:
		_draw_notes(s, font)
	for way: Array in ways if not choosing else []:          # what somebody has drawn: a dashed line of ink
		for k in range(1, way.size()):
			var a := Vector2(way[k - 1]) + Vector2(0.5, 0.5)
			var b := Vector2(way[k]) + Vector2(0.5, 0.5)
			if absf(a.x - b.x) < 2:
				for j in range(2):
					_signs.draw_line(a.lerp(b, j / 2.0 + 0.08) * s, a.lerp(b, j / 2.0 + 0.36) * s, Color.WHITE, 6, true)
					_signs.draw_line(a.lerp(b, j / 2.0 + 0.08) * s, a.lerp(b, j / 2.0 + 0.36) * s, Color8(150, 60, 50), 3, true)
	for r: Array in rings if not choosing else []:
		_ring(r[0] * s, r[1] * s, InkTheme.RED)
		_write(font, r[2], 14, InkTheme.RED.darkened(0.25), r[0] * s, [Vector2(NAN, r[1] * s + 16), Vector2(NAN, -r[1] * s - 7), Vector2(NAN, r[1] * s + 32), Vector2(NAN, 5)])
	if route and not choosing:                               # dots along the way
		for k in range(1, route.size()):
			var a := Vector2(route[k - 1]) + Vector2(0.5, 0.5)
			var b := Vector2(route[k]) + Vector2(0.5, 0.5)
			if absf(a.x - b.x) < 2:
				for j in range(3):
					var at := a.lerp(b, (j + 0.5) / 3) * s
					_signs.draw_circle(at, clampf(s * 0.1, 2, 4) + 1.2, Color.WHITE)
					_signs.draw_circle(at, clampf(s * 0.1, 2, 4), InkTheme.RED)
	if choosing:
		for i in range(world.starts.size() - 1, -1, -1):
			_star(Vector2(world.starts[i]) * s + Vector2(s, s) / 2, clampf(s * 0.55, 7, 11))
		if cursor.x >= 0:
			_star(Vector2(cursor) * s + Vector2(s, s) / 2, clampf(s * 0.8, 10, 16))
			_signs.draw_arc(Vector2(cursor) * s + Vector2(s, s) / 2, clampf(s * 1.1, 14, 22), 0, TAU, 32, InkMesh.SUMI, 3, true)
	else:
		var here := party * s
		_signs.draw_circle(here, 6.5, InkMesh.SUMI)
		_signs.draw_circle(here, 5, Color8(228, 184, 96))
		_signs.draw_circle(here, 1.8, InkMesh.SUMI)
	for m: Array in marks if not choosing else []:           # a flag; a golden one where a reward is waiting
		var foot := (Vector2(m[0]) + Vector2(0.5, 0.5)) * s + Vector2(0, -3)
		var cloth := PackedVector2Array([foot + Vector2(0, -19), foot + Vector2(12, -14.5), foot + Vector2(0, -10)])
		_signs.draw_line(foot, foot + Vector2(0, -20), Color.WHITE, 5)
		_signs.draw_line(foot, foot + Vector2(0, -20), InkMesh.SUMI, 2)
		_signs.draw_colored_polygon(cloth, Color8(228, 184, 96) if m[1] else InkTheme.RED)
		_signs.draw_polyline(cloth, InkMesh.SUMI, 1.5, true)
	if cursor.x >= 0 and not choosing:
		_signs.draw_rect(Rect2(Vector2(cursor) * s, Vector2(s, s)), InkMesh.SUMI, false, 2)


## The border around the places of every sect, and its name at its home.
func _draw_lands(s: float, font: Font) -> void:
	var of := {}                                            # tile -> sect: the nearest place within a tile and a half
	for ring: float in [0.5, 1.1, 1.5]:
		for id: int in sects.owners:
			var site := world.sites[id]
			for y in range(-1, 2):
				for x in range(-1, 2):
					var t := Vector2i(posmod(site.x + x, world.w), site.y + y)
					if Vector2(x, y).length() < ring and not of.has(t):
						of[t] = sects.owners[id]
	var all: Array = sects.homes.keys()
	for t: Vector2i in of:
		if sect and of[t] != sect or _known(t.x, t.y) < Atlas.CHART:
			continue
		var c := Color.from_hsv(all.find(of[t]) / float(all.size()), 0.75, 0.6)
		_signs.draw_rect(Rect2(Vector2(t) * s, Vector2(s, s)), Color(c, 0.22))
		for d: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			if of.get(Vector2i(posmod(t.x + d.x, world.w), t.y + d.y), "") != of[t]:
				var mid := (Vector2(t) + Vector2(0.5, 0.5) + Vector2(d) * 0.47) * s
				var along := Vector2(-d.y, d.x) * s * 0.5
				_signs.draw_line(mid - along, mid + along, c, 2.5, true)
	for key: String in all:
		if sect in ["", key] and (atlas == null or atlas.shows(sects.homes[key])):
			var home: Records.Site = sects.homes[key]
			var at := Vector2(home.x + 0.5, home.y - 1.1) * s
			var wide := font.get_string_size(Reputation.about(key).name, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
			_signs.draw_string_outline(font, at - Vector2(wide / 2, 0), Reputation.about(key).name, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, 7, Color.WHITE)
			_signs.draw_string(font, at - Vector2(wide / 2, 0), Reputation.about(key).name, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color.from_hsv(all.find(key) / float(all.size()), 0.8, 0.45))


## The peaks of danger with their tier. On a large planet only the great ones have room.
func _draw_hearts(s: float, font: Font) -> void:
	var r := clampf(s * 0.61, 8, 16)
	for h in world.hearts:
		if s < 9 and h.z < 7 or _known(h.x, h.y) < Atlas.CHART:
			continue
		var at := Vector2(h.x + 0.5, h.y + 0.5) * s
		for part: Array in [[r + 2, Color8(250, 240, 214)], [r, Color8(24, 14, 20)]]:
			_signs.draw_colored_polygon([at + Vector2(0, -part[0]), at + Vector2(part[0], 0), at + Vector2(0, part[0]), at + Vector2(-part[0], 0)], part[1])
		_signs.draw_string(font, at + Vector2(-r, r * 0.42), str(h.z), HORIZONTAL_ALIGNMENT_CENTER, r * 2, int(r * 1.25), Color8(250, 240, 214))


## Writes words beside a place where nothing is written yet, or not at all. ``where``: from the place to the start of the line, the best first;
## with -INF for x they end to the left of it, with NAN they stand in the middle.
func _write(font: Font, words: String, tall: int, colour: Color, at: Vector2, where: Array) -> void:
	var wide := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall).x
	for way: Vector2 in where:
		var left: float = -wide / 2 if is_nan(way.x) else -wide - where[0].x if is_inf(way.x) else way.x
		var room := Rect2(at + Vector2(left, way.y - tall + 2), Vector2(wide, tall + 1))
		if _full.any(func(o: Rect2) -> bool: return o.intersects(room)):
			continue
		_full.append(room)
		_signs.draw_string_outline(font, at + Vector2(left, way.y), words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall, 6, Color.WHITE)
		_signs.draw_string(font, at + Vector2(left, way.y), words, HORIZONTAL_ALIGNMENT_LEFT, -1, tall, colour)
		return


## What stands beside the rings of what somebody has seen, and places. The words of a note have to find room between those of the others.
func _draw_notes(s: float, font: Font) -> void:
	if s < 14:
		return
	for n: Array in Records.ordered(atlas.notes, func(n: Array) -> int: return -n[3]):      # places first
		var at: Vector2 = n[0] * s
		var c: Color = NOTED[n[3]]
		if n[1] == 0:
			_signs.draw_colored_polygon(PackedVector2Array([at + Vector2(-6, 4), at + Vector2(0, -7), at + Vector2(6, 4)]), Color.WHITE)
			_signs.draw_polyline(PackedVector2Array([at + Vector2(-6, 4), at + Vector2(0, -7), at + Vector2(6, 4), at + Vector2(-6, 4)]), c, 2, true)
		if s >= 28:
			_write(font, n[2], 13, c, at, [Vector2(NAN, n[1] * s + 14), Vector2(NAN, -n[1] * s - 6), Vector2(NAN, 4)] if n[1] else [Vector2(NAN, 18), Vector2(NAN, -11)])


## A bridge: two strokes across the river, with their ends bent outwards. It stands beside the sign of its place, on the arm of the river that it spans.
func _bridge(b: Bridges.Bridge, tile: int, s: float) -> void:
	var r := clampf(s * 0.15, 4.0, 9.0)
	var middle := Vector2(tile % world.w + 0.5, tile / world.w + 0.5)
	var off := Vector2(b.middle()) / World.TILE - middle
	var best := []
	for seg: PackedFloat64Array in world.segments[tile]:
		var from := Vector2(seg[0], seg[1])
		var to := Vector2(seg[2], seg[3])
		var by := (to - from).orthogonal() * 0.12               # as in ``_paint_waters``
		var u := (clampf(s * 0.4, 3.0, SIGNS.city) * 1.25 + r + 3) / s / from.distance_to(to)
		var near := from.lerp(to, u) + by * minf(1, u / 0.3)
		if int(seg[1]) * world.w + int(seg[0]) != tile:          # it ends here
			near = to.lerp(from, u) - by * minf(1, u / 0.3)
			near.x = middle.x + wrapf(near.x - middle.x, -world.w / 2.0, world.w / 2.0)
		var row := [(near - middle).normalized().distance_to(off.normalized()), near, (to - from).normalized()]
		if best.is_empty() or row[0] < best[0]:
			best = row
	var at: Vector2 = best[1] * s
	var side: Vector2 = best[2]
	var way := side.orthogonal()
	_signs.draw_line(at - way * r, at + way * r, Color8(250, 246, 236), r * 0.8)
	for k: float in [-1.0, 1.0]:
		var line := PackedVector2Array([at - way * r * 1.25 + side * k * r * 0.75, at - way * r * 0.8 + side * k * r * 0.4, at + way * r * 0.8 + side * k * r * 0.4, at + way * r * 1.25 + side * k * r * 0.75])
		_signs.draw_polyline(line, InkMesh.SUMI, clampf(r * 0.26, 1.5, 2.6), true)


## A ring drawn with one pull of the brush.
func _ring(at: Vector2, r: float, colour: Color, fill: float = 0.09) -> void:
	var line := PackedVector2Array()
	for k in range(41):
		line.append(at + Vector2.from_angle(-2.0 + (TAU + 0.35) * k / 40) * r * (1 + 0.035 * sin(k * 0.55 + at.x)))
	_signs.draw_circle(at, r, Color(colour, fill))
	for part in range(4):                                    # it runs out of ink
		_signs.draw_polyline(line.slice(part * 10, part * 10 + 11), Color(colour, 0.9 - 0.14 * part), 3.6 - 0.6 * part, true)


func _star(at: Vector2, r: float) -> void:
	var points := PackedVector2Array()
	for k in range(11):
		points.append(at + Vector2.from_angle(-PI / 2 + k * PI / 5) * (r if k % 2 == 0 else r * 0.45))
	_signs.draw_colored_polygon(points.slice(0, 10), Color8(228, 184, 96))
	_signs.draw_polyline(points, InkMesh.SUMI, 1.2 if r < 12 else 2.0, true)


## The picture of a place on the map.
static func _mark(site: Records.Site) -> String:
	if site.kind in ["farm", "mine", "lair", "stronghold"] and site.stands():
		return site.kind
	if site.kind == "precursor_vault":
		return "vault"
	return "ruin" if not site.stands() else ("capital/" if site.kind == "capital" else "place/") + site.rank


func _gui_input(event: InputEvent) -> void:
	if world == null:
		return
	if event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		_dragged += event.relative.length()
		pan(-event.relative)
	elif event is InputEventMouseButton:
		if event.pressed:
			_dragged = 0.0
			if event.button_index == MOUSE_BUTTON_WHEEL_UP:
				change_zoom(1)
			elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
				change_zoom(-1)
		elif event.button_index == MOUSE_BUTTON_LEFT and _dragged < 12:
			var t := Vector2i(((event.position - size / 2) / _scale() + _held()).floor())
			if t.x >= 0 and t.x < world.w and t.y >= 0 and t.y < world.h:
				t = _meant(t, event.position)
				cursor = t
				picked.emit(t)
				refresh()


## On a small planet the cities are enough.
func _has_sign(site: Records.Site, s: float) -> bool:
	var small := site.kind in SMALL
	return not ((small and danger and site.stands()) or (small and s < 24) or (site.rank == "hamlet" and s < 16) or (s < 8 and (site.rank != "city" or not site.stands())))


## The tile somebody means who taps a place on the screen: that of the nearest sign, if one is close.
func _meant(t: Vector2i, at: Vector2) -> Vector2i:
	var s := _scale()
	if choosing or s >= EXACT:
		return t
	var zero := size / 2 - _held() * s
	var there: Array = marks.map(func(m: Array) -> Vector2i: return m[0])
	for site: Records.Site in _sites:
		if (atlas == null or atlas.shows(site)) and _has_sign(site, s):
			there.append(Vector2i(site.x, site.y))
	var best := t
	var least := TAP
	for o: Vector2i in there:
		if o == t:
			return t
		var far := (zero + (Vector2(o) + Vector2(0.5, 0.5)) * s).distance_to(at)
		if far < least:
			least = far
			best = o
	return best


## Rivers, the larger creeks and the lakes, each where it is on the land.
func _paint_waters(ink: InkMesh) -> void:
	var b := world.brooks
	var line := func(from: Vector2, to: Vector2, wide: float, strong: float) -> void:
		var by := (to - from).orthogonal() * 0.12
		ink.stroke([from, from.lerp(to, 0.3) + by, from.lerp(to, 0.7) - by, to], wide, wide, 0.0, SEA, strong)
	for i in range(b.to.size()):
		if b.runs(i) and b.flow[i] >= CREEKS:
			var from := b.spot[i] / World.TILE
			line.call(from, from + b._gap(b.spot[i], b.spot[b.to[i]]) / World.TILE, clampf(0.05 + 0.03 * sqrt(b.flow[i]), 0.06, 0.12), 0.8)
	for tile: int in world.segments:
		for s: PackedFloat64Array in world.segments[tile]:
			if int(s[1]) * world.w + int(s[0]) == tile:      # each is listed with both of its ends
				line.call(Vector2(s[0], s[1]), Vector2(s[2], s[3]), clampf(0.1 + 0.025 * sqrt(s[4]), 0.16, 0.26), 0.9)
	for i in range(b.radius.size()):
		if b.radius[i] > Brooks.LAKE_FROM:
			ink.dot(b.spot[i] / World.TILE, maxf(0.09, b.radius[i] / World.TILE * 1.6), Color(SEA, 0.9))


## Rivers, mountains, woods, marshes and dunes, each a few strokes. One unit is one tile.
func _paint() -> ArrayMesh:
	var ink := InkMesh.new(world.seed_value)
	var rnd := ink.chance
	var w := world.w
	var h := world.h
	var biome: PackedInt32Array = world.f.biome
	var u := func(a: float, b: float) -> float: return rnd.randf_range(a, b)
	var mids := PackedVector2Array()
	for i in range(w * h):
		mids.append(Vector2(i % w + 0.5 + u.call(-0.12, 0.12), i / w + 0.5 + u.call(-0.12, 0.12)))
	for i in range(w * h):
		if world.f.water[i] != World.WATER_RIVER or not _dry(i):
			continue
		for way: Vector2i in [Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0), Vector2i(0, -1)]:
			var x := i % w + way.x
			var y := i / w + way.y
			if x < 0 or x >= w or y < 0 or y >= h:
				continue
			var j := y * w + x
			var river: bool = world.f.water[j] == World.WATER_RIVER
			if (river or not _dry(j)) and (way.x + way.y > 0 or not river):
				var bend: Vector2 = (mids[i] + mids[j]) / 2 + Vector2(u.call(-0.18, 0.18), u.call(-0.18, 0.18))
				if not world.brooks:
					ink.stroke([mids[i], (mids[i] + bend) / 2, bend, (mids[j] + bend) / 2, mids[j]], 0.19, 0.19, 0.0, SEA, 0.82)
	if world.brooks:
		_paint_waters(ink)
	for r in world.trade_routes:                           # trade roads over land, while they are open
		if r.closed != Records.NEVER or r.mode == "sea":
			continue
		var line := []
		for tile in r.path:
			var at := Vector2(tile % w + 0.5, tile / w + 0.5)
			if line and (not _dry(tile) or absf(line[-1].x - at.x) > 1.5):      # a ferry, or over the edge of the map
				ink.stroke(line, 0.11, 0.11, 0.5, ROAD, 0.8)
				line = []
			if _dry(tile):
				line.append(at)
		ink.stroke(line, 0.11, 0.11, 0.5, ROAD, 0.8)
	for i in range(w * h):                                 # from the far edge to the near one: peaks stand before peaks
		var b := biome[i]
		var c := Vector2(i % w + 0.5, i / w + 0.5)
		match b:
			Biomes.MOUNTAIN:
				var tall := 0.9 + 0.5 * clampf((world.f.elevation[i] - 1500) / 3000, 0, 1)
				for peak: Array in [[0.22, 0.62], [-0.12, tall]]:
					var dx: float = peak[0] + u.call(-0.12, 0.12)
					var s: float = peak[1]
					var top := c + Vector2(dx, 0.35 - s)
					var left := c + Vector2(dx - 0.52 * s, 0.42)
					var right := c + Vector2(dx + 0.5 * s, 0.42)
					ink.patch([left, top, right], Color8(250, 250, 252))
					ink.patch([top, right, c + Vector2(dx + 0.08 * s, 0.42)], Color(InkMesh.SUMI, 0.27))
					ink.stroke([left, c + Vector2(dx - 0.2 * s, 0.38 - 0.55 * s), top], 0.10, 0.20, 0.1)
					ink.stroke([top, c + Vector2(dx + 0.2 * s, 0.36 - 0.5 * s), right], 0.19, 0.06, 0.3)
					ink.stroke([c + Vector2(dx + 0.02 * s, 0.42 - 0.75 * s), c + Vector2(dx + 0.14 * s, 0.38 - 0.3 * s)], 0.10, 0.05, 0.3)
			Biomes.HILLS:
				for hill: Array in [[0.18, -0.12, 0.3], [-0.14, 0.14, 0.4]]:
					var arc := []
					for k in range(7):
						var a := PI - PI * k / 6
						arc.append(c + Vector2(hill[0] + hill[2] * cos(a), hill[1] + 0.18 - hill[2] * 0.8 * sin(a)))
					ink.stroke(arc, 0.09, 0.17, 0.2)
			Biomes.FOREST_CONIFER, Biomes.TAIGA:
				for _k in range(4 if b == Biomes.FOREST_CONIFER else 3):
					var p := c + Vector2(u.call(-0.4, 0.4), u.call(-0.3, 0.4))
					ink.stroke([p + Vector2(0, -0.38), p], 0.06, 0.29, 0.1, InkMesh.SUMI, u.call(0.67, 0.95))
			Biomes.FOREST_BROADLEAF, Biomes.JUNGLE, Biomes.MANGROVE, Biomes.SAVANNA, Biomes.SHRUBLAND:
				var few: int = {Biomes.SAVANNA: 1, Biomes.SHRUBLAND: 2, Biomes.JUNGLE: 7}.get(b, 5)
				for _k in range(few):
					ink.dot(c + Vector2(u.call(-0.42, 0.42), u.call(-0.4, 0.4)), u.call(0.10, 0.19 if few > 2 else 0.14), Color(InkMesh.SUMI, u.call(0.43, 0.92)))
			Biomes.MARSH, Biomes.SWAMP:
				for _k in range(3):
					var p := c + Vector2(u.call(-0.4, 0.2), u.call(-0.35, 0.4))
					ink.stroke([p, p + Vector2(u.call(0.25, 0.5), 0)], 0.10, 0.06, 0.2)
					if b == Biomes.SWAMP:
						ink.stroke([p + Vector2(0.12, -0.06), p + Vector2(0.19, -0.31)], 0.09, 0.05)
			Biomes.DESERT_SAND:
				var arc := []
				for k in range(5):
					arc.append(c + Vector2(-0.4 + 0.2 * k, 0.1 - 0.16 * sin(k * PI / 4) + u.call(-0.03, 0.03)))
				ink.stroke(arc, 0.06, 0.09, 0.4, Color8(168, 134, 92), 0.86)
			Biomes.DESERT_ROCK, Biomes.BADLANDS:
				var p := c + Vector2(u.call(-0.2, 0.2), u.call(-0.1, 0.25))
				ink.stroke([p + Vector2(-0.31, 0), p + Vector2(-0.19, -0.31), p + Vector2(0.19, -0.31), p + Vector2(0.31, 0)], 0.10, 0.09, 0.2, Color8(120, 84, 66))
			Biomes.GRASSLAND, Biomes.TUNDRA:
				if rnd.randf() < 0.35:
					var p := c + Vector2(u.call(-0.3, 0.3), u.call(-0.3, 0.3))
					for lean: float in [-0.12, 0.0, 0.12]:
						ink.stroke([p, p + Vector2(lean, -0.25)], 0.075, 0.045, 0.0, InkMesh.SUMI, 0.67)
			Biomes.OCEAN_ARCTIC, Biomes.OCEAN_TEMPERATE, Biomes.OCEAN_TROPICAL:
				if rnd.randf() < 0.08:
					var p := c + Vector2(u.call(-0.3, 0.3), u.call(-0.3, 0.3))
					ink.stroke([p + Vector2(-0.38, 0), p + Vector2(-0.12, -0.12), p + Vector2(0.12, 0), p + Vector2(0.38, -0.06)], 0.06, 0.06, 0.3, SEA, 0.47)
	return ink.mesh()
