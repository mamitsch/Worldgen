class_name Tectonics
extends RefCounted
## Plates, raw relief and volcanism, see ``worldgen/stages/tectonics.py``.


static func run(world: World) -> void:
	var w := world.w
	var h := world.h
	var n := w * h
	var rng := world.rng(["tectonics"])

	# --- plates grow from seeds ---
	var plate := PackedInt32Array()
	plate.resize(n)
	plate.fill(-1)
	var seeds := {}
	while seeds.size() < world.n_plates:
		var y := rng.below(h)
		seeds[y * w + rng.below(w)] = true
	var sorted_seeds := seeds.keys()
	sorted_seeds.sort()
	var frontier := PackedInt32Array()
	var owner := PackedInt32Array()
	for pid in range(sorted_seeds.size()):
		plate[sorted_seeds[pid]] = pid
		frontier.append(sorted_seeds[pid])
		owner.append(pid)
	while frontier.size():
		var i := rng.below(frontier.size())
		var last := frontier.size() - 1
		var c := frontier[i]
		var pid := owner[i]
		frontier[i] = frontier[last]
		owner[i] = owner[last]
		frontier.resize(last)
		owner.resize(last)
		var y := c / w
		var x := c % w
		for k in range(4):
			var ny := y + (-1 if k == 0 else 1 if k == 1 else 0)
			var nx := posmod(x + (-1 if k == 2 else 1 if k == 3 else 0), w)
			if ny >= 0 and ny < h and plate[ny * w + nx] == -1:
				plate[ny * w + nx] = pid
				frontier.append(ny * w + nx)
				owner.append(pid)

	var areas := PackedInt32Array()
	areas.resize(world.n_plates)
	for p in plate:
		areas[p] += 1
	var order := range(world.n_plates)
	rng.shuffle(order)
	var touching := []
	for pid in range(world.n_plates):
		touching.append({})
	for y in range(h):
		for x in range(w):
			var a := plate[y * w + x]
			for b: int in [plate[y * w + (x + 1) % w], plate[mini(y + 1, h - 1) * w + x]]:
				if a != b:
					touching[a][b] = true
					touching[b][a] = true
	var continental := {}
	var acc := 0
	var target := world.continental_fraction * h * w
	for apart: bool in [true, false]:
		for pid: int in order:
			if acc >= target or continental.has(pid):
				continue
			if apart and (acc + areas[pid] > 1.15 * target or touching[pid].keys().any(func(q: int) -> bool: return continental.has(q))):
				continue
			continental[pid] = true
			acc += areas[pid]
	for pid in range(world.n_plates):
		var ang := rng.uniform(0, 2 * PI)
		var speed := rng.uniform(0.3, 1.0)
		var cont := continental.has(pid)
		world.plates.append({"continental": cont, "vx": Grid.dec(cos(ang) * speed, 3), "vy": Grid.dec(sin(ang) * speed, 3),
			"base": Grid.dec(rng.uniform(0.15, 0.4) if cont else rng.uniform(-0.6, -0.35), 3), "area": areas[pid]})

	# --- what happens along the borders ---
	var uplift := Grid.filled(n, 0.0)
	var volc := Grid.filled(n, 0.0)
	var base := Grid.filled(n, 0.0)
	for y in range(h):
		for x in range(w):
			var i := y * w + x
			var p := world.plates[plate[i]]
			base[i] = p.base
			for k in range(4):
				var dy := -1 if k == 0 else 1 if k == 1 else 0
				var dx := -1 if k == 2 else 1 if k == 3 else 0
				var j := clampi(y + dy, 0, h - 1) * w + posmod(x + dx, w)
				if plate[j] == plate[i]:
					continue
				var q := world.plates[plate[j]]
				var conv: float = (p.vx - q.vx) * dx + (p.vy - q.vy) * dy
				var c := maxf(conv, 0.0)
				var d := maxf(-conv, 0.0)
				if p.continental and q.continental:
					uplift[i] += c * 1.0
					uplift[i] += d * -0.35
					volc[i] += d * 0.5
				elif p.continental:
					uplift[i] += c * 0.8
					uplift[i] += d * -0.1
					volc[i] += c * 0.9
				elif q.continental:
					uplift[i] += c * -0.5
					uplift[i] += d * -0.1
					volc[i] += c * 0.2
				else:
					uplift[i] += c * 0.45
					uplift[i] += d * 0.2
					volc[i] += c * 0.8 + d * 0.4

	var spread := maxi(2, w / 40)
	var vary := world.fbm("uplift_var", 10, 3)
	var strength := Grid.filled(n, 0.0)
	for i in range(n):
		uplift[i] *= 0.4 + 1.2 * vary[i]
		strength[i] = absf(uplift[i])
	var peak := Grid.max_abs(uplift)
	if peak == 0.0:
		peak = 1.0
	var wide := Grid.blur(uplift, h, w, spread, world.wrap)
	var widest := Grid.max_abs(wide)
	var scale := peak / (widest if widest else 1.0)
	var stress := Grid.normalize(Grid.blur(strength, h, w, spread, world.wrap))
	var raw := Grid.blur(base, h, w, maxi(2, w / 30), world.wrap)
	var near := Grid.blur(uplift, h, w, 1, world.wrap)
	var relief := world.fbm("relief", 7, 6)
	for y in range(h):
		var edge := minf(y, h - 1 - y) / (h * 0.12)                    # polar seas
		var polar := 0.9 * clampf(1 - edge, 0, 1) ** 2
		for x in range(w):
			var i := y * w + x
			raw[i] = raw[i] + 1.25 * (wide[i] * scale) + 0.3 * near[i] / peak
			raw[i] += (relief[i] - 0.5) * 0.55
			raw[i] -= polar

	# --- sea level and metres ---
	var sea := Grid.quantile(raw, world.ocean_fraction)
	var hi := Grid.quantile(raw, 0.997)
	var under := PackedFloat64Array()
	for v in raw:
		if v <= sea:
			under.append(v)
	var lo := Grid.quantile(under, 0.08) if under.size() else sea - 1.0
	var elev := Grid.filled(n, 0.0)
	var below := PackedInt32Array()
	below.resize(n)
	for i in range(n):
		if raw[i] > sea:
			elev[i] = clampf((raw[i] - sea) / (hi - sea), 0, 1) ** 1.2 * world.max_height + 1.0
		else:
			var t := clampf((sea - raw[i]) / maxf(sea - lo, 1e-9), 0, 1)
			var s := clampf((t - 0.1) / 0.22, 0, 1)
			var depth := 180.0 * t / 0.1
			if t >= 0.1:
				depth = (180.0 + (0.72 * world.max_depth - 180.0) * s * s * (3 - 2 * s)
					+ 0.28 * world.max_depth * clampf((t - 0.32) / 0.68, 0, 1) ** 1.5)
			elev[i] = -depth - 1.0
		below[i] = 1 if elev[i] < 0 else 0
	var ocean := PackedByteArray()
	ocean.resize(n)
	for tiles: PackedInt32Array in Grid.components(below, h, w, world.wrap, 0)[1]:
		var open := tiles.size() >= maxf(20, 0.002 * h * w)
		for i in tiles:
			open = open or i < w or i >= n - w
		if open:
			for i in tiles:
				ocean[i] = 1
	for i in range(n):
		if not ocean[i] and elev[i] < 0:
			elev[i] = 1.0

	# --- volcanism: arcs, rifts and hotspots ---
	volc = Grid.normalize(Grid.blur(volc, h, w, 2, world.wrap))
	var hot := Grid.filled(n, 0.0)
	for _k in range(world.n_hotspots):
		var y := rng.below(h)
		var x := rng.below(w)
		world.hotspots.append(Vector2i(x, y))
		hot[y * w + x] = 1.0
	if world.n_hotspots:
		hot = Grid.normalize(Grid.blur(hot, h, w, 3, world.wrap))
	var volcanism := Grid.filled(n, 0.0)
	var grain := world.fbm("volc", 12, 3)
	for i in range(n):
		volcanism[i] = clampf(100 * maxf(volc[i] ** 0.7, hot[i]) * (0.6 + 0.8 * grain[i]), 0, 100)
		elev[i] += hot[i] * (1.15 * world.max_depth if ocean[i] else 0.25 * world.max_height)
		if elev[i] >= 0:
			ocean[i] = 0
	world.f.merge({"plate": plate, "elevation": elev, "stress": stress, "volcanism": volcanism, "ocean": ocean})


static func place_volcanoes(world: World) -> void:
	var w := world.w
	var h := world.h
	var rng := world.rng(["volcanoes"])
	var v: PackedFloat64Array = world.f.volcanism
	var tops := []
	for i in range(w * h):
		if v[i] < 62:
			continue
		var top := true
		for dy in range(-2, 3):
			var y := i / w + dy
			if y < 0 or y >= h:
				continue
			for dx in range(-2, 3):
				if v[i] < v[y * w + posmod(i % w + dx, w)]:
					top = false
		if top:
			tops.append([-v[i], i])
	tops.sort()
	for t: Array in tops.slice(0, maxi(4, w / 5)):
		var x: int = t[1] % w
		var y: int = t[1] / w
		var near_hot := world.hotspots.any(func(s: Vector2i) -> bool: return absi(x - s.x) <= 3 and absi(y - s.y) <= 3)
		var kind := "hotspot" if near_hot else "arc" if world.f.stress[t[1]] > 0.25 else "rift"
		world.volcanoes.append({"x": x, "y": y, "name": "Mount " + Names.make(rng), "kind": kind})
		v[t[1]] = 100.0
	world.f.volcanism = v
