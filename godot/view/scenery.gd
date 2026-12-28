class_name Scenery
extends RefCounted
## What somebody sees who stands in the open and looks one way: the ground at their feet with its plants and houses, the land behind it up to the
## mountains on the horizon, and the sky at that hour. ``Vista`` paints it. Everything is taken from the world as it is there.
##
## Directions are in degrees from the north by the east. ``HALF`` of them are worked out to either side of ``heading``, more than most screens show.

const HALF := 62.0
const ACROSS := 96                      # places from the left to the right for which the ground is looked up
const DOWN := 36                        # ... and from the horizon to the feet
const CREST := 124                      # ... along the ridges
const BANDS := [[3.0, 4.0, 5.0, 6.0, 7.0], [1.4, 2.0, 2.6], [0.5, 0.8, 1.1]]     # how far the three ridges are, in tiles
const SHORES := [0.25, 0.45, 0.7, 1.0, 1.5, 2.0, 2.6]
const EYE := 0.7                        # columns above the ground
const FOCUS := 57.3 / 35.0              # 35 degrees are as wide as the picture is high
const LAND := 0.64                      # share of the picture below the horizon
const FAR := 46.0                       # columns within which every plant is where it grows
const HAZE := 95.0                      # ... and up to which there are woods as dense as the tile has them
const ROUGH := {"mountain": 1.0, "glacier": 0.8, "hills": 0.5, "tundra": 0.28, "forest": 0.24, "desert": 0.2, "grassland": 0.14, "wetland": 0.06, "lake": 0.0, "ocean": 0.0}
const WOODS := 150                      # trees at most
const DRY := 0.6                        # share of the way from the horizon to the feet below which there is no water
const WATER := Color8(208, 225, 250)


## Something that stands on the ground.
class Thing:
	var gap: float                      # columns away
	var side: float                     # degrees to the right of the middle
	var picture := ""                   # from ``art/ink.png``, or
	var house: Layout.Structure = null
	var size := 1.0                     # columns wide


var world: World
var at: Vector2i
var heading: float
var minutes: int
var light: float                        # of the day, 0.05 to 1
var sun: Heavens.Orb
var moons: Array[Heavens.Orb]
var ridges: Array = []                  # the farthest first: heights along the picture as shares of its height
var snowy: Array = []                   # ... and where snow lies on them, 0 to 1
var smoke: Array = []                   # [degrees to the right of the middle, share of the height] of fire mountains in view
var ground: Image                       # tints of the ground, alpha 0 where there is water
var things: Array[Thing] = []           # the farthest first
var walls: Array = []                   # [Layout.Structure, gap] of the walls of a place
var took := 0.0                         # milliseconds to look around


## ``column``: ``LandView.column``, for the ground as the party knows it.
func _init(world_: World, at_: Vector2i, facing: Vector2i, minutes_: int, light_: float, column: Callable) -> void:
	var began := Time.get_ticks_usec()
	world = world_
	at = at_
	heading = rad_to_deg(Vector2(-facing.y, facing.x).angle())
	minutes = minutes_
	light = light_
	var lat := Heavens.latitude(clampf(float(at.y) / World.TILE - 0.5, 0, world.h - 1), world.h)
	sun = world.heavens.sun(minutes, lat)
	moons = world.heavens.lights(minutes, lat)
	_far()
	_near(column)
	_grown(column)
	_built()
	things.sort_custom(func(a: Thing, b: Thing) -> bool: return a.gap > b.gap)
	took = (Time.get_ticks_usec() - began) / 1000.0


## Degrees to the right of the middle of the picture.
func side_of(towards: float) -> float:
	return wrapf(towards - heading, -180, 180)


static func _way(towards: float) -> Vector2:
	return Vector2.from_angle(deg_to_rad(towards - 90))


## How far down from the horizon, as a share of the height of the picture, the ground lies that is ``gap`` columns away.
static func depth_of(gap: float) -> float:
	return EYE * FOCUS / gap


func _tile(spot: Vector2) -> int:
	return clampi(int(spot.y), 0, world.h - 1) * world.w + posmod(floori(spot.x), world.w)


# --------------------------------------------------- the far land ----
func _far() -> void:
	var f := world.f
	var lie := Relief.new(world)
	var here := Vector2(at) / World.TILE
	var c0 := lie.corners(at.x, at.y)
	var stand := maxf(0, Relief.between(f.elevation, c0))
	var seed_ := world.seeded(["ridge", _tile(here)])
	for band in range(BANDS.size()):
		var hull := PackedFloat32Array()                    # how high the land rises there at most, and how rough it is
		var rugged := PackedFloat32Array()
		var white := PackedFloat32Array()
		for k in range(CREST + 1):
			var way := _way(heading - HALF + 2 * HALF * k / CREST)
			var best := [0.0, 0.0, 0.0]
			for d: float in BANDS[band]:
				var spot := here + way * d
				if spot.y < 0 or spot.y >= world.h:
					continue
				var tile := _tile(spot)
				if f.ocean[tile] or f.lake[tile] >= 0:
					continue
				var c := lie.corners(int(spot.x * World.TILE), int(spot.y * World.TILE))
				var up: float = maxf(0, Relief.between(f.elevation, c))
				var rough: float = ROUGH[Biomes.CATEGORY[f.biome[tile]]] * 0.75 + 0.35 * clampf(f.slope[tile] / 1500.0, 0, 1)
				var rise := 0.24 * clampf((up - stand) / 1000, -0.4, 3) / (1 + 0.25 * d) + 0.30 * rough / (1 + 0.08 * d)
				if rise > best[0]:
					best = [rise, rough, smoothstep(2.0, -6.0, Relief.between(f.temperature, c) - 2.5 * rough)]
			hull.append(best[0])
			rugged.append(best[1])
			white.append(best[2])
		hull = _even(hull)
		rugged = _even(rugged)
		snowy.append(_even(white))
		var crest := PackedFloat32Array()
		for k in range(CREST + 1):
			var towards := heading - HALF + 2 * HALF * k / CREST
			var wave := 0.0
			var sharp := 0.0
			var much := 0.0
			for o in range(4):                               # the same way always shows the same mountains
				var period := (15 + 8 * band) << o
				var n := Lattice.noise3(fposmod(towards, 360) / 360 * period, band * 7.3 + o, 0.5, seed_, period)
				var weight := pow(0.45, o)
				wave += n * weight
				sharp += (1 - absf(2 * n - 1)) * weight
				much += weight
			wave = maxf(0, (wave / much - 0.5) * 1.8 + 0.5)
			sharp = maxf(0, (sharp / much - 0.42) * 1.9 + 0.2)
			crest.append(0.23 * (1 - exp(-hull[k] * (0.12 + 1.15 * lerpf(wave, sharp, clampf(rugged[k] * 1.7 - 0.4, 0, 1))) / 0.27)))
		ridges.append(crest)
	for v: Dictionary in world.volcanoes:
		var gap := Vector2(wrapf(v.x + 0.5 - here.x, -world.w / 2.0, world.w / 2.0), v.y + 0.5 - here.y)
		var side := side_of(rad_to_deg(gap.angle()) + 90)
		if gap.length() > 0.4 and gap.length() < 7 and absf(side) < HALF:
			var band := 0 if gap.length() > 3 else 1 if gap.length() > 1.2 else 2
			var high := 0.22 / (1 + 0.12 * gap.length())
			var wide := 3.4 + 26 * high
			for k in range(CREST + 1):                       # a cone with a blunt top rises from the ridge
				var off := absf(-HALF + 2 * HALF * k / CREST - side) / wide
				ridges[band][k] = maxf(ridges[band][k], high * minf(0.9, 1.05 * (1 - off) ** 1.5) if off < 1 else 0.0)
			smoke.append([side, high * 0.9])


## Without the steps between tiles.
static func _even(row: PackedFloat32Array) -> PackedFloat32Array:
	const REACH := 7
	var out := PackedFloat32Array()
	for k in range(row.size()):
		var sum := 0.0
		var much := 0.0
		for j in range(-REACH, REACH + 1):
			var weight := float(REACH + 1 - absi(j))
			sum += row[clampi(k + j, 0, row.size() - 1)] * weight
			much += weight
		out.append(sum / much)
	return out


# -------------------------------------------------- the near ground ----
func _near(column: Callable) -> void:
	var f := world.f
	var here := Vector2(at) / World.TILE
	var t: Dictionary = Tables.of("materials")
	var colours := {}
	ground = Image.create(ACROSS, DOWN, false, Image.FORMAT_RGBA8)
	var mean := Color(0, 0, 0)
	var many := 0
	var blank := []
	var cold: float = f.temperature[_tile(here)]
	var cover := "snow" if cold < -4 or f.biome[_tile(here)] == Biomes.GLACIER else ""
	for i in range(ACROSS):
		var way := _way(heading - HALF + 2 * HALF * (i + 0.5) / ACROSS)
		var shore := 9.0
		for d: float in SHORES:
			var tile := _tile(here + way * d)
			if f.ocean[tile] or f.lake[tile] >= 0:
				shore = d
				break
		var sea := 0.13 * (1 - shore / 3.0)                   # the sea or a lake ends the land before the horizon
		for j in range(DOWN):
			var down := (j + 0.5) / DOWN
			if down < sea:
				ground.set_pixel(i, j, Color(WATER, 0))
				continue
			var gap := depth_of(down * LAND)
			var col: Array = column.call(at + Vector2i((way * gap).round())) if gap < 70 else []
			if col.is_empty():
				blank.append(Vector2i(i, j))
				continue
			var g: Ground = col[0]
			var name: String = "ice" if g.ice[col[1]] else "water" if g.wet[col[1]] else cover if cover else g.top[col[1]]
			if name == "water" and down > DRY:
				blank.append(Vector2i(i, j))                 # where the foes stand it is dry
				continue
			if not colours.has(name):
				var d: Dictionary = t.covers[name] if t.covers.has(name) else t.grounds[name]
				colours[name] = Color(Color8(int(d.tint[0]), int(d.tint[1]), int(d.tint[2])), 0.0 if name == "water" else 1.0)
			var c: Color = colours[name]
			ground.set_pixel(i, j, c)
			if c.a:
				mean += c
				many += 1
	mean = mean / many if many else Color8(226, 232, 214)
	mean.a = 1
	for spot: Vector2i in blank:
		ground.set_pixelv(spot, mean)


func _put(gap: Vector2, picture: String, size: float) -> Thing:
	var side := side_of(rad_to_deg(gap.angle()) + 90)
	if absf(side) > HALF or gap.length() < 2.6:
		return null
	var thing := Thing.new()
	thing.gap = gap.length()
	thing.side = side
	thing.picture = picture
	thing.size = size
	things.append(thing)
	return thing


## Plants and marks on the ground.
func _grown(column: Callable) -> void:
	const S := Ground.S
	var marks: Dictionary = Tables.of("materials").marks
	var grounds: Dictionary = Tables.of("materials").grounds
	var trees := 0
	var middle := Vector2i(floori(float(at.x) / S), floori(float(at.y) / S))
	var there := {}
	for cy in range(middle.y - 1, middle.y + 2):
		for cx in range(middle.x - 1, middle.x + 2):
			var corner := Vector2i(cx, cy) * S
			var col: Array = column.call(corner)
			if col.is_empty():
				continue
			there[Vector2i(cx, cy)] = true
			var g: Ground = col[0]
			for spot: Vector2i in g.plants:
				var gap := Vector2(corner + spot - at)
				var p: Dictionary = g.plants[spot]
				if p.kind == "water" and p.where != "bank" or gap.length() > FAR or (not p.tree and gap.length() > FAR / 2) or Herbs.hides(p):
					continue
				_put(gap, "plant/%s/%d" % [p.picture, (posmod(corner.x + spot.x, world.voxels()) * 7 + (corner.y + spot.y) * 13) % 4], 3.75 if p.tree else 1.5)
	var cold := ground.get_pixel(ACROSS / 2, DOWN - 1).is_equal_approx(Color8(245, 249, 252))
	for y in range(-20, 21):
		for x in range(-20, 21):
			var v := LandView.steady(posmod(at.x + x, world.voxels()), at.y + y)
			if v >= 1400 or x * x + y * y > 400:
				continue
			var col: Array = column.call(at + Vector2i(x, y))
			if col.is_empty():
				continue
			var name: String = col[0].top[col[1]]
			var mark: Array = marks.get("ice" if col[0].ice[col[1]] else "water" if col[0].wet[col[1]] else "snow" if cold else grounds[name].style if grounds.has(name) else "", ["", 0])
			if v / 100 < mark[1]:
				_put(Vector2(x, y), "mark/%s/%d" % [mark[0], v % 6], 0.8)
	# the woods behind, and where the land is not worked out yet
	var here := _tile(Vector2(at) / World.TILE)
	var rnd := RandomNumberGenerator.new()
	rnd.seed = world.seeded(["woods", posmod(at.x, world.voxels()) / 8, at.y / 8])
	var species: Array = Ground._species(world, here)[0]
	if species:
		var dense: float = 0.07 * world.f.tree_cover[here] / 100.0
		var area := HALF * 2 / 360 * PI * (HAZE ** 2)
		for _k in range(mini(1200, int(area * dense))):
			var gap := Vector2.from_angle(rnd.randf() * TAU) * sqrt(rnd.randf()) * HAZE
			var pick: Dictionary = species[mini(species.size() - 1, int(rnd.randf() ** 2 * species.size()))][1]
			var chunk := middle + Vector2i(((gap + Vector2(at - middle * S)) / S).floor())
			if there.has(chunk) and gap.length() < FAR:
				continue
			var side := side_of(rad_to_deg(gap.angle()) + 90)
			if absf(side) < HALF and ground.get_pixel(clampi(int((side + HALF) / HALF / 2 * ACROSS), 0, ACROSS - 1), clampi(int(depth_of(gap.length()) / LAND * DOWN), 0, DOWN - 1)).a > 0.5:
				_put(gap, "plant/%s/%d" % [pick.picture, rnd.randi() % 4], 3.75)
	things.sort_custom(func(a: Thing, b: Thing) -> bool: return a.gap < b.gap)
	var kept: Array[Thing] = []
	for thing in things:                                     # what is near comes first; far away one tree in three stands for all
		if thing.size > 3:
			if trees >= WOODS or (thing.gap > 30 and trees % 3 and trees > WOODS / 2):
				trees += 1
				continue
			trees += 1
		kept.append(thing)
	things = kept


func _built() -> void:
	const S := Ground.S
	var middle := Vector2i(floori(float(at.x) / S), floori(float(at.y) / S))
	var seen := {}
	for cy in range(middle.y - 1, middle.y + 2):
		for cx in range(middle.x - 1, middle.x + 2):
			for st: Layout.Structure in world.layout.in_chunk(Vector2i(cx, cy)):
				if seen.has(st) or st.kind not in [Layout.BUILDING, Layout.WALL]:
					continue
				seen[st] = true
				var from := Vector2(wrapf(st.box.position.x - at.x, -world.voxels() / 2.0, world.voxels() / 2.0), st.box.position.y - at.y)
				if st.kind == Layout.WALL:
					walls.append([st, from])
					continue
				var gap := from + Vector2(st.box.size) / 2
				if gap.length() > 80 or Rect2(from, st.box.size).has_point(Vector2.ZERO):
					continue
				var thing := _put(gap, "", 1.35 * (st.box.size.x if absf(gap.y) > absf(gap.x) else st.box.size.y))
				if thing:
					thing.house = st
	var hidden := things.filter(func(t: Thing) -> bool: return t.house != null)
	if hidden:                                              # no wild woods among the houses that were only guessed
		things = things.filter(func(t: Thing) -> bool: return t.house != null or t.gap < FAR or not hidden.any(func(h: Thing) -> bool: return absf(h.side - t.side) < 4 and h.gap > t.gap))
