class_name Climate
extends RefCounted
## Sun, wind and rain, wildness and the arcane layer, see ``worldgen/stages/climate.py``.

const TILT := 23.5
const EARTH_TILT := 23.44
const SOLAR := 1361.0
const EQUATOR := 28.0
const POLE := -20.0


## Sunlight at a latitude: [mean of the year, of the warm quarter, of the cold quarter].
static func insolation(lat: float, tilt: float) -> Array[float]:
	var phi := deg_to_rad(clampf(lat, -89.99, 89.99))
	var year := 0.0
	var june := [0.0, 0]
	var december := [0.0, 0]
	for k in range(72):
		var orbit := k * (2 * PI / 72)
		var decl := asin(sin(deg_to_rad(tilt)) * sin(orbit))
		var h0 := acos(clampf(-tan(phi) * tan(decl), -1.0, 1.0))
		var q := SOLAR / PI * (h0 * sin(phi) * sin(decl) + cos(phi) * cos(decl) * sin(h0))
		year += q
		# whole steps stand on the borders of the seasons: k decides, not the rounded angle
		if k >= 9 and k < 27:
			june = [june[0] + q, june[1] + 1]
		elif k >= 45 and k < 63:
			december = [december[0] + q, december[1] + 1]
	var a: float = june[0] / june[1]
	var b: float = december[0] / december[1]
	return [year / 72, maxf(a, b), minf(a, b)]


static func sigmoid(x: float) -> float:
	return 1.0 / (1.0 + exp(-x))


## Rain along one row of the map, carried by wind from one side.
static func sweep(world: World, row: int, elev: PackedFloat64Array, ocean: PackedByteArray, capacity: float, east: bool) -> PackedFloat64Array:
	var w := world.w
	var rain := Grid.filled(w, 0.0)
	var moist := capacity * 0.8
	var prev := maxf(elev[row * w + (0 if east else w - 1)], 0.0)
	for k in range(2 * w):                                   # the first lap around the planet only fills the air
		var x := k % w if east else w - 1 - k % w
		var i := row * w + x
		if ocean[i]:
			moist += (capacity - moist) * 0.3
		var ground := maxf(elev[i], 0.0)
		var rise := maxf(ground - prev, 0.0) / 1000.0
		var p := minf(moist * (0.035 + 0.55 * rise) + maxf(moist - capacity, 0.0) * 0.5, moist)
		rain[x] = p
		moist -= (0.2 if ocean[i] else 0.75) * p
		prev = ground
	return rain


static func run(world: World) -> void:
	var w := world.w
	var h := world.h
	var n := w * h
	var f := world.f
	var elev: PackedFloat64Array = f.elevation
	var ocean: PackedByteArray = f.ocean

	# --- temperature ---
	var latitude := PackedFloat64Array()
	var mean_row := PackedFloat64Array()
	var swing_row := PackedFloat64Array()
	var top := insolation(0.0, EARTH_TILT)[0]
	var low := insolation(90.0, EARTH_TILT)[0]
	for y in range(h):
		var lat := 75.0 + y * (-150.0 / (h - 1))
		var q := insolation(lat, TILT)
		var rel := (q[0] - low) / (top - low)
		latitude.append(lat)
		mean_row.append(POLE + (EQUATOR - POLE) * signf(rel) * absf(rel) ** 0.7)
		swing_row.append(0.1 * (q[1] - q[2]) / 2.0)
	var grain := world.fbm("temp", 8, 3)
	var coast := Grid.distance_to(ocean, h, w, world.wrap, maxi(8, w / 2))
	var temp := Grid.filled(n, 0.0)
	var summer := Grid.filled(n, 0.0)
	var winter := Grid.filled(n, 0.0)
	for i in range(n):
		var y := i / w
		temp[i] = mean_row[y] - 6.5 * maxf(elev[i], 0.0) / 1000.0 + (grain[i] - 0.5) * 5.0
		var inland := 0.25 if ocean[i] else 0.4 + 0.6 * (1 - exp(-coast[i] / maxf(3.0, w / 20.0)))
		summer[i] = temp[i] + swing_row[y] * inland
		winter[i] = temp[i] - swing_row[y] * inland

	# --- rain ---
	var width := 7.0 + 0.2 * TILT
	var carried := Grid.filled(n, 0.0)
	var belt := 0.0
	var belt_tiles := 0
	var whole := 0.0
	for y in range(h):
		var capacity := clampf((mean_row[y] + 15) / 45.0, 0.08, 1.0)
		var alat := absf(latitude[y])
		var westerly := sigmoid((alat - 30) / 4) * (1 - sigmoid((alat - 60) / 4))
		var from_west := sweep(world, y, elev, ocean, capacity, true)
		var from_east := sweep(world, y, elev, ocean, capacity, false)
		for x in range(w):
			var v := westerly * from_west[x] + (1 - westerly) * from_east[x]
			carried[y * w + x] = v
			whole += v
			if ocean[y * w + x] and alat < width:
				belt += v
				belt_tiles += 1
	var rising := (belt / belt_tiles if belt_tiles else whole / n) * 0.45
	for y in range(h):
		var capacity := clampf((mean_row[y] + 15) / 45.0, 0.08, 1.0)
		var alat := absf(latitude[y])
		var itcz := exp(-(latitude[y] / width) ** 2)
		var band := (0.6 + 0.9 * itcz - 0.42 * exp(-((alat - 26) / 8) ** 2) + 0.25 * exp(-((alat - 50) / 10) ** 2)
			- 0.3 * sigmoid((alat - 65) / 5))
		for x in range(w):
			carried[y * w + x] = carried[y * w + x] * band + rising * itcz * capacity
	var rain := Grid.blur(carried, h, w, 2, world.wrap)
	grain = world.fbm("rain", 9, 4)
	var on_land := PackedFloat64Array()
	for i in range(n):
		rain[i] *= 0.7 + 0.6 * grain[i]
		if not ocean[i]:
			on_land.append(rain[i])
	var ref := Grid.quantile(on_land, 0.9) if on_land.size() else 1.0
	for i in range(n):
		var mm := (rain[i] / (ref if ref else 1.0)) ** 0.8 * 2000.0
		rain[i] = 2500 + 2000 * (1 - exp(-(mm - 2500) / 2000.0)) if mm > 2500 else mm

	# --- drainage, wildness ---
	var slope := Grid.filled(n, 0.0)
	var drainage := Grid.filled(n, 0.0)
	var savagery := Grid.filled(n, 0.0)
	var drain_grain := world.fbm("drainage", 10, 4)
	var wild := world.fbm("savagery", 6, 4)
	for y in range(h):
		for x in range(w):
			var i := y * w + x
			var gy := (elev[mini(y + 1, h - 1) * w + x] - elev[maxi(y - 1, 0) * w + x]) / 2.0
			var gx := (elev[y * w + (x + 1) % w] - elev[y * w + posmod(x - 1, w)]) / 2.0
			slope[i] = sqrt(gx * gx + gy * gy)
			drainage[i] = clampf(100 * (0.55 * drain_grain[i] + 0.45 * clampf(slope[i] / 500.0, 0, 1)) * 1.25, 0, 100)
			savagery[i] = clampf(100 * (wild[i] - 0.2) / 0.6, 0, 100)
	f.merge({"temp_summer": summer, "temp_winter": winter, "temperature": temp, "rainfall": rain, "drainage": drainage,
		"savagery": savagery, "slope": slope})
	_arcane(world)


## Spirit veins between their nodes, and the lands they hallow or blight.
static func _arcane(world: World) -> void:
	var w := world.w
	var h := world.h
	var rng := world.rng(["ley"])
	var nodes := world.ley_nodes
	for i in range(world.n_ley_nodes):
		var x := rng.below(w)
		var y := rng.below(h)
		var word := Names.make(rng) + " Nexus"
		nodes.append({"x": x, "y": y, "name": word, "strength": Grid.dec(rng.uniform(0.6, 1.0), 2)})
	var seen := {}
	for a in range(nodes.size()):
		var near := []
		for b in range(nodes.size()):
			if b != a:
				near.append([Grid.wrap_delta(nodes[b].x - nodes[a].x, w, world.wrap) ** 2 + float(nodes[b].y - nodes[a].y) ** 2, b])
		near.sort()
		for m: Array in near.slice(0, 2):
			var key := Vector2i(mini(a, m[1]), maxi(a, m[1]))
			if not seen.has(key):
				seen[key] = true
				world.ley_lines.append([key.x, key.y, Grid.dec((nodes[a].strength + nodes[m[1]].strength) / 2, 2)])
	var grain := world.fbm("flux", 14, 4)
	var moral := Grid.blur(world.fbm("alignment", 5, 3), h, w, 1, world.wrap)
	var lo := Grid.quantile(moral, 0.3)
	var hi := Grid.quantile(moral, 0.7)
	var flux := Grid.filled(w * h, 0.0)
	var alignment := PackedInt32Array()
	alignment.resize(w * h)
	for i in range(w * h):
		var x := i % w
		var y := i / w
		var v := 0.0
		for n in nodes:
			v = maxf(v, n.strength * exp(-(Grid.wrap_delta(x - n.x, w, world.wrap) ** 2 + float(y - n.y) ** 2) / (2 * (w / 20.0) ** 2)))
		for ln: Array in world.ley_lines:
			var a := nodes[ln[0]]
			var b := nodes[ln[1]]
			var dx := Grid.wrap_delta(b.x - a.x, w, world.wrap)
			var dy: float = b.y - a.y
			var px := Grid.wrap_delta(x - a.x - dx / 2, w, world.wrap) + dx / 2
			var long := dx * dx + dy * dy
			var t := clampf((px * dx + (y - a.y) * dy) / (long if long else 1.0), 0, 1)
			var d2: float = (px - t * dx) ** 2 + (y - a.y - t * dy) ** 2
			v = maxf(v, 0.75 * ln[2] * exp(-d2 / (2 * (w / 45.0) ** 2)))
		flux[i] = clampf(100 * (0.8 * v + 0.35 * grain[i] ** 2), 0, 100)
		if flux[i] > 22:
			alignment[i] = -1 if moral[i] < lo else 1 if moral[i] > hi else 0
	world.f.arcane_flux = flux
	world.f.alignment = alignment
