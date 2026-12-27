class_name Grid
extends RefCounted
## Work on whole tile maps. A map is a packed array in rows, ``map[y * w + x]``; west and east are joined on a planet.

const INF_ROW := 1e300


static func filled(n: int, value: float) -> PackedFloat64Array:
	var a := PackedFloat64Array()
	a.resize(n)
	a.fill(value)
	return a


## Runs ``work(row)`` for all rows, on all cores where the platform has threads.
static func rows(h: int, work: Callable) -> void:
	var task := WorkerThreadPool.add_group_task(work, h, -1, true)
	WorkerThreadPool.wait_for_group_task_completion(task)


## Fractal noise on the tile map, ``cells`` waves across it. On a planet it is taken from a cylinder, so it has no seam.
static func fbm(h: int, w: int, seed_value: int, cells: float, octaves: int, wrap: bool) -> PackedFloat64Array:
	var seeds := Lattice.octave_seeds(seed_value, octaves)
	var s := cells / maxi(h, w)
	var xs := PackedFloat64Array()
	var zs := PackedFloat64Array()
	var radius := w * s / (2 * PI)
	for x in range(w):
		var theta := 2 * PI * x / w
		xs.append(radius * cos(theta) + 1000.0 if wrap else x * s)
		zs.append(radius * sin(theta) + 1000.0 if wrap else 0.0)
	var parts := []
	parts.resize(h)
	rows(h, func(y: int) -> void:
		var row := PackedFloat64Array()
		row.resize(w)
		for x in range(w):
			row[x] = Lattice.fbm(xs[x], y * s, zs[x], seeds)
		parts[y] = row)
	var out := PackedFloat64Array()
	for row: PackedFloat64Array in parts:
		out.append_array(row)
	return out


static func blur(a: PackedFloat64Array, h: int, w: int, passes: int, wrap: bool) -> PackedFloat64Array:
	var src := a.duplicate()
	var mid := filled(h * w, 0.0)
	for _p in range(passes):
		for y in range(h):
			var up := maxi(y - 1, 0) * w
			var at := y * w
			var down := mini(y + 1, h - 1) * w
			for x in range(w):
				mid[at + x] = (src[up + x] + src[at + x] + src[down + x]) / 3.0
		for y in range(h):
			var at := y * w
			for x in range(w):
				var left := x - 1 if x > 0 else (w - 1 if wrap else 0)
				var right := x + 1 if x < w - 1 else (0 if wrap else w - 1)
				src[at + x] = (mid[at + left] + mid[at + x] + mid[at + right]) / 3.0
	return src


static func normalize(a: PackedFloat64Array) -> PackedFloat64Array:
	var lo := a[0]
	var hi := a[0]
	for v in a:
		lo = minf(lo, v)
		hi = maxf(hi, v)
	var out := filled(a.size(), 0.0)
	if hi > lo:
		for i in range(a.size()):
			out[i] = (a[i] - lo) / (hi - lo)
	return out


static func max_abs(a: PackedFloat64Array) -> float:
	var hi := 0.0
	for v in a:
		hi = maxf(hi, absf(v))
	return hi


## The value below which the share ``q`` of all values lies, with numpy's way of going between two of them.
static func quantile(a: PackedFloat64Array, q: float) -> float:
	var s := a.duplicate()
	s.sort()
	var at := q * (s.size() - 1)
	var i := mini(int(at), s.size() - 2)
	if i < 0:
		return s[0]
	var t := at - i
	var d := s[i + 1] - s[i]
	return s[i] + d * t if t < 0.5 else s[i + 1] - d * (1 - t)


## Connected areas of equal value. ``skip``: a value that belongs to no area. Returns [labels, list of tile lists].
static func components(src: PackedInt32Array, h: int, w: int, wrap: bool, skip: int = -999) -> Array:
	var labels := PackedInt32Array()
	labels.resize(h * w)
	labels.fill(-1)
	var comps: Array[PackedInt32Array] = []
	for start in range(h * w):
		if labels[start] != -1 or src[start] == skip:
			continue
		var val := src[start]
		var id := comps.size()
		labels[start] = id
		var stack := PackedInt32Array([start])
		var tiles := PackedInt32Array()
		while stack.size():
			var c := stack[-1]
			stack.resize(stack.size() - 1)
			tiles.append(c)
			var cy := c / w
			var cx := c % w
			for k in range(4):
				var ny := cy + (-1 if k == 0 else 1 if k == 1 else 0)
				var nx := cx + (-1 if k == 2 else 1 if k == 3 else 0)
				if wrap:
					nx = posmod(nx, w)
				if ny < 0 or ny >= h or nx < 0 or nx >= w:
					continue
				var n := ny * w + nx
				if labels[n] == -1 and src[n] == val:
					labels[n] = id
					stack.append(n)
		comps.append(tiles)
	return [labels, comps]


## Steps from every tile to the nearest one of ``mask``, at most ``limit``.
static func distance_to(mask: PackedByteArray, h: int, w: int, wrap: bool, limit: int) -> PackedFloat64Array:
	var d := filled(h * w, limit)
	var edge := PackedInt32Array()
	for i in range(h * w):
		if mask[i]:
			d[i] = 0.0
			edge.append(i)
	var step := 1
	while edge.size() and step < limit:
		var next := PackedInt32Array()
		for c in edge:
			var cy := c / w
			var cx := c % w
			for k in range(4):
				var ny := cy + (-1 if k == 0 else 1 if k == 1 else 0)
				var nx := cx + (-1 if k == 2 else 1 if k == 3 else 0)
				if wrap:
					nx = posmod(nx, w)
				if ny < 0 or ny >= h or nx < 0 or nx >= w or d[ny * w + nx] <= step:
					continue
				d[ny * w + nx] = step
				next.append(ny * w + nx)
		edge = next
		step += 1
	return d


static func wrap_delta(d: float, w: int, wrap: bool) -> float:
	return fposmod(d + w / 2.0, w) - w / 2.0 if wrap else d


## Rounds to ``digits`` decimals and gives the nearest float to that decimal number, as Python does.
static func dec(v: float, digits: int) -> float:
	return String.num(v, digits).to_float()              # by way of the digits: v * 100 may round to a half that v is not


## Rounds halves to the even neighbour, as Python and numpy do.
static func rint(v: float) -> float:
	var lo := floorf(v)
	var rest := v - lo
	if rest == 0.5:
		return lo if fmod(lo, 2.0) == 0.0 else lo + 1
	return lo if rest < 0.5 else lo + 1
