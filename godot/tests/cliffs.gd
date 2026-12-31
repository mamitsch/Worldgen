extends SceneTree
## Cliffs in whole worlds: how many there are, whether one can always walk around them, and whether places are reached without climbing.
## godot --headless --path godot -s tests/cliffs.gd -- SIDE SEED [SEED ...] [windows=24]

const S := World.CHUNK
const N := 8                            # chunks to a side of a window

var bad := 0
var w: World
var _grounds := {}


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var windows := 24
	var plain: Array[String] = []
	for a in args:
		if a.begins_with("windows="):
			windows = int(a.trim_prefix("windows="))
		else:
			plain.append(a)
	for seed_ in plain.slice(1):
		_world(int(seed_), int(plain[0]), windows)
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(1 if bad else 0)


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _ground(c: Vector2i) -> Ground:
	if c.y < 0 or c.y >= w.h * 16:
		return null
	c.x = posmod(c.x, w.w * 16)
	if not _grounds.has(c):
		if _grounds.size() > 400:
			_grounds.clear()
		var g := Ground.new(w, c.x, c.y)
		g.work()
		_grounds[c] = g
	return _grounds[c]


func _world(seed_value: int, side: int, windows: int) -> void:
	var old := World.new(seed_value, side, 5)
	old.generate()
	check("worlds from before have no cliffs", old.cliffs == null)
	w = World.new(seed_value, side, World.EDITION)
	w.generate()
	_grounds.clear()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var lands := {}                                         # kind of land -> [windows, cliff edges, highest, columns of rough cells, of these out of reach]
	var cut := 0
	var calm := 0
	var tall := {}
	var k := 0
	while k < windows:
		var o := Vector2i(rng.randi() % (side * 16), rng.randi() % (side * 16 - N))
		var tile := (o.y + N / 2) / 16 * w.w + (posmod(o.x + N / 2, w.w * 16)) / 16
		if w.f.ocean[tile]:
			continue
		k += 1
		var kind: String = "mountain" if w.f.biome[tile] == Biomes.MOUNTAIN else "steep" if w.f.slope[tile] >= 1100 else "hilly" if w.f.slope[tile] >= 450 else "gentle" if w.f.slope[tile] >= 120 else "flat"
		var row: Array = lands.get_or_add(kind, [0, 0, 0, 0, 0])
		row[0] += 1
		var free := _flood(o, false)
		var real := _flood(o, true)
		var homes := {}                                     # part of the land without cliffs -> parts it falls into, by its calm columns
		var wide := N * S
		for y in range(S, wide - S):
			for x in range(S, wide - S):
				var i := y * wide + x
				if free[i] < 0:
					continue
				var rough := w.cliffs.rough(o * S + Vector2i(x, y)) if (x + y) % 3 == 0 else true
				if not rough:
					var parts: Dictionary = homes.get_or_add(free[i], {})
					parts[real[i]] = parts.get(real[i], 0) + 1
				var a := _col(o * S + Vector2i(x, y))
				for d: Vector2i in [Vector2i(1, 0), Vector2i(0, 1)]:
					var b := _col(o * S + Vector2i(x, y) + d)
					var h := absi(Ground.cliff(a[0], a[1], b[0], b[1]))
					if h:
						row[1] += 1
						row[2] = maxi(row[2], h)
						tall[h] = tall.get(h, 0) + 1
		for part: int in homes:
			var most: int = homes[part].values().max()
			for n: int in homes[part].values():
				calm += n
				cut += n if n < most else 0
			var main: int = homes[part].find_key(most)
			for y in range(S, wide - S, 3):
				for x in range(S, wide - S):
					if free[y * wide + x] == part and w.cliffs.rough(o * S + Vector2i(x, y)):
						row[3] += 1
						row[4] += int(real[y * wide + x] != main)
	for kind: String in lands:
		var r: Array = lands[kind]
		print("      %-9s %2d windows of %d columns: %5d columns of cliff in each, up to %d levels; %d%% of the rough ground only by climbing" % [kind, r[0], (N - 2) * S, r[1] / r[0], r[2], 100 * r[4] / maxi(1, r[3])])
	print("      heights: ", tall)
	check("of %d columns outside of rough cells %d are cut off by cliffs" % [calm, cut], cut * 2000 < calm)
	_places()


func _col(at: Vector2i) -> Array:
	return [_ground(Vector2i(floori(float(at.x) / S), at.y / S)), posmod(at.y, S) * S + posmod(at.x, S)]


## The number of the part of the land each column of a window belongs to, -1 for water and rock.
func _flood(o: Vector2i, cliffs: bool) -> PackedInt32Array:
	var wide := N * S
	var out := PackedInt32Array()
	out.resize(wide * wide)
	out.fill(-1)
	var gs := []
	for y in range(N):
		for x in range(N):
			gs.append(_ground(o + Vector2i(x, y)))
	var n := 0
	for first in range(wide * wide):
		var g0: Ground = gs[first / wide / S * N + first % wide / S]
		if out[first] >= 0 or g0.bars(first / wide % S * S + first % wide % S):
			continue
		var line := [first]
		out[first] = n
		while line:
			var p: int = line.pop_back()
			var x := p % wide
			var y := p / wide
			var g: Ground = gs[y / S * N + x / S]
			var i := y % S * S + x % S
			for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				var qx := x + d.x
				var qy := y + d.y
				if qx < 0 or qy < 0 or qx >= wide or qy >= wide or out[qy * wide + qx] >= 0:
					continue
				var h: Ground = gs[qy / S * N + qx / S]
				var j := qy % S * S + qx % S
				if h.bars(j) or (cliffs and Ground.cliff(g, i, h, j)):
					continue
				out[qy * wide + qx] = n
				line.append(qy * wide + qx)
		n += 1
	return out


## Stairs, array stones, caves and bridges stand on ground that one reaches on foot, and no place has a cliff in it.
func _places() -> void:
	var c := w.cliffs
	var dungeons := Dungeons.new(w, _ground)
	var stones := Waystones.new(w, dungeons)
	var seen := [0, 0, 0, 0]
	var high := []
	for s: Records.Site in w.sites:
		if s.rx < 0 or (s.id % 7 and w.sites.size() > 300):
			continue
		seen[0] += 1
		var n := maxi(1, s.extent) * S
		for k in range(60):
			var at := Vector2i(s.rx, s.ry) * S + Vector2i(k * 37 % n, k * 53 % n)
			if c.rough(at):
				high.append("%s at %s" % [s.name, at])
				break
	for s: Records.Site in dungeons.sites:
		if s.id % 7 == 0 or s.kind == "lair":
			var e := dungeons.entrance_of(s)
			seen[1] += 1
			if e.z == 0 and c.rough(Vector2i(e.x, e.y)):
				high.append("the stair of %s" % s.name)
	for t in range(0, w.w * w.h, 2):
		var st := stones.in_tile(Vector2i(t % w.w, t / w.w))
		if st:
			seen[2] += 1
			if c.rough(st.at):
				high.append(st.name)
		var b := w.bridges.in_tile(t)
		if b:
			seen[3] += 1
			for p in b.path + PackedVector2Array([b.near, b.far]):
				if c.rough(Vector2i(p)):
					high.append(b.called())
					break
	check("%d places, %d stairs, %d stones and %d bridges are reached without climbing%s" % (seen + [": not " + ", ".join(high.slice(0, 6)) if high else ""]), high.is_empty())
